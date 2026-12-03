"""The one write path for readings, and windowed reads for analysis and charts (data plan §2).

CSV import, the push API, model predictions and the sandbox feed all write through `write_readings`, which
validates, aligns timestamps to each metric's granularity, upserts idempotently, and queues the company for
analysis in the same transaction.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

import numpy as np
from sqlalchemy import Connection, text

from kairo.shared.clock import utcnow
from kairo.shared.events import emit

EARLIEST = timedelta(days=400)
LATEST = timedelta(days=1)


@dataclass(frozen=True)
class Row:
    metric_id: UUID
    ts: datetime
    value: float


@dataclass(frozen=True)
class Rejected:
    index: int
    reason: str


@dataclass(frozen=True)
class WriteResult:
    accepted: int
    rejected: list[Rejected]


def align(ts: datetime, step: int) -> datetime:
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=UTC)
    epoch = int(ts.timestamp())
    return datetime.fromtimestamp(epoch - epoch % step, tz=UTC)


def write_readings(conn: Connection, tenant_id: UUID, source_id: UUID | None, rows: Sequence[Row], *,
                   granularity: dict[UUID, int], units: dict[UUID, UUID], now: datetime | None = None,
                   check_time: bool = True, analyse: bool = True) -> WriteResult:
    """`granularity` and `units` map every writable metric to its bucket size and department; rows for other
    metrics are rejected. Simulated feeds pass check_time=False (their clock runs ahead of the wall clock)."""
    now = now or utcnow()
    accepted: dict[tuple[UUID, datetime], float] = {}
    rejected: list[Rejected] = []
    for i, r in enumerate(rows):
        step = granularity.get(r.metric_id)
        if step is None:
            rejected.append(Rejected(i, "unknown or read-only metric"))
            continue
        if not isinstance(r.value, (int, float)) or not math.isfinite(r.value):
            rejected.append(Rejected(i, "value must be a finite number"))
            continue
        ts = align(r.ts, step)
        if check_time and not (now - EARLIEST <= ts <= now + LATEST):
            rejected.append(Rejected(i, "timestamp must be within the last 400 days and at most 1 day ahead"))
            continue
        accepted[(r.metric_id, ts)] = float(r.value)
    if accepted:
        conn.execute(text("""
            insert into reading (tenant_id, metric_id, ts, value, source_id) values (:t, :m, :ts, :v, :s)
            on conflict (tenant_id, metric_id, ts) do update set value = excluded.value, source_id = excluded.source_id
        """), [{"t": tenant_id, "m": m, "ts": ts, "v": v, "s": source_id} for (m, ts), v in accepted.items()])
        if source_id is not None:
            conn.execute(text("update source set last_seen_at = now() where id = :s"), {"s": source_id})
        if analyse:
            request_analysis(conn, tenant_id)
        metric_ids = {m for m, _ in accepted}
        stamps = [ts for _, ts in accepted]
        emit(conn, tenant_id, "readings.written", units={units[m] for m in metric_ids if m in units},
             metrics=[str(m) for m in metric_ids], to=max(stamps).isoformat())
    return WriteResult(len(accepted), rejected)


def request_analysis(conn: Connection, tenant_id: UUID) -> None:
    conn.execute(text("""
        insert into analysis_queue (tenant_id) values (:t) on conflict (tenant_id) do nothing
    """), {"t": tenant_id})


def latest(conn: Connection, metric_ids: Iterable[UUID]) -> dict[UUID, tuple[datetime, float]]:
    ids = list(metric_ids)
    if not ids:
        return {}
    rows = conn.execute(text("""
        select m.id, r.ts, r.value from unnest(cast(:ids as uuid[])) as m(id)
        cross join lateral (select ts, value from reading where metric_id = m.id order by ts desc limit 1) r
    """), {"ids": ids})
    return {r.id: (r.ts, r.value) for r in rows}


def window(conn: Connection, metric_ids: Sequence[UUID], end: datetime, steps: int, step: int
           ) -> dict[UUID, np.ndarray]:
    """Arrays of `steps` buckets ending at `end` (inclusive); NaN where no reading exists."""
    start = end - timedelta(seconds=step * (steps - 1))
    out = {m: np.full(steps, np.nan) for m in metric_ids}
    if not metric_ids:
        return out
    rows = conn.execute(text("""
        select metric_id, ts, value from reading
         where metric_id = any(cast(:ids as uuid[])) and ts between :a and :b
    """), {"ids": list(metric_ids), "a": start, "b": end})
    for r in rows:
        i = int((r.ts - start).total_seconds()) // step
        if 0 <= i < steps:
            out[r.metric_id][i] = r.value
    return out


def series(conn: Connection, metric_id: UUID, start: datetime, end: datetime, limit: int = 5000
           ) -> list[tuple[datetime, float]]:
    rows = conn.execute(text("""
        select ts, value from reading where metric_id = :m and ts between :a and :b order by ts limit :n
    """), {"m": metric_id, "a": start, "b": end, "n": limit})
    return [(r.ts, r.value) for r in rows]
