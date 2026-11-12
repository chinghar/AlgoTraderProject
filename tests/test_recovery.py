"""Synthetic recovery gate. Simulate PDF eq. (4) on a random 200-node graph, run the real pipeline
(graph -> Laplacian -> eigh -> bands -> same-basis projections -> rolling pooled OLS), and recover
the truth. If this fails, the estimator is wrong."""
import numpy as np
import pandas as pd
import pytest

from podseven import load_params
from podseven.estimate import mode_stats, rolling_estimates, underdamped, write_report
from podseven.graph import build_W, laplacian

N, P_EDGE, WEEKS, BURN = 200, 0.1, 1200, 200


def random_graph(seed=7):
    rng = np.random.default_rng(seed)
    i, j = np.nonzero(np.triu(rng.random((N, N)) < P_EDGE, 1))
    edges = pd.DataFrame({"permno1": i, "permno2": j, "score": rng.uniform(0.1, 1.0, len(i))})
    nodes, L = laplacian(np.arange(N), build_W(np.arange(N), edges))
    assert len(nodes) == N and (np.linalg.eigvalsh(L) < 1e-8).sum() == 1  # connected
    return nodes, L


def simulate(L, a, b, seed):
    """Δc_{k,t+1} = a Δc_{k,t} - b λ_k c_{k,t} + ε, ε ~ N(0,1) per live mode; u_t = V c_t."""
    rng = np.random.default_rng(seed)
    lam, V = np.linalg.eigh(L)
    live = lam >= 1e-8
    c = np.zeros((WEEKS + BURN, N))
    for t in range(1, WEEKS + BURN - 1):
        c[t + 1] = c[t] + a * (c[t] - c[t - 1]) - b * lam * c[t] + live * rng.standard_normal(N)
    return (c @ V.T)[BURN:]


def run_pipeline(a, b, seed):
    p = load_params()
    nodes, L = random_graph()
    u = simulate(L, a, b, seed)
    dates = pd.date_range("1980-01-04", periods=WEEKS, freq="W-FRI")  # well before the sealed period
    pos = {t: i for i, t in enumerate(dates)}

    def snap(t):
        i = pos[t]
        return nodes, L, u[i - 1], u[i], u[i + 1]

    stats = mode_stats(dates[1:-1], snap, p, end=dates[-1])
    return rolling_estimates(stats, p, end=dates[-1], dates=dates).dropna(subset=["a", "beta"])


@pytest.fixture(scope="module")
def osc():
    return run_pipeline(0.3, 0.5, seed=1)


@pytest.fixture(scope="module")
def heat():
    return run_pipeline(0.0, 0.5, seed=2)


def test_recovers_a_and_b(osc):
    by = osc.assign(ratio=osc.beta / osc.lam_bar).groupby("band")[["a", "ratio", "lam_bar"]].mean()
    print("\n", by.round(4).to_string())
    assert len(by) == 10 and osc.date.nunique() > 1000
    assert (abs(by.a - 0.3) <= 0.10 * 0.3).all()
    assert (abs(by.ratio - 0.5) <= 0.10 * 0.5).all()


def test_report_writes_table_slope_and_png(osc, tmp_path):
    tab, slope, t_nw = write_report(osc, load_params(), osc.date.min(), osc.date.max(), tmp_path)
    md = (tmp_path / "insample_structure.md").read_text()
    assert (tmp_path / "insample_beta_vs_lambda.png").stat().st_size > 0
    assert len(tab) == 10 and "Newey–West" in md and "â > 0" in md
    assert abs(slope - 0.5) < 0.05 and t_nw > 2  # true slope of β_j on λ̄_j is b = 0.5


def test_first_order_truth_has_no_underdamped_band(heat):
    by = heat.groupby("band")[["a", "beta", "lam_bar"]].mean()
    by["weekly_flag_share"] = heat.groupby("band").underdamped.mean()
    print("\n", by.round(4).to_string())
    assert not underdamped(by.a, by.beta).any()  # D21: classification on time-averaged band estimates
