"""Why: graph-constrained root-cause ranking.

The declared graph is the truth. For an incident target T:
  1. candidates = approved-graph ancestors of T (depth-limited)
  2. temporal precedence drops candidates that went anomalous after T
  3. BARO-style robust deviation per candidate (robust z of the seasonal residual)
  4. linear-SCM noise attribution: each node's *own* unexplained shift, so a node
     that only passes a spike downstream gets ~0 credit
  5. confidence from agreement between independent signals
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .detection import Anomaly, SeriesAnalysis
from .graph import MetricGraph
from .types import Confidence, Validation

NAN = float("nan")


@dataclass(frozen=True)
class RcaConfig:
    max_depth: int = 4
    back_margin: int = 3
    onset_tolerance: int = 1
    fit_gap: int = 2
    min_fit_points: int = 30
    smooth: int = 3          # rolling mean width for the noise-shift score
    noise_floor: float = 2.0  # shifts below this many sigmas count as "no evidence"


@dataclass
class Cause:
    metric_id: str
    deviation: float            # max |robust z| in the incident window
    onset: int | None           # None if the metric never went anomalous
    anomalous: bool
    share: float = 0.0          # attribution share, 0..1


@dataclass
class Explanation:
    target_id: str
    target_onset: int
    causes: list[Cause] = field(default_factory=list)  # ranked, best first
    unexplained_share: float = 0.0
    root_metric_id: str | None = None
    origin_metric_id: str | None = None  # root cause, or the target itself when only its own change explains it
    chain: list[str] = field(default_factory=list)      # root ... target
    confidence: Confidence = Confidence.LOW
    votes: dict[str, str | None] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    method: str = "linear-scm-noise-attribution"


def _rolling_mean(x: np.ndarray, m: int) -> np.ndarray:
    if len(x) < m:
        return np.array([])
    return np.convolve(x, np.ones(m) / m, mode="valid")


def _robust_sd(x: np.ndarray) -> float:
    x = x[~np.isnan(x)]
    if len(x) < 5:
        return NAN
    return float(max(1.4826 * np.median(np.abs(x - np.median(x))), 1e-9))


def _lagged(x: np.ndarray, lag: int) -> np.ndarray:
    out = np.full_like(x, NAN)
    if lag == 0:
        return x.copy()
    out[lag:] = x[:-lag]
    return out


def explain(
    target: str,
    analyses: dict[str, SeriesAnalysis],
    anomalies: dict[str, Anomaly],
    graph: MetricGraph,
    t_end: int,
    cfg: RcaConfig = RcaConfig(),
) -> Explanation:
    """``anomalies`` maps metric -> its anomaly relevant to this incident (if any).
    All analyses share one index axis; ``t_end`` is the last index (inclusive)."""
    tgt = anomalies[target]
    ex = Explanation(target_id=target, target_onset=tgt.onset)
    anc = graph.ancestors(target, cfg.max_depth)
    if not anc:
        ex.root_metric_id = ex.origin_metric_id = target
        ex.chain = [target]
        ex.confidence = Confidence.MEDIUM
        ex.unexplained_share = 1.0
        ex.notes.append("No modelled upstream drivers: the anomaly originates at this metric.")
        return ex

    back = {c: graph.path_lag_max(c, target) + cfg.back_margin for c in anc}
    win_lo = max(0, tgt.onset - max(back.values()))
    window = slice(win_lo, t_end + 1)

    # --- signals per candidate -------------------------------------------
    causes: dict[str, Cause] = {}
    for c in anc:
        a = anomalies.get(c)
        lo = max(0, tgt.onset - back[c])
        dev = float(np.nanmax(np.abs(analyses[c].z[lo:t_end + 1]))) if t_end >= lo else 0.0
        causes[c] = Cause(c, dev, a.onset if a else None, a is not None)

    # --- noise attribution on the whole ancestor subgraph + target --------
    nodes = set(anc) | {target}
    order = [n for n in _topo(graph, nodes)]
    onsets = [a.onset for n, a in anomalies.items() if n in nodes]
    fit_end = min(onsets) - max(back.values()) - cfg.fit_gap
    first_valid = min(int(np.argmax(~np.isnan(analyses[n].residual))) for n in nodes)
    fit = slice(first_valid, max(first_valid, fit_end))
    shifts: dict[str, float] = {}
    if (fit.stop - fit.start) < cfg.min_fit_points:
        ex.notes.append("Too little clean history to fit the structural model; ranked by deviation only.")
        method_fallback = True
    else:
        method_fallback = False
        resid = {n: analyses[n].residual for n in nodes}
        for n in order:
            ps = [p for p in graph.parents(n) if p in nodes]
            y = resid[n]
            if ps:
                X = np.column_stack([_lagged(resid[p], graph.edge(p, n).lag_ref) for p in ps] + [np.ones(len(y))])  # type: ignore[union-attr]
                rows = ~np.isnan(X).any(axis=1) & ~np.isnan(y)
                tr = np.zeros(len(y), bool)
                tr[fit] = True
                tr &= rows
                if tr.sum() < cfg.min_fit_points:
                    e = y - np.nanmedian(y[fit])
                else:
                    beta, *_ = np.linalg.lstsq(X[tr], y[tr], rcond=None)
                    e = np.where(rows, y - X @ beta, NAN)
            else:
                e = y - np.nanmedian(y[fit])
            sd = _robust_sd(e[fit])
            seg = e[window]
            seg = np.where(np.isnan(seg), 0.0, seg)
            rm = _rolling_mean(seg, cfg.smooth)
            shifts[n] = float(np.max(np.abs(rm)) / sd) if len(rm) and not np.isnan(sd) else 0.0

    # --- precedence: drop candidates that started after the target ---------
    kept = [c for c, k in causes.items() if (k.onset is None) or k.onset <= tgt.onset + cfg.onset_tolerance]
    dropped = sorted(set(causes) - set(kept))
    if dropped:
        ex.notes.append(f"Dropped by temporal precedence (anomalous after target): {', '.join(dropped)}.")

    if method_fallback:
        raw = {c: causes[c].deviation if causes[c].anomalous else 0.0 for c in kept}
        raw[target] = 0.0
    else:
        raw = {c: (shifts[c] if shifts[c] >= cfg.noise_floor else 0.0) for c in kept}
        raw[target] = shifts[target] if shifts[target] >= cfg.noise_floor else 0.0
    total = sum(raw.values())
    if total <= 0:
        ex.unexplained_share = 1.0
        ex.notes.append("Not explained by modelled upstream metrics.")
        ex.confidence = Confidence.LOW
        ex.causes = sorted((causes[c] for c in kept), key=lambda k: -k.deviation)
        return ex
    for c in kept:
        causes[c].share = raw[c] / total
    ex.unexplained_share = raw[target] / total
    ranked = sorted((causes[c] for c in kept), key=lambda k: (-k.share, -k.deviation))
    ex.causes = ranked
    best = ranked[0]

    if ex.unexplained_share >= best.share:
        ex.notes.append("Not explained by modelled upstream metrics: the target's own change dominates.")
        ex.origin_metric_id = target
        ex.confidence = Confidence.LOW
        return ex

    ex.root_metric_id = ex.origin_metric_id = best.metric_id
    ex.chain = _best_chain(best.metric_id, target, graph, causes)

    # --- independent signals vote on the root ------------------------------
    anomalous = [k for k in ranked if k.anomalous]
    by_onset = (min(anomalous, key=lambda k: (k.onset, len(graph.ancestors(k.metric_id, cfg.max_depth))))
                if anomalous else None)
    by_dev = max(anomalous, key=lambda k: k.deviation) if anomalous else None
    ex.votes = {
        "attribution": best.metric_id,
        "precedence": by_onset.metric_id if by_onset else None,
        "deviation": by_dev.metric_id if by_dev else None,
    }
    agree = sum(1 for v in ex.votes.values() if v == best.metric_id)
    edges = [graph.edge(a, b) for a, b in zip(ex.chain, ex.chain[1:], strict=False)]
    unsupported = [f"{e.src}->{e.dst}" for e in edges if e and e.validation == Validation.UNSUPPORTED]
    if unsupported:
        ex.notes.append(f"Edges not supported by the data: {', '.join(unsupported)}.")
    if agree == 3 and not unsupported:
        ex.confidence = Confidence.HIGH
    elif agree >= 2:
        ex.confidence = Confidence.MEDIUM
    else:
        ex.confidence = Confidence.LOW
    return ex


def _topo(graph: MetricGraph, nodes: set[str]) -> list[str]:
    import networkx as nx

    g = graph.digraph().subgraph(nodes)
    return list(nx.topological_sort(g))


def _best_chain(root: str, target: str, graph: MetricGraph, causes: dict[str, Cause]) -> list[str]:
    paths = graph.paths(root, target)
    if not paths:
        return [root, target]
    return max(paths, key=lambda p: (sum(causes[n].deviation if n in causes else 0.0 for n in p), -len(p)))
