# Frontend and Access-Control Building Blocks (free/OSS, as of Dec 2026)

Verification note: items marked **[bg]** come from the researcher's background knowledge (training data through mid-2026) and were NOT re-fetched this session. The URL is the canonical repo/docs page where the claim can be checked. Everything else was confirmed via search/fetch this session.

## Graph UI: which library for a live-updating DAG with custom React nodes showing sparklines?

### Takeaway
React Flow (`@xyflow/react`) is the clear pick: MIT core forever, ~39k stars, custom nodes are plain React components (so a Recharts/uPlot sparkline drops straight into a node), and official dagre/elkjs auto-layout examples exist. Paid "Pro" only buys examples/support, not features. Cytoscape.js/Sigma.js/G6 are better for large analytic graphs (1,000s of nodes), which a workflow DAG is not.

### Cited Findings
- React Flow is "open-source MIT-licensed software, and it will be forever"; Pro subscriptions fund maintenance — [reactflow.dev/pro](https://reactflow.dev/pro)
- Pro gets: Pro Examples/content, prioritized GitHub issues, team invites, intro call, up to 1 hr/month support; Starter $169/mo, Professional $289/mo, Enterprise by quote. No library features are paywalled — [reactflow.dev/pro](https://reactflow.dev/pro)
- React Flow site lists Auto Layout, Dagre tree and Elkjs tree examples under Layout. The page does not say whether the "Auto Layout" example is Pro-only (historically the dagre/elk basic examples were free; the more advanced auto-layout one was Pro) — [reactflow.dev/pro](https://reactflow.dev/pro)
- xyflow repo: MIT, 39.2k stars, 2.6k forks, 7,073 commits, 73 open issues; packages `@xyflow/react`, `@xyflow/svelte`, `@xyflow/vue`, shared `@xyflow/system`; legacy `reactflow` v11 on separate branch — [github.com/xyflow/xyflow](https://github.com/xyflow/xyflow)
- React Flow custom nodes "are just React components with flexible handles and stateful behavior"; poor fit when rendering 10,000+ nodes at once; a Reddit user saw slowdowns above ~100 nodes when nodes were complex — [firstaimovers comparison](https://articles.firstaimovers.com/articles/react-flow-vs-cytoscape-graph-engine-choice/); [positioniseverything](https://www.positioniseverything.net/react-js-graph-visualization-choosing-the-right-library/)
- Cytoscape.js is a graph-theory library for visualization AND analysis (algorithms), less React-native; best for large network/scientific graphs — [firstaimovers](https://articles.firstaimovers.com/articles/react-flow-vs-cytoscape-graph-engine-choice/); [cytoscape js-graph-lib-comparison](https://github.com/cytoscape/js-graph-lib-comparison/blob/master/README.md)
- Sigma.js is a WebGL renderer for graphs of thousands of nodes/edges, framework-agnostic, limited built-in interaction (competitor's view: needs custom dev beyond display) — [Linkurious Ogma vs Sigma (vendor)](https://doc.linkurious.com/ogma/latest/compare/sigmajs.html); [dev.to React+Sigma](https://dev.to/stackforgedev/building-interactive-graph-visualizations-with-react-sigmajs-557n)
- AntV G6: MIT, Canvas-based, "high features / high development effort" (older comparison) — [Cylynx comparison](https://medium.com/cylynx/a-comparison-of-javascript-graph-network-visualisation-libraries-ec9914b901e3)
- G6 v5 is the current major line: Canvas/SVG/WebGL renderers, 3D extension, React nodes via `@antv/g6-extension-react`; patch releases continuing (5.0.49/5.0.50 on unpkg/jsdelivr) — [G6 what's new](https://g6.antv.antgroup.com/en/manual/whats-new/feature); [G6 releases](https://github.com/antvis/G6/releases); [unpkg G6 5.0.49](https://unpkg.com/@antv/g6@5.0.49/README.md)
- No shared 2025/2026 cross-library benchmark exists; sources advise benchmarking a representative graph — [firstaimovers](https://articles.firstaimovers.com/articles/react-flow-vs-cytoscape-graph-engine-choice/)
- **[bg]** vis-network (vis.js community fork): Apache-2.0/MIT dual, maintained at low cadence; physics-based layouts, no React-component nodes — [github.com/visjs/vis-network](https://github.com/visjs/vis-network)
- **[bg]** Rete.js v2: MIT, a visual-programming/node-editor framework with dataflow/control-flow engines and React/Vue/Angular/Svelte renderers; smaller community than React Flow; steeper learning curve because of its plugin architecture — [github.com/retejs/rete](https://github.com/retejs/rete)
- **[bg]** D3 (ISC license): maximal flexibility, but you build node rendering, zoom/pan, edges and interaction yourself; d3-dag exists for DAG layouts — [github.com/d3/d3](https://github.com/d3/d3)
- **[bg]** Auto-layout: `@dagrejs/dagre` (MIT) is the simple, synchronous layered-DAG layout (`rankdir: 'LR'`), and the original `dagre` package is unmaintained; `elkjs` (EPL-2.0) is the Eclipse Layout Kernel compiled to JS: async, can run in a Web Worker, supports ports, compound/nested nodes and orthogonal edge routing, with a heavier bundle (~1–2 MB) and more config — [github.com/dagrejs/dagre](https://github.com/dagrejs/dagre); [github.com/kieler/elkjs](https://github.com/kieler/elkjs)

### Inferences
- For a hackathon workflow graph (roughly 10–100 nodes), React Flow + dagre is the fastest route. Each node is a React component: title, status badge, KPI numbers and a tiny sparkline. For live updates, patch `node.data` from the WebSocket/SSE stream via `setNodes`/Zustand, and memoize node components to avoid re-rendering the whole graph.
- Run layout only when the graph structure changes, not on every metric tick, so positions stay stable while metrics stream.
- Choose elkjs over dagre only if you need grouped sub-flows (e.g., org-unit swimlanes) or port-aware routing.
- Learning curve: React Flow (low), Cytoscape (medium), G6 v5 (medium-high; docs partly Chinese-first), Rete (medium-high), D3 (high), Sigma (medium, and only worthwhile for big graphs).
- Note: elkjs is EPL-2.0 (weak copyleft, file-level). It's fine for a hackathon/web app but differs from MIT.

### Gaps
- Could not confirm whether React Flow's "Auto Layout" example is Pro-only in 2026, or the latest @xyflow/react version/date (the repo page didn't show releases).
- No fresh 2026 verification of vis-network or Rete.js maintenance cadence (searches returned no results).

## Charts: which library for streaming per-node metrics?

### Takeaway
For many tiny sparklines inside graph nodes plus a few detail charts, use Recharts or Tremor (React-friendly, shadcn-styled) at low update rates (≤1–2 Hz). Use uPlot for high-frequency streaming time series and ECharts for rich dashboards. Tremor became fully free/MIT after Vercel acquired it in Jan 2025.

### Cited Findings
- uPlot (MIT, ~45 KB min) is the lightest and fastest. The author's own sine-stream test puts Chart.js at 40% CPU / 77 MB and ECharts at 70% / 85 MB (author's own test, treat with caution). The uPlot author also says it "can only get you so far" for 60 fps with massive streaming datasets — [uPlot](https://leeoniya.github.io/uPlot); [npm uplot](https://npmjs.com/package/uplot)
- ApexCharts' 2026 headless-Chromium benchmark: a full 50k-point line replace takes 3.9 ms on the ApexCharts canvas renderer, second only to uPlot and just ahead of Chart.js. Chart.js edges ApexCharts at 10k points (vendor benchmark) — [ApexCharts benchmark](https://apexcharts.com/blog/javascript-chart-library-benchmark/)
- Node-RED community test: ECharts and uPlot were close on initial render — [Node-RED forum](https://discourse.nodered.org/t/fast-live-time-line-charts-comparison/61342)
- Vendor-neutral suites to run yourself: Arction javascript-charts-performance-comparison (streaming tests); SciChart Chart Bench (vendor-run) — [Arction suite](https://www.github.com/Arction/javascript-charts-performance-comparison); [SciChart Chart Bench](https://www.scichart.com/blog/chart-bench-compare-javascript-chart-libraries/)
- Vercel acquired Tremor (announced Jan 22, 2025): "all Tremor products—including Tremor Blocks—are now free and open source" under MIT; cofounders joined Vercel Design Engineering — [Vercel blog](https://vercel.com/blog/vercel-acquires-tremor)
- **[bg]** Recharts: MIT, SVG-based, declarative React API, the most-downloaded React chart lib. SVG DOM cost makes it poor beyond a few thousand points or high-Hz updates. shadcn/ui's Chart component is built on Recharts — [github.com/recharts/recharts](https://github.com/recharts/recharts); [ui.shadcn.com/charts](https://ui.shadcn.com/charts)
- **[bg]** Apache ECharts: Apache-2.0, Canvas/SVG, huge chart catalog (including a built-in `graph`/`sankey` series); `echarts-for-react` wrapper; incremental `setOption`/`appendData` for streams — [github.com/apache/echarts](https://github.com/apache/echarts)
- **[bg]** Chart.js: MIT, Canvas, `react-chartjs-2` wrapper; decimation plugin; `chart.update('none')` for streaming without animation — [github.com/chartjs/Chart.js](https://github.com/chartjs/Chart.js)
- **[bg]** Nivo: MIT, D3-based React components with SVG/Canvas/HTML variants; pretty, but heavier and slower to update than Canvas libs — [github.com/plouc/nivo](https://github.com/plouc/nivo)

### Inferences
- With 30 nodes × 1 sparkline at 1 Hz, Recharts SVG is fine (cap at ~60 points, `isAnimationActive={false}`). A tiny hand-rolled SVG `<polyline>` sparkline is even cheaper and has zero dependencies.
- Detail panel / "metric drilldown": use ECharts for the widest chart types (heatmaps, gauges, sankey), or Tremor/shadcn charts for visual consistency with a shadcn UI.
- uPlot is worth adding only if any view streams >10 Hz or >10k points.

### Gaps
- No independent, head-to-head streaming benchmark covering Recharts/Tremor/Nivo; the evidence is author or vendor benchmarks.

## UI kits: shadcn/ui vs MUI vs Mantine vs Ant Design

### Takeaway
All four have free MIT cores. shadcn/ui (copy-in Radix + Tailwind components) fits best with Tremor, rjsf's new shadcn theme and React Flow styling. Mantine is the fastest "batteries included" alternative. Use MUI/AntD if the team already knows them; watch MUI X's paid tiers.

### Cited Findings
- rjsf v6 ships an official `@rjsf/shadcn` theme (Tailwind v4 via `@source`, or prebuilt color CSS such as `@rjsf/shadcn/dist/zinc.css`) — [rjsf v6 upgrade guide](https://rjsf-team.github.io/react-jsonschema-form/docs/migration-guides/v6.x%20upgrade%20guide); [npm @rjsf/shadcn](https://npmjs.com/package/@rjsf/shadcn)
- Tremor (now MIT/Vercel) is Tailwind-based, matching the shadcn styling stack — [Vercel blog](https://vercel.com/blog/vercel-acquires-tremor)
- **[bg]** shadcn/ui: MIT. Not an npm dependency; the CLI copies components into your repo; built on Radix UI + Tailwind; includes Chart (Recharts), Data Table (TanStack Table), Sidebar, Command, and Select (handy for a "View As" role switcher) — [github.com/shadcn-ui/ui](https://github.com/shadcn-ui/ui)
- **[bg]** MUI: Material UI core is MIT. MUI X Data Grid/Charts/Date pickers have MIT community editions, but Pro/Premium features (e.g., grid grouping/aggregation, tree data) are paid licenses — [mui.com/pricing](https://mui.com/pricing/)
- **[bg]** Mantine: MIT, 100+ components plus hooks, forms (`@mantine/form`), charts (`@mantine/charts` on Recharts), notifications; low learning curve — [github.com/mantinedev/mantine](https://github.com/mantinedev/mantine)
- **[bg]** Ant Design: MIT, enterprise-dense components (Tree, TreeSelect, Table) that suit org-tree pickers; AntV ecosystem (G6, G2) from the same group — [github.com/ant-design/ant-design](https://github.com/ant-design/ant-design)

### Inferences
- Hackathon recommendation: shadcn/ui + Tailwind + Tremor/shadcn charts + React Flow. A "View As" switcher is a shadcn `Select`/`Command` in the header, and an org-tree scope picker can be a simple recursive tree or AntD `TreeSelect` if AntD is chosen.
- If nobody on the team knows Tailwind, Mantine has the lowest time-to-polished-UI.

### Gaps
- Did not re-verify 2026 MUI X pricing tiers or exact shadcn component list this session.

## Real-time transport: FastAPI WebSockets vs SSE vs Socket.IO on free hosts

### Takeaway
SSE is the simplest fit for a server→client live metrics feed. FastAPI now has native SSE (`fastapi.sse.EventSourceResponse`, since 0.135.0), browsers auto-reconnect via `EventSource`, and it is plain HTTP, so it proxies and hosts easily. Use WebSockets only if the client must push frequent messages. Socket.IO adds rooms/fallbacks but requires a Socket.IO client and server (python-socketio) and is overkill here.

### Cited Findings
- FastAPI native SSE added in 0.135.0: `yield` from a path operation with `response_class=EventSourceResponse` (from `fastapi.sse`); Pydantic models/dicts JSON-encoded into `data:`; `ServerSentEvent` objects set `event`/`id`/`retry`/`comment`; works with any HTTP method (including POST); sync generators don't block the loop — [FastAPI SSE tutorial](https://fastapi.tiangolo.com/tutorial/server-sent-events/); [FastAPI SSE reference](https://fastapi.tiangolo.com/reference/sse/)
- Render free web services spin down after 15 minutes without inbound traffic, and WebSocket messages on existing connections now count as traffic (a changelog fix; previously services spun down even with active WS traffic) — [Render free docs](https://render.com/docs/free); [Render changelog](https://render-www.onrender.com/changelog/free-web-services-now-remain-active-while-receiving-websocket-messages)
- Render may restart free services at any time. Community threads report free-tier WebSocket/Socket.IO drops at ~5 minutes of inactivity (undated, unconfirmed if fixed). Spin-down kills open sockets — [Render free docs](https://render.com/docs/free); [Render community 5-min drops](https://community.render.com/t/socket-io-connection-drops-and-reconnects-every-5-minutes/5238); [Render community WS disconnects](https://community.render.com/t/render-free-node-js-websocket-disconnects-for-no-reason/21750)
- Keep-alive pinging free services is discouraged by Render staff/community; Starter (~$7/mo) removes spin-down — [Render community](https://community.render.com/t/free-tier-queries/6555); [odown blog](https://odown.com/blog/how-to-keep-a-render-free-service-from-sleeping/)
- Demo-day risk anecdote: backend cold-start/downtime during a demo — [dev.to](https://dev.to/arranstrange/backend-downtime-during-a-demo-5ff9)
- **[bg]** Socket.IO is not plain WebSocket: it has its own protocol with rooms/namespaces, auto-reconnect and long-polling fallback. Python server is `python-socketio` (ASGI-mountable alongside FastAPI) — [socket.io docs](https://socket.io/docs/v4/); [python-socketio](https://github.com/miguelgrinberg/python-socketio)

### Inferences
- Pattern: one SSE endpoint `/stream?scope=<org_node>&viewAs=<role>` that filters events server-side by the RBAC decision, so the "View As" switch just reopens the EventSource. Writes (acknowledge alert, run playbook) go over normal REST POSTs.
- On a free host, design for reconnect: send an `id:` on each SSE event plus `retry:`, and resend a full snapshot on connect so cold starts and disconnects self-heal. Before a demo, hit the URL ~1 minute early to wake the service.
- Headers: send SSE comment heartbeats every ~15–30 s to keep intermediaries from closing idle connections.

### Gaps
- Did not verify current free-tier WebSocket/SSE behavior on other hosts (Fly.io, Railway, Koyeb, HF Spaces), or whether Render's 5-minute idle drop is fixed.

## RBAC / authorization: what best fits "org tree scope × role capabilities"?

### Takeaway
For a hackathon, the simplest correct design is a small in-app check: role→capability map plus an org-tree ancestor check (user has role R at node N, which applies to N's subtree). Back it with Casbin (pycasbin) if you want a recognized engine. Casbin's "RBAC with domains" covers role-per-scope; subtree inheritance needs keyMatch path-style domains or explicit grouping. OpenFGA is the most expressive for true hierarchies but adds a server. Oso OSS is deprecated. Postgres RLS + ltree is a strong defense-in-depth option.

### Cited Findings
- Casbin is now "Apache Casbin (Incubating)" under the Apache Incubator (docs moved to casbin.apache.org) — [Casbin RBAC with domains](https://casbin.apache.org/docs/rbac-with-domains/)
- Casbin RBAC-with-domains model: `g = _, _, _` (user, role, domain); matcher `g(r.sub, p.sub, r.dom) && r.dom == p.dom && r.obj == p.obj && r.act == p.act`. Example: Alice is admin in tenant1 and user in tenant2, so she can read data1 but not data2 — [Casbin docs](https://casbin.apache.org/docs/rbac-with-domains/)
- Domain pattern matching: `m = g(r.sub, p.sub, r.tenant) && keyMatch(r.tenant, p.tenant) && ...`; Casbin infers the domain token if it is at index 1 in request and policy. Docs point to a "Nested Organizations" guide (and an OrBAC page) for tree-shaped domains where a role at one unit applies to its subtree — [Casbin docs](https://casbin.apache.org/docs/rbac-with-domains/); [Casbin OrBAC](https://casbin.apache.org/docs/orbac/)
- Older GitHub issue: Casbin "does not support inheritance relationships between domains" natively; path-style domains (`organizations/org1/workspaces/ws1`) proposed as a workaround — [casbin#493](https://github.com/casbin/casbin/issues/493); [casbin#1237](https://github.com/casbin/casbin/issues/1237)
- Casbin's role manager handles RBAC role hierarchies (`g` role-inherits-role) and supports multiple grouping functions (g, g2) for resource hierarchies — [Casbin understanding matching](https://casbin.org/docs/understanding-casbin-detail)
- One author's opinion: flat RBAC libraries like Casbin are "great at roles, weak at resource-instance hierarchy" — [dev.to hierarchical RBAC](https://dev.to/syedsaab1303/hierarchical-rbac-in-nodejs-without-deploying-openfga-2d4i)
- Oso's legacy open-source library (Polar language) was deprecated on 2023-12-18. Repo and registries (PyPI/npm/crates/RubyGems/Go, v0.27.x) are marked deprecated; Oso promised no EOL for at least 12 months and critical fixes; the strategic product is the commercial Oso Cloud — [github.com/osohq/oso](https://github.com/osohq/oso); [PyPI oso 0.27.3](https://pypi.org/project/oso/0.27.3); [startwithidentity on Oso](https://startwithidentity.com/vendors/authorization/oso.md)
- OpenFGA is Zanzibar-style: permissions are relationship tuples and checks traverse the graph. Cerbos's own comparison says to keep OpenFGA when decisions need traversal across nested/reverse relationships — [Cerbos vs OpenFGA (vendor)](https://www.cerbos.dev/cerbos-vs-openfga); [Auth0 ReBAC/ABAC/OpenFGA/Cedar](https://auth0.com/blog/rebac-abac-openfga-cedar/)
- Cerbos is a policy-based, attribute-driven PDP. It has no tuple store, so the caller must supply fresh attributes (e.g., the resource's ancestor path) — [Cerbos vs OpenFGA (vendor)](https://www.cerbos.dev/cerbos-vs-openfga)
- Postgres RLS: default-deny once enabled with no policy; policy expression appended to queries; table owners bypass unless `FORCE ROW LEVEL SECURITY` — [PostgreSQL RLS docs](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- ltree models org paths (`gtm.marketing.sally`) with subtree queries via `<@`. It is good for reads but weaker for moving large subtrees than an adjacency list — [dev.to ltree identity hierarchy](https://dev.to/buchanae/modeling-identity-and-access-hierarchy-in-postgres-with-ltree-45im); [Neon ltree docs](https://neon.tech/docs/extensions/ltree)
- **[bg]** OpenFGA: Apache-2.0, CNCF incubating project, Go server (Docker image, Postgres/MySQL/SQLite or in-memory store), Python SDK. Its DSL expresses `define viewer: [user] or viewer from parent`, which models org-tree inheritance directly — [openfga.dev](https://openfga.dev/docs/modeling); [github.com/openfga/openfga](https://github.com/openfga/openfga)
- **[bg]** Cerbos PDP: Apache-2.0, YAML policies, supports derived roles and a Docker sidecar; Cerbos Hub is the paid control plane — [github.com/cerbos/cerbos](https://github.com/cerbos/cerbos)
- **[bg]** OPA: Apache-2.0, CNCF graduated, Rego language (steeper learning curve). Permit.io is a commercial SaaS (free tier) built on OPA/Cedar with the OSS OPAL sync layer; it is not fully OSS — [openpolicyagent.org](https://www.openpolicyagent.org/); [github.com/permitio/opal](https://github.com/permitio/opal)

### Inferences
- Comparison for "org-tree scope × role capabilities":
  - **Custom (~50 lines)**: roles = {viewer, analyst, manager, admin}, each with a capability set and inherited from lower roles; assignments = (user, role, org_node); allowed(user, cap, node) = any assignment whose node is an ancestor-or-self of the target node and whose role grants cap. Lowest learning curve, and fully explainable in a demo.
  - **pycasbin (Apache-2.0, in-process, no server)**: put role hierarchy in `g` and capabilities in `p`. For the subtree, encode the org path as the domain (`/acme/emea/sales`) and use `keyMatch(r.dom, p.dom)` with policies like `p, manager, /acme/emea/*, metrics, read`. Low-medium curve, and policies can live in CSV or DB (SQLAlchemy adapter).
  - **OpenFGA**: the most natural modeling of hierarchies (`parent` relation), with reverse lookups ("which nodes can X see?") via ListObjects. Costs an extra container and medium learning curve.
  - **Cerbos**: good if rules are attribute-heavy. You pass `ancestors` as an attribute. Extra container.
  - **OPA/Rego**: powerful but the steepest curve, so not recommended for a hackathon.
  - **Oso OSS**: avoid (deprecated).
  - **Postgres RLS + ltree**: enforce row visibility with `USING (org_path <@ current_setting('app.scope')::ltree)`, set per request via `SET LOCAL`. This is the researcher's sketch, not from a source. Good as a second layer and a strong "secure by design" story; capability checks still live in the app.
- "View As" implementation: the server computes effective permissions for the impersonated (role, scope) only if the real user is an admin (or the session is a demo). Filter both REST responses and the SSE stream through the same `allowed()` function, and expose `/me/permissions` so the UI hides disallowed nodes/actions. Never trust client-side hiding alone.

### Gaps
- Could not fetch Casbin's "Nested Organizations" guide content to confirm a first-class subtree syntax exists in 2026.
- No source found with a complete, benchmarked ltree RLS policy.
- OpenFGA/Cerbos/OPA license and CNCF status details not re-verified this session.

## Low-code/no-code builder patterns for configurable metrics/playbooks

### Takeaway
Use react-jsonschema-form (rjsf) v6 with the official `@rjsf/shadcn` theme. Store each metric/playbook definition as JSON Schema + uiSchema, and the same schema validates server-side with Pydantic/jsonschema. A React Flow canvas can double as the visual playbook builder: each node type maps to a JSON Schema for its config panel.

### Cited Findings
- rjsf v6 line adds a new `@rjsf/shadcn` theme; requires `@rjsf/core`, `@rjsf/utils`, `@rjsf/validator-ajv8` ≥ 6 — [rjsf v6 upgrade guide](https://rjsf-team.github.io/react-jsonschema-form/docs/migration-guides/v6.x%20upgrade%20guide); [npm @rjsf/shadcn](https://npmjs.com/package/@rjsf/shadcn)
- rjsf is actively released: v6.0.0 stable followed by 6.1.1 and 6.7.0 (6.7.0 updated the shadcn theme's dependency). Sources disagree on the exact latest version (pkgstats shows 6.6.2, npm snapshot 6.0.0-beta.10, both cached at different times) — [newreleases v6.7.0](https://newreleases.io/project/github/rjsf-team/react-jsonschema-form/release/v6.7.0); [pkgstats](https://www.pkgstats.com/pkg:@rjsf/shadcn); [GitHub releases](https://www.github.com/rjsf-team/react-jsonschema-form/releases)
- rjsf themes list (MUI, Mantine-style community, daisyUI, PrimeReact, shadcn, etc.) — [rjsf themes docs](https://rjsf-team.github.io/react-jsonschema-form/docs/usage/themes); [npm @rjsf/daisyui](https://npmjs.com/package/@rjsf/daisyui); [npm @rjsf/primereact](https://npmjs.com/package/@rjsf/primereact)
- **[bg]** Alternatives: JSON Forms (EclipseSource, MIT, React/Angular/Vue renderers); Pydantic `model_json_schema()` generates JSON Schema from backend models, so FastAPI already exposes schemas in OpenAPI — [jsonforms.io](https://jsonforms.io/); [Pydantic JSON Schema](https://docs.pydantic.dev/latest/concepts/json_schema/)

### Inferences
- Single source of truth: define `MetricConfig`/`PlaybookStep` as Pydantic models, serve `model_json_schema()` at `/schemas/{type}`, and render it with rjsf in a side panel when a React Flow node is selected. Saving validates via Pydantic. This gives a "no-code configuration" story with very little code.
- Gate the builder with RBAC capabilities (e.g., `playbook:edit` only for manager+ in that subtree). Use rjsf `readonly`/`disabled` in uiSchema for viewers.
- Metric formulas: keep to a safe expression mini-language (e.g., a whitelisted arithmetic over named metrics) rather than eval.

### Gaps
- Exact current rjsf version as of Dec 2026 unconfirmed; JSON Forms 2026 status not re-verified.
