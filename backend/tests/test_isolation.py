"""Tenant isolation is enforced by the database, not only by application code (ADR-003)."""
from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from helpers import PASSWORD
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError

from kairo.identity import service as identity
from kairo.identity.service import SessionPolicy, SignUp

POLICY = SessionPolicy(idle=timedelta(hours=1), absolute=timedelta(days=1))


def _company(db, name: str):
    s = SignUp(name, f"iso-{uuid.uuid4().hex[:8]}", "Owner", f"{uuid.uuid4().hex[:6]}@iso.example", PASSWORD)
    logged_in, root = identity.sign_up(db, s, POLICY, ip=None, user_agent=None)
    return logged_in.tenant_id, logged_in.user_id


TABLES = ["app_user", "user_session", "branding", "org_unit", "role_assignment", "audit_entry", "tenant",
          "tenant_limits"]


def test_a_tenant_transaction_sees_only_its_own_rows(db):
    a, _ = _company(db, "Alpha")
    b, _ = _company(db, "Beta")
    with db.tenant(a) as conn:
        for table in TABLES:
            col = "id" if table == "tenant" else "tenant_id"
            ids = {r[0] for r in conn.execute(text(f"select distinct {col} from {table}"))}
            assert ids == {a}, table


def test_without_a_tenant_nothing_is_visible(db):
    _company(db, "Gamma")
    with db.unscoped() as conn:
        for table in TABLES:
            assert conn.execute(text(f"select count(*) from {table}")).scalar_one() == 0, table


def test_writing_another_tenants_rows_is_refused(db):
    a, _ = _company(db, "Delta")
    b, b_user = _company(db, "Epsilon")
    with pytest.raises(ProgrammingError, match="row-level security"), db.tenant(a) as conn:
        conn.execute(text("insert into org_unit (tenant_id, parent_id, name, path) values (:b, null, 'X', '/x/')"),
                     {"b": b})
    with db.tenant(a) as conn:
        assert conn.execute(text("update app_user set name = 'hijacked' where id = :u"), {"u": b_user}).rowcount == 0
        assert conn.execute(text("delete from user_session where user_id = :u"), {"u": b_user}).rowcount == 0


def test_another_tenants_role_cannot_be_assigned(db, owner_engine):
    a, a_user = _company(db, "Zeta")
    b, _ = _company(db, "Eta")
    with owner_engine.begin() as conn:
        b_role = conn.execute(text("insert into role (tenant_id, key, name) values (:b, 'custom', 'Custom') "
                                   "returning id"), {"b": b}).scalar_one()
    with pytest.raises(DBAPIError), db.tenant(a) as conn:
        root = conn.execute(text("select id from org_unit where parent_id is null")).scalar_one()
        conn.execute(text("insert into role_assignment (tenant_id, user_id, role_id, org_unit_id) "
                          "values (:a, :u, :r, :o)"), {"a": a, "u": a_user, "r": b_role, "o": root})


def test_audit_entries_cannot_be_changed_or_removed_by_the_app(db):
    a, _ = _company(db, "Theta")
    for sql in ("update audit_entry set verb = 'x'", "delete from audit_entry"):
        with pytest.raises(ProgrammingError, match="permission denied"), db.tenant(a) as conn:
            conn.execute(text(sql))


def test_the_app_role_cannot_bypass_or_disable_rls(db):
    with pytest.raises(ProgrammingError), db.unscoped() as conn:
        conn.execute(text("alter table app_user disable row level security"))
    with db.unscoped() as conn:
        r = conn.execute(text("select rolbypassrls, rolsuper from pg_roles where rolname = current_user")).one()
        assert (r.rolbypassrls, r.rolsuper) == (False, False)


def test_every_table_with_a_tenant_column_has_forced_rls(owner_engine):
    with owner_engine.connect() as conn:
        rows = conn.execute(text("""
            select c.relname, c.relrowsecurity, c.relforcerowsecurity
              from pg_class c join pg_namespace n on n.oid = c.relnamespace
             where n.nspname = 'public' and c.relkind = 'r'
               and (exists (select 1 from information_schema.columns k
                             where k.table_name = c.relname and k.column_name = 'tenant_id')
                    or c.relname = 'tenant')
        """)).all()
    assert rows and all(r.relrowsecurity and r.relforcerowsecurity for r in rows), rows
