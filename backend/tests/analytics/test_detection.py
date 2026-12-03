import numpy as np

from kairo.analytics.detection import DetectionParams, detect


def series(seed=1, n=300):
    rng = np.random.default_rng(seed)
    t = np.arange(n)
    return 100 + 10 * np.sin(2 * np.pi * t / 24) + rng.normal(0, 1.5, n)


def test_clean_seasonal_series_has_no_anomalies():
    for seed in range(10):
        _, an = detect("m", series(seed), DetectionParams())
        assert an == [], seed


def test_sustained_shift_detected_with_correct_onset_and_kind():
    y = series(); y[200:] += 15
    _, an = detect("m", y, DetectionParams())
    assert len(an) == 1 and 200 <= an[0].onset <= 201
    assert an[0].direction == 1 and an[0].kind == "level_shift"


def test_short_burst_is_a_spike():
    y = series(); y[200:205] += 15
    _, an = detect("m", y, DetectionParams())
    assert len(an) == 1 and an[0].kind == "spike"


def test_single_outlier_is_debounced():
    y = series(); y[200] += 40
    _, an = detect("m", y, DetectionParams())
    assert an == []


def test_business_gate_suppresses_tiny_relative_moves():
    y = 10_000 + np.random.default_rng(2).normal(0, 1, 300); y[200:] += 20  # 0.2%
    _, an = detect("m", y, DetectionParams(min_delta_pct=5.0))
    assert an == []
