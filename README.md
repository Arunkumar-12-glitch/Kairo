# Kairo

> **The right insight, to the right person, at the right moment.**

Kairo is an ML-powered decision intelligence platform. It tells a company **what** went wrong, **why** it happened, and **who** should fix it, automatically.

---

## The Problem

Dashboards show *what* changed, but never *why*.

- A metric drops and nobody knows the real cause. It's often in another department.
- Finding the root cause takes days of meetings and spreadsheets.
- Alerts reach the wrong people, and leadership has no full picture.
- Nobody tracks what action was taken, or whether it worked.

## The Solution

Kairo connects a company's data, models how its metrics depend on each other, and runs a **What → Why → Action** engine:

| Step | What Kairo does |
|---|---|
| **What** | Detects anomalies the moment a metric drifts from its normal pattern |
| **Why** | Traces upstream through the metric graph to find the root cause, with % contribution and confidence |
| **Action** | Recommends the fix, sends it to the responsible manager, escalates it if ignored, and logs everything |

### Example
```
Revenue ↓ 9%
  └── Orders ↓ 12%
        └── Stock-out on top product
              └── Supplier shipment delayed 4 days   ← ROOT CAUSE (71%, High confidence)

Action → "Switch to backup supplier"  → assigned to Procurement Manager
```

---

## Key Features

- **Role-based org hierarchy:** the CEO sees everything; managers see only their unit.
- **Custom permissions:** view, edit, approve, export, set per role.
- **View As:** switch to see exactly what any manager sees.
- **Live metric graph:** business processes shown as connected nodes with live values.
- **Smart alerts:** related anomalies are grouped into one incident, so you don't get 10 alerts for one problem.
- **Causal root-cause analysis:** separates the real cause from metrics that were only affected by it.
- **Plain-English explanations:** the LLM explains the result; facts are checked so it can't make things up.
- **Audit log:** tamper-evident record of every detection, decision and action.
- **Works with any data:** CSV, databases, APIs, sensors.

---

## Where the AI/ML Is

| Module | Technique | Library |
|---|---|---|
| Anomaly detection | Seasonal baseline + robust z-score (MAD) + drift detection | statsmodels, River |
| Root-cause analysis | Upstream graph traversal + BARO ranking + causal attribution | NetworkX, DoWhy |
| Graph validation | Granger causality to check and suggest links | statsmodels |
| Explanations | LLM narration with fact validation | Groq / Gemini (free tier) |

---

## Architecture

Hexagonal (ports and adapters) modular monolith. The core logic is independent of any database, framework or data source.

```
 React Frontend (React Flow graph, dashboards, View-As)
            │  REST + Server-Sent Events
 ┌──────────▼──────────────────────────────────────────┐
 │  API Layer (FastAPI)                                │
 ├─────────────────────────────────────────────────────┤
 │  Core: Access │ Graph │ Detection │ RCA │ Actions │ Audit │
 ├─────────────────────────────────────────────────────┤
 │  Adapters: CSV / Simulator │ DuckDB │ Postgres │ LLM │
 └─────────────────────────────────────────────────────┘
```

## Tech Stack (100% free and open source)

| Layer | Tools |
|---|---|
| Frontend | React, TypeScript, Vite, React Flow, shadcn/ui, Recharts |
| Backend | Python 3.12, FastAPI, Server-Sent Events |
| ML / Data | pandas, statsmodels, River, DoWhy, NetworkX, PyOD |
| Storage | DuckDB (time series), SQLite / Neon Postgres (metadata) |
| LLM | Groq → Gemini Flash-Lite → template fallback |
| Hosting | Cloudflare Pages (frontend), Render (backend) |

---

## Project Structure

```
kairo/
├── backend/
│   ├── src/kairo/
│   │   ├── core/          # pure domain logic: graph, rca, actions, explain
│   │   ├── application/   # use cases + wiring
│   │   ├── adapters/      # FastAPI routes, data store, LLM explainer, simulator
│   │   └── main.py
│   ├── tests/
│   └── scripts/benchmark.py
├── frontend/
│   └── src/             # graph canvas, incident inbox, root-cause panel, role switcher
├── data/templates/      # graph + playbook templates (YAML)
├── docs/                # API contract, system design
└── README.md
```

---

## Getting Started

### Prerequisites
- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- A free Groq API key (optional; Kairo falls back to template explanations without it)

### Backend
```bash
cd backend
uv sync
export GROQ_API_KEY=...      # optional
uv run uvicorn kairo.main:app --reload
```
API docs: **http://localhost:8000/docs** · API contract: [`docs/api.md`](docs/api.md)

Run the tests and the root-cause benchmark:
```bash
uv run pytest
uv run python scripts/benchmark.py
```

Current benchmark (`--faults 100 --normal 50`, standard mode): **90% top-1 strict, 98% counting "originates at the faulty metric itself", 0 false alarms in 50 normal runs, ~25 ms per analysis.** `--hard` mode (near-simultaneous onsets, amplifying edges): 69% top-1 vs 54% for flat deviation ranking and 65% for earliest-onset; High/Medium confidence was always right, Low always wrong. Baselines are reported by the script.

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173**

---

## Demo Flow

1. Log in as **CEO**: see the full company graph, all green.
2. Inject a fault: **supplier shipment delay**.
3. Watch it spread: inventory, then orders, then revenue turn red.
4. Kairo opens **one incident** and shows the root cause, contribution % and confidence.
5. The action goes to the **Procurement Manager**.
6. **View As Sales Manager**: they see "Root cause is outside your scope, escalated."
7. **View As Procurement Manager**: they approve the fix. The CEO sees the full audit trail.

---

## Roadmap

- [ ] More connectors (Google Sheets, MySQL, REST APIs, MQTT)
- [ ] What-if simulator ("if I change X, what happens to Y?")
- [ ] Early warning: predict anomalies before they happen
- [ ] Learn the best fixes from past incidents
- [ ] Multi-company (multi-tenant) support and SSO

---

## Team: Simply Trio

| Member | Role |
|---|---|
| **Vignesh Pandiyan** | Team Lead · Backend & ML (root-cause engine, LLM layer) |
| **Bukka Sricharan** | Frontend & UI/UX (live graph, dashboards, View-As) |
| **Arun Kumar** | Data, Anomaly Detection & Access Control |

---

## Links

- **Live Demo:** _coming soon_
- **Repository:** https://github.com/Arunkumar-12-glitch/Kairo

---

<p align="center"><b>Kairo</b>: know what happened, why it happened, and who should act.</p>
