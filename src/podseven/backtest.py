"""PDF §2.5 weekly long/short backtest, and the Phase 3 in-sample run of the strategy and all baselines.

Signals are formed at Friday's close (date t). Positions are entered at the close of the
exec_lag-th trading day after t and held to the same point after the next signal date. Holding
returns compound CRSP total daily returns, including delisting returns, over (exec, exit].
"""
import json

import numpy as np
import pandas as pd

from . import ROOT, assert_in_sample, load_params


def portfolio_weights(fc, col, scheme, q):
    """fc: date, permno, <col>. Quintile: top/bottom floor(q·N) stocks equal-weighted, $1 per leg (ties go
    to the lower PERMNO first, D32). Signal-weighted: weights proportional to the demeaned forecast, $1 per leg."""
    f = fc[["date", "permno", col]].dropna().sort_values(["date", col, "permno"], kind="mergesort")
    g = f.groupby("date")
    if scheme == "quintile":
        pos, n = g.cumcount().to_numpy(), g[col].transform("size").to_numpy()
        k = np.maximum((n * q).astype(int), 1)
        w = np.where(pos < k, -1.0 / k, np.where(pos >= n - k, 1.0 / k, 0.0))
    elif scheme == "signal":
        d = (f[col] - g[col].transform("mean")).to_numpy()
        s = pd.DataFrame({"date": f.date.to_numpy(), "pos": np.clip(d, 0, None), "neg": np.clip(-d, 0, None)})
        tot = s.groupby("date")[["pos", "neg"]].transform("sum").to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            w = np.where(d > 0, d / tot[:, 0], np.where(d < 0, d / tot[:, 1], 0.0))
    else:
        raise ValueError(scheme)
    out = pd.DataFrame({"date": f.date.to_numpy(), "permno": f.permno.to_numpy(), "w": w})
    return out[out.w != 0].reset_index(drop=True)


def schedule(signal_dates, daily, lag, end):
    """(date, exec, exit) per holding period: exec = lag-th trading day after t; exit = next period's exec."""
    end = assert_in_sample(end)
    cal = np.sort(daily.loc[daily.prc.notna() & (daily.date <= end), "date"].unique())
    t = pd.DatetimeIndex(sorted(signal_dates)).astype("datetime64[ns]")
    i = np.searchsorted(cal, t.to_numpy(), side="right") + lag - 1
    ok = i < len(cal)
    ex = pd.Series(pd.NaT, index=t)
    ex[ok] = cal[i[ok]]
    s = pd.DataFrame({"date": t, "exec": ex.astype("datetime64[ns]").to_numpy(),
                      "exit": ex.shift(-1).astype("datetime64[ns]").to_numpy()})
    return s.dropna().reset_index(drop=True)


def holding_returns(daily, positions):
    """positions: permno, exec, exit -> compounded total return over (exec, exit] (D33: missing day = 0;
    after a delisting the proceeds earn 0)."""
    d = daily[["permno", "date", "ret"]].sort_values(["permno", "date"])
    d = d.assign(lw=np.log1p(d.ret.fillna(0.0)).groupby(d.permno).cumsum())[["permno", "date", "lw"]]
    d = d.assign(date=d.date.astype("datetime64[ns]")).sort_values("date")  # pandas mixes us/ns resolutions

    def lw_at(col):
        q = positions[["permno", col]].rename(columns={col: "date"}).reset_index()
        q = q.assign(date=q.date.astype("datetime64[ns]")).sort_values("date")
        m = pd.merge_asof(q, d, on="date", by="permno", direction="backward")
        return m.set_index("index").lw.reindex(positions.index).fillna(0.0).to_numpy()

    return np.expm1(lw_at("exit") - lw_at("exec"))


