"""What the Overview's band, the department strips and the cause map read."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text

from kairo.access.domain import Permission
from kairo.ingest import service as ingest
from kairo.metrics import series as series_service
from kairo.metrics import service as metrics
from kairo.problems import service as problems
from kairo.simulation import service as simulation

from ..context import Ctx, require
from ..schemas_data import (
    DepartmentOut,
    FeedOut,
    LaneOut,
    MapEdgeOut,
    MapNodeOut,
    MapOut,
    MoneyOut,
    PersonRef,
    ProblemRowOut,
    StripOut,
    SummaryOut,
)

router = APIRouter(tags=["overview"])
STRIP_STEPS = 48


@router.get("/overview/summary", dependencies=[Depends(require(Permission.ORG_VIEW))])
def summary(ctx: Ctx) -> SummaryOut:
    visible = metrics.visible_metrics(ctx.conn, ctx.policy)
    last = ingest.latest(ctx.conn, [m.id for m in visible])
    roles = problems.open_problem_units(ctx.conn)
    rows = problems.list_problems(ctx.conn, ctx.policy, ctx.user_id, status="active", read_only=ctx.read_only) \
        if ctx.policy.can(Permission.PROBLEMS_VIEW) else []
    money = None
    money_metric = max((m for m in visible if m.value_per_unit > 0 and m.id in last),
                       key=lambda m: m.value_per_unit, default=None)
    if money_metric is not None:
        end, _ = last[money_metric.id]
        step = money_metric.granularity_seconds
        n = max(1, 86400 // step)
        data = ingest.window(ctx.conn, [money_metric.id], end, 2 * n, step)[money_metric.id]
        now_sum, prev_sum = float(sum(v for v in data[n:] if v == v)), float(sum(v for v in data[:n] if v == v))
        money = MoneyOut(metric_id=money_metric.id, name=money_metric.name, unit=money_metric.unit,
                         value_24h=round(now_sum, 2),
                         change_pct=round((now_sum / prev_sum - 1) * 100, 1) if prev_sum else None)
    feed = simulation.feed_state(ctx.conn)
    return SummaryOut(
        data_at=max((ts for ts, _ in last.values()), default=None),
        open_count=len(rows), needs_you_count=sum(1 for r in rows if r["needs_you"]),
        metrics_watched=len(last), metrics_normal=sum(1 for m in visible if m.id in last and m.id not in roles),
        top=ProblemRowOut.model_validate(rows[0]) if rows else None, money=money,
        feed=FeedOut.model_validate(feed) if feed else None)


@router.get("/overview/departments", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def departments(ctx: Ctx) -> list[DepartmentOut]:
    """Each visible department with up to four featured metrics drawn against their normal band."""
    visible = metrics.visible_metrics(ctx.conn, ctx.policy)
    roles = problems.open_problem_units(ctx.conn)
    leads = {r.id: r for r in ctx.conn.execute(text("""
        select o.id, u.id as user_id, u.name from org_unit o left join app_user u on u.id = o.lead_user_id
    """))}
    onsets = {r.metric_id: r.onset for r in ctx.conn.execute(text("""
        select pm.metric_id, min(pm.onset) as onset from problem_metric pm join problem p on p.id = pm.problem_id
         where p.status <> 'resolved' group by pm.metric_id
    """))}
    last = ingest.latest(ctx.conn, [m.id for m in visible])
    by_unit: dict[UUID, list] = {}
    for m in visible:
        by_unit.setdefault(m.org_unit_id, []).append(m)
    out = []
    for unit_id, unit in ctx.policy.units.items():
        ms = by_unit.get(unit_id)
        if not ms:
            continue
        featured = sorted(ms, key=lambda m: (not m.featured, m.name))[:4]
        strips = []
        start = None
        step = featured[0].granularity_seconds
        for m in featured:
            if m.id not in last:
                strips.append(StripOut(metric_id=m.id, name=m.name, unit=m.unit, value=None, change_pct=None,
                                       status="no_data", points=[], low=[], high=[], onset_index=None))
                continue
            b = series_service.banded(ctx.conn, m, last[m.id][0], STRIP_STEPS)
            start = start or b.start
            onset = onsets.get(m.id)
            idx = int((onset - b.start).total_seconds()) // b.step if onset else None
            strips.append(StripOut(
                metric_id=m.id, name=m.name, unit=m.unit, value=last[m.id][1],
                change_pct=series_service.change_vs_normal(b), status=roles.get(m.id, "normal"),
                points=b.values, low=b.low, high=b.high,
                onset_index=max(0, idx) if idx is not None and idx < STRIP_STEPS else None))
        unit_roles = {roles.get(m.id) for m in ms}
        lead = leads.get(unit_id)
        out.append(DepartmentOut(
            unit_id=unit_id, name=unit.name,
            lead=PersonRef(id=lead.user_id, name=lead.name) if lead and lead.user_id else None,
            status="cause" if "cause" in unit_roles else "affected" if "affected" in unit_roles else "healthy",
            metrics=strips, start=start, step=step))
    order = {"cause": 0, "affected": 1, "healthy": 2}
    return sorted(out, key=lambda d: (order[d.status], d.name))


@router.get("/map", dependencies=[Depends(require(Permission.METRICS_VIEW))])
def cause_map(ctx: Ctx) -> MapOut:
    allowed = ctx.policy.visible_units(Permission.METRICS_VIEW)
    all_ms = metrics.all_metrics(ctx.conn)
    visible = [m for m in all_ms if m.org_unit_id in allowed]
    ids = {m.id for m in visible}
    last = ingest.latest(ctx.conn, ids)
    roles = problems.open_problem_units(ctx.conn)
    lanes: dict[UUID, LaneOut] = {}
    for m in visible:
        lane = lanes.setdefault(m.org_unit_id, LaneOut(unit_id=m.org_unit_id,
                                                       name=ctx.policy.units[m.org_unit_id].name, nodes=[]))
        lane.nodes.append(MapNodeOut(metric_id=m.id, name=m.name, unit=m.unit,
                                     value=last.get(m.id, (None, None))[1],
                                     status=roles.get(m.id, "normal") if m.id in last else "no_data"))
    edges = [MapEdgeOut(id=e.id, cause=e.src, effect=e.dst, status=e.status, validation=e.validation,
                        lag_min=e.lag_min, lag_max=e.lag_max)
             for e in metrics.all_links(ctx.conn) if e.status != "rejected" and e.src in ids and e.dst in ids]
    hidden_units = {m.org_unit_id for m in all_ms} - allowed
    paths = [[mid for mid in chain if mid in {str(i) for i in ids}] for chain in problems.chains(ctx.conn)]
    return MapOut(lanes=list(lanes.values()), edges=edges, hidden_departments=len(hidden_units),
                  paths=[p for p in paths if len(p) > 1])

