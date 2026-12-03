"""Replay source: real recorded metrics fed to the platform one reading at a time.

The first ``history`` rows are loaded at start-up; every tick after that releases the next recorded
row, so a CSV exported from a warehouse behaves exactly like a live feed. When the file runs out the
source reports it and the clock stops: Kairo never invents data for a real dataset.
"""
from __future__ import annotations

import numpy as np


class ReplaySource:
    def __init__(self, columns: dict[str, np.ndarray]):
        lengths = {len(v) for v in columns.values()}
        if len(lengths) != 1:
            raise ValueError("all columns must have the same length")
        self.columns = columns
        self.length = lengths.pop()
        self.faults: list = []

    def series(self) -> dict[str, np.ndarray]:
        return self.columns

    def values_at(self, tick: int) -> dict[str, float] | None:
        if tick >= self.length:
            return None
        return {k: float(v[tick]) for k, v in self.columns.items()}

    def inject(self, fault) -> None:  # noqa: ANN001
        raise ValueError("recorded data cannot be changed; faults are only for simulated workspaces")
