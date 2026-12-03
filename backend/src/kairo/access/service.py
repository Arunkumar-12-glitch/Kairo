"""Loads a person's assignments into a Policy and manages assignments. The decision itself is in domain.py."""
from __future__ import annotations

from collections import defaultdict
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.tenancy import service as tenancy

from .domain import Assignment, Permission, Policy


def policy_for(conn: Connection, user_id: UUID) -> Policy:
    units = tenancy.units(conn)
    rows = conn.execute(text("""
        select a.id, a.org_unit_id, r.key, r.name, rp.permission
          from role_assignment a
          join role r on r.id = a.role_id
          left join role_permission rp on rp.role_id = r.id
         where a.user_id = :u and (a.expires_at is null or a.expires_at > now())
    """), {"u": user_id})
    grouped: dict[UUID, tuple[UUID, str, str, set[Permission]]] = {}
    known = {p.value for p in Permission}
    perms: dict[UUID, set[Permission]] = defaultdict(set)
    for r in rows:
        grouped[r.id] = (r.org_unit_id, r.key, r.name, perms[r.id])
        if r.permission in known:          # a permission removed from the catalog grants nothing
            perms[r.id].add(Permission(r.permission))
    assignments = [Assignment(aid, key, name, unit_id, frozenset(p))
                   for aid, (unit_id, key, name, p) in grouped.items()]
    return Policy(assignments=assignments, units=units, root_id=tenancy.root_unit(units).id)


def builtin_role_id(conn: Connection, key: str) -> UUID:
    return conn.execute(text("select id from role where tenant_id is null and key = :k"), {"k": key}).scalar_one()


def assign(conn: Connection, tenant_id: UUID, *, user_id: UUID, role_id: UUID, unit_id: UUID,
           granted_by: UUID | None) -> UUID:
    return conn.execute(text("""
        insert into role_assignment (tenant_id, user_id, role_id, org_unit_id, granted_by)
        values (:t, :u, :r, :o, :g) returning id
    """), {"t": tenant_id, "u": user_id, "r": role_id, "o": unit_id, "g": granted_by}).scalar_one()