def run_backtest(fc, col, daily, p, end, scheme="quintile", lag=None):
    """Weekly periods (date, exec, exit, gross, turnover, n_long, n_short) and the weights used.

    Turnover at period k = Σ|w_k - h_k|, where h_k is period k-1's book after a week of drift,
    rescaled to $1 per leg (D32). The first period trades from cash (turnover 2).
    """
    end = assert_in_sample(end)
    b = p["backtest"]
    lag = b["exec_lag_days"] if lag is None else lag
    fc = fc.assign(date=pd.to_datetime(fc.date).astype("datetime64[ns]"))
    W = portfolio_weights(fc, col, scheme, b["quantile"])
    if W.empty:  # D38: a model with no forecasts (e.g. a degenerate null draw) has no periods
        per = pd.DataFrame({c: pd.Series(dtype="datetime64[ns]") for c in ("date", "exec", "exit")})
        per[["gross", "turnover", "n_long", "n_short"]] = np.nan
        return per, W.assign(R=np.nan)
    sch = schedule(W.date.unique(), daily, lag, end)
    W = W.merge(sch, on="date")
    W["R"] = holding_returns(daily, W)
    W["k"] = W.date.map({t: i for i, t in enumerate(sch.date)})
    per = W.assign(wr=W.w * W.R).groupby("k").agg(gross=("wr", "sum"), n_long=("w", lambda x: (x > 0).sum()),
                                                  n_short=("w", lambda x: (x < 0).sum()))
    h = W.w * (1 + W.R)
    leg = np.sign(W.w)
    W["h"] = h / h.groupby([W.k, leg]).transform("sum").abs()
    drift = W[["k", "permno", "h"]].assign(k=W.k + 1)
    tr = W[["k", "permno", "w"]].merge(drift, on=["k", "permno"], how="outer").fillna(0.0)
    tr = tr[tr.k.isin(per.index)]
    per["turnover"] = (tr.w - tr.h).abs().groupby(tr.k).sum()
    per = sch.join(per, how="inner").reset_index(drop=True)
    return per[["date", "exec", "exit", "gross", "turnover", "n_long", "n_short"]], W[["date", "permno", "w", "R"]]


# ---------------------------------------------------------------- Phase 3: strategy + baselines

def run_all(inp, p, end, cache_dir=None, n_draws=None):
    """Forecasts for the strategy and every §2.7 baseline over the whole sample to `end`, then
    weekly backtests. Returns dict with forecasts, estimates, modes, periods per model, null Sharpes."""
    from . import baselines as bl
    from .estimate import make_snap
    from .signal import run_strategy

    end = assert_in_sample(end)
    b, B = p["backtest"], p["baselines"]
    n_draws = B["n_draws"] if n_draws is None else n_draws
    dates, daily = inp["dates"], inp["daily"]
    fc, est, modes = run_strategy(dates, make_snap(inp), p, end, cache_dir=cache_dir, collect_modes=True)
    panel = bl.panel_forecasts(dates, make_snap(inp), p, end)
    corr = run_strategy(dates, make_snap(inp, bl.corr_edges_fn(inp, p)), p, end)[0]
    fcs = {"strategy": fc.rename(columns={"osc": "f"})[["date", "permno", "f"]],
           "b1_first_order": fc.rename(columns={"fo": "f"})[["date", "permno", "f"]],
           "b2_panel": panel.rename(columns={"panel": "f"})[["date", "permno", "f"]],
           "b3_own_reversal": panel.rename(columns={"own": "f"})[["date", "permno", "f"]],
           "b4_sector_reversal": bl.sector_reversal(inp, dates),
           "b5_correlation_graph": corr.rename(columns={"osc": "f"})[["date", "permno", "f"]]}
    periods = {k: run_backtest(v, "f", daily, p, end)[0] for k, v in fcs.items()}
    periods["strategy_skip_day"] = run_backtest(fcs["strategy"], "f", daily, p, end, lag=b["skip_lag_days"])[0]
    periods["strategy_signal_weighted"] = run_backtest(fcs["strategy"], "f", daily, p, end, scheme="signal")[0]

    nulls = {"maslov_sneppen": [], "erdos_renyi": []}
    years = bl.year_graphs(inp)
    for d in range(n_draws):
        for kind in nulls:
            rng = np.random.default_rng([B["seed"], d, 0 if kind == "maslov_sneppen" else 1])
            g = {y: (bl.maslov_sneppen(e, B["ms_swaps_per_edge"], rng) if kind == "maslov_sneppen"
                     else bl.erdos_renyi(np.union1d(e.permno1, e.permno2), len(e), e.score.to_numpy(), rng))
                 for y, e in years.items()}
            f = run_strategy(dates, make_snap(inp, bl.year_edges_fn(inp, g)), p, end)[0]
            per = run_backtest(f.rename(columns={"osc": "f"}), "f", daily, p, end)[0]
            nulls[kind].append(per[["date", "gross", "turnover"]])
    return {"forecasts": fcs, "estimates": est, "modes": modes, "periods": periods, "nulls": nulls}


def null_sharpes(nulls, p, start, end):
    from .costs import net, sharpe

    b = p["backtest"]
    return {k: np.array([sharpe(net(x[(x.date >= start) & (x.date <= end)], b["main_cost_bps"]),
                                b["periods_per_year"]) for x in v]) for k, v in nulls.items()}


def window(periods, start, end):
    return periods[(periods.date >= pd.Timestamp(start)) & (periods.date <= pd.Timestamp(end))].reset_index(drop=True)


