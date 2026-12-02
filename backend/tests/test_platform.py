import pytest

from conftest import as_user
from kairo.application.platform import NotFound, PermissionDenied


def test_no_incident_on_quiet_data(platform):
    platform.advance(40)
    assert platform.incidents == {}


def test_cascade_becomes_one_incident_with_correct_root(run_supplier_delay):
    pl = run_supplier_delay
    assert len(pl.incidents) == 1
    inc = next(iter(pl.incidents.values()))
    assert {"supplier_delay", "inbound_units", "stock_level"} <= inc.metric_ids
    ex = inc.explanation
    assert ex.root_metric_id == "supplier_delay"
    assert ex.chain[0] == "supplier_delay" and ex.chain[-1] == ex.target_id
    assert ex.confidence.value == "High"
    assert "energy_cost" not in inc.metric_ids  # unrelated decoy stays out


def test_decoy_pass_through_gets_no_credit(run_supplier_delay):
    ex = next(iter(run_supplier_delay.incidents.values())).explanation
    shares = {c.metric_id: c.share for c in ex.causes}
    assert shares["supplier_delay"] > 0.8
    assert shares.get("inbound_units", 0) < 0.1 and shares.get("stock_level", 0) < 0.1


@pytest.mark.parametrize("scen,root", [("line_jam", "line_speed"), ("marketing_cut", "marketing_spend")])
def test_other_scenarios_find_their_root(platform, scen, root):
    platform.advance(3)
    platform.inject(scen)
    platform.advance(16)
    assert len(platform.incidents) == 1
    assert next(iter(platform.incidents.values())).explanation.root_metric_id == root


def test_hierarchy_aware_view_for_sales_manager(run_supplier_delay):
    pl = run_supplier_delay
    pl.advance(10)  # let the cascade reach Sales
    v = pl.list_incidents(as_user(pl, "sales_mgr"))
    assert len(v) == 1
    ev = v[0]["evidence"]
    assert ev["outside_scope"]["unit"] == "Procurement"
    assert v[0]["action"] is None
    blob = str(v[0])
    for hidden in ("Supplier delay", "Inbound units", "Stock level", "supplier_delay"):
        assert hidden not in blob, hidden


def test_ceo_sees_full_chain_and_action(run_supplier_delay):
    pl = run_supplier_delay
    v = pl.list_incidents(as_user(pl, "ceo"))[0]
    assert "Supplier delay" in v["narrative"] and v["action"]["playbook"] == "supplier-delay"


def test_unrelated_manager_cannot_see_or_guess_incident(run_supplier_delay):
    pl = run_supplier_delay
    pl.advance(0)
    from kairo.core.access import Grant, Role, User
    from kairo.core.types import Capability
    from kairo.application.platform import Principal
    ghost = User("g", "G", (Grant(Role("r", frozenset({Capability.VIEW})), "production"),))
    p = Principal(ghost)
    assert pl.list_incidents(p) == []
    with pytest.raises(NotFound):
        pl.get_incident(p, "INC-0001")


def test_approve_requires_scope_and_not_view_as(run_supplier_delay):
    pl = run_supplier_delay
    pl.advance(10)
    with pytest.raises(PermissionDenied):
        pl.approve_action(as_user(pl, "sales_mgr"), "INC-0001")
    ceo = as_user(pl, "ceo")
    with pytest.raises(PermissionDenied):
        pl.approve_action(pl.start_view_as(ceo, "proc_mgr"), "INC-0001")
    out = pl.approve_action(as_user(pl, "proc_mgr"), "INC-0001", "switching supplier")
    assert out["status"] == "actioned"


def test_view_as_is_admin_only_and_audited(run_supplier_delay):
    pl = run_supplier_delay
    with pytest.raises(PermissionDenied):
        pl.start_view_as(as_user(pl, "proc_mgr"), "ceo")
    pl.start_view_as(as_user(pl, "ceo"), "sales_mgr")
    assert any(e.verb == "view_as.start" and e.acting_as_id == "sales_mgr" for e in pl.audit.entries)
    assert pl.audit.verify() is None


def test_escalation_moves_up_the_tree(platform):
    pl = platform
    pl.advance(3)
    pl.inject("supplier_delay")
    pl.advance(20)  # sla_ticks=6 in test settings
    inc = next(iter(pl.incidents.values()))
    assert inc.escalations and inc.owner.user_id == "ceo"
    assert any(e.verb == "incident.escalated" for e in pl.audit.entries)


def test_auto_resolves_when_fault_ends(platform):
    from kairo.adapters.simulator import Fault
    pl = platform
    pl.advance(3)
    f = pl.inject("supplier_delay")
    pl.source.faults.clear(); pl.source._cache = None
    pl.source.inject(Fault(f.node, f.shift_sigma, f.at_tick, until_tick=f.at_tick + 12))
    pl.advance(60)
    assert all(i.status.value == "resolved" for i in pl.incidents.values())


def test_sse_event_filter_never_leaks_out_of_scope(run_supplier_delay):
    pl = run_supplier_delay
    sales = pl.user("sales_mgr")
    for ev in pl.bus.replay(0):
        payload = pl.event_for(sales, ev)
        if payload is None:
            continue
        text = str(payload)
        assert "supplier_delay" not in text and "inbound_units" not in text and "Supplier delay" not in text
    snap = pl.snapshot(sales)
    assert set(snap["values"]) <= {"marketing_spend", "web_traffic", "orders", "revenue", "support_tickets"}


def test_declared_edges_validate_against_data(platform):
    assert all(e.validation.value == "supported" for e in platform.graph.edges)
