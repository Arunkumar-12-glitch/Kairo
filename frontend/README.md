# Kairo frontend

React + TypeScript + Vite, with React Flow (v12) for the department-lane graph. The design reasoning is in [`docs/frontend-design.md`](../docs/frontend-design.md).

## Run

Start the backend first (from the repo root):

```bash
cd backend && uv run uvicorn kairo.main:app --port 8000
```

Then start the frontend:

```bash
cd frontend && npm install && npm run dev
```

Open http://localhost:5173. The dev server proxies `/api` to `http://127.0.0.1:8000`; set `KAIRO_API` to point it elsewhere. Pick a company, then a person; every demo account uses the password `demo`. The demo walk-through is in [`docs/demo-script.md`](../docs/demo-script.md).

Checks: `npx oxlint src` and `npm run build` (type-checks, then bundles to `dist/`, which the backend serves in production).

## Layout

| File | Role |
|---|---|
| `src/api.ts` | typed REST client and the session token in sessionStorage |
| `src/workspace.tsx` | the signed-in workspace and how it labels time (business hours or real dates) |
| `src/useKairo.ts` | live state: graph and history over REST, values and incidents over SSE with a short-lived ticket |
| `src/layout.ts` | swimlane layout: one band per org unit, columns by causal rank |
| `src/components/Login.tsx` | choose a company and a person, or start with your own data |
| `src/components/Onboarding.tsx` | upload a CSV, assign columns to departments, create a workspace |
| `src/components/Overview.tsx` | home: company state, open problems, departments against normal |
| `src/components/LaneGraph.tsx` | React Flow canvas: lanes, metric nodes, cause path, proposed links |
| `src/components/IncidentPanel.tsx` | the Why panel: narrative, chain, contributions, action |
| `src/components/LinksView.tsx` | Connections: confirm, reject or retire links between departments |
| `src/components/CompareView.tsx` | the same problem side by side as two people see it |
| `src/components/ClientsView.tsx` | client accounts and which ones an open problem reaches |
| `src/components/LineChart.tsx` | metric chart against its normal range, with hover and keyboard reading |
| `src/components/TopBar.tsx` | sidebar navigation, clock, View-As, Simulate and Start replay (admin), read-only band |
| `src/components/AuditView.tsx` | hash-chained audit log |
