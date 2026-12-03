"""Per-request authentication and authorization dependencies.

Every route declares exactly one of `public`, `signed_in` or `require(permission)`; tests/test_routes.py fails
if a route declares none. A signed-in request runs in one tenant transaction that commits before the response
is sent (`scope="function"`), so a failed commit is never reported as success.
"""
from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy import Connection

from kairo.access import service as access
from kairo.access.domain import Permission, Policy
from kairo.identity import service as identity
from kairo.identity.domain import Session
from kairo.shared.actor import Actor
from kairo.shared.db import Database
from kairo.shared.errors import Forbidden, Unauthenticated

SESSION_COOKIE = "kairo_session"
POLICY_MARK = "__kairo_policy__"


@dataclass
class RequestContext:
    conn: Connection
    session: Session
    policy: Policy

    @property
    def tenant_id(self) -> UUID:
        return self.session.tenant_id

    @property
    def user_id(self) -> UUID:
        """The person whose view is shown: the viewed member during view-as, otherwise the signed-in person."""
        return self.session.view_as_user_id or self.session.user_id

    @property
    def actor(self) -> Actor:
        return Actor("user", self.session.user_id, acting_as_id=self.session.view_as_user_id)

    @property
    def read_only(self) -> bool:
        return self.session.view_as_user_id is not None

    def refresh_policy(self) -> None:
        """Reload after a change to the department tree, so the response reflects it."""
        self.policy = access.policy_for(self.conn, self.user_id)

    def ensure_can_change(self) -> None:
        if self.session.view_as_user_id is not None:
            raise Forbidden("You're viewing as someone else. Stop viewing as them to make changes.")


def database(request: Request) -> Database:
    return request.app.state.db


def _context(request: Request) -> Iterator[RequestContext]:
    secret = request.cookies.get(SESSION_COOKIE)
    db: Database = request.app.state.db
    session = identity.resolve_session(db, secret, request.app.state.session_policy) if secret else None
    if session is None:
        raise Unauthenticated("Sign in to continue.")
    with db.tenant(session.tenant_id) as conn:
        identity.touch(conn, session)
        policy = access.policy_for(conn, session.view_as_user_id or session.user_id)
        yield RequestContext(conn, session, policy)


def _mark(fn: Callable[..., object], kind: str) -> Callable[..., object]:
    setattr(fn, POLICY_MARK, kind)
    return fn


def public() -> None:
    """No sign-in needed."""


_mark(public, "public")


def signed_in(ctx: Annotated[RequestContext, Depends(_context, scope="function")]) -> RequestContext:
    return ctx


_mark(signed_in, "signed_in")


def require(permission: Permission) -> Callable[..., RequestContext]:
    """Signed in and holding the permission somewhere (or company-wide for root-only permissions).
    Routes on a specific resource check its unit again in the service."""
    def dependency(ctx: Annotated[RequestContext, Depends(_context, scope="function")]) -> RequestContext:
        if not ctx.policy.can(permission):
            raise Forbidden(f"You don't have permission to do this ({permission.value}).")
        return ctx
    dependency.__name__ = f"require_{permission.name.lower()}"
    return _mark(dependency, f"require:{permission.value}")  # type: ignore[return-value]


Ctx = Annotated[RequestContext, Depends(signed_in)]
Db = Annotated[Database, Depends(database)]
