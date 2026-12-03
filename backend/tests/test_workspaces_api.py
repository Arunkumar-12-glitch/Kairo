"""HTTP: workspaces are isolated, sessions and stream tickets are separate, uploads work end to end."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from kairo.adapters.api.app import create_app
from kairo.adapters.duckdb_store import DuckDBStore
from kairo.application.platform import Platform, Settings
from kairo.application.template import TEMPLATES_DIR, load_template
from kairo.application.workspaces import Registry, Workspace

SECRET = "s" * 40
SAMPLE = Path(__file__).resolve().parents[2] / "data" / "samples" / "online_store.csv"


def _ws(name):
    sc = load_template(TEMPLATES_DIR / f"{name}.yaml")
    pl = Platform(sc, DuckDBStore(), sc.make_source(), settings=Settings(sla_ticks=500))
    pl.bootstrap()
    return Workspace(name, pl, "demo")


@pytest.fixture(scope="module")
def client():
    reg = Registry()
    reg.add(_ws("supply_chain"))
    reg.add(_ws("saas"))
    with TestClient(create_app(registry=reg, secret=SECRET, tick_seconds=0, demo=True, uploads=True)) as c:
        yield c


def login(c, ws, uid, pw="demo"):
    r = c.post("/auth/login", json={"workspace": ws, "user_id": uid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_lists_demo_workspaces_with_people(client):
    ws = client.get("/workspaces").json()
    assert [w["id"] for w in ws] == ["supply_chain", "saas"]
    saas = ws[1]
    assert saas["name"] == "Northstar Cloud" and saas["sector"] == "B2B software"
    tariq = next(p for p in saas["people"] if p["id"] == "cs_agent")
    assert tariq["scope"] == "Sees Customer Success, read-only"


def test_workspaces_are_isolated(client):
    assert client.post("/auth/login", json={"workspace": "supply_chain", "user_id": "eng_mgr", "password": "demo"}).status_code == 401
    acme = login(client, "supply_chain", "ceo")
    north = login(client, "saas", "ceo")
    assert client.get("/workspace", headers=acme).json()["name"] == "Acme Foods"
    assert client.get("/workspace", headers=north).json()["name"] == "Northstar Cloud"
    assert {n["id"] for n in client.get("/graph", headers=north).json()["nodes"]} >= {"api_latency"}
    assert client.get("/metrics/supplier_delay/series", headers=north).status_code == 404


def test_stream_needs_a_ticket_and_tickets_are_not_sessions(client):
    h = login(client, "saas", "ceo")
    session = h["Authorization"].split()[1]
    assert client.get(f"/events?ticket={session}").status_code == 401
    t = client.post("/events/ticket", headers=h).json()["ticket"]
    assert client.get("/me", headers={"Authorization": f"Bearer {t}"}).status_code == 401
    assert client.get("/events?token=x").status_code == 422  # the old query-token path is gone


def test_workspace_metadata_and_scenarios(client):
    w = client.get("/workspace", headers=login(client, "saas", "ceo")).json()
    assert w["simulated"] and w["has_clients"] and w["period"] == 24 and w["start"] is None
    assert {s["label"] for s in w["scenarios"]} == {"Slow API release", "Ad budget cut"}
    assert w["pending_links"] == 1


def test_links_over_http(client):
    mkt, prod = login(client, "saas", "mkt_mgr"), login(client, "saas", "prod_mgr")
    link = client.get("/links", headers=mkt).json()["links"][0]
    assert link["status"] == "proposed" and link["from"]["name"] == "A metric in Product"
    assert client.post(f"/links/{link['id']}/confirm", headers=mkt).json()["status"] == "proposed"
    assert client.post(f"/links/{link['id']}/confirm", headers=prod).json()["status"] == "approved"
    assert client.post("/links/nope/confirm", headers=mkt).status_code == 404


def test_upload_flow(client):
    csv = SAMPLE.read_text(encoding="utf-8")
    pv = client.post("/workspaces/preview", json={"csv": csv}).json()
    assert pv["rows"] == 504 and pv["timestamp_column"] == "Hour"
    bad = client.post("/workspaces/preview", json={"csv": "a,b\n1,2"})
    assert bad.status_code == 422 and "at least" in bad.json()["detail"]
    r = client.post("/workspaces", json={
        "csv": csv, "company": "Demo Store", "owner_name": "Sam", "password": "correct horse",
        "departments": {"Payment errors": "Engineering", "Checkout success (%)": "Engineering",
                        "Paid orders": "Sales", "Revenue ($)": "Finance"},
        "money_column": "Revenue ($)"})
    assert r.status_code == 200, r.text
    body = r.json()
    ws_id, h = body["workspace"], {"Authorization": f"Bearer {body['token']}"}
    assert ws_id.startswith("u_") and body["me"]["is_admin"]
    assert ws_id not in [w["id"] for w in client.get("/workspaces").json()]   # private
    w = client.get("/workspace", headers=h).json()
    assert not w["simulated"] and w["start"] == "2026-09-01T00:00:00" and w["scenarios"] == []
    assert w["paused"]  # the replay waits until the owner has reviewed the suggested links
    assert client.post("/workspace/replay", headers=h).json() == {"paused": False}
    links = client.get("/links", headers=h).json()["links"]
    assert {(x["from"]["id"], x["to"]["id"]) for x in links} == {
        ("payment_errors", "checkout_success"), ("checkout_success", "paid_orders"), ("paid_orders", "revenue")}
    # the owner signs back in with the password they chose
    assert client.post("/auth/login", json={"workspace": ws_id, "user_id": "owner", "password": "correct horse"}).status_code == 200
    assert client.post("/auth/login", json={"workspace": ws_id, "user_id": "sales_lead", "password": ""}).status_code == 401
    assert client.post("/sim/inject", json={"scenario": "x"}, headers=h).status_code == 400


def test_upload_validation(client):
    r = client.post("/workspaces", json={"csv": SAMPLE.read_text(encoding="utf-8"), "company": "X", "owner_name": "Y",
                                         "password": "short", "departments": {"Paid orders": "Sales"}})
    assert r.status_code == 422


def test_login_is_throttled():
    reg = Registry()
    reg.add(_ws("supply_chain"))
    with TestClient(create_app(registry=reg, secret=SECRET, tick_seconds=0)) as c:
        codes = [c.post("/auth/login", json={"user_id": "ceo", "password": "wrong"}).status_code for _ in range(12)]
    assert codes[:10] == [401] * 10 and codes[-1] == 429


def test_production_refuses_a_weak_secret(monkeypatch):
    monkeypatch.setenv("KAIRO_ENV", "production")
    reg = Registry()
    with pytest.raises(RuntimeError, match="KAIRO_SECRET"):
        create_app(registry=reg, secret="short", tick_seconds=0)
    app = create_app(registry=reg, secret=SECRET, tick_seconds=0)
    paths = {r.path for r in app.routes}
    assert "/sim/inject" not in paths and "/docs" not in paths   # demo controls and docs off in production


def test_security_headers(client):
    r = client.get("/health")
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
