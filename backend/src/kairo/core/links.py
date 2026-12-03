"""Confirming the cause-and-effect map, one department at a time.

A suggested link joins a metric in one unit to a metric in another. It only starts driving root-cause
analysis once *both* owning units have confirmed it: each side vouches for its own metric, without
needing to see the other side's numbers. Someone whose edit scope covers both units confirms both
sides at once. Any owning side can reject a link.
"""
from __future__ import annotations

from .access import OrgTree, User, can
from .graph import Edge, MetricGraph
from .types import Capability, EdgeStatus


class LinkDenied(Exception):
    pass


def sides(graph: MetricGraph, e: Edge) -> list[str]:
    """The org units that own each end of a link (one entry when both ends share a unit)."""
    a, b = graph.metrics[e.src].org_node_id, graph.metrics[e.dst].org_node_id
    return [a] if a == b else [a, b]


def can_decide(user: User, unit: str, tree: OrgTree) -> bool:
    return can(user, Capability.EDIT_PARAMS, unit, tree)


def confirm(graph: MetricGraph, tree: OrgTree, e: Edge, user: User) -> list[str]:
    """Record the user's confirmation on every side they can decide. Returns the units newly
    confirmed. Approves the link when all sides are in; raises ValueError if that would form a loop."""
    if e.status != EdgeStatus.PROPOSED:
        raise LinkDenied(f"link is already {e.status.value}")
    mine = [u for u in sides(graph, e) if can_decide(user, u, tree)]
    if not mine:
        raise LinkDenied("only the departments that own these metrics can confirm this link")
    new = [u for u in mine if u not in e.confirmations]
    for u in new:
        e.confirmations[u] = user.id
    if all(u in e.confirmations for u in sides(graph, e)):
        graph.set_status(e.src, e.dst, EdgeStatus.APPROVED)
        e.decided_by = user.id
    return new


def reject(graph: MetricGraph, tree: OrgTree, e: Edge, user: User) -> None:
    if e.status == EdgeStatus.REJECTED:
        return
    if not any(can_decide(user, u, tree) for u in sides(graph, e)):
        raise LinkDenied("only the departments that own these metrics can reject this link")
    graph.set_status(e.src, e.dst, EdgeStatus.REJECTED)
    e.decided_by = user.id
