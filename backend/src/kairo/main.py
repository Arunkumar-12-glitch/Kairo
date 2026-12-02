"""ASGI entrypoint: ``uvicorn kairo.main:app``.

In development the Vite dev server proxies ``/api`` here. In production set ``KAIRO_STATIC`` to the
built frontend (``frontend/dist``): the API is served under ``/api`` and the app at ``/`` from one
process. Set ``KAIRO_TICK_SECONDS=0`` to drive time manually.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from kairo.adapters.api.app import create_app

# The app ships all its own scripts, styles and fonts; inline style attributes come from React.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")

logging.basicConfig(level=os.getenv("KAIRO_LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")


def build() -> FastAPI:
    api = create_app()
    static = os.getenv("KAIRO_STATIC")
    if not static:
        return api
    if not (Path(static) / "index.html").is_file():
        raise RuntimeError(f"KAIRO_STATIC={static} does not contain a built frontend (index.html)")
    # Mounted apps do not run their own lifespan, so the root app runs the API's (the live clock).
    root = FastAPI(lifespan=api.router.lifespan_context, docs_url=None, redoc_url=None, openapi_url=None)

    @root.middleware("http")
    async def page_headers(request, call_next):  # noqa: ANN001, ANN202
        resp = await call_next(request)
        if not request.url.path.startswith("/api"):
            resp.headers.setdefault("Content-Security-Policy", CSP)
            resp.headers.setdefault("X-Content-Type-Options", "nosniff")
            resp.headers.setdefault("X-Frame-Options", "DENY")
            resp.headers.setdefault("Referrer-Policy", "no-referrer")
        return resp

    root.mount("/api", api)
    root.mount("/", StaticFiles(directory=static, html=True), name="app")
    return root


app = build()
