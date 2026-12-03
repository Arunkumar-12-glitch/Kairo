# CauseLens: system design and architecture plan

> **This is the original plan, written before the build (CauseLens was the working name for Kairo).** The
> architecture, access model, detection and root-cause approach below are what was built. Where the build differs:
>
> - **Storage:** DuckDB only (readings, the audit chain, link decisions). There is no SQLite/Postgres metadata
>   store: org, people and the map come from YAML templates or an uploaded CSV.
> - **Attribution:** the same idea as DoWhy's `attribute_anomalies`, done directly with least squares: each
>   metric is fitted on its parents over normal history, and a metric's share is how far its *own* noise (what
>   its parents do not explain) shifted during the incident. A metric that only passed a change along gets
>   about zero. No DoWhy dependency.
> - **The map:** links are suggested from data with *conditional* Granger tests (controlling for each target's
>   known causes, Benjamini-Hochberg corrected, added greedily), and each department confirms its own side.
>   Causes are traced only along links confirmed by every side.
> - **Tenancy:** one isolated workspace per company (own lock, bus, audit chain, tokens scoped by a `ws` claim),
>   two demo templates plus private CSV-upload workspaces.
> - **Frontend:** React Flow with a custom swimlane layout and hand-built SVG charts; no shadcn, dagre or Recharts.
> - **Hosting:** one Docker image (API and built app in one process) instead of separate static and API hosts.
>   See `docs/deploy.md`.
> - **Not built:** PyOD multivariate detection, Chronos forecasts, live database/REST connectors, SSO.

> Placeholder name. A source-agnostic platform that finds **What** changed, **Why** it changed and **What to do**, scoped to the org hierarchy.
> Constraint: **free and open-source only**. Target: a hackathon (24 to 48 h), with a design that can grow into a product.
> Everything here is checked against the deep-research notes (late 2026) in `research_notes/Free stack for decision intelligence/`.

---

## 0. TL;DR (decisions at a glance)

| Area | Decision | Why (short) |
|---|---|---|
| Architecture | **Hexagonal modular monolith** (one FastAPI app, pure core, ~6 ports) | Data sources become plug-ins; microservices cost too much for a hackathon |
| Language | Python 3.12 backend, TypeScript/React frontend | All the ML libraries are Python; 3.12 meets River/Darts/sklearn minimums and DoWhy's `<3.14` |
| Storage | **DuckDB** (time series and analytics, embedded) + **SQLite → Postgres (Neon free)** for metadata | Zero-ops locally; Neon free has no card requirement |
| Live transport | **Server-Sent Events** (FastAPI native) + REST for writes | Simpler than WebSockets, reconnects automatically, fine on free hosts |
| Detection (What) | Seasonal baseline + **MAD robust z-score** + k-of-n rule; River `PageHinkley` for level shifts | Simple statistical methods match or beat deep models on honest benchmarks (TSB-AD) |
| Root cause (Why) | **Declared graph is the truth** → BARO-style upstream ranking + temporal precedence → **DoWhy `attribute_anomalies`** for contribution shares | Graphs learned purely from data perform near random at realistic scale (RCAEval) |
| Explanations | LLM chain: **Groq → Gemini Flash-Lite → OpenRouter free → template**, with an output validator | Free; never trust the LLM with facts, only with wording |
| Access control | **In-app check: role capabilities × org-subtree scope** (materialized path), ~150 lines plus tests | Oso is deprecated; Casbin/OpenFGA cost more than they're worth at this size |
| Frontend | React + Vite + **React Flow (MIT) + dagre**, shadcn/ui, Recharts | MIT-licensed, custom nodes are plain React components |
| Hosting | Cloudflare Pages (FE) + Render free (BE) + Neon free (DB) + **local docker-compose fallback** | All free with no card; the fallback covers Wi-Fi or cold-start failures |
| Differentiator | **Cross-department graph RCA + alert on the root cause only + hierarchy-aware explanations** | Anomaly detection, NL query and row-level security are already common elsewhere |

---

## 1. Requirements

### 1.1 Functional
1. **Org and access**
   - Define the org tree (any depth), roles and capabilities: `view`, `edit_params`, `approve_action`, `export`, `admin`.
   - Assign users to roles at an org node; their scope is that node's subtree.
   - A "View As" switcher (admin or CEO only, and audited).
