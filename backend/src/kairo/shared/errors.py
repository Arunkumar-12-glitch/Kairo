"""Domain errors. The HTTP layer maps each to a status and an RFC 9457 problem document."""
from __future__ import annotations

from typing import Any


class DomainError(Exception):
    status = 400
    title = "Request failed"

    def __init__(self, detail: str, *, errors: list[dict[str, Any]] | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.errors = errors or []


class Invalid(DomainError):
    status, title = 422, "Invalid request"


class Unauthenticated(DomainError):
    status, title = 401, "Sign in required"


class Forbidden(DomainError):
    """The caller can see the resource but may not do this to it."""
    status, title = 403, "Not allowed"


class NotFound(DomainError):
    """The resource does not exist or the caller cannot see it. The two are indistinguishable on purpose."""
    status, title = 404, "Not found"


class Conflict(DomainError):
    status, title = 409, "Conflict"


class RateLimited(DomainError):
    status, title = 429, "Too many attempts"
