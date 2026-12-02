import pytest
from fastapi.testclient import TestClient

from kairo.adapters.api.app import create_app
from kairo.adapters.duckdb_store import DuckDBStore
from kairo.application.platform import Platform, Settings
from kairo.application.template import load_template


@pytest.fixture()
def client():
    sc = load_template()
    pl = Platform(sc, DuckDBStore(), sc.simulator(), settings=Settings(sla_ticks=500))
    pl.bootstrap()
    with TestClient(create_app(pl, secret="t"*32, tick_seconds=0, demo=True)) as c:
        yield c


def login(client, uid):
    r = client.post("/auth/login", json={"user_id": uid, "password": "demo"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_compare_shows_each_account_its_own_explanation(client):
    ceo = login(client, "ceo")
    client.post("/sim/inject", json={"scenario": "supplier_delay"}, headers=ceo)
    client.post("/sim/advance", json={"ticks": 30}, headers=ceo)
    iid = client.get("/incidents", headers=ceo).json()[0]["id"]
    assert client.get(f"/incidents/{iid}/compare", headers=login(client, "sales_mgr")).status_code == 403

    rows = {r["user"]["id"]: r for r in client.get(f"/incidents/{iid}/compare", headers=ceo).json()}
    assert rows["ceo"]["incident"]["evidence"]["root_cause"]["name"] == "Supplier delay"
    analyst = rows["sales_an"]["incident"]
    assert analyst["evidence"]["outside_scope"]["unit"] == "Procurement" and "Supplier delay" not in analyst["narrative"]
    assert rows["sales_an"]["can_act"] is False
    audit = client.get("/audit", headers=ceo).json()["entries"]
    assert any(e["verb"] == "view_as.compare" for e in audit)


def test_clients_scoped_and_flagged_at_risk(client):
    assert client.get("/clients", headers=login(client, "proc_mgr")).json()["clients"] == []
    sales = login(client, "sales_mgr")
    rows = client.get("/clients", headers=sales).json()["clients"]
    assert len(rows) == 6 and all(r["status"] != "at_risk" for r in rows)
    assert all(len(r["trend"]) == 48 and r["revenue_24h"] > 0 for r in rows)

    ceo = login(client, "ceo")
    client.post("/sim/inject", json={"scenario": "supplier_delay"}, headers=ceo)
    client.post("/sim/advance", json={"ticks": 30}, headers=ceo)
    rows = client.get("/clients", headers=sales).json()["clients"]
    assert all(r["status"] == "at_risk" and r["risk"] for r in rows)


def test_users_view_is_admin_only_and_shows_access(client):
    assert client.get("/users", headers=login(client, "sales_mgr")).status_code == 403
    users = client.get("/users", headers=login(client, "ceo")).json()
    asha = next(u for u in users if u["id"] == "sales_an")
    assert asha["employee"]["name"] == "Asha Nair"
    assert asha["grants"] == [{"role": "analyst", "org_node": "sales", "org_name": "Sales", "capabilities": ["view"]}]
