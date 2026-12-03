# Kairo v2 system design

Status: accepted for implementation, December 2026. Supersedes `docs/system-design.md` (the hackathon plan).
Evidence: `docs/research/reports/Customizable multi tenant platform design.md`. Decisions with alternatives are
recorded in `docs/architecture/adr/`.

## 1. What Kairo is

Kairo is a platform that companies run their operations on. A company (a **tenant**) signs up, models its
organisation (departments, teams, people), connects its numbers, and gets:

1. **Detection and explanation.** When a number moves, Kairo traces the change through the company's
   cause-and-effect map to where it started, says how sure it is, and routes the fix to whoever owns the cause.
   Every explanation is built only from what the reader may see.
2. **A workspace the company shapes itself.** Every page, including the ones Kairo ships, is a document the
   company can edit: add pages and sections, add, move and resize blocks, set its name, logo and brand colour.
3. **Its own models in the loop.** A company's data scientists push forecasts, risk scores and anomaly flags into
   Kairo (or let Kairo call their endpoint); those become series that pages and analysis use.

Kairo (the company) operates the platform: provisioning, health, limits, support. It does not read tenant data.
Support access exists only when a tenant approves it, is time-boxed and read-only, and is written to the tenant's
own audit log.

### Actors

| Actor | Examples | Needs |
|---|---|---|
| Tenant owner / admin | CEO, COO, IT admin | Set up company, people, roles, branding, data sources; see everything |
| Unit manager | Head of Sales, Procurement lead | See their unit and below, act on problems they own, confirm links on their side |
| Analyst / editor | Finance analyst, data scientist | Build pages, register models, read data in scope |
| Viewer | Support agent | Read pages and problems in scope |
| Operator (Kairo staff) | Platform engineer, support | Tenant lifecycle, health, limits; data only via an approved support grant |

### Functional scope of v2.0

| Area | In v2.0 | Later |
|---|---|---|
| Identity | Email + password, server-side sessions, invitations, password reset tokens, sign-out everywhere | SSO (OIDC/SAML via broker), SCIM, MFA |
| Organisation | Org-unit tree, members, groups-free model (units act as groups) | Groups, attribute rules |
| Access | Permission catalog, built-in roles, custom roles (clone + edit), role assignment at a unit, page sharing grants, "why can X see Y", read-only view-as (admin, audited) | OpenFGA backend |
| Metrics | Metric registry, causal map with per-side confirmation, data-suggested links | dbt semantic-model import |
| Data | Ingest API (push, API keys), CSV import with column mapping, sandbox simulator with replay and live fault injection | dlt connectors, Postgres/warehouse pull |
| Problems | Detection, grouping, root cause, narratives, owner, SLA, escalation, acknowledge/approve/resolve, feedback | On-call schedules, external paging |
| Pages | Page documents, block registry, edit mode with drag/resize and keyboard alternative, draft/publish, version history, shipped defaults with reset | Custom (iframe) blocks |
| Models | Model registry, push predictions, prediction series in blocks | Outbound signed calls via egress proxy, hosted ONNX |
| Branding | Name, logo (raster), seed colour with contrast-checked ramp | Custom domains, email templates |
| Audit | Per-tenant hash-chained log, visible to tenant admins, export | External sink |
| Control plane | Operator console: tenants, plans, limits, suspend/resume, aggregate usage, support-access requests | Billing |

## 2. Non-functional requirements

| Concern | Target for v2.0 |
|---|---|
| Tenants | 1–500 per deployment; design does not assume fewer |
| Data volume | Up to ~200 metrics per tenant, 1-minute to 1-day granularity, ~5M readings per tenant per year |
| Latency | API p95 < 300 ms for reads; problem detection within one feed step of the data arriving |
| Availability | Single region; API stateless and horizontally scalable; one worker leader at a time |
| Security | OWASP ASVS L2 as checklist; deny-by-default authorization; tenant isolation enforced twice (application + Postgres RLS); no tenant code execution |
| Privacy | Operators have no standing data access; every operator action on a tenant is in that tenant's audit log |
| Accessibility | WCAG 2.2 AA, including keyboard alternatives for drag and resize |
| Operability | One container image, two process types (api, worker), Postgres; structured logs with tenant and request ids; health and readiness endpoints |

