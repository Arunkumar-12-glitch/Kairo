"""Detection → grouping → root cause → owner → problem, run by the worker per company; and the problem use cases.

The engine (kairo.analytics) works on arrays indexed by bucket. This module loads a window of readings per
granularity, runs the engine, and keeps problems in Postgres across runs: new anomaly groups attach to open
problems that share a metric or lie on a common path, problems are explained again when they grow (and once
more after they settle), quiet problems resolve themselves, and overdue ones escalate to the next lead up.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.access import service as access_service
from kairo.access.domain import Permission, Policy
from kairo.analytics.detection import Anomaly, DetectionParams, SeriesAnalysis, analyze_series, find_anomalies
from kairo.analytics.incidents import group_anomalies, pick_target
from kairo.analytics.rca import RcaConfig, explain
from kairo.audit import service as audit
from kairo.ingest import service as ingest
from kairo.metrics import service as metrics_service
from kairo.metrics.domain import Metric, period_for
from kairo.shared.actor import Actor
from kairo.shared.errors import Conflict, Forbidden, Invalid, NotFound
from kairo.shared.events import emit

from . import domain
from .domain import Member, MetricInfo


@dataclass(frozen=True)
class Settings:
    window: int = 336           # buckets analysed per run (two weeks of hourly data)
    daily_window: int = 120     # for daily data
    group_window: int = 12      # onsets this close (and on a common path) form one problem
    settle: int = 3             # explain again this many buckets after the last change
    calm: int = 10              # quiet buckets before a problem resolves itself
    sla: int = 6                # buckets the owner has before it escalates


SETTINGS = Settings()


@dataclass
class OpenProblem:
    id: UUID
    number: int
    status: str
    opened_at: datetime
    updated_at: datetime
    last_change_at: datetime
    explained_at: datetime | None
    owner_user_id: UUID | None
    owner_org_unit_id: UUID | None
    due_at: datetime | None
    escalation_level: int
    members: dict[str, Member]
    root: str | None


def _open_problems(conn: Connection, step: int) -> dict[UUID, OpenProblem]:
    rows = conn.execute(text("""
        select * from problem where status <> 'resolved' and granularity_seconds = :g order by opened_at
    """), {"g": step}).all()
    out = {r.id: OpenProblem(r.id, r.number, r.status, r.opened_at, r.updated_at, r.last_change_at, r.explained_at,
                             r.owner_user_id, r.owner_org_unit_id, r.due_at, r.escalation_level, {},
                             str(r.root_metric_id) if r.root_metric_id else None) for r in rows}
    if out:
        for m in conn.execute(text("select * from problem_metric where problem_id = any(cast(:ids as uuid[]))"),
                              {"ids": list(out)}):
            out[m.problem_id].members[str(m.metric_id)] = Member(str(m.metric_id), m.onset, m.delta_pct, m.delta_abs,
                                                                 m.peak_z, m.kind, m.ongoing)
    return out


def _leads(conn: Connection) -> dict[UUID, UUID | None]:
    return dict(conn.execute(text("select id, lead_user_id from org_unit")).all())


def _owner_for(policy_units: dict[UUID, Any], leads: dict[UUID, UUID | None], unit_id: UUID
               ) -> tuple[UUID | None, UUID]:
    """The lead of the unit, or of the nearest unit above it that has one."""
    u = policy_units.get(unit_id)
    while u is not None:
        if leads.get(u.id):
            return leads[u.id], u.id
        u = policy_units.get(u.parent_id) if u.parent_id else None
    return None, unit_id


def _action_text(conn: Connection, root: Metric | None, focus: Metric, member: Member | None, unit_name: str
                 ) -> str:
    feed = conn.execute(text("select scenario_key from feed")).scalar()
    if feed and root is not None:
        from kairo.simulation.domain import load_scenario

        try:
            sc = load_scenario(feed)
            hit = next((f for f in sc.faults if f.metric == root.key and f.action), None)
            if hit:
                return hit.action
        except KeyError:
            pass
    moved = f" It moved {abs(member.delta_pct):.0f}% from normal." if member else ""
    return f"Check what changed in {focus.name} ({unit_name}) around the time the problem started.{moved}"


def run_analysis(conn: Connection, tenant_id: UUID, s: Settings = SETTINGS) -> dict[str, int]:
    """One analysis pass for the current company. Returns counts for logging."""
    stats = {"opened": 0, "updated": 0, "resolved": 0, "escalated": 0}
    metrics = metrics_service.all_metrics(conn)
    if not metrics:
        return stats
    links = metrics_service.all_links(conn)
    from kairo.tenancy import service as tenancy

    units = tenancy.units(conn)
    leads = _leads(conn)
    sandbox = tenancy.get_tenant(conn).mode == "sandbox"
    by_step: dict[int, list[Metric]] = {}
    for m in metrics:
        by_step.setdefault(m.granularity_seconds, []).append(m)
    for step, group in by_step.items():
        last = ingest.latest(conn, [m.id for m in group])
        if not last:
            continue
        end = max(ts for ts, _ in last.values())
        W = s.daily_window if step >= 86400 else s.window
        start = end - timedelta(seconds=step * (W - 1))
        data = ingest.window(conn, [m.id for m in group], end, W, step)
        g = metrics_service.graph(group, links)
        base = DetectionParams(period=period_for(step))
        analyses: dict[str, SeriesAnalysis] = {}
        found: list[Anomaly] = []
        by_id = {str(m.id): m for m in group}
        for m in group:
            p = base.with_min_delta(m.min_delta_pct)
            analyses[str(m.id)] = analyze_series(data[m.id], p)
            found.extend(find_anomalies(str(m.id), analyses[str(m.id)], p))
        active = [a for a in found if a.end >= W - 1 - base.n]

        def ts(i: int, start: datetime = start, step: int = step) -> datetime:
            return start + timedelta(seconds=step * i)

        def idx(t: datetime, start: datetime = start, step: int = step) -> int:
            return int((t - start).total_seconds()) // step

        problems = _open_problems(conn, step)
        touched: set[UUID] = set()
        for grp in group_anomalies(active, g, s.group_window):
            ids = {a.metric_id for a in grp}
            matches = [p for p in problems.values()
                       if set(p.members) & ids or any(
                           abs(a.onset - idx(b.onset)) <= s.group_window and g.related(a.metric_id, b.metric_id)
                           for a in grp for b in p.members.values() if b.metric_id in g.metrics)]
            if not matches:
                number = conn.execute(text("select coalesce(max(number), 0) + 1 from problem")).scalar_one()
                pid = conn.execute(text("""
                    insert into problem (tenant_id, number, granularity_seconds, opened_at, updated_at, last_change_at,
                                         sandbox)
                    values (:t, :n, :g, :e, :e, :e, :sb) returning id
                """), {"t": tenant_id, "n": number, "g": step, "e": end, "sb": sandbox}).scalar_one()
                prob = OpenProblem(pid, number, "open", end, end, end, None, None, None, None, 0, {}, None)
                problems[pid] = prob
                _event(conn, tenant_id, pid, "opened", end, None, {"metrics": sorted(by_id[i].key for i in ids)})
            else:
                prob = min(matches, key=lambda p: p.opened_at)
                for other in matches:
                    if other is prob:
                        continue
                    # Two problems turned out to be one cascade.
                    prob.members.update(other.members)
                    conn.execute(text("update problem set status = 'resolved', resolved_at = :e where id = :id"),
                                 {"e": end, "id": other.id})
                    _event(conn, tenant_id, other.id, "resolved", end, None, {"merged_into": prob.number})
                    emit(conn, tenant_id, "problem.resolved", problem=str(other.id))
                    del problems[other.id]
                    stats["resolved"] += 1
            grew = bool(ids - set(prob.members))
            for a in grp:
                prob.members[a.metric_id] = Member(a.metric_id, ts(a.onset), a.delta_pct, a.delta_abs, a.peak_z,
                                                   a.kind, a.ongoing)
                conn.execute(text("""
                    insert into problem_metric (problem_id, tenant_id, metric_id, onset, start_at, end_at, peak_z,
                                                direction, delta_pct, delta_abs, ongoing, kind)
                    values (:p, :t, :m, :on, :st, :en, :z, :d, :pct, :abs, :og, :k)
                    on conflict (problem_id, metric_id) do update set
                      onset = least(problem_metric.onset, excluded.onset), end_at = excluded.end_at,
                      peak_z = excluded.peak_z, direction = excluded.direction, delta_pct = excluded.delta_pct,
                      delta_abs = excluded.delta_abs, ongoing = excluded.ongoing, kind = excluded.kind
                """), {"p": prob.id, "t": tenant_id, "m": UUID(a.metric_id), "on": ts(a.onset), "st": ts(a.start),
                       "en": ts(a.end), "z": a.peak_z, "d": a.direction, "pct": a.delta_pct, "abs": a.delta_abs,
                       "og": a.ongoing, "k": a.kind})
            prob.updated_at = end
            if grew:
                prob.last_change_at = end
                if prob.explained_at is not None:
                    _event(conn, tenant_id, prob.id, "grew", end, None,
                           {"metrics": sorted(by_id[i].key for i in ids if i in by_id)})
            conn.execute(text("update problem set updated_at = :e, last_change_at = :lc where id = :id"),
                         {"e": end, "lc": prob.last_change_at, "id": prob.id})
            touched.add(prob.id)

        for prob in list(problems.values()):
            if prob.id not in touched and end - prob.updated_at >= timedelta(seconds=step * s.calm):
                conn.execute(text("update problem set status = 'resolved', resolved_at = :e where id = :id"),
                             {"e": end, "id": prob.id})
                _event(conn, tenant_id, prob.id, "resolved", end, None, {"auto": True})
                emit(conn, tenant_id, "problem.resolved", units=_units(prob, by_id), problem=str(prob.id))
                stats["resolved"] += 1
                continue
            due = prob.explained_at is None or prob.explained_at < prob.last_change_at or (
                prob.explained_at < prob.last_change_at + timedelta(seconds=step * s.settle) <= end)
            if due:
                first = prob.explained_at is None
                _explain(conn, tenant_id, prob, analyses, by_id, g, start, step, end, W, units, leads, s)
                emit(conn, tenant_id, "problem.opened" if first else "problem.updated", units=_units(prob, by_id),
                     problem=str(prob.id))
                stats["opened" if first else "updated"] += 1
            else:
                _update_cost(conn, prob, by_id, end, step)
            if (prob.status == "open" and prob.due_at is not None and prob.due_at <= end
                    and prob.owner_org_unit_id is not None
                    and _escalate(conn, tenant_id, prob, units, leads, end, step, s)):
                emit(conn, tenant_id, "problem.updated", units=_units(prob, by_id), problem=str(prob.id))
                stats["escalated"] += 1
    return stats


def _units(prob: OpenProblem, by_id: dict[str, Metric]) -> set[UUID]:
    return {by_id[m].org_unit_id for m in prob.members if m in by_id}


def _cost(prob: OpenProblem, by_id: dict[str, Metric], end: datetime, step: int) -> float:
    total = 0.0
    for m in prob.members.values():
        metric = by_id.get(m.metric_id)
        if metric and metric.value_per_unit > 0:
            steps = max(1, int((end - m.onset).total_seconds()) // step + 1)
            total += abs(m.delta_abs) * metric.value_per_unit * steps
    return round(total, 2)


def _update_cost(conn: Connection, prob: OpenProblem, by_id: dict[str, Metric], end: datetime, step: int) -> None:
    conn.execute(text("update problem set cost = :c where id = :id"),
                 {"c": _cost(prob, by_id, end, step), "id": prob.id})


def _explain(conn: Connection, tenant_id: UUID, prob: OpenProblem, analyses: dict[str, SeriesAnalysis],
             by_id: dict[str, Metric], g: Any, start: datetime, step: int, end: datetime, W: int,
             units: dict[UUID, Any], leads: dict[UUID, UUID | None], s: Settings) -> None:
    def rel(m: Member) -> Anomaly:
        i = max(0, int((m.onset - start).total_seconds()) // step)
        return Anomaly(m.metric_id, i, i, W - 1, m.peak_z, 1 if m.delta_pct > 0 else -1, m.delta_pct, m.delta_abs,
                       m.ongoing, m.kind)

    members = {k: rel(m) for k, m in prob.members.items() if k in g.metrics}
    if not members:
        return
    impact = {k: by_id[k].value_per_unit * abs(a.delta_abs) for k, a in members.items()}
    target = pick_target(list(members.values()), g, impact)
    ex = explain(target, analyses, members, g, W - 1, RcaConfig())
    root = ex.root_metric_id or ex.origin_metric_id
    onset_of = {k: m.onset for k, m in prob.members.items()}
    stored = {
        "target": target, "root": root, "origin": ex.origin_metric_id, "chain": ex.chain,
        "causes": [{"metric": c.metric_id, "share": round(c.share, 4), "deviation": round(c.deviation, 2),
                    "anomalous": c.anomalous,
                    "onset": onset_of[c.metric_id].isoformat() if c.metric_id in onset_of else None}
                   for c in ex.causes],
        "unexplained_share": round(ex.unexplained_share, 4), "confidence": ex.confidence.value,
        "notes": ex.notes, "method": ex.method,
    }
    focus = by_id[root or target]
    owner, owner_unit = _owner_for(units, leads, focus.org_unit_id)
    changed_owner = prob.owner_user_id != owner or prob.root != root
    due = end + timedelta(seconds=step * s.sla) if (changed_owner or prob.due_at is None) else prob.due_at
    member = prob.members.get(root or target)
    action = {"text": _action_text(conn, by_id.get(root) if root else None, focus, member,
                                   units[focus.org_unit_id].name),
              "metric": str(focus.id)}
    conn.execute(text("""
        update problem set target_metric_id = :tg, root_metric_id = :rt, confidence = :c,
          explanation = cast(:ex as jsonb), explained_at = :e, owner_user_id = :ou, owner_org_unit_id = :ouu,
          due_at = case when status = 'open' then :due else due_at end, action = cast(:act as jsonb), cost = :cost
        where id = :id
    """), {"tg": UUID(target), "rt": UUID(root) if root else None, "c": ex.confidence.value, "ex": json.dumps(stored),
           "e": end, "ou": owner, "ouu": owner_unit, "due": due, "act": json.dumps(action),
           "cost": _cost(prob, by_id, end, step), "id": prob.id})
    payload = {"root": by_id[root].key if root else None, "target": by_id[target].key,
               "confidence": ex.confidence.value}
    _event(conn, tenant_id, prob.id, "explained", end, None, payload)
    if prob.explained_at is None:
        audit.record(conn, tenant_id, Actor.system(), "problem.opened", "problem", prob.id,
                     {"number": prob.number, **payload})
    prob.explained_at, prob.root, prob.owner_user_id, prob.owner_org_unit_id, prob.due_at = (
        end, root, owner, owner_unit, due)


def _escalate(conn: Connection, tenant_id: UUID, prob: OpenProblem, units: dict[UUID, Any],
              leads: dict[UUID, UUID | None], end: datetime, step: int, s: Settings) -> bool:
    u = units.get(prob.owner_org_unit_id)
    parent = units.get(u.parent_id) if u and u.parent_id else None
    nxt = None
    while parent is not None:
        lead = leads.get(parent.id)
        if lead and lead != prob.owner_user_id:
            nxt = (lead, parent.id)
            break
        parent = units.get(parent.parent_id) if parent.parent_id else None
    if nxt is None:
        conn.execute(text("update problem set due_at = null where id = :id"), {"id": prob.id})
        prob.due_at = None
        return False
    due = end + timedelta(seconds=step * s.sla)
    conn.execute(text("""
        update problem set owner_user_id = :u, owner_org_unit_id = :o, escalation_level = escalation_level + 1,
          due_at = :due where id = :id
    """), {"u": nxt[0], "o": nxt[1], "due": due, "id": prob.id})
    _event(conn, tenant_id, prob.id, "escalated", end, None,
           {"from": str(prob.owner_user_id) if prob.owner_user_id else None, "to": str(nxt[0])})
    audit.record(conn, tenant_id, Actor.system(), "problem.escalated", "problem", prob.id,
                 {"number": prob.number, "to": str(nxt[0])})
    prob.owner_user_id, prob.owner_org_unit_id, prob.due_at = nxt[0], nxt[1], due
    return True


def _event(conn: Connection, tenant_id: UUID, problem_id: UUID, kind: str, data_at: datetime | None,
           actor_id: UUID | None, payload: dict[str, Any]) -> None:
    conn.execute(text("""
        insert into problem_event (tenant_id, problem_id, kind, data_at, actor_id, payload)
        values (:t, :p, :k, :d, :a, cast(:pl as jsonb))
    """), {"t": tenant_id, "p": problem_id, "k": kind, "d": data_at, "a": actor_id, "pl": json.dumps(payload)})


# --------------------------------------------------------------------------- reading problems

@dataclass
class Loaded:
    row: Any
    members: dict[str, Member]


def _info(conn: Connection, policy: Policy) -> dict[str, MetricInfo]:
    return {str(m.id): MetricInfo(str(m.id), m.name, m.unit, str(m.org_unit_id), policy.units[m.org_unit_id].name)
            for m in metrics_service.all_metrics(conn, include_archived=True) if m.org_unit_id in policy.units}


def _visible_fn(policy: Policy, info: dict[str, MetricInfo], permission: Permission = Permission.METRICS_VIEW):
    allowed = policy.visible_units(permission)
    return lambda mid: mid in info and UUID(info[mid].unit_id) in allowed


def _load(conn: Connection, where: str = "", params: dict[str, Any] | None = None) -> list[Loaded]:
    rows = conn.execute(text(f"select * from problem where explanation is not null {where} order by opened_at desc"),
                        params or {}).all()
    members: dict[UUID, dict[str, Member]] = {r.id: {} for r in rows}
    if rows:
        for m in conn.execute(text("select * from problem_metric where problem_id = any(cast(:ids as uuid[]))"),
                              {"ids": list(members)}):
            members[m.problem_id][str(m.metric_id)] = Member(str(m.metric_id), m.onset, m.delta_pct, m.delta_abs,
                                                             m.peak_z, m.kind, m.ongoing)
    return [Loaded(r, members[r.id]) for r in rows]


def _can_see(policy: Policy, info: dict[str, MetricInfo], p: Loaded) -> bool:
    allowed = policy.visible_units(Permission.PROBLEMS_VIEW)
    return any(mid in info and UUID(info[mid].unit_id) in allowed for mid in p.members)


def _focus_unit(p: Loaded, info: dict[str, MetricInfo]) -> UUID | None:
    mid = p.row.root_metric_id or p.row.target_metric_id
    return UUID(info[str(mid)].unit_id) if mid and str(mid) in info else None


def _can_act(policy: Policy, p: Loaded, info: dict[str, MetricInfo]) -> bool:
    unit = _focus_unit(p, info)
    return unit is not None and policy.can(Permission.PROBLEMS_ACT, unit)


def _next_action(status: str, can_act: bool, has_action: bool) -> str | None:
    if not can_act:
        return None
    return {"open": "acknowledge", "acknowledged": "approve" if has_action else "resolve",
            "actioned": "resolve"}.get(status)


def _summary(p: Loaded, policy: Policy, info: dict[str, MetricInfo], names: dict[UUID, str], user_id: UUID,
             read_only: bool) -> dict[str, Any]:
    r = p.row
    visible = _visible_fn(policy, info)
    ex = r.explanation
    root = ex.get("root")
    can_act = _can_act(policy, p, info) and not read_only
    cause = None
    if root and root in info:
        cause = {"name": info[root].name if visible(root) else None, "unit_name": info[root].unit_name,
                 "visible": visible(root), "metric_id": root if visible(root) else None}
    return {
        "id": r.id, "number": r.number, "status": r.status, "title": domain.title(ex, p.members, info, visible),
        "opened_at": r.opened_at, "updated_at": r.updated_at, "resolved_at": r.resolved_at,
        "confidence": r.confidence, "cause": cause, "cost": r.cost, "due_at": r.due_at if r.status == "open" else None,
        "owner": {"user_id": r.owner_user_id, "name": names.get(r.owner_user_id),
                  "unit_name": policy.units[r.owner_org_unit_id].name if r.owner_org_unit_id in policy.units
                  else None} if r.owner_user_id or r.owner_org_unit_id else None,
        "sandbox": r.sandbox, "can_act": can_act,
        "needs_you": r.status != "resolved" and (r.owner_user_id == user_id or can_act),
        "unit_ids": sorted({info[m].unit_id for m in p.members if m in info}),
        "trace": domain.trace(ex, p.members, info, visible, r.granularity_seconds),
    }


def list_problems(conn: Connection, policy: Policy, user_id: UUID, *, status: str | None = None,
                  unit_id: UUID | None = None, mine: bool = False, read_only: bool = False, limit: int = 200
                  ) -> list[dict[str, Any]]:
    info = _info(conn, policy)
    names = dict(conn.execute(text("select id, name from app_user")).all())
    where, params = "", {}
    if status == "active":
        where = "and status <> 'resolved'"
    elif status:
        if status not in ("open", "acknowledged", "actioned", "resolved"):
            raise Invalid("Unknown status.")
        where, params = "and status = :s", {"s": status}
    out = []
    for p in _load(conn, where, params):
        if not _can_see(policy, info, p):
            continue
        row = _summary(p, policy, info, names, user_id, read_only)
        if unit_id and str(unit_id) not in row["unit_ids"]:
            continue
        if mine and not row["needs_you"]:
            continue
        out.append(row)
        if len(out) >= limit:
            break
    return out


def _get(conn: Connection, policy: Policy, problem_id: UUID) -> tuple[Loaded, dict[str, MetricInfo]]:
    info = _info(conn, policy)
    found = _load(conn, "and id = :id", {"id": problem_id})
    if not found or not _can_see(policy, info, found[0]):
        raise NotFound("That problem does not exist.")
    return found[0], info


def problem_view(conn: Connection, policy: Policy, user_id: UUID, problem_id: UUID, *, read_only: bool = False
                 ) -> dict[str, Any]:
    p, info = _get(conn, policy, problem_id)
    return _detail(conn, policy, user_id, p, info, read_only)


def _detail(conn: Connection, policy: Policy, user_id: UUID, p: Loaded, info: dict[str, MetricInfo],
            read_only: bool) -> dict[str, Any]:
    r = p.row
    names = dict(conn.execute(text("select id, name from app_user")).all())
    visible = _visible_fn(policy, info)
    ex = r.explanation
    owner_name = names.get(r.owner_user_id)
    ev = domain.evidence(ex, p.members, info, visible, owner_name)
    out = _summary(p, policy, info, names, user_id, read_only)
    focus_visible = bool(r.root_metric_id or r.target_metric_id) and visible(str(r.root_metric_id or
                                                                                 r.target_metric_id))
    events = conn.execute(text("""
        select at, data_at, kind, actor_id, payload from problem_event where problem_id = :p order by at, kind
    """), {"p": r.id}).all()
    root = ex.get("root")
    outside = None
    if root and root in info and not visible(root):
        lead = conn.execute(text("select lead_user_id from org_unit where id = :u"),
                            {"u": UUID(info[root].unit_id)}).scalar()
        outside = {"unit_name": info[root].unit_name, "lead_name": names.get(lead)}
    out.update({
        "narrative": domain.narrative(ev), "narrative_source": "template",
        "confidence_reason": domain.confidence_reason(ex),
        "contributions": ev["contributions"], "unexplained_pct": ev["unexplained_pct"],
        "metrics": [{"id": m.metric_id, "name": info[m.metric_id].name, "unit": info[m.metric_id].unit,
                     "unit_name": info[m.metric_id].unit_name, "onset": m.onset, "delta_pct": round(m.delta_pct, 1),
                     "z": round(m.peak_z, 1), "kind": m.kind,
                     "role": "cause" if m.metric_id == root else "noticed" if m.metric_id == ex["target"]
                     else "affected"}
                    for m in sorted(p.members.values(), key=lambda m: m.onset) if visible(m.metric_id)],
        "hidden_metrics": sum(1 for m in p.members if not visible(m)),
        "target_metric_id": ex["target"] if visible(ex["target"]) else None,
        "root_metric_id": root if root and visible(root) else None,
        "action": r.action if r.action and focus_visible else None,
        "next_action": _next_action(r.status, out["can_act"], bool(r.action and focus_visible)),
        "escalation_level": r.escalation_level, "granularity_seconds": r.granularity_seconds,
        "outside_scope": outside,
        "timeline": [{"at": e.at, "data_at": e.data_at, "kind": e.kind,
                      "actor": names.get(e.actor_id) if e.actor_id else None,
                      "detail": _event_detail(e.kind, e.payload, names)} for e in events],
    })
    return out


def _event_detail(kind: str, payload: dict[str, Any], names: dict[UUID, str]) -> str | None:
    if kind == "escalated" and payload.get("to"):
        return f"Escalated to {names.get(UUID(payload['to']), 'the next lead')}"
    if kind == "action_approved" and payload.get("note"):
        return payload["note"]
    if kind == "feedback":
        return {"correct": "The cause was right", "wrong": "The cause was wrong",
                "partial": "The cause was partly right"}.get(payload.get("verdict", ""))
    if kind == "resolved" and payload.get("merged_into"):
        return f"Merged into problem {payload['merged_into']}"
    if kind == "resolved" and payload.get("auto"):
        return "Back within the normal range"
    return None


def _act(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID) -> tuple[Loaded, dict]:
    p, info = _get(conn, policy, problem_id)
    if not _can_act(policy, p, info):
        raise Forbidden("You can't act on this problem. Its owner's department can.")
    return p, info


def _done(conn: Connection, tenant_id: UUID, p: Loaded, info: dict[str, MetricInfo]) -> None:
    emit(conn, tenant_id, "problem.updated", units={UUID(info[m].unit_id) for m in p.members if m in info},
         problem=str(p.row.id))


def acknowledge(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID) -> None:
    p, info = _act(conn, tenant_id, policy, actor, problem_id)
    if p.row.status != "open":
        raise Conflict("Only open problems can be acknowledged.")
    conn.execute(text("update problem set status = 'acknowledged', due_at = null where id = :id"), {"id": p.row.id})
    _event(conn, tenant_id, p.row.id, "acknowledged", None, actor.id, {})
    audit.record(conn, tenant_id, actor, "problem.acknowledged", "problem", p.row.id, {"number": p.row.number})
    _done(conn, tenant_id, p, info)


def approve(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID, note: str) -> None:
    p, info = _act(conn, tenant_id, policy, actor, problem_id)
    if p.row.status not in ("open", "acknowledged"):
        raise Conflict("The action can be approved only before it is resolved.")
    if not p.row.action:
        raise Conflict("This problem has no recommended action.")
    conn.execute(text("update problem set status = 'actioned', due_at = null where id = :id"), {"id": p.row.id})
    _event(conn, tenant_id, p.row.id, "action_approved", None, actor.id, {"note": note[:500]})
    audit.record(conn, tenant_id, actor, "problem.action_approved", "problem", p.row.id,
                 {"number": p.row.number, "note": note[:500]})
    _done(conn, tenant_id, p, info)


def resolve(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID) -> None:
    p, info = _act(conn, tenant_id, policy, actor, problem_id)
    if p.row.status == "resolved":
        return
    conn.execute(text("""
        update problem set status = 'resolved', resolved_at = updated_at, resolved_by = :u, due_at = null where id = :id
    """), {"u": actor.id, "id": p.row.id})
    _event(conn, tenant_id, p.row.id, "resolved", None, actor.id, {})
    audit.record(conn, tenant_id, actor, "problem.resolved", "problem", p.row.id, {"number": p.row.number})
    emit(conn, tenant_id, "problem.resolved", units={UUID(info[m].unit_id) for m in p.members if m in info},
         problem=str(p.row.id))


def feedback(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID, verdict: str,
             note: str) -> None:
    p, info = _get(conn, policy, problem_id)
    if verdict not in ("correct", "wrong", "partial"):
        raise Invalid("Choose whether the cause was right, wrong or partly right.")
    _event(conn, tenant_id, p.row.id, "feedback", None, actor.id, {"verdict": verdict, "note": note[:500]})
    audit.record(conn, tenant_id, actor, "problem.feedback", "problem", p.row.id,
                 {"number": p.row.number, "verdict": verdict})


def compare(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, problem_id: UUID, user_ids: list[UUID]
            ) -> list[dict[str, Any]]:
    """The same problem as other members see it, side by side. Admins only; audited."""
    if not policy.can(Permission.MEMBERS_MANAGE):
        raise Forbidden("Only admins can compare what people see.")
    found = _load(conn, "and id = :id", {"id": problem_id})
    if not found:
        raise NotFound("That problem does not exist.")
    names = dict(conn.execute(text("select id, name from app_user")).all())
    out = []
    for uid in user_ids[:4]:
        if uid not in names:
            raise NotFound("That person does not exist.")
        other = access_service.policy_for(conn, uid)
        info = _info(conn, other)
        visible = _can_see(other, info, found[0])
        out.append({"user": {"id": uid, "name": names[uid]}, "visible": visible,
                    "problem": _detail(conn, other, uid, found[0], info, True) if visible else None,
                    "can_act": visible and _can_act(other, found[0], info)})
    audit.record(conn, tenant_id, actor, "problem.compared", "problem", problem_id,
                 {"users": [str(u) for u in user_ids[:4]]})
    return out


def explanation_for(conn: Connection, policy: Policy, problem_id: UUID) -> dict[str, Any]:
    p, _ = _get(conn, policy, problem_id)
    return dict(p.row.explanation)


def open_problem_units(conn: Connection) -> dict[UUID, str]:
    """metric id -> 'cause' | 'affected' for metrics in open problems (cause wins)."""
    out: dict[UUID, str] = {}
    for p in _load(conn, "and status <> 'resolved'"):
        root = p.row.explanation.get("root")
        for mid in p.members:
            role = "cause" if mid == root else "affected"
            if out.get(UUID(mid)) != "cause":
                out[UUID(mid)] = role
    return out


def chains(conn: Connection) -> list[list[str]]:
    return [p.row.explanation.get("chain", []) for p in _load(conn, "and status <> 'resolved'")]


def replace_member(m: Member, **changes: Any) -> Member:
    return replace(m, **changes)
