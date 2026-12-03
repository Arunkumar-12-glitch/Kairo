"""Sample companies and sandbox feeds (data plan §3).

A sample company is a sandbox tenant made from a scenario: departments with leads, a few more people, metrics,
the declared map, four weeks of history, and a feed whose simulated clock the worker advances. Readings are
generated only up to the simulated now and written through the normal ingest path, so the product never sees
the future. Faults started here are recorded as ground truth.
"""
from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.access import service as access
from kairo.audit import service as audit
from kairo.ingest import service as ingest
from kairo.metrics import service as metrics_service
from kairo.shared.actor import Actor
from kairo.shared.clock import utcnow
from kairo.shared.errors import Conflict, Invalid, NotFound
from kairo.shared.events import emit
from kairo.tenancy import service as tenancy

from .domain import ActiveFault, FaultSpec, Scenario, generate, index_of, load_scenario, round_value

SPEEDS = (0.1, 1.0, 6.0)          # simulated steps per wall second
MAX_STEPS_PER_TICK = 48
MAX_JUMP_HOURS = 24 * 7


def _floor(ts: datetime, step: int) -> datetime:
    return ingest.align(ts, step)


def _email(name: str, slug: str) -> str:
    local = re.sub(r"[^a-z0-9]+", ".", name.lower()).strip(".")
    return f"{local}@{slug}.example"


def _person(conn: Connection, tenant_id: UUID, name: str, title: str, slug: str) -> UUID:
    return conn.execute(text("""
        insert into app_user (tenant_id, email, name, title, status) values (:t, :e, :n, :ti, 'active') returning id
    """), {"t": tenant_id, "e": _email(name, slug), "n": name, "ti": title}).scalar_one()


def create_sample(conn: Connection, tenant_id: UUID, owner_id: UUID, root_unit_id: UUID, scenario_key: str,
                  slug: str, *, seed: int = 7, now: datetime | None = None) -> None:
    try:
        sc = load_scenario(scenario_key)
    except KeyError:
        raise Invalid("Choose retail, saas or manufacturing.") from None
    unit_ids: dict[str, UUID] = {}
    for u in sc.units:
        unit = tenancy.create_unit(conn, tenant_id, u.name, root_unit_id)
        unit_ids[u.key] = unit.id
        lead = _person(conn, tenant_id, u.lead_name, u.lead_title, slug)
        conn.execute(text("update org_unit set lead_user_id = :l where id = :u"), {"l": lead, "u": unit.id})
        access.assign(conn, tenant_id, user_id=lead, role_id=access.builtin_role_id(conn, "manager"),
                      unit_id=unit.id, granted_by=owner_id)
    conn.execute(text("update org_unit set lead_user_id = :l where id = :u"), {"l": owner_id, "u": root_unit_id})
    for p in sc.people:
        uid = _person(conn, tenant_id, p.name, p.title, slug)
        access.assign(conn, tenant_id, user_id=uid, role_id=access.builtin_role_id(conn, p.role),
                      unit_id=unit_ids[p.unit], granted_by=owner_id)
    policy = access.policy_for(conn, owner_id)
    actor = Actor("user", owner_id)
    metrics = {}
    for m in sc.metrics:
        metrics[m.key] = metrics_service.create_metric(conn, tenant_id, policy, actor, metrics_service.MetricFields(
            name=m.name, key=m.key, org_unit_id=unit_ids[m.unit_key], unit=m.unit, direction=m.direction,
            aggregation="mean" if m.unit in ("%", "h", "min", "ms") else "sum",
            value_per_unit=1.0 if m.money else 0.0, granularity_seconds=sc.granularity_seconds,
            featured=m.featured), check_permission=False)
    for parent, child, lag in sc.edges():
        metrics_service.create_approved_link(conn, tenant_id, metrics[parent], metrics[child], max(0, lag - 1),
                                             lag + 1)
    source_id = conn.execute(text("""
        insert into source (tenant_id, kind, name, mode) values (:t, 'simulator', :n, 'sandbox') returning id
    """), {"t": tenant_id, "n": f"{sc.name} simulator"}).scalar_one()
    sim_now = _floor(now or utcnow(), sc.granularity_seconds)
    sim_start = sim_now - timedelta(seconds=sc.granularity_seconds * sc.history_steps)
    conn.execute(text("""
        insert into feed (tenant_id, source_id, scenario_key, seed, sim_start, sim_now, step_seconds, speed, status)
        values (:t, :s, :k, :seed, :a, :b, :step, 0.1, 'running')
    """), {"t": tenant_id, "s": source_id, "k": sc.key, "seed": seed, "a": sim_start, "b": sim_now,
           "step": sc.granularity_seconds})
    _write_range(conn, tenant_id, sc, -1, sc.history_steps, analyse=False)
    audit.record(conn, tenant_id, actor, "sandbox.created", "feed", sc.key, {"seed": seed})


