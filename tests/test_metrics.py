import numpy as np
from scipy import integrate, stats

from kadalcast.metrics import LeadAccumulator, exceed_prob_np, gaussian_crps


def test_gaussian_crps_matches_numerical_integral():
    mu, sigma, y = 0.3, 0.7, 1.1
    f = lambda x: (stats.norm.cdf(x, mu, sigma) - (x >= y)) ** 2
    num = integrate.quad(f, -10, y)[0] + integrate.quad(f, y, 10)[0]
    assert abs(gaussian_crps(mu, sigma, y) - num) < 1e-6


def test_exceed_prob_matches_scipy():
    assert abs(exceed_prob_np(0.2, 0.5, 0.6) - stats.norm.sf(0.6, 0.2, 0.5)) < 1e-9


def test_accumulator_perfect_and_random_forecasts():
    rng = np.random.default_rng(0)
    mask = np.ones((6, 6), bool)
    perfect = LeadAccumulator(3, (6, 6), mask)
    rand = LeadAccumulator(3, (6, 6), mask)
    for _ in range(200):
        y = rng.normal(0, 1, (3, 6, 6))
        thr = np.full_like(y, 1.0)
        perfect.update(y, thr, y, prob=(y > thr).astype(float))
        rand.update(y, thr, rng.normal(0, 1, y.shape), prob=rng.random(y.shape))
    p = perfect.results()
    r = rand.results()
    assert np.allclose(p["rmse"], 0) and np.allclose(p["acc"], 1) and np.allclose(p["brier"], 0)
    assert np.all(p["auc"] > 0.99)
    assert np.all(np.abs(r["auc"] - 0.5) < 0.05)
    assert np.all(np.abs(r["acc"]) < 0.2)
