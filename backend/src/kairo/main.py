"""ASGI entrypoint: ``uvicorn kairo.main:app``. Set KAIRO_TICK_SECONDS=0 to drive time manually."""
from kairo.adapters.api.app import create_app

app = create_app()
