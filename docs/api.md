# Kairo API (v1)

Base path: `/api` when the frontend and API are served from one process (production image), `/` when the API
runs on its own (development, with Vite proxying `/api`). Interactive docs at `/docs` outside production.

## Workspaces and sign-in

Every company is an isolated **workspace** with its own org, people, metrics, data, event stream and audit
chain. A token issued in one workspace is never accepted in another.

| Method | Path | Notes |
|---|---|---|
| GET | `/workspaces` | Public. Demo workspaces, with their people when `KAIRO_SHOW_DEMO_PEOPLE` is on. Uploads are never listed. |
| GET | `/workspaces/{id}` | Public summary of one workspace (an upload's private id works here). |
| POST | `/auth/login` | `{workspace, user_id, password}` → `{token, me}`. `workspace: null` means the first demo. 10 attempts a minute per IP, workspace and user, then 429. |
| GET | `/me` | Real user, `acting_as`, `is_admin`, `workspace`, scopes. |
| GET | `/workspace` | Name, sector, `simulated`, `paused`, `finished`, `period`, `step_seconds`, `start` (ISO, uploads only), `currency`, `has_clients`, `pending_links`, `scenarios` (`[{id,label}]`, demo mode only). |
| POST | `/workspace/replay` | Admin. Starts an uploaded workspace's replay once links are reviewed. Audited. |

Send `Authorization: Bearer <token>` on every other call. Sessions last 8 hours.

## Bring your own data

Enabled unless `KAIRO_UPLOADS=false`. 5 uploads per 10 minutes per IP. Files up to 5 MB, 20,000 rows, 40 numeric columns.

| Method | Path | Notes |
|---|---|---|
| POST | `/workspaces/preview` | `{csv}` → timestamp column, inferred step and period, rows, and per column: numeric?, reason if not, mean, missing %, sample. 422 with a plain reason if unusable. |
| POST | `/workspaces` | `{csv, company, owner_name, password (8+), departments: {column: department}, money_column}` → `{token, me, workspace}`. Creates a private workspace (`u_…`), paused, with suggested links waiting for review. Expires after `KAIRO_UPLOAD_TTL_HOURS`. |
| GET | `/samples/online_store.csv` | The sample file offered on the onboarding page. |

## The cause-and-effect map

| Method | Path | Notes |
|---|---|---|
| GET | `/graph` | Visible metrics and links only; `hidden_nodes` counts the rest. |
| GET | `/links` | Every link with at least one end you can see, with both ends (a hidden end is `{id: null, name: "A metric in <unit>", visible: false}`), status (`proposed`/`approved`/`rejected`), provenance, validation, p-value, lag, each department's side and who confirmed it, `can_confirm`, `can_reject`. |
| POST | `/links/check` | Re-test links against recent data and suggest new ones. Needs `edit_params`. |
| POST | `/links/{id}/confirm` | Confirm your department's side. A link becomes `approved` when every side has confirmed. |
| POST | `/links/{id}/reject` | Reject a suggestion or retire an approved link. Kairo will not suggest it again. |

Link ids are opaque (a hash of the two ends), so they never reveal a hidden metric. Kairo traces causes only along approved links.

## Metrics, problems, actions

| Method | Path | Notes |
|---|---|---|
| GET | `/org`, `/users` | Units with their lead; accounts and grants (admin). |
| GET | `/clients` | Accounts with revenue share, trend and risk (templates that have clients). |
| GET | `/metrics/{id}/series?last=120` | 404 if hidden from you. |
| GET | `/incidents?status=`, `/incidents/{id}` | Evidence (target, root cause, chain, contributions, confidence, outside-scope note), narrative, action, owner, SLA. Built for the viewer: a hidden root cause is named only by its department. |
| GET | `/incidents/{id}/compare` | Admin. The same problem as each person sees it, and whether they can act. Audited. |
| POST | `/incidents/{id}/ack`, `/incidents/{id}/actions {note}` | Needs `approve_action` at the owning unit. Blocked while viewing as someone else. |
| POST | `/incidents/{id}/feedback` | `{verdict: correct\|wrong\|partial, true_cause?}`. |
| POST / DELETE | `/view-as/{user_id}`, `/view-as` | Admin. Returns a new token. Audited. |
| GET | `/audit` | Needs `export`. `intact` is the hash-chain check. |

Out-of-scope metrics and incidents return 404, not 403, so their existence is not revealed.

## Live events

1. `POST /events/ticket` → `{ticket}` (valid 60 seconds, accepted only by the stream).
2. `GET /events?ticket=…` (Server-Sent Events). EventSource cannot send headers, so the short ticket keeps the session token out of URLs and logs.

Events: `snapshot` (first, then on reconnect), `metrics.updated`, `incident.opened` / `updated` / `escalated` /
`resolved`, `graph.updated`, `workspace.updated`. Each is filtered for the viewer. Send `Last-Event-ID` to replay
what you missed. Heartbeat every 15 seconds.

## Demo controls

Only when `KAIRO_DEMO` is on (default outside production), admin only, simulated workspaces only.

| Method | Path | Notes |
|---|---|---|
| GET | `/sim/scenarios` | Scenario ids; labels come from `/workspace`. |
| POST | `/sim/inject {scenario}` | Start a fault. |
| POST | `/sim/advance {ticks}` | Move time forward (1 to 200), even while paused. |

## Errors

`{"detail": "<plain sentence>"}` with 400 (bad input), 401 (no or bad session), 403 (not allowed), 404
(not found or not visible), 422 (validation, unusable CSV), 429 (throttled).
