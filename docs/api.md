# Kairo API contract (backend v0.1)

Auth: `POST /auth/login {user_id, password}` -> `{token, me}`. Send `Authorization: Bearer <token>`
(SSE also accepts `?token=`). Demo users: `ceo`, `proc_mgr`, `ops_mgr`, `sales_mgr`, `sales_an`; password `demo`.

Every response is scoped to the effective user (the "View As" target when set). Out-of-scope incidents and
metrics return 404, not 403, so their existence is not revealed.

| Method | Path | Notes |
|---|---|---|
| GET | `/health`, `/me`, `/org` | |
| GET | `/graph` | visible nodes/edges only; `hidden_nodes` counts the rest |
| GET | `/metrics/{id}/series?last=120` | |
| GET | `/incidents?status=`, `/incidents/{id}` | `evidence`, `narrative`, `action`, `owner`, `confidence` |
| POST | `/incidents/{id}/ack`, `/actions {note}`, `/feedback {verdict, true_cause}` | needs `approve_action` at the owning unit; blocked while viewing as |
| POST/DELETE | `/view-as/{user_id}`, `/view-as` | admin only; returns a new token; audited |
| GET | `/audit` | `export` capability; includes `intact` (hash-chain check) |
| GET | `/events` | SSE: `snapshot`, `metrics.updated`, `incident.opened/updated/escalated/resolved`; `Last-Event-ID` replay; 15 s heartbeat |
| POST | `/sim/inject {scenario}`, `/sim/advance {ticks}`, GET `/sim/scenarios` | demo only (`KAIRO_DEMO=1`), admin |

Env: `KAIRO_TICK_SECONDS` (default 1, 0 = manual), `KAIRO_SECRET`, `KAIRO_CORS`, `KAIRO_DB`, `KAIRO_TEMPLATE`,
`GROQ_API_KEY` / `GEMINI_API_KEY` / `OPENROUTER_API_KEY` (optional; template narration without them), `KAIRO_LLM_CACHE`.
