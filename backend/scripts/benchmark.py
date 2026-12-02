"""Synthetic root-cause benchmark with known injected causes, decoys and noise.

Compares Kairo (declared graph + noise attribution) against two graph-free baselines on the same
incidents: highest robust deviation (BARO-style flat ranking) and earliest onset.
Run:  uv run python scripts/benchmark.py [--faults 100] [--normal 50] [--seed 1]
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kairo.adapters.duckdb_store import DuckDBStore  # noqa: E402
from kairo.adapters.simulator import Fault, NodeSpec, Simulator  # noqa: E402
from kairo.application.platform import Platform, Settings  # noqa: E402
from kairo.application.template import Scenario  # noqa: E402
from kairo.core.access import OrgTree  # noqa: E402
from kairo.core.graph import Edge, Metric, MetricGraph  # noqa: E402

HISTORY, PERIOD = 336, 24


def random_scenario(rng: np.random.Generator, layers: int = 4, width: int = 3, hard: bool = False) -> tuple[Scenario, list[NodeSpec]]:
    tree = OrgTree()
    tree.add("root", "Company")
    g = MetricGraph()
    nodes: list[NodeSpec] = []
    ids: list[list[str]] = []
    for L in range(layers):
        row = []
        for w in range(width):
            nid = f"m{L}_{w}"
            inter = float(rng.uniform(100, 1000))
            sd = inter * float(rng.uniform(0.02, 0.04))
            season = inter * 0.1 if (L == 0 and rng.random() < 0.5) else 0.0
            nodes.append(NodeSpec(nid, inter, sd, season))
            g.add_metric(Metric(nid, nid, "root", min_delta_pct=2.0))
            row.append(nid)
        ids.append(row)
    spec = {n.id: n for n in nodes}
    for L in range(1, layers):
        for c in ids[L]:
            parents = rng.choice(ids[L - 1], size=int(rng.integers(1, 3)), replace=False)
            for p in parents:
                lag = int(rng.integers(0, 2)) if hard else int(rng.integers(1, 4))  # hard: onsets nearly simultaneous
                gain = rng.uniform(0.8, 2.5) if hard else rng.uniform(0.4, 0.9)    # hard: victims can out-deviate the cause
                coef = float(rng.choice([-1, 1]) * gain * spec[c].intercept / spec[p].intercept)
                g.add_edge(Edge(p, c, lag, lag))
                spec[c].parents.append((p, coef, lag))
    sc = Scenario(tree, [], {}, g, [], nodes, PERIOD, HISTORY, {}, "random")
    return sc, nodes


def run_case(sc: Scenario, nodes: list[NodeSpec], seed: int, fault: Fault | None, horizon_after: int) -> tuple[Platform, float]:
    sim = Simulator(nodes, period=PERIOD, horizon=HISTORY + 200, seed=seed)
    if fault:
        sim.inject(fault)
    pl = Platform(sc, DuckDBStore(), sim, settings=Settings(sla_ticks=10_000))
    pl.bootstrap()
    pl.advance(horizon_after, detect=False)
    t = time.perf_counter()
    pl.detect()
    return pl, time.perf_counter() - t


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--faults", type=int, default=100)
    ap.add_argument("--normal", type=int, default=50)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--hard", action="store_true", help="near-simultaneous onsets and amplifying edges")
    ap.add_argument("--after", type=int, default=15, help="ticks between fault onset and analysis")
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)

    hits = defaultdict(lambda: [0, 0])   # method -> [top1, top3]
    by_conf: dict[str, list[int]] = defaultdict(list)
    detected = unexplained = 0
    times: list[float] = []
    for i in range(a.faults):
        sc, nodes = random_scenario(rng, hard=a.hard)
        # fault on any node that has at least one descendant (so there is a cascade to explain)
        cand = [n.id for n in nodes if sc.graph.children(n.id)]
        node = str(rng.choice(cand))
        shift = float(rng.choice([-1, 1]) * (rng.uniform(12, 30) if a.hard else rng.uniform(6, 20)))
        onset = HISTORY + 5
        pl, dt = run_case(sc, nodes, int(rng.integers(1e9)), Fault(node, shift, onset), 5 + a.after)
        times.append(dt)
        incs = [x for x in pl.incidents.values() if node in x.metric_ids and x.explanation]
        if not incs:
            continue
        detected += 1
        inc = max(incs, key=lambda x: len(x.metric_ids))
        ex = inc.explanation
        ranked = [c.metric_id for c in ex.causes if c.share > 0]
        ok1 = ex.root_metric_id == node
        local = ex.root_metric_id is None and ex.origin_metric_id == node  # "it started at this metric itself"
        ok3 = node in ranked[:3] or ok1
        hits["kairo"][0] += ok1
        hits["kairo"][1] += ok3
        hits["kairo +localised"][0] += ok1 or local
        hits["kairo +localised"][1] += ok3 or local
        by_conf[ex.confidence.value].append(int(ok1))
        if ex.root_metric_id is None:
            unexplained += 1
        an = inc.anomalies
        flat = sorted(an, key=lambda m: -abs(an[m].peak_z))
        early = sorted(an, key=lambda m: (an[m].onset, -abs(an[m].peak_z)))
        for name, order in (("flat-deviation", flat), ("earliest-onset", early)):
            hits[name][0] += order[0] == node
            hits[name][1] += node in order[:3]

    false_alarms = 0
    for i in range(a.normal):
        sc, nodes = random_scenario(rng, hard=a.hard)
        sim = Simulator(nodes, period=PERIOD, horizon=HISTORY + 200, seed=int(rng.integers(1e9)))
        pl = Platform(sc, DuckDBStore(), sim, settings=Settings(sla_ticks=10_000))
        pl.bootstrap()
        for _ in range(6):
            pl.advance(10, detect=False)
            pl.detect()
        false_alarms += len(pl.incidents) > 0

    print(f"\nKairo synthetic RCA benchmark  (seed={a.seed}, {a.faults} faults, {a.normal} normal runs)")
    print(f"  fault detected as an incident:   {detected}/{a.faults}")
    print(f"  {'method':<18}{'top-1':>8}{'top-3':>8}   (of {a.faults} injected faults; undetected counts as a miss)")
    for name in ("kairo", "kairo +localised", "flat-deviation", "earliest-onset"):
        t1, t3 = hits[name]
        print(f"  {name:<18}{t1 / a.faults:>7.0%}{t3 / a.faults:>8.0%}")
    print("  top-1 accuracy by confidence band (detected faults only):")
    for band in ("High", "Medium", "Low"):
        v = by_conf.get(band, [])
        print(f"    {band:<7} n={len(v):<4} " + (f"{sum(v) / len(v):.0%}" if v else "-"))
    print('  (+localised: also counts "not explained upstream, originates at the faulty metric itself" as correct)')
    print(f"  'not explained by modelled upstream' results: {unexplained}")
    print(f"  false alarms: {false_alarms}/{a.normal} normal runs raised an incident")
    print(f"  detect+explain latency: median {np.median(times) * 1000:.0f} ms, p95 {np.percentile(times, 95) * 1000:.0f} ms")


if __name__ == "__main__":
    main()
