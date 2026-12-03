"""Metrics and the cause-and-effect map: rules only."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from typing import Literal
from uuid import UUID

KEY_RE = re.compile(r"^[a-z][a-z0-9_:]{0,62}$")
GRANULARITIES = (60, 300, 900, 3600, 86400)
Direction = Literal["up_good", "down_good", "neutral"]
LinkStatus = Literal["proposed", "approved", "rejected"]


@dataclass(frozen=True)
class Metric:
    id: UUID
    key: str
    name: str
    description: str
    unit: str
    org_unit_id: UUID
    kind: str
    direction: str
    aggregation: str
    value_per_unit: float
    granularity_seconds: int
    min_delta_pct: float
    featured: bool
    archived: bool


@dataclass(frozen=True)
class LinkSide:
    org_unit_id: UUID
    confirmed_by: UUID | None
    confirmed_at: datetime | None


@dataclass(frozen=True)
class Link:
    id: UUID
    src: UUID
    dst: UUID
    lag_min: int
    lag_max: int
    status: str
    provenance: str
    validation: str
    p_value: float | None
    decided_by: UUID | None
    created_at: datetime
    sides: tuple[LinkSide, ...]


def suggest_key(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    key = re.sub(r"[^a-z0-9]+", "_", ascii_name.lower()).strip("_")[:60] or "metric"
    return key if key[0].isalpha() else f"m_{key}"[:62]


def key_problem(key: str) -> str | None:
    if not KEY_RE.match(key):
        return "Use lowercase letters, numbers and underscores, starting with a letter (up to 63 characters)."
    if key.startswith("model:"):
        return "Keys starting with model: are reserved for models."
    return None


def period_for(granularity_seconds: int) -> int:
    """Buckets per seasonal cycle: a day for intraday data, a week for daily data."""
    return 7 if granularity_seconds >= 86400 else max(2, 86400 // granularity_seconds)


def sides_of(src_unit: UUID, dst_unit: UUID) -> list[UUID]:
    return [src_unit] if src_unit == dst_unit else [src_unit, dst_unit]


def all_confirmed(sides: tuple[LinkSide, ...] | list[LinkSide]) -> bool:
    return bool(sides) and all(s.confirmed_by is not None for s in sides)
