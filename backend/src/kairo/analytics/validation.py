"""Check declared links against data and suggest missing ones (never auto-approved).

Conditional Granger F-test on deseasonalised residuals (first-differenced): does x help predict y
beyond y's own past *and* the past of y's already-approved causes? Conditioning on the known causes
stops a shared upstream driver from showing up as a link between two of its effects (orders drive
both revenue and support tickets, so revenue alone "predicts" tickets). Benjamini-Hochberg FDR
correction runs across every tested pair.
"""
from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
import numpy as np
from scipy import stats

from .graph import Edge, MetricGraph
from .types import EdgeStatus, Provenance, Validation


def granger_p(x: np.ndarray, y: np.ndarray, max_lag: int, controls: list[np.ndarray] | None = None) -> float | None:
    """p-value for 'x helps predict y' using lags 1..max_lag, given y's own lags and the lags of
    each control series. None if there is too little clean data to test."""
    controls = controls or []
    ok = ~(np.isnan(x) | np.isnan(y))
    for c in controls:
        ok &= ~np.isnan(c)
    x, y = x[ok], y[ok]
    cs = [c[ok] for c in controls]
    dx, dy = np.diff(x), np.diff(y)
    dcs = [np.diff(c) for c in cs]
    L, n = max_lag, len(dy)
    # Controls get twice the lags: y's own lags carry the controls' older values, and without them
    # a series that echoes a control would look informative just by cancelling that echo.
    LC = 2 * L if dcs else L
    k_full = 1 + 2 * L + LC * len(dcs)
    if n < max(6 * (2 * L + 1), LC + 4 * k_full):
        return None

    def lags(v: np.ndarray, m: int = L) -> np.ndarray:
        return np.column_stack([v[LC - k:n - k] for k in range(1, m + 1)])

    Y = dy[LC:]
    ones = np.ones((len(Y), 1))
    X0 = np.hstack([ones, lags(dy), *[lags(d, LC) for d in dcs]])
    X1 = np.hstack([X0, lags(dx)])
    rss0 = float(np.sum((Y - X0 @ np.linalg.lstsq(X0, Y, rcond=None)[0]) ** 2))
    rss1 = float(np.sum((Y - X1 @ np.linalg.lstsq(X1, Y, rcond=None)[0]) ** 2))
    df2 = len(Y) - X1.shape[1]
    if rss1 <= 0 or df2 <= 0:
        return None
    F = ((rss0 - rss1) / L) / (rss1 / df2)
    return float(stats.f.sf(F, L, df2))


def _bh(pvals: list[float], alpha: float) -> list[bool]:
    m = len(pvals)
    order = np.argsort(pvals)
    passed = [False] * m
    cutoff = -1
    for rank, i in enumerate(order, start=1):
        if pvals[i] <= alpha * rank / m:
            cutoff = rank
    for rank, i in enumerate(order, start=1):
        passed[i] = rank <= cutoff
    return passed


@dataclass(frozen=True)
class Suggestion:
    src: str
    dst: str
    lag: int
    p_value: float


def validate_edges(
    graph: MetricGraph, residuals: dict[str, np.ndarray], alpha: float = 0.01, suggest_max_lag: int = 4
) -> list[Suggestion]:
    """Label every approved link supported / unsupported / untestable (in place) and return
    undeclared significant pairs as suggestions for people to confirm."""
    tests: list[tuple[str, str, int, float | None, bool]] = []
    dg = graph.digraph()
    for a in graph.metrics:
        for b in graph.metrics:
            if a == b:
                continue
            e = graph.edge(a, b)
            known = [residuals[p] for p in graph.parents(b) if p != a]
            if e is not None and e.status == EdgeStatus.APPROVED:
                p = granger_p(residuals[a], residuals[b], max(e.lag_max, 1), known)
                tests.append((a, b, max(e.lag_max, 1), p, True))
            # indirect links are already explained
            elif e is None and not nx.has_path(dg, a, b) and not nx.has_path(dg, b, a):
                p = granger_p(residuals[a], residuals[b], suggest_max_lag, known)
                tests.append((a, b, suggest_max_lag, p, False))
    valid = [(i, t) for i, t in enumerate(tests) if t[3] is not None]
    flags = dict(zip([i for i, _ in valid], _bh([t[3] for _, t in valid], alpha), strict=False)) if valid else {}
    found: dict[tuple[str, str], Suggestion] = {}
    for i, (a, b, lag, p, declared) in enumerate(tests):
        if declared:
            e = graph.edge(a, b)
            assert e is not None
            e.p_value = p
            e.validation = (Validation.UNTESTABLE if p is None
                            else Validation.SUPPORTED if flags[i] else Validation.UNSUPPORTED)
        elif p is not None and flags.get(i):
            found[(a, b)] = Suggestion(a, b, lag, p)
    # Feedback shows up as significance in both directions; keep only the stronger one.
    out = [s for (a, b), s in found.items()
           if (b, a) not in found or s.p_value < found[(b, a)].p_value
           or (s.p_value == found[(b, a)].p_value and a < b)]
    return sorted(out, key=lambda s: s.p_value)