2. **Data in**
   - Connect any source: CSV/Excel upload, Postgres/MySQL query, REST pull, webhook push, simulator. MQTT is a stretch goal.
   - Map columns to metrics (name, unit, aggregation, owner org node).
3. **Metric graph**
   - Nodes are metrics or process stages; edges mean "A influences B", with an expected lag.
   - Graphs are built by drag-and-drop or imported from YAML.
   - The system *suggests* edges from data, and a human approves them.
   - Live values and sparklines on each node.
4. **What:** detect anomalies per metric, group cascades into **one incident**.
5. **Why:** rank upstream causes with evidence, contribution %, confidence band, and a causal chain in plain language.
6. **Action:**
   - Playbook maps a cause pattern to a recommended action and the capability required to approve it.
   - The incident is routed to the right owner and escalates up the tree if it isn't acted on.
7. **Audit:** an immutable log of detected → explained → assigned → acted → resolved, plus every View-As. The CEO sees all of it.
8. **Feedback:** the manager marks each diagnosis correct or incorrect, and the result is stored to tune the system.

### 1.2 Non-functional (hackathon targets, with the product target in brackets)
| NFR | Hackathon | Product later |
|---|---|---|
| Data volume | ~50 metrics, 1 tick/s simulated, a few days of history | 10k+ metrics, streaming |
| Detection latency | < 5 s from tick to UI | < 30 s at p95 |
| RCA latency | < 3 s per incident | < 10 s |
| Availability | Demo-time only; local fallback | 99.5% |
| Cost | **$0** | Usage-based |
| Security | JWT auth, server-side permission checks on every query | SSO, tenant isolation, encryption |
| Explainability | Every claim backed by a chart or number | Same, plus model cards |

### 1.3 Constraints and assumptions
- Free tiers only, and **no card anywhere**. Render free has **512 MB RAM and 0.1 CPU**, so no PyTorch on the server.
- Team size unknown; I assume **3 to 4 people**. Section 10 has the split.
- Judges have about 5 minutes, so a single scripted scenario has to work every time.

---

## 2. High-level design

```
                ┌───────────────────────── FRONTEND (React, Cloudflare Pages) ─────────────────────────┐
                │ Org Builder │ Graph Canvas (React Flow) │ Incident Inbox │ Why Panel │ View-As │ Audit │
                └──────────────┬──────────────────────────────────────────▲────────────────────────────┘
                     REST (JSON, JWT)                               SSE stream (/events)
                ┌──────────────▼──────────────────────────────────────────┴────────────────────────────┐
                │                  INBOUND ADAPTERS  (FastAPI routers, SSE, scheduler)                 │
                ├──────────────────────────────────────────────────────────────────────────────────────┤
                │                        APPLICATION (use cases, all permission-checked)               │
                │  ingest_batch · run_detection · open_incident · explain_incident · approve_action    │
                │  escalate_overdue · suggest_edges · view_as · export_audit                           │
                ├──────────────────────────────────────────────────────────────────────────────────────┤
                │                               CORE DOMAIN (pure Python)                              │
                │   access/      graph/        detection/      rca/          actions/       audit/     │
                │   OrgTree      MetricGraph   Baseline        Candidate     Playbook       AuditEntry │
                │   Role,Grant   Edge(lag)     RobustZ         Ranker        Incident       (append-   │
                │   Policy       DAG checks    Grouper         Attributor    Escalation      only)     │
                ├──────────────────────────────────────────────────────────────────────────────────────┤
                │                               OUTBOUND PORTS (interfaces)                            │
                │ DataSourcePort │ TimeSeriesStore │ MetaRepository │ ExplainerPort │ EventBus │ Clock   │
                ├──────────────────────────────────────────────────────────────────────────────────────┤
                │                               OUTBOUND ADAPTERS                                      │
                │ Simulator, CSV,  │ DuckDB        │ SQLite/Neon PG │ Groq→Gemini→  │ in-proc  │ Real/   │
                │ SQL, REST, Hook  │               │ (SQLAlchemy)   │ OpenRouter→Tpl│ +SSE     │ Fake    │
                └──────────────────────────────────────────────────────────────────────────────────────┘
```

**Rule:** the `core/` package imports nothing from FastAPI, SQLAlchemy, DuckDB or HTTP clients. A CI lint check (`import-linter`) enforces it. That check is what separates "hexagonal" from just "folders with nice names".

