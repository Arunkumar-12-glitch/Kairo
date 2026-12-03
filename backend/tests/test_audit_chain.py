"""The audit chain detects edits, removals and reordering."""
from __future__ import annotations

import uuid
from datetime import timedelta

from helpers import PASSWORD
from sqlalchemy import text

from kairo.audit import service as audit
from kairo.identity import service as identity
from kairo.shared.actor import Actor


def test_sign_up_is_audited_and_the_chain_verifies_until_tampered(db, owner_engine):
    s = identity.SignUp("Kappa", f"aud-{uuid.uuid4().hex[:8]}", "Owner", "o@kappa.example", PASSWORD)
    li, _ = identity.sign_up(db, s, identity.SessionPolicy(timedelta(hours=1), timedelta(days=1)), ip=None,
                             user_agent=None)
    with db.tenant(li.tenant_id) as conn:
        for i in range(3):
            audit.record(conn, li.tenant_id, Actor("user", li.user_id), "test.event", "thing", str(i), {"i": i})
    with db.tenant(li.tenant_id) as conn:
        verbs = [e.verb for e in reversed(audit.entries(conn))]
        assert verbs[:2] == ["tenant.created", "member.joined"] and len(verbs) == 5
        assert audit.verify(conn) is None
    with owner_engine.begin() as conn:   # an attacker with owner access edits history
        conn.execute(text("update audit_entry set payload = '{\"i\": 99}' where tenant_id = :t and seq = 4"),
                     {"t": li.tenant_id})
    with db.tenant(li.tenant_id) as conn:
        assert audit.verify(conn) == 4
