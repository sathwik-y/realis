from vic.verify.calibration import apply_isotonic, fit_isotonic, reliability_curve


def test_isotonic_is_monotonic():
    model = fit_isotonic([(0.1, 0), (0.2, 1), (0.3, 0), (0.4, 1), (0.9, 1)])
    ys = [y for _, y in model]
    assert ys == sorted(ys)  # non-decreasing


def test_pools_adjacent_violators():
    model = fit_isotonic([(0.2, 1), (0.3, 0)])  # decreasing → pooled to the mean
    assert len(model) == 1
    assert abs(model[0][1] - 0.5) < 1e-9


def test_apply_identity_when_uncalibrated():
    assert apply_isotonic([], 0.7) == 0.7


def test_apply_step_lookup():
    model = fit_isotonic([(0.1, 0.0), (0.5, 0.5), (0.9, 1.0)])
    assert apply_isotonic(model, 0.05) == 0.0
    assert apply_isotonic(model, 0.5) == 0.5
    assert apply_isotonic(model, 1.0) == 1.0


def test_apply_is_clamped():
    assert 0.0 <= apply_isotonic([(0.5, 2.0)], 0.4) <= 1.0


def test_reliability_curve_counts_all():
    samples = [(0.05, 0), (0.15, 0), (0.85, 1), (0.95, 1)]
    curve = reliability_curve(samples, bins=10)
    assert sum(c["count"] for c in curve) == 4
    assert all(0 <= c["actual_mean"] <= 1 for c in curve)
