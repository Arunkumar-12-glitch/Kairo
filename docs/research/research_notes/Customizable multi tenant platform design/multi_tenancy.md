# Multi-tenant white-label analytics platform: isolation, encryption, provider access, white-labelling

Research date: 2026-12-03. Scope: a small team (Python/FastAPI, Postgres likely, DuckDB for time series) running a white-label analytics platform where the provider operates the service but should not be able to read tenant data. Source dates are given where the page shows one.

## Pool vs bridge vs silo isolation, and Postgres row-level security (RLS): patterns, pitfalls, performance

### Takeaway
AWS's silo, pool and bridge terms are still the standard words for this choice. Bridge (a mix of silo and pool) is the realistic default: pool the cheap, low-sensitivity parts and silo the parts with regulatory or noisy-neighbour concerns. Postgres RLS works for pooled tenant isolation, but it is a defence-in-depth layer with well-known traps: pooled connections leaking tenant context, owner and superuser bypass, missing FORCE, and per-row function evaluation. Several 2025-2026 sources say not to rely on it alone.

### Cited Findings
- **Silo** means dedicated resources per tenant, from a whole stack down to a separate database. Even a silo still uses shared identity, onboarding and operations, which is what separates SaaS from a managed-service model. — [AWS Well-Architected SaaS Lens: Silo, Pool, and Bridge Models](https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/silo-pool-and-bridge-models.html)
- **Pool** means tenants share resources (compute, storage, messaging) for economies of scale. **Bridge** means a mix: for example, some microservices are siloed because of the data's regulatory profile or noisy-neighbour behaviour, while others are pooled for agility and cost. — [AWS SaaS Lens](https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/silo-pool-and-bridge-models.html)
- AWS says tenant isolation is separate from authentication and authorization: "a user could be authenticated and authorized, and still access the resources of another tenant". Isolation must use tenant context to scope every resource access. (The AWS "SaaS Architecture Fundamentals" whitepaper page is now marked "for historical reference only", though the concepts are unchanged.) — [AWS SaaS Architecture Fundamentals: Tenant isolation](https://docs.aws.amazon.com/whitepapers/latest/saas-architecture-fundamentals/tenant-isolation.html)
- Azure guidance (updated 2025-06-12) says that with fewer than about 10 tenants, a full control plane may not be needed and manual, scripted processes are acceptable, but tenants and their configuration should still be tracked in one central place. — [Azure Architecture Center: Multitenant control planes](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)
- **RLS patterns (Crunchy Data, 2024-04-03):** (a) one database role per tenant, with policies comparing a row's org ID to `current_user`, which the author calls "a lot of overhead"; (b) a shared application role, with the tenant ID set as a session variable and read in the policy with `current_setting(...)`, set by a request hook before any query runs. Put the org/tenant ID column on every table. — [Crunchy Data: Row Level Security for Tenants in Postgres](https://www.crunchydata.com/blog/row-level-security-for-tenants-in-postgres)
- **Connection-pooling leak:** a plain `SET`, or `set_config(..., false)`, persists on a pooled connection, so the next client can inherit the previous tenant's context under PgBouncer transaction pooling. The fix is `SET LOCAL` or `set_config(..., true)` inside an explicit transaction, so the setting reverts at commit. Reads that run outside a transaction (bare SELECTs) have no safe place for the setting. Do not rely on `DISCARD ALL` or `server_reset_query`: one source says the reset query is skipped by default in transaction mode. — [DEV: Why tenant context must be scoped per transaction](https://dev.to/m_zinger_2fc60eb3f3897908/why-tenant-context-must-be-scoped-per-transaction-3aop); [django-rls-tenants connection pooling guide](https://dvoraj75.github.io/django-rls-tenants/guides/connection-pooling). These are community sources; check `server_reset_query` behaviour against the PgBouncer docs.
- **Bypass roles and other footguns (Bytebase, 2025-09-05):**
  - Superusers and `BYPASSRLS` roles always bypass RLS. Table owners bypass it unless `FORCE ROW LEVEL SECURITY` is set. Never grant `BYPASSRLS` to app roles, and test as the non-owner app role.
  - Views are SECURITY DEFINER by default and bypass RLS; use `security_invoker = true` (Postgres 15+).
  - `USING` without `WITH CHECK` lets users insert rows they can't read back.
  - Permissive policies combine with OR, so use `AS RESTRICTIVE`.
  - A global unique index leaks whether a value exists in another tenant; scope uniqueness per tenant, e.g. `(tenant_id, lower(email))`.
  - Materialized views and exports escape the policies.
  - Blocked rows fail silently: you get fewer rows, not an error.
  - Timing side channels exist, and CVE-2019-10130 leaked data through planner statistics.

  — [Bytebase: Common Postgres RLS footguns](https://www.bytebase.com/blog/postgres-row-level-security-footguns/)
- **RLS performance:**
  - Non-LEAKPROOF functions in policies stop index pushdown and can force full table scans.
  - Policy columns need indexes (composite indexes for AND conditions).
  - Complex subqueries in a policy run per candidate row.

  — [Bytebase](https://www.bytebase.com/blog/postgres-row-level-security-footguns/)
- PlanetScale (2026-04-30) found that wrapping the policy function or `current_setting` in a subselect lets Postgres cache it as an InitPlan. That cut EXPLAIN cost from 34,828.69 to 10,095.70 (about 3.4x), with actual latency gains described as "much larger than 3x" (shown only in a chart). Marking the function `STABLE` alone is not enough. — [PlanetScale: RLS sounds great until it isn't](https://planetscale.com/blog/rls-sounds-great-until-it-isnt)
- PlanetScale's broader critique:
  - Policies live in `pg_policies`, which migration tools often don't track, so they drift.
  - Statement pooling mode doesn't work with RLS.
  - Cross-table workflows push teams toward SECURITY DEFINER functions, which bypass RLS.
  - Hidden-row queries still burn CPU.
  - The app still needs most of its authorization logic anyway.

  PlanetScale states it generally recommends against relying on RLS, which is a vendor stance. — [PlanetScale](https://planetscale.com/blog/rls-sounds-great-until-it-isnt)

### Inferences
- For a small team, a sensible split is a **bridge model**:
  - **Pooled Postgres** for control-plane and tenant metadata (tenants, users, branding, config), with `tenant_id` on every row, application-level scoping and RLS as a backstop. Use `FORCE RLS`, a non-owner app role, `SET LOCAL` in every transaction (FastAPI dependency opens a transaction and sets `app.tenant_id`), and policies written as `tenant_id = (SELECT current_setting('app.tenant_id')::uuid)`.
  - **Siloed per-tenant analytics storage**, for example a DuckDB file per tenant, each encrypted with its own key. That gives a physical isolation boundary and makes crypto-shredding easy.
- Run migrations as the owner role and the app as a different role. Add a CI test that connects as the app role with no tenant set and asserts zero rows or an error on every tenant table. This addresses the "silent failure" and "tested as superuser" traps.
- RLS, application scoping and silo storage are all **procedural or software** guarantees against the provider: anyone holding owner or superuser credentials can bypass them. They protect tenants from each other, not from the operator.

### Gaps
- I did not fetch PgBouncer's official docs to confirm `server_reset_query` defaults in transaction mode, or PgBouncer 1.21+ prepared-statement behaviour with `SET LOCAL`.
- No independent, reproducible benchmark of RLS overhead at small scale (thousands to millions of rows) was found beyond the PlanetScale EXPLAIN figures.
- I did not fetch the AWS SaaS Factory "Tenant isolation strategies" whitepaper (silo/pool storage-specific guidance) directly.

## Per-tenant encryption: envelope encryption, per-tenant data keys, KMS options, BYOK/HYOK, cryptographic vs policy-only guarantees

### Takeaway
Use envelope encryption: a per-tenant data encryption key (DEK), wrapped by a per-tenant or per-classification key in a KMS. It gives cheap crypto-shredding and limits the blast radius. It **does not stop the provider reading data while the service runs**, because the service must unwrap DEKs and process plaintext in memory. BYOK in the provider's KMS is mostly a control and revocation feature. HYOK or an external key manager adds a real kill switch and an audit trail of every unwrap, but not secrecy from a running service. Only client-side or end-to-end encryption, or confidential computing, gives cryptographic protection against the operator, and server-side analytics conflicts with both.

### Cited Findings
- **AWS per-tenant keys:**
  - The AWS Architecture Blog recommends one customer-managed KMS key per tenant, kept in a central account, as the cost- and ops-conscious strategy.
  - KMS charges per customer-managed key per month, plus extra for automatic rotation.
  - Per-service-per-tenant designs can reach thousands of keys.
  - KMS request quotas are per account.

  — [AWS Architecture Blog: Simplify multi-tenant encryption with a cost-conscious AWS KMS key strategy](https://aws.amazon.com/blogs/architecture/simplify-multi-tenant-encryption-with-a-cost-conscious-aws-kms-key-strategy); [AWS KMS prescriptive guidance: cost](https://docs.aws.amazon.com/prescriptive-guidance/latest/aws-kms-best-practices/cost.html) (via search summary; the blog body could not be fetched, and exact per-key prices were not confirmed. See the [AWS KMS pricing page](https://aws.amazon.com/kms/pricing/))
- AWS Security Blog: per-tenant keys give cryptographic isolation, so compromising one tenant's key does not expose others. Caching data keys, with the cache partitioned by tenant key ARN, cut KMS costs by 77% in their case. — [AWS Security Blog: Caching KMS data keys… per-tenant encryption](https://aws.amazon.com/blogs/security/caching-kms-data-keys-in-multi-thread-environments-per-tenant-encryption-for-event-driven-systems-at-scale/)
- An alternative, third-party view: use one KMS key per data classification, with the tenant ID in the encryption context, to avoid key costs that grow linearly with tenants. This is one author's opinion, not AWS guidance. — [factualminds: AWS KMS CMK strategy 2026](https://www.factualminds.com/blog/aws-kms-encryption-architecture-cmk-strategy-2026/)
- **HashiCorp Vault Transit (v2.x docs):**
  - Encryption-as-a-service: it encrypts and decrypts but doesn't store data, and ciphertext carries a `vault:vN:` version prefix.
  - Key derivation from a caller-supplied context lets one named key yield per-context keys, e.g. per tenant.
  - Convergent encryption allows equality lookups.
  - Rotation adds versions; `rewrap` re-encrypts ciphertext under the latest version without exposing plaintext; `min_decryption_version` archives old versions.
  - BYOK import uses an RSA-4096 wrapping key with AES-KWP.
  - **Datakey generation for envelope encryption is listed as Vault Enterprise-only** in the current docs, as are managed keys and some algorithms.

  — [HashiCorp Vault Transit docs](https://developer.hashicorp.com/vault/docs/secrets/transit)
- **IronCore Labs (2024-04-01), "five things SaaS mess up with BYOK":**
  1. Transparent or disk encryption gives no protection while the service runs, because keys are only needed at startup. Use application-layer encryption that needs ongoing key access.
  2. Provider-held master keys give the customer little control. Let customers hold their keys (HYOK).
  3. Supporting only one cloud KMS assumes the customer uses that cloud. Support customer-chosen KMSs.
  4. Encrypting only a few fields leaves other sensitive data exposed.
  5. Encrypting one store while search indexes, caches or copies hold plaintext undermines the protection.

  The article notes Salesforce fetches the customer key about every 24 hours and holds it ephemerally. — [IronCore Labs](https://ironcorelabs.com/blog/2024/five-things-saas-mess-up-with-byok/)
- With plain BYOK (key imported into the provider's HSM or KMS), the key is used inside the provider's boundary, and decrypted DEKs are usable in the provider's memory. HYOK keeps keys outside the provider, so decryption needs a call to the customer's key system, which creates an audit trail and lets the customer revoke. Most sources here are vendor marketing; none shows that a provider cannot read plaintext in memory under HYOK. — [Dark Reading: BYOK — A Placebo?](https://www.darkreading.com/cloud-security/bring-your-own-key-a-placebo-); [Fortanix: BYOK vs HYOK](https://www.fortanix.com/blog/differences-between-byok-and-hyok); [Fortanix: SaaS providers and BYOK/HYOK](https://www.fortanix.com/blog/are-you-a-saas-provider-with-customers-demanding-byok-hyok); [CSA: Choosing the right key responsibility model](https://cloudsecurityalliance.org/articles/choosing-the-right-key-responsibility-model)
- **Slack EKM** (a reference SaaS implementation):
  - Customer keys live in the customer's AWS KMS.
  - Revocation is granular: org, workspace, channel, time frame, file.
  - Revoking doesn't stop the rest of Slack working.
  - Every key use is logged in the customer's CloudTrail/CloudWatch.

  These details come from Slack marketing pages; revocation latency and key-hierarchy specifics weren't published there. — [Slack EKM blog](https://slack.com/blog/transformation/introduction-enterprise-key-management-for-security); [Slack EKM API docs](https://api.slack.com/enterprise-key-management)
- **Google Key Access Justifications (KAJ) with Cloud EKM:**
  - Each key access request carries a justification code, which the customer can approve or deny by policy.
  - For select partners, the policy is enforced by the customer's external key manager rather than Cloud KMS.
  - KAJ governs only the step from data at rest to data in use. Google says it keeps protecting data in use but does not describe how.
  - Some operations are exempt with CMEK (local SSDs, automatic restart, machine images).

  No page date shown. — [Google Cloud: Key Access Justifications overview](https://docs.cloud.google.com/assured-workloads/key-access-justifications/docs/overview)
- Microsoft says customer-managed keys are the further protection for cases Lockbox doesn't cover, such as engineers inadvertently seeing data during platform troubleshooting. That frames CMK as complementary to procedural controls, not a replacement. — [Microsoft Learn: Customer Lockbox for Azure (2026-07-21)](https://learn.microsoft.com/en-us/azure/security/fundamentals/customer-lockbox-overview)

### Inferences
Which guarantees are cryptographic and which are procedural:

| Mechanism | Stops provider reading data at rest/backups? | Stops provider reading data while service runs? | Nature |
|---|---|---|---|
| Disk/volume/TDE encryption | Only against stolen disks | No | Cryptographic vs. theft only |
| Per-tenant DEK, provider KMS key | Against stolen backups/DB dumps without KMS access | No; the service unwraps keys | Cryptographic vs. outsiders; procedural (IAM) vs. operator |
| BYOK (customer key imported into provider KMS) | Same, plus the customer can delete or disable the key | No | Mostly revocation/control |
| HYOK / external KMS (customer's AWS KMS account, Vault, XKS) | Yes, once the customer revokes; every unwrap is logged in the customer's account | No while keys are granted and cached; the running service still sees plaintext | Cryptographic kill switch + audit; secrecy during use is procedural |
| Client-side / E2E encryption (browser or customer agent encrypts, provider never has keys) | Yes | Yes, but server-side aggregation, alerts and queries then can't run on that data | Cryptographic |
| Confidential computing (TEE, attested enclaves) | Yes | Largely, if attestation is verified by the customer | Hardware-rooted; complex for a small team |

- Recommended small-team design:
  - One DEK per tenant (or per tenant per data store, e.g. the DuckDB file key), wrapped by a KMS key.
  - The KMS key is provider-owned by default, with an optional "customer-held key" tier where the wrapping key sits in the customer's own AWS/GCP KMS or Vault and the provider has a grant. The customer can revoke, which is a crypto-shredding kill switch, and sees every unwrap in their own audit log.
  - Cache unwrapped DEKs in memory with a short TTL, so revocation takes effect within the TTL.
  - Be explicit in marketing and contracts: "the provider cannot read your data without your key being available, and every key use is visible to you". Not "the provider can never see your data".
- DuckDB supports encrypted database files (AES-GCM via `ATTACH ... (ENCRYPTION_KEY ...)` in 1.4+). That would fit a per-tenant-DEK-per-file design, but I did not verify this in this session; see Gaps.
- Open-source KMS: Vault Community Edition's Transit works for encrypt/decrypt and wrap/unwrap of DEKs you generate locally, even without the Enterprise datakey endpoint. OpenBao, the Linux Foundation fork of Vault, is an MPL-licensed option (not verified this session).
- Encrypt every copy: Postgres metadata that contains tenant data, DuckDB files, exports, caches, logs, error traces (Sentry payloads), and backups. Otherwise per-tenant encryption is undermined, as IronCore's mistake #5 warns.

### Gaps
- Exact current AWS KMS per-key and per-request prices, and GCP KMS/EKM prices, were not retrieved (the AWS blog body failed to load).
- AWS KMS External Key Store (XKS) and Azure Managed HSM specifics were not fetched.
- DuckDB native file encryption (version, algorithm, key handling) and OpenBao feature parity were not verified in this session.
- No primary engineering write-up from Notion or Figma on per-tenant encryption was found within the search budget.

## Provider break-glass and support access: customer lockbox, access transparency, tenant-visible audit, approval flows

### Takeaway
Lockbox-style controls are **procedural**: a just-in-time access workflow where the customer approves elevated engineer access, with a time-boxed grant and audit entries in the customer's own logs. The major clouds explicitly exclude emergencies, incidental exposure and legal demands. Only key control (HYOK/KAJ) adds a cryptographic veto. A small team can copy the lockbox workflow cheaply.

### Cited Findings
- **Microsoft Customer Lockbox for Azure (doc dated 2026-07-21):**
  - Used when a Microsoft engineer needs direct access to customer data, for either a customer ticket or a Microsoft-detected issue.
  - The flow: the engineer requests just-in-time (JIT) elevation; the JIT service evaluates resource scope, multi-factor authentication or isolated identity, and permission level, possibly with internal approval; if customer data access is needed, a Lockbox request goes to the customer and they are emailed.
  - Customer approvers are subscription Owners or the "Azure Customer Lockbox Approver for Subscription" role (Global Admin for tenant-scoped requests). Role assignments must exist before the request starts.
  - A request expires after **four days** with no access granted. Approval grants access for the duration stated in the request.
  - Create, approve, deny and expire events go to the customer's Activity Log or Entra audit log.
  - It requires at least a Developer support plan.

  — [Microsoft Learn: Customer Lockbox for Microsoft Azure](https://learn.microsoft.com/en-us/azure/security/fundamentals/customer-lockbox-overview)
- **Lockbox exclusions:**
  - Emergency "break glass" events: outages, preventing data loss, security or abuse investigations.
  - Inadvertent exposure during platform troubleshooting, e.g. packet captures.
  - External legal demands.

  Microsoft says its controls align with NIST 800-53 and are validated through SOC 2 audits. — [Microsoft Learn](https://learn.microsoft.com/en-us/azure/security/fundamentals/customer-lockbox-overview)
- **Google:** Access Transparency logs when Google staff access customer data. Access Approval lets customers approve requests, and with a custom signing key a request goes through only if KAJ also permits that justification. Accesses from approved requests appear in Access Transparency logs linked to the approval. — [Google Cloud: KAJ overview](https://docs.cloud.google.com/assured-workloads/key-access-justifications/docs/overview)
- Microsoft cloud security benchmark control PA-8, "Determine access process for cloud provider support", covers this area as a baseline control. — [Microsoft Learn](https://learn.microsoft.com/en-us/azure/security/fundamentals/customer-lockbox-overview)

### Inferences
- A minimal lockbox for this platform:
  1. **Default: no standing data access.** Operator roles in the control plane can't call data-plane endpoints, and no operator account has DB owner credentials in day-to-day use.
  2. A support engineer opens an access request tied to a ticket, with scope (tenant, read-only, which datasets), reason and duration (e.g. 1-4 h).
  3. A tenant admin approves or denies in the tenant UI; unanswered requests auto-expire.
  4. On approval, issue a short-lived, scoped, signed token, e.g. a JWT with `tenant_id`, `scope=support_readonly`, `exp`, and the approval ID. The data plane accepts it and tags all its queries.
  5. Every action under the grant goes to a **tenant-visible, append-only audit log**, ideally hash-chained or written to a store the operator can't silently edit.
  6. Have a documented emergency path (operator self-approval with mandatory after-the-fact notice to the tenant). This mirrors Microsoft's exclusion honestly, rather than claiming none exists.
- To make the veto cryptographic for customer-held-key tenants, the approval flow can be tied to key access, KAJ-style: support access needs a key grant the customer issues. Customers can always cut access by revoking the key.
- Be honest in the docs: the workflow is procedural. A provider with infrastructure root, and keys available, can technically bypass it. Audit logs and key-use logs in the customer's own KMS account make bypass *detectable*, not impossible.

### Gaps
- I did not fetch Microsoft 365 Customer Lockbox or Google Access Approval docs directly (default approval windows, GA dates).
- No published small-SaaS reference implementation of a tenant-approved support-access flow was found.

## Provider/operator console: tenant lifecycle, health, usage, limits, suspension, without data access

### Takeaway
Treat the operator console as a separate **control plane** with its own database, network and identities. It owns tenant metadata, lifecycle, entitlements, metering, health and suspension. It sees only aggregated, non-content telemetry, so operators never need data-plane access to run the business.

### Cited Findings
- Azure (2025-06-12) lists core control-plane duties:
  - resource management and configuration;
  - tenant configuration;
  - tenant lifecycle (onboard, relocate, offboard);
  - commercial lifecycle integration (plan, entitlement, billing states);
  - telemetry;
  - consumption tracking.

  Advanced duties include automated maintenance (data retention, index management, secret and certificate rotation), tenant placement and rebalancing. — [Azure Architecture Center: control planes](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)
- Azure: control planes are highly privileged and may hold keys and secrets for all tenants, so an attacker in the control plane "could gain access to any tenant's data". Isolate control-plane resources (separate DB and app servers, network and firewall) from tenant data planes, and give team members least privilege. — [Azure](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)
- Azure: the control plane coordinates plan changes, entitlement changes, usage metering, **suspension, reactivation, cancellation and offboarding**. Treat these as distributed workflows that can receive duplicate or out-of-order events. On offboarding, remove custom domains from the edge or proxy configuration to avoid **subdomain takeover**. A control-plane outage can stop you disabling a tenant during a security incident. — [Azure](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)
- Azure: tenant-level control planes can let tenants run their own config, user access and backups. — [Azure](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)

### Inferences
- What operators need, all available without tenant data:
  - tenant registry (status: trial / active / suspended / pending-deletion / deleted; plan; region; created date);
  - entitlements and limits (seats, devices or streams, ingest rate, retention days, storage quota);
  - usage meters (rows ingested, storage bytes, query count and latency, API calls, active users);
  - health (ingest lag, error rates, last-seen per tenant, job failures, DuckDB file size);
  - billing state;
  - branding and domain verification status;
  - lifecycle actions (suspend, which blocks logins and ingest but keeps data; reactivate; export-for-tenant; scheduled deletion with crypto-shred).
- Design rule: the operator console reads only control-plane tables and **metrics emitted by the data plane as aggregates or counters**, never rows, dashboards or alert payloads. Scrub tenant content from logs and traces.
- Key escrow problem: if the control plane can unwrap tenant DEKs, operator compromise means data compromise. Keep KMS decrypt permission only on the data-plane service identity, not on the console or operator humans.

### Gaps
- No primary source found for a canonical operator-console feature list beyond Azure guidance; feature lists above are inference.

## White-labelling: per-tenant branding, theming safely, custom domains, email templates

### Takeaway
Store branding as structured, validated tenant config (name, logo, colour tokens, fonts from an allowlist), not arbitrary CSS or HTML. Use on-demand TLS behind an allowlist "ask" check, or a managed "SaaS custom hostnames" product, for custom domains, and clean up domains on offboarding.

### Cited Findings
- Caddy on-demand TLS issues certificates at handshake time for unknown hostnames, but only if an `ask` endpoint returns HTTP 200 for the requested domain (passed as `?domain=`). Caddy's guidance is to check the domain against your database of customer domains and reject unknown ones. Customers must register their domain in your app first. — [Caddy: On-Demand TLS](https://caddyserver.com/on-demand-tls); [DEV: Custom domains for your SaaS with Caddy on-demand TLS](https://dev.to/ervistrupja/custom-domains-for-your-saas-with-caddy-on-demand-tls-and-aspnet-core-542j)
- Community advice: rate-limit and cap domains per customer, because an open endpoint can make you an abuse vector and get you blocked by certificate authorities. Caddy has been used to serve tens of thousands of domains. The ask endpoint only gates certificate issuance; it is not a general host-authorization matcher. — [Caddy community: tens of thousands of domains](https://caddy.community/t/serving-tens-of-thousands-of-domains-over-https-with-caddy/11179); [Caddy community: ask an endpoint](https://caddy.community/t/ask-an-endpoint-if-a-hostname-is-valid-just-like-on-demand-tls-does/33748)
- Open-source helper: ericls/certmatic provides an ask handler and a domain-verification portal for Caddy. — [GitHub: certmatic](https://github.com/ericls/certmatic)
- Remove custom domains from shared edge config when offboarding tenants to prevent dangling DNS and subdomain takeover. — [Azure control planes](https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/control-planes)

### Inferences
- **Branding model:** `tenant_branding(tenant_id, display_name, logo_asset_id, favicon_asset_id, primary/secondary/accent colour, font_family from allowlist, support_email, legal links)`. The frontend loads these as CSS custom properties (design tokens) at startup, resolved from the `Host` header.
- **Safe theming:**
  - Validate colours as hex.
  - Enforce minimum contrast (WCAG AA) on save.
  - Sanitize uploaded SVG logos, or rasterize them, since SVG can contain script.
  - Serve tenant assets from a separate origin or with a strict Content-Security-Policy.
  - Avoid free-form CSS or HTML injection. If "custom CSS" is a premium feature, scope it and run it through a sanitizer.
- **Tenant resolution:** hostname maps to tenant. Check the hostname mapping on every request, not just at certificate issuance, given the ask-endpoint limitation above. Verify domain ownership with a DNS TXT record or CNAME to a provider target before activating.
- **Email:** keep templates in a templating engine (e.g. Jinja2 with autoescape) with tenant variables (name, logo URL, colours, footer). Sending from the tenant's own domain needs per-tenant SPF/DKIM/DMARC setup (DKIM CNAMEs delegated to your email provider). Until verified, send from a provider domain with the tenant's display name and reply-to.
- Managed alternatives for custom hostnames include Cloudflare for SaaS, AWS CloudFront multi-tenant distributions, and Azure Front Door; not researched in detail here.

### Gaps
- Not researched: Cloudflare for SaaS (custom hostnames) pricing and limits; per-tenant email sender-domain verification flows at Postmark, SES or SendGrid; any primary-source write-up on safe theming in white-label SaaS. The recommendations above are inference.

## Time-series and analytics storage per tenant: DuckDB per-tenant file vs Postgres/Timescale vs ClickHouse at small scale

### Takeaway
A DuckDB file per tenant fits the silo model, per-tenant encryption keys, crypto-shredding and easy export, at small scale. Its constraint is one writing process per file, so writes need to go through a single owner per tenant file (or DuckLake / a managed service). Postgres+Timescale (one engine, works with RLS) or ClickHouse (pooled, very fast, more ops) become more attractive with many tenants, high-frequency small writes, or multi-node needs. Only DuckDB was researched in depth here.

### Cited Findings
- DuckDB concurrency: in read-write mode, one process can write, with multiple writer threads using MVCC and optimistic concurrency. Writing from multiple processes "is not supported automatically and is not a primary design goal". Multiple processes can open the same file read-only. — [DuckDB docs: Concurrency](https://duckdb.org/docs/current/connect/concurrency)
- Common pattern: one process owns writes, and other workers send mutations through a bounded, idempotent command protocol. — [OneUptime: Handle DuckDB's single-process write lock (2026-09-08)](https://oneuptime.com/blog/post/2026-09-08-handle-duckdb-single-process-write-lock/view)
- DuckDB is optimized for bulk operations; many small transactions are not a design goal. — [Orchestra: Is DuckDB safe for concurrent writes](https://www.getorchestra.io/guides/is-duckdb-safe-for-concurrent-writes)
- DuckLake uses a central PostgreSQL catalog to allow concurrent read-writes across instances. A remote multi-process write protocol ("Quack") is described as beta in DuckDB 1.5.3. This comes from a search summary, so verify it. — [DuckDB docs: Concurrency](https://duckdb.org/docs/current/connect/concurrency)
- MotherDuck markets "hypertenancy": per-tenant isolated single-node DuckDB instances ("Ducklings") for customer-facing analytics. This is vendor material. — [MotherDuck: Hypertenancy](https://motherduck.com/docs/concepts/hypertenancy/); [MotherDuck: Customer-facing analytics](https://motherduck.com/docs/key-tasks/data-apps)

### Inferences
- **DuckDB file per tenant (current stack):**
  - Pros:
    - physical isolation;
    - a per-file encryption key, so deleting the key crypto-shreds the tenant;
    - trivial export and backup per tenant;
    - no noisy-neighbour effect on storage;
    - excellent analytical speed;
    - no server to run.
  - Cons:
    - a single writer per file, so you need an ingest router or sharding by tenant to worker;
    - schema migrations run across N files;
    - cross-tenant aggregates for operator metrics must come from emitted counters, which is actually desirable for the no-data-access goal;
    - file handles and memory per open tenant;
    - a high rate of small inserts needs batching. The repo already moved to bulk inserts per commit c5d9dbd ("bulk-insert readings instead of executemany").
- **Postgres + TimescaleDB:**
  - one engine for metadata and time series;
  - RLS available;
  - mature backups and replication;
  - pooled by default, so tenant isolation is RLS or procedural only;
  - per-tenant encryption would have to be application-level column encryption.

  Good if you want one database to operate.
- **ClickHouse:** strongest pooled analytics at scale, but more ops weight (or ClickHouse Cloud cost). Tenant isolation is via row policies or separate databases, and per-tenant crypto is harder. Likely overkill at small scale.
- Recommendation: keep DuckDB per tenant behind a single-writer ingest service. Encrypt each file with its tenant DEK. Keep Postgres for control-plane and tenant metadata. Revisit DuckLake or ClickHouse if tenant count or concurrent-write load outgrows a single writer host.

### Gaps
- Not researched in this session: Timescale and ClickHouse small-scale benchmarks, licensing (Timescale TSL vs Apache features), ClickHouse row-policy isolation, and the operational cost of each. The trade-offs above for those two are inference, not cited.
- DuckDB file encryption and DuckLake/Quack maturity need verification against current DuckDB release notes.
