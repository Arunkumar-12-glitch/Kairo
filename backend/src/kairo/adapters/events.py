"""In-process event bus with a replay ring buffer. Filtering is per subscriber."""
from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True)
class Event:
    id: int
    type: str
    ref: str | None = None       # e.g. incident id
    data: Any = None             # raw payload; transformed per viewer on delivery


# transform(event) -> payload to send, or None if this viewer must not see it
Transform = Callable[[Event], Any | None]

QUEUE_MAX = 1000


def _offer(q: asyncio.Queue[Event], ev: Event) -> None:
    """A slow client loses its oldest events instead of growing memory without bound."""
    if q.full():
        q.get_nowait()
    q.put_nowait(ev)


class EventBus:
    def __init__(self, buffer: int = 500) -> None:
        self._buf: deque[Event] = deque(maxlen=buffer)
        self._subs: list[tuple[asyncio.Queue[Event], asyncio.AbstractEventLoop]] = []
        self._next = 1

    def publish(self, type: str, ref: str | None = None, data: Any = None) -> Event:
        ev = Event(self._next, type, ref, data)
        self._next += 1
        self._buf.append(ev)
        for q, loop in list(self._subs):
            loop.call_soon_threadsafe(_offer, q, ev)
        return ev

    def replay(self, after_id: int) -> list[Event]:
        return [e for e in self._buf if e.id > after_id]

    def subscribe(self) -> asyncio.Queue[Event]:
        q: asyncio.Queue[Event] = asyncio.Queue(maxsize=QUEUE_MAX)
        self._subs.append((q, asyncio.get_running_loop()))
        return q

    def unsubscribe(self, q: asyncio.Queue[Event]) -> None:
        self._subs = [(x, l) for x, l in self._subs if x is not q]
