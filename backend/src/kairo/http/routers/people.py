"""Members, invitations, departments, roles, the access explainer and view-as."""
from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from kairo.access.domain import Permission
from kairo.people import service as people
from kairo.shared.clock import utcnow
from kairo.shared.errors import NotFound

from ..context import Ctx, require, signed_in
from ..schemas_people import (
    AssignmentIn,
    DepartmentAdminOut,
    DepartmentIn,
    DepartmentPatch,
    ExplainOut,
    InvitedOut,
    InviteIn,
    MemberDetailOut,
    MemberOut,
    MemberPatch,
    OneTimeLinkOut,
    PermissionOut,
    RoleIn,
    RoleOut,
    RolePatch,
    ViewAsIn,
)

router = APIRouter(tags=["people"])
ORG = [Depends(require(Permission.ORG_VIEW))]
ADMIN = [Depends(require(Permission.MEMBERS_MANAGE))]
ROLES = [Depends(require(Permission.ROLES_MANAGE))]


def _link(request: Request, path: str, secret: str, ttl: timedelta) -> OneTimeLinkOut:
    return OneTimeLinkOut(url=f"{request.app.state.settings.site_origin}/{path}/{secret}", expires_at=utcnow() + ttl)


@router.get("/members", dependencies=ORG)
def list_members(ctx: Ctx) -> list[MemberOut]:
    return [MemberOut.model_validate(m) for m in people.list_members(ctx.conn, ctx.policy)]


@router.get("/members/{user_id}", dependencies=ORG)
def get_member(user_id: UUID, ctx: Ctx) -> MemberDetailOut:
    return MemberDetailOut.model_validate(people.get_member(ctx.conn, ctx.policy, user_id))


@router.patch("/members/{user_id}", dependencies=ADMIN)
def update_member(user_id: UUID, body: MemberPatch, ctx: Ctx) -> MemberDetailOut:
    ctx.ensure_can_change()
    people.update_member(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id, body.model_dump(exclude_unset=True))
    return MemberDetailOut.model_validate(people.get_member(ctx.conn, ctx.policy, user_id))


@router.post("/members/{user_id}/assignments", status_code=status.HTTP_201_CREATED, dependencies=ADMIN)
def add_assignment(user_id: UUID, body: AssignmentIn, ctx: Ctx) -> MemberDetailOut:
    ctx.ensure_can_change()
    people.add_assignment(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id, body.role_id, body.unit_id)
    return MemberDetailOut.model_validate(people.get_member(ctx.conn, ctx.policy, user_id))


@router.delete("/members/{user_id}/assignments/{assignment_id}", dependencies=ADMIN)
def remove_assignment(user_id: UUID, assignment_id: UUID, ctx: Ctx) -> MemberDetailOut:
    ctx.ensure_can_change()
    people.remove_assignment(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id, assignment_id)
    return MemberDetailOut.model_validate(people.get_member(ctx.conn, ctx.policy, user_id))


@router.post("/members/{user_id}/reset-link", dependencies=ADMIN)
def reset_link(user_id: UUID, ctx: Ctx, request: Request) -> OneTimeLinkOut:
    ctx.ensure_can_change()
    secret = people.admin_reset_link(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id)
    return _link(request, "reset", secret, people.RESET_TTL)


@router.post("/invitations", status_code=status.HTTP_201_CREATED, dependencies=ADMIN)
def invite(body: InviteIn, ctx: Ctx, request: Request) -> InvitedOut:
    ctx.ensure_can_change()
    inv = people.invite(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, email=body.email, name=body.name,
                        role_id=body.role_id, unit_id=body.unit_id)
    member = next(m for m in people.list_members(ctx.conn, ctx.policy) if m["id"] == inv.user_id)
    return InvitedOut(member=MemberOut.model_validate(member),
                      link=_link(request, "invite", inv.secret, people.INVITE_TTL))


@router.post("/invitations/{user_id}/renew", dependencies=ADMIN)
def renew_invitation(user_id: UUID, ctx: Ctx, request: Request) -> OneTimeLinkOut:
    ctx.ensure_can_change()
    secret = people.resend_invitation(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id)
    return _link(request, "invite", secret, people.INVITE_TTL)


