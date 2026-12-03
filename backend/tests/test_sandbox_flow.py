"""Slice 2 end to end: a sample company, a fault, detection, the right cause, acting on it, redaction and
isolation. Runs the real pipeline against Postgres with row-level security."""
from __future__ import annotations

import uuid
from datetime import UTC

import numpy as np
import pytest
from helpers import PASSWORD
from sqlalchemy import text

from kairo.access import service as access
from kairo.metrics import service as metrics
from kairo.problems import service as problems
from kairo.shared.actor import Actor
from kairo.simulation.domain import ActiveFault, generate, load_scenario, scenario_keys
from kairo.worker.loop import Worker


def sample(client, scenario: str = "retail") -> dict:
    slug = f"s-{uuid.uuid4().hex[:10]}"
    r = client.post("/api/v1/auth/signup", json={
        "company_name": "Lumen Home", "slug": slug, "name": "Elena Ruiz", "email": f"{slug}@example.com",
        "password": PASSWORD, "start": "sample", "scenario": scenario})
    assert r.status_code == 201, r.text
    return {"slug": slug}


def tenant_id(owner_engine, slug: str):
    with owner_engine.connect() as c:
        return c.execute(text("select id from tenant where slug = :s"), {"s": slug}).scalar_one()


def user_id(owner_engine, tid, name: str):
    with owner_engine.connect() as c:
        return c.execute(text("select id from app_user where tenant_id = :t and name = :n"),
                         {"t": tid, "n": name}).scalar_one()


@pytest.mark.parametrize("key", scenario_keys())
def test_scenarios_parse_and_extend_without_changing_the_past(key):
    from datetime import datetime

    sc = load_scenario(key)
    start = datetime(2026, 11, 2, tzinfo=UTC)
    short = generate(sc, 3, 200, start)
    long = generate(sc, 3, 260, start)
    for k in short.values:
        assert np.allclose(short.values[k], long.values[k][:200])
    faulted = generate(sc, 3, 260, start, [ActiveFault(sc.faults[0], 220)])
    m = sc.faults[0].metric
    assert np.allclose(faulted.values[m][:220], long.values[m][:220])
    assert not np.allclose(faulted.values[m][220:], long.values[m][220:])


def test_sample_company_has_departments_metrics_map_and_history(client):
    sample(client)
    ms = client.get("/api/v1/metrics").json()
    assert len(ms) == 16
    assert all(m["last_value"] is not None for m in ms)
    links = client.get("/api/v1/links").json()
    assert links and all(link["status"] == "approved" for link in links)
    units = client.get("/api/v1/org-units").json()
    assert {"Marketing", "Web & Product", "Fulfilment", "Customer Care", "Finance"} <= {u["name"] for u in units}
    summary = client.get("/api/v1/overview/summary").json()
    assert summary["metrics_watched"] == 16 and summary["open_count"] == 0
    assert summary["feed"]["scenario"] == "retail"
    depts = client.get("/api/v1/overview/departments").json()
    assert len(depts) == 5 and all(len(d["metrics"][0]["points"]) == 48 for d in depts)
    series = client.get(f"/api/v1/metrics/{ms[0]['id']}/series?steps=72").json()
    assert len(series["points"]) == 72 and series["points"][-1]["high"] is not None
    assert client.get("/api/v1/map").json()["lanes"]


def test_fault_is_detected_traced_to_its_cause_and_acted_on(client):
    sample(client)
    sb = client.post("/api/v1/sandbox/faults", json={"fault": "checkout_outage"}).json()
    assert any(f["running_id"] for f in sb["faults"])
    assert client.post("/api/v1/sandbox/feed/jump", json={"hours": 12}).status_code == 200
    rows = client.get("/api/v1/problems?status=active").json()
    assert rows, "the fault should open a problem"
    p = client.get(f"/api/v1/problems/{rows[0]['id']}").json()
    assert p["cause"]["name"] == "Checkout errors"
    assert p["trace"][0]["role"] == "cause" and p["trace"][-1]["role"] == "noticed"
    assert p["narrative"] and p["next_action"] == "acknowledge"
    truth = client.get("/api/v1/sandbox").json()["ground_truth"]
    assert truth[0]["detected"] and truth[0]["root_correct"]

    p = client.post(f"/api/v1/problems/{p['id']}/acknowledge").json()
    assert p["status"] == "acknowledged" and p["next_action"] == "approve"
    p = client.post(f"/api/v1/problems/{p['id']}/approve", json={"note": "Rolled back"}).json()
    assert p["status"] == "actioned"
    p = client.post(f"/api/v1/problems/{p['id']}/resolve").json()
    assert p["status"] == "resolved"
    assert client.post(f"/api/v1/problems/{p['id']}/feedback", json={"verdict": "correct"}).status_code == 204
    kinds = [e["kind"] for e in client.get(f"/api/v1/problems/{p['id']}").json()["timeline"]]
    assert kinds[:1] == ["opened"] and {"acknowledged", "action_approved", "resolved", "feedback"} <= set(kinds)


