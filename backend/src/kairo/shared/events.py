"""Events for live updates. Written to the outbox in the business transaction, so an event exists exactly when
the change it announces committed. Payloads carry ids and the departments involved, never data: subscribers
refetch through the normal API, where authorization applies."""
from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

TYPES = frozenset({"readings.written", "problem.opened", "problem.updated", "problem.resolved", "link.changed",
                   "page.published", "feed.changed", "member.changed", "metric.changed", "branding.changed",
                   "support.changed"})


def emit(conn: Connection, tenant_id: UUID, type_: str, *, units: Iterable[UUID] = (), **payload: Any) -> None:
    """`units`: departments whose viewers may receive the event; empty means everyone in the company."""
    if type_ not in TYPES:
        raise ValueError(f"unknown event type {type_}")
    body = {**payload, "units": sorted({str(u) for u in units})}
    conn.execute(text("insert into outbox (tenant_id, type, payload) values (:t, :ty, cast(:p as jsonb))"),
                 {"t": tenant_id, "ty": type_, "p": json.dumps(body, default=str)})