def best_lag(x: np.ndarray, y: np.ndarray, max_lag: int) -> int:
    """The lag (1..max_lag) at which changes in x line up best with later changes in y."""
    ok = ~(np.isnan(x) | np.isnan(y))
    dx, dy = np.diff(x[ok]), np.diff(y[ok])
    best, score = 1, -1.0
    for k in range(1, max_lag + 1):
        if len(dy) - k < 10:
            break
        a, b = dx[:-k], dy[k:]
        if a.std() == 0 or b.std() == 0:
            continue
        c = abs(float(np.corrcoef(a, b)[0, 1]))
        if c > score:
            best, score = k, c
    return best


def discover(
    graph: MetricGraph, residuals: dict[str, np.ndarray], alpha: float = 0.01, max_lag: int = 4, limit: int = 10
) -> list[Suggestion]:
    """Greedy search for links the data supports but the map lacks.

    Each round tests every unlinked pair given the target's known causes (approved, proposed and
    already found this run), keeps the strongest significant one, and repeats. Testing conditionally
    and adding one link at a time removes most indirect links (a->b->c makes a->c redundant) and
    shared-cause links (b<-a->c makes b->c redundant), which an all-pairs test would report."""
    found: list[Suggestion] = []
    live = [e for e in graph.edges if e.status != EdgeStatus.REJECTED]
    known = {(e.src, e.dst) for e in graph.edges}  # any status: a rejected link is never re-suggested
    cache: dict[tuple[str, str], float | None] = {}
    ids = list(graph.metrics)
    while len(found) < limit:
        dg = nx.DiGraph()
        dg.add_nodes_from(ids)
        dg.add_edges_from((e.src, e.dst) for e in live)
        dg.add_edges_from((s.src, s.dst) for s in found)
        parents = {b: [a for a, _ in dg.in_edges(b)] for b in ids}
        cands: list[tuple[str, str, float]] = []
        for a in ids:
            for b in ids:
                if a == b or (a, b) in known or (b, a) in known or nx.has_path(dg, a, b) or nx.has_path(dg, b, a):
                    continue
                if (a, b) not in cache:
                    cache[(a, b)] = granger_p(residuals[a], residuals[b], max_lag, [residuals[p] for p in parents[b]])
                p = cache[(a, b)]
                if p is not None:
                    cands.append((a, b, p))
        if not cands:
            break
        flags = _bh([c[2] for c in cands], alpha)
        passing = {(a, b): p for (a, b, p), ok in zip(cands, flags, strict=False) if ok}
        if not passing:
            break
        # strongest first; with feedback in both directions, the stronger direction wins
        (a, b), p = min(passing.items(), key=lambda kv: (kv[1], kv[0]))
        found.append(Suggestion(a, b, best_lag(residuals[a], residuals[b], max_lag), p))
        for k in [k for k in cache if k[1] == b]:
            del cache[k]  # b gained a known cause: its other candidates must be retested given it
    return found


def propose(graph: MetricGraph, suggestions: list[Suggestion], limit: int = 10) -> list[Edge]:
    """Add suggestions as PROPOSED links. They have no effect until people confirm them. A suggestion
    that would close a loop with the approved links is skipped."""
    added: list[Edge] = []
    for s in suggestions:
        if len(added) >= limit:
            break
        if graph.edge(s.src, s.dst) is not None or graph.edge(s.dst, s.src) is not None:
            continue
        dg = graph.digraph()
        if nx.has_path(dg, s.dst, s.src):
            continue
        lo, hi = max(1, s.lag - 1), s.lag + 1
        e = Edge(s.src, s.dst, lo, hi, Provenance.DATA_SUGGESTED, EdgeStatus.PROPOSED, Validation.SUPPORTED, s.p_value)
        graph.add_edge(e)
        added.append(e)
    return added
