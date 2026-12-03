# Kairo v2 data plan

What data Kairo needs, where it comes from, how it moves, and how we know the analysis is right. Decisions are in
ADR-002 (storage) and ADR-006 (simulator). Licences were checked in the research notes
(`docs/research/research_notes/Customizable multi tenant platform design/data_plan.md`).

## 1. What the product needs

| Need | Data | Source in v2.0 |
|---|---|---|
| Detect changes | Regular time series per metric (minute to day) | Ingest API, CSV import, sandbox feed |
| Trace causes | Causal links between metrics with lags | Declared by tenant, suggested from data, confirmed by both departments |
| Route to owners | Org units, people, roles | Tenant setup (members, units) |
| Show impact | A money metric (value per unit) and optionally a client dimension | Metric registry |
| Plug in models | Predictions with model version | Model push API |
| Prove it works | Faults with known causes | Simulator ground truth, RCAEval cases in tests |

## 2. Three ways data enters, one write path

```
 CSV upload ──preview/map──┐
 Push API (kk_live_/kk_test_)├──► ingest.write_readings ──► reading (Postgres, RLS) ──► outbox: readings.written
 Model predictions ─────────┤                                                              │
 Sandbox feed (worker) ─────┘                                                              ▼
                                                                         worker: detection → problems → SSE
```

Validation in `write_readings`: metric exists, is not archived, belongs to the tenant and is writable by the
source; value finite; timestamp within [-400 days, +1 day] and aligned to the metric's granularity (rounded down);
per-tenant daily row limit. Writes are idempotent upserts on `(tenant_id, metric_id, ts)`.

### CSV import
* Accepts wide format (one timestamp column, one column per metric) and long format (`timestamp, metric, value`).
* Preview detects the timestamp column, delimiter, decimal separator, currency symbols, granularity and gaps; shows
  each column with type, missing share and a sparkline.
* Mapping step: each column → existing metric or new metric (name, unit, department, direction of good); one
  column may be marked as money (value per unit = 1).
* Import runs as a job with progress; after import Kairo suggests links (conditional Granger, existing engine) and
  places them in the Connections review.
* Limits: 10 MB, 200 columns, 500 000 rows per file.

### Push API
`POST /api/v1/ingest/readings` with a source key. Body
`{"readings": [{"metric": "orders", "ts": "2026-12-01T10:00:00Z", "value": 412}]}`; up to 10 000 rows or 1 MB;
returns 202 with counts accepted and rejected (with reasons per row index). Keys are created per source, shown once,
stored as argon2 hash with a public prefix; `kk_test_` keys only write to sandbox tenants.

### Later: connectors
dlt (Apache 2.0) sources run as worker jobs on a schedule with cursor-based incremental loads and land through
`write_readings`. Airbyte connectors are Elastic License 2.0 and are not embedded.

## 3. The sandbox simulator (paper trading)

### Scenario format
```yaml
key: retail
name: Lumen Home            # fictional direct-to-consumer homewares retailer
granularity: 1h
start: 2026-09-01T00:00:00Z
history_days: 28            # generated instantly when the sandbox is created
units:
  - {key: marketing,  name: Marketing}
  - {key: web,        name: Web & Product}
  - {key: fulfilment, name: Fulfilment}
  - {key: care,       name: Customer Care}
  - {key: finance,    name: Finance}
metrics:
  - {key: ad_spend,        name: Ad spend,          unit: USD,     unit_key: marketing,  direction: neutral,
     root: {level: 820, weekly: 0.15, daily: 0.35, noise: 0.04}}
  - {key: sessions,        name: Site sessions,     unit: sessions, unit_key: web,        direction: up_good}
  - {key: conversion_rate, name: Conversion rate,   unit: "%",      unit_key: web,        direction: up_good,
     root: {level: 2.6, noise: 0.03}}
  - {key: orders,          name: Orders,            unit: orders,   unit_key: web,        direction: up_good}
  - {key: aov,             name: Average order value, unit: USD,    unit_key: finance,    direction: up_good,
     root: {level: 74, weekly: 0.04, noise: 0.02}}
  - {key: revenue,         name: Revenue,           unit: USD,      unit_key: finance,    direction: up_good,
     money: true, identity: "orders * aov"}
  ...
edges:
  - {from: ad_spend,   to: sessions,  lag: 1, coef: 1.9}
  - {from: sessions,   to: orders,    lag: 0, via: conversion_rate}   # orders = sessions × conversion_rate / 100
  ...
faults:
  - {key: checkout_outage, label: Checkout errors after a release, metric: conversion_rate, kind: level_shift, size: -0.45}
  - {key: carrier_delay,   label: Carrier delays,                  metric: carrier_delay_hours, kind: level_shift, size: 2.5}
  - {key: tracking_break,  label: Analytics tag removed,           metric: sessions, kind: tracking_outage}
```

