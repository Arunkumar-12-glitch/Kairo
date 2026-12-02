import pytest

from kairo.adapters.duckdb_store import DuckDBStore
from kairo.application.platform import Platform, Principal, Settings
from kairo.application.template import load_template


@pytest.fixture
def scenario():
    return load_template()


@pytest.fixture
def platform(scenario):
    pl = Platform(scenario, DuckDBStore(), scenario.simulator(), settings=Settings(sla_ticks=6))
    pl.bootstrap()
    return pl


@pytest.fixture
def run_supplier_delay(platform):
    platform.advance(3)
    platform.inject("supplier_delay")
    platform.advance(16)
    return platform


def as_user(pl, uid):
    return Principal(pl.user(uid))
