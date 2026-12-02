"""Action: playbook matching, routing to the right owner, escalation up the org tree."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .access import OrgTree, User
from .types import Capability


@dataclass(frozen=True)
class Playbook:
    id: str
    match: dict[str, Any]          # {"root_metric": ..., "direction": "up"|"down"}; {} matches anything
    action_text: str
    capability: Capability = Capability.APPROVE_ACTION

    def matches(self, root_metric: str | None, direction: str | None) -> bool:
        if "root_metric" in self.match and self.match["root_metric"] != root_metric:
            return False
        if "direction" in self.match and self.match["direction"] != direction:
            return False
        return True


def pick_playbook(playbooks: list[Playbook], root_metric: str | None, direction: str | None) -> Playbook | None:
    """Most specific match wins (more match keys = more specific)."""
    hits = [p for p in playbooks if p.matches(root_metric, direction)]
    return max(hits, key=lambda p: len(p.match), default=None)


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render_action(pb: Playbook, values: dict[str, Any]) -> str:
    return pb.action_text.format_map(_SafeDict(values))


@dataclass(frozen=True)
class Owner:
    org_node_id: str
    user_id: str


def find_owner(
    start_org_node: str, users: list[User], tree: OrgTree, capability: Capability = Capability.APPROVE_ACTION
) -> Owner | None:
    """Walk up from the metric's org node; the first node where a user holds the
    capability by a grant *at that node* owns the incident."""
    chain = [start_org_node] + [n.id for n in tree.ancestors(start_org_node)]
    for node_id in chain:
        for u in users:
            if any(g.org_node_id == node_id and capability in g.role.capabilities for g in u.grants):
                return Owner(node_id, u.id)
    return None


def escalate(
    current: Owner, users: list[User], tree: OrgTree, capability: Capability = Capability.APPROVE_ACTION
) -> Owner | None:
    """Next owner strictly above the current owner's org node, or None at the top."""
    parent = tree.get(current.org_node_id).parent_id
    return find_owner(parent, users, tree, capability) if parent else None


@dataclass
class RecommendedAction:
    playbook_id: str
    text: str
    required_capability: Capability
    est_impact_per_tick: float = 0.0
    notes: list[str] = field(default_factory=list)
