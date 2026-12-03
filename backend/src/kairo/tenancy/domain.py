"""Company identity rules."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,38}[a-z0-9]$")
RESERVED_SLUGS = frozenset({"admin", "api", "app", "control", "kairo", "login", "signup", "support", "www"})
DEFAULT_SEED_COLOR = "#2a4fc7"    # cobalt, oklch(0.49 0.17 268)

Mode = Literal["live", "sandbox"]


@dataclass(frozen=True)
class Tenant:
    id: UUID
    slug: str
    name: str
    mode: Mode
    status: str
    time_zone: str
    currency: str


@dataclass(frozen=True)
class Branding:
    display_name: str
    seed_color: str


def suggest_slug(company_name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", company_name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:40].strip("-")
    return slug if len(slug) >= 3 else (slug + "-co")[:40]


def slug_problem(slug: str) -> str | None:
    if not SLUG_RE.match(slug):
        return "Use 3 to 40 lowercase letters, numbers or hyphens, starting and ending with a letter or number."
    if slug in RESERVED_SLUGS:
        return "This address is reserved."
    return None