### 2.1 Ports (keep it to these six)
| Port | Methods (sketch) | Adapters |
|---|---|---|
| `DataSourcePort` | `pull(since) -> list[Reading]`, `describe() -> Schema` | Simulator, CSV, SQL, REST, Webhook |
| `TimeSeriesStore` | `append(readings)`, `window(metric_ids, start, end)`, `baseline(metric, slot)` | DuckDB |
| `MetaRepository` | CRUD for org, roles, grants, graph, playbooks, incidents | SQLAlchemy on SQLite or Postgres |
| `ExplainerPort` | `narrate(evidence_json) -> str` | LLM fallback chain, Template |
| `EventBus` | `publish(event)`, `subscribe(filter)` | In-process asyncio queue → SSE fan-out |
| `Clock` | `now()` | Real, Fake (for tests and replaying the demo) |

> **Self-critique:** "Why not a `DetectorPort` so ML models are swappable?" Adding it is tempting but YAGNI: a strategy pattern *inside* `core/detection` gives the same swappability without another boundary. **Decision: strategy pattern, not a port.**

### 2.2 Data flow (one tick → one incident)
1. A source adapter pulls or receives readings → `ingest_batch` normalizes and stores them in DuckDB → publishes `metrics.updated`.
2. `run_detection` (every N s, per metric):
   - residual = value − seasonal baseline (median of the same slot over recent windows)
   - robust z = 0.6745 × (residual − median) / MAD
   - flag if |z| > 3.5 **and** |Δ%| > min_business_delta **and** 3 of the last 5 points breach
   - River `PageHinkley` on the residuals catches level shifts and triggers a baseline reset
3. `Grouper`: anomalies within a window (default 10 min) that are **connected in the graph** merge into one incident. The candidate root is the earliest-onset upstream node.
4. `explain_incident` (Section 4.2) → evidence JSON → `ExplainerPort` → validated narrative.
5. The `Playbook` matcher picks an action. `Routing` picks the owner: the lowest org node holding the cause metric whose holder has `approve_action`.
6. Events go out over SSE, **filtered per subscriber by access policy**, and the audit log is appended.
7. `escalate_overdue` (scheduler): if the incident isn't acknowledged within SLA, reassign it to the parent org node's holder and audit that.

---

## 3. Data model

```
Tenant(id, name)                                   -- one tenant for the hackathon; keep the column anyway
OrgNode(id, tenant_id, parent_id, name, kind, path)   -- path = materialized "/1/4/9/" for subtree checks
Role(id, tenant_id, name, capabilities JSON)       -- {"view","edit_params","approve_action","export","admin"}
User(id, tenant_id, name, email, password_hash)
Grant(user_id, role_id, org_node_id)               -- scope = subtree of org_node
Source(id, tenant_id, kind, config JSON, org_node_id)
Metric(id, tenant_id, key, name, unit, agg, org_node_id, source_id, normal_band JSON, business_weight)
Edge(id, from_metric, to_metric, lag_min, lag_max, provenance ENUM(declared, data_suggested, llm_suggested),
     status ENUM(proposed, approved, rejected), validation JSON)     -- Granger p, FDR q, label
Anomaly(id, metric_id, start_ts, end_ts, score, direction, delta_pct)
Incident(id, tenant_id, status, opened_ts, root_metric_id, confidence ENUM(H,M,L),
         evidence JSON, narrative TEXT, owner_org_node_id, assignee_user_id, sla_due_ts)
IncidentAnomaly(incident_id, anomaly_id)
Playbook(id, tenant_id, match JSON, action_text, required_capability, est_impact_formula)
ActionTaken(id, incident_id, user_id, playbook_id, note, ts, outcome)
Feedback(incident_id, user_id, verdict ENUM(correct, wrong, partial), true_cause_metric_id)
AuditEntry(id, ts, actor_id, acting_as_id NULL, verb, object_type, object_id, payload JSON, prev_hash)
-- time series in DuckDB:
readings(metric_id INT, ts TIMESTAMP, value DOUBLE)   -- partition/index by (metric_id, ts)
```

- **`prev_hash`** chains audit rows (each row stores a hash of the previous one) so tampering is detectable. It's cheap and impresses judges. *Self-critique:* this is tamper-evident, not tamper-proof; say exactly that, nothing stronger.
- **Materialized `path`** makes "is X inside my scope?" a single `startswith` or SQL `LIKE '/1/4/%'`. Postgres `ltree` is the upgrade path.

