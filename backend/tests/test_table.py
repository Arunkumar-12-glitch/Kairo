"""Uploaded data: parsing, discovery from scratch, and tracing a real incident in recorded data."""
from pathlib import Path

import numpy as np
import pytest

from kairo.adapters.duckdb_store import DuckDBStore
from kairo.adapters.table import TableError, parse_table
from kairo.application.platform import Platform, Principal, Settings
from kairo.application.security import hash_password
from kairo.application.template import scenario_from_table

SAMPLE = Path(__file__).resolve().parents[2] / "data" / "samples" / "online_store.csv"
DEPTS = {"Ad spend ($)": "Marketing", "Site visits": "Marketing", "Signups": "Marketing",
         "Payment errors": "Engineering", "Checkout success (%)": "Engineering", "Paid orders": "Sales",
         "Revenue ($)": "Finance", "Support chats": "Support"}


def csv_text(rows: int, step: str = "h", extra: str = "") -> bytes:
    import pandas as pd
    idx = pd.date_range("2026-01-01", periods=rows, freq=step)
    rng = np.random.default_rng(0)
    lines = ["date,Sales ($),Visits,Comment" + extra]
    for i, t in enumerate(idx):
        lines.append(f'{t:%Y-%m-%d %H:%M},"${1000 + rng.normal(0, 20):,.2f}",{int(500 + rng.normal(0, 9))},ok')
    return "\n".join(lines).encode()


def test_parses_currency_strips_text_and_infers_rhythm():
    t = parse_table(csv_text(200))
    assert t.timestamp_column == "date" and t.step_seconds == 3600 and t.period == 24 and t.rows == 200
    cols = {c.name: c for c in t.columns}
    assert cols["Sales ($)"].numeric and 950 < cols["Sales ($)"].mean < 1050
    assert not cols["Comment"].numeric and cols["Comment"].reason == "not numbers"
    d = parse_table(csv_text(120, "D"))
    assert d.period == 7 and d.step_seconds == 86400


def test_gaps_become_missing_readings_not_shifts():
    raw = csv_text(200).decode().splitlines()
    del raw[50:53]  # three missing hours
    t = parse_table("\n".join(raw).encode())
    assert t.rows == 200 and np.isnan(t.values["Visits"][49:52]).all()


@pytest.mark.parametrize("raw, message", [
    (b"a,b\n1,2\n", "at least"),
    (b"date,x\n2026-01-01,a\n2026-01-02,b\n", "no column of numbers"),
    (b"x,x\n1,2\n", "same name"),
])
def test_rejects_unusable_files_with_a_reason(raw, message):
    with pytest.raises(TableError, match=message):
        parse_table(raw)


def test_too_large_is_refused():
    with pytest.raises(TableError, match="larger"):
        parse_table(b"x" * (5 * 1024 * 1024 + 1))


@pytest.fixture(scope="module")
def store_platform():
    t = parse_table(SAMPLE.read_bytes())
    sc = scenario_from_table(t, company="Demo Store", departments=DEPTS, owner_name="Sam",
                             password_hash=hash_password("password1"), money_column="Revenue ($)")
    pl = Platform(sc, DuckDBStore(), sc.make_source(), settings=Settings(propose_limit=24))
    pl.bootstrap()
    return pl


def test_discovers_the_true_map_from_scratch(store_platform):
    found = {(e.src, e.dst) for e in store_platform.graph.edges}
    assert found == {("ad_spend", "site_visits"), ("site_visits", "signups"), ("signups", "paid_orders"),
                     ("payment_errors", "checkout_success"), ("checkout_success", "paid_orders"),
                     ("paid_orders", "revenue"), ("payment_errors", "support_chats")}


def test_uploaded_workspace_shape(store_platform):
    pl = store_platform
    assert not pl.sc.simulated and pl.sc.time.start.isoformat() == "2026-09-01T00:00:00"
    assert [n.name for n in pl.tree.nodes()] == ["Demo Store", "Engineering", "Finance", "Marketing", "Sales", "Support"]
    assert set(pl.sc.passwords) == {"owner"}               # department accounts cannot sign in
    assert pl.money_metric() == "revenue"
    with pytest.raises(ValueError):
        pl.inject("anything")


def test_traces_the_recorded_incident_after_people_confirm(store_platform):
    pl = store_platform
    owner = Principal(pl.user("owner"))
    for link in pl.links_view(owner)["links"]:
        pl.confirm_link(owner, link["id"])
    pl.advance(60)
    incs = pl.list_incidents(owner)
    assert len(incs) == 1
    ev = incs[0]["evidence"]
    assert ev["root_cause"]["name"] == "Payment errors" and ev["target"]["name"] == "Revenue ($)"
    assert ev["chain"] == ["Payment errors", "Checkout success (%)", "Paid orders", "Revenue ($)"]
    # the Sales lead sees the drop in orders and that it comes from Engineering, without its numbers
    sales = pl.incident_view(pl.incidents[incs[0]["id"]], pl.user("sales_lead"))
    assert sales["evidence"]["outside_scope"]["unit"] == "Engineering"
    assert "Payment errors" not in sales["narrative"]
    pl.advance(500)
    assert pl.finished and pl.tick == pl.source.length - 1
