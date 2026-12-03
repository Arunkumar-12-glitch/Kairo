"""Explicit, editable metric dependency graph. Only APPROVED edges drive RCA."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

import networkx as nx

from .types import EdgeStatus, Provenance, Validation


@dataclass
class Metric:
    id: str
    name: str
    org_node_id: str
    unit: str = ""
    value_per_unit: float = 0.0  # money per unit of deviation per tick, for impact ranking
    min_delta_pct: float = 5.0  # business gate: ignore smaller relative deviations


@dataclass
class Edge:
    src: str
    dst: str
    lag_min: int = 0
    lag_max: int = 0
    provenance: Provenance = Provenance.DECLARED
    status: EdgeStatus = EdgeStatus.APPROVED
    validation: Validation = Validation.UNVALIDATED
    p_value: float | None = None
    # org unit id -> user id of the person who confirmed that side of a proposed link
    confirmations: dict[str, str] = field(default_factory=dict)
    decided_by: str | None = None

    @property
    def id(self) -> str:
        """Opaque, stable id: lets people act on a link without learning a hidden metric's id."""
        return hashlib.sha256(f"{self.src}->{self.dst}".encode()).hexdigest()[:12]

    @property
    def lag_ref(self) -> int:
        return (self.lag_min + self.lag_max) // 2


class MetricGraph:
    def __init__(self) -> None:
        self.metrics: dict[str, Metric] = {}
        self.edges: list[Edge] = []
        self.version = 0

    # -- mutation ----------------------------------------------------------
    def add_metric(self, m: Metric) -> None:
        self.metrics[m.id] = m
        self.version += 1

    def add_edge(self, e: Edge) -> None:
        for end in (e.src, e.dst):
            if end not in self.metrics:
                raise ValueError(f"unknown metric {end}")
        if self.edge(e.src, e.dst) is not None:
            raise ValueError(f"duplicate edge {e.src}->{e.dst}")
        if e.status == EdgeStatus.APPROVED:
            self._check_acyclic(e)
        self.edges.append(e)
        self.version += 1

    def set_status(self, src: str, dst: str, status: EdgeStatus) -> None:
        e = self.edge(src, dst)
        if e is None:
            raise KeyError(f"{src}->{dst}")
        if status == EdgeStatus.APPROVED:
            self._check_acyclic(e)
        e.status = status
        self.version += 1

    def _check_acyclic(self, e: Edge) -> None:
        g = self.digraph()
        if e.src == e.dst or (e.dst in g and e.src in g and nx.has_path(g, e.dst, e.src)):
            raise ValueError(f"edge {e.src}->{e.dst} would create a cycle")

    # -- queries -----------------------------------------------------------
    def edge(self, src: str, dst: str) -> Edge | None:
        return next((e for e in self.edges if e.src == src and e.dst == dst), None)

    def edge_by_id(self, edge_id: str) -> Edge | None:
        return next((e for e in self.edges if e.id == edge_id), None)

    def digraph(self) -> nx.DiGraph:
        g = nx.DiGraph()
        g.add_nodes_from(self.metrics)
        for e in self.edges:
            if e.status == EdgeStatus.APPROVED:
                g.add_edge(e.src, e.dst)
        return g

    def parents(self, node: str) -> list[str]:
        return [e.src for e in self.edges if e.dst == node and e.status == EdgeStatus.APPROVED]

    def children(self, node: str) -> list[str]:
        return [e.dst for e in self.edges if e.src == node and e.status == EdgeStatus.APPROVED]

    def ancestors(self, node: str, max_depth: int = 4) -> dict[str, int]:
        """Upstream metrics with their minimum hop distance, limited by depth."""
        seen: dict[str, int] = {}
        frontier = [node]
        for depth in range(1, max_depth + 1):
            nxt: list[str] = []
            for n in frontier:
                for p in self.parents(n):
                    if p not in seen and p != node:
                        seen[p] = depth
                        nxt.append(p)
            frontier = nxt
        return seen

    def related(self, a: str, b: str) -> bool:
        """a and b lie on a common directed path (either direction)."""
        g = self.digraph()
        return nx.has_path(g, a, b) or nx.has_path(g, b, a)

    def paths(self, src: str, dst: str, cutoff: int = 6) -> list[list[str]]:
        g = self.digraph()
        if src not in g or dst not in g:
            return []
        return [list(p) for p in nx.all_simple_paths(g, src, dst, cutoff=cutoff)]

    def path_lag_max(self, src: str, dst: str) -> int:
        """Largest total lag along any path src -> dst (0 if none)."""
        best = 0
        for p in self.paths(src, dst):
            best = max(best, sum(self.edge(a, b).lag_max for a, b in zip(p, p[1:], strict=False)))  # type: ignore[union-attr]
        return best