---

## 4. Deep dive: the three engines

### 4.1 What: detection
| Layer | Method | Library | Notes |
|---|---|---|---|
| Baseline | Same-slot median over the last k periods, or MSTL | numpy/pandas, statsmodels 0.15 | Handles daily and weekly seasonality |
| Score | MAD robust z on the residual | numpy | Past anomalies don't distort it |
| Debounce | k-of-n breaches + minimum business Δ% | core | Main defence against false alarms |
| Shift | PageHinkley / ADWIN | River 0.27 | Catches level shifts and resets the baseline |
| Multivariate (stretch) | ECOD on a vector of z-scores | PyOD 3.6 | Flags "something is off" across many metrics at once |
| Forecast band (stretch, local only) | Chronos-Bolt tiny | chronos-forecasting | Needs PyTorch, so **not on Render 512 MB** |

**Avoid:** Merlion (archived Mar 2026), Kats and ADTK (abandoned), Alibi Detect (BSL, not open source), Orion (Python < 3.12, pre-alpha).

> **Self-critique:** Deep models (LSTM autoencoders) sound more impressive in a pitch. The research shows they don't beat simple statistical methods on honest benchmarks, they need training data we don't have, and they won't fit in 512 MB. **Pitch the statistical approach as a deliberate choice:** "explainable, robust, runs anywhere."

### 4.2 Why: root cause (the core)
Pipeline for an incident on target metric *T*:
1. **Candidates** = ancestors of *T* in the *approved* graph, up to depth 4 (NetworkX `ancestors`, limited by depth).
2. **Temporal precedence:** keep candidates whose anomaly onset is ≤ T's onset (within the edge lag bounds). Candidates that started later are dropped.
3. **BARO-style score:** robust deviation (median/IQR) of each candidate after the change point. BARO is the best simple method on RCAEval (top-1 accuracy 0.67 on Train Ticket).
4. **Attribution:** DoWhy `gcm` fit on the candidate subgraph using normal-period data → `attribute_anomalies(T)` gives additive contribution shares. A node that only passed a spike along gets ~0, which is exactly the "symptom vs cause" separation we want.
5. **Chain:** the highest-contribution path from root to *T* → `[valve_lag (62%) → hydration ↓ → torque ↑]`.
6. **Confidence band:**
   - **High:** precedence, BARO top-1 and DoWhy top-1 all agree, and the edges on the path are validated.
   - **Medium:** two of those signals agree.
   - **Low:** otherwise. We say so honestly.
   - If *T*'s own unexplained change takes the largest share, the output is **"not explained by modelled upstream metrics"**, a first-class result rather than a failure.
7. **Hierarchy-aware output:** if the root metric's org node is outside the viewer's scope, show "Root cause is in *Procurement* (outside your scope). Escalated to *Procurement Manager*." **No source we found describes this feature; it's the differentiator.**

**Edge validation and suggestions (offline job):**
- Granger tests (statsmodels) over the declared lag range, run on differenced, deseasonalized series with Benjamini-Hochberg FDR correction.
- Each edge is labelled `supported`, `not supported` or `untestable`.
- Undeclared, significant pairs become `proposed` edges that a human approves. **Never auto-add.**
- **Avoid in the core:** Tigramite (GPL-3.0, a licence problem), CausalNex (Python < 3.11), PyRCA (stale since 2023; copy its YAML edge-constraint idea only).

> **Self-critique, the big one:** my earlier pitch said "ML learns the dependencies automatically." **The research disproves that as a headline.** Graphs learned from data are near random at realistic scale (PC-based graph construction failed in 85 of 100 cases), and one study found graph models barely beat flat ranking. **Revised claim:** "Humans declare how the business works; the platform *validates* that with data, *suggests* missing links, and does the causal attribution." This is more honest, more defensible in Q&A, and still ML-heavy.
>
> **Second critique:** all public RCA benchmarks use microservice telemetry, not business KPIs. We can't quote their accuracy as ours. **Mitigation:** build our own small synthetic benchmark (Section 9) with known injected causes and **decoys**, and report our top-1 and top-3 on it.

