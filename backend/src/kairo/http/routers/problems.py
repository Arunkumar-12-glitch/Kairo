"""Problems: the triage list, one problem as the reader sees it, and acting on it."""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query

from kairo.access.domain import Permission
from kairo.problems import service as problems

from ..context import Ctx, require
from ..schemas_data import ApproveIn, CompareOut, FeedbackIn, ProblemOut, ProblemRowOut

router = APIRouter(prefix="/problems", tags=["problems"])
VIEW = Depends(require(Permission.PROBLEMS_VIEW))


@router.get("", dependencies=[VIEW])
def list_problems(ctx: Ctx, status: str | None = None, unit: UUID | None = None, mine: bool = False,
                  limit: int = Query(default=200, ge=1, le=500)) -> list[ProblemRowOut]:
    rows = problems.list_problems(ctx.conn, ctx.policy, ctx.user_id, status=status, unit_id=unit, mine=mine,
                                  read_only=ctx.read_only, limit=limit)
    return [ProblemRowOut.model_validate(r) for r in rows]


@router.get("/{problem_id}", dependencies=[VIEW])
def get_problem(problem_id: UUID, ctx: Ctx) -> ProblemOut:
    return ProblemOut.model_validate(problems.problem_view(ctx.conn, ctx.policy, ctx.user_id, problem_id,
                                                           read_only=ctx.read_only))


def _after(ctx, problem_id: UUID) -> ProblemOut:  # type: ignore[no-untyped-def]
    return ProblemOut.model_validate(problems.problem_view(ctx.conn, ctx.policy, ctx.user_id, problem_id))


@router.post("/{problem_id}/acknowledge", dependencies=[Depends(require(Permission.PROBLEMS_ACT))])
def acknowledge(problem_id: UUID, ctx: Ctx) -> ProblemOut:
    ctx.ensure_can_change()
    problems.acknowledge(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, problem_id)
    return _after(ctx, problem_id)


@router.post("/{problem_id}/approve", dependencies=[Depends(require(Permission.PROBLEMS_ACT))])
def approve(problem_id: UUID, body: ApproveIn, ctx: Ctx) -> ProblemOut:
    ctx.ensure_can_change()
    problems.approve(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, problem_id, body.note)
    return _after(ctx, problem_id)


@router.post("/{problem_id}/resolve", dependencies=[Depends(require(Permission.PROBLEMS_ACT))])
def resolve(problem_id: UUID, ctx: Ctx) -> ProblemOut:
    ctx.ensure_can_change()
    problems.resolve(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, problem_id)
    return _after(ctx, problem_id)


@router.post("/{problem_id}/feedback", status_code=204, dependencies=[VIEW])
def feedback(problem_id: UUID, body: FeedbackIn, ctx: Ctx) -> None:
    ctx.ensure_can_change()
    problems.feedback(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, problem_id, body.verdict, body.note)


@router.get("/{problem_id}/compare", dependencies=[Depends(require(Permission.MEMBERS_MANAGE))])
def compare(problem_id: UUID, ctx: Ctx, users: list[UUID] = Query(default=[])) -> list[CompareOut]:
    ctx.ensure_can_change()
    return [CompareOut.model_validate(r) for r in
            problems.compare(ctx.conn, ctx.tenant_id, ctx.policy, ctx.actor, problem_id, users)]