## 3. High-level architecture

```
                 Browser (React SPA, served by the api process)
                       │  HTTPS: /api/v1 (JSON)   /api/v1/stream (SSE)
                       ▼
 ┌───────────────────────────── api process (FastAPI, N replicas) ─────────────────────────────┐
 │ http adapters: routers per context · session/CSRF · tenant context · problem details        │
 │ ───────────────────────────────────────────────────────────────────────────────────────────  │
 │ application services (one package per bounded context, public interface only)              │
 │  identity · tenancy · access · metrics · ingest · problems · pages · models · audit ·        │
 │  simulation · control                                                                        │
 │ ───────────────────────────────────────────────────────────────────────────────────────────  │
 │ analytics engine (pure: detection, rca, link validation, explanation)  ← unchanged core       │
 └───────────────┬───────────────────────────────────────────────┬─────────────────────────────┘
                 │ SQL (SQLAlchemy Core, psycopg 3)               │ LISTEN kairo_events
                 ▼                                               │
        ┌──────────────────────┐   NOTIFY kairo_events  ┌────────┴───────────────┐
        │ PostgreSQL 16        │◀───────────────────────│ worker process (1 leader│
        │ control + tenant data│                        │ via advisory lock)      │
        │ RLS on tenant tables │───────────────────────▶│ feeds · analysis ·      │
        └──────────────────────┘   SQL                  │ escalation · cleanup    │
                                                        └─────────────────────────┘
```

* **api** serves the SPA and the JSON API, opens SSE streams, and never runs long work in a request.
* **worker** owns time: it advances sandbox feeds, runs detection when new readings land, escalates overdue
  problems, expires sessions and invitations. A Postgres advisory lock elects one leader; extra workers wait.
* **Postgres** is the only stateful service. Events flow worker → api through `NOTIFY` (payload: tenant id, event
  type, ids); the api fans out to its SSE subscribers after re-checking permissions per subscriber.
* In development `kairo dev` runs api + worker in one process and starts an embedded Postgres (pgserver) when no
  `KAIRO_DATABASE_URL` is given. Production runs `api` and `worker` as separate containers.

## 4. Bounded contexts and code layout

Modular monolith (ADR-001). Each context is a package with the same internal shape; contexts call each other only
through `service.py`. Ports exist only at real seams (ADR-001): reading storage, explainer (LLM), mailer, model
caller, clock, password hasher.

```
backend/src/kairo/
  analytics/          pure engine (moved from core/): detection, rca, validation, graph, explain, incidents grouping
  shared/             config, db (engine, tenant transaction), errors, ids, clock, events (outbox → NOTIFY), pagination
  identity/           users, credentials, sessions, invitations, password reset
  tenancy/            tenants, branding, org units, plans/limits
  access/             permission catalog, roles, assignments, page grants, policy (check / filter / explain)
  metrics/            metric definitions, causal links, link confirmation, link suggestion jobs
  ingest/             readings write path, API keys, CSV import, reading store port + Postgres adapter
  simulation/         business causal simulator, scenario library, feeds (replay clock), fault injection, ground truth
  problems/           detection runs, problems (incidents), actions, SLA/escalation, narratives, feedback
  pages/              page documents, versions, block catalog (schemas), shipped defaults, migrations
  models/             model registry, prediction ingest, prediction series
  audit/              per-tenant hash chain, export, verification
  control/            operator accounts, tenant lifecycle, usage aggregates, support-access grants
  http/               FastAPI app factory, routers (one per context), auth dependencies, SSE
  worker/             leader election, job loop
  cli.py              kairo dev | api | worker | migrate | seed-demo | create-operator
```

Inside a context: `domain.py` (dataclasses, rules, no I/O), `repository.py` (SQL), `service.py` (use cases,
transactions, authorization calls), `schemas.py` (Pydantic API models). Import rules enforced by import-linter:

1. `analytics` imports nothing from Kairo except itself (unchanged contract).
2. `domain` modules import no framework, database or HTTP package.
3. Contexts depend on each other only via `<context>.service` (independence contract with explicit allowances).
4. `http` depends on services and schemas, never on repositories.

## 5. Data model