### 4.3 Action: playbooks, routing, escalation
- `Playbook.match` is a small JSON DSL, e.g. `{"root_metric": "dosing_valve_lag", "direction": "up"}` or `{"root_tag": "supplier_delay"}`.
- Action text uses templates with evidence values ("Recalibrate valve V2; lag is 4.1 s against a 1.0 s normal").
- `est_impact_formula` gives cost per hour (e.g. `lost_units_per_h * unit_margin`), so incidents are ranked by money lost, not alarm count.
- Routing: walk up from the root metric's org node to the first holder of `approve_action`.
- Escalation: SLA per severity; on breach, move to the parent node, notify, and audit.
- Feedback loop (v1): store each verdict; show "playbook X resolved 4 of 5 similar incidents" (case-based). **Not** a trained model in the hackathon; say so honestly.

### 4.4 Explainer (LLM) with guardrails
1. Build the **evidence JSON**: metrics, numbers, chain, contributions, confidence, scope notes.
2. Prompt: "Narrate ONLY these facts; hedged language; ≤ 80 words."
3. **Validator:**
   - every metric name in the output must be in the payload
   - every number must match one in the payload (±rounding)
   - no causal edge that isn't in the chain
   - on failure, fall back to the **template** narrative
4. Provider chain behind an OpenAI-compatible client: Groq (free, no card) → Gemini Flash-Lite (free, with lower limits since the Dec 2025 cuts) → OpenRouter `:free` (50 requests/day) → local Ollama 3B (laptop only, 8 to 20 tokens/s) → template.
5. Cache responses by evidence hash, and add a `DEMO_MODE` flag that serves pre-generated explanations first, so the demo replays offline.

> **Self-critique:** "Why use an LLM at all if a template works?" Because NL explanations and "ask why" queries read well to judges and users. The risk is hallucination; LLMs invent causal edges about half the time in one audit. The validator plus template fallback means the LLM **can't change facts**, only wording. Also: Gemini's free tier trains on prompts outside the EU/UK, and Mistral's trains unless you opt out. **Use only synthetic or demo data with LLMs**, and say this in the privacy slide.

---

## 5. Access control design

```python
def can(user, capability, org_node) -> bool:
    return any(
        capability in g.role.capabilities and org_node.path.startswith(g.org_node.path)
        for g in user.grants
    )
```
- Applied **in the application layer** for every use case, and to **every SSE event** before it's sent.
- Queries are scoped by joining on `metric.org_node.path LIKE :scope || '%'`.
- **View-As:** sets `acting_as_id` and evaluates permissions as the target user. Audited. Only `admin` can use it, and **cannot act** (no approvals) while viewing as someone else.
- Optional defence in depth (product): Postgres row-level security on `path`.

> **Self-critique:** "Casbin is a real library; isn't hand-rolling security bad?" Normally yes. Here the model is two lines of logic. Casbin's subtree inheritance needs path `keyMatch` tricks anyway, and OpenFGA needs another server. **Decision:** hand-roll it **with a table-driven test suite** (every role × node × capability), and record "move to OpenFGA when we need relationship-based access (sharing, delegation)" as debt (TD-04).

---

## 6. API sketch (REST + SSE)

| Method | Path | Capability |
|---|---|---|
| POST | `/auth/login` | none |
| GET/POST | `/org/nodes`, `/roles`, `/grants` | `admin` |
| POST | `/sources` ; `POST /sources/{id}/upload` | `admin` |
| GET/PUT | `/graph` ; `POST /graph/edges/{id}/approve` | `view` / `edit_params` |
| GET | `/metrics/{id}/series?from&to` | `view` (scoped) |
| GET | `/incidents?status=` ; `GET /incidents/{id}` | `view` (scoped) |
| POST | `/incidents/{id}/actions` | `approve_action` |
| POST | `/incidents/{id}/feedback` | `view` |
| POST | `/view-as/{user_id}` ; `DELETE /view-as` | `admin` |
| GET | `/audit?export=csv` | `export` |
| GET | `/events` (SSE, `Last-Event-ID` replay) | auth; filtered |
| POST | `/sim/inject` (demo only, flag-gated) | `admin` |

SSE reliability:
- event IDs, plus a ring buffer of the last 500 events for replay
- a full snapshot on connect
- a 15 s heartbeat comment, so the connection stays alive
- the frontend uses `EventSource`, which reconnects automatically

---

## 7. Architecture decision records

