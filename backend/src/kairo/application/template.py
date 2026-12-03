"""Workspace definitions: load a company template from YAML, or build one from an uploaded table.

A template describes one business: its org tree, roles and people, its metrics and how they connect,
playbooks, and where its data comes from (the simulator for demo companies, recorded data for
uploads). Nothing in the engine is specific to any sector; everything sector-specific lives here.
"""
from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from kairo.adapters.replay import ReplaySource
from kairo.adapters.simulator import NodeSpec, Simulator
from kairo.application.security import hash_password
from kairo.core.access import Grant, OrgTree, Role, User
from kairo.core.actions import Playbook
from kairo.core.graph import Edge, Metric, MetricGraph
from kairo.core.types import Capability

TEMPLATES_DIR = Path(__file__).resolve().parents[4] / "data" / "templates"
DEFAULT_TEMPLATE = TEMPLATES_DIR / "supply_chain.yaml"

STANDARD_ROLES = {
    "owner": frozenset(Capability),
    "manager": frozenset({Capability.VIEW, Capability.EDIT_PARAMS, Capability.APPROVE_ACTION}),
    "analyst": frozenset({Capability.VIEW}),
}


@functools.lru_cache(maxsize=32)
def _template_hash(plaintext: str) -> str:
    # Demo templates keep their (public) demo password in plain text; hash it once per process.
    return hash_password(plaintext)


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    title: str
    org_node_id: str
    manager_id: str | None = None
    user_id: str | None = None
    status: str = "active"
    location: str = ""
    joined: int | None = None


@dataclass(frozen=True)
class Client:
    id: str
    name: str
    segment: str
    region: str
    org_node_id: str
    account_manager_id: str | None
    share: float
    since: int | None = None
    renewal_day: int | None = None


@dataclass(frozen=True)
class TimeAxis:
    """How a tick maps to real time: business hours for simulated companies, real timestamps for data."""
    step_seconds: int = 3600
    start: datetime | None = None   # None: label ticks as business days and hours


@dataclass
class Scenario:
    tree: OrgTree
    users: list[User]
    passwords: dict[str, str]           # user id -> scrypt hash; users without one cannot sign in
    graph: MetricGraph
    playbooks: list[Playbook]
    sim_nodes: list[NodeSpec]
    period: int
    history_ticks: int
    faults: dict[str, dict[str, Any]]
    name: str
    employees: list[Employee] = field(default_factory=list)
    clients: list[Client] = field(default_factory=list)
    description: str = ""
    sector: str = ""
    time: TimeAxis = field(default_factory=TimeAxis)
    replay: dict[str, np.ndarray] | None = None
    currency: str = "USD"

    @property
    def simulated(self) -> bool:
        return self.replay is None

    def simulator(self, seed: int = 7, horizon: int = 1500) -> Simulator:
        return Simulator(self.sim_nodes, period=self.period, horizon=horizon, seed=seed)

    def make_source(self, seed: int = 7) -> Simulator | ReplaySource:
        return self.simulator(seed=seed) if self.replay is None else ReplaySource(self.replay)


