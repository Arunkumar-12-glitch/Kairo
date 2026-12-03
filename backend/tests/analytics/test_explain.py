from kairo.analytics.explain import template_narrative, validate_narrative

NAMES = ["Revenue", "Supplier delay", "Inbound units", "Orders"]


def ev(conf="High"):
    return {"target": {"name": "Revenue", "change_pct": -9.1, "direction": "down"},
            "root_cause": {"name": "Supplier delay", "visible": True, "share_pct": 71, "change_pct": 300.0},
            "chain": ["Supplier delay", "Revenue"], "contributions": [{"name": "Supplier delay", "share_pct": 71}],
            "unexplained_pct": 4, "confidence": conf, "n_metrics_affected": 4, "outside_scope": None, "notes": []}


def test_template_passes_its_own_validator():
    for c in ("High", "Medium", "Low"):
        e = ev(c)
        assert validate_narrative(template_narrative(e), e, NAMES) == [], c


def test_rejects_invented_number():
    assert validate_narrative("Revenue fell 12%, consistent with Supplier delay at 71%.", ev(), NAMES)


def test_rejects_metric_not_in_evidence():
    errs = validate_narrative("Revenue moved -9.1%, consistent with Orders.", ev(), NAMES)
    assert any("Orders" in e for e in errs)


def test_requires_hedging_when_not_high():
    assert validate_narrative("Supplier delay caused Revenue to move -9.1%.", ev("Medium"), NAMES)
    assert not validate_narrative("Revenue moved -9.1%, likely from Supplier delay.", ev("Medium"), NAMES)


def test_llm_failure_and_bad_output_fall_back_to_template():
    from kairo.analytics.explain import narrate

    class Boom:
        def narrate(self, e): raise RuntimeError("429")

    class Liar:
        def narrate(self, e): return "Revenue fell 50% because of Orders."

    for llm in (Boom(), Liar(), None):
        text, src = narrate(llm, ev(), NAMES)
        assert src == "template" and "Supplier delay" in text


def test_good_llm_output_is_used():
    from kairo.analytics.explain import narrate

    class Good:
        def narrate(self, e): return "Revenue moved -9.1%, consistent with Supplier delay (71%)."

    assert narrate(Good(), ev(), NAMES)[1] == "llm"