### ADR-001: Hexagonal modular monolith
**Status:** Accepted · **Date:** 2026-12-01 · **Deciders:** team lead plus backend owner

**Context.** The product promise is "any data source." The hackathon needs speed. The team is small.

| Option | Complexity | Cost | Scalability | Familiarity |
|---|---|---|---|---|
| A. Plain layered monolith | Low | $0 | Medium | High |
| **B. Hexagonal modular monolith** | Low-Med | $0 | Med-High (modules can be split later) | Medium |
| C. Microservices | High | Needs several free hosts, each sleeping | High | Low |

**Decision:** B. **Trade-off:** a few extra interface files in exchange for a credible "plug in any source" story and testable core logic.
**Consequences:**
- Easier: adding connectors, unit-testing the core with fakes.
- Harder: a little more boilerplate.
- Revisit when a module needs independent scaling (detection workers, for example).

### ADR-002: Storage. DuckDB for time series, SQLite/Postgres for metadata
| Option | Pros | Cons |
|---|---|---|
| **DuckDB + SQLite (local), Neon PG (hosted meta)** | Embedded, fast analytics, $0, no card | DuckDB is a single writer (one writer process at a time); data lives on the ephemeral disk on Render |
| TimescaleDB on Tiger Cloud free | Real time-series database | Beta, ~750 MB, availability uncertain |
| Neon PG for everything | One database | Sleeps after 5 min idle; 1 GB cap; time-series queries slower to write |
| Supabase | Auth plus realtime included | Pauses after 7 days idle; 500 MB |

**Decision:** DuckDB (time series) + SQLAlchemy metadata on SQLite locally / Neon when hosted. Readings are **re-seeded on boot** from a deterministic generator, so the ephemeral disk doesn't matter for the demo.
**Revisit:** at product stage, switch to TimescaleDB or ClickHouse; the `TimeSeriesStore` port makes that swap cheap.

### ADR-003: Root cause uses a human-declared graph plus data validation, not automatic discovery
**Options:**
- A. Fully learned graph (PC/PCMCI/NOTEARS)
- **B. Declared + validated + suggested**
- C. No graph (flat BARO ranking)

**Evidence:** A is near random at scale and Tigramite is GPL. C works surprisingly well but can't explain a *chain* or cross-department paths.
**Decision:** B, with C (BARO) as a ranking signal *inside* B.
**Consequence:** onboarding needs a human to sketch the graph, so we add industry templates and LLM edge suggestions (approved by a human) to reduce that effort.

### ADR-004: Live transport is SSE, not WebSockets
- The traffic is server→client only, and writes go over REST.
- SSE reconnects natively, is native in FastAPI since 0.135, and is simpler behind proxies.
- **Revisit** if we add collaborative graph editing.

### ADR-005: LLM provider chain with validator and template fallback
- Avoid single-vendor risk: free tiers changed a lot in 2025-26 (GitHub Models retired, Cerebras and Gemini cut back).
- **Decision:** OpenAI-compatible client; Groq → Gemini Flash-Lite → OpenRouter free → template.
- **Never** a hard dependency for the demo.

### ADR-006: Authorization is an in-app capability × subtree check
Covered in Section 5. Rejected alternatives:
- Oso: deprecated in 2023.
- OPA: hard to learn.
- Permit.io: commercial.
- OpenFGA: an extra server; deferred.

### ADR-007: Frontend is React + React Flow + dagre + shadcn/ui + Recharts
- React Flow is MIT; Pro only adds examples and support.
- Rejected: Cytoscape/Sigma/G6, which are built for big analysis graphs, not small workflow DAGs; elkjs, which is EPL-2.0 and more complex, kept as a fallback for grouped sub-flows.
- Recharts for node sparklines; ECharts only for heavy detail charts.

### ADR-008: Hosting
**Decision:**
- Cloudflare Pages (FE; unlimited static bandwidth; Vercel Hobby is non-commercial only).
- Render free (BE; 512 MB, sleeps after 15 min, ~1 min to wake).
- Neon free (meta).
- **Local docker-compose is the primary demo path**; hosted is the shareable link.

**Rejected:**
- Fly.io: no free tier for new accounts.
- Railway: trial only.
- Cloud Run: needs a card.
- HF Spaces: free Docker status disputed in 2026.
- Render Postgres: deleted after 30 days.

