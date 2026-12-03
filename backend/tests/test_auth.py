"""Sign-up, sign-in, sessions and request protection."""
from __future__ import annotations

from fastapi.testclient import TestClient
from helpers import PASSWORD, sign_up


def test_sign_up_creates_a_company_and_signs_the_owner_in(client: TestClient):
    acct = sign_up(client, company="Lumen Home")
    cookie = client.cookies.jar
    assert any(c.name == "kairo_session" and c.path == "/api" for c in cookie)
    s = client.get("/api/v1/auth/session").json()
    assert s["tenant"]["slug"] == acct["slug"] and s["tenant"]["mode"] == "live"
    assert s["branding"]["display_name"] == "Lumen Home"
    assert "members.manage" in s["permissions"] and s["viewing_as"] is None
    units = client.get("/api/v1/org-units").json()
    assert [(u["name"], u["depth"]) for u in units] == [("Lumen Home", 0)]


def test_session_cookie_is_http_only_and_scoped_to_the_api(client: TestClient):
    r = client.post("/api/v1/auth/signup", json={"company_name": "Acme", "slug": "acme-cookie-test",
                                                 "name": "A", "email": "a@acme-cookie.com", "password": PASSWORD})
    header = r.headers["set-cookie"].lower()
    assert "httponly" in header and "path=/api" in header and "samesite=lax" in header


def test_weak_password_and_bad_email_are_explained_per_field(client: TestClient):
    r = client.post("/api/v1/auth/signup", json={"company_name": "Acme", "slug": "acme-weak",
                                                 "name": "A", "email": "nope", "password": "1234567890"})
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["errors"]}
    assert fields == {"email", "password"}
    assert r.headers["content-type"].startswith("application/problem+json")


def test_taken_and_reserved_slugs(client: TestClient):
    acct = sign_up(client)
    assert client.get("/api/v1/auth/slug-check", params={"slug": acct["slug"]}).json()["available"] is False
    reserved = client.get("/api/v1/auth/slug-check", params={"slug": "admin"}).json()
    assert reserved["problem"] == "This address is reserved."
    r = client.post("/api/v1/auth/signup", json={"company_name": "X", "slug": acct["slug"], "name": "B",
                                                 "email": "b@example.com", "password": PASSWORD})
    assert r.status_code == 409


def test_login_errors_do_not_say_which_part_was_wrong(client: TestClient):
    acct = sign_up(client)
    client.cookies.clear()
    wrong_pw = client.post("/api/v1/auth/login", json={"email": acct["email"], "password": "not-the-password-1"})
    no_user = client.post("/api/v1/auth/login", json={"email": "ghost@example.com", "password": PASSWORD})
    assert wrong_pw.status_code == no_user.status_code == 401
    assert wrong_pw.json()["detail"] == no_user.json()["detail"]


def test_same_person_in_two_companies_chooses_one(client: TestClient):
    email = "pat@shared-example.com"
    a = sign_up(client, company="Alpha Foods", email=email)
    b = sign_up(client, company="Beta Cloud", email=email)
    client.cookies.clear()
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD}).json()
    assert r["status"] == "choose_company"
    assert [c["name"] for c in r["companies"]] == ["Alpha Foods", "Beta Cloud"]
    assert client.get("/api/v1/auth/session").status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD, "company": b["slug"]})
    assert r.json()["status"] == "signed_in"
    assert client.get("/api/v1/auth/session").json()["tenant"]["slug"] == b["slug"] != a["slug"]


def test_logout_ends_the_session(client: TestClient):
    sign_up(client)
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/session").status_code == 401


def test_a_stolen_cookie_value_from_a_logged_out_session_is_useless(client: TestClient):
    sign_up(client)
    secret = client.cookies.get("kairo_session")
    client.post("/api/v1/auth/logout")
    client.cookies.set("kairo_session", secret, path="/api")
    assert client.get("/api/v1/auth/session").status_code == 401


def test_repeated_failures_are_throttled(client: TestClient):
    acct = sign_up(client)
    client.cookies.clear()
    codes = [client.post("/api/v1/auth/login", json={"email": acct["email"], "password": f"wrong-{i}-password"}
                         ).status_code for i in range(12)]
    assert codes[:10] == [401] * 10 and codes[-1] == 429


def test_unsafe_requests_from_another_origin_are_refused(client: TestClient):
    r = client.post("/api/v1/auth/login", json={"email": "a@b.co", "password": "x" * 12},
                    headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r = client.post("/api/v1/auth/login", json={"email": "a@b.co", "password": "x" * 12}, headers={"Origin": ""})
    assert r.status_code == 403


def test_security_headers(client: TestClient):
    h = client.get("/api/v1/health/live").headers
    assert h["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["cache-control"] == "no-store"
