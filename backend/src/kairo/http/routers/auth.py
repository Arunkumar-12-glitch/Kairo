from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from kairo.access.domain import Permission
from kairo.identity import service as identity
from kairo.people import service as people
from kairo.shared.errors import RateLimited
from kairo.tenancy import service as tenancy
from kairo.tenancy.domain import slug_problem

from ..context import SESSION_COOKIE, Ctx, Db, public, signed_in
from ..schemas import (
    BrandingOut,
    CompanyOut,
    LogInIn,
    LogInOut,
    ScopeOut,
    SessionOut,
    SignUpIn,
    SlugCheckOut,
    TenantOut,
    UserOut,
)
from ..schemas_people import AcceptIn, InvitationInfoOut, ResetIn, ResetInfoOut, ResetRequestIn

router = APIRouter(prefix="/auth", tags=["auth"])


def _client(request: Request) -> tuple[str | None, str | None]:
    return (request.client.host if request.client else None), request.headers.get("user-agent")


def _set_cookie(request: Request, response: Response, secret: str) -> None:
    s = request.app.state.settings
    response.set_cookie(SESSION_COOKIE, secret, max_age=s.session_absolute_days * 86400, path="/api",
                        httponly=True, secure=s.cookie_secure, samesite="lax")


@router.get("/slug-check", dependencies=[Depends(public)])
def slug_check(slug: str, db: Db) -> SlugCheckOut:
    slug = slug.strip().lower()
    if problem := slug_problem(slug):
        return SlugCheckOut(slug=slug, available=False, problem=problem)
    with db.unscoped() as conn:
        free = tenancy.slug_available(conn, slug)
    return SlugCheckOut(slug=slug, available=free, problem=None if free else "That address is taken.")


@router.post("/signup", status_code=status.HTTP_201_CREATED, dependencies=[Depends(public)])
def sign_up(body: SignUpIn, request: Request, response: Response, db: Db) -> LogInOut:
    ip, ua = _client(request)
    limiter = request.app.state.signup_limiter
    if limiter.blocked(f"ip:{ip}"):
        raise RateLimited("Too many companies created from this address. Try again later.")
    limiter.hit(f"ip:{ip}")
    sample = body.start == "sample"
    logged_in, _ = identity.sign_up(db, identity.SignUp(body.company_name, body.slug, body.name, body.email,
                                                         body.password, "sandbox" if sample else "live",
                                                         body.scenario if sample else None),
                                    request.app.state.session_policy,
                                    ip=ip, user_agent=ua)
    _set_cookie(request, response, logged_in.token.secret)
    return LogInOut(status="signed_in")


@router.post("/login", dependencies=[Depends(public)])
def log_in(body: LogInIn, request: Request, response: Response, db: Db) -> LogInOut:
    ip, ua = _client(request)
    limiter = request.app.state.login_limiter
    keys = (f"ip:{ip}", f"email:{body.email.strip().lower()}")
    if limiter.blocked(*keys):
        raise RateLimited("Too many sign-in attempts. Wait a few minutes and try again.")
    try:
        result = identity.log_in(db, body.email, body.password, body.company, request.app.state.session_policy,
                                 ip=ip, user_agent=ua)
    except Exception:
        limiter.hit(*keys)
        raise
    if isinstance(result, identity.ChooseCompany):
        return LogInOut(status="choose_company", companies=[CompanyOut(slug=c.slug, name=c.name)
                                                            for c in result.companies])
    limiter.reset(keys[1])
    _set_cookie(request, response, result.token.secret)
    return LogInOut(status="signed_in")


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(signed_in)])
def log_out(ctx: Ctx, request: Request, response: Response) -> Response:
    identity.log_out(ctx.conn, ctx.session)
    response.status_code = status.HTTP_204_NO_CONTENT
    response.delete_cookie(SESSION_COOKIE, path="/api", httponly=True, secure=request.app.state.settings.cookie_secure,
                           samesite="lax")
    return response


@router.get("/session", dependencies=[Depends(signed_in)])
def current_session(ctx: Ctx) -> SessionOut:
    user = identity.get_user(ctx.conn, ctx.session.user_id)
    viewing = identity.get_user(ctx.conn, ctx.session.view_as_user_id) if ctx.session.view_as_user_id else None
    t = tenancy.get_tenant(ctx.conn)
    b = tenancy.get_branding(ctx.conn)
    held = sorted(p.value for p in Permission if ctx.policy.can(p))
    policy = ctx.policy
    seen = policy.visible_units(Permission.METRICS_VIEW)
    departments = [u for u in policy.units.values() if u.id != policy.root_id]
    whole = policy.root_id in seen
    scope = ScopeOut(
        roles=[f"{a.role_name} in {policy.units[a.unit_id].name}"
               for a in policy.assignments if a.unit_id in policy.units],
        whole_company=whole,
        departments=[] if whole else sorted(u.name for u in departments if u.id in seen),
        departments_total=len(departments),
    )
    return SessionOut(
        user=UserOut(id=user.id, name=user.name, email=user.email, title=user.title),
        tenant=TenantOut(slug=t.slug, name=t.name, mode=t.mode, time_zone=t.time_zone, currency=t.currency),
        branding=BrandingOut(display_name=b.display_name, seed_color=b.seed_color),
        permissions=held,
        viewing_as=UserOut(id=viewing.id, name=viewing.name, email=viewing.email, title=viewing.title)
        if viewing else None,
        scope=scope,
    )


@router.get("/invitations/{token}", dependencies=[Depends(public)])
def invitation(token: str, db: Db) -> InvitationInfoOut:
    return InvitationInfoOut.model_validate(people.invitation_info(db, token))


@router.post("/invitations/{token}/accept", dependencies=[Depends(public)])
def accept_invitation(token: str, body: AcceptIn, request: Request, response: Response, db: Db) -> LogInOut:
    ip, ua = _client(request)
    tenant_id, user_id = people.accept_invitation(db, token, name=body.name, password=body.password)
    logged_in = identity.open_session_for(db, tenant_id, user_id, request.app.state.session_policy, ip=ip,
                                          user_agent=ua)
    _set_cookie(request, response, logged_in.token.secret)
    return LogInOut(status="signed_in")


@router.post("/password-reset", status_code=status.HTTP_202_ACCEPTED, dependencies=[Depends(public)])
def request_reset(body: ResetRequestIn, request: Request, db: Db) -> Response:
    ip, _ = _client(request)
    limiter = request.app.state.login_limiter
    keys = (f"reset-ip:{ip}", f"reset:{body.email.strip().lower()}")
    if limiter.blocked(*keys):
        raise RateLimited("Too many reset requests. Wait a few minutes and try again.")
    limiter.hit(*keys)
    people.request_reset(db, body.email, request.app.state.settings.site_origin)
    return Response(status_code=status.HTTP_202_ACCEPTED)


@router.get("/password-reset/{token}", dependencies=[Depends(public)])
def reset_info(token: str, db: Db) -> ResetInfoOut:
    return ResetInfoOut.model_validate(people.reset_info(db, token))


@router.post("/password-reset/{token}", dependencies=[Depends(public)])
def complete_reset(token: str, body: ResetIn, request: Request, response: Response, db: Db) -> LogInOut:
    ip, ua = _client(request)
    tenant_id, user_id = people.complete_reset(db, token, body.password)
    logged_in = identity.open_session_for(db, tenant_id, user_id, request.app.state.session_policy, ip=ip,
                                          user_agent=ua)
    _set_cookie(request, response, logged_in.token.secret)
    return LogInOut(status="signed_in")
