# ADR-001: Modular monolith, with ports only at real seams

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh (backend lead), Arun (data, detection, access), Bukka (frontend)

## Context
The hackathon build put everything behind one `Platform` object (658 lines) holding in-memory state per process,
with a "hexagonal" label but ports only for storage. v2 needs many concerns (identity, access, pages, data, models,
problems, control plane) owned by a team of three, deployable as one image, testable in isolation. The research
found that full hexagonal layering is widely judged ceremony for small teams, and that a modular monolith only
stays modular if boundaries are enforced.

## Decision
One deployable (two process types: api, worker) split into bounded-context packages with a fixed internal shape
(`domain`, `repository`, `service`, `schemas`). Contexts call each other only through `service`. Ports and adapters
exist only where a swap is real or testing needs a fake: reading store, explainer (LLM), mailer, model caller,
clock, password hasher. The pure analytics engine keeps its own strict contract. Boundaries are enforced in CI with
import-linter.

## Options Considered

### Option A: Modular monolith, ports at seams (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Medium |
| Cost | One image, one database |
| Scalability | API scales horizontally; worker shards by tenant later |
| Team familiarity | High |

**Pros:** clear ownership per context; refactors stay local; no distributed-systems tax.
**Cons:** discipline needed; one bad migration affects everything.

### Option B: Full hexagonal everywhere
| Dimension | Assessment |
|---|---|
| Complexity | High |
| Cost | Many interfaces with one implementation each |
| Scalability | Same as A |
| Team familiarity | Medium |

**Pros:** maximal swap-ability. **Cons:** ceremony with no second implementation; slower to change.

### Option C: Microservices
| Dimension | Assessment |
|---|---|
| Complexity | Very high |
| Cost | Several services, network auth, tracing |
| Scalability | Best in theory |
| Team familiarity | Low |

**Pros:** independent deploys. **Cons:** three people cannot staff it; cross-service authorization and consistency.

## Trade-off Analysis
The swaps we can foresee (analytics store, authz engine, model integration styles, LLM provider) all sit behind
one interface each in A. Everything else is CRUD plus rules, where extra interfaces cost more than they return.

## Consequences
- Easier: tracing a request; local reasoning per context; one transaction across contexts when needed.
- Harder: preventing "just import the repository" shortcuts — the linter must stay green.
- Revisit: if a context needs a different scaling profile (e.g. ingest at very high volume), extract it first.

## Action Items
1. [ ] Move `core/` to `analytics/` unchanged; keep its purity contract.
2. [ ] Add independence and layers contracts in `pyproject.toml`.
3. [ ] Add a test that fails if any route lacks an authorization dependency.
