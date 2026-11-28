import pytest

from harfiyen.stats import bootstrap_ci, paired_bootstrap_diff


def test_bootstrap_all_ones():
    assert bootstrap_ci([1] * 50) == (1.0, 1.0)


def test_bootstrap_interval_is_about_five_points_wide_for_350_prompts():
    lo, hi = bootstrap_ci([1, 0] * 175)  # n = 350, p = 0.5
    assert lo < 0.5 < hi
    assert 0.08 < hi - lo < 0.13  # yaklaşık ±5 puan


def test_bootstrap_is_deterministic():
    assert bootstrap_ci([1, 0, 1, 1, 0]) == bootstrap_ci([1, 0, 1, 1, 0])


def test_bootstrap_empty_raises():
    with pytest.raises(ValueError):
        bootstrap_ci([])


def test_paired_diff_of_identical_systems_is_zero():
    assert paired_bootstrap_diff([1, 0, 1, 0], [1, 0, 1, 0]) == (0.0, 0.0, 0.0)


def test_paired_diff_detects_a_consistent_gain():
    a = [1] * 60 + [0] * 40
    b = [1] * 30 + [0] * 70
    mean, lo, hi = paired_bootstrap_diff(a, b)
    assert mean == pytest.approx(0.30)
    assert lo > 0.0


def test_paired_diff_needs_equal_lengths():
    with pytest.raises(ValueError):
        paired_bootstrap_diff([1, 0], [1])
