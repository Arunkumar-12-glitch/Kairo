"""Parse an uploaded CSV of metrics into evenly spaced numeric series.

Accepts the shape most warehouses export: one row per time period, a timestamp column, and one
column per metric. Currency symbols, thousands separators and percent signs are stripped. Rows are
sorted by time, duplicate timestamps keep the last value, and gaps become missing readings at the
file's usual spacing, so a missing hour is a gap rather than a silent shift.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field
from datetime import datetime

import numpy as np
import pandas as pd

MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 20_000
MAX_METRICS = 40
MIN_ROWS = 72


class TableError(ValueError):
    pass


@dataclass
class Column:
    name: str
    numeric: bool
    reason: str | None = None          # why a column cannot be used
    mean: float | None = None
    missing_pct: float = 0.0
    sample: list[float] = field(default_factory=list)


@dataclass
class Table:
    timestamp_column: str | None
    start: datetime | None
    step_seconds: int
    period: int                        # readings per seasonal cycle (a day of hours, a week of days)
    rows: int
    columns: list[Column]
    values: dict[str, np.ndarray]      # usable numeric columns only, already regularised

    def describe(self) -> dict:
        return {
            "timestamp_column": self.timestamp_column,
            "start": self.start.isoformat() if self.start else None,
            "step_seconds": self.step_seconds,
            "period": self.period,
            "rows": self.rows,
            "columns": [c.__dict__ for c in self.columns],
        }


def _numeric(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    cleaned = s.astype(str).str.replace(r"[\s$€£₹,%]", "", regex=True).replace({"": None, "nan": None, "None": None})
    return pd.to_numeric(cleaned, errors="coerce")


def _period_for(step: int) -> int:
    hour, day = 3600, 86400
    if step <= 0:
        return 1
    if step < hour:
        return max(1, round(day / step))      # sub-hourly: one day per cycle
    if step < day:
        return max(1, round(day / step))      # hourly-ish: 24 per day
    if step < 7 * day:
        return 7                              # daily: weekly rhythm
    if step < 28 * day:
        return 1                              # weekly: no reliable seasonality in a short file
    return 12                                 # monthly: yearly rhythm


def parse_table(raw: bytes) -> Table:
    if len(raw) > MAX_BYTES:
        raise TableError(f"the file is larger than {MAX_BYTES // (1024 * 1024)} MB")
    head = raw.split(b"\n", 1)[0].decode("utf-8", "replace").strip("\r﻿")
    try:
        dialect = csv.Sniffer().sniff(head, delimiters=",;\t|")
        names = [h.strip() for h in next(csv.reader([head], dialect))]
    except (csv.Error, StopIteration):
        names = [h.strip() for h in head.split(",")]
    if len(set(names)) != len(names):
        raise TableError("two columns have the same name")
    try:
        df = pd.read_csv(io.BytesIO(raw), nrows=MAX_ROWS + 1, sep=None, engine="python", encoding_errors="replace")
    except Exception as e:  # pandas raises many types for malformed input
        raise TableError(f"could not read the file as CSV: {e}") from None
    if len(df) > MAX_ROWS:
        raise TableError(f"the file has more than {MAX_ROWS} rows")
    df.columns = [str(c).strip() for c in df.columns]
    if len(set(df.columns)) != len(df.columns):
        raise TableError("two columns have the same name")

    # Timestamp: the first non-numeric column that reads as dates for at least 90% of rows.
    ts_col = None
    for c in df.columns:
        if pd.api.types.is_numeric_dtype(df[c]):
            continue
        parsed = pd.to_datetime(df[c], errors="coerce", format="mixed")
        if parsed.notna().mean() >= 0.9:
            ts_col, df[c] = c, parsed
            break

    start: datetime | None = None
    step = 3600
    if ts_col:
        df = df.dropna(subset=[ts_col]).sort_values(ts_col).drop_duplicates(ts_col, keep="last")
        diffs = df[ts_col].diff().dropna().dt.total_seconds()
        diffs = diffs[diffs > 0]
        if diffs.empty:
            raise TableError("the timestamp column has only one distinct time")
        step = int(round(float(diffs.median())))
        idx = pd.date_range(df[ts_col].iloc[0], df[ts_col].iloc[-1], freq=pd.Timedelta(seconds=step))
        df = df.set_index(ts_col)
        df = df[~df.index.duplicated()].reindex(idx, method="nearest", tolerance=pd.Timedelta(seconds=step / 2))
        start = idx[0].to_pydatetime()

    cols: list[Column] = []
    values: dict[str, np.ndarray] = {}
    for c in df.columns:
        if c == ts_col:
            continue
        s = _numeric(df[c])
        present = s.notna().mean() if len(s) else 0
        col = Column(c, False, missing_pct=round(100 * (1 - present), 1))
        if present < 0.8:
            col.reason = "not numbers" if present < 0.2 else "more than 20% missing"
        elif float(s.std(skipna=True) or 0) == 0:
            col.reason = "never changes"
        else:
            col.numeric, col.mean = True, round(float(s.mean()), 4)
            col.sample = [round(float(v), 4) for v in s.dropna().head(5)]
            values[c] = s.to_numpy(dtype=float)
        cols.append(col)
    if not values:
        raise TableError("no column of numbers was found")
    if len(values) > MAX_METRICS:
        raise TableError(f"the file has more than {MAX_METRICS} numeric columns")
    rows = len(df)
    period = _period_for(step) if ts_col else 1
    if rows < max(MIN_ROWS, 4 * period + 40):
        raise TableError(f"Kairo needs at least {max(MIN_ROWS, 4 * period + 40)} rows at this spacing to learn "
                         f"what normal looks like; the file has {rows}")
    return Table(ts_col, start, step, period, rows, cols, values)
