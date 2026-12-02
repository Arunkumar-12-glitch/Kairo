import pytest
from fastapi.testclient import TestClient

from kairo.adapters.api.app import create_app
from kairo.adapters.duckdb_store import DuckDBStore
from kairo.application.platform import Platform, Settings
from kairo.application.template import load_template


@pytest.fixture(scope="module")
def client():
    sc = load_template()
    pl = Platform(sc, DuckDBStore(), sc.simulator(), settings=Settings(sla_ticks=500))
    pl.bootstrap()
    with TestClient(create_app(pl, secret="t", tick_seconds=0, demo=True)) as c:
        yield c


def login(client, uid):
    r = client.post("/auth/login", json={"user_id": uid, "password": "demo"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_auth_required_and_bad_password(client):
    assert client.get("/incidents").status_code == 401
    assert client.post("/auth/login", json={"user_id": "ceo", "password": "x"}).status_code == 401


def test_full_demo_flow(client):
    ceo = login(client, "ceo")
    assert client.post("/sim/inject", json={"scenario": "supplier_delay"}, headers=ceo).status_code == 200
    assert client.post("/sim/advance", json={"ticks": 30}, headers=ceo).status_code == 200

    incs = client.get("/incidents", headers=ceo).json()
    assert len(incs) == 1 and incs[0]["evidence"]["root_cause"]["name"] == "Supplier delay"
    iid = incs[0]["id"]

    # sales manager: sees the revenue drop, not the cause
    sales = login(client, "sales_mgr")
    v = client.get(f"/incidents/{iid}", headers=sales).json()
    assert v["evidence"]["outside_scope"]["unit"] == "Procurement" and v["action"] is None
    assert client.post(f"/incidents/{iid}/actions", json={}, headers=sales).status_code == 403
    g = client.get("/graph", headers=sales).json()
    assert all(n["id"] != "supplier_delay" for n in g["nodes"]) and g["hidden_nodes"] > 0
    assert client.get("/metrics/supplier_delay/series", headers=sales).status_code == 404

    # CEO "View As" procurement manager is read-only
    r = client.post("/view-as/proc_mgr", headers=ceo).json()
    va = {"Authorization": f"Bearer {r['token']}"}
    assert client.get("/me", headers=va).json()["acting_as"].startswith("Priya")
    assert client.post(f"/incidents/{iid}/actions", json={}, headers=va).status_code == 403
    assert client.post("/view-as/ceo", headers=login(client, "proc_mgr")).status_code == 403

    # procurement manager approves; CEO reads the audit trail
    proc = login(client, "proc_mgr")
    assert client.post(f"/incidents/{iid}/actions", json={"note": "switch"}, headers=proc).json()["status"] == "actioned"
    audit = client.get("/audit", headers=ceo).json()
    assert audit["intact"] and any(e["verb"] == "incident.action_approved" for e in audit["entries"])
    assert client.get("/audit", headers=proc).status_code == 403


def test_sse_snapshot_is_scoped(client):
    from kairo.adapters.api.app import create_app  # noqa: F401  (app already built)
    pl = client.app.state.platform
    snap = pl.snapshot(pl.user("sales_mgr"))
    assert "supplier_delay" not in snap["values"]
    assert all("Supplier delay" not in str(i) for i in snap["incidents"])
