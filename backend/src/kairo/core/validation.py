"""Check declared edges against data and suggest missing ones (never auto-added).

Pairwise Granger F-test on deseasonalised residuals (first-differenced), with
Benjamini-Hochberg FDR correction across all tested pairs.
"""
from __future__ import annotations

from dataclasses import dataclass

import networkx as nx
import numpy as np
from scipy import stats

from .graph import MetricGraph
from .types import EdgeStatus, Provenance, Validation


def granger_p(x: np.ndarray, y: np.ndarray, max_lag: int) -> float | None:
    """p-value for 'x helps predict y' using lags 1..max_lag. None if untestable."""
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    dx, dy = np.diff(x), np.diff(y)
    L, n = max_lag, len(dy)
    if n < 6 * (2 * L + 1):
        return None
    Y = dy[L:]
    own = np.column_stack([dy[L - k:n - k] for k in range(1, L + 1)])
    oth = np.column_stack([dx[L - k:n - k] for k in range(1, L + 1)])
    ones = np.ones((len(Y), 1))
    X0, X1 = np.hstack([ones, own]), np.hstack([ones, own, oth])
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
    """Label every declared edge supported / unsupported / untestable (in place) and
    return undeclared significant pairs as suggestions for a human to approve."""
    tests: list[tuple[str, str, int, float | None, bool]] = []
    dg = graph.digraph()
    for a in graph.metrics:
        for b in graph.metrics:
            if a == b:
                continue
            e = graph.edge(a, b)
            if e is not None and e.status == EdgeStatus.APPROVED:
                p = granger_p(residuals[a], residuals[b], max(e.lag_max, 1))
                tests.append((a, b, max(e.lag_max, 1), p, True))
            elif e is None and not nx.has_path(dg, a, b) and not nx.has_path(dg, b, a):  # indirect links are already explained
                p = granger_p(residuals[a], residuals[b], suggest_max_lag)
                tests.append((a, b, suggest_max_lag, p, False))
    valid = [(i, t) for i, t in enumerate(tests) if t[3] is not None]
    flags = dict(zip([i for i, _ in valid], _bh([t[3] for _, t in valid], alpha))) if valid else {}
    out: list[Suggestion] = []
    for i, (a, b, lag, p, declared) in enumerate(tests):
        if declared:
            e = graph.edge(a, b)
            assert e is not None
            e.p_value = p
            e.validation = (Validation.UNTESTABLE if p is None
                            else Validation.SUPPORTED if flags[i] else Validation.UNSUPPORTED)
        elif p is not None and flags.get(i):
            out.append(Suggestion(a, b, lag, p))
    return sorted(out, key=lambda s: s.p_value)


def propose(graph: MetricGraph, suggestions: list[Suggestion], limit: int = 10) -> int:
    """Add suggestions as PROPOSED edges. They have no effect until a human approves them."""
    from .graph import Edge

    added = 0
    for s in suggestions[:limit]:
        if graph.edge(s.src, s.dst) is None:
            graph.add_edge(Edge(s.src, s.dst, 1, s.lag, Provenance.DATA_SUGGESTED, EdgeStatus.PROPOSED,
                                Validation.SUPPORTED, s.p_value))
            added += 1
    return added
