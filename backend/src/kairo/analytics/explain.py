"""Explanations: viewer-scoped evidence -> template or LLM narrative -> validator.

The LLM only ever sees evidence already redacted for the viewer, and its output
is rejected unless every number and metric name traces back to that evidence.
"""
from __future__ import annotations

import json
import re
from typing import Any, Protocol

from .access import OrgTree, User, in_scope
from .graph import MetricGraph
from .incidents import Incident
from .types import Confidence

HEDGES = ("likely", "consistent with", "may ", "suggests", "probably", "appears", "possibly")


class Explainer(Protocol):
    def narrate(self, evidence: dict[str, Any]) -> str | None: ...


def build_evidence(
    inc: Incident, graph: MetricGraph, tree: OrgTree, viewer: User | None, owner_name: str | None = None
) -> dict[str, Any]:
    ex = inc.explanation
    assert ex is not None

    def visible(mid: str) -> bool:
        return viewer is None or in_scope(viewer, graph.metrics[mid].org_node_id, tree)

    def unit(mid: str) -> str:
        return tree.get(graph.metrics[mid].org_node_id).name

    def label(mid: str) -> str:
        return graph.metrics[mid].name if visible(mid) else f"a metric in {unit(mid)}"

    tgt = inc.anomalies[ex.target_id]
    chain: list[str] = []
    for mid in ex.chain:
        lab = label(mid)
        if not chain or chain[-1] != lab:  # collapse consecutive hidden steps
            chain.append(lab)

    contributions: list[dict[str, Any]] = []
    hidden: dict[str, float] = {}
    for c in ex.causes:
        pct = round(c.share * 100)
        if pct <= 0:
            continue
        if visible(c.metric_id):
            contributions.append({"name": graph.metrics[c.metric_id].name, "share_pct": pct})
        else:
            hidden[unit(c.metric_id)] = hidden.get(unit(c.metric_id), 0) + pct
    for u, pct in hidden.items():
        contributions.append({"name": f"{u} (outside your scope)", "share_pct": pct})

    root: dict[str, Any] | None = None
    outside: dict[str, Any] | None = None
    if ex.root_metric_id:
        r = ex.root_metric_id
        ra = inc.anomalies.get(r)
        top = next((c for c in ex.causes if c.metric_id == r), None)
        root = {
            "name": label(r),
            "visible": visible(r),
            "share_pct": round(top.share * 100) if top else None,
            "change_pct": round(ra.delta_pct, 1) if ra and visible(r) else None,
        }
        if not visible(r):
            outside = {"unit": unit(r), "escalated_to": owner_name}
    return {
        # direction follows the reported change so the words never contradict the number
        "target": {"name": label(ex.target_id), "change_pct": round(tgt.delta_pct, 1),
                   "direction": ("up" if tgt.delta_pct > 0 else "down") if tgt.delta_pct else
                                ("up" if tgt.direction > 0 else "down")},
        "root_cause": root,
        "chain": chain,
        "contributions": contributions,
        "unexplained_pct": round(ex.unexplained_share * 100),
        "confidence": ex.confidence.value,
        "n_metrics_affected": len(inc.anomalies),
        "outside_scope": outside,
        "notes": [] if viewer is not None else list(ex.notes),
    }


def _pct(v: float, signed: bool = False) -> str:
    s = f"{abs(v):.0f}" if abs(v) >= 10 else f"{abs(v):.1f}".rstrip("0").rstrip(".")
    return (("+" if v > 0 else "-" if v < 0 else "") + s + "%") if signed else s + "%"


def template_narrative(ev: dict[str, Any]) -> str:
    """Plain-language explanation built only from the viewer's evidence (safe without an LLM)."""
    t = ev["target"]
    move = f"{t['name']} {'rose' if t['direction'] == 'up' else 'fell'} {_pct(t['change_pct'])}"
    rc = ev["root_cause"]
    sure = ev["confidence"] == Confidence.HIGH.value
    if rc is None:
        return (f"{move}. None of the upstream metrics in the graph explain it, so the cause is likely inside "
                f"this metric's own process, outside the business, or not modelled yet.")
    if ev["outside_scope"]:
        o = ev["outside_scope"]
        who = f" It has been escalated to {o['escalated_to']}." if o.get("escalated_to") else ""
        return f"{move}. The likely cause is upstream in {o['unit']}, which is outside your view.{who}"
    if len(ev["chain"]) <= 1 or rc["name"] == t["name"]:
        where = ("the change starts in this metric itself" if sure
                 else "the change most likely starts in this metric itself")
        return f"{move}. Nothing upstream in the graph explains it, so {where}."
    lead = "The cause traces back to" if sure else "This most likely traces back to"
    change = f" ({_pct(rc['change_pct'], signed=True)})" if rc.get("change_pct") is not None else ""
    share = f", which accounts for {rc['share_pct']}% of the change" if rc.get("share_pct") else ""
    middle = ev["chain"][1:-1]
    if middle:
        via = middle[0] if len(middle) == 1 else ", ".join(middle[:-1]) + " and " + middle[-1]
        path = f" It reached {t['name']} through {via}."
    else:
        path = f" It affects {t['name']} directly."
    return f"{move}. {lead} {rc['name']}{change}{share}.{path}"


# --- validator -----------------------------------------------------------------
_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?")


def _numbers(obj: Any) -> list[float]:
    if isinstance(obj, bool):
        return []
    if isinstance(obj, (int, float)):
        return [abs(float(obj))]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in _numbers(v)]
    if isinstance(obj, (list, tuple)):
        return [n for v in obj for n in _numbers(v)]
    return []


def _names(obj: Any) -> list[str]:
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [n for v in obj.values() for n in _names(v)]
    if isinstance(obj, (list, tuple)):
        return [n for v in obj for n in _names(v)]
    return []


def validate_narrative(text: str, evidence: dict[str, Any], all_metric_names: list[str]) -> list[str]:
    """Return a list of problems; empty means the narrative is safe to show."""
    errors: list[str] = []
    allowed = _numbers(evidence)
    for m in _NUM.findall(text):
        v = float(m)
        if not any(abs(v - a) <= (0.5 if a >= 10 else 0.05) for a in allowed):
            errors.append(f"number {m} not in evidence")
    evidence_text = " ".join(_names(evidence)).lower()
    stripped = text.lower()
    for name in sorted(all_metric_names, key=len, reverse=True):
        n = name.lower()
        if n in evidence_text:
            stripped = stripped.replace(n, " ")
    for name in all_metric_names:
        if re.search(rf"\b{re.escape(name.lower())}\b", stripped):
            errors.append(f"metric '{name}' not in evidence for this viewer")
    if evidence["confidence"] != Confidence.HIGH.value and not any(h in text.lower() for h in HEDGES):
        errors.append("missing hedged wording for non-High confidence")
    return errors


def narrate(llm: Explainer | None, evidence: dict[str, Any], all_metric_names: list[str]) -> tuple[str, str]:
    """Return (text, source) where source is 'llm' or 'template'."""
    if llm is not None:
        try:
            text = llm.narrate(evidence)
        except Exception:  # provider outage must never break an incident
            text = None
        if text and not validate_narrative(text, evidence, all_metric_names):
            return text.strip(), "llm"
    return template_narrative(evidence), "template"


def evidence_key(evidence: dict[str, Any]) -> str:
    import hashlib

    return hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
