"""Incident model + grouping of anomalies along the dependency graph."""
from __future__ import annotations

from dataclasses import dataclass, field

from .actions import Owner, RecommendedAction
from .detection import Anomaly
from .graph import MetricGraph
from .rca import Explanation
from .types import IncidentStatus


@dataclass
class Incident:
    id: str
    opened_tick: int
    updated_tick: int
    anomalies: dict[str, Anomaly]
    status: IncidentStatus = IncidentStatus.OPEN
    explanation: Explanation | None = None
    explained_at: int = -1
    last_change_tick: int = 0
    owner: Owner | None = None
    sla_due_tick: int | None = None
    action: RecommendedAction | None = None
    approved_by: str | None = None
    quiet_ticks: int = 0
    escalations: list[str] = field(default_factory=list)

    @property
    def metric_ids(self) -> set[str]:
        return set(self.anomalies)


def group_anomalies(anoms: list[Anomaly], graph: MetricGraph, window: int) -> list[list[Anomaly]]:
    """Union anomalies whose onsets are within ``window`` ticks and which lie on a
    common directed path in the approved graph. Cascades become one group."""
    parent = list(range(len(anoms)))

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(len(anoms)):
        for j in range(i + 1, len(anoms)):
            a, b = anoms[i], anoms[j]
            if abs(a.onset - b.onset) <= window and graph.related(a.metric_id, b.metric_id):
                parent[find(i)] = find(j)
    groups: dict[int, list[Anomaly]] = {}
    for i, a in enumerate(anoms):
        groups.setdefault(find(i), []).append(a)
    return sorted(groups.values(), key=lambda g: min(a.onset for a in g))


def pick_target(group: list[Anomaly], graph: MetricGraph, impact: dict[str, float] | None = None,
                depth: int = 4) -> str:
    """Pick the sink that explains the most of the incident: the one with the most anomalous
    ancestors in the group, then money impact, then |z|."""
    ids = {a.metric_id for a in group}
    sinks = [a for a in group if not any(c in ids for c in graph.children(a.metric_id))] or group
    impact = impact or {}

    def key(a: Anomaly) -> tuple[int, float, float]:
        covered = len(ids & set(graph.ancestors(a.metric_id, depth)))
        return covered, impact.get(a.metric_id, 0.0), abs(a.peak_z)

    return max(sinks, key=key).metric_id