**Action:** ping the backend 2 minutes before judging; record a backup video.

---

## 8. Tech-debt and risk register (design stage)

Scoring: Priority = (Impact + Risk) × (6 − Effort), each on a 1-5 scale.

| ID | Item | Type | Impact | Risk | Effort | **Priority** | Plan |
|---|---|---|---|---|---|---|---|
| TD-01 | **Overclaiming "auto-learned causality"** in the pitch | Product/arch | 5 | 5 | 1 | **50** | Reword now (ADR-003); show confidence bands |
| TD-02 | **Demo relies on free-tier uptime** (cold starts, LLM 429s) | Infra | 5 | 5 | 2 | **40** | Local compose, cached LLM output, warm-up ping, video |
| TD-03 | **Permission check missed on one endpoint or the SSE stream** → data leak in the demo | Security | 4 | 5 | 2 | **36** | Central `authorize()` dependency, plus table-driven tests and an SSE filter test |
| TD-04 | Hand-rolled authorization won't scale to delegation or sharing | Arch | 3 | 3 | 3 | 18 | Accept for now; OpenFGA later |
| TD-05 | **Synthetic data only**: judges may say "you faked it" | Product | 4 | 4 | 2 | **32** | Also load one public real dataset via CSV; publish the synthetic benchmark generator and its seed |
| TD-06 | Seasonal baseline needs history; cold-start metrics give false alarms | Code/ML | 3 | 4 | 2 | 28 | Warm-up period with no alerts plus a "learning" badge |
| TD-07 | DuckDB single writer while the ingest and detection loops run | Arch | 3 | 3 | 2 | 24 | One writer task; readers use a separate connection |
| TD-08 | DoWhy fit cost on large subgraphs | Perf | 2 | 3 | 2 | 20 | Limit to depth 4 / ≤ 15 nodes; cache the fitted model per graph version |
| TD-09 | Metadata on SQLite locally vs Postgres hosted (dialect drift) | Code | 2 | 3 | 2 | 20 | SQLAlchemy only, no raw SQL in metadata; one test run on Postgres |
| TD-10 | LLM privacy (free tiers train on prompts) | Compliance | 3 | 3 | 1 | 30 | Synthetic data only; template mode for "private" tenants |
| TD-11 | No multi-tenant isolation beyond `tenant_id` column | Arch | 2 | 2 | 4 | 8 | Product phase: schema or DB per tenant plus row-level security |
| TD-12 | Playbook DSL grows ad hoc | Code | 2 | 2 | 2 | 16 | Pydantic schema plus JSON Schema forms (rjsf) from day one |
| TD-13 | No observability of the platform itself | Infra | 2 | 2 | 2 | 16 | Structured logs + `/health` + timing middleware |
| TD-14 | Python version pinning conflicts (DoWhy < 3.14, River ≥ 3.11) | Dependency | 2 | 3 | 1 | 25 | Pin 3.12 and a lockfile (uv) |

**Remediation phases:**
- **Before coding:** TD-01, TD-14.
- **During the build:** TD-03, TD-06, TD-07, TD-12.
- **Final 6 hours:** TD-02, TD-05, TD-10.
- **After the hackathon:** TD-04, TD-11.

---

## 9. Testing and the demo benchmark

- **Unit (core, pure):**
  - robust z and k-of-n
  - grouper (cascade → 1 incident)
  - candidate selection and precedence
  - `can()` permission matrix (all role × node × capability combinations)
  - LLM validator (feed it hallucinated text and check it rejects)
- **Integration:** ingest → detect → incident → SSE, using `FakeClock` and the simulator; check that a manager's stream **never** contains out-of-scope events.
- **Synthetic RCA benchmark** (our credibility slide):
  - 3 graph templates (bakery line, retail supply chain, SaaS funnel)
  - 30 injected faults each, including **decoys** (pass-through nodes, correlated-but-not-causal series) and noise and seasonality
  - report top-1 and top-3 accuracy and false-alarm rate, against a flat-BARO baseline
- **Demo rehearsal:** `/sim/inject` with a fixed seed, run 10 times; it must pass 10 out of 10.

---

## 10. Build plan (48 h, 4 people; compress for 24 h)

