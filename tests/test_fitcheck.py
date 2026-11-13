"""§2.1 fit check, plus equivalence of the one-pass strategy engine with the rolling estimator."""
import numpy as np
import pandas as pd
import pytest

from podseven import load_params
from podseven.estimate import mode_stats, rolling_estimates
from podseven.fitcheck import fit_check
from podseven.graph import laplacian
from podseven.signal import run_strategy
from test_recovery import WEEKS, random_graph, simulate

TOL = 0.05  # D29: max relative gap |w_osc - w_fo| / w_fo per band when the truth is a = 0


def run(a, seed):
    p = load_params()
    nodes, L = random_graph()
    W = np.diag(np.diag(L)) - L  # recover D^-1/2 W D^-1/2; any positive rescaling gives the same L
    u = simulate(L, a, 0.5, seed)
    dates = pd.date_range("1980-01-04", periods=WEEKS, freq="W-FRI")
    pos = {t: i for i, t in enumerate(dates)}

    def snap(t):
        i = pos[t]
        return nodes, W, u[i - 1], u[i], (u[i + 1] if i + 1 < WEEKS else None)

    fc, est, modes = run_strategy(dates[1:], snap, p, dates[-1], collect_modes=True)
    return p, nodes, W, u, dates, fc, est, modes


@pytest.fixture(scope="module")
def osc():
    return run(0.3, seed=11)


@pytest.fixture(scope="module")
def heat():
    return run(0.0, seed=12)


def test_oscillator_fits_better_when_truth_oscillates(osc):
    fcheck = fit_check(osc[-1])
    print("\n", fcheck.round(4).to_string())
    assert (fcheck.w_osc < fcheck.w_fo).sum() >= 6  # "most" of 10 bands


def test_models_tie_when_truth_is_first_order(heat):
    fcheck = fit_check(heat[-1])
    rel = (fcheck.w_osc - fcheck.w_fo).abs() / fcheck.w_fo
    print("\n", fcheck.assign(rel=rel).round(4).to_string())
    assert (rel <= TOL).all()


def test_one_pass_engine_matches_rolling_estimator(osc):
    p, nodes, W, u, dates, fc, est, _ = osc
    _, L = laplacian(nodes, W)
    pos = {t: i for i, t in enumerate(dates)}
    stats = mode_stats(dates[1:-1], lambda t: (nodes, L, u[pos[t] - 1], u[pos[t]], u[pos[t] + 1]), p, dates[-1])
    ref = rolling_estimates(stats, p, dates[-1], dates=dates[1:])
    cols = ["a", "beta", "lam_bar", "beta_fo"]
    np.testing.assert_allclose(est[cols].to_numpy(), ref[cols].to_numpy(), rtol=1e-9, atol=1e-12)
    assert fc.date.min() == est.dropna(subset=["a"]).date.min()


def test_forecast_at_T_ignores_everything_after_T(osc):
    p, nodes, W, u, dates, fc, _, _ = osc
    T = dates[600]
    u2 = u.copy()
    u2[600 + 1:] = np.random.default_rng(0).normal(0, 50, u2[601:].shape)  # scramble u_{T+1} onward
    pos = {t: i for i, t in enumerate(dates)}

    def snap(t):
        i = pos[t]
        return nodes, W, u2[i - 1], u2[i], (u2[i + 1] if i + 1 < WEEKS else None)

    fc2, _, _ = run_strategy(dates[1:601], snap, p, T)
    pd.testing.assert_frame_equal(fc[fc.date == T].reset_index(drop=True), fc2[fc2.date == T].reset_index(drop=True))
