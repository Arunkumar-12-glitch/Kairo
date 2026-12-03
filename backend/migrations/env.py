"""Alembic environment. Migrations are hand-written SQL: row-level security, grants and functions are the point."""
from __future__ import annotations

import os

from alembic import context
from sqlalchemy import create_engine

config = context.config
url = config.attributes.get("url") or os.environ.get("KAIRO_OWNER_DATABASE_URL")
if not url:
    raise RuntimeError("Set KAIRO_OWNER_DATABASE_URL (the kairo_owner role) to run migrations")

engine = create_engine(url)
with engine.begin() as connection:
    context.configure(connection=connection, transactional_ddl=True)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
