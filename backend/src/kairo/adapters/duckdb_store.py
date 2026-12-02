"""Storage adapter on embedded DuckDB: metric readings, the audit chain and link decisions.

Readings are the source of truth for detection; incidents are derived state and are recomputed from
readings after a restart. The audit chain and people's link decisions are persisted so they survive
restarts. One lock = one writer at a time.
"""
from __future__ import annotations

import json
import threading
from typing import Iterable

import duckdb
import numpy as np
import pandas as pd

from kairo.core.audit import AuditEntry


class DuckDBStore:
    def __init__(self, path: str = ":memory:") -> None:
        self._con = duckdb.connect(path)
        self._con.execute("CREATE TABLE IF NOT EXISTS readings(metric_id VARCHAR, ts BIGINT, value DOUBLE)")
        self._con.execute(
            "CREATE TABLE IF NOT EXISTS audit(id BIGINT PRIMARY KEY, ts DOUBLE, actor_id VARCHAR, acting_as_id VARCHAR,"
            " verb VARCHAR, object_type VARCHAR, object_id VARCHAR, payload VARCHAR, prev_hash VARCHAR, hash VARCHAR)")
        self._con.execute(
            "CREATE TABLE IF NOT EXISTS link_decisions(seq BIGINT, edge_id VARCHAR, src VARCHAR, dst VARCHAR,"
            " verb VARCHAR, user_id VARCHAR)")
        self._lock = threading.Lock()

    # ---- readings
    def append(self, readings: Iterable[tuple[str, int, float]]) -> None:
        rows = [r for r in readings if not np.isnan(r[2])]
        if not rows:
            return
        # One bulk insert from a frame: DuckDB's executemany binds row by row and is ~100x slower.
        batch = pd.DataFrame(rows, columns=["metric_id", "ts", "value"]).astype({"ts": "int64", "value": "float64"})
        with self._lock:
            self._con.register("_batch", batch)
            try:
                self._con.execute("INSERT INTO readings SELECT metric_id, ts, value FROM _batch")
            finally:
                self._con.unregister("_batch")

    def latest_tick(self) -> int | None:
        with self._lock:
            r = self._con.execute("SELECT max(ts) FROM readings").fetchone()
        return None if r is None or r[0] is None else int(r[0])

    def window(self, metric_ids: list[str], start: int, end: int) -> dict[str, np.ndarray]:
        """Dense arrays for ticks start..end inclusive; missing ticks are NaN."""
        n = end - start + 1
        out = {m: np.full(n, np.nan) for m in metric_ids}
        with self._lock:
            rows = self._con.execute(
                "SELECT metric_id, ts, value FROM readings WHERE ts BETWEEN ? AND ? AND metric_id IN (SELECT unnest(?))",
                [start, end, metric_ids],
            ).fetchall()
        for m, ts, v in rows:
            out[m][int(ts) - start] = v
        return out

    # ---- audit chain
    def append_audit(self, e: AuditEntry) -> None:
        with self._lock:
            self._con.execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              [e.id, e.ts, e.actor_id, e.acting_as_id, e.verb, e.object_type, e.object_id,
                               json.dumps(e.payload, default=str, sort_keys=True), e.prev_hash, e.hash])

    def load_audit(self) -> list[AuditEntry]:
        with self._lock:
            rows = self._con.execute("SELECT * FROM audit ORDER BY id").fetchall()
        return [AuditEntry(id=int(r[0]), ts=r[1], actor_id=r[2], acting_as_id=r[3], verb=r[4], object_type=r[5],
                           object_id=r[6], payload=json.loads(r[7]), prev_hash=r[8], hash=r[9]) for r in rows]

    # ---- link decisions
    def append_decision(self, edge_id: str, src: str, dst: str, verb: str, user_id: str) -> None:
        with self._lock:
            seq = self._con.execute("SELECT coalesce(max(seq), 0) + 1 FROM link_decisions").fetchone()[0]
            self._con.execute("INSERT INTO link_decisions VALUES (?, ?, ?, ?, ?, ?)", [seq, edge_id, src, dst, verb, user_id])

    def load_decisions(self) -> list[tuple[str, str, str, str, str]]:
        with self._lock:
            return [tuple(r) for r in self._con.execute(
                "SELECT edge_id, src, dst, verb, user_id FROM link_decisions ORDER BY seq").fetchall()]

    def close(self) -> None:
        with self._lock:
            self._con.close()
