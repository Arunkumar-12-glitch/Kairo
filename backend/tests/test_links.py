"""The cause-and-effect map: suggestions from data, confirmed by the departments that own each end."""
import numpy as np
import pytest

from kairo.adapters.duckdb_store import DuckDBStore
from kairo.application.platform import NotFound, PermissionDenied, Platform, Principal
from kairo.application.template import TEMPLATES_DIR, load_template
from kairo.core.types import EdgeStatus
from kairo.core.validation import granger_p


@pytest.fixture(scope="module")
def saas_platform():
    sc = load_template(TEMPLATES_DIR / "saas.yaml")
    pl = Platform(sc, DuckDBStore(), sc.make_source())
    pl.bootstrap()
    return pl


def as_user(pl, uid, acting=None):
    return Principal(pl.user(uid), pl.user(acting) if acting else None)


def the_suggestion(pl):
    proposed = [e for e in pl.graph.edges if e.status == EdgeStatus.PROPOSED]
    assert [(e.src, e.dst) for e in proposed] == [("docs_visits", "trials")]
    return proposed[0]


def test_undeclared_link_is_suggested_and_declared_links_are_supported(saas_platform):
    pl = saas_platform
    e = the_suggestion(pl)
    assert e.provenance.value == "data_suggested" and 1 <= e.lag_min <= 1 <= e.lag_max
    declared = [x for x in pl.graph.edges if x.status == EdgeStatus.APPROVED]
    assert declared and all(x.validation.value == "supported" for x in declared)


def test_supply_chain_has_no_spurious_suggestions(platform):
    # orders drive both revenue and support tickets; conditioning on orders stops revenue -> tickets
    assert [e for e in platform.graph.edges if e.status == EdgeStatus.PROPOSED] == []


def test_conditioning_removes_a_shared_cause():
    rng = np.random.default_rng(1)
    a = np.cumsum(rng.normal(size=600))
    b = np.r_[0, a[:-1]] + rng.normal(scale=0.3, size=600)        # a -> b, lag 1
    c = np.r_[0, 0, 0, a[:-3]] + rng.normal(scale=0.3, size=600)  # a -> c, lag 3
    assert granger_p(b, c, 4) < 1e-100               # b "predicts" c only because a drives both
    assert granger_p(b, c, 4, controls=[a]) > 0.01   # given a, b adds nothing
    assert granger_p(a, c, 4, controls=[b]) < 1e-20  # while the real cause stays significant
    # and end to end, the greedy search does not suggest b -> c once a -> b and a -> c are known
    from kairo.core.graph import Edge, Metric, MetricGraph
    from kairo.core.validation import discover
    g = MetricGraph()
    for m in "abc":
        g.add_metric(Metric(m, m, "u"))
    g.add_edge(Edge("a", "b", 1, 1))
    g.add_edge(Edge("a", "c", 3, 3))
    assert discover(g, {"a": a, "b": b, "c": c}) == []


def test_each_department_confirms_its_own_side():
    sc = load_template(TEMPLATES_DIR / "saas.yaml")
    pl = Platform(sc, DuckDBStore(), sc.make_source())
    pl.bootstrap()
    e = the_suggestion(pl)

    # Product sees its own end and only the department of the other end
    prod = pl.links_view(as_user(pl, "prod_mgr"))["links"]
    view = next(x for x in prod if x["id"] == e.id)
    assert view["from"]["name"] == "Docs visits" and view["to"] == {
        "id": None, "name": "A metric in Marketing", "visible": False, "org_node": "marketing", "org_name": "Marketing"}
    assert view["can_confirm"] and [s["yours"] for s in view["sides"]] == [True, False]

    # unrelated departments do not even learn the link exists; view-as sessions cannot decide
    assert all(x["id"] != e.id for x in pl.links_view(as_user(pl, "eng_mgr"))["links"])
    with pytest.raises(NotFound):
        pl.confirm_link(as_user(pl, "eng_mgr"), e.id)
    with pytest.raises(PermissionDenied):
        pl.confirm_link(as_user(pl, "ceo", acting="prod_mgr"), e.id)

    out = pl.confirm_link(as_user(pl, "prod_mgr"), e.id)
    assert out["status"] == "proposed" and out["sides"][0]["confirmed_by"].startswith("Noah")
    assert e.status == EdgeStatus.PROPOSED

    out = pl.confirm_link(as_user(pl, "mkt_mgr"), e.id)
    assert out["status"] == "approved" and e.status == EdgeStatus.APPROVED
    verbs = [x.verb for x in pl.audit.entries]
    assert verbs.count("link.confirmed") == 2 and "link.approved" in verbs
    with pytest.raises(PermissionDenied):
        pl.confirm_link(as_user(pl, "mkt_mgr"), e.id)  # already decided


def test_a_person_owning_both_ends_confirms_at_once_and_rejection_sticks():
    sc = load_template(TEMPLATES_DIR / "saas.yaml")
    pl = Platform(sc, DuckDBStore(), sc.make_source())
    pl.bootstrap()
    e = the_suggestion(pl)
    out = pl.confirm_link(as_user(pl, "ceo"), e.id)
    assert out["status"] == "approved" and len(e.confirmations) == 2

    pl2 = Platform(sc := load_template(TEMPLATES_DIR / "saas.yaml"), DuckDBStore(), sc.make_source())
    pl2.bootstrap()
    e2 = the_suggestion(pl2)
    pl2.reject_link(as_user(pl2, "mkt_mgr"), e2.id)
    assert e2.status == EdgeStatus.REJECTED
    pl2.recheck_links(as_user(pl2, "ceo"))
    assert [x for x in pl2.graph.edges if x.status == EdgeStatus.PROPOSED] == []  # never re-suggested
    with pytest.raises(PermissionDenied):
        pl2.recheck_links(as_user(pl2, "cs_agent"))


def test_decisions_and_audit_survive_a_restart(tmp_path):
    db = str(tmp_path / "saas.duckdb")
    sc = load_template(TEMPLATES_DIR / "saas.yaml")
    pl = Platform(sc, DuckDBStore(db), sc.make_source())
    pl.bootstrap()
    e = the_suggestion(pl)
    pl.confirm_link(as_user(pl, "ceo"), e.id)
    pl.advance(5)
    tick, n_audit = pl.tick, len(pl.audit.entries)
    pl.store.close()

    sc2 = load_template(TEMPLATES_DIR / "saas.yaml")
    pl2 = Platform(sc2, DuckDBStore(db), sc2.make_source())
    pl2.bootstrap()
    assert pl2.tick == tick                                         # resumed, not reloaded
    assert pl2.graph.edge("docs_visits", "trials").status == EdgeStatus.APPROVED
    assert len(pl2.audit.entries) == n_audit + 1 and pl2.audit.verify() is None
    assert pl2.audit.entries[-1].verb == "platform.resumed"


def test_tampered_audit_refuses_to_start(tmp_path):
    db = str(tmp_path / "a.duckdb")
    sc = load_template()
    pl = Platform(sc, DuckDBStore(db), sc.make_source())
    pl.bootstrap()
    pl.store._con.execute("UPDATE audit SET actor_id = 'mallory' WHERE id = 1")
    pl.store.close()
    sc2 = load_template()
    with pytest.raises(RuntimeError, match="corrupted"):
        Platform(sc2, DuckDBStore(db), sc2.make_source()).bootstrap()
