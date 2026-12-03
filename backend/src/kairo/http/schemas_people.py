"""API models for people, departments, roles and access."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from .schemas_data import In, Out


class AssignmentRefOut(Out):
    id: UUID
    unit_id: UUID
    unit_name: str
    role_id: UUID
    role_key: str
    role_name: str
    expires_at: datetime | None


class MemberOut(Out):
    id: UUID
    name: str
    email: str
    title: str | None
    status: Literal["invited", "active", "disabled"]
    last_seen_at: datetime | None
    created_at: datetime
    invite_expires_at: datetime | None
    can_sign_in: bool
    assignments: list[AssignmentRefOut]


class UnitAccessOut(Out):
    unit_id: UUID
    unit_name: str
    permissions: list[str]


class UnitRefOut(Out):
    id: UUID
    name: str


class MemberDetailOut(MemberOut):
    access: list[UnitAccessOut]
    leads: list[UnitRefOut]


class MemberPatch(In):
    name: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, max_length=80)
    status: Literal["active", "disabled"] | None = None


class AssignmentIn(In):
    role_id: UUID
    unit_id: UUID


class InviteIn(In):
    email: str = Field(max_length=254)
    name: str = Field(max_length=80)
    role_id: UUID
    unit_id: UUID


class OneTimeLinkOut(Out):
    """A one-time link to hand to the person (copy, or send through your own channel)."""
    url: str
    expires_at: datetime | None = None


class InvitedOut(Out):
    member: MemberOut
    link: OneTimeLinkOut


class LeadOut(Out):
    id: UUID
    name: str | None


class DepartmentAdminOut(Out):
    id: UUID
    parent_id: UUID | None
    name: str
    depth: int
    lead: LeadOut | None
    members: int
    metrics: int


class DepartmentIn(In):
    name: str = Field(max_length=80)
    parent_id: UUID | None = None
    lead_user_id: UUID | None = None


class DepartmentPatch(In):
    name: str | None = Field(default=None, max_length=80)
    parent_id: UUID | None = None
    lead_user_id: UUID | None = None


class PermissionOut(Out):
    key: str
    area: str
    description: str
    company_wide: bool


class RoleOut(Out):
    id: UUID
    key: str
    name: str
    description: str
    builtin: bool
    based_on: str | None
    permissions: list[str]
    assigned: int


class RoleIn(In):
    name: str = Field(max_length=60)
    description: str = Field(default="", max_length=300)
    permissions: list[str] = Field(default_factory=list, max_length=40)
    based_on: str | None = Field(default=None, max_length=40)


class RolePatch(In):
    name: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=300)
    permissions: list[str] | None = Field(default=None, max_length=40)


class ExplainOut(Out):
    allowed: bool
    reason: str
    role: str | None
    unit: str | None


class ViewAsIn(In):
    user_id: UUID


class InvitationInfoOut(Out):
    company: str
    email: str
    name: str
    state: Literal["open", "accepted", "expired"]


class AcceptIn(In):
    name: str = Field(max_length=80)
    password: str = Field(max_length=200)


class ResetRequestIn(In):
    email: str = Field(max_length=254)


class ResetInfoOut(Out):
    email: str
    company: str


class ResetIn(In):
    password: str = Field(max_length=200)