All tenant tables carry `tenant_id uuid not null`, have RLS enabled and forced, and are scoped by the policy
`tenant_id = (select current_setting('kairo.tenant_id')::uuid)`. The app connects as `kairo_app` (not owner,
no `BYPASSRLS`); migrations run as `kairo_owner`. Control tables (tenants, operators, support grants, usage)
are not under tenant RLS and are reachable only through the control context (ADR-003).

```
-- control plane
tenant(id, slug unique, name, status[active|suspended|deleting], plan, mode[live|sandbox], created_at)
tenant_limits(tenant_id, max_members, max_metrics, max_pages, max_readings_per_day)
operator(id, email unique, name, password_hash, created_at, disabled_at)
support_grant(id, tenant_id, operator_id, reason, scope[read], requested_at, decided_at, decided_by, status, expires_at)
usage_daily(tenant_id, day, readings, api_calls, storage_bytes, members)      -- aggregates only

-- identity (tenant scoped)
user(id, tenant_id, email, name, title, status[invited|active|disabled], password_hash, created_at, last_seen_at)
   unique(tenant_id, lower(email))
session(id_hash, tenant_id, user_id, created_at, expires_at, last_used_at, ip, user_agent, view_as_user_id null)
invitation(id, tenant_id, email, token_hash, role_id, org_unit_id, invited_by, expires_at, accepted_at)
password_reset(token_hash, tenant_id, user_id, expires_at, used_at)

-- tenancy
branding(tenant_id pk, display_name, logo_asset_id, seed_color, updated_at)
asset(id, tenant_id, kind, content_type, bytes, sha256)            -- logos; raster only, size-capped
org_unit(id, tenant_id, parent_id, name, path text "/root-id/child-id/", created_at)  unique(tenant_id, parent_id, lower(name))

-- access
role(id, tenant_id null=built-in, key, name, description, based_on, created_at)
role_permission(role_id, permission)                                 -- permission ∈ catalog (code constant)
role_assignment(id, tenant_id, user_id, role_id, org_unit_id, granted_by, created_at, expires_at)
page_grant(id, tenant_id, page_id, principal_kind[user|org_unit|tenant], principal_id, level[view|edit])

-- metrics
metric(id, tenant_id, key, name, unit, org_unit_id, kind[source|model], direction[up_good|down_good|neutral],
       aggregation[sum|mean|last], value_per_unit, granularity_seconds, created_at, archived_at)
link(id, tenant_id, src_metric_id, dst_metric_id, lag_min, lag_max, status[proposed|approved|rejected],
     provenance[declared|data_suggested], validation, p_value, coef, created_at)
link_side(link_id, tenant_id, org_unit_id, confirmed_by, confirmed_at)

-- data
reading(tenant_id, metric_id, ts timestamptz, value double precision, source_id)   pk(tenant_id, metric_id, ts)
source(id, tenant_id, kind[api|csv|simulator|model], name, mode[live|sandbox], created_at, last_seen_at)
api_key(id, tenant_id, source_id, prefix, secret_hash, scopes, created_by, created_at, revoked_at)
feed(id, tenant_id, source_id, scenario_key, seed, sim_start, sim_now, step_seconds, speed, status[running|paused])
injected_fault(id, tenant_id, feed_id, fault_key, metric_id, at, params, created_by)    -- ground truth

-- problems
problem(id, tenant_id, status, opened_at, updated_at, resolved_at, target_metric_id, root_metric_id,
        confidence, evidence jsonb, narrative, narrative_source, owner_org_unit_id, owner_user_id,
        due_at, escalation_level, action jsonb)
problem_metric(problem_id, tenant_id, metric_id, onset, z, delta_pct, kind)
problem_event(id, tenant_id, problem_id, at, actor_id, kind[opened|acknowledged|action_approved|escalated|
              resolved|feedback], payload jsonb)

-- pages
page(id, tenant_id, slug, title, icon, nav_order, default_key null, based_on_default_version, owner_id,
     visibility[private|shared|tenant], published_version, draft jsonb, draft_version int, updated_at)
page_version(page_id, tenant_id, version, document jsonb, schema_version, published_by, published_at)

-- models
model(id, tenant_id, key, name, kind[forecast|risk_score|anomaly], target_metric_id, owner_org_unit_id,
      version, source_id, created_by, created_at, archived_at)
prediction(tenant_id, model_id, model_version, ts, entity_id, yhat, lower, upper, score, flag)

-- audit
audit_entry(tenant_id, seq, at, actor_kind[user|operator|system], actor_id, acting_as_id, verb, object_type,
            object_id, payload jsonb, prev_hash, hash)   pk(tenant_id, seq)

-- events
outbox(id bigserial, tenant_id, type, payload jsonb, created_at)   -- written in the business transaction,
                                                                   -- relayed to NOTIFY by a trigger
```

