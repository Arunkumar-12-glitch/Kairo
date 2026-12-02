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

Open http://localhost:5173. The dev server proxies `/api` to `http://127.0.0.1:8000`; set `KAIRO_API` to point it elsewhere. Every demo account uses the password `demo`. Sign in as Casey (CEO), choose **Simulate**, and inject a fault. The full demo walk-through is in [`docs/demo-script.md`](../docs/demo-script.md).

## Layout

| File | Role |
|---|---|
| `src/api.ts` | typed REST client and the token in sessionStorage |
| `src/useKairo.ts` | live state: graph and history over REST, values and incidents over SSE |
| `src/layout.ts` | swimlane layout: one band per org unit, columns by causal rank |
| `src/components/LaneGraph.tsx` | React Flow canvas: lanes, metric nodes, cause path |
| `src/components/IncidentPanel.tsx` | the Why panel: narrative, chain, contributions, action |
| `src/components/Overview.tsx` | home: company state, open problems, departments against normal |
| `src/components/ClientsView.tsx` | client accounts and which ones an open problem reaches |
| `src/components/CompareView.tsx` | the same problem side by side as two people see it |
| `src/components/LineChart.tsx` | metric chart against its normal range, with hover and keyboard reading |
| `src/components/TopBar.tsx` | sidebar navigation, View-As, Simulate (admin), read-only mode band |
| `src/components/AuditView.tsx` | hash-chained audit log |
