"""Phase 3 gate: hand-checked toy, delistings, cost sanity, look-ahead canary, rewiring, null sanity,
and an end-to-end synthetic run of the strategy with every baseline."""
import copy

import numpy as np
import pandas as pd
import pytest

from conftest import through_loaders
from podseven import load_params
from podseven import baselines as bl, synthetic as sy
from podseven.backtest import holding_returns, run_all, run_backtest
from podseven.costs import alpha, breakeven_bps, net, period_factors, sharpe, summary
from podseven.estimate import make_inputs, prepare
from podseven.graph import build_W
from podseven.signal import run_strategy

END = pd.Timestamp("2014-12-31")


# ---------------------------------------------------------------- hand-checked toy

def toy():
    """10 stocks; signals on Fridays Jan 5/12/19/26 2001; trading rows on those Fridays and the Mondays after."""
    fr = pd.to_datetime(["2001-01-05", "2001-01-12", "2001-01-19", "2001-01-26"])
    days = sorted(list(fr) + list(fr + pd.Timedelta(days=3)))
    R = {pd.Timestamp("2001-01-15"): {1: 0.10, 2: -0.10, 9: 0.20},
         pd.Timestamp("2001-01-22"): {1: 0.05, 3: -0.05, 10: 0.10},
         pd.Timestamp("2001-01-29"): {2: 0.02, 4: 0.04, 5: -0.01, 6: 0.03}}
    daily = pd.DataFrame([{"permno": s, "date": d, "prc": 10.0, "ret": R.get(d, {}).get(s, 0.0)}
                          for d in days for s in range(1, 11)])
    f = {fr[0]: {s: 11 - s for s in range(1, 11)},                                          # long 1,2 short 9,10
         fr[1]: {1: 10, 3: 9, 2: 5, 4: 6, 5: 5.5, 6: 7, 7: 8, 8: 7.5, 9: 0, 10: -1},        # long 1,3 short 9,10
         fr[2]: {2: 10, 4: 9, 5: -5, 6: -4, 1: 3, 3: 2, 7: 1, 8: 0, 9: 0.5, 10: 1.5},      # long 2,4 short 5,6
         fr[3]: {s: float(s) for s in range(1, 11)}}
    fc = pd.DataFrame([{"date": d, "permno": s, "f": v} for d, m in f.items() for s, v in m.items()])
    return fc, daily


def test_hand_checked_toy():
    p = load_params()
    per, W = run_backtest(*toy()[:1], "f", toy()[1], p, END)
    # weights: k = floor(10 * 0.2) = 2 per leg, +-0.5 each
    w0 = W[W.date == "2001-01-05"].set_index("permno").w.to_dict()
    assert w0 == {1: 0.5, 2: 0.5, 9: -0.5, 10: -0.5}
    assert list(per.exec.dt.day) == [8, 15, 22] and list(per.exit.dt.day) == [15, 22, 29]
    # gross: .5(.10) + .5(-.10) - .5(.20) - .5(0) = -0.10 ; .5(.05) + .5(-.05) - .5(0) - .5(.10) = -0.05 ;
    #        .5(.02) + .5(.04) - .5(-.01) - .5(.03) = 0.02
    np.testing.assert_allclose(per.gross, [-0.10, -0.05, 0.02], atol=1e-12)
    # turnover: week 1 from cash = 2. Week 2 drift: long 1 .55, 2 .45 (sum 1); short 9 -.6/1.1, 10 -.5/1.1.
    #   |.5-.55| + |0-.45| + |.5-0| + |-.5+.6/1.1| + |-.5+.5/1.1| = .05 + .45 + .5 + 1/22 + 1/22
    # week 3 drift: long 1 .525, 3 .475; short 9 -.5/1.05, 10 -.55/1.05; new book shares no names: 1 + 1 + 1 + 1
    np.testing.assert_allclose(per.turnover, [2.0, 1.0 + 1 / 11, 4.0], atol=1e-12)
    np.testing.assert_allclose(net(per, 10), [-0.10 - 0.002, -0.05 - 0.001 * (1 + 1 / 11), 0.02 - 0.004], atol=1e-12)
    assert list(per.n_long) == [2, 2, 2] and list(per.n_short) == [2, 2, 2]


