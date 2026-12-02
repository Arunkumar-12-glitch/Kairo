"""Load an org/graph/playbook/simulator template from YAML."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from kairo.adapters.simulator import NodeSpec, Simulator
from kairo.core.access import Grant, OrgTree, Role, User
from kairo.core.actions import Playbook
from kairo.core.graph import Edge, Metric, MetricGraph
from kairo.core.types import Capability

DEFAULT_TEMPLATE = Path(__file__).resolve().parents[4] / "data" / "templates" / "supply_chain.yaml"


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


@dataclass
class Scenario:
    tree: OrgTree
    users: list[User]
    passwords: dict[str, str]
    graph: MetricGraph
    playbooks: list[Playbook]
    sim_nodes: list[NodeSpec]
    period: int
    history_ticks: int
    faults: dict[str, dict[str, Any]]
    name: str
    employees: list[Employee] = field(default_factory=list)
    clients: list[Client] = field(default_factory=list)

    def simulator(self, seed: int = 7, horizon: int = 1500) -> Simulator:
        return Simulator(self.sim_nodes, period=self.period, horizon=horizon, seed=seed)


def load_template(path: Path | str = DEFAULT_TEMPLATE) -> Scenario:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    tree = OrgTree()
    for o in raw["org"]:
        tree.add(o["id"], o["name"], o.get("parent"))
    roles = {name: Role(name, frozenset(Capability(c) for c in caps)) for name, caps in raw["roles"].items()}
    users, passwords = [], {}
    for u in raw["users"]:
        users.append(User(u["id"], u["name"], tuple(Grant(roles[g["role"]], g["org"]) for g in u["grants"])))
        passwords[u["id"]] = u["password"]
    graph = MetricGraph()
    sim: dict[str, NodeSpec] = {}
    for m in raw["metrics"]:
        graph.add_metric(Metric(m["id"], m["name"], m["org"], m.get("unit", ""), m.get("value_per_unit", 0.0)))
        s = m["sim"]
        sim[m["id"]] = NodeSpec(m["id"], s["intercept"], s["noise_sd"], s.get("season_amp", 0.0))
    for e in raw["edges"]:
        lag = e["lag"]
        lo, hi = (lag, lag) if isinstance(lag, int) else lag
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
    return Scenario(tree, users, passwords, graph, pbs, list(sim.values()), raw["period"],
                    raw["history_ticks"], raw.get("scenarios", {}), raw["name"], employees, clients)
