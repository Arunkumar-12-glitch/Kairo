"""Runtime configuration, read once from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Literal

Environment = Literal["development", "test", "production"]


@dataclass(frozen=True)
class Settings:
    database_url: str                     # connects as kairo_app: no ownership, no BYPASSRLS
    owner_database_url: str | None        # connects as kairo_owner: migrations only
    site_origin: str                      # the one origin allowed to send unsafe requests
    environment: Environment = "development"
    session_idle_hours: int = 12
    session_absolute_days: int = 7
    login_attempts_per_window: int = 10   # per IP and per email
    login_window_seconds: int = 300

    @property
    def cookie_secure(self) -> bool:
        return self.environment == "production"

    @classmethod
    def from_env(cls) -> Settings:
        env = os.environ.get("KAIRO_ENV", "development")
        if env not in ("development", "test", "production"):
            raise ValueError(f"KAIRO_ENV must be development, test or production, not {env!r}")
        try:
            database_url = os.environ["KAIRO_DATABASE_URL"]
        except KeyError:
            raise ValueError("KAIRO_DATABASE_URL is required (postgresql+psycopg://kairo_app@host/db)") from None
        origin = os.environ.get("KAIRO_SITE_ORIGIN", "http://localhost:5173")
        if env == "production" and not origin.startswith("https://"):
            raise ValueError("KAIRO_SITE_ORIGIN must be https in production")
        return cls(
            database_url=database_url,
            owner_database_url=os.environ.get("KAIRO_OWNER_DATABASE_URL"),
            site_origin=origin.rstrip("/"),
            environment=env,  # type: ignore[arg-type]
        )
