from __future__ import annotations

from fastapi import APIRouter, Depends

from kairo.access.domain import Permission
from kairo.tenancy import service as tenancy

from ..context import Ctx, require, signed_in
from ..schemas import AccessOut, AssignmentOut, TenantOut, UnitOut, UnitPermissionsOut

router = APIRouter(tags=["organisation"])


@router.get("/tenant", dependencies=[Depends(require(Permission.ORG_VIEW))])
def get_tenant(ctx: Ctx) -> TenantOut:
    t = tenancy.get_tenant(ctx.conn)
    return TenantOut(slug=t.slug, name=t.name, mode=t.mode, time_zone=t.time_zone, currency=t.currency)


@router.get("/org-units", dependencies=[Depends(require(Permission.ORG_VIEW))])
def list_units(ctx: Ctx) -> list[UnitOut]:
    """The whole department tree, in depth-first order. Names are visible to every member so the product can say
    where a cause lies even when its data is outside the reader's view."""
    return [UnitOut(id=u.id, parent_id=u.parent_id, name=u.name, depth=u.path.count("/") - 2)
            for u in ctx.policy.units.values()]


@router.get("/access/me", dependencies=[Depends(signed_in)])
def my_access(ctx: Ctx) -> AccessOut:
    return AccessOut(
        assignments=[AssignmentOut(id=a.id, role_key=a.role_key, role_name=a.role_name, unit_id=a.unit_id)
                     for a in ctx.policy.assignments],
        units=[UnitPermissionsOut(unit_id=u, permissions=sorted(p.value for p in perms))
               for u, perms in ctx.policy.effective().items()],
    )
