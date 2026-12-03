"""Permission catalog, built-in roles and the policy decision. Pure: no database, no framework (ADR-004).

A role assignment is (user, role, org unit) and applies to that unit and everything below it. Root-only
permissions are company-wide administration and count only from an assignment at the root unit.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from uuid import UUID


class Permission(StrEnum):
    ORG_VIEW = "org.view"
    MEMBERS_MANAGE = "members.manage"
    ROLES_MANAGE = "roles.manage"
    BRANDING_MANAGE = "branding.manage"
    SOURCES_MANAGE = "sources.manage"
    METRICS_VIEW = "metrics.view"
    METRICS_MANAGE = "metrics.manage"
    LINKS_DECIDE = "links.decide"
    PROBLEMS_VIEW = "problems.view"
    PROBLEMS_ACT = "problems.act"
    PAGES_VIEW = "pages.view"
    PAGES_EDIT = "pages.edit"
    PAGES_PUBLISH = "pages.publish"
    PAGES_MANAGE_DEFAULTS = "pages.manage_defaults"
    MODELS_MANAGE = "models.manage"
    AUDIT_VIEW = "audit.view"
    AUDIT_EXPORT = "audit.export"
    SUPPORT_APPROVE = "support.approve"
    SANDBOX_CONTROL = "sandbox.control"


ROOT_ONLY: frozenset[Permission] = frozenset({
    Permission.MEMBERS_MANAGE, Permission.ROLES_MANAGE, Permission.BRANDING_MANAGE, Permission.SOURCES_MANAGE,
    Permission.PAGES_MANAGE_DEFAULTS, Permission.AUDIT_VIEW, Permission.AUDIT_EXPORT, Permission.SUPPORT_APPROVE,
    Permission.SANDBOX_CONTROL,
})

# Plain descriptions shown in the role editor, grouped by area.
DESCRIPTIONS: Mapping[Permission, tuple[str, str]] = {
    Permission.ORG_VIEW: ("Company", "See the company's departments and people"),
    Permission.MEMBERS_MANAGE: ("People", "Invite, change and remove members"),
    Permission.ROLES_MANAGE: ("People", "Create and edit roles"),
    Permission.BRANDING_MANAGE: ("Company", "Change the name, logo and colour"),
    Permission.SOURCES_MANAGE: ("Data", "Connect data sources and manage API keys"),
    Permission.METRICS_VIEW: ("Data", "See metrics and their history"),
    Permission.METRICS_MANAGE: ("Data", "Create and edit metrics"),
    Permission.LINKS_DECIDE: ("Data", "Confirm or reject connections between metrics"),
    Permission.PROBLEMS_VIEW: ("Problems", "See problems"),
    Permission.PROBLEMS_ACT: ("Problems", "Acknowledge, approve actions on and resolve problems"),
    Permission.PAGES_VIEW: ("Pages", "See pages shared with the whole company"),
    Permission.PAGES_EDIT: ("Pages", "Create pages and edit drafts"),
    Permission.PAGES_PUBLISH: ("Pages", "Publish page changes for everyone who can see the page"),
    Permission.PAGES_MANAGE_DEFAULTS: ("Pages", "Edit and reset Kairo's shipped pages"),
    Permission.MODELS_MANAGE: ("Data", "Register models and their keys"),
    Permission.AUDIT_VIEW: ("Security", "Read the audit log"),
    Permission.AUDIT_EXPORT: ("Security", "Export the audit log"),
    Permission.SUPPORT_APPROVE: ("Security", "Approve or deny Kairo support access"),
    Permission.SANDBOX_CONTROL: ("Sandbox", "Control the simulated clock and start faults"),
}

_ALL = frozenset(Permission)
BUILTIN_ROLES: Mapping[str, frozenset[Permission]] = {
    "owner": _ALL,
    "admin": _ALL,
    "manager": frozenset({Permission.ORG_VIEW, Permission.METRICS_VIEW, Permission.PROBLEMS_VIEW,
                          Permission.PROBLEMS_ACT, Permission.LINKS_DECIDE, Permission.PAGES_VIEW,
                          Permission.PAGES_EDIT, Permission.PAGES_PUBLISH}),
    "analyst": frozenset({Permission.ORG_VIEW, Permission.METRICS_VIEW, Permission.METRICS_MANAGE,
                          Permission.PROBLEMS_VIEW, Permission.PAGES_VIEW, Permission.PAGES_EDIT,
                          Permission.PAGES_PUBLISH, Permission.MODELS_MANAGE}),
    "viewer": frozenset({Permission.ORG_VIEW, Permission.METRICS_VIEW, Permission.PROBLEMS_VIEW,
                         Permission.PAGES_VIEW}),
}


@dataclass(frozen=True)
class Unit:
    id: UUID
    parent_id: UUID | None
    name: str
    path: str                      # "/root-id/child-id/"

    def contains(self, other: Unit) -> bool:
        return other.path.startswith(self.path)


@dataclass(frozen=True)
class Assignment:
    id: UUID
    role_key: str
    role_name: str
    unit_id: UUID
    permissions: frozenset[Permission]


@dataclass(frozen=True)
class Allow:
    assignment: Assignment


@dataclass(frozen=True)
class Deny:
    reason: str


Decision = Allow | Deny


@dataclass
class Policy:
    """Everything needed to decide for one person in one tenant: their assignments and the unit tree."""
    assignments: list[Assignment]
    units: Mapping[UUID, Unit]
    root_id: UUID
    _visible: dict[Permission, frozenset[UUID]] = field(default_factory=dict, repr=False)

    def decide(self, permission: Permission, unit_id: UUID | None = None) -> Decision:
        """Allowed on this unit? With unit_id None: on the company as a whole (root-only checks, or 'anywhere')."""
        target = self.units.get(unit_id) if unit_id is not None else None
        if unit_id is not None and target is None:
            return Deny("unknown department")
        for a in self.assignments:
            if permission not in a.permissions:
                continue
            if permission in ROOT_ONLY and a.unit_id != self.root_id:
                continue
            if target is None or self.units[a.unit_id].contains(target):
                return Allow(a)
        return Deny(f"no role grants {permission.value}" + (f" in {target.name}" if target else ""))

    def can(self, permission: Permission, unit_id: UUID | None = None) -> bool:
        return isinstance(self.decide(permission, unit_id), Allow)

    def visible_units(self, permission: Permission) -> frozenset[UUID]:
        """Units where the permission holds; lists filter by this set."""
        if permission not in self._visible:
            granted: set[UUID] = set()
            for a in self.assignments:
                if permission not in a.permissions or (permission in ROOT_ONLY and a.unit_id != self.root_id):
                    continue
                top = self.units[a.unit_id]
                granted.update(u.id for u in self.units.values() if top.contains(u))
            self._visible[permission] = frozenset(granted)
        return self._visible[permission]

    def effective(self) -> dict[UUID, frozenset[Permission]]:
        """Unit id -> permissions that hold there. Drives `GET /access/me` and the member access screen."""
        out: dict[UUID, set[Permission]] = {}
        for p in Permission:
            for unit_id in self.visible_units(p):
                out.setdefault(unit_id, set()).add(p)
        return {k: frozenset(v) for k, v in out.items()}


def child_path(parent: Unit | None, unit_id: UUID) -> str:
    return f"{parent.path if parent else '/'}{unit_id}/"


def validate_role_permissions(permissions: Iterable[str]) -> frozenset[Permission]:
    """Parse permission strings from a role editor; unknown names are refused rather than ignored."""
    parsed: set[Permission] = set()
    unknown = []
    for p in permissions:
        try:
            parsed.add(Permission(p))
        except ValueError:
            unknown.append(p)
    if unknown:
        raise ValueError(f"unknown permissions: {', '.join(sorted(unknown))}")
    return frozenset(parsed)