def test_skip_day_and_signal_weights_on_toy():
    p = load_params()
    fc, daily = toy()
    per, _ = run_backtest(fc, "f", daily, p, END, lag=2)  # skip a day: lag 1 is Monday, lag 2 is the next Friday
    # Jan 26's lag-2 day does not exist in the toy calendar, so the Jan 19 period has no exit
    assert list(per.exec.dt.day) == [12, 19] and list(per.exit.dt.day) == [19, 26]
    _, W = run_backtest(fc, "f", daily, p, END, scheme="signal")
    g = W.groupby(["date", np.sign(W.w)]).w.sum()
    np.testing.assert_allclose(g.to_numpy(), np.tile([-1.0, 1.0], 3), atol=1e-12)


def test_delisting_return_inside_holding_week():
    daily = pd.DataFrame({"permno": 1, "date": pd.to_datetime(["2001-01-08", "2001-01-10", "2001-01-13"]),
                          "prc": [10.0, 10.0, np.nan], "ret": [0.0, 0.10, -0.50]})  # delisted Sat Jan 13
    pos = pd.DataFrame({"permno": [1], "exec": [pd.Timestamp("2001-01-08")], "exit": [pd.Timestamp("2001-01-15")]})
    np.testing.assert_allclose(holding_returns(daily, pos), [1.10 * 0.50 - 1])


# ---------------------------------------------------------------- synthetic end to end

@pytest.fixture(scope="module")
def small(tmp_path_factory):
    p = copy.deepcopy(load_params())
    m = sy.make_market(seed=21, n_firms=80)
    raw = through_loaders(m, tmp_path_factory.mktemp("raw"), p, END)
    inp = make_inputs(prepare(*raw, p, END), p, END)
    return p, raw, inp, run_all(inp, p, END, n_draws=2)


def test_end_to_end_strategy_and_baselines(small):
    p, _, inp, res = small
    want = {"strategy", "b1_first_order", "b2_panel", "b3_own_reversal", "b4_sector_reversal",
            "b5_correlation_graph", "strategy_skip_day", "strategy_signal_weighted"}
    assert set(res["periods"]) == want
    for k, per in res["periods"].items():
        assert len(per) > 100 and per.gross.notna().all() and (per.turnover > 0).all(), k
        s = summary(per, inp["ff"], p)
        assert np.isfinite([s["sharpe_10bps"], s["alpha"], s["alpha_t"]]).all(), k
    assert all(len(v) == 2 for v in res["nulls"].values())


def test_cost_sanity(small):
    p, _, inp, res = small
    per = res["periods"]["strategy"]
    pd.testing.assert_series_equal(net(per, 0), per.gross)
    F = period_factors(per, inp["ff"], p["backtest"]["factors"])
    c = breakeven_bps(per, F)
    lo, mid, hi = (alpha(net(per, x), F)[0] for x in (c - 0.1, c, c + 0.1))
    assert abs(mid) < 1e-12 and np.sign(lo) != np.sign(hi)


def test_look_ahead_canary(small):
    """A column holding tomorrow's return, injected into the raw data, must not change any output."""
    p, raw, _, res = small
    d = raw[0].copy()
    d["fut_ret"] = d.groupby("permno").ret.shift(-1)
    inp2 = make_inputs(prepare(d, *raw[1:], p, END), p, END)
    res2 = run_all(inp2, p, END, n_draws=2)
    for k in res["periods"]:
        a, b = res["periods"][k], res2["periods"][k]
        assert a.dtypes.equals(b.dtypes)
        assert np.array_equal(pd.util.hash_pandas_object(a).to_numpy(), pd.util.hash_pandas_object(b).to_numpy()), k
    for kind in res["nulls"]:
        for a, b in zip(res["nulls"][kind], res2["nulls"][kind]):
            assert np.array_equal(pd.util.hash_pandas_object(a).to_numpy(), pd.util.hash_pandas_object(b).to_numpy())


# ---------------------------------------------------------------- random graphs

