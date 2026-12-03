"""People and sessions."""
from __future__ import annotations

import hashlib
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_email(email: str) -> str:
    return email.strip().lower()


def email_problem(email: str) -> str | None:
    return None if EMAIL_RE.match(email) and len(email) <= 254 else "Enter an email address like name@company.com."


@dataclass(frozen=True)
class User:
    id: UUID
    email: str
    name: str
    title: str | None
    status: str


@dataclass(frozen=True)
class SessionToken:
    """The secret goes to the browser once; only its SHA-256 is stored."""
    secret: str

    @classmethod
    def new(cls) -> SessionToken:
        return cls(secrets.token_urlsafe(32))

    @property
    def hash(self) -> bytes:
        return token_hash(self.secret)


def token_hash(secret: str) -> bytes:
    return hashlib.sha256(secret.encode()).digest()


@dataclass(frozen=True)
class Session:
    token_hash: bytes
    tenant_id: UUID
    user_id: UUID
    view_as_user_id: UUID | None
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime

    def is_live(self, now: datetime, idle: timedelta) -> bool:
        return now < self.expires_at and now - self.last_used_at < idle
