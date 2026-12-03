"""Sliding-window attempt counter, in process memory.

Enough for one api process; with several replicas each enforces its own window, so the effective limit
multiplies by the replica count. Move to a Postgres or Redis counter when running more than one replica.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class AttemptLimiter:
    def __init__(self, limit: int, window_seconds: float) -> None:
        self.limit, self.window = limit, window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def blocked(self, *keys: str) -> bool:
        now = time.monotonic()
        with self._lock:
            return any(self._prune(k, now) >= self.limit for k in keys)

    def hit(self, *keys: str) -> None:
        now = time.monotonic()
        with self._lock:
            for k in keys:
                self._prune(k, now)
                self._hits[k].append(now)

    def reset(self, *keys: str) -> None:
        with self._lock:
            for k in keys:
                self._hits.pop(k, None)

    def _prune(self, key: str, now: float) -> int:
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return len(q)
