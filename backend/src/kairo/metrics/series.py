"""Series with their normal band, for charts and live strips."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import Connection

from kairo.analytics.detection import DetectionParams, analyze_series
from kairo.ingest import service as ingest

from .domain import Metric, period_for

BAND_Z = 3.0


@dataclass
class Banded:
    start: datetime
    step: int
    values: list[float | None]
    baseline: list[float | None]
    low: list[float | None]
    high: list[float | None]


def _clean(a: np.ndarray) -> list[float | None]:
    return [None if not np.isfinite(v) else round(float(v), 4) for v in a]


def banded(conn: Connection, metric: Metric, end: datetime, steps: int) -> Banded:
    """`steps` buckets ending at `end`, with the seasonal baseline and a band of ±3 robust sigma around it.
    Extra history before the range is loaded so the baseline exists from the first point."""
    step = metric.granularity_seconds
    period = period_for(step)
    lead = period * 5
    data = ingest.window(conn, [metric.id], end, steps + lead, step)[metric.id]
    a = analyze_series(data, DetectionParams(period=period))
    resid = a.residual[np.isfinite(a.residual)]
    if resid.size >= 10:
        med = float(np.median(resid))
        scale = max(1.4826 * float(np.median(np.abs(resid - med))), 1e-9)
    else:
        scale = float("nan")
    base = a.baseline[-steps:]
    return Banded(end - timedelta(seconds=step * (steps - 1)), step, _clean(data[-steps:]), _clean(base),
                  _clean(base - BAND_Z * scale), _clean(base + BAND_Z * scale))


def change_vs_normal(b: Banded) -> float | None:
    """The latest value against its baseline, in percent."""
    for v, base in zip(reversed(b.values), reversed(b.baseline), strict=False):
        if v is not None and base:
            return round((v - base) / abs(base) * 100, 1)
    return None
