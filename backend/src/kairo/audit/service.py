"""Append to and verify a tenant's audit chain. Appends run in the caller's transaction, so an action and its
audit entry commit or roll back together."""
from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, text

from kairo.shared.actor import Actor
from kairo.shared.clock import utcnow

from .domain import GENESIS, Entry, body, digest, first_broken


def record(conn: Connection, tenant_id: UUID, actor: Actor, verb: str, object_type: str, object_id: str | UUID,
           payload: dict[str, Any] | None = None) -> Entry:
    # Serialise appends per tenant so sequence numbers and the chain stay linear.
    conn.execute(text("select pg_advisory_xact_lock(hashtextextended('audit:' || :t, 0))"), {"t": str(tenant_id)})
    last = conn.execute(text(
        "select seq, hash from audit_entry where tenant_id = :t order by seq desc limit 1"), {"t": tenant_id}).first()
    seq, prev = (last.seq + 1, last.hash) if last else (1, GENESIS)
    at = utcnow()
    actor_id = str(actor.id) if actor.id else None
    acting_as = str(actor.acting_as_id) if actor.acting_as_id else None
    payload = payload or {}
    h = digest(prev, body(seq, at, actor.kind, actor_id, acting_as, verb, object_type, str(object_id), payload))
    conn.execute(text("""
        insert into audit_entry (tenant_id, seq, at, actor_kind, actor_id, acting_as_id, verb, object_type,
                                 object_id, payload, prev_hash, hash)
        values (:t, :seq, :at, :kind, :actor, :acting_as, :verb, :otype, :oid, cast(:payload as jsonb), :prev, :hash)
    """), {"t": tenant_id, "seq": seq, "at": at, "kind": actor.kind, "actor": actor_id, "acting_as": acting_as,
           "verb": verb, "otype": object_type, "oid": str(object_id), "payload": json.dumps(payload),
           "prev": prev, "hash": h})
    return Entry(seq, at, actor.kind, actor_id, acting_as, verb, object_type, str(object_id), payload, prev, h)


def _row(r: Any) -> Entry:
    return Entry(r.seq, r.at, r.actor_kind, str(r.actor_id) if r.actor_id else None,
                 str(r.acting_as_id) if r.acting_as_id else None, r.verb, r.object_type, r.object_id, r.payload,
                 r.prev_hash, r.hash)


def entries(conn: Connection, *, before_seq: int | None = None, limit: int = 100) -> list[Entry]:
    rows = conn.execute(text("""
        select * from audit_entry where (cast(:before as bigint) is null or seq < :before)
        order by seq desc limit :limit
    """), {"before": before_seq, "limit": limit})
    return [_row(r) for r in rows]


def verify(conn: Connection) -> int | None:
    """First broken sequence number in the current tenant's chain, or None if intact."""
    rows = conn.execute(text("select * from audit_entry order by seq"))
    return first_broken([_row(r) for r in rows])