### Generation rules
* Root series: `level × (1 + trend·t) × (1 + daily(t) + weekly(t)) × holiday(t) × (1 + noise)`; daily and weekly
  shapes are smooth curves calibrated from UCI Online Retail II (CC BY 4.0) hourly order counts.
* Child series: `base + Σ coef · deviation(parent, t − lag)` plus noise, so a parent's change propagates with lag.
* Identities hold exactly (revenue = orders × AOV; orders = sessions × conversion).
* Seasonality is shared across several metrics on purpose, so the engine meets correlation that is not causation.
* Deterministic: the same `(scenario, seed)` produces identical history; faults are applied as deltas, so a feed
  with no faults is the control run.

### Fault library
| Kind | Effect | Parameters |
|---|---|---|
| `level_shift` | Step change in the metric's own noise term | size (σ or relative), ramp steps |
| `drift` | Linear change over time | slope, duration |
| `spike` | Short burst | size, duration |
| `variance` | Noise scale change | factor |
| `broken_edge` | A parent's effect on a child weakens or reverses | edge, factor |
| `missing` | No readings for a window (data quality) | duration |
| `unit_change` | Values multiplied by a constant (data quality) | factor |
| `tracking_outage` | Metric collapses while the business is unchanged (data quality) | duration |

Each injection writes `injected_fault` (feed, fault, metric, simulated time, parameters, who). That row is the
ground truth.

### Feed (replay clock)
* `feed.sim_now` advances by `step_seconds × speed` per wall second (speed presets: 1 h/s, 1 h per 10 s, paused).
* The worker generates readings for `(previous sim_now, new sim_now]` only and writes them through
  `write_readings`. Nothing beyond `sim_now` exists in the database, so the product never "sees the future".
* Controls: pause, resume, speed, jump forward N hours (generated in one batch), inject fault now, end fault.
* Sandbox tenants show a persistent banner with the simulated clock; problems and exports carry a "Sandbox" label;
  notifications are not sent outside Kairo.

### Ground truth view
For each injected fault, the sandbox page shows: whether a problem opened, after how many steps, whether the root
cause matched the faulted metric, the confidence, and a link to the problem. This makes the demo self-evidently
honest and doubles as a manual QA screen.

## 4. Scenarios shipped

| Key | Company (fictional) | Departments | Metrics | Faults |
|---|---|---|---|---|
| `retail` | Lumen Home, online homewares | Marketing, Web & Product, Fulfilment, Customer Care, Finance | ~16 | checkout outage, carrier delay, stock-out, ad budget cut, tracking break |
| `saas` | Northstar Cloud, B2B software | Marketing, Product, Engineering, Customer Success, Finance | ~12 | slow API release, ad budget cut, docs outage, billing failure |
| `manufacturing` | Acme Foods, food producer | Procurement, Production, Operations, Sales, Finance | ~12 | supplier delay, line jam, quality hold, marketing cut |

Sign-up offers "Start with a sample company" (sandbox tenant from a scenario) or "Start empty" (live tenant).

## 5. Verifying the analysis

| Suite | Data | Gate in CI |
|---|---|---|
| Unit tests of the engine | Hand-built series | Must pass |
| Scenario regression | Each shipped scenario × each fault × 3 seeds, through the real pipeline | Root cause correct ≥ 90% for High/Medium confidence; zero problems in fault-free runs over 14 simulated days |
| Benchmark | `scripts/benchmark.py` random DAGs (existing) | Report only; tracked over time |
| RCAEval sample | A small MIT-licensed subset converted to readings | Report only (different domain) |

## 6. Datasets and licences

| Dataset | Licence | Use |
|---|---|---|
| UCI Online Retail II | CC BY 4.0 | Calibrate retail daily/weekly shapes; attribution in `NOTICE` |
| DataCo Supply Chain (v4–5) | CC BY 4.0 | Calibrate manufacturing lead times |
| RCAEval | MIT | Test cases |
| Olist, Instacart | Non-commercial | Not used in the product or repository |
| SDV | BSL 1.1 | Not used |

## 7. Retention and deletion

Readings kept 400 days by default (plan limit); problems and audit kept for the tenant's lifetime; sandbox tenants
deleted 30 days after last sign-in; tenant deletion removes all rows by `tenant_id` in one transaction after a
7-day grace period, and is recorded in the control-plane log.
