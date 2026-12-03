"""Security headers and cross-site request protection."""
from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from .errors import problem

UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})
CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


class SecurityHeaders(BaseHTTPMiddleware):
    def __init__(self, app, *, hsts: bool) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.hsts = hsts

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        h = response.headers
        h.setdefault("Content-Security-Policy", CSP)
        h["X-Content-Type-Options"] = "nosniff"
        h["Referrer-Policy"] = "no-referrer"
        h["X-Frame-Options"] = "DENY"
        h["Cross-Origin-Opener-Policy"] = "same-origin"
        if request.url.path.startswith("/api"):
            h["Cache-Control"] = "no-store"
        if self.hsts:
            h["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


class SameOriginWrites(BaseHTTPMiddleware):
    """Unsafe requests to the cookie-authenticated API must come from the site's own origin.

    Requests authenticated by an API key (`Authorization: Bearer kk_…`) carry no ambient credentials and are
    exempt; those routes never read the session cookie."""

    def __init__(self, app, *, origin: str) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.origin = origin

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.method in UNSAFE and request.url.path.startswith("/api"):
            bearer = request.headers.get("authorization", "").startswith("Bearer kk_")
            origin = request.headers.get("origin")
            same_site = request.headers.get("sec-fetch-site") == "same-origin"
            if not bearer and not (origin == self.origin or (origin is None and same_site)):
                return problem(403, "Not allowed", "This request must come from the Kairo app.")
        return await call_next(request)
