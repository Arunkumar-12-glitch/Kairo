# ADR-004: Scoped RBAC in Postgres with one policy module

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Arun

## Context
v1 had hard-coded capabilities per role in YAML, checked in several places. v2 needs company → department → team
scoping, custom roles per tenant, page sharing, list filtering that is fast, an admin "why can X see Y" view, and
redaction of out-of-scope causes. OWASP favours relationship- or attribute-based models over flat RBAC; roles
assigned at a node of a tree and inherited downward are relationship-based access in miniature.

## Decision
A fixed permission catalog in code; built-in roles; custom roles cloned from built-ins; role assignments
`(user, role, org_unit)` inherited down the unit subtree (a materialised id path matched by prefix; `ltree` was dropped because it is not available on every Postgres build we target, including the embedded test server); root-only permissions; page grants to a user, unit or the
whole tenant. One module `access.policy` exposes `check`, `visible_units` (a SQL filter) and `explain`. Every route
declares a requirement; invisible → 404, visible-but-denied → 403; deny by default.

## Options Considered

### Option A: Postgres model + in-process policy (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Medium |
| Cost | None extra |
| Scalability | Fine for thousands of users per tenant |
| Team familiarity | High |

**Pros:** list filtering is a SQL predicate; explain is a query; transactional with membership changes.
**Cons:** we own correctness — needs a persona × action test matrix.

### Option B: OpenFGA / SpiceDB
**Pros:** Zanzibar-grade model, sharing graphs. **Cons:** a second datastore to sync; list filtering needs
ListObjects/LookupResources trade-offs.

### Option C: Casbin
**Pros:** mature library. **Cons:** no org-unit hierarchy in its domain model.

### Option D: Cedar
**Pros:** analysable policies. **Cons:** community-only Python bindings.

## Trade-off Analysis
Our sharing needs are a tree plus page grants; A covers them with no extra system. Keeping every decision behind
`check/visible_units/explain` keeps a move to B cheap if sharing grows into graphs.

## Consequences
- Easier: auditability, explain screen, consistent 404/403 semantics.
- Harder: separation-of-duties rules live in our code (no self-elevation; grant only roles you hold at or below your
  scope; a second admin to create an Owner).
- Revisit: OpenFGA if cross-resource sharing (e.g. sharing metrics to other tenants) appears.

## Action Items
1. [ ] Catalog, built-in roles, policy module, FastAPI `require()` dependency.
2. [ ] Table-driven tests: persona × unit position × resource × action → allow / 403 / 404.
