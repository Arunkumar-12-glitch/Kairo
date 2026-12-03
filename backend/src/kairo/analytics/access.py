"""Org tree + role capabilities x subtree scope.

A grant means "role R applies at org node N and everything below it".
Paths are materialized with a trailing slash (``/acme/ops/``) so ``/ops/``
never matches ``/ops2/``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .types import Capability


@dataclass(frozen=True)
class OrgNode:
    id: str
    name: str
    parent_id: str | None
    path: str


class OrgTree:
    def __init__(self) -> None:
        self._nodes: dict[str, OrgNode] = {}

    def add(self, id: str, name: str, parent_id: str | None = None) -> OrgNode:
        if id in self._nodes:
            raise ValueError(f"duplicate org node {id}")
        if parent_id is None:
            path = f"/{id}/"
        else:
            if parent_id not in self._nodes:
                raise ValueError(f"unknown parent {parent_id}")
            path = f"{self._nodes[parent_id].path}{id}/"
        node = OrgNode(id, name, parent_id, path)
        self._nodes[id] = node
        return node

    def get(self, id: str) -> OrgNode:
        return self._nodes[id]

    def nodes(self) -> list[OrgNode]:
        return list(self._nodes.values())

    def contains(self, scope_id: str, node_id: str) -> bool:
        """True if node_id is scope_id or inside its subtree."""
        return self._nodes[node_id].path.startswith(self._nodes[scope_id].path)

    def ancestors(self, node_id: str) -> list[OrgNode]:
        """Parent first, root last."""
        out: list[OrgNode] = []
        cur = self._nodes[node_id].parent_id
        while cur is not None:
            out.append(self._nodes[cur])
            cur = self._nodes[cur].parent_id
        return out


@dataclass(frozen=True)
class Role:
    name: str
    capabilities: frozenset[Capability]


@dataclass(frozen=True)
class Grant:
    role: Role
    org_node_id: str


@dataclass(frozen=True)
class User:
    id: str
    name: str
    grants: tuple[Grant, ...] = field(default_factory=tuple)


def can(user: User, capability: Capability, org_node_id: str, tree: OrgTree) -> bool:
    return any(
        capability in g.role.capabilities and tree.contains(g.org_node_id, org_node_id)
        for g in user.grants
    )


def in_scope(user: User, org_node_id: str, tree: OrgTree) -> bool:
    return can(user, Capability.VIEW, org_node_id, tree)


def has_capability_anywhere(user: User, capability: Capability) -> bool:
    return any(capability in g.role.capabilities for g in user.grants)