def _feed(conn: Connection) -> Any:
    r = conn.execute(text("select * from feed")).first()
    if r is None:
        raise NotFound("This company has no sandbox.")
    return r


def _faults(conn: Connection, sc: Scenario, feed: Any) -> list[ActiveFault]:
    out = []
    for r in conn.execute(text("select * from injected_fault order by started_at")):
        spec = sc.fault.get(r.fault_key)
        if spec is None:
            continue
        start = index_of(feed.sim_start, r.started_at, feed.step_seconds)
        end = index_of(feed.sim_start, r.ended_at, feed.step_seconds) if r.ended_at else None
        out.append(ActiveFault(spec, start, end))
    return out


def _write_range(conn: Connection, tenant_id: UUID, sc: Scenario, after: int, upto: int, *, analyse: bool = True
                 ) -> int:
    """Generate and write readings for indexes (after, upto]."""
    if upto <= after:
        return 0
    feed = _feed(conn)
    gen = generate(sc, feed.seed, upto + 1, feed.sim_start, _faults(conn, sc, feed))
    metrics = {m.key: m for m in metrics_service.all_metrics(conn, include_archived=True)}
    rows = []
    step = feed.step_seconds
    for key, values in gen.values.items():
        m = metrics.get(key)
        if m is None or m.archived:
            continue
        for i in range(max(0, after + 1), upto + 1):
            v = values[i]
            if v == v:   # NaN: nothing was observed (missing-data fault)
                rows.append(ingest.Row(m.id, feed.sim_start + timedelta(seconds=step * i), round_value(m.unit, v)))
    written = ingest.write_readings(conn, tenant_id, feed.source_id, rows,
                                    granularity={m.id: m.granularity_seconds for m in metrics.values()},
                                    units={m.id: m.org_unit_id for m in metrics.values()}, check_time=False,
                                    analyse=analyse)
    return written.accepted


def advance(conn: Connection, tenant_id: UUID, wall_now: datetime | None = None) -> int:
    """Move a running feed's clock by step × speed per wall second since it last moved, and write the readings
    that became due. Returns the number of whole steps written."""
    wall_now = wall_now or utcnow()
    feed = _feed(conn)
    if feed.status != "running":
        conn.execute(text("update feed set advanced_at = :n"), {"n": wall_now})
        return 0
    sc = load_scenario(feed.scenario_key)
    elapsed = max(0.0, (wall_now - feed.advanced_at).total_seconds())
    step = feed.step_seconds
    new_now = feed.sim_now + timedelta(seconds=elapsed * feed.speed * step)
    prev_i = index_of(feed.sim_start, _floor(feed.sim_now, step), step)
    new_i = min(index_of(feed.sim_start, _floor(new_now, step), step), prev_i + MAX_STEPS_PER_TICK)
    if new_i - prev_i >= MAX_STEPS_PER_TICK:
        new_now = feed.sim_start + timedelta(seconds=step * new_i)
    conn.execute(text("update feed set sim_now = :s, advanced_at = :w"), {"s": new_now, "w": wall_now})
    if new_i > prev_i:
        _write_range(conn, tenant_id, sc, prev_i, new_i)
        emit(conn, tenant_id, "feed.changed", sim_now=new_now.isoformat())
    return new_i - prev_i


