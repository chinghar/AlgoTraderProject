"""Phase 2 estimation: per-band pooled OLS of PDF eq. (5) on a rolling 3-year window, re-estimated weekly.

    Δc_{t+1} = a_j Δc_t - β_j c_t + ε      (oscillator)
    Δc_{t+1} =          - β_j c_t + ε      (first-order, a = 0)

Per date we store per-band sufficient statistics; a rolling sum over weeks then gives the pooled
OLS fit for every week without refitting from scratch.
"""
import numpy as np
import pandas as pd

from . import ROOT, assert_in_sample, load_params, week_of
from .graph import build_W, laplacian
from .spectral import assign_bands, eig, project

STAT_COLS = ["n", "lam", "xx", "xc", "cc", "xy", "cy", "yy"]  # x = Δc_t, c = c_t, y = Δc_{t+1}


def band_stats(lam, band, c, dc, dc_next, n_bands):
    vals = [np.ones_like(c), lam, dc * dc, dc * c, c * c, dc * dc_next, c * dc_next, dc_next * dc_next]
    return np.column_stack([np.bincount(band, weights=v, minlength=n_bands) for v in vals])


def mode_stats(dates, snap_fn, p, end, cache_dir=None):
    """Per (date, band) sufficient statistics.

    snap_fn(t) -> (nodes, L, u_prev, u_now, u_next) with every u on date t's node order.
    All three projections use the date-t eigenbasis (see spectral.project).
    """
    end = assert_in_sample(end)
    s, nb = p["spectral"], p["estimate"]["n_bands"]
    out = []
    for t in dates:
        t = pd.Timestamp(t)
        if t > end:
            raise ValueError(f"{t.date()} is after end {end.date()}")
        nodes, L, u_prev, u_now, u_next = snap_fn(t)
        lam, V = eig(L, nodes, key=t.strftime("%Y%m%d"), cache_dir=cache_dir)
        band = assign_bands(lam, nb, s["tie_tol"])
        c, dc, dcn = project(V, u_prev, u_now, u_next)
        st = pd.DataFrame(band_stats(lam, band, c, dc, dcn, nb), columns=STAT_COLS)
        out.append(st.assign(date=t, week=week_of(t), band=np.arange(nb)))
    return pd.concat(out, ignore_index=True)


def rolling_estimates(stats, p, end, dates=None):
    """Band estimates at each date T from rows in weeks [W(T)-window, W(T)-1] (D18).

    The row at week w uses Δc_{w+1}, so restricting to w <= W(T)-1 keeps every target known at T.
    """
    end = assert_in_sample(end)
    e = p["estimate"]
    nb, win = e["n_bands"], e["window_weeks"]
    stats = stats[stats.date <= end]
    dates = pd.DatetimeIndex(sorted(stats.date.unique()) if dates is None else dates)
    dates = dates[dates <= end]
    w0 = min(stats.week.min(), min(week_of(t) for t in dates))
    w1 = max(stats.week.max(), max(week_of(t) for t in dates))
    A = np.zeros((w1 - w0 + 1, nb, len(STAT_COLS)))
    A[stats.week.to_numpy() - w0, stats.band.to_numpy()] = stats[STAT_COLS].to_numpy()
    has = np.zeros(w1 - w0 + 1)
    has[np.unique(stats.week.to_numpy()) - w0] = 1
    cs = np.concatenate([np.zeros((1, nb, len(STAT_COLS))), np.cumsum(A, axis=0)])
    ch = np.concatenate([[0.0], np.cumsum(has)])

    rows = []
    for t in dates:
        i = week_of(t) - w0
        lo = max(i - win, 0)
        rows.append(est_frame(t, fit_bands(cs[i] - cs[lo], ch[i] - ch[lo], e["min_weeks"])))
    return pd.concat(rows, ignore_index=True)


