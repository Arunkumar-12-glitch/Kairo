# Authorization for a B2B Multi-Tenant Analytics Platform (org hierarchy: company -> departments -> teams)

Research date: 2026-12-03. Sources are mostly 2024-2026 vendor and product docs. Vendor comparison pages (Oso, AuthZed, pkgpulse) are commercially biased and noted as such. Budget: about 16 tool calls, so some areas are thin (see Gaps).

## 1. Model comparison: scoped RBAC vs ABAC vs ReBAC (Zanzibar/OpenFGA/SpiceDB/Permify) vs Cedar vs Casbin vs Oso

### Takeaway
For a small Python/FastAPI team, start with **RBAC where roles are assigned at an org-unit scope and inherited down the tree, plus resource-level sharing grants**, stored in your own Postgres. Keep it behind one internal `authorize()` / `filter()` interface so it can later move to a ReBAC engine (OpenFGA is the most Python-friendly, CNCF-governed option) if sharing graphs, nested groups or cross-service checks grow. OWASP now recommends ABAC/ReBAC over plain RBAC for apps. Scoped role assignment over a hierarchy is effectively a small, hand-built ReBAC, which addresses OWASP's main complaints about RBAC.

### Cited Findings
**General guidance**
- OWASP: "ABAC and ReBAC should typically be preferred for application development." It cites RBAC's role explosion, weak object-level decisions and poor multi-tenant fit, while noting RBAC is simpler to set up. — [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- NIST/ANSI RBAC (INCITS 359-2004) has four components. Core RBAC is mandatory; role hierarchy, static separation of duty (SSD) and dynamic separation of duty (DSD) are optional. Hierarchies are partial orders, with a "limited" variant where each role has at most one immediate senior. — [ANSI INCITS 359-2004 (Purdue copy)](https://www.cs.purdue.edu/homes/ninghui/readings/AccessControl/ANSI+INCITS+359-2004.pdf); [NIST RBAC FAQ](https://csrc.nist.gov/rbac/rbac-faq.html)