def test_maslov_sneppen_preserves_every_degree():
    rng = np.random.default_rng(0)
    i, j = np.nonzero(np.triu(rng.random((60, 60)) < 0.1, 1))
    e = pd.DataFrame({"permno1": i + 100, "permno2": j + 100, "score": rng.uniform(0.1, 1, len(i))})
    r = bl.maslov_sneppen(e, 10, np.random.default_rng(1))
    deg = lambda x: pd.concat([x.permno1, x.permno2]).value_counts().sort_index()  # noqa: E731
    pd.testing.assert_series_equal(deg(e), deg(r))
    pairs = set(zip(np.minimum(r.permno1, r.permno2), np.maximum(r.permno1, r.permno2)))
    assert len(pairs) == len(r) and (r.permno1 != r.permno2).all()
    assert len(pairs & set(zip(e.permno1, e.permno2))) < 0.5 * len(e)  # actually rewired
    np.testing.assert_array_equal(np.sort(r.score), np.sort(e.score))


def test_erdos_renyi_matches_edge_count():
    rng = np.random.default_rng(2)
    nodes = np.arange(500, 560)
    for m in (1, 37, 600, 60 * 59 // 2):
        r = bl.erdos_renyi(nodes, m, rng.uniform(0, 1, m), rng)
        pairs = set(zip(r.permno1, r.permno2))
        assert len(r) == m and len(pairs) == m and (r.permno1 < r.permno2).all()
        assert set(r.permno1) | set(r.permno2) <= set(nodes)


# ---------------------------------------------------------------- null sanity

def null_world(seed, n=30, weeks=330):
    """Random graph, returns with no graph structure. u_k = r_{k-3} + ... + r_k; the week after
    Friday k the portfolio earns r_{k+1} (booked on the Monday)."""
    rng = np.random.default_rng(seed)
    i, j = np.nonzero(np.triu(rng.random((n, n)) < 0.2, 1))
    edges = pd.DataFrame({"permno1": i + 1, "permno2": j + 1, "score": rng.uniform(0.1, 1, len(i))})
    nodes = np.arange(1, n + 1)
    r = rng.normal(0, 0.02, (weeks + 4, n))
    u = np.array([r[k:k + 4].sum(0) for k in range(weeks)])
    fri = pd.date_range("1990-01-05", periods=weeks, freq="W-FRI")
    mon = fri + pd.Timedelta(days=3)
    daily = pd.DataFrame({"permno": np.tile(nodes, weeks), "date": np.repeat(mon, n), "prc": 10.0,
                          "ret": np.r_[np.zeros(n), r[4:weeks + 3].ravel()]})
    return nodes, edges, u, fri, daily


def strategy_sharpe(nodes, edges, u, fri, daily, p):
    W = build_W(nodes, edges)
    pos = {t: k for k, t in enumerate(fri)}

    def snap(t):
        k = pos[t]
        return nodes, W, u[k - 1], u[k], (u[k + 1] if k + 1 < len(fri) else None)

    fc = run_strategy(fri[1:], snap, p, fri[-1])[0]
    per = run_backtest(fc.rename(columns={"osc": "f"}), "f", daily, p, fri[-1])[0]
    return sharpe(net(per, p["backtest"]["main_cost_bps"]), p["backtest"]["periods_per_year"])


def test_null_sanity_no_graph_structure():
    """With no graph structure, beating the 95th pct of the rewired null should happen ~5% of the time.
    D37: over 20 seeds the count must stay <= 4, the 99% quantile of Binomial(20, 0.05)."""
    p = load_params()
    B = p["baselines"]
    hits = 0
    for seed in range(20):
        nodes, edges, u, fri, daily = null_world(seed)
        s = strategy_sharpe(nodes, edges, u, fri, daily, p)
        rng = np.random.default_rng([B["seed"], seed])
        null = [strategy_sharpe(nodes, bl.maslov_sneppen(edges, B["ms_swaps_per_edge"], rng), u, fri, daily, p)
                for _ in range(B["n_draws"])]
        hits += s > np.percentile(null, p["pass_fail"]["null_pct"])
    print(f"\nseeds beating the 95th pct of the null: {hits}/20")
    assert hits <= 4


# ---------------------------------------------------------------- D38: bands emptied by tie groups

def fragmented_world(weeks=200, seed=3):
    """8 disjoint pairs + a 14-node ring: 9 null modes and 9 modes at λ = 2 out of 30, so D17 tie groups
    empty bands 1, 2, 8 and 9 on every date."""
    rng = np.random.default_rng(seed)
    pairs = [(2 * k + 1, 2 * k + 2) for k in range(8)]
    ring = [(17 + k, 17 + (k + 1) % 14) for k in range(14)]
    e = pd.DataFrame(pairs + ring, columns=["permno1", "permno2"]).assign(score=1.0)
    nodes = np.arange(1, 31)
    u = rng.normal(0, 0.02, (weeks, 30))
    fri = pd.date_range("1990-01-05", periods=weeks, freq="W-FRI")
    return nodes, build_W(nodes, e), u, fri


def test_strategy_forecasts_when_a_band_is_empty():
    p = load_params()
    nodes, W, u, fri = fragmented_world()
    pos = {t: k for k, t in enumerate(fri)}
    snap = lambda t: (nodes, W, u[pos[t] - 1], u[pos[t]], u[pos[t] + 1] if pos[t] + 1 < len(fri) else None)  # noqa: E731
    fc, est, _ = run_strategy(fri[1:], snap, p, fri[-1])
    full = est[est.n_weeks >= p["estimate"]["min_weeks"]]
    assert set(full[full.n_rows == 0].band) == {1, 2, 8, 9}       # the world really empties those bands
    assert fc.date.nunique() == full.date.nunique() > 0           # yet every full-window date has a forecast
    assert np.isfinite(fc[["osc", "fo"]].to_numpy()).all()


def test_backtest_of_no_forecasts_is_empty():
    fc = pd.DataFrame({"date": pd.Series(dtype="datetime64[ns]"), "permno": pd.Series(dtype=object), "f": []})
    per, _ = run_backtest(fc, "f", toy()[1], load_params(), END)
    assert per.empty and list(per.columns) == ["date", "exec", "exit", "gross", "turnover", "n_long", "n_short"]


# ---------------------------------------------------------------- §2.8 evaluator

def test_no_predictability_values_of_eq5_on_overlapping_u():
    """D45: i.i.d. returns summed over 4 weeks give eq. (5) a = 1/7 and β = 2/7."""
    from podseven.passfail import a_no_pred

    e = np.random.default_rng(0).standard_normal(400_000)
    u = np.convolve(e, np.ones(4), "valid")
    du = np.diff(u)
    y, x, c = du[1:], du[:-1], u[1:-1]  # Δu_{t+1} on Δu_t and u_t
    a, neg_beta = np.linalg.lstsq(np.column_stack([x, c]), y, rcond=None)[0]
    assert abs(a - a_no_pred(4)) < 0.005 and abs(-neg_beta - 2 / 7) < 0.005

def test_pass_fail_evaluator_is_consistent(small):
    from podseven.passfail import evaluate

    p, _, inp, res = small
    v = evaluate(res, inp["ff"], p, "2009-01-01", END)
    s, e, n = v["structure"], v["economic"], v["network"]
    assert v["weeks"] > 100 and np.isfinite([s["slope"], s["slope_t"], e["sharpe"], e["alpha"]]).all()
    assert s["pass"] == (s["slope"] > 0 and s["slope_t"] >= 2.0 and (s["a_hat"] <= 1 / 7 or s["underdamped_slope"] > 0))
    assert e["pass"] == (e["sharpe"] >= 0.5 and e["alpha"] > 0)
    assert n["pass"] == all(e["sharpe"] > x for x in n["null_pct"].values())
    assert set(v["beats_simpler"]["diffs"]) == {"b1_first_order", "b2_panel", "b3_own_reversal"}
    assert v["pass"] == (s["pass"] and v["beats_simpler"]["pass"] and n["pass"] and e["pass"])
    with pytest.raises(ValueError, match="sealed"):
        evaluate(res, inp["ff"], p, "2009-01-01", "2015-06-30")  # the evaluator respects the seal
