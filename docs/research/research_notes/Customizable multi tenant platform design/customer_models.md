# Customer-supplied ML models in a multi-tenant analytics SaaS: integration contract and security design

Research date: 2026-12-03. Source dates noted where the page carried one; most vendor docs are "living" pages fetched on this date.

## 1. Inference protocols and contracts (KServe/Open Inference Protocol V2, Seldon, BentoML, MLflow, Ray Serve; batch vs online; schemas; versioning)

### Takeaway
There are two widely adopted wire formats worth copying: the Open Inference Protocol (OIP / "KServe V2") tensor format, and the MLflow/Databricks "dataframe_split -> {predictions}" format. For a tabular analytics product, a small platform-defined JSON contract modelled on OIP's endpoint layout (health, metadata, infer, version in the path) and on Snowflake's row-numbered batch format is easier for tenants to implement than raw tensors. Accepting OIP and MLflow formats as optional adapters gives compatibility with KServe, Seldon MLServer and Databricks for free.

### Cited Findings
**Open Inference Protocol (V2) REST spec**
- Endpoints: `POST v2/models/<name>[/versions/<version>]/infer`; `GET v2/models/<name>[/versions/<version>]` for metadata; `GET .../ready` for model readiness; `GET v2/health/live` and `GET v2/health/ready`; `GET v2` for server metadata. The version segment is optional, and without it the server picks a version by its own policy. — [OIP REST spec](https://raw.githubusercontent.com/kserve/open-inference-protocol/main/specification/protocol/inference_rest.md)
- Request: optional `id` (echoed in the response), optional `parameters`, and `inputs`, an array of tensors each with `name`, `shape`, `datatype`, optional `parameters` and `data`. An optional `outputs` array selects outputs. Response: `model_name`, optional `model_version`, `id`, `parameters`, `outputs` (same tensor shape). Tensor data is row-major and may be nested or flat. — [OIP REST spec](https://raw.githubusercontent.com/kserve/open-inference-protocol/main/specification/protocol/inference_rest.md)
- Datatypes: BOOL, UINT8-64, INT8-64, FP16/FP32/FP64, BYTES. The spec calls out FP16/BF16 as awkward to carry in JSON. Errors are an HTTP error status (typically 400) with body `{"error": "<message>"}`. — [OIP REST spec](https://raw.githubusercontent.com/kserve/open-inference-protocol/main/specification/protocol/inference_rest.md)
- Model metadata returns `name`, `versions`, `platform`, `inputs` and `outputs`, each tensor with `name`, `datatype` and `shape`. Variable dimensions are written as -1. This lets a caller discover and validate the schema. — [OIP REST spec](https://raw.githubusercontent.com/kserve/open-inference-protocol/main/specification/protocol/inference_rest.md)

**MLflow model serving**
- The local scoring server exposes `POST /invocations`, `/ping` and `/health` (the same check), and `/version`. Content-Type is `application/json` or `application/csv`. — [MLflow docs: deploy model locally](https://mlflow.org/docs/latest/ml/deployment/deploy-model-locally/)
- Accepted JSON keys: `dataframe_split` (pandas split orientation), `dataframe_records` (discouraged because column order isn't guaranteed), `instances` and `inputs` (TF Serving-style tensors), plus optional `params`, which must be declared in the model signature. JSON is cast to the model signature's types. Binary must be base64 and datetimes ISO 8601. The server is built on FastAPI. — [MLflow docs](https://mlflow.org/docs/latest/ml/deployment/deploy-model-locally/)

**Databricks Model Serving (page updated 2026-12-02)**
- Accepts `dataframe_split` (recommended), `dataframe_records`, `instances`, `inputs`, and, in Public Preview, a serialized KServe v2 `ModelInferRequest` protobuf (`application/x-protobuf` / `application/vnd.kserve.protobuf`) on endpoints deployed after 2026-07-09. — [Databricks: query custom model endpoints](https://docs.databricks.com/aws/en/machine-learning/model-serving/score-custom-model-endpoints)
- Responses are `{"predictions": [...]}`. The JSON and protobuf request limit is 16 MB. Auth is by Databricks token, with M2M OAuth recommended for production. Route-optimized endpoints accept only OAuth. — [Databricks](https://docs.databricks.com/aws/en/machine-learning/model-serving/score-custom-model-endpoints)

**Snowflake external functions (row-batch contract)**
- The request body is `{"data": [[row_index, arg1, arg2, ...], ...]}`, with a 0-based row index first. The response must be `{"data": [[row_index, result], ...]}` with the same row numbers in the same order, one value per row (which may be an object). Dates and timestamps are sent as strings and NULL as JSON null. — [Snowflake: external function data format](https://docs.snowflake.com/en/sql-reference/external-functions-data-format)
- Headers include `sf-external-function-format: json`, `sf-external-function-format-version: 1.0`, `sf-external-function-current-query-id` and `sf-external-function-query-batch-id`. The batch ID can serve as an idempotency token but is opaque and shouldn't be parsed. An optional `Content-MD5` response header lets Snowflake verify integrity. — [Snowflake](https://docs.snowflake.com/en/sql-reference/external-functions-data-format)
- 200 means done, 202 means still processing (Snowflake then polls with GET), and any other code is an error. The docs warn against assuming each row is sent exactly once. — [Snowflake](https://docs.snowflake.com/en/sql-reference/external-functions-data-format)

**BentoML**
- Current BentoML defines API inputs and outputs with Pydantic types (the input spec should subclass `pydantic.BaseModel`). Older 1.1.x IO descriptors generated OpenAPI specs. Adaptive (server-side) batching is off by default in current docs and enabled via `@bentoml.api`. Order within a batch is not guaranteed. The 1.1.x docs conflict: they say batching was on by default and that 503 is returned when the latency limit can't be met. — [BentoML IO types](https://docs.bentoml.com/en/latest/build-with-bentoml/iotypes.html); [BentoML adaptive batching](https://bentoml.readthedocs.io/en/latest/guides/adaptive-batching.html); [BentoML 1.1.11 batching](https://docs.bentoml.com/en/v1.1.11/guides/batching.html)

### Inferences
- Suggested platform contract, "Kairo Model Contract v1". Tenants implement two required endpoints and one optional:
  - `GET /v1/metadata` returns `{model_name, model_version, kind: forecast|risk_score|anomaly, inputs:[{name, dtype, required}], outputs:[{name, dtype}], max_batch_rows}`. This mirrors OIP metadata, and the platform validates against it at registration and on every response.
  - `POST /v1/predict` takes `{request_id, contract_version:"1", model_version?, tenant_ref, rows:[{row_id, entity_id, ts, features:{...}}], params:{horizon?, ...}}` and returns `{request_id, model_version, predictions:[{row_id, value | values[], lower?, upper?, score?, label?, explanation?}]}`. Row IDs must round-trip, as in Snowflake's `data` row index.
  - Optional `GET /v1/health`.
  - Output types per `kind`: a forecast is `{ts, yhat, yhat_lower, yhat_upper}`, a risk score is `{score in [0,1], label?, reasons[]?}`, and an anomaly is `{ts, is_anomaly, score}`. This matches what dashboards need, much as Grafana ML emits `:anomalous` and `:outliers` series (see section 4).
- Always record `model_version` from the response on each stored prediction, so dashboards can show lineage and compare versions. Treat "no version in path = provider picks" (the OIP semantics) as acceptable only for online calls, and pin a version for scheduled batch jobs.
- Prefer batch (scheduled, chunked, row-numbered, idempotent by batch ID) for dashboards and analysis. Use online calls only for interactive "what-if" scoring with a strict timeout. Most analytics use cases (forecasts, nightly risk scores) are batch.
- Offer adapters so tenants with existing serving stacks don't have to write a shim: an "OIP V2" adapter (KServe, MLServer, Triton) and an "MLflow/Databricks `dataframe_split`" adapter. Both are well-specified formats, as cited above.

### Gaps
- I did not fetch primary docs for Ray Serve or Seldon Core 2 / MLServer in this pass. The MLServer docs URL redirected to docs.seldon.ai and wasn't fetched. That MLServer implements OIP V2 is widely stated but not verified here.
- OIP's gRPC spec and binary-tensor extension weren't reviewed. JSON is assumed to be enough for tabular payloads.
- Snowflake batch size limits aren't stated on the data-format page.

## 2. Integration styles: outbound call to a customer-hosted endpoint, platform-hosted model upload (ONNX, MLflow pyfunc) in a sandbox, and push (customer posts predictions to an ingest API)

### Takeaway
Ship in this order: (1) push/ingest, which is safest and cheapest; (2) outbound calls to customer-hosted endpoints through a hardened egress path; (3) platform-hosted ONNX only, deferred. Defer running arbitrary pyfunc/pickle models, because that means running untrusted Python (see section 5). Large vendors mostly choose (2): they call a customer endpoint through a controlled proxy rather than running customer code.

### Cited Findings
- **Push, as in Datadog custom metrics:** `POST /api/v2/series` authenticates with a `DD-API-KEY` header. Payloads are capped at 500 KB, or under 5 MB decompressed for compressed bodies (deflate, zstd1 or gzip). Timestamps can be at most 10 minutes in the future or 1 hour in the past. Responses are 202 accepted, 400, 403, 408, 413 and 429. — [Datadog Submit metrics](https://docs.datadoghq.com/api/latest/metrics/submit-metrics.md)
- **Outbound through a proxy, as in Snowflake:** Snowflake never calls the remote service directly. It goes through a cloud HTTPS proxy service (API Gateway or APIM) configured in an API integration object, with an allowed-prefix list that restricts which endpoints can be reached. Snowflake recommends securing the proxy, for example with AWS SigV4 plus a resource policy. — [Snowflake: securing external functions](https://docs.snowflake.com/en/sql-reference/external-functions-security); [Snowflake: external functions intro](https://docs.snowflake.com/en/sql-reference/external-functions-introduction)
- **Outbound, as in Salesforce Einstein Studio BYOM:** models stay on SageMaker (GA August 2023), Vertex AI (announced November 2023) or Databricks (March 2024 post). The customer registers the serving endpoint URL and an auth token in Einstein Studio, and predictions flow back into Salesforce. — [Salesforce Developers blog 2023-08](https://developer.salesforce.com/blogs/2023/08/bring-your-own-ai-models-to-salesforce-with-einstein-studio); [Salesforce + Databricks 2024-03](https://developer.salesforce.com/blogs/2024/03/use-model-builder-to-integrate-databricks-models-with-salesforce); [TechCrunch 2023-08-04](https://techcrunch.com/2023/08/04/salesforce-einstein-studio-lets-you-bring-your-own-model-starting-with-amazon-sagemaker)
- **Outbound, as in Power BI:** Power Query's Azure ML integration lists models the user can access, and "Invoke" adds the model output as a new column and records it as an applied query step. DirectQuery isn't supported. AutoML for dataflows v1 is retired in favour of Fabric. Users without the built-in connector call endpoints with `Web.Contents()`. — [Microsoft Learn: AI with dataflows](https://learn.microsoft.com/hr-hr/power-bi/transform-model/dataflows/dataflows-machine-learning-integration); [Microsoft archive blog](https://learn.microsoft.com/en-us/archive/blogs/machinelearning/invoking-azure-machine-learning-web-services-from-excel-spreadsheets)
- **Platform-hosted:** Snowflake runs customer Python (Snowpark) and rebuilt that sandbox on gVisor, according to its engineering blog title. The page returned 403, so details are unverified. — [Snowflake engineering blog (title only)](https://www.snowflake.com/en/blog/engineering/rebuild-snowpark-execution-sandbox-with-gvisor/)

### Inferences
- **Push / ingest API.** The tenant runs the model wherever they like and posts results. Safety: highest, with no outbound calls, no SSRF and no foreign code. Effort: low, since it is one FastAPI route plus a predictions table keyed by (tenant, model_id, model_version, entity_id, ts). Downsides: the platform cannot trigger fresh scoring, and data has to leave the platform for the customer to train and score, through an export API. Copy Datadog's limits pattern: a body cap, a timestamp window, 202 with async processing, and 413/429. Use per-tenant scoped API keys (`predictions:write` scoped to a model_id).
- **Outbound HTTPS to a customer endpoint.** This lets the platform score on schedule or on demand with platform-held features. Safety: medium, because it needs the SSRF and egress controls in section 3 and sends tenant data out (data minimisation). Effort: medium, roughly an egress proxy, a signing library, a worker queue, circuit breakers and schema validation.
- **Platform-hosted upload.** ONNX is a declarative graph run by onnxruntime, with no arbitrary Python, so it is far less risky than MLflow pyfunc, which unpickles and executes arbitrary Python on load. Even ONNX should run in a separate, resource-limited worker with no network. Effort: high, covering model registry, resource quotas, runtime upgrades and per-tenant noisy-neighbour isolation. Defer this.
- Recommended for a small team: v1 is push plus outbound (batch-first), v2 adds hosted ONNX in a no-network worker, and pyfunc/arbitrary Python waits for a real customer demand and a microVM sandbox.

### Gaps
- No primary source was found on onnxruntime's security posture against malicious model files (for example parser CVEs). The ONNX-is-safer claim is reasoned, not cited.
- Snowpark gVisor details couldn't be fetched (403).
- The current status of Salesforce BYOM (Snowflake support, renamed products) after 2024 wasn't verified.

## 3. Security: SSRF and egress allow-lists, DNS rebinding, request signing (HMAC), mTLS, secret storage, timeouts, circuit breakers, rate limits, payload size, data minimisation

### Takeaway
Treat every tenant-supplied URL as hostile. Route all model calls through a dedicated egress proxy (Smokescreen-style) in an isolated subnet. Resolve DNS once, validate every resolved IP, connect to that IP, disable redirects, and block private, link-local and metadata ranges including IPv6 and mapped forms. Sign outbound requests and verify inbound pushes with the Standard Webhooks scheme (HMAC-SHA256 over id.timestamp.body, or ed25519), with a 5-minute replay window and secret rotation. Wrap calls in tight timeouts, size caps, per-tenant rate limits and circuit breakers.

### Cited Findings
**SSRF (OWASP cheat sheet)**
- Prefer allow-lists, and compare normalized values exactly, never by substring or suffix. Don't accept full URLs where avoidable: take a host and build scheme, port and path yourself. Reject input that different parsers might read as different hosts. "Deny-lists are bypass-prone. Prefer allow-lists." — [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- DNS rebinding / TOCTOU: resolve once, validate every A and AAAA result, and connect only to a validated IP. Keep the original hostname for the Host header, SNI and certificate verification. Apply the same checks on retries and fallbacks. Monitor allow-listed domains for private resolutions. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- Disable automatic redirects. Block loopback, RFC 1918, link-local, multicast and special-purpose ranges, plus IPv6 fc00::/7, fe80::/10, ::1 and ff00::/8. Normalize IPv4-mapped (::ffff:0:0/96) and NAT64 (64:ff9b::/96) addresses before checking. Block metadata endpoints: 169.254.169.254, fd00:ec2::254, metadata.google.internal, ECS 169.254.170.2 and EKS Pod Identity 169.254.170.23. Use IMDSv2. Layer network egress rules and segmentation over application checks. — [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)
- Stripe's Smokescreen is an MIT-licensed HTTP CONNECT egress proxy. It resolves names and allows only publicly routable IPs, keeps per-role hostname ACLs (open, report or enforce) with safe wildcard rules, identifies clients by mTLS certificate, and centralizes egress so partners can allow-list stable IPs. Its docs warn that ACLs match the requested hostname, not the resolved IP, so IP rules are needed too. v1 gets fixes, while v2 (on master) is pre-release but used internally at Stripe. — [stripe/smokescreen](https://github.com/stripe/smokescreen)
- Standard Webhooks also recommends sending outbound webhooks through a filtering proxy such as Smokescreen and running workers in a private subnet with no access to internal services. — [Standard Webhooks spec](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)

**Request signing**
- Stripe: the `Stripe-Signature` header carries `t=<unix>` and one or more `v1=` HMAC-SHA256 signatures computed over `"{t}.{raw_body}"` with the endpoint secret (`whsec_...`). Compare in constant time and accept if any `v1` matches. Ignore other schemes to prevent downgrade. The library tolerance defaults to 5 minutes, and 0 disables the check. Each retry gets a fresh timestamp and signature. When a secret is rolled the old one can stay valid for up to 7 days, with one signature per active secret. Verification needs the raw, unmodified body. Stripe also publishes egress IPs for allow-listing and accepts only TLS 1.2/1.3. Redirects are treated as failures. — [Stripe webhooks docs](https://docs.stripe.com/webhooks)
- GitHub: `X-Hub-Signature-256: sha256=<hex HMAC-SHA256 of raw payload>`, compared in constant time. The docs describe no timestamp or replay protection, and the legacy `X-Hub-Signature` uses SHA-1. — [GitHub docs](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)
- Standard Webhooks headers are `webhook-id`, `webhook-timestamp` and `webhook-signature`, the last a space-delimited versioned list. Symmetric `v1` is HMAC-SHA256 base64 over `msg_id.timestamp.payload`. Asymmetric `v2a` is ed25519 over `endpoint_id.msg_id.timestamp.payload` and is recommended (v1a is deprecated). Secrets are 24-64 random bytes, `whsec_` prefixed, with `whsk_`/`whpk_` for asymmetric keys. Rotation works by multiple signatures. `webhook-id` gives idempotency. Suggested timeout is 15-30 s, with retries using exponential backoff and jitter over about 75 h. 410 disables the endpoint, 429/502/504 trigger throttling, and payloads should ideally stay under about 20 KB with links for large data. — [Standard Webhooks spec](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)
- The Standard Webhooks steering committee includes engineers from Zapier, Twilio, Svix, Kong, ngrok, Supabase and others. The site claims adoption by several AI labs and use in MCP Events. That is a self-reported claim. — [standardwebhooks.com](https://www.standardwebhooks.com/)

**Auth to customer endpoints (how vendors do it)**
- Databricks recommends M2M OAuth over PATs for production. Salesforce BYOM stores the endpoint URL plus an auth token. Snowflake keeps credentials in an API integration object and authenticates to the cloud proxy (IAM / SigV4) rather than storing a static secret, though an optional API key can be set. — [Databricks](https://docs.databricks.com/aws/en/machine-learning/model-serving/score-custom-model-endpoints); [Salesforce 2024-03](https://developer.salesforce.com/blogs/2024/03/use-model-builder-to-integrate-databricks-models-with-salesforce); [Snowflake security](https://docs.snowflake.com/en/sql-reference/external-functions-security)

**Size limits and timeouts as seen in products**
- Databricks: 16 MB per request. Datadog: 500 KB, or 5 MB decompressed. Standard Webhooks: about 20 KB recommended and 15-30 s timeout. — [Databricks](https://docs.databricks.com/aws/en/machine-learning/model-serving/score-custom-model-endpoints); [Datadog](https://docs.datadoghq.com/api/latest/metrics/submit-metrics.md); [Standard Webhooks](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md)

### Inferences
Concrete security design for a FastAPI backend:
1. **Endpoint registration.**
   - Require `https://` on port 443 only, with no userinfo, no IP-literal hosts and no custom ports in v1.
   - Validate the URL, resolve it, and reject if any A or AAAA record is non-public.
   - Ownership check: the platform calls `GET /v1/metadata` with a signed challenge and the endpoint must echo an HMAC. This proves the tenant controls it and stops the platform being aimed at third parties.
   - Store as `(tenant_id, model_id, base_url, auth_mode, secret_ref, contract_version, status)`.
2. **Egress path.**
   - Model-call workers run in a separate container or subnet whose only route out is the egress proxy (Smokescreen, or an equivalent envoy/squid with an IP deny-list).
   - In app code, use httpx with `follow_redirects=False`, a custom transport that resolves once and pins the validated IP while keeping SNI and Host as the hostname, and re-checks every connect.
   - Workers hold no cloud credentials. Block IMDS at the network layer.
3. **Signing outbound calls.**
   - Use Standard Webhooks headers (`webhook-id` = request_id, timestamp, `v1,` HMAC) with a per-endpoint secret, so tenants can use off-the-shelf verification libraries in about 9 languages. Optionally offer v2a ed25519 so tenants hold only a public key.
   - Optional modes: tenant-supplied bearer token / OAuth client-credentials (Databricks-style), and mTLS with a platform client cert for enterprise tenants.
4. **Inbound push.**
   - Accept either a per-tenant scoped API key, or the same Standard Webhooks HMAC scheme verified against the raw body.
   - Enforce a 300 s timestamp tolerance, dedupe on `webhook-id`, cap the body (for example 1-5 MB, with gzip and a decompressed-size cap to stop zip bombs), and keep a Datadog-style timestamp window on prediction rows.
5. **Secrets.**
   - Store only a `secret_ref`. The secret itself is envelope-encrypted with a KMS key or held in a vault, never in logs.
   - Show the secret once and support rotation with dual validity, as with Stripe's 7-day overlap.
6. **Resilience.**
   - Connect timeout about 3 s. Read timeout 10-30 s for batch and 2-5 s for interactive.
   - Response size cap enforced while streaming.
   - Per-tenant concurrency limit and token-bucket rate limit, plus a per-endpoint circuit breaker (open after N consecutive failures or timeouts, half-open probe).
   - Auto-disable on 410 or a sustained breaker-open state, and notify the tenant.
   - Retry with backoff and jitter using the same `webhook-id` so it stays idempotent.
7. **Response validation.**
   - Treat responses as untrusted data: JSON only, Pydantic-validated against the declared output schema, values range-checked, strings length-capped and HTML-escaped in dashboards.
   - Never evaluate expressions from responses.
8. **Data minimisation.**
   - Send only the features the model declared in metadata, never whole rows.
   - Use pseudonymous `entity_id` instead of names or emails. A per-model column allow-list is approved by a tenant admin.
   - Log metadata (counts, latency, status) but not payloads, and keep an audit trail of what data left the platform and when.
9. **Tenant isolation.**
   - Every stored prediction carries `tenant_id`, and queries are filtered by it. Model IDs are never shared across tenants.
   - A tenant's endpoint can only receive that tenant's data.

### Gaps
- I didn't find a maintained Python library equivalent to Smokescreen. Older libraries such as `advocate` exist but their maintenance status wasn't verified, so the recommendation is a network-level proxy plus a custom httpx transport.
- Circuit breaker and rate-limit parameters above are engineering judgement, not cited benchmarks.
- mTLS operational details (CA management, cert rotation for tenants) weren't researched in depth.

## 4. How products do this (Snowflake external functions, Databricks model serving, Salesforce Einstein BYOM, Power BI/Azure ML, Grafana ML, Datadog ingestion)

### Takeaway
The common pattern is that the platform never runs customer model code. It either calls a customer or cloud-hosted endpoint through a controlled, credentialed channel (Snowflake, Salesforce, Power BI, Databricks as the target), or accepts pushed results (Datadog). Built-in ML (Grafana) produces derived series such as forecast bands and binary anomaly flags that dashboards and alerts consume. That output shape is the one to standardize on.

### Cited Findings
- **Snowflake:** SQL-callable external functions go through a cloud proxy (API Gateway, APIM or Google API Gateway). Credentials and allowed prefixes live in an API integration object. Data moves as row-numbered JSON batches, with async results via 202 and polling. — [Snowflake security](https://docs.snowflake.com/en/sql-reference/external-functions-security); [Snowflake data format](https://docs.snowflake.com/en/sql-reference/external-functions-data-format)
- **Databricks:** serving endpoints accept MLflow-style JSON and, since 2026, KServe v2 protobuf (preview). They return `{"predictions": [...]}`, have a 16 MB limit and use OAuth. Databricks is often the target of other platforms' BYOM, as with Salesforce and Power BI examples using Bearer tokens. — [Databricks](https://docs.databricks.com/aws/en/machine-learning/model-serving/score-custom-model-endpoints)
- **Salesforce Einstein Studio BYOM:** the customer registers an external model endpoint (SageMaker, Vertex AI, Databricks) with URL and token. Predictions are used in Salesforce workflows with "zero ETL" data access from Data Cloud. — [Salesforce Developers blog 2023-08](https://developer.salesforce.com/blogs/2023/08/bring-your-own-ai-models-to-salesforce-with-einstein-studio); [AWS ML blog](https://aws.amazon.com/blogs/machine-learning/bring-your-own-ai-using-amazon-sagemaker-with-salesforce-data-cloud)
- **Power BI:** the Azure ML invoke step in Power Query adds a prediction column, gated by the user's Azure ML read access. It is not available with DirectQuery. — [Microsoft Learn](https://learn.microsoft.com/hr-hr/power-bi/transform-model/dataflows/dataflows-machine-learning-integration)
- **Grafana Cloud ML:** metric forecasting produces prediction intervals, and values outside the interval yield an `:anomalous` metric. Outlier detection (DBSCAN or MAD) across at least 3 series produces a binary `:outliers` metric. It works across Prometheus, Postgres, Snowflake, BigQuery and other sources, and the generated series are not billed as active series. — [Grafana ML docs](https://grafana.com/docs/grafana-cloud/machine-learning/machine-learning/); [Grafana outlier query and alerting](https://grafana.com/docs/grafana-cloud/machine-learning/machine-learning/outlier-detection/query-and-alerting/)
- **Datadog:** push ingestion with an API key, size and timestamp windows, and 202 async acceptance. — [Datadog](https://docs.datadoghq.com/api/latest/metrics/submit-metrics.md)

### Inferences
- Store all model output, whether pushed or pulled, as derived time series or entity scores in one schema: `(tenant_id, model_id, model_version, entity_id, ts, value, lower, upper, score, label, run_id, received_at)`. Dashboards can then plot forecast bands and anomaly flags the way Grafana does, and analysis queries can join scores to native data.
- Copy Snowflake's "integration object" idea: a tenant admin creates a Model Integration (endpoint, auth, allowed columns, schedule), and analysts reference it by name. This separates privileged configuration from everyday use.
- Copy Power BI's "prediction as a derived column/step" UX: in analysis, "Score with model X" adds a column, and the lineage (model_version, run_id) is recorded.

### Gaps
- No primary docs were fetched for Grafana bring-your-own-model; Grafana ML appears to be built-in algorithms only. The Datadog page doesn't state rate limits. Power BI/Fabric's current (2026) Azure ML integration status beyond what's cited wasn't confirmed.

## 5. Running untrusted Python safely, if ever needed (gVisor, Firecracker, WASM/Pyodide), and why to defer it

### Takeaway
Language-level Python sandboxing doesn't work. Real isolation needs a gVisor or Firecracker sandbox, or a WASM runtime with a restricted package set, plus separate controls for secrets, egress and time limits. That is significant infrastructure and ongoing security work. Snowflake had to rebuild its Snowpark sandbox on gVisor. For a small team, push and outbound (customer-hosted) plus optionally ONNX cover the need without running untrusted code.

### Cited Findings
- Firecracker gives each sandbox its own guest kernel in a KVM microVM, with a small device model and jailer. It needs `/dev/kvm`, boots in under 125 ms, and is recommended for genuinely untrusted or syscall-heavy code when you control the hardware or have bare metal. — [Fly.io: Firecracker vs gVisor (2026-09-09)](https://fly.io/learn/firecracker-vs-gvisor/)
- gVisor runs a userspace kernel (the Sentry, in Go) that intercepts syscalls, with a Gofer mediating file access. It runs on any Linux (systrap inside VMs) and integrates with Docker (`--runtime=runsc`) and Kubernetes (`runtimeClassName`). Every syscall pays overhead, it implements only a subset of the ABI, and it doesn't claim protection against hardware side channels. — [Fly.io (2026-09-09)](https://fly.io/learn/firecracker-vs-gvisor/)
- Neither primitive controls credentials or reachability. Keep secrets outside the sandbox, deny egress by default, and enforce hard time limits. — [Fly.io](https://fly.io/learn/firecracker-vs-gvisor/)
- Snowflake rebuilt Snowpark's execution sandbox with gVisor, per its engineering blog. The body couldn't be fetched (403). — [Snowflake engineering blog](https://www.snowflake.com/en/blog/engineering/rebuild-snowpark-execution-sandbox-with-gvisor/)
- Pyodide (CPython on WASM) gets isolation from the WASM runtime but has a limited package set and no subprocess. Sources conflict on server-side use: Simon Willison (June 2026) says server-side Pyodide isn't supported, while other vendor posts claim it runs server-side, for example inside Deno via langchain-sandbox. — [Simon Willison 2026-06-06](https://simonwillison.net/2026/jun/6/micropython-in-a-sandbox); contradicted by [Morph python-sandbox (vendor)](https://www.morphllm.com/python-sandbox)
- Practitioner sources agree that in-process approaches (RestrictedPython, stripped `__builtins__`, PyPy sandbox) have been bypassed through Python introspection. Sandbox the process or VM, not the language. — [Morph python-sandbox (vendor, 2026)](https://www.morphllm.com/python-sandbox); [Grist community thread](https://community.getgrist.com/t/what-is-best-suited-as-sandbox-between-gvisor-and-pyodide/3631)

### Inferences
- Reasons to defer:
  - MLflow pyfunc and pickle-based models execute arbitrary code on load, so they need full sandboxing.
  - Each tenant's dependency set (sklearn, torch versions) needs custom images or build pipelines.
  - Noisy-neighbour CPU and memory isolation and GPU scheduling add work.
  - Sandbox CVE patching is ongoing.
  - Egress denial is still needed on top.
  - The customer-hosted endpoint pattern already used by Snowflake, Salesforce and Power BI delivers the product value.
- If it ever becomes necessary:
  - Start with ONNX in onnxruntime in a no-network, read-only, resource-limited (cgroups) container under gVisor `runsc`. That is Kubernetes-friendly.
  - Move to Firecracker microVMs (or a managed sandbox provider) only for arbitrary Python.
  - In all cases, use a separate node pool, no secrets inside, default-deny egress, wall-clock and memory limits, and only JSON in and out over a queue.

### Gaps
- No head-to-head benchmark of Pyodide, gVisor and Firecracker was found. An arXiv comparative study (2606.08433) appeared in search but wasn't read.
- Several sandbox sources are vendor or practitioner blogs (Morph, dev.to), so treat their specifics as unverified.