def test_cause_outside_the_readers_view_is_redacted(client, owner_engine):
    s = sample(client)
    client.post("/api/v1/sandbox/faults", json={"fault": "carrier_delay"})
    client.post("/api/v1/sandbox/feed/jump", json={"hours": 14})
    rows = client.get("/api/v1/problems?status=active").json()
    assert rows
    tid = tenant_id(owner_engine, s["slug"])
    sam = user_id(owner_engine, tid, "Sam Patel")          # viewer in Customer Care
    marcus = user_id(owner_engine, tid, "Marcus Webb")     # Fulfilment lead
    views = client.get(f"/api/v1/problems/{rows[0]['id']}/compare", params={"users": [str(sam), str(marcus)]}).json()
    by_name = {v["user"]["name"]: v for v in views}
    m = by_name["Marcus Webb"]
    assert m["visible"] and m["problem"]["cause"]["name"] == "Carrier delay" and m["can_act"]
    sv = by_name["Sam Patel"]
    if sv["visible"]:   # the problem reached Customer Care's tickets: Sam sees it, but not its cause
        assert sv["problem"]["cause"]["visible"] is False and sv["problem"]["cause"]["name"] is None
        assert "Carrier delay" not in sv["problem"]["narrative"]
        assert any(step["role"] == "hidden" for step in sv["problem"]["trace"])
        assert not sv["can_act"]


def test_other_companies_cannot_see_a_problem(client):
    sample(client)
    client.post("/api/v1/sandbox/faults", json={"fault": "checkout_outage"})
    client.post("/api/v1/sandbox/feed/jump", json={"hours": 12})
    pid = client.get("/api/v1/problems").json()[0]["id"]
    client.post("/api/v1/auth/logout")
    sample(client, "saas")
    assert client.get(f"/api/v1/problems/{pid}").status_code == 404


def test_links_need_every_department_to_confirm(client, db, owner_engine):
    s = sample(client)
    tid = tenant_id(owner_engine, s["slug"])
    leah, priya = user_id(owner_engine, tid, "Leah Kim"), user_id(owner_engine, tid, "Priya Nair")
    with db.tenant(tid) as conn:
        ms = {m.key: m for m in metrics.all_metrics(conn)}
        p_leah = access.policy_for(conn, leah)
        link_id = metrics.declare_link(conn, tid, p_leah, Actor("user", leah), src_id=ms["email_signups"].id,
                                       dst_id=ms["checkout_errors"].id, lag_min=0, lag_max=2)
        status = conn.execute(text("select status from link where id = :l"), {"l": link_id}).scalar_one()
        assert status == "proposed"   # Marketing confirmed its side; Web & Product has not
        metrics.confirm_link(conn, tid, access.policy_for(conn, priya), Actor("user", priya), link_id)
        status = conn.execute(text("select status from link where id = :l"), {"l": link_id}).scalar_one()
        assert status == "approved"


def test_worker_advances_running_feeds_and_analyses(client, db, owner_engine):
    s = sample(client)
    tid = tenant_id(owner_engine, s["slug"])
    with owner_engine.begin() as c:
        before = c.execute(text("select count(*) from reading where tenant_id = :t"), {"t": tid}).scalar_one()
        c.execute(text("update feed set speed = 1, advanced_at = advanced_at - interval '5 seconds' "
                       "where tenant_id = :t"), {"t": tid})
    Worker(db).tick()
    with owner_engine.connect() as c:
        after = c.execute(text("select count(*) from reading where tenant_id = :t"), {"t": tid}).scalar_one()
        beat = c.execute(text("select beat_at from worker_heartbeat")).scalar_one()
    assert after - before >= 5 * 16 and beat is not None


def test_quiet_problem_resolves_itself(client, db, owner_engine):
    s = sample(client)
    tid = tenant_id(owner_engine, s["slug"])
    client.post("/api/v1/sandbox/faults", json={"fault": "ad_budget_cut"})
    client.post("/api/v1/sandbox/feed/jump", json={"hours": 10})
    fault = client.get("/api/v1/sandbox").json()["faults"]
    running = next(f["running_id"] for f in fault if f["key"] == "ad_budget_cut")
    client.post(f"/api/v1/sandbox/faults/{running}/stop")
    for _ in range(4):
        client.post("/api/v1/sandbox/feed/jump", json={"hours": 12})
    with db.tenant(tid) as conn:
        open_rows = problems.list_problems(conn, access.policy_for(conn, user_id(owner_engine, tid, "Elena Ruiz")),
                                           uuid.uuid4(), status="active")
    assert open_rows == []


def test_feed_speed_is_one_of_the_presets(client):
    sample(client)
    assert client.patch("/api/v1/sandbox/feed", json={"speed": 2.5}).status_code == 422
    assert client.patch("/api/v1/sandbox/feed", json={"speed": 6.0, "status": "paused"}).json()["feed"]["status"] == "paused"

