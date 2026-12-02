"""What: seasonal baseline + MAD robust z + k-of-n debounce + level-shift detection.

Everything runs on a plain numpy array indexed by tick. Past anomalies are
replaced by their baseline in a "clean" copy so they never distort later
baselines or the noise scale.
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
from river import drift

NAN = float("nan")


@dataclass(frozen=True)
class DetectionParams:
    period: int = 24            # ticks per seasonal cycle
    k_periods: int = 4          # same-slot values used for the baseline median
    min_baseline_points: int = 2
    threshold: float = 3.5      # robust z
    min_delta_pct: float = 5.0  # business gate on relative deviation
    k: int = 3                  # k-of-n persistence
    n: int = 5
    scale_window: int = 120     # residual history used for MAD
    scale_every: int = 6        # refresh the scale this often (speed)
    min_scale_history: int = 12
    scale_floor_rel: float = 0.005
    rebaseline_after: int = 72  # consecutive breaches before a shift becomes the new normal
    merge_gap: int = 5

    def with_min_delta(self, pct: float) -> "DetectionParams":
        return replace(self, min_delta_pct=pct)


@dataclass
class SeriesAnalysis:
    values: np.ndarray
    baseline: np.ndarray
    residual: np.ndarray
    z: np.ndarray
    breach: np.ndarray   # |z| > thr and business gate
    flagged: np.ndarray  # k-of-n persistence


@dataclass(frozen=True)
class Anomaly:
    metric_id: str
    onset: int
    start: int
    end: int
    peak_z: float
    direction: int          # +1 up, -1 down
    delta_pct: float
    delta_abs: float
    ongoing: bool
    kind: str               # "spike" | "level_shift"


def _median(xs: list[float]) -> float:
    s = sorted(xs)
    m = len(s)
    return s[m // 2] if m % 2 else 0.5 * (s[m // 2 - 1] + s[m // 2])


def analyze_series(y: np.ndarray, p: DetectionParams) -> SeriesAnalysis:
    n = len(y)
    P = p.period
    clean = [float(v) for v in y]
    base = np.full(n, NAN)
    resid = np.full(n, NAN)
    z = np.zeros(n)
    breach = np.zeros(n, dtype=bool)
    hist: list[float] = []
    scale = NAN
    med = 0.0
    run = 0
    for t in range(n):
        idx = [t - P * j for j in range(1, p.k_periods + 1) if t - P * j >= 0]
        if len(idx) < p.min_baseline_points or np.isnan(y[t]):
            continue
        b = _median([clean[i] for i in idx])
        r = float(y[t]) - b
        base[t], resid[t] = b, r
        if len(hist) < p.min_scale_history:
            hist.append(r)
            continue
        if np.isnan(scale) or t % p.scale_every == 0:
            w = hist[-p.scale_window:]
            med = _median(w)
            mad = _median([abs(v - med) for v in w])
            scale = max(1.4826 * mad, p.scale_floor_rel * max(abs(b), 1.0))
        z[t] = (r - med) / scale
        delta_pct = abs(r) / max(abs(b), 1e-9) * 100.0
        if abs(z[t]) > p.threshold and delta_pct >= p.min_delta_pct:
            breach[t] = True
            run += 1
            if run < p.rebaseline_after:
                clean[t] = b  # keep the anomaly out of future baselines
            else:
                hist.append(r)  # sustained shift: accept it as the new normal
        else:
            run = 0
            hist.append(r)
    flagged = _k_of_n(breach, z, p.k, p.n)
    return SeriesAnalysis(np.asarray(y, float), base, resid, z, breach, flagged)


def _k_of_n(breach: np.ndarray, z: np.ndarray, k: int, n: int) -> np.ndarray:
    out = np.zeros(len(breach), dtype=bool)
    for t in range(len(breach)):
        if not breach[t]:
            continue
        lo = max(0, t - n + 1)
        same = breach[lo:t + 1] & (np.sign(z[lo:t + 1]) == np.sign(z[t]))
        out[t] = int(same.sum()) >= k
    return out


def find_anomalies(metric_id: str, a: SeriesAnalysis, p: DetectionParams, offset: int = 0) -> list[Anomaly]:
    """Group flagged points into events. ``offset`` converts array index to absolute tick."""
    n = len(a.flagged)
    idx = np.flatnonzero(a.flagged)
    if idx.size == 0:
        return []
    runs: list[list[int]] = [[int(idx[0]), int(idx[0])]]
    for i in idx[1:]:
        i = int(i)
        if i - runs[-1][1] <= p.merge_gap and np.sign(a.z[i]) == np.sign(a.z[runs[-1][1]]):
            runs[-1][1] = i
        else:
            runs.append([i, i])
    out: list[Anomaly] = []
    for s, e in runs:
        sign = np.sign(a.z[s])
        lo = max(0, s - p.n + 1)
        onset = next(t for t in range(lo, s + 1) if a.breach[t] and np.sign(a.z[t]) == sign)
        seg = slice(onset, e + 1)
        k = int(np.argmax(np.abs(a.z[seg]))) + onset
        base = a.baseline[k]
        out.append(Anomaly(
            metric_id=metric_id,
            onset=onset + offset, start=s + offset, end=e + offset,
            peak_z=float(a.z[k]), direction=int(sign),
            delta_pct=float(a.residual[k] / max(abs(base), 1e-9) * 100.0),
            delta_abs=float(a.residual[k]),
            ongoing=e >= n - 1 - p.merge_gap,
            kind=classify_event(a, onset, e, p),
        ))
    return out


def classify_event(a: SeriesAnalysis, onset: int, end: int, p: DetectionParams) -> str:
    """Page-Hinkley on z: a sustained mean shift is a level shift, a short burst is a spike."""
    if end - onset + 1 < p.period // 2:
        return "spike"  # too short to be a regime change
    ph = drift.PageHinkley(min_instances=p.period, delta=0.05, threshold=25.0, mode="both")
    start = max(0, onset - 2 * p.period)
    for t in range(start, end + 1):
        ph.update(float(a.z[t]))
        if ph.drift_detected and t >= onset:
            return "level_shift"
    return "spike"


def detect(metric_id: str, y: np.ndarray, p: DetectionParams, offset: int = 0) -> tuple[SeriesAnalysis, list[Anomaly]]:
    a = analyze_series(y, p)
    return a, find_anomalies(metric_id, a, p, offset)
