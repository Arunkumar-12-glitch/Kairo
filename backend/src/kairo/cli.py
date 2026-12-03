"""kairo db bootstrap | kairo db migrate | kairo api | kairo worker | kairo openapi"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]


def bootstrap(superuser_url: str, database: str, owner_password: str | None, app_password: str | None) -> None:
    """Create the two roles and the database. Run once per environment with a superuser connection."""
    engine = create_engine(superuser_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        for role, extra, password in (("kairo_owner", "BYPASSRLS", owner_password), ("kairo_app", "", app_password)):
            exists = conn.execute(text("select 1 from pg_roles where rolname = :r"), {"r": role}).first()
            verb = "alter" if exists else "create"
            pw = " password :pw" if password else ""
            conn.execute(text(f"{verb} role {role} login {extra}{pw}"), {"pw": password} if password else {})
        if not conn.execute(text("select 1 from pg_database where datname = :d"), {"d": database}).first():
            conn.execute(text(f'create database "{database}" owner kairo_owner'))
    engine.dispose()
    db_url = make_url(superuser_url).set(database=database)
    engine = create_engine(db_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as conn:
        conn.execute(text("revoke create on schema public from public"))
        conn.execute(text("alter schema public owner to kairo_owner"))
    engine.dispose()


def migrate(owner_url: str, revision: str = "head") -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.attributes["url"] = owner_url
    command.upgrade(cfg, revision)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="kairo")
    sub = parser.add_subparsers(dest="command", required=True)
    db = sub.add_parser("db").add_subparsers(dest="db_command", required=True)
    b = db.add_parser("bootstrap", help="create roles and database (superuser)")
    b.add_argument("--superuser-url", default=os.environ.get("KAIRO_SUPERUSER_DATABASE_URL"))
    b.add_argument("--database", default="kairo")
    db.add_parser("migrate", help="apply migrations as kairo_owner")
    oa = sub.add_parser("openapi", help="write the OpenAPI document (the frontend generates its types from it)")
    oa.add_argument("--out", default="-")
    api = sub.add_parser("api", help="run the HTTP API")
    api.add_argument("--host", default="127.0.0.1")
    api.add_argument("--port", type=int, default=8000)
    api.add_argument("--with-worker", action="store_true",
                     help="also run the worker in this process (single-container deployments)")
    sub.add_parser("worker", help="run the worker: sandbox feeds, analysis, escalation, clean-up")
    args = parser.parse_args(argv)

    if args.command == "db" and args.db_command == "bootstrap":
        if not args.superuser_url:
            sys.exit("Set --superuser-url or KAIRO_SUPERUSER_DATABASE_URL")
        bootstrap(args.superuser_url, args.database, os.environ.get("KAIRO_OWNER_PASSWORD"),
                  os.environ.get("KAIRO_APP_PASSWORD"))
    elif args.command == "db" and args.db_command == "migrate":
        url = os.environ.get("KAIRO_OWNER_DATABASE_URL")
        if not url:
            sys.exit("Set KAIRO_OWNER_DATABASE_URL")
        migrate(url)
    elif args.command == "openapi":
        import json

        from kairo.http.app import create_app
        from kairo.shared.config import Settings

        # No connection is opened: the engine connects lazily.
        app = create_app(Settings("postgresql+psycopg://kairo_app@localhost/kairo", None, "http://localhost"))
        doc = json.dumps(app.openapi(), indent=2, sort_keys=True) + "\n"
        if args.out == "-":
            sys.stdout.write(doc)
        else:
            Path(args.out).write_text(doc, encoding="utf-8")
    elif args.command == "api":
        import uvicorn

        from kairo.http.app import create_app
        from kairo.shared.config import Settings

        settings = Settings.from_env()
        if args.with_worker:
            from kairo.shared.db import Database
            from kairo.worker.loop import start_in_thread

            start_in_thread(Database(settings.database_url, pool_size=3))
        uvicorn.run(create_app(settings), host=args.host, port=args.port, proxy_headers=True)
    elif args.command == "worker":
        import logging
        import signal
        import threading

        from kairo.shared.config import Settings
        from kairo.shared.db import Database
        from kairo.worker.loop import Worker

        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
        stop = threading.Event()
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: stop.set())
        Worker(Database(Settings.from_env().database_url, pool_size=3)).run(stop)


if __name__ == "__main__":
    main()
