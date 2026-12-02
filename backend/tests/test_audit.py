import dataclasses

from kairo.core.audit import AuditLog


def make():
    log = AuditLog()
    for i in range(3):
        log.append(ts=float(i), actor_id="a", verb="v", object_type="incident", object_id=str(i), payload={"i": i})
    return log


def test_chain_intact():
    assert make().verify() is None


def test_tamper_payload_detected():
    log = make()
    log.entries[1] = dataclasses.replace(log.entries[1], payload={"i": 99})
    assert log.verify() == 2


def test_deleted_entry_detected():
    log = make()
    del log.entries[1]
    assert log.verify() is not None
