import numpy as np
import pytest

from policymirror import stats


def test_wilson_known_value():
    lo, hi = stats.wilson(81, 263)  # Newcombe (1998) example: 0.2553 to 0.3662
    assert lo == pytest.approx(0.2553, abs=1e-4) and hi == pytest.approx(0.3662, abs=1e-4)


def test_newcombe_known_value():
    lo, hi = stats.newcombe(56, 70, 48, 80)  # Newcombe (1998) method 10: 0.0524 to 0.3339
    assert lo == pytest.approx(0.0524, abs=1e-4) and hi == pytest.approx(0.3339, abs=1e-4)


def test_kappa_matches_hand_count():
    y = np.array([1, 1, 0, 0, 0, 0, 1, 0, 0, 0])
    p = np.array([1, 0, 0, 0, 0, 1, 1, 0, 0, 0])
    ag, k = stats.agreement_kappa(stats.confusion(y, p))
    pe = 0.3 * 0.3 + 0.7 * 0.7
    assert ag == pytest.approx(0.8) and k == pytest.approx((0.8 - pe) / (1 - pe))


def test_kappa_zero_for_constant_rules():
    y = np.array([1, 0, 0, 0])
    _, k = stats.agreement_kappa(stats.confusion(y, np.zeros(4, int)))
    assert k == pytest.approx(0.0)


def test_cluster_bootstrap_is_seeded_and_brackets_the_estimate():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 2000)
    p = np.where(rng.random(2000) < 0.9, y, 1 - y)
    g = rng.integers(0, 50, 2000)
    a1, k1 = stats.cluster_bootstrap(y, p, g, 500, 7)
    a2, k2 = stats.cluster_bootstrap(y, p, g, 500, 7)
    assert a1 == a2 and k1 == k2
    ag, k = stats.agreement_kappa(stats.confusion(y, p))
    assert a1[0] < ag < a1[1] and k1[0] < k < k1[1]
