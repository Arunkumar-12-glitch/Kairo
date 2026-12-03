"""The business causal simulator (ADR-006). Pure: scenario in, numpy series out.

A scenario declares departments, metrics and how each metric is made: a root series (level, daily and weekly
shape, trend, noise), a linear child (`base + Σ coef · (parent(t − lag) − parent level)` plus its own noise), or an
exact identity (`a × b × scale`). Faults are added to a metric's own term, so they travel through the edges the
way a real upstream cause would; data-quality faults change only what is observed.

Generation is deterministic from (scenario, seed): each metric draws its noise from its own stream, and the first
n draws of a stream do not depend on how many are drawn, so extending a series never changes its past.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from typing import Any

import numpy as np
import yaml

SCENARIO_DIR = Path(__file__).parent / "scenarios"

# Shapes calibrated by eye from hourly order counts of an online retailer (UCI Online Retail II, CC BY 4.0):
# quiet before dawn, a lunchtime shoulder, an evening peak; weekdays above weekends.
_DAILY = np.array([-0.85, -0.95, -1.0, -1.0, -0.95, -0.85, -0.6, -0.3, 0.0, 0.2, 0.3, 0.4,
                   0.45, 0.4, 0.35, 0.35, 0.4, 0.5, 0.7, 0.9, 1.0, 0.85, 0.4, -0.3])
DAILY = (_DAILY - _DAILY.mean()) / np.abs(_DAILY - _DAILY.mean()).max()
_WEEKLY = np.array([0.05, 0.08, 0.06, 0.02, -0.05, -0.12, -0.04])       # Monday first
WEEKLY = (_WEEKLY - _WEEKLY.mean()) / np.abs(_WEEKLY - _WEEKLY.mean()).max()

FAULT_KINDS = ("level_shift", "drift", "spike", "variance", "broken_edge", "missing", "unit_change",
               "tracking_outage")
OBSERVATION_FAULTS = frozenset({"missing", "unit_change", "tracking_outage"})


@dataclass(frozen=True)
class Term:
    source: str
    coef: float
    lag: int


@dataclass(frozen=True)
class MetricSpec:
    key: str
    name: str
    unit: str
    unit_key: str
    direction: str
    kind: str                       # root | linear | product
    level: float                    # the series' normal level, used for relative fault sizes and as parent baseline
    noise: float = 0.0              # relative noise sd
    daily: float = 0.0
    weekly: float = 0.0
    trend: float = 0.0              # relative change per day
    terms: tuple[Term, ...] = ()
    of: tuple[str, ...] = ()
    scale: float = 1.0
    floor: float | None = 0.0
    cap: float | None = None
    money: bool = False
    featured: bool = False

    @property
    def parents(self) -> list[tuple[str, int]]:
        if self.kind == "product":
            return [(p, 0) for p in self.of]
        return [(t.source, t.lag) for t in self.terms]


@dataclass(frozen=True)
class FaultSpec:
    key: str
    label: str
    metric: str
    kind: str
    size: float = 0.0
    duration: int | None = None
    factor: float | None = None
    source: str | None = None       # broken_edge: the parent whose effect weakens
    action: str = ""


@dataclass(frozen=True)
class UnitSpec:
    key: str
    name: str
    lead_name: str
    lead_title: str


@dataclass(frozen=True)
class PersonSpec:
    name: str
    title: str
    unit: str
    role: str


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    sector: str
    description: str
    granularity_seconds: int
    history_days: int
    units: tuple[UnitSpec, ...]
    people: tuple[PersonSpec, ...]
    metrics: tuple[MetricSpec, ...]
    faults: tuple[FaultSpec, ...]

    @property
    def metric(self) -> dict[str, MetricSpec]:
        return {m.key: m for m in self.metrics}

    @property
    def fault(self) -> dict[str, FaultSpec]:
        return {f.key: f for f in self.faults}

    @property
    def history_steps(self) -> int:
        return self.history_days * 86400 // self.granularity_seconds

    def edges(self) -> list[tuple[str, str, int]]:
        """(parent, child, true lag) for every causal edge, identities included."""
        return [(p, m.key, lag) for m in self.metrics for p, lag in m.parents]

    def order(self) -> list[str]:
        done: list[str] = []
        pending = {m.key: m for m in self.metrics}
        while pending:
            ready = [k for k, m in pending.items() if all(p in done for p, _ in m.parents)]
            if not ready:
                raise ValueError(f"scenario {self.key} has a cycle among {sorted(pending)}")
            done.extend(ready)
            for k in ready:
                del pending[k]
        return done


@dataclass(frozen=True)
class ActiveFault:
    """A fault placed on the series index axis. `end` is exclusive; None means still running."""
    spec: FaultSpec
    start: int
    end: int | None = None


@dataclass
class Generated:
    values: dict[str, np.ndarray] = field(default_factory=dict)   # NaN where nothing was observed


def _metric(raw: dict[str, Any], levels: dict[str, float]) -> MetricSpec:
    common = dict(key=raw["key"], name=raw["name"], unit=str(raw.get("unit", "")), unit_key=raw["unit_key"],
                  direction=raw.get("direction", "neutral"), money=bool(raw.get("money", False)),
                  featured=bool(raw.get("featured", False)))
    if "root" in raw:
        r = raw["root"]
        return MetricSpec(**common, kind="root", level=float(r["level"]), noise=float(r.get("noise", 0)),
                          daily=float(r.get("daily", 0)), weekly=float(r.get("weekly", 0)),
                          trend=float(r.get("trend", 0)), floor=r.get("floor", 0.0), cap=r.get("cap"))
    if "linear" in raw:
        r = raw["linear"]
        terms = tuple(Term(t["from"], float(t["coef"]), int(t.get("lag", 0))) for t in r.get("terms", []))
        return MetricSpec(**common, kind="linear", level=float(r["base"]), noise=float(r.get("noise", 0)),
                          daily=float(r.get("daily", 0)), weekly=float(r.get("weekly", 0)), terms=terms,
                          floor=r.get("floor", 0.0), cap=r.get("cap"))
    if "product" in raw:
        r = raw["product"]
        of = tuple(r["of"])
        scale = float(r.get("scale", 1.0))
        level = scale * float(np.prod([levels[p] for p in of]))
        return MetricSpec(**common, kind="product", level=level, of=of, scale=scale)
    raise ValueError(f"metric {raw['key']} needs root, linear or product")


def parse_scenario(doc: dict[str, Any]) -> Scenario:
    raw_metrics = {m["key"]: m for m in doc["metrics"]}
    levels: dict[str, float] = {}
    specs: dict[str, MetricSpec] = {}

    def build(key: str, stack: tuple[str, ...] = ()) -> MetricSpec:
        if key in specs:
            return specs[key]
        if key in stack:
            raise ValueError(f"cycle through {key}")
        raw = raw_metrics[key]
        deps = raw.get("product", {}).get("of", []) or [t["from"] for t in raw.get("linear", {}).get("terms", [])]
        for d in deps:
            if d not in raw_metrics:
                raise ValueError(f"metric {key} refers to unknown metric {d}")
            build(d, (*stack, key))
        specs[key] = _metric(raw, levels)
        levels[key] = specs[key].level
        return specs[key]

    for k in raw_metrics:
        build(k)
    units = tuple(UnitSpec(u["key"], u["name"], u["lead"]["name"], u["lead"].get("title", ""))
                  for u in doc["units"])
    unit_keys = {u.key for u in units}
    for m in specs.values():
        if m.unit_key not in unit_keys:
            raise ValueError(f"metric {m.key} belongs to unknown department {m.unit_key}")
    faults = tuple(FaultSpec(f["key"], f["label"], f["metric"], f["kind"], float(f.get("size", 0)),
                             f.get("duration"), f.get("factor"), f.get("from"), f.get("action", ""))
                   for f in doc.get("faults", []))
    for f in faults:
        if f.metric not in specs or f.kind not in FAULT_KINDS:
            raise ValueError(f"fault {f.key} is invalid")
    return Scenario(
        key=doc["key"], name=doc["name"], sector=doc.get("sector", ""), description=doc.get("description", ""),
        granularity_seconds=int(doc.get("granularity_seconds", 3600)), history_days=int(doc.get("history_days", 28)),
        units=units,
        people=tuple(PersonSpec(p["name"], p.get("title", ""), p["unit"], p.get("role", "viewer"))
                     for p in doc.get("people", [])),
        metrics=tuple(specs[m["key"]] for m in doc["metrics"]),
        faults=faults,
    )


@cache
def load_scenario(key: str) -> Scenario:
    path = SCENARIO_DIR / f"{key}.yaml"
    if not path.is_file() or not key.isidentifier():
        raise KeyError(key)
    return parse_scenario(yaml.safe_load(path.read_text(encoding="utf-8")))


def scenario_keys() -> list[str]:
    return sorted(p.stem for p in SCENARIO_DIR.glob("*.yaml"))


def _calendar(start: datetime, n: int, step: int) -> tuple[np.ndarray, np.ndarray]:
    seconds = np.arange(n, dtype=np.int64) * step
    base = start.hour * 3600 + start.minute * 60
    hour = ((base + seconds) // 3600) % 24
    dow = (start.weekday() + (base + seconds) // 86400) % 7
    return hour, dow


def _window(n: int, f: ActiveFault, default_duration: int | None = None) -> slice:
    duration = f.spec.duration if f.spec.duration is not None else default_duration
    end = n if f.end is None else min(f.end, n)
    if duration is not None:
        end = min(end, f.start + int(duration))
    return slice(max(0, f.start), max(0, end))


def generate(sc: Scenario, seed: int, n: int, start: datetime, faults: list[ActiveFault] = ()) -> Generated:
    """Series of length n on the index axis i → start + i·granularity."""
    step = sc.granularity_seconds
    hour, dow = _calendar(start, n, step)
    daily_shape = DAILY[hour] if step < 86400 else np.zeros(n)
    weekly_shape = WEEKLY[dow]
    days = np.arange(n) * step / 86400
    out: dict[str, np.ndarray] = {}
    index = {m.key: i for i, m in enumerate(sc.metrics)}
    by_metric: dict[str, list[ActiveFault]] = {}
    for f in faults:
        by_metric.setdefault(f.spec.metric, []).append(f)

    for key in sc.order():
        m = sc.metric[key]
        eps = np.random.default_rng([seed, index[key]]).standard_normal(n)
        season = 1 + m.daily * daily_shape + m.weekly * weekly_shape
        own_delta = np.zeros(n)               # faults scale with the seasonal level: a 50% cut is 50% at every hour
        rel = np.zeros(n)                       # relative own change, for identities
        coef_factor: dict[str, np.ndarray] = {}
        for f in by_metric.get(key, []):
            k = f.spec.kind
            if k == "level_shift":
                w = _window(n, f)
                own_delta[w] += f.spec.size * m.level * season[w]
                rel[w] += f.spec.size
            elif k == "drift":
                w = _window(n, f, 24)
                steps = np.arange(w.stop - w.start) + 1
                own_delta[w] += f.spec.size * m.level * season[w] * steps
                rel[w] += f.spec.size * steps
                if w.stop < n and (f.end is None or f.end > w.stop):     # the drift holds its final level
                    hold = slice(w.stop, n if f.end is None else min(f.end, n))
                    own_delta[hold] += f.spec.size * m.level * season[hold] * len(steps)
                    rel[hold] += f.spec.size * len(steps)
            elif k == "spike":
                w = _window(n, f, 3)
                own_delta[w] += f.spec.size * m.level * season[w]
                rel[w] += f.spec.size
            elif k == "variance":
                w = _window(n, f)
                eps[w] *= f.spec.factor or 3.0
            elif k == "broken_edge" and f.spec.source:
                w = _window(n, f)
                arr = coef_factor.setdefault(f.spec.source, np.ones(n))
                arr[w] *= f.spec.factor if f.spec.factor is not None else 0.0

        if m.kind == "root":
            x = m.level * (1 + m.trend * days) * season + m.level * m.noise * eps + own_delta
        elif m.kind == "linear":
            x = m.level * season + m.level * m.noise * eps + own_delta
            for t in m.terms:
                parent = out[t.source]
                base = sc.metric[t.source].level
                shifted = np.full(n, base)
                if t.lag < n:
                    shifted[t.lag:] = parent[: n - t.lag] if t.lag else parent
                shifted = np.where(np.isnan(shifted), base, shifted)
                factor = coef_factor.get(t.source, 1.0)
                x = x + t.coef * factor * (shifted - base)
        else:
            x = np.full(n, m.scale)
            for p in m.of:
                x = x * out[p]
            x = x * (1 + rel)
        if m.floor is not None:
            x = np.maximum(x, float(m.floor))
        if m.cap is not None:
            x = np.minimum(x, float(m.cap))
        out[key] = x

    observed: dict[str, np.ndarray] = {}
    for key, x in out.items():
        y = x.copy()
        for f in by_metric.get(key, []):
            k = f.spec.kind
            if k not in OBSERVATION_FAULTS:
                continue
            w = _window(n, f, 24 if k != "unit_change" else None)
            if k == "missing":
                y[w] = np.nan
            elif k == "unit_change":
                y[w] *= f.spec.factor or 100.0
            elif k == "tracking_outage":
                y[w] *= 0.04
        observed[key] = y
    return Generated(observed)


def round_value(unit: str, v: float) -> float:
    """Readings are stored at the precision a real system would report."""
    if unit in ("%", "h", "ms") or abs(v) < 100:
        return round(v, 3)
    return round(v, 1)


def index_of(sim_start: datetime, ts: datetime, step: int) -> int:
    return int((ts - sim_start) / timedelta(seconds=step))