**Zanzibar / ReBAC**
- Zanzibar (USENIX ATC 2019): Google's global authorization system. It stores trillions of ACLs, handles millions of checks per second, has p95 latency under 10 ms and more than 99.999% availability over 3 years, and serves Calendar, Cloud, Drive, Maps, Photos and YouTube. It offers a uniform data model and configuration language, and external consistency (decisions respect the causal order of ACL and content changes). — [USENIX ATC'19 Zanzibar](https://www.usenix.org/conference/atc19/presentation/pang)
- OpenFGA multi-tenant pattern: an `organization` type with member/admin/owner relations. Workspaces, projects and documents link to their parent through a `parent` relation, and permissions like `can_view` traverse it. Tenant isolation is the default because users only hold tuples for their own orgs. All tenants share one store. — [OpenFGA multi-tenant SaaS](https://openfga.dev/docs/use-cases/multi-tenant-saas)
- OpenFGA per-tenant custom roles: make `role` a first-class type whose `assignee` can be a user, another role or a group. Tenants create roles and bind them to predefined org-level relations (e.g. `billing_manager`, `admin`). The model stays static while tenants control which roles exist. Groups can be nested. — [OpenFGA multi-tenant SaaS](https://openfga.dev/docs/use-cases/multi-tenant-saas)
- OpenFGA modeling guide: one model can cover any org, resource and role hierarchy. Non-recursive hierarchies are faster to evaluate and easier to understand. — [OpenFGA modeling best practices](https://openfga.dev/docs/best-practices/modeling)
- OpenFGA Python SDK: `openfga-sdk` 0.10.3 is the latest PyPI release (May 2026, Python 3.10+). — [PyPI openfga-sdk](https://pypi.org/project/openfga-sdk/). Auth0 has a FastAPI + Auth0 FGA RBAC walkthrough. — [Auth0 blog](https://auth0.com/blog/implementing-rbac-fastapi-auth0-fga/)
- OpenFGA governance: one source says OpenFGA moved to CNCF Incubating on 2025-10-28; another describes it as CNCF Sandbox. The sources conflict. — [AuthZed: OpenFGA alternatives](https://authzed.com/learn/openfga-alternatives); [pkgpulse 2026](https://www.pkgpulse.com/guides/openfga-vs-permify-vs-spicedb-zanzibar-authorization-2026)
- SpiceDB runs as a separate service with its own datastore (AuthZed also sells a managed version). Oso, a competitor, says it "isn't lightweight" and needs schema management and relationship syncing. — [Oso: SpiceDB alternatives (Jul/Sep 2025, vendor-biased)](https://www.osohq.com/learn/spicedb-alternatives-authorization-tools-comparison). SpiceDB's Spanner support is cited as a differentiator for multi-region strong consistency. — [pkgpulse 2026](https://www.pkgpulse.com/guides/openfga-vs-permify-vs-spicedb-zanzibar-authorization-2026)
- Positioning in one 2026 guide: OpenFGA for the Auth0 ecosystem and broad language support, SpiceDB for Zanzibar-purist architectures, Permify for developer experience and fast iteration. OpenFGA and SpiceDB are Apache-2.0; check Permify's licensing. Permify adds ABAC-style attributes. — [pkgpulse 2026](https://www.pkgpulse.com/guides/openfga-vs-permify-vs-spicedb-zanzibar-authorization-2026)
- OpenFGA is stateless and scales horizontally. It has "no licensing costs" but possibly "significant operational costs". It can be self-hosted or used through Auth0 FGA. — [Oso comparison (vendor-biased)](https://www.osohq.com/learn/spicedb-alternatives-authorization-tools-comparison)

**Cedar**
- Cedar is a policy language, not a relationship store. It is open source, runs standalone or managed through Amazon Verified Permissions (priced per authorization request, no minimum). — [Oso comparison](https://www.osohq.com/learn/spicedb-alternatives-authorization-tools-comparison); [Auth0: ReBAC/ABAC, OpenFGA vs Cedar](https://auth0.com/blog/rebac-abac-openfga-cedar/)
- Python: Cedar has no official Python SDK. Community bindings exist: `cedarpy` (k9securityio; `is_authorized`, schema validation, formatting), `cedar-python` (PolicySet/Authorizer with `forbid` examples, plus Lean-based analysis such as `check_implies`), and `cedarling-python` (JWT-centric). — [cedar-py](https://awesome.ecosyste.ms/projects/github.com%2Fk9securityio%2Fcedar-py); [PyPI cedar-python](https://pypi.org/project/cedar-python/); [PyPI cedarling-python](https://pypi.org/project/cedarling-python/)

**Casbin**
- PyCasbin supports "RBAC with domains/tenants": a user can hold different roles per domain, with `g = _, _, _` (third field = domain) and a matcher like `g(r.sub, p.sub, r.dom) && r.dom == p.dom && r.obj == p.obj && r.act == p.act`. Filtered policy loading can restrict an enforcer to one domain. There is no built-in tenant/OU hierarchy; the closest is `keyMatch` patterns on domain names. — [Casbin RBAC with domains](https://casbin.apache.org/docs/rbac-with-domains); [pycasbin](https://github.com/apache/casbin-pycasbin)

**Oso / Polar**
- The legacy open-source Oso library (embedded Polar) was **deprecated on 2023-12-18**. It gets critical fixes only. Oso Cloud (managed) is the successor. "Local Authorization" lets Oso Cloud use your own DB data without syncing it. — [osohq/oso GitHub](https://github.com/osohq/oso); [Oso: Launching Local Authorization](https://www.osohq.com/post/local-authorization)
- Oso Cloud pricing (as of 2025): free developer tier, Startup from $149/month. Cerbos (stateless PDP, no special datastore): Hub free up to 100 monthly active principals, Growth from $25/month. — [Oso comparison (Sep 2025)](https://www.osohq.com/learn/spicedb-alternatives-authorization-tools-comparison)

### Inferences
- **When each fits**
  - Scoped RBAC in your own DB: one service, Postgres, a tree of org units, a few resource types. Lowest operational cost, and list filtering is easy with SQL joins.
  - ReBAC engine (OpenFGA/SpiceDB/Permify): many resource types, sharing graphs, nested groups, several services needing the same answers, or Google-Drive-like sharing. Cost: another stateful service plus keeping tuples in sync with your DB (dual-write / outbox).
  - Cedar: auditable policies, `forbid` rules, attribute conditions (time, IP, data classification), formal analysis. The Python story is community-only, so it is riskier for a Python team.
  - Casbin: quick embedded per-tenant RBAC. Weak fit for an org tree and for list filtering.
  - Oso: avoid the deprecated library. Oso Cloud is a paid SaaS option.
- A good fit for the stated product: **(a)** roles = permission bundles, **(b)** a `role_assignment(user|group, role, org_unit)` table where the scope covers the subtree (closure table or ltree path), **(c)** `resource_grant(resource, principal: user|group|org_unit, level)` for sharing, **(d)** a small number of global deny/attribute conditions in code. This is Zanzibar's relation-traversal idea without the infrastructure.

### Gaps
- No neutral head-to-head benchmark of OpenFGA/SpiceDB/Permify/Cedar was found; all comparisons are vendor-authored.
- I could not verify whether any Cedar Python binding exposes partial evaluation, which would be needed for list filtering.
- I did not check Permify's current license or its Python SDK maturity.

## 2. Modeling: roles, scoped assignment with inheritance, custom roles, sharing, deny rules, separation of duties

### Takeaway
Use a fixed catalog of **permissions** defined by the product (e.g. `dashboard.view`, `dashboard.edit`, `dataset.export`, `members.manage`). Ship built-in roles as bundles of these, and let tenants clone them into custom roles. Assign roles at an org-unit node so they apply to that subtree. Make access additive (most permissive wins, as at GitHub). Add deny only as a narrow, explicit mechanism, and enforce separation of duties (SoD) as constraints checked when roles are assigned.

### Cited Findings
- Google Workspace: custom admin roles can be restricted to selected organizational units at assignment time. Only OU-applicable privileges can be in an OU-scoped role, and if the role contains other privileges it cannot be OU-limited. Limits: 750 custom roles per org, and 1000 (or 500, per another page; they conflict) assignments per OU. Moving an assignment to another OU creates two multi-party approval requests. — [Google: Create an admin role for an OU](https://support.google.com/a/answer/6129577?hl=en); [Admin SDK Manage roles](https://developers.google.com/admin-sdk/directory/v1/guides/manage-roles)
- GitHub: a custom repository role starts from an **inherited** predefined role, and you add permissions to it. Custom organization roles use a **base repository role**. Deleting a custom role reassigns its holders to the org base permissions. Limits are 20 custom repo roles on GHES 3.19 (5 before that). Access is additive: "the highest access overrides the others". — [GitHub: About custom repository roles (GHES 3.19)](https://docs.github.com/en/enterprise-server@3.19/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/about-custom-repository-roles); [GitHub: custom organization roles](https://docs.github.com/en/enterprise-cloud@latest/organizations/managing-peoples-access-to-your-organization-with-roles/permissions-of-custom-organization-roles)
- OpenFGA models tenant custom roles as `role` objects whose assignees can be users, groups or other roles, bound to fixed relations. Product code checks fixed permissions, never role names. — [OpenFGA multi-tenant SaaS](https://openfga.dev/docs/use-cases/multi-tenant-saas)
- Notion: workspace roles are Owner, Membership admin, Member, Guest. Restricted members cannot be given less access than regular members through roles; Notion uses permission groups and per-page permissions for that, and teamspace/page access cascades. — [Notion: Who's who in a workspace](https://notion.com/help/whos-who-in-a-workspace)
- Linear: Owner role (Enterprise only, can restrict which roles perform workspace actions), Admin, Member, Guest. A separate team-scoped "team owner" role exists; guests cannot be team owners, and only team owners can add guests. — [Linear: Members and roles](https://linear.app/docs/members-roles)
- NIST SSD: a user may hold fewer than N roles from a conflicting set (also applied to inherited roles). DSD: limits conflicting roles activated in one session. — [ANSI INCITS 359-2004](https://www.cs.purdue.edu/homes/ninghui/readings/AccessControl/ANSI+INCITS+359-2004.pdf)
- Cedar supports explicit `forbid` policies (a forbid overrides any permit), shown in the Python bindings' examples. — [PyPI cedar-python](https://pypi.org/project/cedar-python/)

### Inferences
- **Suggested schema (Postgres)**
  - `org_unit(id, tenant_id, parent_id, path ltree)`
  - `permission` (product-defined constant list in code)
  - `role(id, tenant_id NULL for built-in, name, based_on_role_id)`
  - `role_permission(role_id, permission)`
  - `group(id, tenant_id)` + `group_member`
  - `role_assignment(id, tenant_id, principal_type, principal_id, role_id, org_unit_id, expires_at, granted_by)`
  - `resource_grant(resource_type, resource_id, principal_type user|group|org_unit, principal_id, level view|edit|manage, include_descendants bool)`
  - Every row carries `tenant_id`.
- **Built-in roles (suggested)**
  - Org Owner (billing, SSO, delete tenant)
  - Org Admin (members, roles)
  - Unit Manager (manage members and content in a subtree)
  - Editor/Analyst (create and edit dashboards in scope)
  - Viewer (read dashboards and data in scope)
  - Guest (only explicitly shared items)
  - Map these to CEO = Viewer/Admin at root, department head = Unit Manager at department, analyst = Editor at team.
- Data visibility: "can see data rows of org unit X" should be an explicit permission (e.g. `data.read`) that is evaluated as a subtree filter (`org_unit.path <@ assigned_path`) and pushed down into SQL / analytics queries.
- Custom roles: allow cloning from a built-in role (as GitHub does) and only from the fixed permission catalog. Mark some permissions "root-scope only" (billing, SSO, audit export), the way Google Workspace restricts privileges to OU-applicable ones.
- Deny rules: avoid general deny-in-role. They hurt explainability, and GitHub, Notion and Linear are all additive. If needed, support a narrow set:
  - per-resource "restricted" flags that cut off inheritance (e.g. a confidential dashboard visible only to explicit grantees)
  - attribute-based forbids (data classification = PII requires `pii.view`)
- Separation of duties: enforce at assignment time (e.g. a user cannot hold both "role admin" and "audit log admin", and cannot grant themselves roles). Require a second admin for elevating to Owner. This follows Google's multi-party approval for scope changes.

### Gaps
- I found no authoritative source on how Atlassian or Okta model deny rules. No source data was found on how commonly B2B analytics tools offer per-tenant custom roles.

## 3. Enforcement: PDP vs inline checks, list filtering, field-level redaction, 404 vs 403, testing

### Takeaway
Centralize decisions in one in-process policy module (a policy decision point, PDP) with two entry points: `check(principal, action, resource)` and `filter_query(principal, action, query)`. Call it from FastAPI dependencies at every endpoint, deny by default. Push filtering into SQL for lists and search. Return 404 for resources the caller cannot see. Test with a permission matrix.

### Cited Findings
- Deny by default, least privilege, and validate permission on every request, applied globally through middleware/filters rather than per endpoint. "Validating permissions correctly on just the majority of requests is insufficient." Never rely on client-side checks. — [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- IDOR: unguessable IDs are not a control. Check access to the specific object on every request. Fail safely, with centralized failure handling and generic error messages. — [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- OWASP does not prescribe 404 vs 403 explicitly. — [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- GitHub returns "404 Not Found ... instead of a 403 Forbidden ... to avoid confirming the existence of private repositories." It also exposes an `X-Accepted-GitHub-Permissions` header naming the required permissions. — [GitHub REST troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api)
- **List filtering**
  - SpiceDB: pre-filter with LookupResources and restrict the DB query to those IDs when the accessible set is small (roughly under 10k); it "can get slow quickly" on large datasets. — [SpiceDB: Protecting a List Endpoint](https://authzed.com/docs/spicedb/modeling/protecting-a-list-endpoint)
  - OpenFGA recommends Search-then-BatchCheck when result sets are small, ListObjects-then-filter otherwise, and a precomputed permissions index for large data. — [OpenFGA: Search with permissions](https://openfga.dev/docs/interacting/search-with-permissions)
  - A SpiceDB community case found pre-filtering untenable for large sets with intersections, and post-filtering worked better. — [AuthZed community thread](https://linen.authzed.com/t/22730055/acl-filtering)
  - Cerbos supports query-plan based filtering. — [Cerbos filtering resources](https://docs.cerbos.dev/cerbos/0.53.0/recipes/filtering-resources)
- Testing: unit and integration tests should confirm deny by default, safe failure and policy enforcement, alongside penetration testing. Logging is a key detective control: centralized, consistent format, time-synced. — [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### Inferences
- With the Postgres-native model, list filtering is a SQL predicate:

  ```
  WHERE tenant_id = :t
    AND (org_unit.path <@ ANY(:user_scoped_paths_for_permission)
         OR EXISTS(grant matching user | user's groups | user's org-unit ancestors))
  ```

  This is a major operational advantage over an external ReBAC engine, which forces the LookupResources/ListObjects tradeoffs above. Add Postgres row-level security (`SET app.tenant_id`) as defense in depth for tenant isolation. (I did not research an RLS source; see Gaps.)
- FastAPI pattern:
  - A `Depends(require("dashboard.view", load=get_dashboard))` dependency loads the object with the tenant filter applied and returns 404 if it is not found *or not visible*.
  - It returns 403 only when the caller can see the resource but lacks the action (e.g. can view but not edit). That keeps UI messaging useful without leaking existence.
  - A CI test walks all routes and fails if any route lacks an auth dependency (Pigment uses a similar build-time check for impersonation tagging; see section 4).
- Field-level redaction: the policy module returns allowed fields per resource. Pydantic response models are built per permission (e.g. drop `cost`/`salary` columns, mask PII). In analytics, apply this at the query layer (column allowlist) so aggregates do not leak redacted columns.
- Frontend: fetch the effective permission set for the current tenant (`/me/permissions?scope=...`) and use it only for hiding or disabling UI. The server stays authoritative (OWASP).
- Testing: a table-driven matrix (persona x org-unit position x resource x action -> expected allow/404/403) run as pytest parametrized cases. Add property tests for "no cross-tenant access" and "child-unit user cannot see sibling or parent data". Log every denial and every grant change.

### Gaps
- I found no authoritative source specifically on field-level redaction patterns or Postgres RLS for multi-tenant SaaS within budget. These recommendations are inference.

## 4. Admin UX patterns: role editor, members list, invites, effective permissions, impersonation

### Takeaway
Copy the patterns from GitHub, Google Workspace and Linear:
- a members table with role and scope columns
- role assignment as "role + where" (an org-unit picker)
- custom roles created by cloning a base role and toggling permissions grouped by area
- a "Check access / why" explainer
- impersonation that is read-only by default, time-boxed, consent- or permission-gated and dual-identity audited

### Cited Findings
- GitHub's role editor starts from an inherited base role and adds permissions. Deleting a role reverts holders to base permissions. — [GitHub custom repository roles](https://docs.github.com/en/enterprise-server@3.19/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/about-custom-repository-roles)
- Google Workspace assignment UX: assign a role, then click "Edit" next to "All organizational units" to restrict it to selected OUs. If Edit is missing, the role is not OU-applicable. — [Google: Assign specific admin roles](https://knowledge.workspace.google.com/admin/users/assign-specific-admin-roles); [Google: OU admin role](https://support.google.com/a/answer/6129577?hl=en)
- Linear: workspace-level roles plus team-scoped team owners. Owners can configure which roles may perform workspace actions ("Workspace restrictions"). — [Linear Members and roles](https://linear.app/docs/members-roles)
- Notion uses permission groups added to teamspaces with an access level, rather than many named roles. — [Notion help](https://notion.com/help/whos-who-in-a-workspace)
- **Impersonation**
  - Pigment (Apr 2026): "Read-only by default", enforced in the backend through a JWT flag. Every endpoint is tagged allowed or denied for read-only sessions, with a build-time check. Some writes, such as token revocation, are legitimately allowed. The admin always sees they are impersonating. — [Pigment engineering: Safe user impersonation](https://engineering.pigment.com/2026/04/08/safe-user-impersonation/)
  - Token carries both identities: target user for authorization, original admin for audit. Provide a clear exit. — [OneUptime (Jan 2026)](https://oneuptime.com/blog/post/2026-01-30-impersonation-implementation/view)
  - Okta logs impersonation as distinct audit event types. — [Okta support](https://support.okta.com/help/s/article/read-only-impersonation-access-system-logs-audit-events)
  - PropelAuth: off by default, only Owner can enable it, with Slack/email alerts on start. — [PropelAuth](https://www.propelauth.com/post/secure-user-impersonation)
  - Consent or break-glass: break-glass requires a written reason, a security alert and a short session. — [AppMaster (Dec 2025)](https://appmaster.io/blog/secure-admin-impersonation-controls-audit-scope)
  - Block admin-to-admin impersonation, since it can escalate access. — [Authress on DEV](https://dev.to/authress/the-risks-of-user-impersonation-58nf)
  - Read-only impersonation sessions block downloads, uploads, deletes and share links. — [Files.com](https://www.files.com/docs/users-and-groups/users/impersonate-user)

### Inferences
- **Members page**
  - Columns: Name, email, status (invited/active/suspended/SCIM-managed), org unit(s), roles-with-scope chips ("Analyst @ Marketing/Growth"), last active, MFA on/off.
  - Filter by org unit and role. Bulk actions.
- **Invite flow:** email + org unit + role (scope defaults to the inviter's unit). Inviters can only grant roles they hold, at or below their own scope (this prevents privilege escalation). Invites expire. Hide or disable invites when SCIM manages the tenant.
- **Role editor:**
  - Clone a built-in role.
  - Permissions grouped by area (Dashboards, Data, Members, Admin) with plain-language descriptions.
  - Show "N members have this role".
  - Diff and confirmation before saving a role that is widely assigned.
- **Org tree view:** for each node, show managers and members and "who can see data here" (inherited from ancestors versus assigned directly).
- **Effective permissions / "Why can X see Y?":** pick a user and a resource, and show the allow/deny result with the path ("Viewer at Company (inherited)", "Shared with Sales department by Alice"). With a Postgres model this is a recursive query that returns the matching rows.
- **"View as" for tenant admins:** a lighter, safer variant than full impersonation. Render the user's effective visibility read-only, without minting the user's session. Reserve real impersonation for vendor support staff, with tenant consent and audit visible to the tenant.

### Gaps
- I did not fetch Atlassian or Okta admin console docs directly. Atlassian- and Okta-specific UX claims beyond Okta's impersonation logging are not sourced.
- I found no source describing a "check access" explainer in GitHub or Google Workspace; that recommendation is inference.

## 5. Auth basics: OIDC/SAML SSO, SCIM, sessions, MFA (starting from email+password)

### Takeaway
Keep email+password with your own sessions for self-serve tenants. Add enterprise SSO (SAML + OIDC) and SCIM as a per-tenant "connection", ideally through a broker (WorkOS, Clerk, Auth0) rather than writing SAML yourself. Map IdP groups to org units and roles. SSO and SCIM are frequent enterprise procurement requirements.

### Cited Findings
- WorkOS pattern: keep the existing sign-in and sessions, and let WorkOS handle SAML, OIDC and directory sync for customers who need them. — [WorkOS: Add enterprise SSO/SCIM to a Better Auth app](https://workos.com/blog/add-enterprise-sso-scim-better-auth-app)
- SCIM is a RESTful API through which the IdP provisions and deprovisions users in the service provider. WorkOS recommends tying SCIM to the same connection/organization object as SSO. — [WorkOS: How to use SCIM with SSO](https://workos.com/blog/how-to-use-scim-with-sso-a-developer-s-guide); [WorkOS SCIM vs SSO](https://workos.com/guide/scim-vs-sso)
- Each enterprise customer gets its own connection scoped to its organization. — [Clerk: Federated identity for enterprise SaaS](https://clerk.com/articles/federated-identity-for-enterprise-saas-saml-oidc-and-scim-2)
- Enterprise procurement often requires SSO (and SCIM) before signing. — [WorkOS: How SSO works](https://workos.com/blog/how-sso-works)
- Some WorkOS blog dates in search results looked inconsistent, so verify SDK calls and pricing against current docs. — [WorkOS SCIM/SSO guide](https://workos.com/blog/how-to-use-scim-with-sso-a-developer-s-guide)

### Inferences
- **Sequence for a small team**
  1. Email+password with Argon2id hashing, server-side sessions (HttpOnly, Secure, SameSite cookies) or short-lived JWT plus a refresh token, TOTP/WebAuthn MFA with an "enforce MFA" tenant setting, and session revocation on role change or deprovisioning.
  2. Verified domains per tenant, then SSO-enforced login for those domains.
  3. SCIM with group-to-org-unit and role mappings. Mark SCIM-managed users read-only in the members UI.
  4. A tenant setting for session lifetime.
- Authorization data must not be trusted from IdP claims at request time without mapping. Resolve claims into `role_assignment` rows at login or provisioning time, so the PDP has one source of truth and the effective-permissions view stays accurate.

### Gaps
- I did not fetch OWASP Session Management, Authentication or MFA cheat sheets or NIST SP 800-63B within budget. The session and MFA specifics above (Argon2id, cookie flags, TOTP/WebAuthn) are standard practice but unsourced here and should be verified.
- No pricing comparison of WorkOS, Clerk and Auth0 for SSO/SCIM was gathered.
