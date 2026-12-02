"""FastAPI inbound adapter: REST for reads/writes, SSE for the live feed.

Every route resolves the caller's workspace from their token and goes through Platform use cases,
which perform the scope and capability checks. Configuration comes from the environment (see
docs/deploy.md); ``KAIRO_ENV=production`` refuses unsafe defaults.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from kairo.adapters.duckdb_store import DuckDBStore
from kairo.adapters.llm import explainer_from_env
from kairo.adapters.table import TableError, parse_table
from kairo.application.platform import NotFound, PermissionDenied, Platform, Principal, Settings
from kairo.application.security import Throttle, hash_password, verify_password
from kairo.application.template import DEFAULT_TEMPLATE, TEMPLATES_DIR, load_template, scenario_from_table
from kairo.application.workspaces import Registry, Workspace
from kairo.core.access import Capability, has_capability_anywhere

ALGO = "HS256"
DEV_SECRET = "dev-secret-change-me"
SAMPLES = {p.name: p for p in (TEMPLATES_DIR.parent / "samples").glob("*.csv")}  # fixed allow-list
log = logging.getLogger("kairo")


class LoginBody(BaseModel):
    workspace: str | None = None
    user_id: str = Field(max_length=100)
    password: str = Field(max_length=200)


class NoteBody(BaseModel):
    note: str = Field(default="", max_length=2000)


class FeedbackBody(BaseModel):
    verdict: str
    true_cause: str | None = Field(default=None, max_length=200)


class InjectBody(BaseModel):
    scenario: str


class AdvanceBody(BaseModel):
    ticks: int = 1


class PreviewBody(BaseModel):
    csv: str


class UploadBody(BaseModel):
    csv: str
    company: str = Field(min_length=1, max_length=80)
    owner_name: str = Field(min_length=1, max_length=60)
    password: str = Field(min_length=8, max_length=200)
    departments: dict[str, str]             # column -> department name
    money_column: str | None = None


@dataclass
class Ctx:
    ws: Workspace
    p: Principal

    @property
    def pl(self) -> Platform:
        return self.ws.platform


def _env_bool(name: str, default: bool) -> bool:
    v = os.getenv(name)
    return default if v is None else v.strip().lower() in ("1", "true", "yes", "on")


def build_registry(settings: Settings | None = None) -> Registry:
    """One demo workspace per template in KAIRO_TEMPLATES (comma-separated paths), default: every
    template in data/templates. With KAIRO_DATA_DIR set, each keeps its data in its own DuckDB file."""
    reg = Registry(max_uploads=int(os.getenv("KAIRO_MAX_UPLOADS", "20")),
                   upload_ttl=float(os.getenv("KAIRO_UPLOAD_TTL_HOURS", "12")) * 3600)
    paths = [Path(p) for p in os.getenv("KAIRO_TEMPLATES", "").split(",") if p.strip()] or sorted(
        TEMPLATES_DIR.glob("*.yaml"), key=lambda p: (p != DEFAULT_TEMPLATE, p.name))
    data_dir = os.getenv("KAIRO_DATA_DIR")
    seed = int(os.getenv("KAIRO_SEED", "7"))
    for path in paths:
        sc = load_template(path)
        db = str(Path(data_dir) / f"{path.stem}.duckdb") if data_dir else ":memory:"
        if data_dir:
            Path(data_dir).mkdir(parents=True, exist_ok=True)
        pl = Platform(sc, DuckDBStore(db), sc.make_source(seed), explainer=explainer_from_env(), settings=settings)
        pl.bootstrap()
        reg.add(Workspace(path.stem, pl, "demo"))
    return reg


def build_platform(settings: Settings | None = None) -> Platform:
    """The default template as a single platform (scripts and tests)."""
    sc = load_template()
    pl = Platform(sc, DuckDBStore(), sc.make_source(), explainer=explainer_from_env(), settings=settings)
    pl.bootstrap()
    return pl


def create_app(platform: Platform | None = None, *, registry: Registry | None = None, secret: str | None = None,
               tick_seconds: float | None = None, demo: bool | None = None, uploads: bool | None = None) -> FastAPI:
    production = os.getenv("KAIRO_ENV", "development").lower() == "production"
    secret = secret or os.getenv("KAIRO_SECRET") or ("" if production else DEV_SECRET)
    if production and (len(secret) < 32 or secret == DEV_SECRET):
        raise RuntimeError("KAIRO_SECRET must be set to a random value of at least 32 characters in production")
    tick_seconds = float(os.getenv("KAIRO_TICK_SECONDS", "1")) if tick_seconds is None else tick_seconds
    demo = _env_bool("KAIRO_DEMO", not production) if demo is None else demo
    uploads = _env_bool("KAIRO_UPLOADS", True) if uploads is None else uploads
    show_people = _env_bool("KAIRO_SHOW_DEMO_PEOPLE", demo)

    if registry is None:
        if platform is not None:
            registry = Registry()
            registry.add(Workspace("default", platform, "demo"))
        else:
            registry = build_registry()
    reg = registry
    login_throttle = Throttle(limit=10, window=60)
    upload_throttle = Throttle(limit=5, window=600)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = None
        if tick_seconds > 0:
            async def loop() -> None:
                while True:
                    await asyncio.sleep(tick_seconds)
                    for ws in reg.all():
                        try:
                            await asyncio.to_thread(ws.advance, 1)
                        except Exception:  # one workspace failing must not stop the others
                            log.exception("advancing workspace %s failed", ws.id)
            task = asyncio.create_task(loop())
        yield
        if task:
            task.cancel()

    app = FastAPI(title="Kairo", version="1.0.0", lifespan=lifespan,
                  docs_url=None if production else "/docs", redoc_url=None, openapi_url=None if production else "/openapi.json")
    origins = [o for o in os.getenv("KAIRO_CORS", "" if production else "http://localhost:5173").split(",") if o]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST", "DELETE"],
                           allow_headers=["Authorization", "Content-Type", "Last-Event-ID"])
    app.state.registry = reg

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # noqa: ANN001, ANN202
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        if "text/event-stream" not in resp.headers.get("content-type", ""):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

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
    def issue(ws: Workspace, p: Principal, *, typ: str = "session", ttl: int = 8 * 3600) -> str:
        claims: dict[str, Any] = {"sub": p.real.id, "ws": ws.id, "typ": typ, "exp": int(time.time()) + ttl}
        if p.acting_as:
            claims["act"] = p.acting_as.id
        return jwt.encode(claims, secret, algorithm=ALGO)

    def decode(raw: str, typ: str) -> Ctx:
        try:
            c = jwt.decode(raw, secret, algorithms=[ALGO])
            if c.get("typ", "session") != typ:
                raise HTTPException(401, "invalid token")
            ws = reg.get(c.get("ws") or None)
            pl = ws.platform
            return Ctx(ws, Principal(pl.user(c["sub"]), pl.user(c["act"]) if c.get("act") else None))
        except (jwt.PyJWTError, NotFound, KeyError):
            raise HTTPException(401, "invalid or expired session") from None

    def ctx(authorization: str | None = Header(default=None)) -> Ctx:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "missing token")
        return decode(authorization.split(" ", 1)[1], "session")

    def me_view(c: Ctx) -> dict[str, Any]:
        p, u = c.p, c.p.effective
        return {"id": p.real.id, "name": p.real.name, "acting_as": p.acting_as.name if p.acting_as else None,
                "is_admin": has_capability_anywhere(p.real, Capability.ADMIN), "workspace": c.ws.id,
                "scopes": [{"role": g.role.name, "org_node": g.org_node_id,
                            "capabilities": sorted(x.value for x in g.role.capabilities)} for g in u.grants]}

    def client_ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "workspaces": len(reg.all())}

    @app.get("/workspaces")
    def workspaces() -> list[dict[str, Any]]:
        # Only demo workspaces are listed; an uploaded workspace is reachable by its private id.
        return [w.summary(show_people) for w in reg.demos()]

    @app.get("/workspaces/{ws_id}")
    def workspace_public(ws_id: str) -> dict[str, Any]:
        return reg.get(ws_id).summary(show_people and reg.get(ws_id).kind == "demo")

    @app.post("/auth/login")
    def login(body: LoginBody, request: Request) -> dict[str, Any]:
        if not login_throttle.allow(f"{client_ip(request)}|{body.workspace}|{body.user_id}"):
            raise HTTPException(429, "too many sign-in attempts; wait a minute and try again")
        try:
            ws = reg.get(body.workspace)
        except NotFound:
            verify_password(body.password, None)
            raise HTTPException(401, "bad credentials") from None
        if not verify_password(body.password, ws.platform.sc.passwords.get(body.user_id)):
            raise HTTPException(401, "bad credentials")
        c = Ctx(ws, Principal(ws.platform.user(body.user_id)))
        with ws.lock:
            ws.platform._audit(body.user_id, "auth.login", "user", body.user_id, {})
        return {"token": issue(ws, c.p), "me": me_view(c)}

    @app.post("/events/ticket")
    def ticket(c: Ctx = Depends(ctx)) -> dict[str, str]:
        """A one-minute token for opening the event stream. EventSource cannot send headers, so the
        stream takes its credential in the URL; a short-lived ticket keeps the session token out of logs."""
        return {"ticket": issue(c.ws, c.p, typ="stream", ttl=60)}

    @app.get("/me")
    def me(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        return me_view(c)

    @app.get("/workspace")
    def workspace(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            view = c.pl.workspace_view(c.p)
        if not demo:
            view["scenarios"] = []
        return {"id": c.ws.id, "kind": c.ws.kind, "paused": c.ws.paused, **view}

    @app.post("/workspace/replay")
    def start_replay(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        if c.p.acting_as or not has_capability_anywhere(c.p.real, Capability.ADMIN):
            raise PermissionDenied("admin only")
        with c.ws.lock:
            if c.ws.paused:
                c.ws.paused = False
                c.pl._audit(c.p.real.id, "data.replay_started", "platform", "0", {"tick": c.pl.tick})
                c.pl.bus.publish("workspace.updated", data={})
        return {"paused": c.ws.paused}

    @app.get("/org")
    def org(c: Ctx = Depends(ctx)) -> list[dict[str, Any]]:
        pl = c.pl
        # Each unit's lead: the person who can approve actions there, else the lead of the nearest parent unit.
        direct = {g.org_node_id: {"id": u.id, "name": u.name} for u in pl.sc.users for g in u.grants
                  if Capability.APPROVE_ACTION in g.role.capabilities and Capability.ADMIN not in g.role.capabilities}
        root_admin = next(({"id": u.id, "name": u.name} for u in pl.sc.users for g in u.grants
                           if Capability.ADMIN in g.role.capabilities), None)
        nodes = {n.id: n for n in pl.tree.nodes()}

        def lead(nid: str | None) -> dict[str, str] | None:
            while nid is not None:
                if nid in direct:
                    return direct[nid]
                if nodes[nid].parent_id is None:
                    return root_admin
                nid = nodes[nid].parent_id
            return None

        return [{"id": n.id, "name": n.name, "parent": n.parent_id, "lead": lead(n.id)} for n in nodes.values()]

    @app.get("/users")
    def users(c: Ctx = Depends(ctx)) -> list[dict[str, Any]]:
        return c.pl.users_view(c.p)

    @app.get("/clients")
    def clients(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.clients_view(c.p)

    # ---- uploads ------------------------------------------------------------
    @app.get("/samples/{name}")
    def sample(name: str) -> Response:
        if name not in SAMPLES:
            raise NotFound(name)
        return Response(SAMPLES[name].read_bytes(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    if uploads:
        @app.post("/workspaces/preview")
        def preview(body: PreviewBody, request: Request) -> dict[str, Any]:
            if not upload_throttle.allow(f"preview|{client_ip(request)}"):
                raise HTTPException(429, "too many uploads; try again in a few minutes")
            try:
                return parse_table(body.csv.encode()).describe()
            except TableError as e:
                raise HTTPException(422, str(e)) from None

        @app.post("/workspaces")
        def create_workspace(body: UploadBody, request: Request) -> dict[str, Any]:
            if not upload_throttle.allow(f"create|{client_ip(request)}"):
                raise HTTPException(429, "too many uploads; try again in a few minutes")
            try:
                table = parse_table(body.csv.encode())
            except TableError as e:
                raise HTTPException(422, str(e)) from None
            sc = scenario_from_table(table, company=body.company, departments=body.departments,
                                     owner_name=body.owner_name, password_hash=hash_password(body.password),
                                     money_column=body.money_column)
            pl = Platform(sc, DuckDBStore(), sc.make_source(), explainer=explainer_from_env(),
                          settings=Settings(propose_limit=max(12, 3 * len(sc.graph.metrics))))
            pl.bootstrap()
            ws = reg.add(Workspace(Registry.new_upload_id(), pl, "upload", paused=True))
            c = Ctx(ws, Principal(pl.user("owner")))
            return {"token": issue(ws, c.p), "me": me_view(c), "workspace": ws.id}

    # ---- reads --------------------------------------------------------------
    @app.get("/graph")
    def graph(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.graph_view(c.p)

    @app.get("/links")
    def links(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.links_view(c.p)

    @app.post("/links/check")
    def links_check(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            n = c.pl.recheck_links(c.p)
            return {"suggested": n, **c.pl.links_view(c.p)}

    @app.post("/links/{link_id}/confirm")
    def link_confirm(link_id: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.confirm_link(c.p, link_id)

    @app.post("/links/{link_id}/reject")
    def link_reject(link_id: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.reject_link(c.p, link_id)

    @app.get("/metrics/{metric_id}/series")
    def series(metric_id: str, last: int = Query(default=120, ge=1, le=2000), c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.series(c.p, metric_id, last)

    @app.get("/incidents")
    def incidents(status: str | None = None, c: Ctx = Depends(ctx)) -> list[dict[str, Any]]:
        with c.ws.lock:
            return c.pl.list_incidents(c.p, status)

    @app.get("/incidents/{incident_id}/compare")
    def compare(incident_id: str, c: Ctx = Depends(ctx)) -> list[dict[str, Any]]:
        with c.ws.lock:
            return c.pl.compare_views(c.p, incident_id)

    @app.get("/incidents/{incident_id}")
    def incident(incident_id: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.get_incident(c.p, incident_id)

    # ---- writes -------------------------------------------------------------
    @app.post("/incidents/{incident_id}/ack")
    def ack(incident_id: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.acknowledge(c.p, incident_id)

    @app.post("/incidents/{incident_id}/actions")
    def approve(incident_id: str, body: NoteBody, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return c.pl.approve_action(c.p, incident_id, body.note)

    @app.post("/incidents/{incident_id}/feedback")
    def feedback(incident_id: str, body: FeedbackBody, c: Ctx = Depends(ctx)) -> dict[str, str]:
        with c.ws.lock:
            c.pl.submit_feedback(c.p, incident_id, body.verdict, body.true_cause)
        return {"ok": "true"}

    @app.post("/view-as/{user_id}")
    def view_as(user_id: str, c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            np_ = c.pl.start_view_as(c.p, user_id)
        n = Ctx(c.ws, np_)
        return {"token": issue(c.ws, np_), "me": me_view(n)}

    @app.delete("/view-as")
    def end_view_as(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            np_ = c.pl.end_view_as(c.p)
        n = Ctx(c.ws, np_)
        return {"token": issue(c.ws, np_), "me": me_view(n)}

    @app.get("/audit")
    def audit(c: Ctx = Depends(ctx)) -> dict[str, Any]:
        with c.ws.lock:
            return {"intact": c.pl.audit.verify() is None, "entries": c.pl.audit_view(c.p)}

    # ---- demo controls ------------------------------------------------------
    if demo:
        def _admin(c: Ctx) -> None:
            if c.p.acting_as or not has_capability_anywhere(c.p.real, Capability.ADMIN):
                raise PermissionDenied("admin only")

        @app.post("/sim/inject")
        def inject(body: InjectBody, c: Ctx = Depends(ctx)) -> dict[str, Any]:
            _admin(c)
            if body.scenario not in c.pl.sc.faults:
                raise ValueError(f"unknown scenario; choose from {sorted(c.pl.sc.faults)}")
            with c.ws.lock:
                f = c.pl.inject(body.scenario)
            return {"scenario": body.scenario, "at_tick": f.at_tick}

        @app.post("/sim/advance")
        def advance(body: AdvanceBody, c: Ctx = Depends(ctx)) -> dict[str, Any]:
            _admin(c)
            c.ws.advance(max(1, min(body.ticks, 200)), force=True)
            return {"tick": c.pl.tick}

        @app.get("/sim/scenarios")
        def scenarios(c: Ctx = Depends(ctx)) -> list[str]:
            return sorted(c.pl.sc.faults) if c.pl.sc.simulated else []

    # ---- SSE ----------------------------------------------------------------
    def sse(ev_id: int | None, event: str, data: Any) -> str:
        head = f"id: {ev_id}\n" if ev_id is not None else ""
        return f"{head}event: {event}\ndata: {json.dumps(data)}\n\n"

    @app.get("/events")
    async def events(request: Request, ticket: str = Query(...),
                     last_event_id: str | None = Header(default=None, alias="Last-Event-ID"),
                     heartbeat: float = 15.0):
        c = decode(ticket, "stream")
        ws, pl, viewer = c.ws, c.pl, c.p.effective
        q = pl.bus.subscribe()

        def _locked_event(ev):  # noqa: ANN001
            with ws.lock:
                return pl.event_for(viewer, ev)

        async def gen():
            try:
                with ws.lock:
                    snap = pl.snapshot(viewer)
                yield sse(None, "snapshot", snap)
                if last_event_id and last_event_id.isdigit():
                    for ev in pl.bus.replay(int(last_event_id)):
                        payload = _locked_event(ev)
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
                    payload = await asyncio.to_thread(_locked_event, ev)
                    if payload is not None:
                        yield sse(ev.id, ev.type, payload)
            finally:
                pl.bus.unsubscribe(q)

        return StreamingResponse(gen(), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
