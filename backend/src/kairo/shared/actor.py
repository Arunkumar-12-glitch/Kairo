"""Who is doing something, for audit and authorization."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
from uuid import UUID


@dataclass(frozen=True)
class Actor:
    kind: Literal["user", "operator", "system"]
    id: UUID | None = None
    acting_as_id: UUID | None = None    # set during view-as or an operator support session

    @classmethod
    def system(cls) -> Actor:
        return cls("system")
