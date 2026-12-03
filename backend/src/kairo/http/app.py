"""FastAPI application factory."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, FastAPI

from kairo.identity.service import SessionPolicy
from kairo.shared.config import Settings
from kairo.shared.db import Database
from kairo.shared.ratelimit import AttemptLimiter

from . import errors
from .middleware import SameOriginWrites, SecurityHeaders
from .routers import auth, data, health, organisation, overview, people, problems, sandbox, stream

API_PREFIX = "/api/v1"


def create_app(settings: Settings, db: Database | None = None) -> FastAPI:
    app = FastAPI(title="Kairo API", version="2.0.0", docs_url=None, redoc_url=None,
                  openapi_url=f"{API_PREFIX}/openapi.json")
    app.state.settings = settings
    app.state.db = db or Database(settings.database_url)
    app.state.session_policy = SessionPolicy(idle=timedelta(hours=settings.session_idle_hours),
                                             absolute=timedelta(days=settings.session_absolute_days))
    app.state.login_limiter = AttemptLimiter(settings.login_attempts_per_window, settings.login_window_seconds)
    app.state.signup_limiter = AttemptLimiter(20, 3600)

    errors.install(app)
    app.add_middleware(SameOriginWrites, origin=settings.site_origin)
    app.add_middleware(SecurityHeaders, hsts=settings.environment == "production")

    api = APIRouter(prefix=API_PREFIX)
    for module in (health, auth, organisation, people, data, problems, overview, sandbox, stream):
        api.include_router(module.router)
    app.include_router(api)
    return app
