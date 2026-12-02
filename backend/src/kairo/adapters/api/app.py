"""FastAPI inbound adapter: REST for reads/writes, SSE for the live feed. Every route goes through
Platform use cases, which perform the scope/capability checks."""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import threading
import time
from typing import Any

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel

from kairo.adapters.duckdb_store import DuckDBStore
from kairo.adapters.llm import explainer_from_env
from kairo.application.platform import NotFound, PermissionDenied, Platform, Principal, Settings
from kairo.application.template import DEFAULT_TEMPLATE, load_template
from kairo.core.access import Capability, has_capability_anywhere

ALGO = "HS256"


class LoginBody(BaseModel):
    user_id: str
    password: str


class NoteBody(BaseModel):
    note: str = ""


class FeedbackBody(BaseModel):
    verdict: str
    true_cause: str | None = None


class InjectBody(BaseModel):
    scenario: str


class AdvanceBody(BaseModel):
    ticks: int = 1


def build_platform(settings: Settings | None = None) -> Platform:
    sc = load_template(os.getenv("KAIRO_TEMPLATE") or DEFAULT_TEMPLATE)
    pl = Platform(sc, DuckDBStore(os.getenv("KAIRO_DB", ":memory:")), sc.simulator(seed=int(os.getenv("KAIRO_SEED", "7"))),
                  explainer=explainer_from_env(), settings=settings)
    pl.bootstrap()
    return pl