def set_feed(conn: Connection, tenant_id: UUID, actor: Actor, *, status: str | None, speed: float | None) -> None:
    feed = _feed(conn)
    if status is not None and status not in ("running", "paused"):
        raise Invalid("Status is running or paused.")
    if speed is not None and speed not in SPEEDS:
        raise Invalid("Choose one of the speed presets.")
    conn.execute(text("""
        update feed set status = coalesce(:st, status), speed = coalesce(:sp, speed), advanced_at = now()
    """), {"st": status, "sp": speed})
    audit.record(conn, tenant_id, actor, "sandbox.feed_changed", "feed", feed.id, {"status": status, "speed": speed})
    emit(conn, tenant_id, "feed.changed")


def jump(conn: Connection, tenant_id: UUID, actor: Actor, hours: int) -> int:
    if not 1 <= hours <= MAX_JUMP_HOURS:
        raise Invalid("Jump between 1 hour and 7 days ahead.")
    feed = _feed(conn)
    sc = load_scenario(feed.scenario_key)
    step = feed.step_seconds
    new_now = feed.sim_now + timedelta(hours=hours)
    prev_i = index_of(feed.sim_start, _floor(feed.sim_now, step), step)
    new_i = index_of(feed.sim_start, _floor(new_now, step), step)
    conn.execute(text("update feed set sim_now = :s, advanced_at = now()"), {"s": new_now})
    written = _write_range(conn, tenant_id, sc, prev_i, new_i)
    audit.record(conn, tenant_id, actor, "sandbox.jumped", "feed", feed.id, {"hours": hours})
    emit(conn, tenant_id, "feed.changed", sim_now=new_now.isoformat())
    return written


def start_fault(conn: Connection, tenant_id: UUID, actor: Actor, fault_key: str) -> UUID:
    feed = _feed(conn)
    sc = load_scenario(feed.scenario_key)
    spec = sc.fault.get(fault_key)
    if spec is None:
        raise NotFound("That fault is not part of this scenario.")
    running = conn.execute(text("select 1 from injected_fault where fault_key = :k and ended_at is null"),
                           {"k": fault_key}).first()
    if running and spec.duration is None:
        raise Conflict("That fault is already running. Stop it first.")
    metric = metrics_service.metric_by_key(conn, spec.metric)
    if metric is None:
        raise NotFound("The metric this fault affects no longer exists.")
    at = _floor(feed.sim_now, feed.step_seconds) + timedelta(seconds=feed.step_seconds)
    ended = at + timedelta(seconds=feed.step_seconds * spec.duration) if spec.duration else None
    fault_id = conn.execute(text("""
        insert into injected_fault (tenant_id, feed_id, fault_key, metric_id, kind, params, started_at, ended_at,
                                    created_by)
        values (:t, :f, :k, :m, :kind, cast(:p as jsonb), :at, :end, :u) returning id
    """), {"t": tenant_id, "f": feed.id, "k": fault_key, "m": metric.id, "kind": spec.kind,
           "p": _params(spec), "at": at, "end": ended, "u": actor.id}).scalar_one()
    audit.record(conn, tenant_id, actor, "sandbox.fault_started", "fault", fault_id,
                 {"fault": fault_key, "metric": spec.metric, "at": at.isoformat()})
    emit(conn, tenant_id, "feed.changed")
    return fault_id


def _params(spec: FaultSpec) -> str:
    import json

    return json.dumps({"size": spec.size, "duration": spec.duration, "factor": spec.factor})


def stop_fault(conn: Connection, tenant_id: UUID, actor: Actor, fault_id: UUID) -> None:
    feed = _feed(conn)
    at = _floor(feed.sim_now, feed.step_seconds) + timedelta(seconds=feed.step_seconds)
    n = conn.execute(text("""
        update injected_fault set ended_at = :at where id = :id and (ended_at is null or ended_at > :at)
    """), {"at": at, "id": fault_id}).rowcount
    if not n:
        raise NotFound("That fault is not running.")
    audit.record(conn, tenant_id, actor, "sandbox.fault_stopped", "fault", fault_id, {"at": at.isoformat()})
    emit(conn, tenant_id, "feed.changed")


