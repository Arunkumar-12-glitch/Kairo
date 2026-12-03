# ADR-003: Pooled Postgres with application scoping and forced RLS; separate control plane

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Arun

## Context
Kairo hosts many companies. A bug in one query must not expose another tenant. The provider must be able to operate
tenants without being able to read their data. AWS's guidance is that authentication and authorization alone are not
isolation; Postgres RLS is a strong backstop but has documented traps (pooled `SET`, owner bypass, security-definer
views, missing `WITH CHECK`, permissive OR-combination, global unique indexes).

## Decision
* All tenant data in one Postgres database ("pool"); every tenant table has `tenant_id`, RLS **enabled and forced**,
  one `AS RESTRICTIVE` policy with `USING` and `WITH CHECK` on
  `tenant_id = (select current_setting('kairo.tenant_id')::uuid)`.
* The app connects as `kairo_app`: not owner, no `BYPASSRLS`. Migrations run as `kairo_owner`.
* Each request runs in one transaction that sets `kairo.tenant_id` with `set_config(..., true)` (transaction-local).
* Repositories still filter by `tenant_id` explicitly; RLS is the second wall.
* Unique constraints include `tenant_id`. No security-definer views; views use `security_invoker`.
* Control-plane tables (tenants, operators, usage, support grants) are not tenant-scoped and only the control context
  touches them. Operators have no tenant session unless a support grant approved by the tenant is active.
* CI test: connect as `kairo_app` without a tenant set and assert every tenant table returns zero rows; and as tenant
  A assert tenant B's rows are invisible and unwritable.

## Options Considered

### Option A: Pool + app scoping + forced RLS (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Medium |
| Cost | One database |
| Scalability | Hundreds of tenants comfortably |
| Team familiarity | Medium |

### Option B: Schema per tenant
**Pros:** clear separation. **Cons:** migrations × tenants; connection and catalog bloat.

### Option C: Database per tenant (silo)
**Pros:** strongest isolation, per-tenant restore. **Cons:** operational cost; reserve for enterprise tier later.

## Trade-off Analysis
A gives two independent walls at the cost of discipline in migrations. B and C cost more operations than three
people can carry and are only needed for regulated buyers, which a later "silo" tier can serve with the same code.

## Consequences
- Easier: one migration path, cross-tenant operations for the control plane are explicit and rare.
- Harder: every new table must add the policy — a test enumerates tables and fails if one lacks forced RLS.
- Revisit: per-tenant encryption keys (customer-held KMS) for enterprise; silo tier.

## Action Items
1. [ ] Migration helper `tenant_table(name)` that adds column, index, RLS and policy.
2. [ ] Isolation test suite as above, run in CI against real Postgres.
