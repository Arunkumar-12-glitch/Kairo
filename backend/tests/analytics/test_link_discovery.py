"""Link discovery: conditional Granger tests do not mistake a shared cause for a link."""
import numpy as np

from kairo.analytics.validation import granger_p


def test_conditioning_removes_a_shared_cause():
    rng = np.random.default_rng(1)
    a = np.cumsum(rng.normal(size=600))
    b = np.r_[0, a[:-1]] + rng.normal(scale=0.3, size=600)        # a -> b, lag 1
    c = np.r_[0, 0, 0, a[:-3]] + rng.normal(scale=0.3, size=600)  # a -> c, lag 3
    assert granger_p(b, c, 4) < 1e-100               # b "predicts" c only because a drives both
    assert granger_p(b, c, 4, controls=[a]) > 0.01   # given a, b adds nothing
    assert granger_p(a, c, 4, controls=[b]) < 1e-20  # while the real cause stays significant
    # and end to end, the greedy search does not suggest b -> c once a -> b and a -> c are known
    from kairo.analytics.graph import Edge, Metric, MetricGraph
    from kairo.analytics.validation import discover
    g = MetricGraph()
    for m in "abc":
        g.add_metric(Metric(m, m, "u"))
    g.add_edge(Edge("a", "b", 1, 1))
    g.add_edge(Edge("a", "c", 3, 3))
    assert discover(g, {"a": a, "b": b, "c": c}) == []