def fit_bands(S, nweeks, min_weeks):
    """Pooled OLS per band from summed STAT_COLS (shape n_bands x 8): eq. (5) and the a = 0 model."""
    n, lam, xx, xc, cc, xy, cy, yy = np.moveaxis(np.asarray(S, float), -1, 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        det = xx * cc - xc * xc
        a = (cc * xy - xc * cy) / det
        beta = (xc * xy - xx * cy) / det
        beta_fo = -cy / cc
        lam_bar = lam / n
    if nweeks < min_weeks:
        a, beta, beta_fo = (np.full(len(n), np.nan) for _ in range(3))
    return {"a": a, "beta": beta, "lam_bar": lam_bar, "beta_fo": beta_fo, "n_rows": n, "n_weeks": nweeks}


def est_frame(t, f):
    return pd.DataFrame({"date": t, "band": np.arange(len(f["a"])), "a": f["a"], "beta": f["beta"],
                         "lam_bar": f["lam_bar"], "underdamped": underdamped(f["a"], f["beta"]),
                         "beta_fo": f["beta_fo"], "n_rows": f["n_rows"], "n_weeks": f["n_weeks"]})


def underdamped(a, beta):
    """PDF eq. (4) with b·λ_k replaced by the band's β_j (D19): a > 0 and (1 + a - β)^2 < 4a."""
    a, beta = np.asarray(a, float), np.asarray(beta, float)
    with np.errstate(invalid="ignore"):
        return (a > 0) & ((1 + a - beta) ** 2 < 4 * a)


def beta_lambda_slope(est, p, start, end):
    """Weekly cross-band OLS slope of β_j on λ̄_j; mean slope and its Newey-West t-stat (D20)."""
    import statsmodels.api as sm

    end = assert_in_sample(end)
    e = est[(est.date >= pd.Timestamp(start)) & (est.date <= end)].dropna(subset=["beta", "lam_bar"])
    slope = e.groupby("date").apply(lambda g: np.polyfit(g.lam_bar, g.beta, 1)[0], include_groups=False)
    lags = min(p["estimate"]["nw_lags"], len(slope) - 1)
    fit = sm.OLS(slope.to_numpy(), np.ones(len(slope))).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return slope, float(fit.params[0]), float(fit.tvalues[0]), lags


def _md_table(df):
    cols = [df.index.name or ""] + list(df.columns)
    fmt = lambda v: f"{v:.4f}" if isinstance(v, (float, np.floating)) else str(v)  # noqa: E731
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join([str(i)] + [fmt(v) for v in r]) + " |" for i, r in zip(df.index, df.to_numpy())]
    return "\n".join(lines)


def write_report(est, p, start, end, out_dir, notes=""):
    """reports/insample_structure.md + PNG of β_j against λ̄_j. Refuses any estimate dated after `end`."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    end = assert_in_sample(end)
    if est.date.max() > end:
        raise ValueError("estimates dated after the report end date")
    e = est[(est.date >= pd.Timestamp(start)) & (est.date <= end)].dropna(subset=["a", "beta"])
    tab = e.groupby("band").agg(mean_lambda=("lam_bar", "mean"), mean_a=("a", "mean"), mean_beta=("beta", "mean"),
                                mean_beta_first_order=("beta_fo", "mean"), underdamped_share=("underdamped", "mean"),
                                weeks=("date", "nunique"))
    slope, mean_slope, t_nw, lags = beta_lambda_slope(e, p, start, end)
    a_hat = e.a.mean()

    out_dir.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.scatter(e.lam_bar, e.beta, s=2, alpha=0.08, color="#7a8ba6", label="weekly band estimates")
    ax.plot(tab.mean_lambda, tab.mean_beta, "o-", color="#1f3b73", label="band means")
    ax.set_xlabel(r"band mean eigenvalue $\bar\lambda_j$")
    ax.set_ylabel(r"$\hat\beta_j$")
    ax.set_title(f"β_j vs λ̄_j, {pd.Timestamp(start).date()} to {e.date.max().date()}")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out_dir / "insample_beta_vs_lambda.png", dpi=150)
    plt.close(fig)

    if a_hat < 0:
        a_line = (f"**â < 0** (mean over bands and weeks: {a_hat:.4f}). With a negative a no mode can be "
                  "underdamped in this model. Per PDF §2.1 this is a result (heat-like or alternating "
                  "behaviour), not a broken pipeline.")
    else:
        a_line = (f"â > 0 (mean over bands and weeks: {a_hat:.4f}). The underdamped share by band is in the "
                  "table; the model predicts it rises with λ.")
    md = f"""# In-sample structure, {pd.Timestamp(start).date()} to {e.date.max().date()}

In-sample only. No return, signal or estimate dated after {end.date()} was computed for this report.

## Band estimates (PDF eq. 5, rolling {p['estimate']['window_weeks']}-week pooled OLS, re-estimated weekly)

{_md_table(tab)}

## β on λ̄ slope

Weekly cross-band OLS slope of β_j on λ̄_j, averaged over {len(slope)} weeks:
mean slope **{mean_slope:.4f}**, Newey–West t-stat **{t_nw:.2f}** ({lags} lags).
The PDF §2.8 structural bar (t ≥ 2.0) is judged out-of-sample; this in-sample number is diagnostic only.

## Sign of â

{a_line}

