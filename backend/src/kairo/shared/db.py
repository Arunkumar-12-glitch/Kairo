"""Database access. Every tenant query runs inside `Database.tenant`, which sets the tenant for row-level security.

The app role cannot bypass RLS, so a query that forgets its tenant filter returns nothing rather than another
tenant's rows (ADR-003). The tenant setting is transaction-local (`set_config(..., true)`), so a pooled
connection never carries it into the next request.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Connection, MetaData, create_engine, text
from sqlalchemy.engine import Engine

metadata = MetaData()


class Database:
    def __init__(self, url: str, *, pool_size: int = 10) -> None:
        self.engine: Engine = create_engine(url, pool_size=pool_size, pool_pre_ping=True)

    @contextmanager
    def tenant(self, tenant_id: UUID) -> Iterator[Connection]:
        """One transaction scoped to a tenant. Commits on success, rolls back on any exception."""
        with self.engine.begin() as conn:
            set_tenant(conn, tenant_id)
            yield conn

    @contextmanager
    def unscoped(self) -> Iterator[Connection]:
        """A transaction with no tenant set. Tenant tables return no rows; only the SECURITY DEFINER
        functions (sign-in lookup, session lookup, tenant creation) reach across tenants."""
        with self.engine.begin() as conn:
            yield conn

    def dispose(self) -> None:
        self.engine.dispose()


def set_tenant(conn: Connection, tenant_id: UUID) -> None:
    conn.execute(text("select set_config('kairo.tenant_id', :t, true)"), {"t": str(tenant_id)})
