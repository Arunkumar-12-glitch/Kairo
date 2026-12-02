"""Application layer: wires ingest -> detect -> group -> explain -> act, with permission checks
on every use case and viewer-scoped views for every outbound payload."""
from __future__ import annotations

import time
from dataclasses import dataclass, replace
from typing import Any, Callable

import numpy as np

from kairo.adapters.events import Event, EventBus
from kairo.adapters.simulator import Fault, Simulator
from kairo.application.template import Scenario
from kairo.core.access import User, can, has_capability_anywhere, in_scope
from kairo.core.actions import Owner, RecommendedAction, escalate, find_owner, pick_playbook, render_action
from kairo.core.audit import AuditLog
from kairo.core.detection import Anomaly, DetectionParams, SeriesAnalysis, analyze_series, find_anomalies
from kairo.core.explain import Explainer, build_evidence, narrate
from kairo.core.incidents import Incident, group_anomalies, pick_target
from kairo.core.rca import RcaConfig, explain
from kairo.core.types import Capability, IncidentStatus
from kairo.core.validation import Suggestion, validate_edges


class PermissionDenied(Exception):
    pass


class NotFound(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    real: User
    acting_as: User | None = None

    @property
    def effective(self) -> User:
        return self.acting_as or self.real


@dataclass
class Settings:
    window: int = 240          # ticks of history analysed per detection run
    group_window: int = 12     # onsets this close (and graph-related) form one incident
    sla_ticks: int = 30
    settle: int = 3            # re-explain this many ticks after the last membership change
    calm: int = 10             # quiet ticks before an incident auto-resolves
    detect_every: int = 1


class Platform:
    def __init__(
        self,
        scenario: Scenario,
        store: Any,
        source: Simulator,
        explainer: Explainer | None = None,
        bus: EventBus | None = None,
        settings: Settings | None = None,
        now_fn: Callable[[], float] = time.time,
    ) -> None:
        self.sc, self.store, self.source = scenario, store, source
        self.explainer, self.bus = explainer, bus or EventBus()
        self.cfg = settings or Settings()
        self.params = DetectionParams(period=scenario.period)
        self.rca_cfg = RcaConfig()
        self.now_fn = now_fn
        self.audit = AuditLog()
        self.incidents: dict[str, Incident] = {}
        self.feedback: list[dict[str, Any]] = []
        self.suggestions: list[Suggestion] = []
        self.tick = -1
        self._seq = 0
        self._users = {u.id: u for u in scenario.users}
        self._all_names = [m.name for m in scenario.graph.metrics.values()]

    # ---------------------------------------------------------------- lifecycle
    @property
    def graph(self):  # noqa: ANN201
        return self.sc.graph

    @property
    def tree(self):  # noqa: ANN201
        return self.sc.tree

    def user(self, user_id: str) -> User:
        if user_id not in self._users:
            raise NotFound(user_id)
        return self._users[user_id]

    def bootstrap(self) -> None:
        """Load history without raising incidents, then validate declared edges against it."""
        n = self.sc.history_ticks
        rows = []
        series = self.source.series()
        for m, arr in series.items():
            rows.extend((m, t, float(arr[t])) for t in range(n))
        self.store.append(rows)
        self.tick = n - 1
        data = self.store.window(list(self.graph.metrics), 0, self.tick)
        resid = {m: analyze_series(v, self.params).residual for m, v in data.items()}
        self.suggestions = validate_edges(self.graph, resid)
        self._audit("system", "platform.bootstrap", "platform", "0", {"history_ticks": n})

    def advance(self, n: int = 1, detect: bool = True) -> None:
        for _ in range(n):
            self.tick += 1
            vals = self.source.values_at(self.tick)
            self.store.append((m, self.tick, v) for m, v in vals.items())
            self.bus.publish("metrics.updated", data={"tick": self.tick, "values": vals})
            if detect and self.tick % self.cfg.detect_every == 0:
                self.detect()
            if detect:
                self.escalate_overdue()

    def inject(self, scenario: str) -> Fault:
        spec = self.sc.faults[scenario]
        f = Fault(spec["node"], spec["shift_sigma"], self.tick + 1)
        self.source.inject(f)
        self._audit("system", "sim.inject", "scenario", scenario, {"at_tick": f.at_tick})
        return f

    # ---------------------------------------------------------------- detection
    def detect(self) -> None:
        now = self.tick
        start = max(0, now - self.cfg.window + 1)
        ids = list(self.graph.metrics)
        data = self.store.window(ids, start, now)
        analyses: dict[str, SeriesAnalysis] = {}
        found: dict[str, list[Anomaly]] = {}
        for m in ids:
            p = self.params.with_min_delta(self.graph.metrics[m].min_delta_pct)
            analyses[m] = analyze_series(data[m], p)
            found[m] = find_anomalies(m, analyses[m], p, offset=start)
        active = [a for lst in found.values() for a in lst if a.end >= now - self.params.n]
        touched: set[str] = set()
        for group in group_anomalies(active, self.graph, self.cfg.group_window):
            inc = self._attach(group, now)
            touched.add(inc.id)
        for inc in list(self.incidents.values()):
            if inc.status == IncidentStatus.RESOLVED:
                continue
            if inc.id not in touched:
                inc.quiet_ticks += 1
                if inc.quiet_ticks >= self.cfg.calm:
                    inc.status = IncidentStatus.RESOLVED
                    self._audit("system", "incident.auto_resolved", "incident", inc.id, {"tick": now})
                    self.bus.publish("incident.resolved", ref=inc.id)
                    continue
            if self._explain_due(inc, now):
                self._explain(inc, analyses, start, now)

    def _attach(self, group: list[Anomaly], now: int) -> Incident:
        ids = {a.metric_id for a in group}
        open_incs = [i for i in self.incidents.values() if i.status != IncidentStatus.RESOLVED]
        matches = [
            i for i in open_incs
            if i.metric_ids & ids or any(
                abs(a.onset - b.onset) <= self.cfg.group_window and self.graph.related(a.metric_id, b.metric_id)
                for a in group for b in i.anomalies.values()
            )
        ]
        if not matches:
            self._seq += 1
            inc = Incident(f"INC-{self._seq:04d}", now, now, {}, last_change_tick=now)
            self.incidents[inc.id] = inc
            new = True
        else:
            inc = min(matches, key=lambda i: i.opened_tick)
            for other in matches:
                if other is not inc:  # two incidents turned out to be one cascade
                    inc.anomalies.update(other.anomalies)
                    other.status = IncidentStatus.RESOLVED
                    self._audit("system", "incident.merged", "incident", other.id, {"into": inc.id})
                    self.bus.publish("incident.resolved", ref=other.id)
            new = False
        grew = bool(ids - inc.metric_ids)
        for a in group:
            inc.anomalies[a.metric_id] = a
        inc.updated_tick, inc.quiet_ticks = now, 0
        if grew:
            inc.last_change_tick = now
        if new:
            self._audit("system", "incident.opened", "incident", inc.id, {"metrics": sorted(ids), "tick": now})
        return inc

    def _explain_due(self, inc: Incident, now: int) -> bool:
        if inc.status == IncidentStatus.RESOLVED:
            return False
        c = self.cfg
        return inc.explained_at < inc.last_change_tick or (inc.explained_at < inc.last_change_tick + c.settle <= now)

    def _explain(self, inc: Incident, analyses: dict[str, SeriesAnalysis], start: int, now: int) -> None:
        g = self.graph
        rel = {m: replace(a, onset=max(0, a.onset - start), start=max(0, a.start - start),
                          end=max(0, a.end - start)) for m, a in inc.anomalies.items()}
        impact = {m: g.metrics[m].value_per_unit * abs(a.delta_abs) for m, a in inc.anomalies.items()}
        target = pick_target(list(inc.anomalies.values()), g, impact)
        first = inc.explanation is None
        prev_root = inc.explanation.root_metric_id if inc.explanation else None
        inc.explanation = explain(target, analyses, rel, g, now - start, self.rca_cfg)
        inc.explained_at = now
        ex = inc.explanation
        focus = ex.root_metric_id or target
        fa = inc.anomalies.get(focus)
        direction = ("up" if fa.direction > 0 else "down") if fa else None
        pb = pick_playbook(self.sc.playbooks, ex.root_metric_id, direction)
        if pb and fa:
            m = g.metrics[focus]
            text = render_action(pb, {"root_name": m.name, "root_delta_pct": f"{abs(fa.delta_pct):.0f}",
                                      "unit": m.unit, "target_name": g.metrics[target].name})
            inc.action = RecommendedAction(pb.id, text, pb.capability, sum(impact.values()))
        if inc.owner is None or ex.root_metric_id != prev_root:
            owner = find_owner(g.metrics[focus].org_node_id, self.sc.users, self.tree)
            if owner and owner != inc.owner:
                inc.owner = owner
                inc.sla_due_tick = now + self.cfg.sla_ticks
                self._audit("system", "incident.assigned", "incident", inc.id,
                            {"owner": owner.user_id, "org_node": owner.org_node_id})
        self._audit("system", "incident.explained", "incident", inc.id,
                    {"root": ex.root_metric_id, "confidence": ex.confidence.value, "target": target,
                     "shares": {c.metric_id: round(c.share, 3) for c in ex.causes[:5]}})
        self.bus.publish("incident.opened" if first else "incident.updated", ref=inc.id)

    def escalate_overdue(self) -> None:
        for inc in self.incidents.values():
            if inc.status != IncidentStatus.OPEN or inc.owner is None or inc.sla_due_tick is None:
                continue
            if self.tick < inc.sla_due_tick:
                continue
            nxt = escalate(inc.owner, self.sc.users, self.tree)
            if nxt is None:
                inc.sla_due_tick = None
                continue
            inc.escalations.append(f"{inc.owner.user_id}->{nxt.user_id}")
            self._audit("system", "incident.escalated", "incident", inc.id,
                        {"from": inc.owner.user_id, "to": nxt.user_id})
            inc.owner, inc.sla_due_tick = nxt, self.tick + self.cfg.sla_ticks
            self.bus.publish("incident.escalated", ref=inc.id)

    # ---------------------------------------------------------------- permissions
    def _visible_metric(self, user: User, mid: str) -> bool:
        return in_scope(user, self.graph.metrics[mid].org_node_id, self.tree)

    def _can_see(self, user: User, inc: Incident) -> bool:
        return any(self._visible_metric(user, m) for m in inc.metric_ids)

    def _focus_node(self, inc: Incident) -> str:
        ex = inc.explanation
        mid = (ex.root_metric_id or ex.target_id) if ex else next(iter(inc.metric_ids))
        return self.graph.metrics[mid].org_node_id

    def _require_incident(self, p: Principal, incident_id: str) -> Incident:
        inc = self.incidents.get(incident_id)
        if inc is None or not self._can_see(p.effective, inc):
            raise NotFound(incident_id)  # do not reveal that out-of-scope incidents exist
        return inc

    def _require_actor(self, p: Principal, inc: Incident) -> None:
        if p.acting_as is not None:
            raise PermissionDenied("View As is read-only")
        if not can(p.real, Capability.APPROVE_ACTION, self._focus_node(inc), self.tree):
            raise PermissionDenied("approve_action required at the incident's owning unit")

    # ---------------------------------------------------------------- use cases
    def list_incidents(self, p: Principal, status: str | None = None) -> list[dict[str, Any]]:
        u = p.effective
        out = [self.incident_view(i, u) for i in self.incidents.values()
               if self._can_see(u, i) and (status is None or i.status.value == status) and i.explanation]
        return sorted(out, key=lambda v: -v["opened_tick"])

    def get_incident(self, p: Principal, incident_id: str) -> dict[str, Any]:
        inc = self._require_incident(p, incident_id)
        return self.incident_view(inc, p.effective)

    def acknowledge(self, p: Principal, incident_id: str) -> dict[str, Any]:
        inc = self._require_incident(p, incident_id)
        self._require_actor(p, inc)
        if inc.status == IncidentStatus.OPEN:
            inc.status = IncidentStatus.ACKNOWLEDGED
            self._audit(p.real.id, "incident.acknowledged", "incident", inc.id, {})
            self.bus.publish("incident.updated", ref=inc.id)
        return self.incident_view(inc, p.effective)

    def approve_action(self, p: Principal, incident_id: str, note: str = "") -> dict[str, Any]:
        inc = self._require_incident(p, incident_id)
        self._require_actor(p, inc)
        if inc.action is None:
            raise PermissionDenied("no recommended action on this incident")
        inc.status, inc.approved_by = IncidentStatus.ACTIONED, p.real.id
        self._audit(p.real.id, "incident.action_approved", "incident", inc.id,
                    {"playbook": inc.action.playbook_id, "note": note})
        self.bus.publish("incident.updated", ref=inc.id)
        return self.incident_view(inc, p.effective)

    def submit_feedback(self, p: Principal, incident_id: str, verdict: str, true_cause: str | None = None) -> None:
        inc = self._require_incident(p, incident_id)
        if verdict not in ("correct", "wrong", "partial"):
            raise ValueError("verdict must be correct|wrong|partial")
        self.feedback.append({"incident": inc.id, "user": p.real.id, "verdict": verdict, "true_cause": true_cause})
        self._audit(p.real.id, "incident.feedback", "incident", inc.id, {"verdict": verdict, "true_cause": true_cause},
                    acting_as=p.acting_as)

    def start_view_as(self, p: Principal, target_user_id: str) -> Principal:
        if p.acting_as is not None or not has_capability_anywhere(p.real, Capability.ADMIN):
            raise PermissionDenied("admin only")
        target = self.user(target_user_id)
        self._audit(p.real.id, "view_as.start", "user", target.id, {}, acting_as=target)
        return Principal(p.real, target)

    def compare_views(self, p: Principal, incident_id: str) -> list[dict[str, Any]]:
        """The same incident as every account would see it, side by side. Admin only, and audited."""
        if p.acting_as is not None or not has_capability_anywhere(p.real, Capability.ADMIN):
            raise PermissionDenied("admin only")
        inc = self.incidents.get(incident_id)
        if inc is None or inc.explanation is None:
            raise NotFound(incident_id)
        self._audit(p.real.id, "view_as.compare", "incident", incident_id, {})
        return [{
            "user": {"id": u.id, "name": u.name},
            "visible": self._can_see(u, inc),
            "incident": self.incident_view(inc, u) if self._can_see(u, inc) else None,
            "can_act": self._can_see(u, inc) and inc.owner is not None and can(
                u, Capability.APPROVE_ACTION, self._focus_node(inc), self.tree),
        } for u in self.sc.users]

    def end_view_as(self, p: Principal) -> Principal:
        if p.acting_as is not None:
            self._audit(p.real.id, "view_as.end", "user", p.acting_as.id, {}, acting_as=p.acting_as)
        return Principal(p.real)

    def graph_view(self, p: Principal) -> dict[str, Any]:
        u = p.effective
        vis = {m for m in self.graph.metrics if self._visible_metric(u, m)}
        return {
            "nodes": [{"id": m, "name": x.name, "unit": x.unit, "org_node": x.org_node_id,
                       "org_name": self.tree.get(x.org_node_id).name}
                      for m, x in self.graph.metrics.items() if m in vis],
            "edges": [{"from": e.src, "to": e.dst, "lag": [e.lag_min, e.lag_max], "status": e.status.value,
                       "provenance": e.provenance.value, "validation": e.validation.value}
                      for e in self.graph.edges if e.src in vis and e.dst in vis],
            "hidden_nodes": len(self.graph.metrics) - len(vis),
        }

    def series(self, p: Principal, metric_id: str, last: int = 120) -> dict[str, Any]:
        if metric_id not in self.graph.metrics or not self._visible_metric(p.effective, metric_id):
            raise NotFound(metric_id)
        start = max(0, self.tick - last + 1)
        arr = self.store.window([metric_id], start, self.tick)[metric_id]
        return {"metric": metric_id, "start": start, "values": [None if np.isnan(v) else float(v) for v in arr]}

    def audit_view(self, p: Principal) -> list[dict[str, Any]]:
        if p.acting_as is not None or not can(p.real, Capability.EXPORT, self.tree.nodes()[0].id, self.tree):
            raise PermissionDenied("export capability required")
        return [e.__dict__ for e in self.audit.entries]

    # ------------------------------------------------- people and clients
    def _open_incidents(self) -> list[Incident]:
        return [i for i in self.incidents.values() if i.status != IncidentStatus.RESOLVED and i.explanation]

    def clients_view(self, p: Principal) -> dict[str, Any]:
        """Customer accounts in scope: revenue over the last two days and anything putting them at risk."""
        u = p.effective
        emp = {e.id: e.name for e in self.sc.employees}
        day = self.tick // self.sc.period + 1
        rev_id = "revenue" if "revenue" in self.graph.metrics and self._visible_metric(u, "revenue") else None
        rev = (self.store.window([rev_id], max(0, self.tick - 2 * self.sc.period + 1), self.tick)[rev_id]
               if rev_id else None)
        out = []
        for c in self.sc.clients:
            if not in_scope(u, c.org_node_id, self.tree):
                continue
            risk = next((i for i in self._open_incidents()
                         if any(self.tree.contains(c.org_node_id, self.graph.metrics[m].org_node_id)
                                for m in i.metric_ids)), None)
            days_left = c.renewal_day - day if c.renewal_day is not None else None
            row: dict[str, Any] = {
                "id": c.id, "name": c.name, "segment": c.segment, "region": c.region, "since": c.since,
                "share_pct": round(100 * c.share, 1),
                "account_manager": ({"id": c.account_manager_id, "name": emp[c.account_manager_id]}
                                    if c.account_manager_id in emp else None),
                "renewal_in_days": days_left if days_left is not None and days_left >= 0 else None,
                "status": "at_risk" if risk else "renewal" if days_left is not None and 0 <= days_left <= 3
                          else "healthy",
                "risk": (f"Affected by the open {self.graph.metrics[risk.explanation.target_id].name.lower()} problem"
                         if risk and risk.explanation else None),
            }
            if rev is not None:
                # Accounts do not move in lockstep: each gets its own slow, deterministic ordering rhythm
                # on top of its share of company revenue.
                phase = sum(map(ord, c.id)) % 97
                t0 = self.tick - len(rev) + 1
                series = [None if np.isnan(v) else
                          round(float(v) * c.share * (1 + 0.05 * np.sin((t0 + k + phase) / (9 + phase % 7))), 2)
                          for k, v in enumerate(rev)]
                half = self.sc.period
                last = [v for v in series[-half:] if v is not None]
                prev = [v for v in series[:-half] if v is not None]
                row["revenue_24h"] = round(sum(last), 2)
                row["change_pct"] = round(100 * (sum(last) / sum(prev) - 1), 1) if prev and sum(prev) else None
                row["trend"] = series
            out.append(row)
        return {"clients": out, "hidden": len(self.sc.clients) - len(out)}

    def users_view(self, p: Principal) -> list[dict[str, Any]]:
        """Admin view of sign-in accounts and exactly what each one can see and do."""
        if not has_capability_anywhere(p.real, Capability.ADMIN):
            raise PermissionDenied("admin only")
        emp = {e.user_id: e for e in self.sc.employees if e.user_id}
        return [{
            "id": x.id, "name": x.name,
            "employee": ({"id": emp[x.id].id, "name": emp[x.id].name, "title": emp[x.id].title}
                         if x.id in emp else None),
            "grants": [{"role": g.role.name, "org_node": g.org_node_id, "org_name": self.tree.get(g.org_node_id).name,
                        "capabilities": sorted(c.value for c in g.role.capabilities)} for g in x.grants],
        } for x in self.sc.users]

    # ---------------------------------------------------------------- views
    def incident_view(self, inc: Incident, viewer: User) -> dict[str, Any]:
        ex = inc.explanation
        assert ex is not None
        owner_name = self._users[inc.owner.user_id].name if inc.owner else None
        ev = build_evidence(inc, self.graph, self.tree, viewer, owner_name)
        text, source = narrate(self.explainer, ev, self._all_names)
        focus_visible = self._visible_metric(viewer, ex.root_metric_id or ex.target_id)
        metrics = [{"id": m, "name": self.graph.metrics[m].name, "onset": a.onset, "z": round(a.peak_z, 1),
                    "delta_pct": round(a.delta_pct, 1), "kind": a.kind}
                   for m, a in inc.anomalies.items() if self._visible_metric(viewer, m)]
        return {
            "id": inc.id, "status": inc.status.value, "opened_tick": inc.opened_tick,
            "updated_tick": inc.updated_tick, "confidence": ex.confidence.value,
            "narrative": text, "narrative_source": source, "evidence": ev, "metrics": metrics,
            "action": ({"text": inc.action.text, "est_impact_per_tick": round(inc.action.est_impact_per_tick, 1),
                        "playbook": inc.action.playbook_id}
                       if inc.action and focus_visible else None),
            "owner": ({"user": owner_name, "org_node": self.tree.get(inc.owner.org_node_id).name}
                      if inc.owner else None),
            "escalations": len(inc.escalations),
            "sla_due_tick": inc.sla_due_tick,
        }

    def snapshot(self, viewer: User) -> dict[str, Any]:
        vals = self.source.values_at(self.tick) if self.tick >= 0 else {}
        return {
            "tick": self.tick,
            "values": {m: v for m, v in vals.items() if self._visible_metric(viewer, m)},
            "incidents": [self.incident_view(i, viewer) for i in self.incidents.values()
                          if self._can_see(viewer, i) and i.explanation and i.status != IncidentStatus.RESOLVED],
        }

    def event_for(self, viewer: User, ev: Event) -> dict[str, Any] | None:
        """Per-viewer transform used by the SSE stream: filters and redacts, or returns None."""
        if ev.type == "metrics.updated":
            vals = {m: v for m, v in ev.data["values"].items() if self._visible_metric(viewer, m)}
            return {"tick": ev.data["tick"], "values": vals}
        inc = self.incidents.get(ev.ref or "")
        if inc is None or inc.explanation is None or not self._can_see(viewer, inc):
            return None
        return self.incident_view(inc, viewer)

    # ---------------------------------------------------------------- audit helper
    def _audit(self, actor: str, verb: str, otype: str, oid: str, payload: dict[str, Any],
               acting_as: User | None = None) -> None:
        self.audit.append(ts=self.now_fn(), actor_id=actor, verb=verb, object_type=otype, object_id=oid,
                          payload=payload, acting_as_id=acting_as.id if acting_as else None)