Readings live in Postgres (ADR-002) with a composite primary key that doubles as the series index, and
partitioning by month once volumes justify it. Analysis loads a window into numpy; nothing analytical runs in SQL.

## 6. Authorization

One policy module, `access.policy`, is the only place that decides (ADR-004).

* **Permission catalog** (code constants): `org.view`, `members.manage`, `roles.manage`, `branding.manage`,
  `sources.manage`, `metrics.view`, `metrics.manage`, `links.decide`, `problems.view`, `problems.act`,
  `pages.view`, `pages.edit`, `pages.publish`, `pages.manage_defaults`, `models.manage`, `audit.view`,
  `audit.export`, `support.approve`, `sandbox.control`.
* **Scope.** A role assignment is `(user, role, org_unit)`. It applies to the unit and every unit below it
  (`path like ancestor.path || '%'`). Root-only permissions (members, roles, branding, sources, audit, support, sandbox) are
  effective only from an assignment at the root unit; the role editor refuses to save such a role for a unit
  scope.
* **Built-in roles**: Owner (all, root), Admin (all but ownership transfer), Manager (view + act + links +
  pages.edit in scope), Analyst (view + pages.edit + models.manage in scope), Viewer (view in scope).
  Tenants clone a built-in role to make a custom one.
* **Resources.** Metrics, links, problems and models belong to an org unit; visibility = `metrics.view` (or
  `problems.view`) on that unit. Pages have an owner, a visibility and grants; a page is visible if the user owns
  it, it is tenant-visible and the user has `pages.view` anywhere, or a grant matches the user or one of their
  units' ancestors.
* **Decisions.** `check(principal, permission, resource) -> Allow | Deny(reason)`; `visible_units(principal,
  permission) -> set[unit_id]` used as a SQL filter for lists; `explain(principal, permission, resource) ->
  [assignment or grant that allowed it]` for the "why can X see Y" screen.
* **HTTP.** Every route declares `require(...)`; a test enumerates routes and fails if one lacks a policy
  dependency. Invisible resources → 404; visible but not allowed → 403.
* **Redaction.** A problem whose cause lies outside the reader's scope is returned with the cause replaced by
  `{hidden: true, org_unit: name}` and narrative regenerated from the redacted evidence (existing behaviour,
  kept).
* **View as.** Admins may view as another member. The session carries `view_as_user_id`; every mutating route
  refuses while it is set; start and end are audited.

## 7. Pages and blocks

A page is a JSON document validated by Pydantic (ADR-005):

```json
{
  "schema_version": 1,
  "variables": [{"id": "unit", "kind": "org_unit", "default": null},
                {"id": "range", "kind": "time_range", "default": "7d"}],
  "blocks": {
    "b1": {"type": "kpi", "version": 1, "title": "Revenue", "config": {"metric": "revenue", "compare": "previous"}},
    "b2": {"type": "timeseries", "version": 1, "title": "Orders vs forecast",
           "config": {"series": [{"metric": "orders"}, {"model": "orders_forecast"}], "range": "$range"}}
  },
  "layout": {"kind": "sections", "items": [
    {"id": "s1", "title": "Today", "layout": {"kind": "grid", "columns": 12,
      "items": [{"block": "b1", "x": 0, "y": 0, "w": 3, "h": 2}, {"block": "b2", "x": 3, "y": 0, "w": 9, "h": 4}]}}
  ]}
}
```

* **Block registry.** Each block type defines, in one place on the server, a Pydantic config model (exported as
  JSON Schema at `GET /api/v1/blocks`), default and minimum size, and the variables it consumes. The frontend
  registry maps the same type to a lazily loaded view component and builds the settings panel from the schema.
  v2.0 blocks: `kpi`, `timeseries`, `problems`, `trace` (one problem), `department_status`, `text` (Markdown,
  sanitised), `model_series`. Later: `bar`, `table`, `cause_map`, `links_review`, `clients`. Unknown types render a placeholder and keep their config.
