"""Test database: an embedded Postgres (pgserver) per test session, bootstrapped like production.

Migrations run as kairo_owner and the app connects as kairo_app, so row-level security is exercised for real.
Set KAIRO_TEST_SUPERUSER_URL to use an existing server instead (CI uses a postgres service).
"""
from __future__ import annotations

import os
import tempfile
import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from kairo.cli import bootstrap, migrate
from kairo.shared.config import Settings
from kairo.shared.db import Database

ORIGIN = "http://testserver"


@pytest.fixture(scope="session")
def superuser_url() -> Iterator[str]:
    if url := os.environ.get("KAIRO_TEST_SUPERUSER_URL"):
        yield url
        return
    import pgserver

    server = pgserver.get_server(tempfile.mkdtemp(prefix="kairo-pg-"), cleanup_mode="stop")
    yield server.get_uri().replace("postgresql://", "postgresql+psycopg://")


@pytest.fixture(scope="session")
def database_urls(superuser_url: str) -> dict[str, str]:
    name = f"kairo_test_{uuid.uuid4().hex[:8]}"
    bootstrap(superuser_url, name, None, None)
    base = make_url(superuser_url).set(database=name, password=None)
    owner = base.set(username="kairo_owner").render_as_string(hide_password=False)
    app = base.set(username="kairo_app").render_as_string(hide_password=False)
    migrate(owner)
    return {"owner": owner, "app": app}


@pytest.fixture(scope="session")
def db(database_urls: dict[str, str]) -> Iterator[Database]:
    database = Database(database_urls["app"], pool_size=5)
    yield database
    database.dispose()


@pytest.fixture(scope="session")
def owner_engine(database_urls: dict[str, str]):
    engine = create_engine(database_urls["owner"])
    yield engine
    engine.dispose()


@pytest.fixture
def settings(database_urls: dict[str, str]) -> Settings:
    return Settings(database_url=database_urls["app"], owner_database_url=database_urls["owner"],
                    site_origin=ORIGIN, environment="test")


@pytest.fixture
def client(settings: Settings, db: Database):
    from fastapi.testclient import TestClient

    from kairo.http.app import create_app

    with TestClient(create_app(settings, db), headers={"Origin": ORIGIN}) as c:
        yield c


def unique_slug(prefix: str = "co") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def count(engine, sql: str) -> int:
    with engine.connect() as conn:
        return conn.execute(text(sql)).scalar_one()
