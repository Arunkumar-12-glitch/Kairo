"""Slice 3: invitations, password resets, departments, roles, the access explainer and view-as."""
from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import PASSWORD, sign_up


def roles(client: TestClient) -> dict[str, str]:
    return {r["key"]: r["id"] for r in client.get("/api/v1/roles").json()}


def root(client: TestClient) -> str:
    return next(d["id"] for d in client.get("/api/v1/departments").json() if d["parent_id"] is None)


def token_of(url: str) -> str:
    return url.rsplit("/", 1)[1]


def test_invite_accept_and_sign_in(client: TestClient):
    sign_up(client)
    sales = client.post("/api/v1/departments", json={"name": "Sales"}).json()
    r = client.post("/api/v1/invitations", json={"email": "sam@example.com", "name": "Sam", "role_id": roles(client)["viewer"],
                                                 "unit_id": sales["id"]})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["member"]["status"] == "invited" and "/invite/" in body["link"]["url"]
    token = token_of(body["link"]["url"])
    client.post("/api/v1/auth/logout")
    info = client.get(f"/api/v1/auth/invitations/{token}").json()
    assert info["state"] == "open" and info["email"] == "sam@example.com"
    assert client.post(f"/api/v1/auth/invitations/{token}/accept", json={"name": "Sam Lee", "password": "short"}).status_code == 422
    assert client.post(f"/api/v1/auth/invitations/{token}/accept", json={"name": "Sam Lee", "password": PASSWORD}).status_code == 200
    s = client.get("/api/v1/auth/session").json()
    assert s["user"]["name"] == "Sam Lee" and "members.manage" not in s["permissions"]
    assert client.get(f"/api/v1/auth/invitations/{token}").json()["state"] == "accepted"
    assert client.get("/api/v1/departments").status_code == 200
    assert client.post("/api/v1/departments", json={"name": "Nope"}).status_code == 403


def test_duplicate_email_and_revoke(client: TestClient):
    sign_up(client)
    rid, unit = roles(client)["viewer"], root(client)
    body = client.post("/api/v1/invitations", json={"email": "a@example.com", "name": "A", "role_id": rid, "unit_id": unit}).json()
    again = client.post("/api/v1/invitations", json={"email": "A@example.com", "name": "A", "role_id": rid, "unit_id": unit})
    assert again.status_code == 409
    uid = body["member"]["id"]
    assert client.delete(f"/api/v1/invitations/{uid}").status_code == 204
    assert client.get(f"/api/v1/auth/invitations/{token_of(body['link']['url'])}").status_code == 404


def test_last_owner_is_protected(client: TestClient):
    sign_up(client)
    me = client.get("/api/v1/auth/session").json()["user"]["id"]
    member = client.get(f"/api/v1/members/{me}").json()
    owner = next(a for a in member["assignments"] if a["role_key"] == "owner")
    r = client.delete(f"/api/v1/members/{me}/assignments/{owner['id']}")
    assert r.status_code == 409
    assert client.patch(f"/api/v1/members/{me}", json={"status": "disabled"}).status_code == 409


def test_departments_leads_and_moves(client: TestClient):
    sign_up(client)
    me = client.get("/api/v1/auth/session").json()["user"]["id"]
    ops = client.post("/api/v1/departments", json={"name": "Operations", "lead_user_id": me}).json()
    wh = client.post("/api/v1/departments", json={"name": "Warehouse", "parent_id": ops["id"]}).json()
    assert ops["lead"]["id"] == me and wh["depth"] == 2
    assert client.post("/api/v1/departments", json={"name": "operations"}).status_code == 409
    assert client.patch(f"/api/v1/departments/{ops['id']}", json={"parent_id": wh["id"]}).status_code == 409
    moved = client.patch(f"/api/v1/departments/{wh['id']}", json={"parent_id": root(client)}).json()
    assert moved["depth"] == 1
    assert client.delete(f"/api/v1/departments/{ops['id']}").status_code == 204
    assert client.get("/api/v1/members/" + me).json()["leads"] == []