* **Data binding** is declarative: blocks name metrics or models by key and reference page variables by id. No
  expressions. Every block fetches through the normal API, so authorization applies per block and per viewer.
* **Lifecycle.** Edit mode writes `draft` with optimistic locking on `draft_version` (409 on conflict). Publish
  snapshots the draft into `page_version`; viewers read only the published version. Restore copies an old version
  into the draft. Last 50 versions kept.
* **Shipped defaults** (Overview, plus templates for new pages) are code constants with a `default_version`.
  Problems and the cause map are fixed screens (critique 1). A tenant has no row until it edits one (copy-on-write, records
  `based_on_default_version`); when Kairo ships a newer default the page shows "Kairo updated this page" with
  preview, reset or keep. System screens that are not content (sign-in, settings forms, members admin, audit) are
  fixed screens, not pages.
* **Migrations** are ordered pure functions per `schema_version` and per block `version`, run on read and
  persisted on next save, each with a fixture test.

## 8. Data ingestion, sandbox and replay

* **One write path.** `ingest.service.write_readings(tenant, source, rows)` validates metric keys, units and
  timestamps, enforces the daily limit, upserts into `reading`, updates `source.last_seen_at`, and appends an
  outbox event `readings.written {metrics, from, to}`. CSV import, the push API, model predictions and the
  simulator all use it.
* **Push API.** `POST /api/v1/ingest/readings` with `Authorization: Bearer kk_live_…` or `kk_test_…`
  (API key; secret shown once, stored as hash; prefix identifies mode). Body ≤ 1 MB, ≤ 10 000 rows, timestamps
  within [-400 days, +1 day]. Idempotent by primary key (upsert).
* **Simulator** (ADR-006). A business structural causal model: a scenario (YAML) declares metrics, org units,
  causal edges with lags and coefficients, root-series generators (trend, weekly and yearly seasonality, noise,
  holidays) and a fault library (level shift, drift, spike, variance change, broken edge, missing data, unit
  change, tracking outage). Generation is deterministic from `(scenario, seed)`.
* **Feeds (paper trading).** A sandbox tenant has a feed with a simulated clock. The worker advances each running
  feed by `step_seconds × speed` per wall second, generates exactly the readings up to the new simulated time
  (never ahead) and writes them through the ingest path. Admins can pause, resume, change speed, jump forward and
  inject a fault "now"; each injection records ground truth so the platform can show whether detection and root
  cause got it right.
* **Sandbox labelling.** Tenant `mode = sandbox` → persistent banner with the simulated clock, `kk_test_` keys,
  outbound notifications disabled, exports watermarked.
* **Analysis trigger.** The worker consumes `readings.written` events per tenant (debounced) and runs detection on
  the affected metrics' windows, then grouping, root cause and narratives, writing problems and problem events.

## 9. Customer models

* **Register** a model: key, name, kind (forecast, risk score, anomaly), target metric (optional), owner unit.
  Registration creates a source and a `kk_` key restricted to `predictions:write` for that model.
* **Push** predictions: `POST /api/v1/models/{key}/predictions` with rows
  `{ts, entity_id?, yhat?, lower?, upper?, score?, flag?, model_version}`, validated per kind.
* Forecast and score models also expose a derived metric (`model:<key>`) so pages, detection and the cause map can
  use them like any other series.
* Outbound calls to customer endpoints (Kairo Model Contract v1, signed, through an egress proxy) are designed in
  the research report and deferred; no tenant code ever runs inside Kairo.

## 10. API

REST under `/api/v1`, JSON, RFC 9457 problem details for errors, cursor pagination for lists that grow
(readings, problems, audit), `Idempotency-Key` honoured on POSTs that create jobs or imports.

