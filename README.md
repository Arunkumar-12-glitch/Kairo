# Kairo

> **What changed, why, and who should act, explained to each person within what they are allowed to see.**

When a number a company cares about drops, the person who notices is rarely the person who can fix it, and the
cause usually sits in a department they cannot see. Kairo traces the change back to the department where it
started, explains it to each person from their own view, and sends the fix to whoever can act.

It is not built for one sector. A company is a template (departments, people, metrics, the links between them,
playbooks) or a CSV export of its own numbers. Two demo companies ship with it: **Acme Foods**, a food producer,
and **Northstar Cloud**, a B2B software company.

---

## How it works

| Step | What Kairo does |
|---|---|
| **Notice** | Checks every metric against its own seasonal baseline (robust z-score) and a drift detector, and groups related changes into one problem. |
| **Explain** | Walks the cause-and-effect map upstream, keeps causes whose onset comes first and whose size fits each link, and ranks them by how much of the change they explain, with a confidence level. |
| **Scope** | Builds every answer for the viewer. A hidden cause is named only by its department ("the cause is in Procurement, outside your view"). |
| **Act** | Recommends a fix from the playbooks, assigns it to the unit that owns the cause, escalates if the deadline passes, and records every step in a hash-chained audit log. |

### The map is owned by people

Kairo only traces causes along links that every department involved has confirmed. It **suggests** links from the
data (conditional Granger tests, corrected for testing many pairs, added one at a time so indirect and
shared-cause links drop out), and each department **confirms its own side** without seeing the other side's numbers.
Confirmed links are re-tested; ones the data stops supporting are flagged for review.

### Bring your own data

Upload a CSV with a timestamp and numeric columns. Kairo previews it, guesses a department for each column, and
creates a private workspace with suggested links. Confirm them, start the replay, and Kairo watches the data as if
it were arriving live.

### Example (from the sample file)

```
Revenue ($) fell 28%                                    High confidence
  └── Paid orders −29%
        └── Checkout success (%) −7.8%
              └── Payment errors +153%   ← cause, in Engineering (100% of the change)

Action → "Investigate Payment errors"  → owner: Engineering
The Finance lead sees: "the cause is in Engineering, outside your view", and no Engineering numbers.
```

---

## Quick start

### Docker

```bash
echo "KAIRO_SECRET=$(openssl rand -hex 32)" > .env
docker compose up --build
```

Open **http://localhost:8000**. Deployment settings: [`docs/deploy.md`](docs/deploy.md).

### Development

Prerequisites: Python 3.12 or 3.13 with [uv](https://docs.astral.sh/uv/), Node.js 22.

```bash
cd backend && uv sync && uv run uvicorn kairo.main:app --reload     # API on :8000, docs at /docs
cd frontend && npm install && npm run dev                           # app on :5173
```

Pick a company and a person; demo accounts use the password `demo`. As the CEO, choose **Simulate** to start a
fault. The 3-minute walk-through is in [`docs/demo-script.md`](docs/demo-script.md).

An optional `GROQ_API_KEY`, `GEMINI_API_KEY` or `OPENROUTER_API_KEY` lets a language model rephrase explanations.
It may only restate the analysis's facts and is checked against them; a template is used otherwise.

### Checks

```bash
cd backend && uv run pytest && uv run lint-imports
uv run python scripts/benchmark.py --faults 100 --normal 50
cd frontend && npx oxlint src && npm run build
```

CI runs all of these, then builds the container and checks it serves the app and the API.

---

## Accuracy

`scripts/benchmark.py` injects random faults into a simulated company and checks whether Kairo names the right
cause first.

`--faults 100 --normal 50`, seed 1:

| | Standard | Hard (near-simultaneous onsets, amplifying links) |
|---|---|---|
| Kairo, right cause first | 84% | 69% |
| …counting "started in this metric itself" as right | 97% | 77% |
| Baseline: biggest change first | 95% | 54% |
| Baseline: earliest change first | 97% | 65% |
| Right when confidence is High or Medium | 100% (84 cases) | 100% (69 cases) |
| Right when confidence is Low | 0% (13) | 0% (9) |
| False alarms in 50 normal runs | 0 | 0 |
| Detect and explain, median | 24 ms | 26 ms |

On clean faults the simple baselines do as well, since the cause is obvious. Kairo's advantage shows when
changes overlap, and its confidence is calibrated: when it says Low it is telling you not to trust the answer,
and the panel says so.

---

## Architecture

Hexagonal modular monolith. `core/` is pure domain logic and an import-linter contract keeps frameworks, stores
and HTTP clients out of it.

```
 React app (Overview, Cause map, Connections, Compare, Audit)
            │  REST + Server-Sent Events (short-lived stream tickets)
 ┌──────────▼────────────────────────────────────────────────────┐
 │ API (FastAPI): workspaces, sessions, throttling, headers       │
 ├────────────────────────────────────────────────────────────────┤
 │ Application: Platform per workspace, templates, uploads        │
 ├────────────────────────────────────────────────────────────────┤
 │ Core: access · detection · links · rca · actions · explain · audit │
 ├────────────────────────────────────────────────────────────────┤
 │ Adapters: simulator · CSV replay · DuckDB · LLM explainers     │
 └────────────────────────────────────────────────────────────────┘
```

| Layer | Tools |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Flow |
| Backend | Python, FastAPI, Server-Sent Events, PyJWT, scrypt |
| ML / data | numpy, pandas, scipy, statsmodels, River, NetworkX |
| Storage | DuckDB (readings, audit chain, link decisions) |
| Delivery | One Docker image, GitHub Actions CI |

```
kairo/
├── backend/
│   ├── src/kairo/{core,application,adapters,main.py}
│   ├── tests/
│   └── scripts/          # benchmark, sample CSV generator
├── frontend/src/         # app, see frontend/README.md
├── data/templates/       # Acme Foods, Northstar Cloud
├── data/samples/         # online_store.csv for the upload demo
├── docs/                 # api.md, deploy.md, demo-script.md, system-design.md, frontend-design.md
├── Dockerfile, docker-compose.yml, .github/workflows/ci.yml
```

API reference: [`docs/api.md`](docs/api.md). Design notes: [`docs/system-design.md`](docs/system-design.md),
[`docs/frontend-design.md`](docs/frontend-design.md).

---

## Limits and next steps

- Uploaded workspaces live in memory and expire after 12 hours; demo workspaces persist with `KAIRO_DATA_DIR`.
- Data arrives from the simulator or a CSV replay. Next: live connectors (Postgres, warehouses, Google Sheets).
- Run one process: workspaces, clocks and throttles are in memory.
- Sign-in is username and password per workspace. Next: single sign-on.
- Causes are evidence, not proof. Kairo states its confidence and the unexplained share, and asks for feedback.

---

## Team: Simply Trio

| Member | Role |
|---|---|
| **Vignesh Pandiyan** | Team lead · Backend & ML (root-cause engine, link discovery, workspaces, API) |
| **Bukka Sricharan** | Frontend & UI/UX (Overview, cause map, Connections, onboarding, Compare) |
| **Arun Kumar** | Data, anomaly detection & access control (templates, CSV data, scoping) |

Repository: https://github.com/Arunkumar-12-glitch/Kairo
