# Architecture Practices for a Small-Team, Multi-Tenant B2B Analytics Platform (FastAPI + React/Vite/TS)

Research date: 2026-12-03. The budget was 15 tool calls, so some sub-questions were covered only by search snippets rather than full pages. Each section marks which findings were verified against a source and which were not. Many of the sources found are blog or vendor posts, and those are flagged where they appear.

## 1. Hexagonal / clean architecture vs modular monolith / vertical slices, and boundary enforcement

### Takeaway
There is no canonical FastAPI layout. Current community guidance leans towards a **modular monolith**: feature or bounded-context packages that talk to each other only through defined public interfaces, with tooling to enforce that. Full hexagonal (ports and adapters) structure is widely seen as worth it only where there is real domain complexity or swappable infrastructure. The key property is *enforcement*, which import-linter or Tach can provide in CI.

### Cited Findings
- FastAPI does not enforce a project structure, so layout is a team decision. — [Amal Babu blog, modular monoliths with FastAPI](https://amal-babu-git.github.io/blog/coding-and-development/building-scalable-modular-monoliths-fastapi)
- In a modular monolith, modules interact through defined interfaces instead of importing each other's models or calling private functions. — [DEV: Modular monolith backend systems](https://dev.to/fredricknyangau/modular-monolith-backend-systems-479l)
- "Without enforcement, you have a labelled monolith, not a modular one." The argument is that the defining property of a modular monolith is enforced boundaries. — [Modular monolith blueprint (Substack)](https://strategictech.substack.com/p/modular-monolith-blueprint)
- One guide calls hexagonal architecture overkill for small projects and appropriate mainly at enterprise scale, and recommends flat feature modules otherwise. This is a single-source opinion. — [skills.sh modular-monolith-architecture-fastapi](https://skills.sh/azzam-almatrafi/skills/modular-monolith-architecture-fastapi)
- Hexagonal FastAPI scaffolds exist, for example a "FastAPI application designed with Hexagonal Architecture (Ports and Adapters)". — [scaffold-hexagonal-pattern-py (GitHub)](https://github.com/j-e-0/scaffold-hexagonal-pattern-py)
- Chris Richardson (microservices.io) writes about structuring traditional and modular monoliths by domain or subdomain. — [microservices.io, 2024-05-30](https://microservices.io/post/architecture/2024/05/30/structuring-traditional-monoliths.html)
- **Reference repos and their status:**
  - **Netflix Dispatch** is a well-known large FastAPI reference app. Its README said it would be archived on 1 Sep 2025, and GitHub shows it **archived (read-only) on 3 Sep 2025**. It is still useful to read but is no longer maintained. — [Netflix/dispatch](https://github.com/Netflix/dispatch); [README](https://raw.githubusercontent.com/Netflix/dispatch/main/README.md)
  - The **official full-stack-fastapi-template** uses SQLModel, PostgreSQL, React + TS + Vite, TanStack Query and TanStack Router, a generated client (moved from openapi-typescript-codegen to `@hey-api/openapi-ts`), Tailwind + shadcn/ui (earlier versions used Chakra UI) and Playwright for E2E tests. — [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template); [release notes](https://www.github.com/tiangolo/full-stack-fastapi-template/blob/master/release-notes.md); [FastAPI project generation docs](https://fastapi.tiangolo.com/project-generation)
  - The benavlabs FastAPI-boilerplate presents its layout as one that scales "from simple APIs to complex applications". — [FastAPI-boilerplate project structure](https://benavlabs.github.io/FastAPI-boilerplate/user-guide/project-structure/)
- **Tach** is written in Rust. It enforces declared dependencies between modules and *public interfaces*: imports that bypass a module's interface are errors. It also detects cycles, visualises the graph (`tach show`), produces reports (`tach report`), supports layered architecture, monorepos, pre-commit hooks and incremental adoption (modules can be marked unchecked during migration). The repo is public and active (about 2.9k stars, 2,482 commits). The repo sits under `tach-org`, but its README still links to gauge-sh docs and issues, and nothing explains that discrepancy. — [tach-org/tach](https://github.com/tach-org/tach); [PyPI tach](https://pypi.python.org/pypi/tach)
- Tach uses static analysis, so it can miss imports made through `importlib`, `__import__()` or strings. — [Tach on PyPI](https://pypi.python.org/pypi/tach)
- **import-linter** supports *independence* contracts (no imports in any direction between the listed modules, even indirect ones, with an `ignore_imports` option for exceptions), *forbidden* contracts and *layers* contracts. In a layers contract, siblings separated by `|` must be independent, while siblings separated by `:` may depend on each other. — [import-linter independence (stable)](https://import-linter.readthedocs.io/en/stable/contract_types/independence/); [layers (stable)](https://import-linter.readthedocs.io/en/stable/contract_types/layers/); [contract types (latest)](https://import-linter.readthedocs.io/en/latest/contract_types/)

### Inferences
- For a small team, a sensible middle path is a **modular monolith of bounded contexts**, for example `tenancy/identity`, `dashboards`, `datasets/ingestion`, `analysis(ML)` and `jobs/notifications`. Each context would have its own `api` (routers and schemas), `service` (use cases), `domain` (models and rules) and `infra` (SQLAlchemy repos, external clients).
  - Ports and adapters should be applied *selectively*, only where a real seam exists: ML model backends, storage for time-series data, notification channels and external data connectors.
  - Simple CRUD contexts such as user settings can stay thin, with routers calling services that use the session directly.
  - This keeps the testability benefits where they matter and avoids the "interface for every repository" ceremony.
- Enforcement split:
  - import-linter is the better fit for "layers" and "contexts are independent" rules.
  - Tach adds explicit public-interface checks and visualisation. It is the newer and faster tool, but there is the org/maintenance ambiguity noted above.
  - Either tool belongs in CI and pre-commit.
- Vertical slices (one folder per feature or use case) fit well *inside* each bounded context and are compatible with the modular monolith approach.

### Gaps
- The Cosmic Python book (Percival & Gregory) was not fetched in this session. Its repository, Unit of Work, message bus and "when not to use it" trade-off chapters are the standard reference for this question and should be cited directly by the report writer if needed (cosmicpython.com).
- No authoritative benchmark or case study was found that quantifies the ceremony cost of hexagonal architecture in FastAPI. The evidence is opinion only.
- Netflix Dispatch's internal layout (per-feature packages with `models.py`, `service.py`, `views.py`) is from background knowledge and was not verified this session.

## 2. Persistence: SQLAlchemy 2.0 async vs sync, Alembic, repository/UoW, Postgres, time-series

### Takeaway
SQLAlchemy 2.0 async with asyncpg works well with FastAPI. Its main pitfall is implicit lazy loading, which raises `MissingGreenlet`. The fix is to load relationships explicitly with `selectinload` or `joinedload` and set `expire_on_commit=False`. Postgres should be the system of record. For time series, TimescaleDB is the natural Postgres extension, but its most useful features (compression, continuous aggregates) sit under the source-available TSL licence, not Apache 2.0.

### Cited Findings
- **Async pitfall:** relationships lazy-load by default, and in async code that raises `MissingGreenlet`. SQLAlchemy cannot pause the event loop to run a synchronous lazy load. — [technetexperts: MissingGreenlet](https://www.technetexperts.com/fix-sqlalchemy-missinggreenlet-error/); [DEV: fixing MissingGreenlet](https://dev.to/ayush_kumar_085a0f2c54e3f/fixing-sqlalchemyexcmissinggreenlet-in-fastapi-and-async-sqlalchemy-20-4gha); [SQLAlchemy discussion #11816](https://github.com/sqlalchemy/sqlalchemy/discussions/11816)
- **Fixes:**
  - Eager-load with `selectinload` or `joinedload`, or set `lazy="selectin"` on relationships.
  - Use `AsyncSession.run_sync()` for sync-style ORM code.
  - Set `expire_on_commit=False` on the session factory so attribute access after commit does not trigger reloads.
  - Sources: [DEV guide](https://dev.to/ayush_kumar_085a0f2c54e3f/fix-asyncsession-errors-in-fastapi-sqlalchemy-20-guide-52i6); [serhiismetanskyi notes: async patterns](https://serhiismetanskyi.github.io/digital-garden/libs/sqlalchemy/04-async-patterns/); [SQLAlchemy asyncio docs](https://docs.sqlalchemy.org/orm/extensions/asyncio.html)
- `AsyncSession` has no legacy `.query()`. Use 2.0-style `select()` with `session.execute()` or `session.scalars()`. — [DEV: AsyncSession has no attribute query](https://dev.to/ayush_kumar_085a0f2c54e3f/asyncsession-has-no-attribute-query-in-sqlalchemy-20-fastapi-fix-2f2c)
- The official FastAPI template uses SQLModel, which is built on SQLAlchemy, with PostgreSQL. — [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
- **TimescaleDB licensing:**
  - There are two editions. The Apache 2 edition is open source. The "Community Edition" is under the Tiger Data (Timescale) License (TSL).
  - The TSL covers advanced features including native compression and continuous aggregates.
  - Basic hypertable functions (`create_hypertable`, `show_chunks`, `drop_chunks`) are in both editions.
  - Run `SHOW timescaledb.license;` to see which mode is active.
  - Sources: [Tiger Data docs: editions](https://www.tigerdata.com/docs/about/latest/timescaledb-editions); [Tiger Data licences](https://www.tigerdata.com/legal/licenses); [timescale/timescaledb](https://github.com/timescale/timescaledb)
- The company now brands itself Tiger Data (formerly Timescale), as the docs domain shows. — [tigerdata.com docs](https://www.tigerdata.com/docs/get-started/choose-your-path/timescaledb-editions)

### Inferences
- The TSL generally permits self-hosting and internal use but restricts offering TimescaleDB itself as a DBaaS. This is background knowledge and should be confirmed against the licence text. A B2B SaaS that *uses* TimescaleDB internally is normally fine, but this needs a licence review.
- **Async vs sync:**
  - Async SQLAlchemy is a reasonable default when the API also serves SSE, WebSockets or many concurrent I/O-bound requests.
  - Sync SQLAlchemy in a threadpool (FastAPI runs `def` endpoints in a threadpool) is simpler and avoids the greenlet pitfalls, so it is a valid choice if concurrency needs are modest.
  - Background workers doing CPU-heavy ML can stay sync.
- **Repository/UoW:**
  - A thin per-context repository plus one session per request (FastAPI dependency) is enough for most CRUD.
  - An explicit Unit of Work (Cosmic Python style) pays off where a use case spans several aggregates or must write an outbox row in the same transaction.
  - For multi-tenancy, scope tenant filtering centrally, for example in the repository base class or with Postgres Row-Level Security set per transaction. This is not verified here and is probably covered by another researcher.
- Alembic remains the standard migration tool for SQLAlchemy. Use autogenerate and review the output, run migrations as a separate deploy step, and follow expand/contract for zero-downtime changes. This is background knowledge and was not sourced in this session.

### Gaps
- No sources were fetched on Alembic best practices, async Alembic env, or the Repository/UoW scoping of `AsyncSession` per request. The search returned none.
- Alternatives to TimescaleDB were not researched in this budget: plain Postgres partitioning with BRIN indexes, ClickHouse, DuckDB for analytical reads.

## 3. Background work and live updates: task queues, schedulers, SSE vs WebSockets, outbox

### Takeaway
For an asyncio FastAPI stack:
- **Arq** (Redis, async, built-in cron) and **Procrastinate** (Postgres-backed, async, no separate broker) are the lightest fits.
- **Dramatiq** is the low-config sync option.
- **Celery** has the widest feature set but the most configuration.

FastAPI now ships **native SSE** (`fastapi.sse.EventSourceResponse`, added in 0.135.0). That makes SSE the low-friction default for one-way live dashboard updates, with WebSockets kept for truly bidirectional needs.

### Cited Findings
- **Celery:** the most widely used Python task queue, with Redis, RabbitMQ and SQS brokers and a built-in beat scheduler. It is often seen as configuration-heavy. — [DEV 2026 decision guide: Celery vs RQ vs Dramatiq vs Arq](https://dev.to/datanestdigital/background-jobs-in-python-celery-vs-rq-vs-dramatiq-vs-arq-2026-decision-guide-37m6); [pistack 2026 guide](https://www.pistack.xyz/posts/celery-vs-dramatiq-vs-arq-self-hosted-task-queues-guide-2026/)
- **Dramatiq:** Redis or RabbitMQ, middleware-based retries, needs an external scheduler. One guide recommends it as the default for new synchronous projects. — [DEV 2026 decision guide](https://dev.to/datanestdigital/background-jobs-in-python-celery-vs-rq-vs-dramatiq-vs-arq-2026-decision-guide-37m6)
- **Arq:** asyncio-native, Redis-only, built-in cron. Its maturity is rated "medium". — [DEV 2026 decision guide](https://dev.to/datanestdigital/background-jobs-in-python-celery-vs-rq-vs-dramatiq-vs-arq-2026-decision-guide-37m6); [Leapcell: Celery vs ARQ](https://leapcell.io/blog/celery-versus-arq-choosing-the-right-task-queue-for-python-applications)
- **Procrastinate:** Postgres-backed, async workers, Django integration, no separate broker. Caveat: under heavy concurrent polling the database becomes the scaling ceiling. — [levelup: Django task queue 2026](https://levelup.gitconnected.com/which-background-task-queue-should-you-actually-use-with-django-in-2026-aa109f4aa9ab); [pq comparison](https://ricwo.github.io/pq/comparison)
- **Benchmarks conflict.** A no-op dispatch load test measured overhead only, not real workload capacity, and the author says so. Vendor benchmarks contradict each other, and Dramatiq's own benchmark is admitted to favour its design. Treat all of them as directional. — [stevenyue load test](https://hn.jakechampion.name/reader/https://stevenyue.com/blogs/exploring-python-task-queue-libraries-with-load-test); [markaicode Dramatiq benchmark](https://markaicode.com/benchmarks/dramatiq-production-benchmark-latency/)
- **FastAPI native SSE:**
  - `from fastapi.sse import EventSourceResponse, ServerSentEvent`. You stream by `yield`ing from a path operation with `response_class=EventSourceResponse`.
  - Yield `ServerSentEvent` objects to set `event`, `id`, `retry` or `comment`.
  - It subclasses Starlette's `StreamingResponse` and works with any HTTP method, including POST.
  - It was added in FastAPI 0.135.0, according to the translated tutorial pages. The changelog was not checked.
  - Sources: [FastAPI SSE tutorial](https://fastapi.tiangolo.com/tutorial/server-sent-events/); [FastAPI SSE reference](https://fastapi.tiangolo.com/reference/sse/); [German tutorial noting 0.135.0](https://fastapi.tiangolo.com/de/tutorial/server-sent-events/)
- Before 0.135.0 the usual option was `sse-starlette`, which has a class with the same name. Check imports if both are installed. — [sse-starlette docs](https://docsearch.algolia.com/mcp/docs/repo/sysid/sse-starlette)

### Inferences
- Postgres is already the system of record, so **Procrastinate** (or a similar Postgres queue) lets a small team avoid running Redis at all. It also lets jobs be enqueued **in the same transaction** as the business write, which gives a transactional-outbox-like guarantee for free. If throughput later outgrows Postgres polling, move to Arq or Dramatiq on Redis.
- **Live updates:**
  - Use SSE (native FastAPI) for dashboards, job progress and alerts. It is one-way, uses plain HTTP, auto-reconnects with `Last-Event-ID` and is easy to put behind proxies.
  - Fan out across API replicas with Postgres `LISTEN/NOTIFY` or Redis pub/sub.
  - Use WebSockets only for collaborative editing or other bidirectional features.
- **Outbox:** write domain events to an `outbox` table in the same transaction, and have a worker (or the Postgres queue) relay them to SSE channels or webhooks. This avoids the dual-write problem. Background knowledge, not sourced this session.

### Gaps
- No primary sources (official docs or GitHub) were fetched for the current release cadence and maintenance status of Arq, Procrastinate, Dramatiq, RQ or Celery. Arq's maintenance pace in particular should be checked on GitHub before adopting it.
- There was no budget to source outbox-pattern material, SSE vs WebSocket proxy and timeout behaviour, or schedulers (APScheduler, Arq cron, Procrastinate periodic tasks).

## 4. API design: REST, OpenAPI-generated TS clients, pagination, RFC 9457, idempotency, versioning

### Takeaway
FastAPI's own docs recommend **Hey API (`@hey-api/openapi-ts`)** for generating TypeScript clients, and the official template uses it. **openapi-typescript + openapi-fetch** is the minimal types-only option. **Orval** is the choice if you want generated TanStack Query hooks, Zod schemas and MSW mocks. For errors, use RFC 9457 `application/problem+json`. The IETF **Idempotency-Key** header is still a draft (draft-07, October 2025), but its semantics are stable enough to adopt.

### Cited Findings
- FastAPI docs generate the TS client with `npx @hey-api/openapi-ts -i http://localhost:8000/openapi.json -o src/client`. — [FastAPI: Generating SDKs](https://fastapi.tiangolo.com/advanced/generate-clients/)
- Comparison (2026 dev.to post, versions tested: openapi-typescript v7.13.0, @hey-api/openapi-ts v0.96.1, Orval v8.8.1, Kubb v4.37.2):
  - openapi-typescript: types only.
  - hey-api: operationId-based SDK with interceptors and result-style errors, small output, TanStack Query via a plugin. The author picked it.
  - Orval: built-in TanStack Query, SWR and Vue Query hooks plus Zod, MSW and Faker. Gotcha: its default fetch client does not throw on 4xx/5xx.
  - Kubb: heavy and slow, with enum issues.
  - Source: [DEV: openapi-typescript vs Hey API vs Orval vs Kubb](https://dev.to/nyaomaru/which-openapi-codegen-should-you-choose-openapi-typescript-vs-hey-api-vs-orval-vs-kubb-100p)
- hey-api gotchas: `output.format: "prettier"` fails if Prettier is not installed, and `runtimeConfigPath` resolves relative to `output.path`. — [same DEV post](https://dev.to/nyaomaru/which-openapi-codegen-should-you-choose-openapi-typescript-vs-hey-api-vs-orval-vs-kubb-100p)
- openapi-typescript + openapi-fetch has the smallest runtime (about 2.8 KB). Orval's generated output is much larger than Hey API's (about 35 MB vs 6 MB in one test). This comes from a vendor blog with odd future dates, so treat it with caution. — [apidog: best OpenAPI TS client generators](https://apidog.com/blog/best-openapi-typescript-client-generators/)
- The official full-stack FastAPI template switched from openapi-typescript-codegen to `@hey-api/openapi-ts`. — [template release notes](https://www.github.com/tiangolo/full-stack-fastapi-template/blob/master/release-notes.md)
- **Idempotency-Key:**
  - The latest revision is draft-ietf-httpapi-idempotency-key-header-07 (October 2025). It is an active WG document intended for Standards Track and expires 18 April 2026.
  - Reusing a key with a different payload should return **422**. A retry while the original request is still processing returns **409**.
  - The examples use `application/problem+json` bodies.
  - Sources: [draft-07 (HTML)](https://www.ietf.org/archive/id/draft-ietf-httpapi-idempotency-key-header-07.html); [datatracker](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)

### Inferences
- **Codegen choice:**
  - Use Hey API with its TanStack Query plugin if you want to match FastAPI's documented path and the official template.
  - Orval is attractive if you also want generated Zod and MSW mocks for frontend testing.
  - Either way, give FastAPI routes clean `operationId`s (a custom `generate_unique_id_function`, as the FastAPI docs show) and regenerate in CI, failing the build on drift.
- **Errors:** add a global exception handler that maps domain errors and validation errors to RFC 9457 problem details (`type`, `title`, `status`, `detail`, `instance`, plus extensions such as `errors[]` and `trace_id`). Note that FastAPI's default 422 body is not RFC 9457. RFC 9457 obsoleted RFC 7807 in July 2023 (background knowledge; see rfc-editor.org/rfc/rfc9457).
- **Pagination:** use cursor (keyset) pagination for large or append-heavy collections such as events and readings, and offset or limit only for small admin lists.
- **Idempotency:** store `(tenant_id, idempotency_key)` → request hash + response in Postgres with a TTL. Apply it to POSTs that create jobs, payments or exports.
- **Versioning:** a `/api/v1` URL prefix is the pragmatic default for a B2B API with external consumers. Evolve additively inside a version.

### Gaps
- No sources were fetched on pagination standards or libraries (for example fastapi-pagination), API versioning strategy comparisons, or the RFC 9457 text itself. These items rely on background knowledge and are marked as such.

## 5. Frontend architecture for a data-dense app

### Takeaway
For a Vite SPA, **TanStack Router** is generally preferred over React Router 7. It gives fully type-safe routes and links and schema-validated search params, which matter for dashboard filter state. React Router 7's strongest type safety needs framework mode and typegen, which is aimed at SSR. TanStack Query handles server state. The official FastAPI template already uses TanStack Router + Query, shadcn/ui (Radix-based) and Playwright.

### Cited Findings
- React Router v7 framework mode generates per-route types into `.react-router/types/` (typegen and watch). Most of its advanced type safety works only in framework mode, and SPA mode needs manual casting. — [pkgpulse: TanStack Router vs React Router v7 (2026)](https://www.pkgpulse.com/guides/tanstack-router-vs-react-router-v7-2026); [Better Stack comparison](https://betterstack.com/community/comparisons/tanstack-router-vs-react-router/)
- TanStack Router validates and types search params at the schema level, while React Router loaders treat them as strings. TanStack `<Link>` is typed to the route tree. For a plain Vite SPA, TanStack Router is described as the more natural fit. — [pkgpulse](https://www.pkgpulse.com/guides/tanstack-router-vs-react-router-v7-2026)
- React Router wins on ecosystem size and Server Components / Remix lineage. — [pkgpulse](https://www.pkgpulse.com/guides/tanstack-router-vs-react-router-v7-2026)
- TanStack publishes an official migration guide from React Router. — [TanStack: migrate from React Router](https://tanstack.com/router/latest/docs/how-to/migrate-from-react-router)
- One TanStack comparison page mentions "React Router 8.3 Framework Mode", which conflicts with the v7 framing elsewhere. Check the current React Router major version. — [TanStack Start comparison](https://tanstack.com/start/latest/docs/framework/react/comparison)
- The official FastAPI template frontend uses React + TS + Vite, TanStack Query/Router, a generated client, Tailwind + shadcn/ui and Playwright E2E. — [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)

### Inferences
- For customisable dashboards, keep filter, time-range and tenant state in **typed URL search params** (TanStack Router plus Zod validators), so views are shareable and bookmarkable.
- Use TanStack Query for all server state, with query-key factories per resource. Feed SSE events into `queryClient.setQueryData` or invalidations rather than keeping a separate store.
- Use Zod for forms, together with React Hook Form or TanStack Form. Codegen can emit Zod from OpenAPI (Orval, or the hey-api zod plugin) to share validation shape.
- Components: use shadcn/ui on Radix primitives, or React Aria for stricter accessibility. Add TanStack Table and a virtualiser for dense grids. Tests: Vitest + Testing Library + MSW for units and components, Playwright for E2E.

### Gaps
- No sources were fetched for Radix vs React Aria (including Radix maintenance concerns after the WorkOS acquisition), TanStack Form vs React Hook Form, Vitest or Playwright specifics, or charting libraries. These recommendations come from background knowledge.

## 6. Production concerns: config, logging, OpenTelemetry, security headers, rate limiting, secrets, CI/CD

### Takeaway
This area could not be researched with primary sources within the 15-call budget. The notes below are background-knowledge recommendations and must be verified or sourced before they go into the final report.

### Cited Findings
- The official full-stack FastAPI template is the one sourced reference: it bundles Docker Compose, Playwright E2E tests and CI. — [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
- No other findings in this area were verified this session.

### Inferences
These are unverified background-knowledge recommendations:
- **Config:** pydantic-settings, 12-factor environment variables, a separate settings object per environment.
- **Logging:** structlog with JSON output in production, binding `request_id`, `tenant_id`, `user_id` and `trace_id`.
- **Tracing:** OpenTelemetry Python with the FastAPI, SQLAlchemy, httpx and asyncpg instrumentations, exporting OTLP to a collector. Propagate trace context into background jobs.
- **Security headers:** strict CSP, HSTS, `X-Content-Type-Options`, `frame-ancestors`, set at the reverse proxy or in middleware.
- **Rate limiting:** limit per tenant and per API key. Options are slowapi/limits backed by Redis or Postgres, or the edge or gateway.
- **Secrets:** a cloud secrets manager or SOPS, never baked into images.
- **Security baseline:** use OWASP ASVS 5.0 (released 2025) as the checklist, especially access-control (RBAC and tenant isolation) and API sections.
- **CI:**
  - ruff + mypy/pyright, pytest with a real Postgres (testcontainers), the import-linter or Tach check, an OpenAPI client drift check, and Vitest + Playwright.
  - Build the container image and run Alembic migrations as a separate release step.

### Gaps
- None of the following were fetched: OWASP ASVS (its version and date should be verified at owasp.org/www-project-application-security-verification-standard), OpenTelemetry Python docs, structlog, slowapi, or security-header guidance (OWASP Secure Headers Project).
- The report writer should treat this section as unsourced and either omit specifics or flag them as general practice.