| Area | Endpoints (abridged) |
|---|---|
| Auth | `POST /auth/signup` (new tenant + owner), `POST /auth/login {email, password, tenant?}` (returns a company choice when the credentials match several), `POST /auth/logout`, `GET /auth/session`, `POST /auth/invitations/{token}/accept`, `POST /auth/password-reset`, `POST /auth/password-reset/{token}` |
| Tenant | `GET/PATCH /tenant`, `GET/PUT /tenant/branding`, `POST /tenant/logo` |
| Org & people | `GET/POST /org-units`, `PATCH/DELETE /org-units/{id}`, `GET /members`, `POST /members/invitations`, `PATCH /members/{id}`, `GET /members/{id}/access`, `POST/DELETE /members/{id}/assignments` |
| Roles | `GET /permissions`, `GET/POST /roles`, `PATCH/DELETE /roles/{id}` |
| Access | `GET /access/me` (effective permissions by unit), `GET /access/explain?user=&permission=&resource=` , `POST/DELETE /view-as` |
| Metrics | `GET/POST /metrics`, `PATCH /metrics/{id}`, `GET /metrics/{id}/series?from=&to=&step=`, `GET /links`, `POST /links`, `POST /links/{id}/confirm`, `POST /links/{id}/reject`, `POST /links/suggest` |
| Data | `GET/POST /sources`, `POST /sources/{id}/keys`, `DELETE /keys/{id}`, `POST /imports/csv/preview`, `POST /imports/csv`, `POST /ingest/readings` (API key) |
| Sandbox | `GET /sandbox/feed`, `PATCH /sandbox/feed {status, speed}`, `POST /sandbox/feed/jump`, `GET /sandbox/faults`, `POST /sandbox/faults`, `GET /sandbox/ground-truth` |
| Problems | `GET /problems?status=&cursor=`, `GET /problems/{id}`, `POST /problems/{id}/acknowledge`, `POST /problems/{id}/approve`, `POST /problems/{id}/resolve`, `POST /problems/{id}/feedback`, `GET /problems/{id}/compare?users=` |
| Pages | `GET /pages` (nav), `POST /pages`, `GET /pages/{slug}` (published, or draft with `?draft=1` for editors), `PUT /pages/{id}/draft` (If-Match), `POST /pages/{id}/publish`, `GET /pages/{id}/versions`, `POST /pages/{id}/restore/{v}`, `POST /pages/{id}/reset`, `DELETE /pages/{id}`, `GET/PUT /pages/{id}/grants`, `GET /blocks` |
| Models | `GET/POST /models`, `PATCH /models/{id}`, `POST /models/{key}/predictions` (API key), `GET /models/{id}/predictions` |
| Audit | `GET /audit?cursor=`, `GET /audit/verify`, `GET /audit/export` |
| Support | `GET /support-grants`, `POST /support-grants/{id}/approve`, `POST /support-grants/{id}/deny`, `POST /support-grants/{id}/revoke` |
| Stream | `GET /stream` (SSE; session cookie; events filtered per viewer) |
| Control (operators, separate cookie and origin path `/api/control`) | `POST /control/login`, `GET /control/tenants`, `POST /control/tenants`, `PATCH /control/tenants/{id}` (plan, limits, status), `GET /control/tenants/{id}/usage`, `POST /control/tenants/{id}/support-requests` |
| Health | `GET /health/live`, `GET /health/ready` |

The TypeScript client types are generated from the OpenAPI document (`openapi-typescript`); CI fails if the
generated file is stale.

## 11. Sessions and request security

* Session token: 32 random bytes in an `HttpOnly; Secure; SameSite=Lax; Path=/api` cookie (`kairo_session`);
  the database stores only its SHA-256. Idle timeout 12 h, absolute 7 days; rotated on login and privilege
  change; "sign out everywhere" deletes all rows for the user.
* CSRF: unsafe methods require `Origin` (or `Sec-Fetch-Site: same-origin`) to match the configured site origin.
* Passwords: argon2id (`argon2-cffi`), minimum 10 characters, checked against a small breached-password list;
  login throttled per IP and per account; generic error messages.
* Tenant context: resolved from the session, never from the URL or a header; the request opens one transaction
  and runs `select set_config('kairo.tenant_id', $1, true)`.
* Headers: CSP without inline scripts, HSTS (production), `nosniff`, `frame-ancestors 'none'`,
  `Referrer-Policy: no-referrer`.
* Uploads: CSV ≤ 10 MB parsed server-side, never stored raw; logos PNG/JPEG/WebP ≤ 512 KB, re-encoded.
* Text blocks: Markdown rendered with a strict allow-list (no HTML passthrough).

