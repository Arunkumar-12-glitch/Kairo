"""Sandbox controls: the simulated clock, faults and ground truth."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, status

from kairo.access.domain import Permission
from kairo.problems import service as problems
from kairo.simulation import service as simulation

from ..context import Ctx, require
from ..schemas_data import FaultIn, FeedPatch, JumpIn, SandboxOut

router = APIRouter(prefix="/sandbox", tags=["sandbox"])
CONTROL = Depends(require(Permission.SANDBOX_CONTROL))


@router.get("", dependencies=[Depends(require(Permission.ORG_VIEW))])
def get_sandbox(ctx: Ctx) -> SandboxOut:
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))


@router.patch("/feed", dependencies=[CONTROL])
def update_feed(body: FeedPatch, ctx: Ctx) -> SandboxOut:
    ctx.ensure_can_change()
    simulation.set_feed(ctx.conn, ctx.tenant_id, ctx.actor, status=body.status, speed=body.speed)
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))


@router.post("/feed/jump", dependencies=[CONTROL])
def jump(body: JumpIn, ctx: Ctx) -> SandboxOut:
    ctx.ensure_can_change()
    simulation.jump(ctx.conn, ctx.tenant_id, ctx.actor, body.hours)
    problems.run_analysis(ctx.conn, ctx.tenant_id)
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))


@router.post("/faults", status_code=status.HTTP_201_CREATED, dependencies=[CONTROL])
def start_fault(body: FaultIn, ctx: Ctx) -> SandboxOut:
    ctx.ensure_can_change()
    simulation.start_fault(ctx.conn, ctx.tenant_id, ctx.actor, body.fault)
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))


@router.post("/faults/{fault_id}/stop", dependencies=[CONTROL])
def stop_fault(fault_id: UUID, ctx: Ctx) -> SandboxOut:
    ctx.ensure_can_change()
    simulation.stop_fault(ctx.conn, ctx.tenant_id, ctx.actor, fault_id)
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))


@router.post("/reset", dependencies=[CONTROL])
def reset(ctx: Ctx) -> SandboxOut:
    ctx.ensure_can_change()
    simulation.reset(ctx.conn, ctx.tenant_id, ctx.actor)
    return SandboxOut.model_validate(simulation.sandbox_view(ctx.conn))