def reset(conn: Connection, tenant_id: UUID, actor: Actor) -> None:
    """Regenerate four weeks of history ending now, with no faults and no problems."""
    feed = _feed(conn)
    sc = load_scenario(feed.scenario_key)
    conn.execute(text("delete from problem"))
    conn.execute(text("delete from injected_fault"))
    conn.execute(text("delete from reading"))
    conn.execute(text("delete from analysis_queue"))
    sim_now = _floor(utcnow(), feed.step_seconds)
    sim_start = sim_now - timedelta(seconds=feed.step_seconds * sc.history_steps)
    conn.execute(text("update feed set sim_start = :a, sim_now = :b, advanced_at = now(), status = 'paused'"),
                 {"a": sim_start, "b": sim_now})
    _write_range(conn, tenant_id, sc, -1, sc.history_steps, analyse=False)
    audit.record(conn, tenant_id, actor, "sandbox.reset", "feed", feed.id, {})
    emit(conn, tenant_id, "feed.changed")
    emit(conn, tenant_id, "problem.resolved")


def feed_state(conn: Connection) -> dict[str, Any] | None:
    r = conn.execute(text("select * from feed")).first()
    if r is None:
        return None
    sc = load_scenario(r.scenario_key)
    return {"scenario": sc.key, "scenario_name": sc.name, "sector": sc.sector, "status": r.status, "speed": r.speed,
            "sim_now": r.sim_now, "step_seconds": r.step_seconds, "speeds": list(SPEEDS)}


def ground_truth(conn: Connection) -> list[dict[str, Any]]:
    feed = conn.execute(text("select * from feed")).first()
    if feed is None:
        return []
    sc = load_scenario(feed.scenario_key)
    metrics = {m.id: m for m in metrics_service.all_metrics(conn, include_archived=True)}
    out = []
    for f in conn.execute(text("select * from injected_fault order by started_at desc")):
        hit = conn.execute(text("""
            select p.id, p.number, p.opened_at, p.root_metric_id, p.confidence, p.explained_at
              from problem p join problem_metric pm on pm.problem_id = p.id and pm.metric_id = :m
             where p.opened_at >= :at - make_interval(secs => :step) and p.explanation is not null
             order by p.opened_at limit 1
        """), {"m": f.metric_id, "at": f.started_at, "step": feed.step_seconds}).first()
        spec = sc.fault.get(f.fault_key)
        out.append({
            "id": f.id, "fault": f.fault_key, "label": spec.label if spec else f.fault_key,
            "metric": metrics[f.metric_id].name if f.metric_id in metrics else None,
            "started_at": f.started_at, "ended_at": f.ended_at,
            "detected": hit is not None,
            "detected_after_steps": max(0, int((hit.opened_at - f.started_at).total_seconds()) // feed.step_seconds)
            if hit else None,
            "root_correct": (hit.root_metric_id == f.metric_id) if hit else None,
            "confidence": hit.confidence if hit else None,
            "problem_id": hit.id if hit else None, "problem_number": hit.number if hit else None,
        })
    return out


def sandbox_view(conn: Connection) -> dict[str, Any]:
    feed = conn.execute(text("select * from feed")).first()
    if feed is None:
        raise NotFound("This company has no sandbox.")
    sc = load_scenario(feed.scenario_key)
    metrics = {m.key: m for m in metrics_service.all_metrics(conn, include_archived=True)}
    units = tenancy.units(conn)
    running = {r.fault_key: r for r in conn.execute(text(
        "select * from injected_fault where ended_at is null or ended_at > :now"), {"now": feed.sim_now})}
    return {
        "feed": feed_state(conn),
        "description": sc.description,
        "faults": [{"key": f.key, "label": f.label, "kind": f.kind,
                    "metric": metrics[f.metric].name if f.metric in metrics else f.metric,
                    "department": units[metrics[f.metric].org_unit_id].name if f.metric in metrics else None,
                    "running_id": running[f.key].id if f.key in running else None,
                    "ends_at": running[f.key].ended_at if f.key in running else None}
                   for f in sc.faults],
        "ground_truth": ground_truth(conn),
    }


def as_utc(ts: datetime) -> datetime:
    return ts if ts.tzinfo else ts.replace(tzinfo=UTC)
