# ADR-006: A seeded business causal simulator, replayed on a clock, is the sandbox data source

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Arun

## Context
Kairo needs realistic data for demos, development, onboarding and tests without customer data, and the data must
carry ground truth so detection and root cause can be scored. Open datasets with permissive licences exist (UCI
Online Retail II, DataCo, RCAEval) but none covers a whole company's departments with causal structure and labelled
faults; SDV is BSL-licensed; deep generators learn correlations without controllable faults. Trading platforms solve
"live but not real" with paper trading: replay a timestamped tape at a chosen speed, never reading ahead.

## Decision
* Build a structural causal model generator: scenario YAML (metrics, units, edges with lags and coefficients, root
  series with trend, seasonality, holidays and noise, accounting identities) plus a fault library (level shift,
  drift, spike, variance change, broken edge, missing data, unit change, tracking outage), deterministic from a seed.
* A sandbox tenant has a **feed**: a simulated clock the worker advances; it generates readings up to the simulated
  "now" only and writes them through the same ingest path as real data.
* Admins pause, resume, change speed, jump forward and inject faults live; every injection records ground truth and
  the UI shows whether Kairo found it.
* Sandbox is labelled everywhere (banner, `kk_test_` keys, watermark, no outbound notifications), Stripe-style.
* RCAEval cases join the analytics test suite to counter the known gap between synthetic and real incidents.

## Options Considered

### Option A: Own SCM + replay feed (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Medium (generator exists in v1 simulator, extended) |
| Cost | None |
| Scalability | Cheap to run per tenant |
| Team familiarity | High |

### Option B: Replay open datasets only
**Pros:** real distributions. **Cons:** no cross-department causality, no ground truth, licence limits.

### Option C: SDV / deep generative synthesis
**Pros:** realistic marginals. **Cons:** licence; no controllable causal faults.

## Trade-off Analysis
Only A gives labelled faults injected on demand through the real pipeline, which serves demos, onboarding and
regression testing at once.

## Consequences
- Easier: reproducible demos and CI scoring; onboarding ("try with sample company") without data.
- Harder: keeping scenarios believable — calibrate root series to open datasets.
- Revisit: replaying uploaded customer history through the same feed ("what would Kairo have caught last quarter").

## Action Items
1. [ ] Scenario schema and generator; three scenarios (retail, B2B SaaS, manufacturing).
2. [ ] Feed loop in the worker; fault injection API; ground-truth scoring view.
