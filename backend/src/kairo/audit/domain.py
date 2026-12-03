"""Per-tenant hash chain. Tamper-evident: any edited, removed or reordered entry breaks verification."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any

GENESIS = "0" * 64


@dataclass(frozen=True)
class Entry:
    seq: int
    at: datetime
    actor_kind: str
    actor_id: str | None
    acting_as_id: str | None
    verb: str
    object_type: str
    object_id: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str


def body(seq: int, at: datetime, actor_kind: str, actor_id: str | None, acting_as_id: str | None, verb: str,
         object_type: str, object_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"seq": seq, "at": at.isoformat(), "actor_kind": actor_kind, "actor_id": actor_id,
            "acting_as_id": acting_as_id, "verb": verb, "object_type": object_type, "object_id": object_id,
            "payload": payload}


def digest(prev_hash: str, entry_body: dict[str, Any]) -> str:
    raw = json.dumps(entry_body, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(f"{prev_hash}|{raw}".encode()).hexdigest()


def first_broken(entries: list[Entry]) -> int | None:
    """Sequence number of the first entry that does not verify, or None if the chain is intact."""
    prev, expected_seq = GENESIS, 1
    for e in entries:
        b = body(e.seq, e.at, e.actor_kind, e.actor_id, e.acting_as_id, e.verb, e.object_type, e.object_id,
                 e.payload)
        if e.seq != expected_seq or e.prev_hash != prev or e.hash != digest(prev, b):
            return e.seq
        prev, expected_seq = e.hash, e.seq + 1
    return None