def create_app(platform: Platform | None = None, *, secret: str | None = None, tick_seconds: float | None = None,
               demo: bool | None = None) -> FastAPI:
    secret = secret or os.getenv("KAIRO_SECRET", "dev-secret-change-me")
    tick_seconds = float(os.getenv("KAIRO_TICK_SECONDS", "1")) if tick_seconds is None else tick_seconds
    demo = os.getenv("KAIRO_DEMO", "1") == "1" if demo is None else demo
    pl = platform or build_platform()
    lock = threading.RLock()

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = None
        if tick_seconds > 0:
            async def loop() -> None:
                while True:
                    await asyncio.sleep(tick_seconds)
                    with contextlib.suppress(IndexError, KeyError):  # simulator horizon reached
                        await asyncio.to_thread(_locked_advance, 1)
            task = asyncio.create_task(loop())
        yield
        if task:
            task.cancel()

    def _locked_advance(n: int) -> None:
        with lock:
            pl.advance(n)

    app = FastAPI(title="Kairo", version="0.1.0", lifespan=lifespan)
    app.add_middleware(CORSMiddleware, allow_origins=os.getenv("KAIRO_CORS", "http://localhost:5173").split(","),
                       allow_methods=["*"], allow_headers=["*"])
    app.state.platform, app.state.lock = pl, lock

    @app.exception_handler(PermissionDenied)
    async def _pd(_: Request, e: PermissionDenied):
        return JSONResponse({"detail": str(e)}, status_code=403)

    @app.exception_handler(NotFound)
    async def _nf(_: Request, e: NotFound):
        return JSONResponse({"detail": f"not found: {e}"}, status_code=404)

    @app.exception_handler(ValueError)
    async def _ve(_: Request, e: ValueError):
        return JSONResponse({"detail": str(e)}, status_code=400)

    # ---- auth --------------------------------------------------------------
    def issue(p: Principal) -> str:
        claims: dict[str, Any] = {"sub": p.real.id, "exp": int(time.time()) + 8 * 3600}
        if p.acting_as:
            claims["act"] = p.acting_as.id
        return jwt.encode(claims, secret, algorithm=ALGO)

    def principal(authorization: str | None = Header(default=None), token: str | None = Query(default=None)) -> Principal:
        raw = token or (authorization.split(" ", 1)[1] if authorization and authorization.lower().startswith("bearer ") else None)
        if not raw:
            raise HTTPException(401, "missing token")
        try:
            c = jwt.decode(raw, secret, algorithms=[ALGO])
            return Principal(pl.user(c["sub"]), pl.user(c["act"]) if c.get("act") else None)
        except (jwt.PyJWTError, NotFound):
            raise HTTPException(401, "invalid token") from None

    def _me(p: Principal) -> dict[str, Any]:
        u = p.effective
        return {"id": p.real.id, "name": p.real.name, "acting_as": p.acting_as.name if p.acting_as else None,
                "is_admin": has_capability_anywhere(p.real, Capability.ADMIN),
                "scopes": [{"role": g.role.name, "org_node": g.org_node_id, "capabilities": sorted(c.value for c in g.role.capabilities)}
                           for g in u.grants]}

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "tick": pl.tick}

    @app.post("/auth/login")
    def login(body: LoginBody) -> dict[str, Any]:
        if pl.sc.passwords.get(body.user_id) != body.password:
            raise HTTPException(401, "bad credentials")
        p = Principal(pl.user(body.user_id))
        return {"token": issue(p), "me": _me(p)}

    @app.get("/me")
    def me(p: Principal = Depends(principal)) -> dict[str, Any]:
        return _me(p)

    @app.get("/org")
    def org(p: Principal = Depends(principal)) -> list[dict[str, Any]]:
        # Each unit's lead: the person who can approve actions there, else the lead of the nearest parent unit.
        direct = {g.org_node_id: {"id": u.id, "name": u.name} for u in pl.sc.users for g in u.grants
                  if Capability.APPROVE_ACTION in g.role.capabilities}
        nodes = {n.id: n for n in pl.tree.nodes()}

        def lead(nid: str | None) -> dict[str, str] | None:
            while nid is not None:
                if nid in direct:
                    return direct[nid]
                nid = nodes[nid].parent_id
            return None

        return [{"id": n.id, "name": n.name, "parent": n.parent_id, "lead": lead(n.id)} for n in nodes.values()]

    @app.get("/users")
    def users(p: Principal = Depends(principal)) -> list[dict[str, Any]]:
        return pl.users_view(p)

    @app.get("/clients")
    def clients(p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.clients_view(p)

    # ---- reads --------------------------------------------------------------
    @app.get("/graph")
    def graph(p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.graph_view(p)

    @app.get("/metrics/{metric_id}/series")
    def series(metric_id: str, last: int = 120, p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.series(p, metric_id, last)

    @app.get("/incidents")
    def incidents(status: str | None = None, p: Principal = Depends(principal)) -> list[dict[str, Any]]:
        with lock:
            return pl.list_incidents(p, status)

    @app.get("/incidents/{incident_id}/compare")
    def compare(incident_id: str, p: Principal = Depends(principal)) -> list[dict[str, Any]]:
        with lock:
            return pl.compare_views(p, incident_id)

    @app.get("/incidents/{incident_id}")
    def incident(incident_id: str, p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.get_incident(p, incident_id)

    # ---- writes -------------------------------------------------------------
    @app.post("/incidents/{incident_id}/ack")
    def ack(incident_id: str, p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.acknowledge(p, incident_id)

    @app.post("/incidents/{incident_id}/actions")
    def approve(incident_id: str, body: NoteBody, p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return pl.approve_action(p, incident_id, body.note)

    @app.post("/incidents/{incident_id}/feedback")
    def feedback(incident_id: str, body: FeedbackBody, p: Principal = Depends(principal)) -> dict[str, str]:
        with lock:
            pl.submit_feedback(p, incident_id, body.verdict, body.true_cause)
        return {"ok": "true"}

    @app.post("/view-as/{user_id}")
    def view_as(user_id: str, p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            np_ = pl.start_view_as(p, user_id)
        return {"token": issue(np_), "me": _me(np_)}

    @app.delete("/view-as")
    def end_view_as(p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            np_ = pl.end_view_as(p)
        return {"token": issue(np_), "me": _me(np_)}

    @app.get("/audit")
    def audit(p: Principal = Depends(principal)) -> dict[str, Any]:
        with lock:
            return {"intact": pl.audit.verify() is None, "entries": pl.audit_view(p)}

    # ---- demo controls ------------------------------------------------------
    if demo:
        @app.post("/sim/inject")
        def inject(body: InjectBody, p: Principal = Depends(principal)) -> dict[str, Any]:
            if p.acting_as or not has_capability_anywhere(p.real, Capability.ADMIN):
                raise PermissionDenied("admin only")
            if body.scenario not in pl.sc.faults:
                raise ValueError(f"unknown scenario; choose from {sorted(pl.sc.faults)}")
            with lock:
                f = pl.inject(body.scenario)
            return {"scenario": body.scenario, "at_tick": f.at_tick}

        @app.post("/sim/advance")
        def advance(body: AdvanceBody, p: Principal = Depends(principal)) -> dict[str, Any]:
            if p.acting_as or not has_capability_anywhere(p.real, Capability.ADMIN):
                raise PermissionDenied("admin only")
            _locked_advance(max(1, min(body.ticks, 200)))
            return {"tick": pl.tick}

        @app.get("/sim/scenarios")
        def scenarios(p: Principal = Depends(principal)) -> list[str]:
            return sorted(pl.sc.faults)

    # ---- SSE ----------------------------------------------------------------
    def sse(ev_id: int | None, event: str, data: Any) -> str:
        head = f"id: {ev_id}\n" if ev_id is not None else ""
        return f"{head}event: {event}\ndata: {json.dumps(data)}\n\n"

    @app.get("/events")
    async def events(request: Request, p: Principal = Depends(principal),
                     last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
                     heartbeat: float = 15.0):
        viewer = p.effective
        q = pl.bus.subscribe()

        async def gen():
            try:
                with lock:
                    snap = pl.snapshot(viewer)
                yield sse(None, "snapshot", snap)
                if last_event_id and last_event_id.isdigit():
                    for ev in pl.bus.replay(int(last_event_id)):
                        with lock:
                            payload = pl.event_for(viewer, ev)
                        if payload is not None:
                            yield sse(ev.id, ev.type, payload)
                while True:
                    if await request.is_disconnected():
                        break
                    try:
                        ev = await asyncio.wait_for(q.get(), timeout=heartbeat)
                    except asyncio.TimeoutError:
                        yield ": heartbeat\n\n"
                        continue
                    payload = await asyncio.to_thread(_locked_event, viewer, ev)
                    if payload is not None:
                        yield sse(ev.id, ev.type, payload)
            finally:
                pl.bus.unsubscribe(q)

        def _locked_event(v, ev):  # noqa: ANN001
            with lock:
                return pl.event_for(v, ev)

        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
