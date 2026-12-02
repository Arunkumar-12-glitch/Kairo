# Free Infrastructure + LLM Stack for a Hackathon Web App (FastAPI + React + DB + LLM), as of Dec 2026

Research date: 2026-12-01. Many free tiers changed or were removed during 2024-2026, and several sources conflict. Each claim below is tagged with its source. Where only third-party blogs were available, that is noted. Some model names returned by official pages (e.g. "Gemini Decision 1", "qwen3.8-27b", "Gemini 3.8 Flash") are newer than my own knowledge, so I reproduced them exactly as the pages gave them.

## 1. Free LLM APIs (limits, card requirement, data use) + local Ollama

### Takeaway
As of late 2026, the free options that still work for a demo with no card are Groq, Google AI Studio (Gemini Flash / Flash-Lite, with heavily cut quotas), OpenRouter `:free` models (50 req/day), Cloudflare Workers AI (10k Neurons/day) and Mistral's free tier (it trains on your data by default). GitHub Models was retired on 2026-07-30. Cerebras now needs a card for a one-time $5 trial. Hugging Face gives free users only about $0.10/month. Use Groq as primary and Gemini/OpenRouter as fallbacks, and keep a local Ollama 3B model plus pre-cached explanations for when the network is down.

### Cited Findings
**Groq**
- Limits are per organization and per model. Going over returns HTTP 429, not a charge. The exact free values are shown at console.groq.com/settings/limits — [Groq community](https://community.groq.com/t/what-are-the-rate-limits-for-the-groq-api-for-the-free-and-dev-tier-plans/42); [Groq community: charges](https://community.groq.com/t/do-i-get-charged-for-anything-on-the-groq-free-plan/832)
- The official limits page has Free/Developer tabs, but the only table it rendered was labeled "base limits for the Developer plan": openai/gpt-oss-120b and gpt-oss-20b at 30 RPM / 1K RPD / 8K TPM / 200K TPD; qwen/qwen3.8-27b at 30 RPM / 1K RPD / 8K TPM / 200K TPD; whisper-large-v3(-turbo) at 20 RPM / 2K RPD — [Groq rate limits](https://console.groq.com/docs/rate-limits)
- Third-party sources give similar free figures: gpt-oss-120b 30 RPM, 1,000 RPD, 8K TPM, 200K TPD; a June 2026 guide gives Llama 3.3 70B 30 RPM, 12K TPM, 1K RPD, 100K TPD. An older figure of "14,400 RPD" doesn't match these per-model numbers and is probably stale — [Grizzly Peak Software](https://www.grizzlypeaksoftware.com/articles/p/groq-api-free-tier-limits-in-2026-what-you-actually-get-uwysd6mb); [benchlm](https://benchlm.ai/free-tier/groq)
- No card is needed, and Groq is listed as not training on free-tier data — [OpenRouter blog, updated 2026-09-24](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/)

**Google Gemini API (AI Studio)**
- The official rate-limits page (now at aistudio.google.com/docs/rate-limits) lists a free tier for "Gemini Decision 1": 200 RPM, 50,000 TPM, 10,000 RPD. "Gemini Omni Flash" (gemini-omni-1.2-flash) and "Genie 4" are not on the free tier. Limits for other models are shown only in the AI Studio console. Free tier needs an "active project or free trial", and some projects need verification. Limits are "not guaranteed" — [Google AI Studio rate limits](https://aistudio.google.com/docs/rate-limits)
- History of cuts: in Dec 2025, free Gemini 2.5 Flash went from 250 RPD to 20 RPD — [Technobezz](https://www.technobezz.com/news/google-slashes-free-gemini-api-requests-to-20-per-day-2025-12-20-gl06); [Google AI forum thread](https://discuss.ai.google.dev/t/do-they-really-think-we-wouldnt-notice-a-92-free-tier-quota-nerf/111262)
- On 2026-04-01, Pro models (including 3.1 Pro) were removed from the free tier. Flash and Flash-Lite stayed free with tighter quotas, and spending caps were introduced — [aipricing.guru](https://www.aipricing.guru/news/google-ends-free-gemini-pro-api-access/); [agentdeals](https://agentdeals.dev/gemini-api-pricing-2026)
- Current Flash figures from a third party (Oct 2026): about 20 RPD for "Gemini 3.8 Flash / 3.6 Flash" and about 500 RPD for Flash-Lite models. A "Google cuts free Gemini model Oct 9 2026" article also exists. Unverified against Google docs — [neuraplus (Oct 2026)](https://neuraplus-ai.github.io/blog/gemini-api-free-tier.html); [tech-insider](https://tech-insider.org/google-cuts-free-gemini-1-model-oct-9-2026/)
- Privacy: outside the EU/UK/EEA, Google uses free-tier prompts to improve its models. No card is needed, only a Google account — [OpenRouter blog](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/)

**OpenRouter `:free` models**
- 20 requests/min on all accounts. 50 requests/day if you have bought fewer than 10 credits in total; 1,000/day once you have bought at least 10 credits (about $10, a one-time purchase). A negative balance can also cause errors on free models — [OpenRouter limits docs](https://openrouter.ai/docs/api/reference/limits)
- Gotcha: which free models exist and which upstream providers serve them changes often. Some free endpoints may log prompts, depending on the provider (not verified here; check each model's provider policy).

**Mistral (La Plateforme / AI Studio "Experiment" / "Free mode")**
- The free tier has "restrictive rate limits" and is meant for trying the API. Exact limits are shown only in the admin console — [Mistral docs: tiers](https://docs.mistral.ai/deployment/ai-studio/tier)
- Requests on the Experiment/free plan may be used for training. There is an opt-out in the admin/privacy settings — [Mistral help center](https://help.mistral.ai/en/articles/455206-how-can-i-try-the-api-for-free-with-the-experiment-plan)
- A community list gives 1 req/s, 500K TPM and 1B tokens/month per model. Unverified — [cheahjs free-llm-api-resources](https://mintlify.com/cheahjs/free-llm-api-resources/providers/free/mistral-plateforme)

**Cerebras: no longer free without a card**
- Free Trial: $5 credit that expires 30 days after it is granted, and it needs a verified payment method. Without one, "Playground and API access remain inactive." Trial limits: gpt-oss-120b at 5 RPM / 30K uncached TPM / 1M TPD; qwen-3.8-27b at 300 RPM. The docs say there is no "no-cost tier that renews automatically" — [Cerebras rate limits](https://inference-docs.cerebras.ai/support/rate-limits)
- One report says the open free tier ended on 2026-07-21, and tiers were merged into a pay-as-you-go Developer tier on 2026-10-05. Many blogs still advertise "1M tokens/day, no card", which is now stale — [getaiperks](https://www.getaiperks.com/en/ai/cerebras-free-tier-guide); the OpenRouter blog (Sep 2026) still lists 1M tokens/day, which conflicts with the official docs.

**GitHub Models: retired**
- "As of July 30, 2026, GitHub Models has been fully retired." The playground, catalog, inference API and BYOK are all gone. The docs point to Azure AI Foundry or Copilot instead — [GitHub Docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models). Note that the OpenRouter blog (Sep 2026) still lists GitHub Models at 15 RPM and 150-1,000 RPD, which is stale.

**Hugging Face Inference Providers**
- Free accounts get about $0.10/month in credits ("subject to change") with no pay-as-you-go option. PRO gets $2/month. Credits only apply to requests routed through HF — [HF Inference Providers pricing](https://huggingface.co/docs/inference-providers/pricing)
- Forum users report that models which used to be free (e.g. Kimi) are no longer free — [HF forum](https://discuss.huggingface.co/t/kimi-2-5-is-not-free-anymore/173229)

**Cloudflare Workers AI**
- 10,000 Neurons/day free on the Workers Free plan, resetting at 00:00 UTC. Past that, requests fail with an error. Paid usage costs $0.011 per 1k Neurons. Example costs: llama-3.2-1b-instruct is 2,457 Neurons per M input tokens; llama-3.1-8b-instruct-fp8 is 13,778/M; gpt-oss-20b is 18,182/M. Some large models (kimi-k2.6, deepseek-v4-pro) need paid billing — [Cloudflare Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/)

**Local: Ollama on a laptop (CPU)**
- 3B models at 4-bit run at roughly 8-20 tok/s on laptop or desktop CPUs: Llama 3.2 3B at about 16 tok/s on an Intel Core 5 with 16 GB RAM; Granite 3B at about 8.5-9 tok/s — [itsfoss](https://itsfoss.com/testing-local-llms-without-gpu); [insiderllm](https://insiderllm.com/guides/cpu-only-llms-what-actually-works/)
- 8B models at Q4 run at roughly 3-14 tok/s. 14 tok/s was measured on a server CPU; laptops are nearer 3-8 tok/s. 3-5 tok/s "feels painfully slow." Speed depends mainly on memory bandwidth — [markaicode](https://markaicode.com/benchmarks/tool-cpu-benchmark/); [insiderllm](https://insiderllm.com/guides/cpu-only-llms-what-actually-works/)

### Inferences
- Ranking for a no-card hackathon: (1) Groq: fast and about 1K RPD per model, which is plenty for a demo; (2) Gemini Flash-Lite via AI Studio: probably hundreds of RPD, but Google can train on prompts; (3) OpenRouter `:free`: 50 RPD is a thin backup, though a one-time $10 purchase raises it to 1K RPD; this breaks the "no paid plans" rule, though it isn't a subscription; (4) Cloudflare Workers AI: 10k Neurons is about 700k input tokens/day on an 8B model, which is decent for short explanations.
- Use an OpenAI-compatible client (Groq, OpenRouter, Gemini's OpenAI-compatible endpoint, Ollama's /v1) so that a provider switch is just a `base_url`/model environment variable plus a fallback chain.
- For "explanations", a 3B local model (Llama 3.2 3B / Qwen 3B / Phi) at about 10-15 tok/s produces a 150-token explanation in about 10-15 s, which is acceptable for a demo if the output streams. An 8B model on CPU is probably too slow live.
- Privacy: don't send real or sensitive data to Gemini free or Mistral free (both may train on it). Groq, Cloudflare and Ollama are safer.

### Gaps
- I could not get Groq's exact current Free-plan numbers (the page rendered only the Developer table). Check in the console.
- I could not confirm Gemini's current per-model free RPD from official docs beyond "Gemini Decision 1". The per-model values sit behind the AI Studio console.
- Mistral's exact free limits are behind a login.
- Data-retention terms for OpenRouter free providers were not verified.

## 2. Free backend hosting (FastAPI): RAM, sleep, WebSockets, card

### Takeaway
Render Free is still the easiest no-card option for FastAPI: 512 MB RAM and 0.1 CPU, sleeps after 15 minutes, about 1 minute cold start, and WebSockets work. Koyeb (512 MB, sleeps after 1 h, wakes in seconds) and Google Cloud Run (generous free quota, but a billing account and card are needed) are good alternatives. Railway is now a $1/month Free plan with sleeping services. Fly.io has no free tier for new accounts. Hugging Face Spaces' free CPU tier is uncertain. PythonAnywhere free doesn't really support ASGI. Oracle Always Free was halved in June 2026.

### Cited Findings
**Render Free**
- 0.1 CPU and 512 MB RAM. Spins down after 15 minutes with no inbound HTTP requests or WebSocket messages; waking takes about 1 minute (browsers see a loading page). 750 free instance-hours per workspace per month. Local files are lost on redeploy, restart or spin-down. No persistent disk, shell or scaling. WebSocket messages keep the service awake, and a new WS connection wakes it — [Render free docs](https://render.com/docs/free)
- Free Postgres: 1 database, 1 GB, **expires 30 days after creation**, then 14 days' grace before deletion; no backups. Free Key Value: in-memory only, lost on restart. The docs don't say a card is required (a card only matters for overages) — [Render free docs](https://render.com/docs/free)

**Railway**
- New accounts get a one-time $5 trial credit valid for 30 days, then move to the Free plan: $1 of resource usage per month, no card, and services sleep when idle. The $1 doesn't roll over. Hobby costs $5/month. The old recurring $5/month free credit no longer exists — [Railway docs: free trial](https://docs.railway.com/pricing/free-trial); [Railway docs: free plan](https://docs.railway.com/pricing/free-plan); [Railway Station forum](https://station.railway.com/billing/could-you-please-tell-me-if-there-is-sti-c28307a8)

**Fly.io**
- No free allowance for new accounts. The trial is about 2 VM-hours or 7 days, whichever comes first, before a card is required. The Hobby/Launch/Scale plans were retired in 2024; legacy accounts from before 2024-10-07 keep theirs — [Fly docs: free trial](https://fly.io/docs/about/free-trial/); [Fly docs: discontinued plans](https://fly.io/docs/about/discontinued-plans/); [SaaS Price Pulse](https://www.saaspricepulse.com/blog/flyio-pricing-history) (exact trial terms come from third parties)

**Koyeb**
- One Free Instance per organization: 512 MB RAM, 0.1 vCPU, 2 GB SSD — [Koyeb instances](https://www.koyeb.com/docs/reference/instances)
- Scales to zero after 1 hour with no traffic. This can't be disabled or changed — [Koyeb scale-to-zero](https://www.koyeb.com/docs/run-and-scale/scale-to-zero)
- Cold start is reportedly about 1-5 s (third party) — [runhooks](https://runhooks.app/blog/keeping-koyeb-free-tier-awake/)
- Mistral AI agreed to acquire Koyeb on 2026-02-17. Some blogs say the free/no-card plan has been reduced since. Unverified — [snapdeploy](https://snapdeploy.dev/blog/koyeb-vs-free-container-tier)

**Hugging Face Spaces (Docker)**
- The docs still list free CPU Basic: 2 vCPU, 16 GB RAM, 50 GB non-persistent disk, sleeping after 48 h of inactivity — [HF Spaces overview](https://huggingface.co/docs/hub/en/spaces-overview)
- Conflict: many forum threads from mid-2026 report that the "Docker SDK [is] now marked as paid", a CPU-basic quota of 0 on new accounts, and quota errors even with a single paused Space. A reported (unverified) staff statement says cpu-basic needs PRO — [HF forum: Docker SDK paid](https://discuss.huggingface.co/t/docker-sdk-now-marked-as-paid-when-creating-a-new-space/177580/5); [HF forum: quota 0](https://discuss.huggingface.co/t/free-cpu-basic-quota-is-0-on-new-account/180764); [HF forum complaint](https://discuss.huggingface.co/t/official-community-complaint-revert-free-cpu-basic-spaces-and-remove-anti-developer-sdk-restrictions/177703)

**Google Cloud Run**
- Request-based billing: 180,000 vCPU-seconds, 360,000 GiB-seconds and 2M requests free per month (Tier 1 regions). Instance-based billing: 240,000 vCPU-s and 450,000 GiB-s. Tier 2 regions get less — [Cloud Run pricing](https://cloud.google.com/run/pricing)
- (Inference) Needs a GCP billing account with a card. Scales to zero, and cold starts are usually seconds for a slim Python image. Supports WebSockets, but requests have a timeout. Not verified in this session.

**Oracle Cloud Always Free**
- Oracle docs historically list Ampere A1 at 3,000 OCPU-hours and 18,000 GB-hours/month (4 OCPU, 24 GB) — [Oracle Always Free resources](https://docs.oracle.com/iaas/Content/FreeTier/resourceref.htm)
- InfoQ reports the allowance was cut to 2 OCPU / 12 GB from 2026-06-15 (1,500 OCPU-h, 9,000 GB-h). Instances over the limit are disabled and deleted after 30 days — [InfoQ, Jul 2026](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/); [FreeTierWatch](https://buttondown.com/freetierwatch/archive/oracle-quietly-halved-its-famous-free-tier-and/)
- (Inference) Signup needs a card, ARM capacity is often unavailable, and you run the VM yourself. This is a full VM with no sleep, but setup is risky under hackathon time pressure.

**PythonAnywhere Beginner (free)**
- 100 CPU-seconds (reported as daily), 512 MiB disk, 1 web app with 1 worker, expires after 1 month unless renewed, outbound internet limited to an allowlist — [PythonAnywhere free features](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/); [makerstack review 2026](https://makerstack.co/reviews/pythonanywhere-review/)
- ASGI/FastAPI is "experimental" and accessed via the command line. Free-plan ASGI support is not guaranteed — [PythonAnywhere ASGI](https://help.pythonanywhere.com/pages/ASGICommandLine)
- (Inference) The outbound allowlist may block LLM API hosts. WebSockets aren't supported on the WSGI path. Not suitable for this app.

### Inferences
- Render Free gotchas for demos: the about 1 minute cold start is deadly on stage. Ping /health every 10 minutes (e.g. a cron job or UptimeRobot), or open the app 2 minutes before presenting. 750 h/month covers one service running 24/7. Don't store files locally (they're lost on spin-down).
- 512 MB RAM rules out loading ML models or pandas-heavy workloads in-process. Keep the backend thin and put LLM calls on external APIs.
- Railway's $1/month is about a few days of a small always-on service at best. Treat it as a short trial, not a hackathon host (an estimate).

### Gaps
- I didn't fetch Railway, Koyeb or Cloud Run docs directly for WebSocket specifics.
- Current Koyeb signup requirements after the Mistral acquisition are unverified.
- The actual state of HF Spaces free Docker for new accounts is unverified (conflicting reports).

## 3. Free frontend hosting (React)

### Takeaway
Cloudflare Pages is the most generous: unmetered static bandwidth, 500 builds/month, commercial use allowed. Vercel Hobby (100 GB bandwidth, non-commercial only) is fine for a hackathon. Netlify Free now runs on 300 credits/month and pauses every site when they run out. GitHub Pages works for a static Vite build.

### Cited Findings
- Cloudflare Pages Free: unmetered bandwidth for static assets, 500 builds/month, unlimited sites, 100 custom domains per project, 20,000 files per site, unlimited preview deployments. Workers/Pages Functions free: 100k requests/day, 10 ms CPU per invocation — [DEV: Vercel vs Netlify vs CF Pages 2026](https://dev.to/lazydev_oh/vercel-vs-netlify-vs-cloudflare-pages-2026-deep-comparison-with-real-numbers-8pl); [flaviocopes (checked Sep 2026)](https://flaviocopes.com/hosting-free-tiers/)
- Vercel Hobby: non-commercial only (ads, affiliate links and payments count as commercial); 100 GB bandwidth/month. Build-minute figures conflict (6,000 vs 300) — same sources as above
- Netlify Free: hard cap of 300 credits/month. When it's used up, all projects pause ("Site not available"). One production deploy costs about 15 credits and 1 GB of bandwidth about 20. Commercial use is allowed — same sources as above

### Inferences
- With 300 credits at 15 per deploy, about 20 production deploys use the whole month. During a hackathon with frequent pushes, Netlify can pause your site mid-demo. Avoid it, or deploy rarely.
- GitHub Pages (not researched this session) serves static SPAs. React Router needs a 404.html fallback or hash routing. The backend URL is set at build time through `VITE_API_URL`.
- CORS: frontend and backend sit on different domains, so set FastAPI's CORSMiddleware with explicit origins.

### Gaps
- No official Vercel, Netlify or Cloudflare pricing pages were fetched (sources are 2026 third-party comparisons). GitHub Pages limits weren't researched.

## 4. Free databases (and time-series fit)

### Takeaway
Neon Free is the best general Postgres for a hackathon: no card, 1 GB per project, 100 CU-hours/month, scales to zero after 5 minutes with fast resume, and lists TimescaleDB among its extensions. Supabase Free (500 MB, pauses after 1 week idle) is good if you also want Auth, Realtime and Storage. Avoid Render Postgres (deleted after 30 days). For time-series: TimescaleDB on Neon, Tiger Cloud's free beta (750 MB), or embedded DuckDB/SQLite for local analytics and offline fallback.

### Cited Findings
- **Neon Free**: 100 projects; 1 GB Postgres per project (20 GB total); 100 CU-hours per project per month, autoscaling up to 2 CU (8 GB); scale-to-zero after 5 minutes (always on, can't be disabled); 10 branches; 5 GB egress per project; 6 h history; Neon Auth for 60k MAU per project; no card required; writes are blocked at the storage cap; compute suspends when CU-hours run out. The page says all plans include Postgres extensions "such as TimescaleDB" — [Neon pricing](https://neon.com/pricing)
- **Supabase Free**: 2 active projects; 500 MB database (shared CPU, 500 MB RAM); 50,000 Auth MAU; 1 GB storage (50 MB max upload); 5 GB egress plus 5 GB cached; projects pause after 1 week of inactivity; 500k Edge Function invocations; Realtime with 200 concurrent connections and 2M messages/month — [Supabase pricing](https://supabase.com/pricing)
- **Tiger Data (formerly Timescale) Tiger Cloud**: a Free plan was added in Oct 2025 and is still labeled beta. Up to 2 services, about 750 MB per service, shared compute. Older articles saying "30-day trial only" predate it — [Tiger Data docs: services](https://docs.tigerdata.com/use-timescale/latest/services); [Tiger changelog](https://docs.tigerdata.com/about/latest/changelog); conflicting older claim in a [DEV audit](https://dev.to/alicespark/im-an-ai-and-i-audited-every-free-postgres-tier-several-arent-free-anymore-nb8)
- **Aiven Free (PostgreSQL)**: no card, free indefinitely, single node; unused instances are stopped. Size figures conflict (1 GB RAM / 1 CPU / 5 GB storage vs a "1GB disk" mention). Aiven added a paid Developer tier in Nov 2025 — [Aiven free tier docs](https://aiven.io/docs/products/postgresql/concepts/pg-free-tier); [Aiven blog](https://aiven.io/blog/new-developer-tier-for-aiven-for-postgres)
- **MongoDB Atlas Free cluster (formerly M0)**: 512 MB storage, 32 MB sort memory, up to 100 ops/s, data transfer capped over a rolling 7 days, one free cluster per project — [MongoDB Atlas free limits](https://www.mongodb.com/docs/atlas/reference/free-shared-limitations/)
- **Upstash Redis**: about 256 MB and 500K commands/month (freetier.co) vs 250 MB, 10 GB bandwidth and 500K commands (Nov 2026 blog). The sources conflict slightly — [freetier.co](https://freetier.co/articles/best-free-database-free-tiers-2026); [lilachbullock](https://www.lilachbullock.com/free-database-hosting/)
- **Render Postgres Free**: 1 GB, expires after 30 days, deleted after 14 more days — [Render free docs](https://render.com/docs/free)
- **Turso**: no current official limits found (only a 2024 anecdote) — [free-database-services list](https://github.com/DmitryScaletta/free-database-services)

### Inferences
- Time-series fit: Postgres with TimescaleDB (hypertables, `time_bucket`, continuous aggregates) is the strongest SQL option. Neon says it includes the TimescaleDB extension, but on managed Postgres it is likely the Apache-licensed subset, so compression and continuous aggregates may be missing. Verify with `CREATE EXTENSION timescaledb;` and check which functions are available. Plain Postgres with BRIN indexes on timestamps plus `date_trunc` works fine at hackathon scale.
- DuckDB (embedded, MIT, in-process) handles analytical time-series queries over Parquet/CSV with no server. It's a strong choice for offline analytics and for bundling demo data with the backend. Not suited to concurrent writes from multiple processes. (General knowledge; not sourced this session.)
- SQLite (local file) or Turso (hosted libSQL) works for simple storage. Ephemeral disks on Render and Koyeb mean a SQLite file there is lost on restart, so seed it from a file committed to the repo at startup.
- Gotchas: Neon's 5-minute scale-to-zero adds a short reconnect delay (usually sub-second to a few seconds; not quantified here), so use `pool_pre_ping=True` in SQLAlchemy. Supabase pauses after 7 idle days, so open the dashboard or ping it before the demo. Don't pick Render Postgres if the project lasts beyond 30 days.

### Gaps
- Turso's current free limits, Upstash's official page and Aiven's exact size weren't verified.
- Which TimescaleDB features Neon actually supports wasn't verified.

## 5. Free auth

### Takeaway
For a hackathon, use the auth bundled with your database (Supabase Auth with 50k MAU, or Neon Auth with 60k MAU) to avoid another vendor. Clerk Hobby (50k monthly retained users since Feb 2026) gives the fastest React drop-in UI. Auth0 Free covers 25k MAU. Keycloak self-hosted is free but costs time and RAM (more than a 512 MB free instance).

### Cited Findings
- Supabase Auth: 50,000 MAU on Free — [Supabase pricing](https://supabase.com/pricing)
- Neon Auth: 60k MAU per project on Free — [Neon pricing](https://neon.com/pricing)
- Clerk Hobby: 50,000 monthly retained users per app, replacing the old 10k MAU limit on 2026-02-05. No MFA on free; MFA, branding removal and enterprise SSO need Pro — [Clerk pricing explained](https://clerk.com/articles/clerk-pricing-explained) (vendor source)
- Auth0 Free: 25,000 MAU (B2C), unlimited logins, Universal Login, 1 enterprise connection, no MFA. A forum thread shows confusion between the 25k figure and the Essentials plan's "500 MAU" line — [SSOJet](https://ssojet.com/blog/auth0-free-tier-limits); [Auth0 community](https://community.auth0.com/t/regarding-free-plan-mau-vs-users/152282)

### Inferences
- Keycloak (Java) typically needs about 512 MB-1 GB+ RAM, so it won't fit alongside the app on Render or Koyeb free. It's only practical locally (Docker) or on an Oracle VM. Overkill for a hackathon. (General knowledge; unsourced.)
- For a demo, skipping real auth (a hard-coded demo user) is often the most reliable choice. Add Supabase or Clerk only if the judges care about it.

### Gaps
- I didn't fetch clerk.com/pricing or auth0.com/pricing directly. Keycloak resource requirements weren't sourced.

## 6. Recommended zero-cost combo + offline/API-failure fallback

### Takeaway
Primary setup: React (Vite) on Cloudflare Pages, FastAPI on Render Free (Koyeb as backup), Postgres on Neon Free (optionally with TimescaleDB, or Supabase if you need Auth/Realtime), and LLM calls to Groq with fallbacks to Gemini Flash-Lite and OpenRouter `:free`. None of these needs a card. Fallback for the demo: the same app runs locally via docker-compose (or plain uvicorn plus vite preview), with SQLite/DuckDB seeded data, Ollama running a 3B model, and pre-generated cached LLM explanations for the scripted demo path.

### Cited Findings
- No card needed for Render Free, Neon Free, Groq, Gemini AI Studio, OpenRouter free, Cloudflare Workers AI or Railway Free — [Render](https://render.com/docs/free); [Neon](https://neon.com/pricing); [OpenRouter blog](https://openrouter.ai/blog/tutorials/free-llm-apis-compared/); [Railway](https://docs.railway.com/pricing/free-plan)
- These need a card or are gone: Cerebras (card for the $5 trial), Fly.io (card after a 2 h / 7 day trial), GitHub Models (retired), Oracle (card at signup; capacity halved) — [Cerebras](https://inference-docs.cerebras.ai/support/rate-limits); [Fly](https://fly.io/docs/about/free-trial/); [GitHub Docs](https://docs.github.com/en/github-models/use-github-models/prototyping-with-ai-models); [InfoQ](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)
- Render's cold start is about 1 minute after 15 minutes idle — [Render](https://render.com/docs/free); Neon suspends after 5 minutes idle — [Neon](https://neon.com/pricing); Supabase pauses after 1 week idle — [Supabase](https://supabase.com/pricing)
- A 3B local model on CPU runs at about 8-20 tok/s — [itsfoss](https://itsfoss.com/testing-local-llms-without-gpu)

### Inferences
- **LLM abstraction**: one `llm_client.py` with an OpenAI-compatible chat call and an ordered list of providers [Groq, Gemini(OpenAI-compat), OpenRouter free, Ollama localhost]. On 429, timeout or connection error, move to the next provider. Cache responses by hash of (prompt, data) in the database or on disk, so repeated demo clicks cost nothing and work offline.
- **Pre-bake the demo**: run the scripted demo once beforehand and store the explanations (JSON fixtures). Add a `DEMO_MODE=1` flag that serves cached explanations first. This protects against Wi-Fi failure, 429s and slow cold starts.
- **Stay warm**: hit Render's /health and the Neon DB about 2 minutes before presenting. Optionally run an external cron ping every 10-14 minutes during judging (keep it within Render's 750 h).
- **Local fallback**: a `docker-compose.yml` with the api, a Postgres or SQLite volume, and `ollama` (with a pre-pulled `llama3.2:3b` or `qwen2.5:3b`/`phi` small model). Pull models before the event, since Wi-Fi may be slow. Have a recorded video of the demo as the last resort.
- **Keep secrets server-side**: LLM keys live only in the FastAPI environment (Render env vars), never in the React bundle.
- **Commercial use**: Vercel Hobby is non-commercial, so if the project becomes a startup pitch, prefer Cloudflare Pages.
- **Time-series**: if the app does decision intelligence over time-series, start with Postgres plus timestamp indexes on Neon. Add TimescaleDB only if the extension's features check out, and use DuckDB for local analytics or notebooks.

### Gaps
- Real-world measured cold-start times for Koyeb or Cloud Run with FastAPI were not sourced.
- Per-provider data-retention terms for each OpenRouter free model were not checked.
- All free-tier numbers should be re-checked in each console on the day of the hackathon. Several (Gemini, Groq, HF Spaces, Koyeb) changed during 2025-2026, and dashboards are the only authoritative source.