![beta vs lambda](insample_beta_vs_lambda.png)
{notes}"""
    (out_dir / "insample_structure.md").write_text(md)
    return tab, mean_slope, t_nw


# ---------------------------------------------------------------- shared data path

EMPTY_EDGES = pd.DataFrame({"permno1": [], "permno2": [], "score": []})
PROCESSED = {"daily": "daily_total", "weekly": "weekly", "uni": "universe", "edges": "edges",
             "diag": "universe_diag", "ff": "factors_daily"}


def prepare(daily_raw, delist, ccm, tnic, ff, p, end):
    """Raw loader outputs -> the processed tables data.main saves (same functions, in memory)."""
    from . import data
    from .universe import build_universes

    end = assert_in_sample(end)
    daily = data.apply_delisting(daily_raw, delist, p)
    weekly = data.build_weekly(daily, p, end)
    uni, edges, diag = build_universes(weekly, ccm, tnic, p, p["sample"]["rows_start"], end)
    return {"daily": daily.loc[daily.date <= end, ["permno", "date", "prc", "ret"]].reset_index(drop=True),
            "weekly": weekly, "uni": uni, "edges": edges, "diag": diag, "ff": ff[ff.index <= end]}


def load_processed(p):
    proc = ROOT / p["paths"]["processed"]
    return {k: pd.read_parquet(proc / f"{v}.parquet") for k, v in PROCESSED.items()}


def make_inputs(proc, p, end):
    """Processed tables + residual u triplets + per-date lookups. Signal dates are those with a u row."""
    from . import data

    end = assert_in_sample(end)
    ri = data.residual_inputs(proc["weekly"], data.weekly_factors(proc["ff"], end), p)
    trip = data.residual_u(ri, proc["uni"].permno.unique(), p, end).set_index(["wdate", "permno"])
    inp = dict(proc, ri=ri, trip=trip)
    inp["nodes"] = {t: g.permno.to_numpy() for t, g in proc["uni"].groupby("date")}
    inp["edges_by_date"] = {t: g for t, g in proc["edges"].groupby("date")}
    tdates = set(trip.index.get_level_values(0))
    inp["dates"] = [t for t in sorted(inp["nodes"]) if t in tdates]
    return inp


def make_snap(inp, edges_fn=None, log=None):
    """snap(t) -> (nodes, W, u_prev, u_now, u_next) on the TNIC graph, or on edges_fn(t, nodes) for baselines."""
    def snap(t):
        x = inp["trip"].loc[t].reindex(inp["nodes"][t])
        ok = x.u_prev.notna() & x.u_now.notna()  # D27: nodes without a residual u at t leave the graph
        nodes = x.index[ok].to_numpy()
        x = x.loc[nodes]
        miss = x.u_next.isna()
        e = inp["edges_by_date"].get(t, EMPTY_EDGES) if edges_fn is None else edges_fn(t, nodes)
        if log is not None:
            log.append({"date": t, "n_nodes": len(nodes), "dropped_no_u": int((~ok).sum()),
                        "filled_next": int(miss.sum())})
        u_next = x.u_next.where(~miss, x.u_now)  # D15
        return nodes, build_W(nodes, e), x.u_prev.to_numpy(), x.u_now.to_numpy(), u_next.to_numpy()
    return snap


# ---------------------------------------------------------------- Phase 2 entry point

def main(argv=None):
    import argparse

    ap = argparse.ArgumentParser(description="Phase 2: in-sample structure report")
    ap.add_argument("--synthetic", action="store_true", help="run on data/synthetic instead of real data")
    args = ap.parse_args(argv)
    p = load_params(synthetic=args.synthetic)
    end = assert_in_sample(p["sample"]["insample_end"])
    proc = ROOT / p["paths"]["processed"]
    inp = make_inputs(load_processed(p), p, end)
    log = []
    snap = make_snap(inp, log=log)

    def snap_L(t):
        nodes, W, *u = snap(t)
        kept, L = laplacian(nodes, W)
        keep = np.isin(nodes, kept)
        return (kept, L, *(x[keep] for x in u))

    stats = mode_stats(inp["dates"], snap_L, p, end, cache_dir=proc / "eig")
    stats.to_parquet(proc / "mode_stats.parquet")
    est = rolling_estimates(stats, p, end, dates=sorted(inp["nodes"]))
    est.to_parquet(proc / "band_estimates.parquet")
    lg = pd.DataFrame(log)
    lg.to_parquet(proc / "snapshot_log.parquet")
    notes = (f"\n## Data notes\n\n{'**SYNTHETIC DATA.** ' if args.synthetic else ''}"
             f"Graph nodes per week: min {lg.n_nodes.min()}, median {lg.n_nodes.median():.0f}, "
             f"max {lg.n_nodes.max()}. Nodes dropped for missing u: {lg.dropped_no_u.sum()} node-weeks. "
             f"u_(t+1) filled with u_t (D15): {lg.filled_next.sum()} node-weeks.\n")
    tab, slope, t_nw = write_report(est, p, p["sample"]["insample_start"], end, ROOT / p["paths"]["reports"], notes)
    print(("SYNTHETIC\n" if args.synthetic else "") + tab.to_string(), f"\nslope {slope:.4f}  NW t {t_nw:.2f}")


if __name__ == "__main__":
    main()
