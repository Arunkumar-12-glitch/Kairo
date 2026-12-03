"""Tenants, branding and the department tree."""
from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import Connection, text

from kairo.access.domain import Unit, child_path
from kairo.shared.errors import Conflict, Invalid, NotFound

from .domain import DEFAULT_SEED_COLOR, Branding, Mode, Tenant, slug_problem


def slug_available(conn: Connection, slug: str) -> bool:
    return bool(conn.execute(text("select kairo_slug_available(:s)"), {"s": slug}).scalar_one())


def create_tenant(conn: Connection, *, slug: str, name: str, mode: Mode) -> UUID:
    """Creates the control-plane row. The caller then sets the tenant on the transaction to fill it."""
    if problem := slug_problem(slug):
        raise Invalid(problem, errors=[{"field": "slug", "message": problem}])
    if not slug_available(conn, slug):
        raise Conflict("That address is taken.", errors=[{"field": "slug", "message": "That address is taken."}])
    return conn.execute(text("select kairo_create_tenant(:s, :n, :m)"), {"s": slug, "n": name, "m": mode}).scalar_one()


def init_branding(conn: Connection, tenant_id: UUID, display_name: str) -> None:
    conn.execute(text("insert into branding (tenant_id, display_name, seed_color) values (:t, :n, :c)"),
                 {"t": tenant_id, "n": display_name, "c": DEFAULT_SEED_COLOR})


def get_tenant(conn: Connection) -> Tenant:
    r = conn.execute(text("select * from tenant")).one()   # RLS: exactly the current tenant
    return Tenant(r.id, r.slug, r.name, r.mode, r.status, r.time_zone, r.currency)


def get_branding(conn: Connection) -> Branding:
    r = conn.execute(text("select display_name, seed_color from branding")).one()
    return Branding(r.display_name, r.seed_color)


def units(conn: Connection) -> dict[UUID, Unit]:
    rows = conn.execute(text("select id, parent_id, name, path from org_unit order by path"))
    return {r.id: Unit(r.id, r.parent_id, r.name, r.path) for r in rows}


def root_unit(all_units: dict[UUID, Unit]) -> Unit:
    return next(u for u in all_units.values() if u.parent_id is None)


def create_unit(conn: Connection, tenant_id: UUID, name: str, parent_id: UUID | None) -> Unit:
    name = name.strip()
    if not 1 <= len(name) <= 80:
        raise Invalid("Department names are 1 to 80 characters.")
    parent = None
    if parent_id is not None:
        r = conn.execute(text("select id, parent_id, name, path from org_unit where id = :id"),
                         {"id": parent_id}).first()
        if r is None:
            raise NotFound("That department does not exist.")
        parent = Unit(r.id, r.parent_id, r.name, r.path)
    unit_id = uuid4()
    path = child_path(parent, unit_id)
    exists = conn.execute(text(
        "select 1 from org_unit where parent_id is not distinct from :p and lower(name) = lower(:n)"),
        {"p": parent_id, "n": name}).first()
    if exists:
        raise Conflict(f"There is already a department called {name} here.")
    conn.execute(text("insert into org_unit (id, tenant_id, parent_id, name, path) values (:id, :t, :p, :n, :path)"),
                 {"id": unit_id, "t": tenant_id, "p": parent_id, "n": name, "path": path})
    return Unit(unit_id, parent_id, name, path)
