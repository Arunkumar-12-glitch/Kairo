"""Metrics, series and the cause-and-effect map's links."""
from __future__ import annotations

from datetime import datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from kairo.access.domain import Permission
from kairo.ingest import service as ingest
from kairo.metrics import series as series_service
from kairo.metrics import service as metrics
from kairo.metrics.domain import Metric
from kairo.problems import service as problems
from kairo.shared.errors import Invalid

from ..context import Ctx, RequestContext, require
from ..schemas_data import (
    CountOut,
    LinkIn,
    LinkOut,
    MetricIn,
    MetricOut,
    MetricPatch,
    PointOut,
    ProblemRowOut,
    SeriesOut,
)

router = APIRouter(tags=["data"])


def metric_out(ctx: RequestContext, m: Metric, last: dict, roles: dict) -> MetricOut:
    ts, value = last.get(m.id, (None, None))
    return MetricOut(
        id=m.id, key=m.key, name=m.name, description=m.description, unit=m.unit, org_unit_id=m.org_unit_id,
        unit_name=ctx.policy.units[m.org_unit_id].name, kind=m.kind, direction=m.direction,
        aggregation=m.aggregation, value_per_unit=m.value_per_unit, granularity_seconds=m.granularity_seconds,
        min_delta_pct=m.min_delta_pct, featured=m.featured, archived=m.archived, last_value=value, last_at=ts,
        status=roles.get(m.id, "normal") if ts else "no_data")


@router.get("/metrics", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def list_metrics(ctx: Ctx, archived: bool = False) -> list[MetricOut]:
    ms = metrics.visible_metrics(ctx.conn, ctx.policy, include_archived=archived)
    last = ingest.latest(ctx.conn, [m.id for m in ms])
    roles = problems.open_problem_units(ctx.conn)
    return [metric_out(ctx, m, last, roles) for m in ms]


@router.post("/metrics", status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(require(Permission.METRICS_MANAGE))])
def create_metric(body: MetricIn, ctx: Ctx) -> MetricOut:
    ctx.ensure_can_change()
    m = metrics.create_metric(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, metrics.MetricFields(**body.model_dump()))
    return metric_out(ctx, m, {}, {})


@router.get("/metrics/{metric_id}", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def get_metric(metric_id: UUID, ctx: Ctx) -> MetricOut:
    m = metrics.get_metric(ctx.conn, ctx.policy, metric_id)
    return metric_out(ctx, m, ingest.latest(ctx.conn, [m.id]), problems.open_problem_units(ctx.conn))


@router.patch("/metrics/{metric_id}", dependencies=[Depends(require(Permission.METRICS_MANAGE))])
def update_metric(metric_id: UUID, body: MetricPatch, ctx: Ctx) -> MetricOut:
    ctx.ensure_can_change()
    m = metrics.update_metric(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, metric_id,
                              body.model_dump(exclude_unset=True))
    return metric_out(ctx, m, ingest.latest(ctx.conn, [m.id]), problems.open_problem_units(ctx.conn))


@router.get("/metrics/{metric_id}/series", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def metric_series(metric_id: UUID, ctx: Ctx, to: datetime | None = None,
                  steps: int = Query(default=168, ge=2, le=2000)) -> SeriesOut:
    m = metrics.get_metric(ctx.conn, ctx.policy, metric_id)
    end = to or (ingest.latest(ctx.conn, [m.id]).get(m.id, (None, None))[0])
    if end is None:
        return SeriesOut(metric_id=m.id, step=m.granularity_seconds, points=[])
    end = ingest.align(end, m.granularity_seconds)
    b = series_service.banded(ctx.conn, m, end, steps)
    pts = [PointOut(ts=b.start + timedelta(seconds=b.step * i), value=v, baseline=b.baseline[i], low=b.low[i],
                    high=b.high[i]) for i, v in enumerate(b.values)]
    return SeriesOut(metric_id=m.id, step=b.step, points=pts)


@router.get("/metrics/{metric_id}/problems", dependencies=[Depends(require(Permission.PROBLEMS_VIEW))])
def metric_problems(metric_id: UUID, ctx: Ctx) -> list[ProblemRowOut]:
    metrics.get_metric(ctx.conn, ctx.policy, metric_id)
    rows = problems.list_problems(ctx.conn, ctx.policy, ctx.user_id, read_only=ctx.read_only)
    expl = {r["id"]: r for r in rows}
    out = []
    for pid, r in expl.items():
        ex = problems.explanation_for(ctx.conn, ctx.policy, pid)
        if str(metric_id) in {c["metric"] for c in ex.get("causes", [])} | {ex["target"]} | set(ex.get("chain", [])):
            out.append(ProblemRowOut.model_validate(r))
    return out


@router.get("/links", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def list_links(ctx: Ctx) -> list[LinkOut]:
    return [LinkOut.model_validate(v) for v in metrics.link_views(ctx.conn, ctx.policy, read_only=ctx.read_only)]


@router.post("/links", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require(Permission.LINKS_DECIDE))])
def declare_link(body: LinkIn, ctx: Ctx) -> LinkOut:
    ctx.ensure_can_change()
    if body.lag_min > body.lag_max:
        raise Invalid("The shortest lag can't exceed the longest.")
    link_id = metrics.declare_link(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, src_id=body.cause_metric_id,
                                   dst_id=body.effect_metric_id, lag_min=body.lag_min, lag_max=body.lag_max)
    return _link(ctx, link_id)


def _link(ctx: RequestContext, link_id: UUID) -> LinkOut:
    view = next(v for v in metrics.link_views(ctx.conn, ctx.policy, read_only=ctx.read_only) if v["id"] == link_id)
    return LinkOut.model_validate(view)


@router.post("/links/{link_id}/confirm", dependencies=[Depends(require(Permission.LINKS_DECIDE))])
def confirm_link(link_id: UUID, ctx: Ctx) -> LinkOut:
    ctx.ensure_can_change()
    metrics.confirm_link(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, link_id)
    return _link(ctx, link_id)


@router.post("/links/{link_id}/reject", dependencies=[Depends(require(Permission.LINKS_DECIDE))])
def reject_link(link_id: UUID, ctx: Ctx) -> LinkOut:
    ctx.ensure_can_change()
    metrics.reject_link(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, link_id)
    return _link(ctx, link_id)


@router.post("/links/suggest", dependencies=[Depends(require(Permission.METRICS_MANAGE))])
def suggest_links(ctx: Ctx) -> CountOut:
    ctx.ensure_can_change()
    return CountOut(count=metrics.suggest_links(ctx.conn, ctx.tenant_id, ctx.actor))
