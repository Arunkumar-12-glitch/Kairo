"""API models for the foundation routes. Field names are the public contract; the frontend types are generated."""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SignUpIn(Model):
    company_name: str = Field(min_length=1, max_length=80)
    slug: str = Field(min_length=3, max_length=40)
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    start: Literal["empty", "sample"] = "empty"
    scenario: Literal["retail", "saas", "manufacturing"] = "retail"


class LogInIn(Model):
    email: str = Field(max_length=254)
    password: str = Field(max_length=256)
    company: str | None = Field(default=None, max_length=40, description="Company slug, after a company choice")


class CompanyOut(Model):
    slug: str
    name: str


class LogInOut(Model):
    status: Literal["signed_in", "choose_company"]
    companies: list[CompanyOut] = []


class SlugCheckOut(Model):
    slug: str
    available: bool
    problem: str | None = None


class UserOut(Model):
    id: UUID
    name: str
    email: str
    title: str | None


class TenantOut(Model):
    slug: str
    name: str
    mode: Literal["live", "sandbox"]
    time_zone: str
    currency: str


class BrandingOut(Model):
    display_name: str
    seed_color: str


class ScopeOut(Model):
    """What the person can see, in words the product can show: their roles and the departments whose data
    reaches them."""
    roles: list[str] = Field(description='"Manager in Fulfilment", one per role assignment')
    whole_company: bool = Field(description="Their data view covers every department")
    departments: list[str] = Field(description="Departments whose metrics they can see (empty when whole_company)")
    departments_total: int


class SessionOut(Model):
    user: UserOut
    tenant: TenantOut
    branding: BrandingOut
    permissions: list[str] = Field(description="Permissions held somewhere in the company; drives navigation")
    viewing_as: UserOut | None = None
    scope: ScopeOut


class UnitOut(Model):
    id: UUID
    parent_id: UUID | None
    name: str
    depth: int


class UnitPermissionsOut(Model):
    unit_id: UUID
    permissions: list[str]


class AssignmentOut(Model):
    id: UUID
    role_key: str
    role_name: str
    unit_id: UUID


class AccessOut(Model):
    assignments: list[AssignmentOut]
    units: list[UnitPermissionsOut]


class HealthOut(Model):
    status: Literal["ok"]