| Phase | Hours | Backend/ML (2 people) | Frontend (1) | Pitch/data/QA (1) |
|---|---|---|---|---|
| 0. Setup | 0-3 | Repo, uv, FastAPI skeleton, ports, import-linter | Vite + shadcn + React Flow canvas | Pick scenario, write graph YAML, playbooks |
| 1. Data | 3-10 | Simulator + CSV adapter, DuckDB store, seed history | Graph canvas from `/graph`, sparkline nodes | Synthetic generator + fault injector |
| 2. What | 10-18 | Baseline, robust z, k-of-n, grouper, SSE | Live updates, anomaly highlight on nodes | Public CSV dataset mapping |
| 3. Why | 18-28 | Candidates, precedence, BARO, DoWhy attribution, confidence | Why panel: chain, contribution bars, evidence charts | Benchmark harness |
| 4. Action | 28-34 | Playbooks, routing, escalation, audit hash chain | Incident inbox, approve button, audit view | Write impact formulas |
| 5. Access | 34-40 | `can()`, scoped queries, SSE filter, View-As | Role switcher, scoped UI | Permission test matrix |
| 6. Explain | 40-43 | LLM chain + validator + cache | NL narrative card | Prompt tuning |
| 7. Harden | 43-48 | Deploy, warm-up, fallback | Polish, empty/loading states | Rehearse ×10, video, slides |

**Cut list if behind**, cutting in this order:
1. ECOD multivariate
2. Edge suggestions
3. Hosted deployment (demo locally)
4. LLM (use the template)
5. Escalation timer

**Never cut:** inject → one incident → correct root cause → scoped View-As.

---

## 11. Demo script (3 minutes)
1. CEO view: org tree, a cross-department graph (Supplier → Inventory → Orders → Revenue, plus a production line), everything green.
2. Inject "supplier shipment delay".
3. Nodes turn amber then red in sequence. **One** incident appears, not four.
4. Why panel: chain *supplier delay (71%) → stock-out → orders ↓ → revenue ↓ 9%*, confidence **High**, evidence charts, a "consistent with" narrative.
5. Action: "Expedite PO #… / switch to backup supplier", routed to the Procurement Manager, with the estimated cost per hour shown.
6. View As Sales Manager: they see the revenue drop and *"root cause is outside your scope (Procurement); escalated."* That's the differentiator.
7. View As Procurement Manager: approves the action. The audit log updates; the CEO sees the full trail.
8. One slide with benchmark top-1 and top-3 against the baseline. Close.

---

## 12. Competitive position (what to claim and what not to)
- **The market reality:** standalone "why did my metric change" startups were mostly acquired or shut down (Sisu → Snowflake, Anodot → Glassbox 2025, AWS Lookout for Metrics shut down Oct 2025). The capability now sits *inside* big BI tools (Tableau Pulse, ThoughtSpot, Power BI).
- **Claim:**
  - (1) causal chains across departments over an explicit, editable graph
  - (2) alerts on the root cause, with downstream symptoms suppressed
  - (3) explanations and escalation that follow the org hierarchy
  - (4) an open-source, $0 stack small and mid-size companies can run
- **Don't claim:** "first anomaly detection," "AI discovers causality automatically," or "Gartner decision intelligence." Gartner's category means decision modelling and automation; say *"metric root-cause intelligence"* instead.
- **Prepare for the Q&A question "Why wouldn't Tableau just add this?"** Answer: they analyse single-metric breakdowns inside one dataset; cross-system causal graphs plus org-aware routing is a workflow product, not a chart feature.

---

## 13. What I'd revisit as it grows
- Detection workers move out as a separate service with a queue (Redis Streams or NATS) once there are 10k+ metrics.
- TimescaleDB or ClickHouse replaces DuckDB; Kafka or MQTT ingestion for real streaming.
- OpenFGA for relationship-based access; Postgres row-level security; SSO via OIDC.
- Learn playbook effectiveness from feedback (contextual bandit); calibrate confidence against labelled incidents.
- Per-tenant model tuning; Chronos-style foundation models on a GPU tier.
- Connector marketplace (Airbyte-compatible sources) to make "any data" real at scale.

---

## 14. Open questions for the team
1. Team size and hackathon length? (They change the cut list.)
2. Is there a mandated theme or dataset at the hackathon?
3. Does anyone have React Flow or FastAPI experience? (It affects who owns what.)
4. Which public real dataset will we use for credibility (retail sales, supply chain, a manufacturing sensor set)?
