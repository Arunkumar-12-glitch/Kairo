"""TimeSeriesStore adapter on embedded DuckDB. One lock = one writer at a time."""
from __future__ import annotations

import threading
from typing import Iterable

import duckdb
import numpy as np


class DuckDBStore:
    def __init__(self, path: str = ":memory:") -> None:
        self._con = duckdb.connect(path)
        self._con.execute("CREATE TABLE IF NOT EXISTS readings(metric_id VARCHAR, ts BIGINT, value DOUBLE)")
        self._lock = threading.Lock()

    def append(self, readings: Iterable[tuple[str, int, float]]) -> None:
        rows = list(readings)
        if not rows:
            return
        with self._lock:
            self._con.executemany("INSERT INTO readings VALUES (?, ?, ?)", rows)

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

    def close(self) -> None:
        with self._lock:
            self._con.close()
