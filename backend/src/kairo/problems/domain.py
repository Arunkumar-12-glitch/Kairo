"""Problems as each reader sees them. Pure: the stored explanation in, a redacted view out.

A problem's explanation is stored once, unredacted. Every read rebuilds the evidence for that reader: metrics
outside their view become "a metric in <department>", and the narrative is written from the redacted evidence,
so it can never mention what the reader may not see.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from kairo.analytics.explain import template_narrative


@dataclass(frozen=True)
class MetricInfo:
    id: str
    name: str
    unit: str
    unit_id: str
    unit_name: str


@dataclass(frozen=True)
class Member:
    """One metric's change inside a problem."""
    metric_id: str
    onset: datetime
    delta_pct: float
    delta_abs: float
    peak_z: float
    kind: str
    ongoing: bool


Visible = Callable[[str], bool]


def _label(info: dict[str, MetricInfo], visible: Visible, mid: str) -> str:
    m = info[mid]
    return m.name if visible(mid) else f"a metric in {m.unit_name}"


def evidence(ex: dict[str, Any], members: dict[str, Member], info: dict[str, MetricInfo], visible: Visible,
             owner_name: str | None) -> dict[str, Any]:
    """The same shape as kairo.analytics.explain.build_evidence, built from stored data."""
    target = ex["target"]
    tgt = members.get(target)
    chain: list[str] = []
    for mid in ex.get("chain", []):
        if mid not in info:
            continue
        lab = _label(info, visible, mid)
        if not chain or chain[-1] != lab:
            chain.append(lab)
    contributions: list[dict[str, Any]] = []
    hidden: dict[str, float] = {}
    for c in ex.get("causes", []):
        pct = round(c["share"] * 100)
        if pct <= 0 or c["metric"] not in info:
            continue
        if visible(c["metric"]):
            contributions.append({"name": info[c["metric"]].name, "share_pct": pct})
        else:
            u = info[c["metric"]].unit_name
            hidden[u] = hidden.get(u, 0) + pct
    for u, pct in hidden.items():
        contributions.append({"name": f"{u} (outside your scope)", "share_pct": pct})
    root = ex.get("root")
    root_ev = outside = None
    if root and root in info:
        ra = members.get(root)
        top = next((c for c in ex.get("causes", []) if c["metric"] == root), None)
        root_ev = {"name": _label(info, visible, root), "visible": visible(root),
                   "share_pct": round(top["share"] * 100) if top else None,
                   "change_pct": round(ra.delta_pct, 1) if ra and visible(root) else None}
        if not visible(root):
            outside = {"unit": info[root].unit_name, "escalated_to": owner_name}
    change = tgt.delta_pct if tgt else 0.0
    return {
        "target": {"name": _label(info, visible, target), "change_pct": round(change, 1),
                   "direction": "up" if change > 0 else "down"},
        "root_cause": root_ev,
        "chain": chain,
        "contributions": contributions,
        "unexplained_pct": round(ex.get("unexplained_share", 0) * 100),
        "confidence": ex.get("confidence", "Low"),
        "n_metrics_affected": len(members),
        "outside_scope": outside,
        "notes": [],
    }


def narrative(ev: dict[str, Any]) -> str:
    return template_narrative(ev)


def _pct(v: float) -> str:
    a = abs(v)
    return f"{a:.0f}%" if a >= 10 else f"{a:.1f}".rstrip("0").rstrip(".") + "%"


def title(ex: dict[str, Any], members: dict[str, Member], info: dict[str, MetricInfo], visible: Visible) -> str:
    target = ex["target"]
    tgt = members.get(target)
    if target not in info or tgt is None:
        return "A metric changed"
    name = info[target].name if visible(target) else f"A metric in {info[target].unit_name}"
    verb = "rose" if tgt.delta_pct > 0 else "fell"
    return f"{name} {verb} {_pct(tgt.delta_pct)}"


def confidence_reason(ex: dict[str, Any]) -> str:
    c = ex.get("confidence", "Low")
    unexplained = ex.get("unexplained_share", 0)
    if not ex.get("root") or ex.get("root") == ex.get("target"):
        return "Nothing upstream moved first, so the change appears to start at this metric itself."
    if c == "High":
        return "The cause started first and the size of each step fits the connections between the metrics."
    if c == "Medium":
        if unexplained >= 0.3:
            return f"The cause started first, but {round(unexplained * 100)}% of the change is not explained by it."
        return "The cause started first, but the timing or size of one step fits the connections only loosely."
    return "The timing and sizes don't line up clearly. Treat the cause as a lead to check, not a finding."


def _when(onset: datetime, first: datetime, step: int) -> str:
    gap = int((onset - first).total_seconds()) // max(step, 1)
    if gap <= 0:
        return "same hour" if step == 3600 else "same time"
    seconds = gap * step
    if seconds < 86400:
        hours = seconds // 3600
        return f"{hours} h later" if hours >= 1 else f"{seconds // 60} min later"
    days = seconds // 86400
    return "1 day later" if days == 1 else f"{days} days later"


def trace(ex: dict[str, Any], members: dict[str, Member], info: dict[str, MetricInfo], visible: Visible,
          step: int) -> list[dict[str, Any]]:
    """Stations from the cause to the metric someone noticed. Consecutive hidden stations collapse into one."""
    chain = [m for m in ex.get("chain", []) if m in info] or [ex["target"]]
    root = ex.get("root")
    first = min((members[m].onset for m in chain if m in members), default=None)
    out: list[dict[str, Any]] = []
    for i, mid in enumerate(chain):
        m = info[mid]
        vis = visible(mid)
        role = ("cause" if mid == root and len(chain) > 1 else
                "noticed" if i == len(chain) - 1 else "affected")
        if not vis:
            if out and out[-1]["role"] == "hidden" and out[-1]["unit_id"] == m.unit_id:
                continue
            role = "hidden"
        member = members.get(mid)
        out.append({
            "id": mid if vis else f"hidden-{i}",
            "role": role,
            "metric": m.name if vis else f"A metric in {m.unit_name}",
            "metric_id": mid if vis else None,
            "department": m.unit_name,
            "unit_id": m.unit_id,
            "change": (("+" if member.delta_pct > 0 else "−") + _pct(member.delta_pct)) if member and vis else None,
            "when": (member.onset.strftime("%a %H:%M") if i == 0 else _when(member.onset, first, step))
                    if member and first else None,
        })
    return out
