# ADR-002: Store readings in Postgres behind a reading-store port

**Status:** Accepted
**Date:** 2026-12-03
**Deciders:** Vignesh, Arun

## Context
v1 kept readings in DuckDB, one in-memory or file database per workspace, written and read by the same process.
v2 runs several api replicas and a separate worker. DuckDB allows one writing process per file and cannot be read
by another process while written. Readings must also be isolated per tenant, joinable in time with problems, and
written in the same transaction as the outbox event that triggers analysis. Target volume is ~5M readings per tenant
per year, analysed in windows of at most a few thousand points per metric.

## Decision
Readings live in Postgres: `reading(tenant_id, metric_id, ts, value, source_id)` with primary key
`(tenant_id, metric_id, ts)`, RLS like every tenant table, monthly partitioning when a deployment passes ~50M rows.
Analysis loads windows into numpy. Access goes through a `ReadingStore` port so a columnar store can replace it.

## Options Considered

### Option A: Postgres table (chosen)
| Dimension | Assessment |
|---|---|
| Complexity | Low |
| Cost | No extra service |
| Scalability | Comfortable to ~10^8–10^9 rows with partitioning |
| Team familiarity | High |

**Pros:** one isolation mechanism; transactional with outbox; every replica can read.
**Cons:** slower aggregation than a columnar engine at large volume.

### Option B: Per-tenant DuckDB files with a single-writer service
| Dimension | Assessment |
|---|---|
| Complexity | High (writer service, read replicas or snapshots) |
| Cost | Low infrastructure |
| Scalability | Good per tenant; fleet management needed |
| Team familiarity | Medium |

**Pros:** physical isolation, per-file keys. **Cons:** cross-process reads, a new service, unverified native
encryption.

### Option C: TimescaleDB
**Pros:** Postgres-compatible, compression. **Cons:** key features under the source-available Tiger Data licence.

### Option D: ClickHouse
**Pros:** fastest analytics. **Cons:** a second database to run and secure; overkill at this scale.

## Trade-off Analysis
At the stated scale the cost that matters is operational and security complexity, not query speed. A is the only
option that adds nothing to run and keeps one tenant boundary.

## Consequences
- Easier: tests, backups, isolation proofs, transactional analysis triggers.
- Harder: very large tenants; heavy ad-hoc aggregation.
- Revisit: when a tenant exceeds ~100M readings or window loads exceed 200 ms p95 — implement a ClickHouse or
  DuckLake adapter behind `ReadingStore`.

## Action Items
1. [ ] `ReadingStore` port with `write`, `window`, `latest` and a Postgres adapter using `COPY`/bulk upsert.
2. [ ] Benchmark window loads in CI on a seeded tenant.