@router.delete("/invitations/{user_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=ADMIN)
def revoke_invitation(user_id: UUID, ctx: Ctx) -> Response:
    ctx.ensure_can_change()
    people.revoke_invitation(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/departments", dependencies=ORG)
def list_departments(ctx: Ctx) -> list[DepartmentAdminOut]:
    return [DepartmentAdminOut.model_validate(d) for d in people.departments(ctx.conn, ctx.policy)]


def _department(ctx: Ctx, unit_id: UUID) -> DepartmentAdminOut:
    d = next((d for d in people.departments(ctx.conn, ctx.policy) if d["id"] == unit_id), None)
    if d is None:
        raise NotFound("That department does not exist.")
    return DepartmentAdminOut.model_validate(d)


@router.post("/departments", status_code=status.HTTP_201_CREATED, dependencies=ADMIN)
def create_department(body: DepartmentIn, ctx: Ctx) -> DepartmentAdminOut:
    ctx.ensure_can_change()
    unit_id = people.create_department(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, name=body.name,
                                       parent_id=body.parent_id, lead_user_id=body.lead_user_id)
    ctx.refresh_policy()
    return _department(ctx, unit_id)


@router.patch("/departments/{unit_id}", dependencies=ADMIN)
def update_department(unit_id: UUID, body: DepartmentPatch, ctx: Ctx) -> DepartmentAdminOut:
    ctx.ensure_can_change()
    people.update_department(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, unit_id,
                             body.model_dump(exclude_unset=True))
    ctx.refresh_policy()
    return _department(ctx, unit_id)


@router.delete("/departments/{unit_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=ADMIN)
def delete_department(unit_id: UUID, ctx: Ctx) -> Response:
    ctx.ensure_can_change()
    people.delete_department(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, unit_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/permissions", dependencies=ORG)
def list_permissions() -> list[PermissionOut]:
    return [PermissionOut.model_validate(p) for p in people.permission_catalog()]


@router.get("/roles", dependencies=ORG)
def list_roles(ctx: Ctx) -> list[RoleOut]:
    return [RoleOut.model_validate(r) for r in people.roles(ctx.conn)]


def _role(ctx: Ctx, role_id: UUID) -> RoleOut:
    return RoleOut.model_validate(next(r for r in people.roles(ctx.conn) if r["id"] == role_id))


@router.post("/roles", status_code=status.HTTP_201_CREATED, dependencies=ROLES)
def create_role(body: RoleIn, ctx: Ctx) -> RoleOut:
    ctx.ensure_can_change()
    role_id = people.create_role(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, name=body.name,
                                 description=body.description, permissions=body.permissions, based_on=body.based_on)
    return _role(ctx, role_id)


@router.patch("/roles/{role_id}", dependencies=ROLES)
def update_role(role_id: UUID, body: RolePatch, ctx: Ctx) -> RoleOut:
    ctx.ensure_can_change()
    people.update_role(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, role_id, body.model_dump(exclude_unset=True))
    return _role(ctx, role_id)


@router.delete("/roles/{role_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=ROLES)
def delete_role(role_id: UUID, ctx: Ctx) -> Response:
    ctx.ensure_can_change()
    people.delete_role(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, role_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/access/explain", dependencies=[Depends(signed_in)])
def explain(ctx: Ctx, user_id: UUID, permission: str, unit_id: UUID | None = None) -> ExplainOut:
    return ExplainOut.model_validate(people.explain(ctx.conn, ctx.policy, ctx.user_id, user_id, permission, unit_id))


@router.post("/auth/view-as", status_code=status.HTTP_204_NO_CONTENT, dependencies=ADMIN)
def start_view_as(body: ViewAsIn, ctx: Ctx) -> Response:
    ctx.ensure_can_change()
    people.start_view_as(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, ctx.session.token_hash, body.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/auth/view-as", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(signed_in)])
def stop_view_as(ctx: Ctx) -> Response:
    people.stop_view_as(ctx.conn, ctx.tenant_id, ctx.actor, ctx.session.token_hash, ctx.session.view_as_user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
