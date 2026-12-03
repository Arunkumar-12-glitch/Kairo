"""People and access administration (system design §6): members and their role assignments, invitations,
password resets, departments and their leads, custom roles, the access explainer and view-as.

Every change is checked against the acting person's policy here, audited, and announced on the outbox. The
policy decision itself stays in access.domain.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.access import service as access
from kairo.access.domain import BUILTIN_ROLES, DESCRIPTIONS, ROOT_ONLY, Allow, Permission, Policy
from kairo.audit import service as audit
from kairo.identity import passwords
from kairo.identity.domain import SessionToken, email_problem, normalise_email, token_hash
from kairo.shared.actor import Actor
from kairo.shared.db import Database
from kairo.shared.errors import Conflict, Forbidden, Invalid, NotFound
from kairo.shared.events import emit
from kairo.tenancy import service as tenancy

log = logging.getLogger("kairo.mail")
INVITE_TTL = timedelta(days=7)
RESET_TTL = timedelta(hours=2)


def _admin(policy: Policy, permission: Permission = Permission.MEMBERS_MANAGE) -> None:
    if not policy.can(permission):
        raise Forbidden("Only company admins can change people and access.")


# --- members ---------------------------------------------------------------------------------------------------

def _assignments(conn: Connection, user_ids: list[UUID] | None = None) -> dict[UUID, list[dict[str, Any]]]:
    rows = conn.execute(text(f"""
        select a.id, a.user_id, a.org_unit_id, u.name as unit_name, r.id as role_id, r.key, r.name as role_name,
               a.expires_at
          from role_assignment a join role r on r.id = a.role_id join org_unit u on u.id = a.org_unit_id
         {'where a.user_id = any(cast(:ids as uuid[]))' if user_ids is not None else ''}
         order by u.path, r.name
    """), {"ids": user_ids} if user_ids is not None else {})
    out: dict[UUID, list[dict[str, Any]]] = {}
    for r in rows:
        out.setdefault(r.user_id, []).append({"id": r.id, "unit_id": r.org_unit_id, "unit_name": r.unit_name,
                                              "role_id": r.role_id, "role_key": r.key, "role_name": r.role_name,
                                              "expires_at": r.expires_at})
    return out


def list_members(conn: Connection, policy: Policy) -> list[dict[str, Any]]:
    """Admins see everyone, invitations included. Others see people with a role in a department they can see."""
    admin = policy.can(Permission.MEMBERS_MANAGE)
    rows = conn.execute(text("""
        select u.id, u.name, u.email, u.title, u.status, u.last_seen_at, u.created_at,
               (select max(i.expires_at) from invitation i where i.user_id = u.id and i.accepted_at is null
                  and i.revoked_at is null) as invite_expires_at,
               u.password_hash is not null as can_sign_in
          from app_user u order by lower(u.name)
    """)).all()
    assignments = _assignments(conn)
    visible = policy.visible_units(Permission.ORG_VIEW)
    out = []
    for r in rows:
        mine = assignments.get(r.id, [])
        if not admin and (r.status != "active" or not any(a["unit_id"] in visible for a in mine)):
            continue
        out.append({"id": r.id, "name": r.name, "email": r.email, "title": r.title,
                    "status": r.status, "last_seen_at": r.last_seen_at, "created_at": r.created_at,
                    "invite_expires_at": r.invite_expires_at, "can_sign_in": r.can_sign_in,
                    "assignments": mine if admin else [a for a in mine if a["unit_id"] in visible]})
    return out


def get_member(conn: Connection, policy: Policy, user_id: UUID) -> dict[str, Any]:
    m = next((m for m in list_members(conn, policy) if m["id"] == user_id), None)
    if m is None:
        raise NotFound("That person does not exist.")
    target = access.policy_for(conn, user_id)
    units = tenancy.units(conn)
    m["access"] = [{"unit_id": uid, "unit_name": units[uid].name, "permissions": sorted(p.value for p in perms)}
                   for uid, perms in sorted(target.effective().items(), key=lambda kv: units[kv[0]].path)]
    m["leads"] = [{"id": r.id, "name": r.name} for r in conn.execute(
        text("select id, name from org_unit where lead_user_id = :u order by path"), {"u": user_id})]
    return m


def update_member(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID,
                  changes: dict[str, Any]) -> None:
    _admin(policy)
    user = conn.execute(text("select id, status from app_user where id = :u"), {"u": user_id}).first()
    if user is None:
        raise NotFound("That person does not exist.")
    sets: dict[str, Any] = {}
    if "name" in changes and changes["name"] is not None:
        if not 1 <= len(changes["name"].strip()) <= 80:
            raise Invalid("Names are 1 to 80 characters.")
        sets["name"] = changes["name"].strip()
    if "title" in changes:
        sets["title"] = (changes["title"] or "").strip()[:80] or None
    if changes.get("status") in ("active", "disabled"):
        if user.status == "invited":
            raise Conflict("This person hasn't accepted their invitation yet. Revoke it instead.")
        if user_id == actor.id and changes["status"] == "disabled":
            raise Conflict("You can't disable your own account.")
        if changes["status"] == "disabled" and _is_last_owner(conn, user_id):
            raise Conflict("This is the company's only owner. Make someone else an owner first.")
        sets["status"] = changes["status"]
    if not sets:
        return
    conn.execute(text(f"update app_user set {', '.join(f'{k} = :{k}' for k in sets)} where id = :u"),
                 {**sets, "u": user_id})
    if sets.get("status") == "disabled":
        conn.execute(text("delete from user_session where user_id = :u or view_as_user_id = :u"), {"u": user_id})
    audit.record(conn, tenant_id, actor, "member.updated", "user", user_id, sets)
    emit(conn, tenant_id, "member.changed", user=str(user_id))


def _is_last_owner(conn: Connection, user_id: UUID, except_assignment: UUID | None = None) -> bool:
    owners = conn.execute(text("""
        select a.id, a.user_id from role_assignment a join role r on r.id = a.role_id and r.tenant_id is null
          join app_user u on u.id = a.user_id and u.status = 'active'
         where r.key = 'owner'
    """)).all()
    remaining = {o.user_id for o in owners if o.id != except_assignment and o.user_id != user_id}
    return any(o.user_id == user_id for o in owners) and not remaining


def _role(conn: Connection, role_id: UUID) -> Any:
    r = conn.execute(text("select id, tenant_id, key, name from role where id = :r"), {"r": role_id}).first()
    if r is None:
        raise NotFound("That role does not exist.")
    return r


def add_assignment(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID, role_id: UUID,
                   unit_id: UUID) -> UUID:
    _admin(policy)
    role = _role(conn, role_id)
    if role.key == "owner" and role.tenant_id is None and not _holds_owner(conn, actor.id):
        raise Forbidden("Only an owner can make someone an owner.")
    units = tenancy.units(conn)
    if unit_id not in units:
        raise NotFound("That department does not exist.")
    if conn.execute(text("select 1 from app_user where id = :u"), {"u": user_id}).first() is None:
        raise NotFound("That person does not exist.")
    if conn.execute(text("select 1 from role_assignment where user_id = :u and role_id = :r and org_unit_id = :o"),
                    {"u": user_id, "r": role_id, "o": unit_id}).first():
        raise Conflict("They already have this role in this department.")
    aid = access.assign(conn, tenant_id, user_id=user_id, role_id=role_id, unit_id=unit_id, granted_by=actor.id)
    audit.record(conn, tenant_id, actor, "role.assigned", "user", user_id,
                 {"role": role.key, "unit": units[unit_id].name})
    emit(conn, tenant_id, "member.changed", user=str(user_id))
    return aid


def _holds_owner(conn: Connection, user_id: UUID | None) -> bool:
    return user_id is not None and conn.execute(text("""
        select 1 from role_assignment a join role r on r.id = a.role_id
         where a.user_id = :u and r.key = 'owner' and r.tenant_id is null
    """), {"u": user_id}).first() is not None


def remove_assignment(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID,
                      assignment_id: UUID) -> None:
    _admin(policy)
    a = conn.execute(text("""
        select a.id, r.key, r.tenant_id, u.name as unit from role_assignment a join role r on r.id = a.role_id
          join org_unit u on u.id = a.org_unit_id where a.id = :a and a.user_id = :u
    """), {"a": assignment_id, "u": user_id}).first()
    if a is None:
        raise NotFound("That role assignment does not exist.")
    if a.key == "owner" and a.tenant_id is None:
        if not _holds_owner(conn, actor.id):
            raise Forbidden("Only an owner can remove an owner.")
        if _is_last_owner(conn, user_id, except_assignment=assignment_id):
            raise Conflict("This is the company's only owner. Make someone else an owner first.")
    conn.execute(text("delete from role_assignment where id = :a"), {"a": assignment_id})
    audit.record(conn, tenant_id, actor, "role.removed", "user", user_id, {"role": a.key, "unit": a.unit})
    emit(conn, tenant_id, "member.changed", user=str(user_id))


# --- invitations -----------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Invited:
    user_id: UUID
    secret: str


def invite(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, *, email: str, name: str,
           role_id: UUID, unit_id: UUID) -> Invited:
    _admin(policy)
    email = normalise_email(email)
    errors = []
    if msg := email_problem(email):
        errors.append({"field": "email", "message": msg})
    if not 1 <= len(name.strip()) <= 80:
        errors.append({"field": "name", "message": "Enter their name (up to 80 characters)."})
    if errors:
        raise Invalid("Some details need changing.", errors=errors)
    if conn.execute(text("select 1 from app_user where lower(email) = :e"), {"e": email}).first():
        raise Conflict("Someone with this email is already a member or invited.",
                       errors=[{"field": "email", "message": "Already a member or invited."}])
    limit = conn.execute(text("select max_members from tenant_limits")).scalar_one()
    count = conn.execute(text("select count(*) from app_user where status <> 'disabled'")).scalar_one()
    if count >= limit:
        raise Conflict(f"Your plan allows {limit} members. Disable someone or ask Kairo to raise the limit.")
    role = _role(conn, role_id)
    if role.key == "owner" and role.tenant_id is None and not _holds_owner(conn, actor.id):
        raise Forbidden("Only an owner can invite an owner.")
    if unit_id not in tenancy.units(conn):
        raise NotFound("That department does not exist.")
    user_id = conn.execute(text("""
        insert into app_user (tenant_id, email, name, status) values (:t, :e, :n, 'invited') returning id
    """), {"t": tenant_id, "e": email, "n": name.strip()}).scalar_one()
    access.assign(conn, tenant_id, user_id=user_id, role_id=role_id, unit_id=unit_id, granted_by=actor.id)
    secret = _new_invitation(conn, tenant_id, user_id, actor)
    audit.record(conn, tenant_id, actor, "member.invited", "user", user_id, {"email": email, "role": role.key})
    emit(conn, tenant_id, "member.changed", user=str(user_id))
    return Invited(user_id, secret)


def _new_invitation(conn: Connection, tenant_id: UUID, user_id: UUID, actor: Actor) -> str:
    token = SessionToken.new()
    conn.execute(text("update invitation set revoked_at = now() where user_id = :u and accepted_at is null "
                      "and revoked_at is null"), {"u": user_id})
    conn.execute(text("""
        insert into invitation (tenant_id, user_id, token_hash, invited_by, expires_at)
        values (:t, :u, :h, :by, now() + :ttl)
    """), {"t": tenant_id, "u": user_id, "h": token.hash, "by": actor.id, "ttl": INVITE_TTL})
    return token.secret


def resend_invitation(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID) -> str:
    _admin(policy)
    status = conn.execute(text("select status from app_user where id = :u"), {"u": user_id}).scalar()
    if status != "invited":
        raise Conflict("Only pending invitations can be sent again.")
    secret = _new_invitation(conn, tenant_id, user_id, actor)
    audit.record(conn, tenant_id, actor, "member.invitation_renewed", "user", user_id, {})
    return secret


def revoke_invitation(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID) -> None:
    _admin(policy)
    r = conn.execute(text("select email, status from app_user where id = :u"), {"u": user_id}).first()
    if r is None or r.status != "invited":
        raise Conflict("Only pending invitations can be revoked.")
    conn.execute(text("delete from app_user where id = :u"), {"u": user_id})
    audit.record(conn, tenant_id, actor, "member.invitation_revoked", "user", user_id, {"email": r.email})
    emit(conn, tenant_id, "member.changed", user=str(user_id))


def invitation_info(db: Database, secret: str) -> dict[str, Any]:
    with db.unscoped() as conn:
        r = conn.execute(text("select * from kairo_invitation_resolve(:h)"), {"h": token_hash(secret)}).first()
    if r is None or r.revoked_at is not None:
        raise NotFound("This invitation link isn't valid. Ask your admin for a new one.")
    from kairo.shared.clock import utcnow
    state = "accepted" if r.accepted_at else "expired" if r.expires_at < utcnow() else "open"
    return {"company": r.company, "email": r.email, "name": r.name, "state": state, "tenant_id": r.tenant_id,
            "user_id": r.user_id, "invitation_id": r.invitation_id}


def accept_invitation(db: Database, secret: str, *, name: str, password: str) -> tuple[UUID, UUID]:
    info = invitation_info(db, secret)
    if info["state"] == "accepted":
        raise Conflict("This invitation was already accepted. Sign in instead.")
    if info["state"] == "expired":
        raise Conflict("This invitation has expired. Ask your admin to send a new one.")
    errors = []
    if not 1 <= len(name.strip()) <= 80:
        errors.append({"field": "name", "message": "Enter your name (up to 80 characters)."})
    if msg := passwords.problem(password, email=info["email"], company=info["company"]):
        errors.append({"field": "password", "message": msg})
    if errors:
        raise Invalid("Some details need changing.", errors=errors)
    tenant_id, user_id = info["tenant_id"], info["user_id"]
    with db.tenant(tenant_id) as conn:
        conn.execute(text("update app_user set name = :n, password_hash = :h, status = 'active', last_seen_at = now() "
                          "where id = :u"), {"n": name.strip(), "h": passwords.hash_password(password), "u": user_id})
        conn.execute(text("update invitation set accepted_at = now() where id = :i"), {"i": info["invitation_id"]})
        audit.record(conn, tenant_id, Actor("user", user_id), "member.joined", "user", user_id, {})
        emit(conn, tenant_id, "member.changed", user=str(user_id))
    return tenant_id, user_id


# --- password resets -------------------------------------------------------------------------------------------

def create_reset(conn: Connection, tenant_id: UUID, user_id: UUID, created_by: UUID | None) -> str:
    token = SessionToken.new()
    conn.execute(text("update password_reset set used_at = now() where user_id = :u and used_at is null"),
                 {"u": user_id})
    conn.execute(text("""
        insert into password_reset (token_hash, tenant_id, user_id, created_by, expires_at)
        values (:h, :t, :u, :by, now() + :ttl)
    """), {"h": token.hash, "t": tenant_id, "u": user_id, "by": created_by, "ttl": RESET_TTL})
    return token.secret


def admin_reset_link(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, user_id: UUID) -> str:
    _admin(policy)
    status = conn.execute(text("select status from app_user where id = :u"), {"u": user_id}).scalar()
    if status != "active":
        raise Conflict("Only active members can reset their password.")
    secret = create_reset(conn, tenant_id, user_id, actor.id)
    audit.record(conn, tenant_id, actor, "member.reset_link_created", "user", user_id, {})
    return secret


def request_reset(db: Database, email: str, site_origin: str) -> None:
    """Always succeeds from the caller's point of view, so it can't be used to discover accounts. Links are
    handed to the mail transport (in development, the log)."""
    with db.unscoped() as conn:
        rows = conn.execute(text("select * from kairo_reset_candidates(:e)"), {"e": normalise_email(email)}).all()
    for r in rows:
        with db.tenant(r.tenant_id) as conn:
            secret = create_reset(conn, r.tenant_id, r.user_id, None)
            audit.record(conn, r.tenant_id, Actor.system(), "member.reset_requested", "user", r.user_id, {})
        log.info("password reset link for %s: %s/reset/%s", normalise_email(email), site_origin, secret)


def reset_info(db: Database, secret: str) -> dict[str, Any]:
    from kairo.shared.clock import utcnow
    with db.unscoped() as conn:
        r = conn.execute(text("select * from kairo_reset_resolve(:h)"), {"h": token_hash(secret)}).first()
    if r is None or r.used_at is not None or r.expires_at < utcnow():
        raise NotFound("This reset link has expired or was already used. Ask for a new one.")
    return {"email": r.email, "company": r.company, "tenant_id": r.tenant_id, "user_id": r.user_id}


def complete_reset(db: Database, secret: str, password: str) -> tuple[UUID, UUID]:
    info = reset_info(db, secret)
    if msg := passwords.problem(password, email=info["email"], company=info["company"]):
        raise Invalid("Choose a different password.", errors=[{"field": "password", "message": msg}])
    with db.tenant(info["tenant_id"]) as conn:
        conn.execute(text("update app_user set password_hash = :h where id = :u"),
                     {"h": passwords.hash_password(password), "u": info["user_id"]})
        conn.execute(text("update password_reset set used_at = now() where token_hash = :h"),
                     {"h": token_hash(secret)})
        conn.execute(text("delete from user_session where user_id = :u"), {"u": info["user_id"]})
        audit.record(conn, info["tenant_id"], Actor("user", info["user_id"]), "member.password_reset", "user",
                     info["user_id"], {})
    return info["tenant_id"], info["user_id"]


# --- departments -----------------------------------------------------------------------------------------------

def departments(conn: Connection, policy: Policy) -> list[dict[str, Any]]:
    visible = policy.visible_units(Permission.ORG_VIEW)
    rows = conn.execute(text("""
        select o.id, o.parent_id, o.name, o.path, o.lead_user_id, u.name as lead_name,
               (select count(distinct a.user_id) from role_assignment a where a.org_unit_id = o.id) as members,
               (select count(*) from metric m where m.org_unit_id = o.id and m.archived_at is null) as metrics
          from org_unit o left join app_user u on u.id = o.lead_user_id order by o.path
    """))
    return [{"id": r.id, "parent_id": r.parent_id, "name": r.name, "depth": r.path.count("/") - 2,
             "lead": {"id": r.lead_user_id, "name": r.lead_name} if r.lead_user_id else None,
             "members": r.members, "metrics": r.metrics} for r in rows if r.id in visible]


def create_department(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, *, name: str,
                      parent_id: UUID | None, lead_user_id: UUID | None) -> UUID:
    _admin(policy)
    units = tenancy.units(conn)
    parent = parent_id or tenancy.root_unit(units).id
    if any(u.parent_id == parent and u.name.lower() == name.strip().lower() for u in units.values()):
        raise Conflict("A department with this name already exists here.",
                       errors=[{"field": "name", "message": "Already used under this parent."}])
    unit = tenancy.create_unit(conn, tenant_id, name, parent)
    if lead_user_id:
        _set_lead(conn, unit.id, lead_user_id)
    audit.record(conn, tenant_id, actor, "department.created", "org_unit", unit.id, {"name": unit.name})
    emit(conn, tenant_id, "member.changed", department=str(unit.id))
    return unit.id


def _set_lead(conn: Connection, unit_id: UUID, lead_user_id: UUID | None) -> None:
    if lead_user_id is not None:
        status = conn.execute(text("select status from app_user where id = :u"), {"u": lead_user_id}).scalar()
        if status is None:
            raise NotFound("That person does not exist.")
        if status == "disabled":
            raise Conflict("A disabled account can't lead a department.")
    conn.execute(text("update org_unit set lead_user_id = :l where id = :o"), {"l": lead_user_id, "o": unit_id})


def update_department(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, unit_id: UUID,
                      changes: dict[str, Any]) -> None:
    _admin(policy)
    units = tenancy.units(conn)
    unit = units.get(unit_id)
    if unit is None:
        raise NotFound("That department does not exist.")
    done: dict[str, Any] = {}
    if changes.get("name") is not None:
        name = changes["name"].strip()
        if not 1 <= len(name) <= 80:
            raise Invalid("Department names are 1 to 80 characters.")
        conn.execute(text("update org_unit set name = :n where id = :o"), {"n": name, "o": unit_id})
        done["name"] = name
    if "lead_user_id" in changes:
        _set_lead(conn, unit_id, changes["lead_user_id"])
        done["lead"] = str(changes["lead_user_id"]) if changes["lead_user_id"] else None
    if changes.get("parent_id") is not None and changes["parent_id"] != unit.parent_id:
        if unit.parent_id is None:
            raise Conflict("The company itself can't move.")
        new_parent = units.get(changes["parent_id"])
        if new_parent is None:
            raise NotFound("That department does not exist.")
        if unit.contains(new_parent):
            raise Conflict("A department can't move inside itself.")
        new_path = f"{new_parent.path}{unit.id}/"
        conn.execute(text("""
            update org_unit set path = :new || substr(path, length(:old) + 1) where path like :old || '%'
        """), {"new": new_path, "old": unit.path})
        conn.execute(text("update org_unit set parent_id = :p where id = :o"), {"p": new_parent.id, "o": unit_id})
        done["parent"] = new_parent.name
    if done:
        audit.record(conn, tenant_id, actor, "department.updated", "org_unit", unit_id, done)
        emit(conn, tenant_id, "member.changed", department=str(unit_id))


def delete_department(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, unit_id: UUID) -> None:
    _admin(policy)
    units = tenancy.units(conn)
    unit = units.get(unit_id)
    if unit is None:
        raise NotFound("That department does not exist.")
    if unit.parent_id is None:
        raise Conflict("The company itself can't be deleted here.")
    if any(u.parent_id == unit_id for u in units.values()):
        raise Conflict("Move or delete its sub-departments first.")
    used = conn.execute(text("""
        select (select count(*) from role_assignment where org_unit_id = :o)
             + (select count(*) from metric where org_unit_id = :o)
    """), {"o": unit_id}).scalar_one()
    if used:
        raise Conflict("Move its people and metrics to another department first.")
    conn.execute(text("delete from org_unit where id = :o"), {"o": unit_id})
    audit.record(conn, tenant_id, actor, "department.deleted", "org_unit", unit_id, {"name": unit.name})
    emit(conn, tenant_id, "member.changed", department=str(unit_id))


# --- roles -----------------------------------------------------------------------------------------------------

def permission_catalog() -> list[dict[str, Any]]:
    return [{"key": p.value, "area": DESCRIPTIONS[p][0], "description": DESCRIPTIONS[p][1],
             "company_wide": p in ROOT_ONLY} for p in Permission]


def roles(conn: Connection) -> list[dict[str, Any]]:
    rows = conn.execute(text("""
        select r.id, r.tenant_id, r.key, r.name, r.description, r.based_on,
               coalesce(array_agg(rp.permission order by rp.permission) filter (where rp.permission is not null), '{}')
                 as permissions,
               (select count(*) from role_assignment a where a.role_id = r.id) as assigned
          from role r left join role_permission rp on rp.role_id = r.id
         group by r.id order by r.tenant_id nulls first, r.name
    """))
    order = list(BUILTIN_ROLES)
    out = [{"id": r.id, "key": r.key, "name": r.name, "description": r.description, "builtin": r.tenant_id is None,
            "based_on": r.based_on, "permissions": [p for p in r.permissions if p in {x.value for x in Permission}],
            "assigned": r.assigned} for r in rows]
    return sorted(out, key=lambda r: (not r["builtin"], order.index(r["key"]) if r["builtin"] and r["key"] in order
                                      else 99, r["name"].lower()))


def _clean_permissions(perms: list[str]) -> list[str]:
    known = {p.value for p in Permission}
    unknown = [p for p in perms if p not in known]
    if unknown:
        raise Invalid(f"Unknown permissions: {', '.join(unknown)}")
    return sorted(set(perms))


def create_role(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, *, name: str, description: str,
                permissions: list[str], based_on: str | None) -> UUID:
    _admin(policy, Permission.ROLES_MANAGE)
    name = name.strip()
    if not 1 <= len(name) <= 60:
        raise Invalid("Role names are 1 to 60 characters.",
                      errors=[{"field": "name", "message": "1 to 60 characters."}])
    perms = _clean_permissions(permissions)
    key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "role"
    if not key[0].isalpha():
        key = f"r_{key}"[:40]
    base, n = key, 2
    while conn.execute(text("select 1 from role where key = :k and (tenant_id is null or tenant_id = :t)"),
                       {"k": key, "t": tenant_id}).first():
        key = f"{base[:36]}_{n}"
        n += 1
    role_id = conn.execute(text("""
        insert into role (tenant_id, key, name, description, based_on) values (:t, :k, :n, :d, :b) returning id
    """), {"t": tenant_id, "k": key, "n": name, "d": description.strip()[:300], "b": based_on}).scalar_one()
    if perms:
        conn.execute(text("insert into role_permission (role_id, tenant_id, permission) values (:r, :t, :p)"),
                     [{"r": role_id, "t": tenant_id, "p": p} for p in perms])
    audit.record(conn, tenant_id, actor, "role.created", "role", role_id, {"name": name, "permissions": perms})
    return role_id


def update_role(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, role_id: UUID,
                changes: dict[str, Any]) -> None:
    _admin(policy, Permission.ROLES_MANAGE)
    role = _role(conn, role_id)
    if role.tenant_id is None:
        raise Conflict("Built-in roles can't be changed. Create a role based on it instead.")
    done: dict[str, Any] = {}
    if changes.get("name") is not None:
        name = changes["name"].strip()
        if not 1 <= len(name) <= 60:
            raise Invalid("Role names are 1 to 60 characters.")
        conn.execute(text("update role set name = :n where id = :r"), {"n": name, "r": role_id})
        done["name"] = name
    if changes.get("description") is not None:
        conn.execute(text("update role set description = :d where id = :r"),
                     {"d": changes["description"].strip()[:300], "r": role_id})
    if changes.get("permissions") is not None:
        perms = _clean_permissions(changes["permissions"])
        conn.execute(text("delete from role_permission where role_id = :r"), {"r": role_id})
        if perms:
            conn.execute(text("insert into role_permission (role_id, tenant_id, permission) values (:r, :t, :p)"),
                         [{"r": role_id, "t": tenant_id, "p": p} for p in perms])
        done["permissions"] = perms
    if done:
        audit.record(conn, tenant_id, actor, "role.updated", "role", role_id, done)
        emit(conn, tenant_id, "member.changed", role=str(role_id))


def delete_role(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, role_id: UUID) -> None:
    _admin(policy, Permission.ROLES_MANAGE)
    role = _role(conn, role_id)
    if role.tenant_id is None:
        raise Conflict("Built-in roles can't be deleted.")
    if conn.execute(text("select 1 from role_assignment where role_id = :r"), {"r": role_id}).first():
        raise Conflict("People still have this role. Give them another role first.")
    conn.execute(text("delete from role where id = :r"), {"r": role_id})
    audit.record(conn, tenant_id, actor, "role.deleted", "role", role_id, {"name": role.name})


# --- explain and view-as ---------------------------------------------------------------------------------------

def explain(conn: Connection, policy: Policy, requester_id: UUID, user_id: UUID, permission: str,
            unit_id: UUID | None) -> dict[str, Any]:
    if user_id != requester_id and not policy.can(Permission.MEMBERS_MANAGE):
        raise Forbidden("Only company admins can check someone else's access.")
    try:
        perm = Permission(permission)
    except ValueError:
        raise Invalid("Unknown permission.") from None
    target = access.policy_for(conn, user_id)
    units = tenancy.units(conn)
    decision = target.decide(perm, unit_id)
    where = units[unit_id].name if unit_id and unit_id in units else "the company"
    what = DESCRIPTIONS[perm][1].lower()
    if isinstance(decision, Allow):
        a = decision.assignment
        via = units[a.unit_id].name
        reason = (f"The {a.role_name} role in {via} lets them {what}"
                  + ("" if a.unit_id == unit_id or unit_id is None else f", and {where} is inside {via}") + ".")
        return {"allowed": True, "reason": reason, "role": a.role_name, "unit": via}
    if perm in ROOT_ONLY and any(perm in a.permissions for a in target.assignments):
        reason = (f"They {what} only through a role held for the whole company, and their role "
                  "with this permission is held in a department.")
    else:
        reason = f"None of their roles lets them {what} in {where}."
    return {"allowed": False, "reason": reason, "role": None, "unit": None}


def start_view_as(conn: Connection, tenant_id: UUID, policy: Policy, actor: Actor, token_hash_: bytes,
                  user_id: UUID) -> None:
    _admin(policy)
    if user_id == actor.id:
        raise Conflict("You're already seeing Kairo as yourself.")
    status = conn.execute(text("select status from app_user where id = :u"), {"u": user_id}).scalar()
    if status != "active":
        raise Conflict("You can only view as an active member.")
    conn.execute(text("update user_session set view_as_user_id = :v where token_hash = :h"),
                 {"v": user_id, "h": token_hash_})
    audit.record(conn, tenant_id, actor, "view_as.started", "user", user_id, {})


def stop_view_as(conn: Connection, tenant_id: UUID, actor: Actor, token_hash_: bytes, viewing: UUID | None) -> None:
    conn.execute(text("update user_session set view_as_user_id = null where token_hash = :h"), {"h": token_hash_})
    if viewing:
        audit.record(conn, tenant_id, Actor("user", actor.id), "view_as.stopped", "user", viewing, {})
