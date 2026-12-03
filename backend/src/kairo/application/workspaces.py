"""Workspaces: one isolated Kairo instance per company.

Each workspace has its own org, people, metrics, data store, event bus, audit chain and lock. A token
issued in one workspace is never accepted in another. Demo workspaces come from templates; uploaded
workspaces are built from a customer's own CSV and expire after a while unless the deployment keeps
them.
"""
from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from kairo.application.platform import NotFound, Platform


@dataclass
class Workspace:
    id: str
    platform: Platform
    kind: str                       # "demo" | "upload"
    created: float = field(default_factory=time.time)
    lock: threading.RLock = field(default_factory=threading.RLock)
    # Uploads wait for their owner to review the suggested links before the replay starts.
    paused: bool = False

    def advance(self, n: int = 1, *, force: bool = False) -> None:
        if self.paused and not force:
            return
        with self.lock:
            self.platform.advance(n)

    def summary(self, show_people: bool) -> dict[str, Any]:
        sc = self.platform.sc
        return {"id": self.id, "name": sc.name, "sector": sc.sector, "description": sc.description,
                "kind": self.kind, "simulated": sc.simulated,
                "people": self.platform.people_view() if show_people else []}


class Registry:
    def __init__(self, max_uploads: int = 20, upload_ttl: float = 12 * 3600,
                 clock: Callable[[], float] = time.time) -> None:
        self._ws: dict[str, Workspace] = {}
        self._lock = threading.Lock()
        self.max_uploads, self.upload_ttl, self.clock = max_uploads, upload_ttl, clock

    def add(self, ws: Workspace) -> Workspace:
        with self._lock:
            if ws.id in self._ws:
                raise ValueError(f"duplicate workspace {ws.id}")
            if ws.kind == "upload":
                self._evict_locked()
                uploads = sorted((w for w in self._ws.values() if w.kind == "upload"), key=lambda w: w.created)
                while len(uploads) >= self.max_uploads:
                    del self._ws[uploads.pop(0).id]
            self._ws[ws.id] = ws
        return ws

    def get(self, ws_id: str | None) -> Workspace:
        with self._lock:
            self._evict_locked()
            if ws_id is None:
                demo = [w for w in self._ws.values() if w.kind == "demo"]
                if not demo:
                    raise NotFound("workspace")
                return demo[0]
            if ws_id not in self._ws:
                raise NotFound("workspace")
            return self._ws[ws_id]

    def all(self) -> list[Workspace]:
        with self._lock:
            self._evict_locked()
            return list(self._ws.values())

    def demos(self) -> list[Workspace]:
        return [w for w in self.all() if w.kind == "demo"]

    def _evict_locked(self) -> None:
        now = self.clock()
        for k in [k for k, w in self._ws.items() if w.kind == "upload" and now - w.created > self.upload_ttl]:
            del self._ws[k]

    @staticmethod
    def new_upload_id() -> str:
        return "u_" + secrets.token_urlsafe(9).replace("-", "a").replace("_", "b")