def load_template(path: Path | str = DEFAULT_TEMPLATE) -> Scenario:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    tree = OrgTree()
    for o in raw["org"]:
        tree.add(o["id"], o["name"], o.get("parent"))
    roles = {name: Role(name, frozenset(Capability(c) for c in caps)) for name, caps in raw["roles"].items()}
    users, passwords = [], {}
    for u in raw["users"]:
        users.append(User(u["id"], u["name"], tuple(Grant(roles[g["role"]], g["org"]) for g in u["grants"])))
        if u.get("password_hash"):
            passwords[u["id"]] = u["password_hash"]
        elif u.get("password"):
            passwords[u["id"]] = _template_hash(str(u["password"]))
    graph = MetricGraph()
    sim: dict[str, NodeSpec] = {}
    for m in raw["metrics"]:
        graph.add_metric(Metric(m["id"], m["name"], m["org"], m.get("unit", ""), m.get("value_per_unit", 0.0),
                                m.get("min_delta_pct", 5.0)))
        s = m["sim"]
        sim[m["id"]] = NodeSpec(m["id"], s["intercept"], s["noise_sd"], s.get("season_amp", 0.0))
    for e in raw["edges"]:
        lag = e["lag"]
        lo, hi = (lag, lag) if isinstance(lag, int) else lag
        if e.get("declared", True):  # undeclared links exist in the simulated world only, for Kairo to find
            graph.add_edge(Edge(e["from"], e["to"], lo, hi))
        sim[e["to"]].parents.append((e["from"], e["coef"], lo))
    pbs = [Playbook(p["id"], p["match"], p["action"], Capability(p.get("capability", "approve_action")))
           for p in raw["playbooks"]]
    employees = [Employee(e["id"], e["name"], e["title"], e["org"], e.get("manager"), e.get("user"),
                          e.get("status", "active"), e.get("location", ""), e.get("joined"))
                 for e in raw.get("employees", [])]
    clients = [Client(c["id"], c["name"], c["segment"], c["region"], c["org"], c.get("account_manager"),
                      float(c["share"]), c.get("since"), c.get("renewal_day"))
               for c in raw.get("clients", [])]
    for e in employees:
        tree.get(e.org_node_id)  # unknown org fails loudly at load time
    for c in clients:
        tree.get(c.org_node_id)
    return Scenario(tree, users, passwords, graph, pbs, list(sim.values()), raw["period"],
                    raw["history_ticks"], raw.get("scenarios", {}), raw["name"], employees, clients,
                    raw.get("description", ""), raw.get("sector", ""), currency=raw.get("currency", "USD"))


def slug(text: str, taken: set[str] | None = None) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:40] or "x"
    out, n = base, 2
    while taken is not None and out in taken:
        out, n = f"{base}_{n}", n + 1
    if taken is not None:
        taken.add(out)
    return out


_MONEY = re.compile(r"(\$|€|£|₹|usd|eur|gbp|revenue|sales|cost|spend|mrr|arr|income|profit|price|gmv)", re.I)
_PCT = re.compile(r"(%|percent|rate|ratio|share)", re.I)


def guess_unit(column: str) -> str:
    if _MONEY.search(column):
        return "USD"
    if _PCT.search(column):
        return "%"
    return ""


def scenario_from_table(
    table: Any, *, company: str, departments: dict[str, str], owner_name: str, password_hash: str,
    money_column: str | None = None, history_fraction: float = 0.7,
) -> Scenario:
    """Build a workspace from a parsed table. ``departments`` maps column name -> department name;
    columns left out are not monitored. The uploader becomes the owner. Every department gets a lead
    and an analyst account with no password: they cannot sign in, but the owner can view as them, and
    problems are routed to them."""
    used = {c: d.strip() for c, d in departments.items() if d and d.strip() and c in table.values}
    if not used:
        raise ValueError("assign at least one column to a department")
    tree = OrgTree()
    taken: set[str] = set()
    root = slug(company, taken)
    tree.add(root, company.strip() or "My company")
    dept_ids: dict[str, str] = {}
    for d in sorted(set(used.values())):
        dept_ids[d] = slug(d, taken)
        tree.add(dept_ids[d], d, root)
    roles = {k: Role(k, v) for k, v in STANDARD_ROLES.items()}
    owner = User("owner", f"{owner_name.strip() or 'Owner'} (Owner)", (Grant(roles["owner"], root),))
    users = [owner]
    for d, nid in dept_ids.items():
        users.append(User(f"{nid}_lead", f"{d} lead ({d} manager)", (Grant(roles["manager"], nid),)))
        users.append(User(f"{nid}_analyst", f"{d} analyst ({d} analyst)", (Grant(roles["analyst"], nid),)))
    graph = MetricGraph()
    mids: set[str] = set()
    replay: dict[str, np.ndarray] = {}
    for col, d in used.items():
        mid = slug(col, mids)
        is_money = col == money_column
        graph.add_metric(Metric(mid, col, dept_ids[d], "USD" if is_money else guess_unit(col),
                                1.0 if is_money else 0.0))
        replay[mid] = table.values[col]
    playbooks = [Playbook("generic", {}, "Investigate {root_name}: it moved {root_delta_pct}% from its normal level.",
                          Capability.APPROVE_ACTION)]
    history = max(int(table.rows * history_fraction), min(table.rows - 1, 4 * table.period + 40))
    return Scenario(tree, users, {"owner": password_hash}, graph, playbooks, [], table.period, history, {},
                    company.strip() or "My company", description="Your uploaded data", sector="Your data",
                    time=TimeAxis(table.step_seconds, table.start), replay=replay)
