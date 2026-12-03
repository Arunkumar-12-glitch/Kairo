"""Sign-up, sign-in and sessions."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.access import service as access
from kairo.audit import service as audit
from kairo.shared.actor import Actor
from kairo.shared.clock import utcnow
from kairo.shared.db import Database, set_tenant
from kairo.shared.errors import Invalid, NotFound, Unauthenticated
from kairo.tenancy import service as tenancy
from kairo.tenancy.domain import Mode

from . import passwords
from .domain import Session, SessionToken, User, email_problem, normalise_email, token_hash

GENERIC_LOGIN_ERROR = "That email and password don't match an account."


@dataclass(frozen=True)
class SessionPolicy:
    idle: timedelta
    absolute: timedelta


@dataclass(frozen=True)
class SignUp:
    company_name: str
    slug: str
    name: str
    email: str
    password: str
    mode: Mode = "live"
    scenario: str | None = None      # set for a sample company: a sandbox made from this scenario


@dataclass(frozen=True)
class Company:
    slug: str
    name: str


@dataclass(frozen=True)
class LoggedIn:
    token: SessionToken
    tenant_id: UUID
    user_id: UUID


@dataclass(frozen=True)
class ChooseCompany:
    companies: list[Company]


def _field_errors(s: SignUp) -> list[dict[str, str]]:
    errors = []
    if not 1 <= len(s.company_name.strip()) <= 80:
        errors.append({"field": "company_name", "message": "Enter the company name (up to 80 characters)."})
    if not 1 <= len(s.name.strip()) <= 80:
        errors.append({"field": "name", "message": "Enter your name (up to 80 characters)."})
    if msg := email_problem(normalise_email(s.email)):
        errors.append({"field": "email", "message": msg})
    if msg := passwords.problem(s.password, email=s.email, company=s.company_name):
        errors.append({"field": "password", "message": msg})
    return errors


def sign_up(db: Database, s: SignUp, sessions: SessionPolicy, *, ip: str | None, user_agent: str | None
            ) -> tuple[LoggedIn, UUID]:
    """Creates a company with its root department, the first owner and their session, in one transaction."""
    if errors := _field_errors(s):
        raise Invalid("Some details need changing.", errors=errors)
    email = normalise_email(s.email)
    with db.unscoped() as conn:
        tenant_id = tenancy.create_tenant(conn, slug=s.slug.strip().lower(), name=s.company_name.strip(), mode=s.mode)
        set_tenant(conn, tenant_id)
        tenancy.init_branding(conn, tenant_id, s.company_name.strip())
        root = tenancy.create_unit(conn, tenant_id, s.company_name.strip(), None)
        user_id = conn.execute(text("""
            insert into app_user (tenant_id, email, name, status, password_hash, last_seen_at)
            values (:t, :e, :n, 'active', :h, now()) returning id
        """), {"t": tenant_id, "e": email, "n": s.name.strip(), "h": passwords.hash_password(s.password)}).scalar_one()
        access.assign(conn, tenant_id, user_id=user_id, role_id=access.builtin_role_id(conn, "owner"),
                      unit_id=root.id, granted_by=None)
        actor = Actor("user", user_id)
        audit.record(conn, tenant_id, actor, "tenant.created", "tenant", tenant_id, {"slug": s.slug, "mode": s.mode})
        audit.record(conn, tenant_id, actor, "member.joined", "user", user_id, {"role": "owner"})
        if s.scenario:
            from kairo.simulation import service as simulation

            simulation.create_sample(conn, tenant_id, user_id, root.id, s.scenario, s.slug.strip().lower())
        token = _open_session(conn, tenant_id, user_id, sessions, ip=ip, user_agent=user_agent)
    return LoggedIn(token, tenant_id, user_id), root.id


def log_in(db: Database, email: str, password: str, company_slug: str | None, sessions: SessionPolicy, *,
           ip: str | None, user_agent: str | None) -> LoggedIn | ChooseCompany:
    email = normalise_email(email)
    with db.unscoped() as conn:
        candidates = conn.execute(text("select * from kairo_login_candidates(:e)"), {"e": email}).all()
    if not candidates:
        passwords.verify(None, password)            # same cost as a wrong password
        raise Unauthenticated(GENERIC_LOGIN_ERROR)
    matches = [c for c in candidates if passwords.verify(c.password_hash, password)]
    if company_slug:
        matches = [c for c in matches if c.tenant_slug == company_slug.strip().lower()]
    if not matches:
        raise Unauthenticated(GENERIC_LOGIN_ERROR)
    if len(matches) > 1:
        return ChooseCompany(sorted((Company(c.tenant_slug, c.tenant_name) for c in matches), key=lambda c: c.name))
    m = matches[0]
    with db.tenant(m.tenant_id) as conn:
        token = _open_session(conn, m.tenant_id, m.user_id, sessions, ip=ip, user_agent=user_agent)
        conn.execute(text("update app_user set last_seen_at = now() where id = :u"), {"u": m.user_id})
        audit.record(conn, m.tenant_id, Actor("user", m.user_id), "session.started", "user", m.user_id, {"ip": ip})
    return LoggedIn(token, m.tenant_id, m.user_id)


def open_session_for(db: Database, tenant_id: UUID, user_id: UUID, sessions: SessionPolicy, *, ip: str | None,
                     user_agent: str | None) -> LoggedIn:
    """Signs a person in after a flow that already proved who they are (accepting an invitation, resetting)."""
    with db.tenant(tenant_id) as conn:
        token = _open_session(conn, tenant_id, user_id, sessions, ip=ip, user_agent=user_agent)
        audit.record(conn, tenant_id, Actor("user", user_id), "session.started", "user", user_id, {"ip": ip})
    return LoggedIn(token, tenant_id, user_id)


def _open_session(conn: Connection, tenant_id: UUID, user_id: UUID, sessions: SessionPolicy, *,
                  ip: str | None, user_agent: str | None) -> SessionToken:
    token = SessionToken.new()
    conn.execute(text("""
        insert into user_session (token_hash, tenant_id, user_id, expires_at, ip, user_agent)
        values (:h, :t, :u, now() + :absolute, :ip, :ua)
    """), {"h": token.hash, "t": tenant_id, "u": user_id, "absolute": sessions.absolute, "ip": ip,
           "ua": (user_agent or "")[:300]})
    return token


def resolve_session(db: Database, secret: str, sessions: SessionPolicy) -> Session | None:
    """The session for a cookie value, or None if unknown, expired, idle too long, or the person or company is
    disabled. Uses the cross-tenant lookup because the tenant is not known until the session is found."""
    with db.unscoped() as conn:
        r = conn.execute(text("select * from kairo_session_resolve(:h)"), {"h": token_hash(secret)}).first()
    if r is None:
        return None
    s = Session(token_hash(secret), r.tenant_id, r.user_id, r.view_as_user_id, r.created_at, r.last_used_at,
                r.expires_at)
    return s if s.is_live(utcnow(), sessions.idle) else None


def touch(conn: Connection, session: Session) -> None:
    """Extends the idle window, at most once a minute to keep writes rare."""
    if utcnow() - session.last_used_at > timedelta(minutes=1):
        conn.execute(text("update user_session set last_used_at = now() where token_hash = :h"),
                     {"h": session.token_hash})


def log_out(conn: Connection, session: Session) -> None:
    conn.execute(text("delete from user_session where token_hash = :h"), {"h": session.token_hash})


def log_out_everywhere(conn: Connection, user_id: UUID) -> int:
    return conn.execute(text("delete from user_session where user_id = :u"), {"u": user_id}).rowcount


def get_user(conn: Connection, user_id: UUID) -> User:
    r = conn.execute(text("select id, email, name, title, status from app_user where id = :u"), {"u": user_id}).first()
    if r is None:
        raise NotFound("That person does not exist.")
    return User(r.id, r.email, r.name, r.title, r.status)


def email_taken(conn: Connection, email: str) -> bool:
    return conn.execute(text("select 1 from app_user where lower(email) = :e"),
                        {"e": normalise_email(email)}).first() is not None

