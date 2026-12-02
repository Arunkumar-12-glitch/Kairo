"""Deterministic linear structural-causal-model simulator with fault injection.

Faults are added to a node's *own* noise term, so they propagate through the
declared edges exactly the way a real upstream cause would.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np


@dataclass
class NodeSpec:
    id: str
    intercept: float
    noise_sd: float
    season_amp: float = 0.0
    parents: list[tuple[str, float, int]] = field(default_factory=list)  # (parent, coef, true_lag)


@dataclass(frozen=True)
class Fault:
    node: str
    shift_sigma: float   # size in units of the node's own noise sd (signed)
    at_tick: int
    until_tick: int | None = None


class Simulator:
    def __init__(self, nodes: list[NodeSpec], *, period: int = 24, horizon: int = 1500, seed: int = 7):
        self.nodes = {n.id: n for n in nodes}
        self.order = self._topo(nodes)
        self.period, self.horizon, self.seed = period, horizon, seed
        self.faults: list[Fault] = []
        self._cache: dict[str, np.ndarray] | None = None

    @staticmethod
    def _topo(nodes: list[NodeSpec]) -> list[str]:
        done: list[str] = []
        pending = {n.id: n for n in nodes}
        while pending:
            ready = [i for i, n in pending.items() if all(p[0] in done for p in n.parents)]
            if not ready:
                raise ValueError("cycle in simulator spec")
            for i in ready:
                done.append(i)
                del pending[i]
        return done

    def inject(self, fault: Fault) -> None:
        self.faults.append(fault)
        self._cache = None

    def clear_faults(self) -> None:
        self.faults.clear()
        self._cache = None

    def series(self) -> dict[str, np.ndarray]:
        if self._cache is not None:
            return self._cache
        T = self.horizon
        t = np.arange(T)
        out: dict[str, np.ndarray] = {}
        for k, nid in enumerate(self.order):
            n = self.nodes[nid]
            rng = np.random.default_rng([self.seed, k])  # per-node stream: stable under graph edits
            own = rng.normal(0.0, n.noise_sd, T)
            for f in self.faults:
                if f.node == nid:
                    end = f.until_tick if f.until_tick is not None else T
                    own[f.at_tick:end] += f.shift_sigma * n.noise_sd
            x = n.intercept + own + n.season_amp * np.sin(2 * np.pi * t / self.period)
            for pid, coef, lag in n.parents:
                src = out[pid]
                shifted = np.empty(T)
                shifted[:lag] = src[0]
                shifted[lag:] = src[: T - lag] if lag else src
                x = x + coef * (shifted - self.nodes[pid].intercept)
            out[nid] = x
        self._cache = out
        return out

    def values_at(self, tick: int) -> dict[str, float]:
        if tick >= self.horizon:
            # A long-running demo outlives any fixed horizon. Regenerating with a longer one keeps every
            # earlier value: each node draws from its own stream, so the first T draws are the same.
            self.horizon = max(2 * self.horizon, tick + 1)
            self._cache = None
        s = self.series()
        return {k: float(v[tick]) for k, v in s.items()}
