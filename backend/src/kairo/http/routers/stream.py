"""Server-sent events. Each event names what changed and where; clients refetch through the API, so a missed
event is repaired by the next fetch. Events are filtered per reader by the departments they can see."""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from kairo.access import service as access
from kairo.access.domain import Permission, Policy
from kairo.identity import service as identity

from ..context import SESSION_COOKIE, Ctx, signed_in

router = APIRouter(tags=["stream"])
POLL_SECONDS = 1.0
PING_SECONDS = 15.0
RECHECK_SECONDS = 30.0


def _units(policy: Policy) -> set[str]:
    return {str(u) for u in policy.visible_units(Permission.METRICS_VIEW) | policy.visible_units(
        Permission.PROBLEMS_VIEW)}


@router.get("/stream", dependencies=[Depends(signed_in)], response_class=StreamingResponse)
async def stream(request: Request, ctx: Ctx) -> StreamingResponse:
    db = request.app.state.db
    tenant_id: UUID = ctx.tenant_id
    viewer: UUID = ctx.user_id
    secret = request.cookies.get(SESSION_COOKIE, "")
    sessions = request.app.state.session_policy
    allowed = _units(ctx.policy)
    header = request.headers.get("last-event-id", "")
    if header.isdigit():
        cursor = int(header)
    else:
        cursor = ctx.conn.execute(text("select coalesce(max(id), 0) from outbox")).scalar_one()

    def poll(after: int) -> list:
        with db.tenant(tenant_id) as conn:
            return conn.execute(text("select id, type, payload from outbox where id > :a order by id limit 200"),
                                {"a": after}).all()

    def recheck() -> set[str] | None:
        if identity.resolve_session(db, secret, sessions) is None:
            return None
        with db.tenant(tenant_id) as conn:
            return _units(access.policy_for(conn, viewer))

    async def events() -> AsyncIterator[str]:
        nonlocal cursor, allowed
        yield "retry: 3000\n\n"
        idle = 0.0
        since_check = 0.0
        while not await request.is_disconnected():
            rows = await run_in_threadpool(poll, cursor)
            for r in rows:
                cursor = r.id
                units = r.payload.get("units") or []
                if units and not (set(units) & allowed):
                    continue
                data = {k: v for k, v in r.payload.items() if k != "units"}
                yield f"id: {r.id}\nevent: {r.type}\ndata: {json.dumps(data)}\n\n"
                idle = 0.0
            await asyncio.sleep(POLL_SECONDS)
            idle += POLL_SECONDS
            since_check += POLL_SECONDS
            if idle >= PING_SECONDS:
                idle = 0.0
                yield ": ping\n\n"
            if since_check >= RECHECK_SECONDS:
                since_check = 0.0
                fresh = await run_in_threadpool(recheck)
                if fresh is None:
                    yield "event: session.ended\ndata: {}\n\n"
                    return
                allowed = fresh

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
