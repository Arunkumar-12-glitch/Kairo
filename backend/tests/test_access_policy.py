"""The policy decision: scope inheritance, root-only permissions, deny by default."""
from __future__ import annotations

from uuid import uuid4

from sqlalchemy import text

from kairo.access.domain import BUILTIN_ROLES, Allow, Assignment, Deny, Permission, Policy, Unit, child_path


def _tree():
    root_id, sales_id, emea_id, ops_id = uuid4(), uuid4(), uuid4(), uuid4()
    root = Unit(root_id, None, "Acme", child_path(None, root_id))
    sales = Unit(sales_id, root_id, "Sales", child_path(root, sales_id))
    emea = Unit(emea_id, sales_id, "EMEA", child_path(sales, emea_id))
    ops = Unit(ops_id, root_id, "Operations", child_path(root, ops_id))
    return {u.id: u for u in (root, sales, emea, ops)}, root, sales, emea, ops


def _policy(units, root, *grants):
    return Policy([Assignment(uuid4(), key, key.title(), unit.id, BUILTIN_ROLES[key]) for key, unit in grants],
                  units, root.id)


def test_scope_applies_to_the_unit_and_below_only():
    units, root, sales, emea, ops = _tree()
    p = _policy(units, root, ("manager", sales))
    assert p.can(Permission.PROBLEMS_ACT, emea.id) and p.can(Permission.PROBLEMS_ACT, sales.id)
    assert not p.can(Permission.PROBLEMS_ACT, ops.id) and not p.can(Permission.PROBLEMS_ACT, root.id)
    assert p.visible_units(Permission.METRICS_VIEW) == {sales.id, emea.id}


def test_root_only_permissions_need_a_root_assignment():
    units, root, sales, *_ = _tree()
    scoped_admin = _policy(units, root, ("admin", sales))
    assert not scoped_admin.can(Permission.MEMBERS_MANAGE)
    assert scoped_admin.can(Permission.METRICS_MANAGE, sales.id)
    assert _policy(units, root, ("admin", root)).can(Permission.MEMBERS_MANAGE)


def test_nothing_is_allowed_without_an_assignment():
    units, root, sales, *_ = _tree()
    p = _policy(units, root)
    assert all(isinstance(p.decide(perm), Deny) for perm in Permission)
    assert p.effective() == {}


def test_decide_names_the_assignment_that_allowed_it():
    units, root, sales, emea, _ = _tree()
    p = _policy(units, root, ("viewer", root), ("manager", sales))
    d = p.decide(Permission.PROBLEMS_ACT, emea.id)
    assert isinstance(d, Allow) and d.assignment.role_key == "manager"
    assert "Operations" not in p.decide(Permission.PROBLEMS_ACT, emea.id).__repr__()


def test_database_built_in_roles_match_the_code(owner_engine):
    with owner_engine.connect() as conn:
        rows = conn.execute(text("select r.key, rp.permission from role r join role_permission rp on rp.role_id = r.id "
                                 "where r.tenant_id is null")).all()
    in_db: dict[str, set[str]] = {}
    for key, perm in rows:
        in_db.setdefault(key, set()).add(perm)
    assert in_db == {k: {p.value for p in v} for k, v in BUILTIN_ROLES.items()}
