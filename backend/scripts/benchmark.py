"""Root-cause benchmark on the sample-company simulator: every scripted fault, several seeds, known answers.

For each scenario and fault it injects the fault into a seeded run, runs the same detection, grouping and
explanation the worker runs, and checks whether the explanation names the metric the fault was injected into.
A clean run of each scenario counts false alarms. No database: this measures the analytics core alone.

    uv run python scripts/benchmark.py [--seeds 5] [--clean-hours 300]
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from kairo.analytics.detection import DetectionParams, analyze_series, find_anomalies  # noqa: E402
from kairo.analytics.graph import Edge, Metric, MetricGraph  # noqa: E402
from kairo.analytics.incidents import group_anomalies, pick_target  # noqa: E402
from kairo.analytics.rca import explain  # noqa: E402
from kairo.simulation.domain import ActiveFault, generate, load_scenario, scenario_keys  # noqa: E402

WINDOW, PERIOD, GROUP_WINDOW, SETTLE = 336, 24, 12, 15
START = datetime(2026, 11, 2, tzinfo=UTC)


def graph_for(sc) -> MetricGraph:  # type: ignore[no-untyped-def]
    g = MetricGraph()
    for m in sc.metrics:
        g.add_metric(Metric(m.key, m.name, m.unit_key))
    for parent, child, lag in sc.edges():
        g.add_edge(Edge(parent, child, max(0, lag - 1), lag + 1))
    return g


def analyse(values: dict, end: int, g: MetricGraph):  # type: ignore[no-untyped-def]
    params = DetectionParams(period=PERIOD)
    lo = end - WINDOW + 1
    series, found = {}, []
    for key, y in values.items():
        a = analyze_series(y[lo:end + 1], params)
        series[key] = a
        found += [x for x in find_anomalies(key, a, params) if x.end >= WINDOW - 1 - params.n]
    groups = group_anomalies(found, g, GROUP_WINDOW)
    if not groups:
        return None
    group = max(groups, key=len)
    ex = explain(pick_target(group, g), series, {a.metric_id: a for a in group}, g, WINDOW - 1)
    return ex.root_metric_id or ex.origin_metric_id, ex.confidence.value


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--clean-hours", type=int, default=300)
    args = ap.parse_args()
    total = correct = detected = 0
    started = time.perf_counter()
    print(f"{'scenario':<14}{'fault':<22}{'injected into':<22}{'detected':>9}{'right cause':>13}")
    for key in scenario_keys():
        sc = load_scenario(key)
        g = graph_for(sc)
        for fault in sc.faults:
            hits = right = 0
            for seed in range(1, args.seeds + 1):
                at = 2 * WINDOW
                run = generate(sc, seed, at + SETTLE + 1, START, [ActiveFault(fault, at)])
                result = analyse(run.values, at + SETTLE, g)
                if result:
                    hits += 1
                    right += result[0] == fault.metric
            total += args.seeds
            detected += hits
            correct += right
            print(f"{key:<14}{fault.key:<22}{fault.metric:<22}{hits:>6}/{args.seeds}{right:>10}/{args.seeds}")
        clean = generate(sc, 99, 2 * WINDOW + args.clean_hours, START)
        alarms = sum(1 for end in range(2 * WINDOW, 2 * WINDOW + args.clean_hours, 6)
                     if analyse(clean.values, end, g))
        print(f"{key:<14}{'clean run, checked every 6 h':<44}false alarms: {alarms}")
    print(f"\ndetected {detected}/{total}, right cause {correct}/{total} "
          f"({100 * correct / max(total, 1):.0f}%), {time.perf_counter() - started:.1f}s")


if __name__ == "__main__":
    main()
