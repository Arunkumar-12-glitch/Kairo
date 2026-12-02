# Deploying Kairo

Kairo ships as one container: the API and the built frontend in a single process.

```bash
echo "KAIRO_SECRET=$(openssl rand -hex 32)" > .env
docker compose up --build -d
# open http://localhost:8000
```

Put it behind a TLS-terminating proxy (Caddy, nginx, a platform load balancer). The image runs as a non-root
user, keeps its data in the `/data` volume and has a health check on `/api/health`.

Without Docker:

```bash
cd frontend && npm ci && npm run build
cd ../backend && uv sync --no-dev
KAIRO_ENV=production KAIRO_SECRET=... KAIRO_STATIC=../frontend/dist KAIRO_DATA_DIR=./data \
  uv run uvicorn kairo.main:app --host 0.0.0.0 --port 8000 --proxy-headers
```

Run one process. Workspaces, their clocks and event streams live in memory; several workers would each run
their own copy.

## Settings

| Variable | Default | What it does |
|---|---|---|
| `KAIRO_ENV` | `development` | `production` refuses a weak secret, turns off API docs and demo controls by default, and drops the dev CORS origin. |
| `KAIRO_SECRET` | dev value | Signs sessions. **Required** in production: 32+ random characters. Changing it signs everyone out. |
| `KAIRO_STATIC` | unset | Folder with the built frontend. When set, the app is served at `/` and the API at `/api`. |
| `KAIRO_DATA_DIR` | unset (memory) | Keeps each demo workspace's readings, audit chain and link decisions in a DuckDB file here. The audit chain is verified at start-up; Kairo refuses to start on a broken chain. |
| `KAIRO_DEMO` | on, off in production | Scenario buttons and `/sim/*`. Turn on for a public demo. |
| `KAIRO_SHOW_DEMO_PEOPLE` | same as `KAIRO_DEMO` | List demo people on the sign-in page. |
| `KAIRO_UPLOADS` | on | Let visitors create a workspace from their own CSV. |
| `KAIRO_MAX_UPLOADS` | `20` | Uploaded workspaces kept at once; the oldest is dropped first. |
| `KAIRO_UPLOAD_TTL_HOURS` | `12` | Uploaded workspaces are deleted after this. They are memory-only. |
| `KAIRO_TEMPLATES` | every file in `data/templates` | Comma-separated template paths to load as demo workspaces. |
| `KAIRO_TICK_SECONDS` | `1` | Seconds per simulated step. `0` means time moves only through `/sim/advance`. |
| `KAIRO_SEED` | `7` | Simulator seed. |
| `KAIRO_CORS` | `http://localhost:5173`, none in production | Allowed origins, comma-separated. Not needed when the app and API share an origin. |
| `KAIRO_LOG_LEVEL` | `INFO` | Python log level. |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | unset | Optional. A language model rephrases the explanation; it is checked against the evidence and a template is used otherwise. `*_MODEL` overrides the model. |
| `KAIRO_LLM_CACHE` | unset | File to cache model responses in. |

## Security notes

- Passwords are hashed with scrypt; demo templates carry the public password `demo` and are meant for demos.
  For a real company, put `password_hash` values in the template instead of `password`.
- Sign-in is throttled (10 a minute per IP, workspace and user); uploads 5 per 10 minutes per IP.
- Responses carry `nosniff`, `DENY` framing, `no-referrer` and `no-store`; pages get a strict CSP with no
  third-party sources.
- Event-stream tickets last 60 seconds and are accepted only by the stream; session tokens never go in URLs.
- Throttles are in memory and per process, which is another reason to run a single process behind the proxy.