## 12. Live updates

The worker and api write events to `outbox` inside business transactions; a trigger calls
`pg_notify('kairo_events', id)`. Each api replica holds one LISTEN connection, loads the event, and delivers it to
SSE subscribers of that tenant whose permissions cover the event's resource. Events: `readings.written`,
`problem.opened|updated|resolved`, `link.changed`, `page.published`, `feed.changed`, `member.changed`. Clients use
events to invalidate TanStack Query caches rather than as data sources, so a missed event is repaired by refetch.
SSE reconnects with `Last-Event-ID` (outbox id).

## 13. Control plane

Operators sign in at `/control` with operator accounts (separate table, separate cookie). They can create tenants,
change plan and limits, suspend, resume and schedule deletion, and see aggregate usage (`usage_daily`) and health
(feed status, ingest lag, last error). They cannot call tenant APIs. To help a tenant they file a support request;
a tenant admin with `support.approve` approves it for a fixed duration; the operator then receives a read-only
session in that tenant flagged `actor_kind = operator`; every request under it is audited in the tenant's log;
expiry or revocation ends it.

## 14. Deployment

* Image: multi-stage (Node build → Python/uv), non-root, `kairo api` or `kairo worker` as the command.
* `docker-compose.yml`: `db` (postgres:16), `migrate` (one-shot `kairo migrate`), `api`, `worker`.
* Config by environment: `KAIRO_DATABASE_URL`, `KAIRO_SECRET_KEY`, `KAIRO_SITE_ORIGIN`, `KAIRO_ENV`,
  `KAIRO_SEED_DEMO`, mail settings, optional LLM keys.
* Migrations: Alembic, run by `kairo migrate` as the owner role; the app role is created by the first migration.
* Observability: JSON logs with `request_id`, `tenant_id`, `user_id`; `/health/ready` checks the database and
  worker heartbeat; OpenTelemetry hooks left as a later addition.

## 15. Scale and what to revisit

| Pressure | First response | Later |
|---|---|---|
| Readings table growth | Monthly partitions, BRIN on ts | ClickHouse or DuckLake behind the reading-store port |
| Worker throughput | Shard tenants across workers by `hash(tenant_id)` with per-shard advisory locks | Dedicated queue (Procrastinate/Arq) |
| SSE fan-out | One LISTEN per replica | Redis pub/sub |
| Authorization complexity | Postgres model + policy module | OpenFGA behind the same interface |
| Enterprise buyers | Lockbox + audit | Per-tenant keys with customer-held KMS, SSO/SCIM, custom domains |

## 16. Delivery in vertical slices

Each slice ends with a usable product, tests and docs (critique 1):

1. **Foundation**: database, migrations, RLS, tenancy, identity, sessions, access policy, audit; app shell, sign-in,
   sign-up with a sample company.
2. **Data and analysis**: metrics, readings, simulator feeds, worker detection → problems, SSE; Overview, Problems,
   Problem page, Cause map, sandbox controls.
3. **People and access**: members, invitations, departments, roles, access explainer, view-as.
4. **Pages**: documents, block registry, editor, publish, versions, templates, sharing.
5. **Data in**: CSV import, API sources and keys, connections review, models and predictions.
6. **Settings and control**: branding with generated ramp, audit screen, support access, operator console; Docker,
   CI, docs.

## 17. Trade-offs made explicitly

* **Postgres for readings instead of per-tenant DuckDB.** Gives one store, one isolation mechanism (RLS),
  transactions with problems and outbox, and readable from every api replica. Costs analytical speed at large
  volumes; acceptable at the stated scale and isolated behind a port.
* **In-house worker loop instead of a job queue.** Fewer moving parts; the work is periodic and per tenant.
  Costs retries and visibility a queue would give; revisit when jobs diversify.
* **Server-side sessions instead of JWT.** Revocation, view-as and support grants are simple. Costs a lookup per
  request (indexed, cached per request).
* **No tenant code anywhere.** Blocks, layouts, branding and models are data. Costs flexibility that some
  low-code tools offer; buys isolation, upgradability and a short security review.
* **Rebuild the product layer, keep the engine.** The analytics engine is tested and benchmarked; the product
  layer (single in-memory platform object, YAML users, per-process state) cannot meet the requirements above.
