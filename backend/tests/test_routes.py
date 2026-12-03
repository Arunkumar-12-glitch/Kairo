"""Every API route declares how it is authorized: public, signed in, or a named permission."""
from __future__ import annotations

from fastapi.routing import iter_route_contexts

from kairo.http.app import create_app
from kairo.http.context import POLICY_MARK


def _api_routes(app):
    return [r for r in iter_route_contexts(app.routes) if hasattr(r, "dependant") and r.path.startswith("/api/v1")]


def _marks(route) -> list[str]:
    found = []

    def walk(dep):
        if mark := getattr(dep.call, POLICY_MARK, None):
            found.append(mark)
        for sub in dep.dependencies:
            walk(sub)
    walk(route.dependant)
    return found


def test_every_route_declares_an_authorization_policy(settings, db):
    routes = _api_routes(create_app(settings, db))
    missing = [f"{sorted(r.methods)} {r.path}" for r in routes if not _marks(r)]
    assert len(routes) > 5 and not missing, missing


def test_signed_out_requests_are_rejected_everywhere_but_public_routes(client, settings, db):
    for r in _api_routes(create_app(settings, db)):
        if "public" in _marks(r) or "{" in r.path:
            continue
        for method in r.methods:
            resp = client.request(method, r.path, json={})
            assert resp.status_code == 401, (method, r.path, resp.status_code)
