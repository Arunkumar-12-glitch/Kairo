"""Run the API against a persistent embedded Postgres, for local development without Docker.

    uv run python scripts/dev.py            # http://127.0.0.1:8000, data kept in backend/.devdb

The worker (sandbox feeds, analysis, escalation) runs in a thread of the same process. Set KAIRO_NO_WORKER=1 to
leave it off and run `kairo worker` separately.

The database is bootstrapped and migrated on every start, exactly like production: migrations as kairo_owner,
the API as kairo_app.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pgserver
import uvicorn
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kairo.cli import bootstrap, migrate  # noqa: E402
from kairo.http.app import create_app  # noqa: E402
from kairo.shared.config import Settings  # noqa: E402
from kairo.shared.db import Database  # noqa: E402
from kairo.worker.loop import start_in_thread  # noqa: E402


def main() -> None:
    data = ROOT / ".devdb"
    data.mkdir(exist_ok=True)
    server = pgserver.get_server(str(data), cleanup_mode=None)
    superuser = server.get_uri().replace("postgresql://", "postgresql+psycopg://")
    bootstrap(superuser, "kairo", None, None)
    base = make_url(superuser).set(database="kairo", password=None)
    owner = base.set(username="kairo_owner").render_as_string(hide_password=False)
    app_url = base.set(username="kairo_app").render_as_string(hide_password=False)
    migrate(owner)
    settings = Settings(database_url=app_url, owner_database_url=owner,
                        site_origin=os.environ.get("KAIRO_SITE_ORIGIN", "http://localhost:5173"))
    if not os.environ.get("KAIRO_NO_WORKER"):
        import logging

        logging.basicConfig(level=logging.INFO)
        start_in_thread(Database(app_url, pool_size=3))
    uvicorn.run(create_app(settings), host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))


if __name__ == "__main__":
    main()
