"""Append-only, hash-chained audit log. Tamper-evident, not tamper-proof."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Callable

GENESIS = "0" * 64


@dataclass(frozen=True)
class AuditEntry:
    id: int
    ts: float
    actor_id: str
    acting_as_id: str | None
    verb: str
    object_type: str
    object_id: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str


def _digest(prev: str, body: dict[str, Any]) -> str:
    raw = json.dumps(body, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(f"{prev}|{raw}".encode()).hexdigest()


@dataclass
class AuditLog:
    entries: list[AuditEntry] = field(default_factory=list)
    sink: Callable[[AuditEntry], None] | None = None   # durable copy, e.g. a database table

    def restore(self, entries: list[AuditEntry]) -> int | None:
        """Load previously persisted entries. Returns the first corrupted id, or None if intact."""
        self.entries = list(entries)
        return self.verify()

    def append(
        self,
        *,
        ts: float,
        actor_id: str,
        verb: str,
        object_type: str,
        object_id: str,
        payload: dict[str, Any] | None = None,
        acting_as_id: str | None = None,
    ) -> AuditEntry:
        prev = self.entries[-1].hash if self.entries else GENESIS
        body = {
            "id": len(self.entries) + 1,
            "ts": ts,
            "actor_id": actor_id,
            "acting_as_id": acting_as_id,
            "verb": verb,
            "object_type": object_type,
            "object_id": object_id,
            "payload": payload or {},
        }
        entry = AuditEntry(prev_hash=prev, hash=_digest(prev, body), **body)
        if self.sink is not None:
            self.sink(entry)  # write-ahead: if persisting fails, the entry is not recorded at all
        self.entries.append(entry)
        return entry

    def verify(self) -> int | None:
        """Return the id of the first corrupted entry, or None if the chain is intact."""
        prev = GENESIS
        for e in self.entries:
            body = {
                "id": e.id, "ts": e.ts, "actor_id": e.actor_id, "acting_as_id": e.acting_as_id,
                "verb": e.verb, "object_type": e.object_type, "object_id": e.object_id,
                "payload": e.payload,
            }
            if e.prev_hash != prev or e.hash != _digest(prev, body):
                return e.id
            prev = e.hash
        return None
