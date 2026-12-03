"""The worker owns time: it advances sandbox feeds, runs analysis when readings land, and escalates overdue
problems. One leader at a time, elected by a Postgres advisory lock held on a dedicated connection; other
workers wait for the lock (system design §3)."""
from __future__ import annotations

import logging
import os
import threading
import time
from uuid import UUID

from sqlalchemy import text

from kairo.problems import service as problems
from kairo.shared.db import Database
from kairo.simulation import service as simulation

log = logging.getLogger("kairo.worker")
LOCK_KEY = 7_406_311_121   # arbitrary, fixed: "kairo worker"


class Worker:
    def __init__(self, db: Database, *, interval: float = 1.0, sweep_every: float = 60.0) -> None:
        self.db = db
        self.interval = interval
        self.sweep_every = sweep_every
        self._last_sweep = 0.0
        self._last_prune = 0.0
        self.last_error: str | None = None

    def run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            try:
                with self.db.engine.connect() as lock_conn:
                    got = lock_conn.execute(text("select pg_try_advisory_lock(:k)"), {"k": LOCK_KEY}).scalar()
                    lock_conn.commit()
                    if not got:
                        stop.wait(5)
                        continue
                    log.info("worker leader elected (pid %s)", os.getpid())
                    while not stop.is_set():
                        started = time.monotonic()
                        self.tick()
                        stop.wait(max(0.05, self.interval - (time.monotonic() - started)))
                    lock_conn.execute(text("select pg_advisory_unlock(:k)"), {"k": LOCK_KEY})
                    lock_conn.commit()
            except Exception:
                log.exception("worker loop failed; retrying")
                stop.wait(5)

    def tick(self) -> None:
        analysed: set[UUID] = set()
        with self.db.unscoped() as conn:
            feeds = [r.tenant_id for r in conn.execute(text("select tenant_id from kairo_worker_feeds()"))]
        for tenant_id in feeds:
            self._guard(tenant_id, self._advance, analysed)
        with self.db.unscoped() as conn:
            queued = [r.tenant_id for r in conn.execute(text("select tenant_id from kairo_worker_claim_analysis(25)"))]
        for tenant_id in queued:
            if tenant_id not in analysed:
                self._guard(tenant_id, self._analyse, analysed)
        now = time.monotonic()
        if now - self._last_sweep >= self.sweep_every:
            self._last_sweep = now
            with self.db.unscoped() as conn:
                due = [r.tenant_id for r in conn.execute(
                    text("select tenant_id from kairo_worker_open_problem_tenants()"))]
            for tenant_id in due:
                if tenant_id not in analysed:
                    self._guard(tenant_id, self._analyse, analysed)
        if now - self._last_prune >= 3600:
            self._last_prune = now
            with self.db.unscoped() as conn:
                conn.execute(text("select kairo_outbox_prune(interval '2 days')"))
                if conn.execute(text("select 1 from pg_proc where proname = 'kairo_cleanup'")).first():
                    conn.execute(text("select kairo_cleanup()"))
        with self.db.unscoped() as conn:
            conn.execute(text("""
                insert into worker_heartbeat (id, beat_at, pid, last_error) values (1, now(), :pid, :err)
                on conflict (id) do update set beat_at = now(), pid = excluded.pid, last_error = excluded.last_error
            """), {"pid": os.getpid(), "err": self.last_error})

    def _guard(self, tenant_id: UUID, fn, analysed: set[UUID]) -> None:  # type: ignore[no-untyped-def]
        try:
            fn(tenant_id, analysed)
        except Exception as e:  # one company's failure must not stop the others
            self.last_error = f"{type(e).__name__}: {e}"[:500]
            log.exception("worker step failed for tenant %s", tenant_id)

    def _advance(self, tenant_id: UUID, analysed: set[UUID]) -> None:
        with self.db.tenant(tenant_id) as conn:
            steps = simulation.advance(conn, tenant_id)
            if steps:
                problems.run_analysis(conn, tenant_id)
                conn.execute(text("delete from analysis_queue"))
                analysed.add(tenant_id)

    def _analyse(self, tenant_id: UUID, analysed: set[UUID]) -> None:
        with self.db.tenant(tenant_id) as conn:
            stats = problems.run_analysis(conn, tenant_id)
            analysed.add(tenant_id)
            if any(stats.values()):
                log.info("analysis for %s: %s", tenant_id, stats)


def start_in_thread(db: Database, **kwargs) -> tuple[threading.Thread, threading.Event]:  # type: ignore[no-untyped-def]
    stop = threading.Event()
    t = threading.Thread(target=Worker(db, **kwargs).run, args=(stop,), name="kairo-worker", daemon=True)
    t.start()
    return t, stop
