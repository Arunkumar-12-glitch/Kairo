"""API models for data, analysis, problems and the sandbox."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Out(BaseModel):
    model_config = ConfigDict(extra="ignore", from_attributes=True)


Direction = Literal["up_good", "down_good", "neutral"]
MetricStatus = Literal["normal", "cause", "affected", "no_data"]


class MetricOut(Out):
    id: UUID
    key: str
    name: str
    description: str
    unit: str
    org_unit_id: UUID
    unit_name: str
    kind: Literal["source", "model"]
    direction: Direction
    aggregation: Literal["sum", "mean", "last"]
    value_per_unit: float
    granularity_seconds: int
    min_delta_pct: float
    featured: bool
    archived: bool
    last_value: float | None = None
    last_at: datetime | None = None
    status: MetricStatus = "no_data"


class MetricIn(In):
    name: str = Field(min_length=1, max_length=80)
    org_unit_id: UUID
    key: str | None = Field(default=None, max_length=63)
    unit: str = Field(default="", max_length=20)
    description: str = Field(default="", max_length=500)
    direction: Direction = "neutral"
    aggregation: Literal["sum", "mean", "last"] = "sum"
    value_per_unit: float = Field(default=0, ge=0)
    granularity_seconds: Literal[60, 300, 900, 3600, 86400] = 3600
    min_delta_pct: float = Field(default=5, ge=0, le=100)
    featured: bool = False


class MetricPatch(In):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = Field(default=None, max_length=500)
    unit: str | None = Field(default=None, max_length=20)
    direction: Direction | None = None
    value_per_unit: float | None = Field(default=None, ge=0)
    min_delta_pct: float | None = Field(default=None, ge=0, le=100)
    featured: bool | None = None
    org_unit_id: UUID | None = None
    archived: bool | None = None


class PointOut(Out):
    ts: datetime
    value: float | None
    baseline: float | None
    low: float | None
    high: float | None


class SeriesOut(Out):
    metric_id: UUID
    step: int
    points: list[PointOut]


class LinkEndOut(Out):
    id: UUID | None
    name: str
    visible: bool
    unit_id: UUID
    unit_name: str
    unit: str


class LinkSideOut(Out):
    unit_id: UUID
    unit_name: str
    confirmed_by: str | None
    confirmed_at: datetime | None
    yours: bool


class LinkOut(Out):
    id: UUID
    cause: LinkEndOut
    effect: LinkEndOut
    lag_min: int
    lag_max: int
    status: Literal["proposed", "approved", "rejected"]
    provenance: Literal["declared", "data_suggested"]
    validation: Literal["supported", "unsupported", "untestable", "unvalidated"]
    p_value: float | None
    sides: list[LinkSideOut]
    created_at: datetime
    decided_by: str | None
    can_confirm: bool
    can_reject: bool


class LinkIn(In):
    cause_metric_id: UUID
    effect_metric_id: UUID
    lag_min: int = Field(default=0, ge=0, le=168)
    lag_max: int = Field(default=1, ge=0, le=168)


class CountOut(Out):
    count: int


class TraceStepOut(Out):
    id: str
    role: Literal["cause", "affected", "noticed", "hidden"]
    metric: str
    metric_id: str | None
    department: str
    unit_id: str
    change: str | None
    when: str | None


class CauseOut(Out):
    name: str | None
    unit_name: str
    visible: bool
    metric_id: str | None


class OwnerOut(Out):
    user_id: UUID | None
    name: str | None
    unit_name: str | None


class ProblemRowOut(Out):
    id: UUID
    number: int
    status: Literal["open", "acknowledged", "actioned", "resolved"]
    title: str
    opened_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    confidence: Literal["High", "Medium", "Low"] | None
    cause: CauseOut | None
    cost: float
    due_at: datetime | None
    owner: OwnerOut | None
    sandbox: bool
    can_act: bool
    needs_you: bool
    unit_ids: list[str]
    trace: list[TraceStepOut]


class ContributionOut(Out):
    name: str
    share_pct: int


class ProblemMetricOut(Out):
    id: str
    name: str
    unit: str
    unit_name: str
    onset: datetime
    delta_pct: float
    z: float
    kind: str
    role: Literal["cause", "affected", "noticed"]


class ActionOut(Out):
    text: str
    metric: str | None = None


class OutsideOut(Out):
    unit_name: str
    lead_name: str | None


class TimelineOut(Out):
    at: datetime
    data_at: datetime | None
    kind: str
    actor: str | None
    detail: str | None


class ProblemOut(ProblemRowOut):
    narrative: str
    narrative_source: str
    confidence_reason: str
    contributions: list[ContributionOut]
    unexplained_pct: int
    metrics: list[ProblemMetricOut]
    hidden_metrics: int
    target_metric_id: str | None
    root_metric_id: str | None
    action: ActionOut | None
    next_action: Literal["acknowledge", "approve", "resolve"] | None
    escalation_level: int
    granularity_seconds: int
    outside_scope: OutsideOut | None
    timeline: list[TimelineOut]


class ApproveIn(In):
    note: str = Field(default="", max_length=500)


class FeedbackIn(In):
    verdict: Literal["correct", "wrong", "partial"]
    note: str = Field(default="", max_length=500)


class PersonRef(Out):
    id: UUID
    name: str


class CompareOut(Out):
    user: PersonRef
    visible: bool
    problem: ProblemOut | None
    can_act: bool


class FeedOut(Out):
    scenario: str
    scenario_name: str
    sector: str
    status: Literal["running", "paused"]
    speed: float
    sim_now: datetime
    step_seconds: int
    speeds: list[float]


class MoneyOut(Out):
    metric_id: UUID
    name: str
    unit: str
    value_24h: float
    change_pct: float | None


class SummaryOut(Out):
    data_at: datetime | None
    open_count: int
    needs_you_count: int
    metrics_watched: int
    metrics_normal: int
    top: ProblemRowOut | None
    money: MoneyOut | None
    feed: FeedOut | None


class StripOut(Out):
    metric_id: UUID
    name: str
    unit: str
    value: float | None
    change_pct: float | None
    status: MetricStatus
    points: list[float | None]
    low: list[float | None]
    high: list[float | None]
    onset_index: int | None


class DepartmentOut(Out):
    unit_id: UUID
    name: str
    lead: PersonRef | None
    status: Literal["cause", "affected", "healthy"]
    metrics: list[StripOut]
    start: datetime | None
    step: int


class MapNodeOut(Out):
    metric_id: UUID
    name: str
    unit: str
    value: float | None
    status: MetricStatus


class LaneOut(Out):
    unit_id: UUID
    name: str
    nodes: list[MapNodeOut]


class MapEdgeOut(Out):
    id: UUID
    cause: UUID
    effect: UUID
    status: Literal["proposed", "approved"]
    validation: str
    lag_min: int
    lag_max: int


class MapOut(Out):
    lanes: list[LaneOut]
    edges: list[MapEdgeOut]
    hidden_departments: int
    paths: list[list[str]]


class FaultOut(Out):
    key: str
    label: str
    kind: str
    metric: str
    department: str | None
    running_id: UUID | None
    ends_at: datetime | None


class GroundTruthOut(Out):
    id: UUID
    fault: str
    label: str
    metric: str | None
    started_at: datetime
    ended_at: datetime | None
    detected: bool
    detected_after_steps: int | None
    root_correct: bool | None
    confidence: str | None
    problem_id: UUID | None
    problem_number: int | None


class SandboxOut(Out):
    feed: FeedOut
    description: str
    faults: list[FaultOut]
    ground_truth: list[GroundTruthOut]


class FeedPatch(In):
    status: Literal["running", "paused"] | None = None
    speed: float | None = None


class JumpIn(In):
    hours: int = Field(ge=1, le=168)


class FaultIn(In):
    fault: str = Field(max_length=60)
