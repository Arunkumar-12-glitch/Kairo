"""Metric registry and the cause-and-effect map, with two-sided link confirmation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.access.domain import Permission, Policy
from kairo.analytics.detection import DetectionParams, analyze_series
from kairo.analytics.graph import Edge, MetricGraph
from kairo.analytics.graph import Metric as GraphMetric
from kairo.analytics.types import EdgeStatus, Provenance, Validation
from kairo.analytics.validation import discover, validate_edges
from kairo.audit import service as audit
from kairo.ingest import service as ingest
from kairo.shared.actor import Actor
from kairo.shared.errors import Conflict, Forbidden, Invalid, NotFound
from kairo.shared.events import emit

from .domain import GRANULARITIES, Link, LinkSide, Metric, all_confirmed, key_problem, period_for, sides_of

PROPOSE_LIMIT = 12          # suggested links kept open for review at once
SUGGEST_WINDOW = 24 * 21    # buckets of history used to test links


def _metric(r: Any) -> Metric:
    return Metric(r.id, r.key, r.name, r.description, r.unit, r.org_unit_id, r.kind, r.direction, r.aggregation,
                  r.value_per_unit, r.granularity_seconds, r.min_delta_pct, r.featured, r.archived_at is not None)


def all_metrics(conn: Connection, *, include_archived: bool = False) -> list[Metric]:
    rows = conn.execute(text(f"""
        select * from metric {'' if include_archived else 'where archived_at is null'} order by name
    """))
    return [_metric(r) for r in rows]


def visible_metrics(conn: Connection, policy: Policy, *, include_archived: bool = False) -> list[Metric]:
    units = policy.visible_units(Permission.METRICS_VIEW)
    return [m for m in all_metrics(conn, include_archived=include_archived) if m.org_unit_id in units]


def get_metric(conn: Connection, policy: Policy, metric_id: UUID) -> Metric:
    r = conn.execute(text("select * from metric where id = :id"), {"id": metric_id}).first()
    if r is None or not policy.can(Permission.METRICS_VIEW, r.org_unit_id):
        raise NotFound("That metric does not exist.")
    return _metric(r)


def metric_by_key(conn: Connection, key: str) -> Metric | None:
    r = conn.execute(text("select * from metric where key = :k"), {"k": key}).first()
    return _metric(r) if r else None


@dataclass(frozen=True)
class MetricFields:
    name: str
    org_unit_id: UUID
    key: str | None = None
    unit: str = ""
    description: str = ""
    direction: str = "neutral"
    aggregation: str = "sum"
    value_per_unit: float = 0.0
    granularity_seconds: int = 3600
    min_delta_pct: float = 5.0
    featured: bool = False
    kind: str = "source"


def create_metric(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, f: MetricFields,
                  *, check_permission: bool = True) -> Metric:
    from .domain import suggest_key

    if check_permission and not policy.can(Permission.METRICS_MANAGE, f.org_unit_id):
        raise Forbidden("You can't add metrics to that department.")
    if f.org_unit_id not in policy.units:
        raise NotFound("That department does not exist.")
    key = (f.key or suggest_key(f.name)).strip()
    if f.kind != "model" and (problem := key_problem(key)):
        raise Invalid(problem, errors=[{"field": "key", "message": problem}])
    if f.granularity_seconds not in GRANULARITIES:
        raise Invalid("Choose a granularity of 1, 5 or 15 minutes, 1 hour or 1 day.")
    if not 1 <= len(f.name.strip()) <= 80:
        raise Invalid("Metric names are 1 to 80 characters.", errors=[{"field": "name", "message": "Enter a name."}])
    if metric_by_key(conn, key):
        raise Conflict(f"A metric with the key {key} already exists.",
                       errors=[{"field": "key", "message": "That key is taken."}])
    count = conn.execute(text("select count(*) from metric where archived_at is null")).scalar_one()
    limit = conn.execute(text("select max_metrics from tenant_limits")).scalar_one()
    if count >= limit:
        raise Conflict(f"Your plan allows {limit} metrics. Archive one or ask Kairo for a higher limit.")
    r = conn.execute(text("""
        insert into metric (tenant_id, key, name, description, unit, org_unit_id, kind, direction, aggregation,
                            value_per_unit, granularity_seconds, min_delta_pct, featured)
        values (:t, :key, :name, :desc, :unit, :ou, :kind, :dir, :agg, :vpu, :g, :md, :feat) returning *
    """), {"t": tenant_id, "key": key, "name": f.name.strip(), "desc": f.description, "unit": f.unit,
           "ou": f.org_unit_id, "kind": f.kind, "dir": f.direction, "agg": f.aggregation, "vpu": f.value_per_unit,
           "g": f.granularity_seconds, "md": f.min_delta_pct, "feat": f.featured}).one()
    audit.record(conn, tenant_id, actor, "metric.created", "metric", r.id, {"key": key, "unit": str(f.org_unit_id)})
    emit(conn, tenant_id, "metric.changed", units=[f.org_unit_id], metric=str(r.id))
    return _metric(r)


EDITABLE = {"name", "description", "unit", "direction", "value_per_unit", "min_delta_pct", "featured", "org_unit_id",
            "archived"}


def update_metric(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, metric_id: UUID,
                  changes: dict[str, Any]) -> Metric:
    m = get_metric(conn, policy, metric_id)
    if not policy.can(Permission.METRICS_MANAGE, m.org_unit_id):
        raise Forbidden("You can't change metrics in this department.")
    unknown = set(changes) - EDITABLE
    if unknown:
        raise Invalid(f"These fields can't be changed: {', '.join(sorted(unknown))}.")
    if "org_unit_id" in changes and not policy.can(Permission.METRICS_MANAGE, changes["org_unit_id"]):
        raise Forbidden("You can't move metrics to that department.")
    sets, params = [], {"id": metric_id}
    for k, v in changes.items():
        if k == "archived":
            sets.append("archived_at = case when :archived then coalesce(archived_at, now()) else null end")
            params["archived"] = bool(v)
        else:
            sets.append(f"{k} = :{k}")
            params[k] = v
    if sets:
        conn.execute(text(f"update metric set {', '.join(sets)} where id = :id"), params)
        audit.record(conn, tenant_id, actor, "metric.updated", "metric", metric_id,
                     {k: str(v) for k, v in changes.items()})
        emit(conn, tenant_id, "metric.changed", units=[m.org_unit_id], metric=str(metric_id))
    return get_metric(conn, policy, metric_id)


# --------------------------------------------------------------------------- links

def all_links(conn: Connection) -> list[Link]:
    sides: dict[UUID, list[LinkSide]] = {}
    for s in conn.execute(text("select link_id, org_unit_id, confirmed_by, confirmed_at from link_side")):
        sides.setdefault(s.link_id, []).append(LinkSide(s.org_unit_id, s.confirmed_by, s.confirmed_at))
    rows = conn.execute(text("select * from link order by created_at"))
    return [Link(r.id, r.src_metric_id, r.dst_metric_id, r.lag_min, r.lag_max, r.status, r.provenance,
                 r.validation, r.p_value, r.decided_by, r.created_at, tuple(sides.get(r.id, ()))) for r in rows]


def graph(metrics: list[Metric], links: list[Link], *, statuses: tuple[str, ...] = ("approved",)) -> MetricGraph:
    """The engine's view of the map: metrics as nodes, links of the given statuses as edges. Links that would
    close a loop are skipped (the engine requires a DAG)."""
    g = MetricGraph()
    ids = {m.id for m in metrics}
    for m in metrics:
        g.add_metric(GraphMetric(str(m.id), m.name, str(m.org_unit_id), m.unit, m.value_per_unit, m.min_delta_pct))
    for e in links:
        if e.status in statuses and e.src in ids and e.dst in ids:
            try:
                g.add_edge(Edge(str(e.src), str(e.dst), e.lag_min, e.lag_max,
                                Provenance(e.provenance), EdgeStatus(e.status), Validation(e.validation), e.p_value))
            except ValueError:
                continue
    return g


def _end(policy: Policy, metric: Metric) -> dict[str, Any]:
    visible = policy.can(Permission.METRICS_VIEW, metric.org_unit_id)
    unit = policy.units[metric.org_unit_id]
    return {"id": metric.id if visible else None, "name": metric.name if visible else f"A metric in {unit.name}",
            "visible": visible, "unit_id": unit.id, "unit_name": unit.name, "unit": metric.unit if visible else ""}


def link_views(conn: Connection, policy: Policy, *, read_only: bool) -> list[dict[str, Any]]:
    """Every link with at least one visible end. Hidden ends are named only by their department."""
    metrics = {m.id: m for m in all_metrics(conn, include_archived=True)}
    names = dict(conn.execute(text("select id, name from app_user")).all())
    visible = policy.visible_units(Permission.METRICS_VIEW)
    out = []
    for e in all_links(conn):
        src, dst = metrics.get(e.src), metrics.get(e.dst)
        if src is None or dst is None or not (src.org_unit_id in visible or dst.org_unit_id in visible):
            continue
        sides = [{"unit_id": s.org_unit_id, "unit_name": policy.units[s.org_unit_id].name,
                  "confirmed_by": names.get(s.confirmed_by) if s.confirmed_by else None,
                  "confirmed_at": s.confirmed_at,
                  "yours": policy.can(Permission.LINKS_DECIDE, s.org_unit_id)} for s in e.sides]
        out.append({
            "id": e.id, "cause": _end(policy, src), "effect": _end(policy, dst), "lag_min": e.lag_min,
            "lag_max": e.lag_max, "status": e.status, "provenance": e.provenance, "validation": e.validation,
            "p_value": e.p_value, "sides": sides, "created_at": e.created_at,
            "decided_by": names.get(e.decided_by) if e.decided_by else None,
            "can_confirm": not read_only and e.status == "proposed"
                           and any(s["yours"] and s["confirmed_by"] is None for s in sides),
            "can_reject": not read_only and e.status != "rejected" and any(s["yours"] for s in sides),
        })
    return out


def _link(conn: Connection, policy: Policy, link_id: UUID) -> tuple[Link, Metric, Metric]:
    link = next((e for e in all_links(conn) if e.id == link_id), None)
    metrics = {m.id: m for m in all_metrics(conn, include_archived=True)}
    if link is None:
        raise NotFound("That connection does not exist.")
    src, dst = metrics[link.src], metrics[link.dst]
    if not (policy.can(Permission.METRICS_VIEW, src.org_unit_id)
            or policy.can(Permission.METRICS_VIEW, dst.org_unit_id)):
        raise NotFound("That connection does not exist.")
    return link, src, dst


def _would_loop(conn: Connection, src: UUID, dst: UUID) -> bool:
    links = [e for e in all_links(conn) if e.status == "approved"]
    adj: dict[UUID, list[UUID]] = {}
    for e in links:
        adj.setdefault(e.src, []).append(e.dst)
    stack, seen = [dst], set()
    while stack:
        n = stack.pop()
        if n == src:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack.extend(adj.get(n, []))
    return False


def _changed(conn: Connection, tenant_id: UUID, src: Metric, dst: Metric, link_id: UUID) -> None:
    # The map changed: open problems are explained again on the next analysis pass.
    conn.execute(text("update problem set explained_at = null where status <> 'resolved'"))
    ingest.request_analysis(conn, tenant_id)
    emit(conn, tenant_id, "link.changed", units=[src.org_unit_id, dst.org_unit_id], link=str(link_id))


def declare_link(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, *, src_id: UUID, dst_id: UUID,
                 lag_min: int, lag_max: int) -> UUID:
    # You propose from a metric you can see to one in another department, which you may not see in full.
    ends = {r.id: _metric(r) for r in conn.execute(
        text("select * from metric where id in (:a, :b) and archived_at is null"), {"a": src_id, "b": dst_id})}
    src, dst = ends.get(src_id), ends.get(dst_id)
    if src is None or dst is None or not (policy.can(Permission.METRICS_VIEW, src.org_unit_id)
                                          or policy.can(Permission.METRICS_VIEW, dst.org_unit_id)):
        raise NotFound("That metric does not exist.")
    sides = sides_of(src.org_unit_id, dst.org_unit_id)
    if not any(policy.can(Permission.LINKS_DECIDE, s) for s in sides):
        raise Forbidden("Only the departments a connection touches can propose it.")
    if src.id == dst.id:
        raise Invalid("A metric can't drive itself.")
    if not 0 <= lag_min <= lag_max <= 168:
        raise Invalid("Lags are between 0 and 168 steps, and the shortest can't exceed the longest.")
    if conn.execute(text("select 1 from link where (src_metric_id, dst_metric_id) in ((:a, :b), (:b, :a))"),
                    {"a": src.id, "b": dst.id}).first():
        raise Conflict("These metrics are already connected.")
    link_id = conn.execute(text("""
        insert into link (tenant_id, src_metric_id, dst_metric_id, lag_min, lag_max, status, provenance, created_by)
        values (:t, :a, :b, :lo, :hi, 'proposed', 'declared', :u) returning id
    """), {"t": tenant_id, "a": src.id, "b": dst.id, "lo": lag_min, "hi": lag_max, "u": actor.id}).scalar_one()
    for s in sides:
        mine = policy.can(Permission.LINKS_DECIDE, s)
        conn.execute(text("""
            insert into link_side (link_id, tenant_id, org_unit_id, confirmed_by, confirmed_at)
            values (:l, :t, :o, :u, case when :mine then now() end)
        """), {"l": link_id, "t": tenant_id, "o": s, "u": actor.id if mine else None, "mine": mine})
    audit.record(conn, tenant_id, actor, "link.proposed", "link", link_id,
                 {"from": src.key, "to": dst.key, "lag": [lag_min, lag_max]})
    _settle(conn, tenant_id, actor, link_id, src, dst)
    return link_id


def _settle(conn: Connection, tenant_id: UUID, actor: Actor, link_id: UUID, src: Metric, dst: Metric) -> None:
    sides = [LinkSide(s.org_unit_id, s.confirmed_by, s.confirmed_at) for s in conn.execute(
        text("select org_unit_id, confirmed_by, confirmed_at from link_side where link_id = :l"), {"l": link_id})]
    status = conn.execute(text("select status from link where id = :l"), {"l": link_id}).scalar_one()
    if status == "proposed" and all_confirmed(sides):
        if _would_loop(conn, src.id, dst.id):
            raise Conflict("Confirming this would create a loop in the map. Reject one of the links in the loop first.")
        conn.execute(text("update link set status = 'approved', decided_by = :u, updated_at = now() where id = :l"),
                     {"u": actor.id, "l": link_id})
        audit.record(conn, tenant_id, Actor.system(), "link.approved", "link", link_id,
                     {"from": src.key, "to": dst.key})
    _changed(conn, tenant_id, src, dst, link_id)


def confirm_link(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, link_id: UUID) -> None:
    link, src, dst = _link(conn, policy, link_id)
    if link.status != "proposed":
        raise Conflict("Only proposed connections can be confirmed.")
    mine = [s.org_unit_id for s in link.sides if s.confirmed_by is None and policy.can(Permission.LINKS_DECIDE,
                                                                                         s.org_unit_id)]
    if not mine:
        raise Forbidden("Your departments have already confirmed this, or it isn't theirs to confirm.")
    conn.execute(text("""
        update link_side set confirmed_by = :u, confirmed_at = now()
         where link_id = :l and org_unit_id = any(cast(:units as uuid[]))
    """), {"u": actor.id, "l": link_id, "units": mine})
    audit.record(conn, tenant_id, actor, "link.confirmed", "link", link_id,
                 {"from": src.key, "to": dst.key, "units": [str(u) for u in mine]})
    _settle(conn, tenant_id, actor, link_id, src, dst)


def reject_link(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, link_id: UUID) -> None:
    link, src, dst = _link(conn, policy, link_id)
    if link.status == "rejected":
        return
    if not any(policy.can(Permission.LINKS_DECIDE, s.org_unit_id) for s in link.sides):
        raise Forbidden("Only the departments a connection touches can reject it.")
    conn.execute(text("update link set status = 'rejected', decided_by = :u, updated_at = now() where id = :l"),
                 {"u": actor.id, "l": link_id})
    audit.record(conn, tenant_id, actor, "link.rejected", "link", link_id, {"from": src.key, "to": dst.key})
    _changed(conn, tenant_id, src, dst, link_id)


def create_approved_link(conn: Connection, tenant_id: UUID, src: Metric, dst: Metric, lag_min: int, lag_max: int
                         ) -> UUID:
    """A link the company declared at setup (sample companies): approved with every side confirmed."""
    link_id = conn.execute(text("""
        insert into link (tenant_id, src_metric_id, dst_metric_id, lag_min, lag_max, status, provenance)
        values (:t, :a, :b, :lo, :hi, 'approved', 'declared') returning id
    """), {"t": tenant_id, "a": src.id, "b": dst.id, "lo": lag_min, "hi": lag_max}).scalar_one()
    for s in sides_of(src.org_unit_id, dst.org_unit_id):
        conn.execute(text("""
            insert into link_side (link_id, tenant_id, org_unit_id, confirmed_at) values (:l, :t, :o, now())
        """), {"l": link_id, "t": tenant_id, "o": s})
    return link_id


def suggest_links(conn: Connection, tenant_id: UUID, actor: Actor) -> int:
    """Test approved links against recent data (supported / unsupported) and propose links the data supports but
    the map lacks. Suggestions take effect only after every department involved confirms them."""
    metrics = [m for m in all_metrics(conn)]
    if len(metrics) < 2:
        return 0
    links = all_links(conn)
    added = 0
    by_step: dict[int, list[Metric]] = {}
    for m in metrics:
        by_step.setdefault(m.granularity_seconds, []).append(m)
    open_now = sum(1 for e in links if e.status == "proposed")
    for step, group in by_step.items():
        last = ingest.latest(conn, [m.id for m in group])
        if not last:
            continue
        end = max(ts for ts, _ in last.values())
        data = ingest.window(conn, [m.id for m in group], end, SUGGEST_WINDOW, step)
        params = DetectionParams(period=period_for(step))
        resid = {str(m): analyze_series(v, params).residual for m, v in data.items()}
        g = graph(group, links, statuses=("approved", "proposed", "rejected"))
        approved = graph(group, links)
        validate_edges(approved, {k: v for k, v in resid.items()})
        for e in approved.edges:
            conn.execute(text("update link set validation = :v, p_value = :p, updated_at = now() "
                              "where src_metric_id = :a and dst_metric_id = :b"),
                         {"v": e.validation.value, "p": e.p_value, "a": UUID(e.src), "b": UUID(e.dst)})
        room = max(0, PROPOSE_LIMIT - open_now - added)
        if not room:
            continue
        by_id = {str(m.id): m for m in group}
        for s in discover(g, resid, limit=room):
            src, dst = by_id[s.src], by_id[s.dst]
            link_id = conn.execute(text("""
                insert into link (tenant_id, src_metric_id, dst_metric_id, lag_min, lag_max, status, provenance,
                                  validation, p_value)
                values (:t, :a, :b, :lo, :hi, 'proposed', 'data_suggested', 'supported', :p)
                on conflict do nothing returning id
            """), {"t": tenant_id, "a": src.id, "b": dst.id, "lo": max(0, s.lag - 1), "hi": s.lag + 1,
                   "p": s.p_value}).scalar()
            if link_id is None:
                continue
            for side in sides_of(src.org_unit_id, dst.org_unit_id):
                conn.execute(text("insert into link_side (link_id, tenant_id, org_unit_id) values (:l, :t, :o)"),
                             {"l": link_id, "t": tenant_id, "o": side})
            emit(conn, tenant_id, "link.changed", units=[src.org_unit_id, dst.org_unit_id], link=str(link_id))
            added += 1
    audit.record(conn, tenant_id, actor, "links.checked", "map", "0", {"suggested": added})
    return added


def history_span(step: int, steps: int) -> timedelta:
    return timedelta(seconds=step * steps)
