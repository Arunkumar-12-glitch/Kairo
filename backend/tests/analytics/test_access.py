import itertools

import pytest

from kairo.analytics.access import Grant, OrgTree, Role, User, can
from kairo.analytics.types import Capability

CAPS = list(Capability)


@pytest.fixture
def tree():
    t = OrgTree()
    t.add("acme", "Acme")
    t.add("ops", "Ops", "acme")
    t.add("ops2", "Ops2", "acme")
    t.add("line", "Line", "ops")
    return t


def user(role_caps, node):
    return User("u", "U", (Grant(Role("r", frozenset(role_caps)), node),))


def test_subtree_scope_matrix(tree):
    """role-at-node x target-node x capability, exhaustively."""
    inside = {"acme": {"acme", "ops", "ops2", "line"}, "ops": {"ops", "line"}, "ops2": {"ops2"}, "line": {"line"}}
    for grant_node, target, cap in itertools.product(inside, ["acme", "ops", "ops2", "line"], CAPS):
        u = user({Capability.VIEW, Capability.APPROVE_ACTION}, grant_node)
        expected = cap in {Capability.VIEW, Capability.APPROVE_ACTION} and target in inside[grant_node]
        assert can(u, cap, target, tree) is expected, (grant_node, target, cap)


def test_prefix_siblings_do_not_leak(tree):
    assert not can(user({Capability.VIEW}, "ops"), Capability.VIEW, "ops2", tree)


def test_no_grants_no_access(tree):
    assert not can(User("x", "X"), Capability.VIEW, "acme", tree)