def test_custom_roles(client: TestClient):
    sign_up(client)
    r = client.post("/api/v1/roles", json={"name": "Data steward", "permissions": ["metrics.view", "metrics.manage"]})
    assert r.status_code == 201 and r.json()["builtin"] is False
    rid = r.json()["id"]
    assert client.post("/api/v1/roles", json={"name": "Bad", "permissions": ["root.everything"]}).status_code == 422
    assert client.patch(f"/api/v1/roles/{rid}", json={"permissions": ["metrics.view"]}).json()["permissions"] == ["metrics.view"]
    builtin = roles(client)["viewer"]
    assert client.patch(f"/api/v1/roles/{builtin}", json={"name": "x"}).status_code == 409
    me = client.get("/api/v1/auth/session").json()["user"]["id"]
    client.post(f"/api/v1/members/{me}/assignments", json={"role_id": rid, "unit_id": root(client)})
    assert client.delete(f"/api/v1/roles/{rid}").status_code == 409


def test_explain_and_view_as(client: TestClient):
    sign_up(client)
    care = client.post("/api/v1/departments", json={"name": "Care"}).json()
    other = client.post("/api/v1/departments", json={"name": "Other"}).json()
    inv = client.post("/api/v1/invitations", json={"email": "v@example.com", "name": "Vi", "role_id": roles(client)["viewer"],
                                                   "unit_id": care["id"]}).json()
    vid = inv["member"]["id"]
    yes = client.get("/api/v1/access/explain", params={"user_id": vid, "permission": "metrics.view", "unit_id": care["id"]}).json()
    no = client.get("/api/v1/access/explain", params={"user_id": vid, "permission": "metrics.view", "unit_id": other["id"]}).json()
    assert yes["allowed"] and yes["role"] == "Viewer" and not no["allowed"]
    assert client.post("/api/v1/auth/view-as", json={"user_id": vid}).status_code == 409   # invited, not active
    token = token_of(inv["link"]["url"])
    # accept in a separate client so the admin stays signed in
    other_client = TestClient(client.app, headers=dict(client.headers))
    other_client.post(f"/api/v1/auth/invitations/{token}/accept", json={"name": "Vi", "password": PASSWORD})
    assert client.post("/api/v1/auth/view-as", json={"user_id": vid}).status_code == 204
    s = client.get("/api/v1/auth/session").json()
    assert s["viewing_as"]["id"] == vid and "members.manage" not in s["permissions"]
    assert s["scope"] == {"roles": ["Viewer in Care"], "whole_company": False, "departments": ["Care"],
                          "departments_total": 2}
    assert client.post("/api/v1/departments", json={"name": "X"}).status_code == 403
    assert client.delete("/api/v1/auth/view-as").status_code == 204
    back = client.get("/api/v1/auth/session").json()
    assert back["viewing_as"] is None and back["scope"]["whole_company"] and back["scope"]["departments"] == []


def test_reset_link_sets_a_new_password(client: TestClient):
    owner = sign_up(client)
    me = client.get("/api/v1/auth/session").json()["user"]["id"]
    link = client.post(f"/api/v1/members/{me}/reset-link").json()["url"]
    client.post("/api/v1/auth/logout")
    token = token_of(link)
    assert client.get(f"/api/v1/auth/password-reset/{token}").json()["email"] == owner["email"]
    new = "quartz-lantern-river-77"
    assert client.post(f"/api/v1/auth/password-reset/{token}", json={"password": new}).status_code == 200
    assert client.get(f"/api/v1/auth/password-reset/{token}").status_code == 404
    client.post("/api/v1/auth/logout")
    assert client.post("/api/v1/auth/login", json={"email": owner["email"], "password": new}).status_code == 200
    assert client.post("/api/v1/auth/password-reset", json={"email": "nobody@example.com"}).status_code == 202