def preview_md(v, p):
    """§2.8 tests (passfail.evaluate output) on the in-sample window, labelled as a preview (judged out-of-sample)."""
    s, bs, n, e = v["structure"], v["beats_simpler"], v["network"], v["economic"]
    yes = lambda x: "on track" if x else "not on track"  # noqa: E731
    return ("\n## §2.8 tests on the in-sample window (PREVIEW, not the verdict)\n\n"
            f"1. Structure: β-on-λ̄ slope {s['slope']:.4f}, NW t {s['slope_t']:.2f}; â {s['a_hat']:.4f} (no-predictability value {s['a_ref']:.4f}); "
            f"underdamped-share slope on λ̄ {s['underdamped_slope']:.3f}: {yes(s['pass'])}\n"
            "2. Beats simpler models: " + "; ".join(f"{k} mean diff {m:.5f} (NW t {t:.2f})"
                                                   for k, (m, t) in bs["diffs"].items()) + f": {yes(bs['pass'])}\n"
            f"3. Network matters: net Sharpe {n['sharpe']:.3f} vs null {p['pass_fail']['null_pct']}th pct "
            + ", ".join(f"{k} {x:.3f}" for k, x in n["null_pct"].items()) + f": {yes(n['pass'])}\n"
            f"4. Economically real: net Sharpe {e['sharpe']:.3f}, alpha {e['alpha']:.5f} (NW t {e['alpha_t']:.2f}): "
            f"{yes(e['pass'])}\n\nAll four: {yes(v['pass'])}. HLZ alpha t >= 3: {v['hlz_alpha_t3']}.\n")


def main(argv=None):
    import argparse

    from .costs import summary
    from .estimate import load_processed, make_inputs
    from .fitcheck import fit_check
    from .passfail import evaluate

    ap = argparse.ArgumentParser(description="Phase 3: in-sample backtest of the strategy and all baselines")
    ap.add_argument("--synthetic", action="store_true", help="run on data/synthetic instead of real data")
    args = ap.parse_args(argv)
    p = load_params(synthetic=args.synthetic)
    end = assert_in_sample(p["sample"]["insample_end"])
    start = pd.Timestamp(p["sample"]["insample_start"])
    inp = make_inputs(load_processed(p), p, end)
    res = run_all(inp, p, end, cache_dir=ROOT / p["paths"]["processed"] / "eig")
    rows = {k: summary(window(v, start, end), inp["ff"], p) for k, v in res["periods"].items()}
    tab = pd.DataFrame(rows).T
    ns = null_sharpes(res["nulls"], p, start, end)
    fcheck = fit_check(res["modes"][(res["modes"].date >= start) & (res["modes"].date <= end)])
    v = evaluate(res, inp["ff"], p, start, end)
    proc = ROOT / p["paths"]["processed"]  # machine-readable copies of everything in the report
    tab.to_parquet(proc / "backtest_summary.parquet")
    pd.concat({k: window(x, start, end) for k, x in res["periods"].items()}, names=["model", None]
              ).reset_index(level=0).reset_index(drop=True).to_parquet(proc / "backtest_periods.parquet")
    pd.DataFrame(ns).to_parquet(proc / "null_sharpes.parquet")
    fcheck.to_parquet(proc / "fitcheck.parquet")
    (proc / "passfail_insample.json").write_text(json.dumps(v, default=str, indent=1))
    out = ROOT / p["paths"]["reports"]
    out.mkdir(parents=True, exist_ok=True)
    label = "**SYNTHETIC DATA. These numbers say nothing about real markets.**\n\n" if args.synthetic else ""
    pct = p["pass_fail"]["null_pct"]
    md = (f"# In-sample backtest, {start.date()} to {end.date()}\n\n{label}"
          f"In-sample only; nothing dated after {end.date()} was computed. Costs one-way on actual turnover.\n\n"
          f"## Strategy and baselines\n\n{tab.round(4).to_string()}\n\n"
          f"## Random-graph nulls (net {p['backtest']['main_cost_bps']} bps Sharpe, {len(ns['maslov_sneppen'])} draws each)\n\n"
          + "\n".join(f"- {k}: median {np.median(v):.3f}, {pct}th pct {np.percentile(v, pct):.3f}"
                      for k, v in ns.items() if len(v))
          + f"\n\n## Fit check (Wasserstein, §2.1)\n\n{fcheck.round(5).to_string(index=False)}\n"
          + preview_md(v, p))
    (out / "insample_backtest.md").write_text(md)
    print(("SYNTHETIC\n" if args.synthetic else "") + tab.round(4).to_string())


if __name__ == "__main__":
    main()
