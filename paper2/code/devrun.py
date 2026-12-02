"""Paper 2 development evaluation, 1997-2014 only. The registry is paper2/candidates.md (variants V1-V7).

Usage (from the repo root):
    PYTHONPATH=src .venv/bin/python paper2/code/devrun.py monthly   # V2-V7
    PYTHONPATH=src .venv/bin/python paper2/code/devrun.py v1        # V1 (paper 1 band model, k = 1)

Every invocation appends a line to paper2/attempt_log.md, including crashes. Nothing here can read past
2014-12-31: all inputs are the in-sample processed/raw caches, and every end date passes through
podseven.assert_in_sample. This file lives outside src/podseven so paper 1's freeze hashes are untouched.
"""
import copy
import datetime as dt
import hashlib
import json
import subprocess
import sys
import time
import traceback

import numpy as np
import pandas as pd
import scipy.sparse as sp
import statsmodels.api as sm

from podseven import ROOT, assert_in_sample, costs, data, load_params
from podseven.backtest import holding_returns, portfolio_weights, run_backtest, schedule
from podseven.graph import tnic_year_in_force

END = assert_in_sample("2014-12-31")
P2 = ROOT / "paper2"
WORK = P2 / "work"
LOG = P2 / "attempt_log.md"
N_DRAWS, SEED = 100, 20261202
FIRST_SIGNAL = pd.Period("1997-12", "M")
U500_RANKS, UMID_RANKS = (1, 500), (501, 2000)
MAIN_BPS = {"U500": 10, "UMID": 25}
VARIANTS = {"V2": "U500", "V3": "U500", "V5": "U500", "V6": "U500", "V4": "UMID"}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]


def log(part, status, note):
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True,
                          text=True).stdout.strip()
    line = (f"| {dt.datetime.now():%Y-%m-%d %H:%M} | `devrun.py {part}` | {status} | HEAD {head}, "
            f"devrun {sha(__file__)}, candidates {sha(P2 / 'candidates.md')} | {note} |\n")
    with open(LOG, "a") as f:
        f.write(line)


# ---------------------------------------------------------------- monthly panel (V2-V7)

def monthly_panel(daily, weekly):
    """Wide monthly returns, month-end |PRC|, market cap and 3-digit SIC, plus each month's last trading day."""
    d = daily[daily.date <= END]
    m = d.date.dt.to_period("M")
    g = pd.DataFrame({"permno": d.permno.to_numpy(), "m": m.to_numpy(), "lr": np.log1p(d.ret.to_numpy()),
                      "miss": d.ret.isna().to_numpy(), "prc": d.prc.abs().to_numpy()})
    a = g.groupby(["permno", "m"]).agg(lr=("lr", "sum"), miss=("miss", "sum"), prc=("prc", "last"))
    a["ret"] = np.expm1(a.lr).where(a.miss == 0)  # missing if any trading day in the month is missing
    R = a.ret.unstack("m")
    PRC = a.prc.unstack("m").reindex(columns=R.columns)
    cal = d.groupby(m).date.max()
    w = weekly[weekly.wdate <= END].assign(m=weekly.wdate.dt.to_period("M")).sort_values("wdate")
    last = w.groupby(["permno", "m"])[["mcap", "siccd"]].last()
    MCAP = last.mcap.unstack("m").reindex(index=R.index, columns=R.columns)
    SIC3 = (last.siccd // 10).unstack("m").reindex(index=R.index, columns=R.columns)
    R12 = np.expm1(np.log1p(R).T.rolling(12, min_periods=12).sum().T)  # months t-11..t, all 12 required
    return R, R12, PRC, MCAP, SIC3, cal


def tnic_pairs_by_year(tnic):
    t = tnic[tnic.gvkey1 != tnic.gvkey2]  # self-pairs carry a missing score (D10)
    return {y: (g.gvkey1.to_numpy(), g.gvkey2.to_numpy()) for y, g in t.groupby("year")}


def adjacency(pool, g1, g2, links):
    """Binary symmetric TNIC adjacency on `pool` (PERMNOs); gvkeys mapped by the CCM links valid at t (D8)."""
    p1 = pd.Series(g1).map(links).to_numpy()
    p2 = pd.Series(g2).map(links).to_numpy()
    idx = pd.Index(pool)
    i, j = idx.get_indexer(p1), idx.get_indexer(p2)
    ok = (i >= 0) & (j >= 0) & (i != j)
    n = len(pool)
    A = sp.coo_matrix((np.ones(ok.sum()), (i[ok], j[ok])), shape=(n, n)).tocsr()
    return ((A + A.T) > 0).astype(float).tocsr()


def row_norm(A):
    deg = np.asarray(A.sum(1)).ravel()
    inv = np.divide(1.0, deg, out=np.zeros_like(deg), where=deg > 0)
    return (sp.diags(inv) @ A).tocsr(), deg


def ranks(mcap, permno):
    o = np.lexsort((permno, -mcap))  # larger cap first; ties go to the lower PERMNO
    r = np.empty(len(o), int)
    r[o] = np.arange(1, len(o) + 1)
    return r


def build_signals(R, R12, PRC, MCAP, SIC3, cal, ccm, tnic, p):
    yrs = tnic_pairs_by_year(tnic)
    months = [m for m in R.columns if FIRST_SIGNAL <= m and cal[m] <= END]
    real, null, gse, diag = [], {v: [] for v in VARIANTS}, [], []
    rngs = [np.random.default_rng([SEED, d]) for d in range(N_DRAWS)]
    for m in months:
        T = cal[m]
        r12, r1, prc = R12[m], R[m], PRC[m]
        pool_mask = (prc >= 1) & r12.notna()
        pool = r12.index[pool_mask].to_numpy()
        x12, x1 = r12[pool_mask].to_numpy(), r1[pool_mask].to_numpy()  # x1 is never NaN: 12 returns required
        sic = SIC3[m].reindex(pool).to_numpy()
        y = tnic_year_in_force(T, p)
        if y not in yrs:
            diag.append({"month": str(m), "skip": f"no TNIC year {y}"})
            continue
        A = adjacency(pool, *yrs[y], data.links_on(ccm, T, p))
        An, deg = row_norm(A)
        Ac = A.tocoo()
        same = (sic[Ac.row] == sic[Ac.col]) & ~np.isnan(sic[Ac.row])  # missing SIC counts as "different"
        Ans, deg_ns = row_norm(sp.coo_matrix((Ac.data * ~same, (Ac.row, Ac.col)), shape=A.shape).tocsr())

        # focal universes: rank among price >= $5 with 12 returns and a market cap, then drop no-peer stocks
        mc = MCAP[m].reindex(pool).to_numpy()
        ei = np.flatnonzero((prc.reindex(pool).to_numpy() >= 5) & ~np.isnan(mc))
        rk = ranks(mc[ei], pool[ei])
        fu = {"U500": ei[(rk >= U500_RANKS[0]) & (rk <= U500_RANKS[1])],
              "UMID": ei[(rk >= UMID_RANKS[0]) & (rk <= UMID_RANKS[1])]}
        fu = {k: v[deg[v] > 0] for k, v in fu.items()}
        f6 = fu["U500"][deg_ns[fu["U500"]] > 0]
        focal = {"V2": fu["U500"], "V3": fu["U500"], "V5": fu["U500"], "V6": f6, "V4": fu["UMID"]}

        def sig(a12, a1):
            s12 = An @ a12
            return {"V2": s12[fu["U500"]], "V3": (An @ a1)[fu["U500"]],
                    "V5": (0.5 * (s12 + An @ s12))[fu["U500"]], "V6": (Ans @ a12)[f6], "V4": s12[fu["UMID"]]}

        s0 = sig(x12, x1)
        for v, idx in focal.items():
            real.append(pd.DataFrame({"date": T, "permno": pool[idx], "variant": v, "s": s0[v]}))

        # V7: smoothness ratio of demeaned 12-month returns on the TNIC normalized Laplacian (linked nodes only)
        lk = deg > 0
        Asub, dsub = A[lk][:, lk], deg[lk]
        xs = x12[lk] - x12[lk].mean()

        def rho(x):
            yv = x / np.sqrt(dsub)
            return 1.0 - float(yv @ (Asub @ yv)) / float(x @ x)

        draws = {v: np.empty((N_DRAWS, len(focal[v])), np.float32) for v in VARIANTS}
        rho0, rnull = rho(xs), np.empty(N_DRAWS)
        for d in range(N_DRAWS):
            pi = rngs[d].permutation(len(pool))
            sd = sig(x12[pi], x1[pi])
            for v in VARIANTS:
                draws[v][d] = sd[v]
            rnull[d] = rho(rngs[d].permutation(xs))
        for v in VARIANTS:
            null[v].append((T, pool[focal[v]], draws[v]))
        gse.append({"date": T, "rho": rho0, "rho_null_mean": rnull.mean(), "rho_null_sd": rnull.std(ddof=1),
                    "z": (rnull.mean() - rho0) / rnull.std(ddof=1)})
        diag.append({"month": str(m), "pool": len(pool), "edges": int(A.nnz // 2), "u500": len(fu["U500"]),
                     "umid": len(fu["UMID"]), "v6": len(f6), "tnic_year": y})
    return pd.concat(real, ignore_index=True), null, pd.DataFrame(gse), pd.DataFrame(diag)


# ---------------------------------------------------------------- fast monthly backtest (same rules as run_backtest)

def fast_bt(sig, sched, Rl):
    """sig: date, permno, s. Rl: (date, permno) -> holding return. Mirrors backtest.run_backtest (D32, D33)."""
    W = portfolio_weights(sig, "s", "quintile", 0.2)
    W = W.merge(sched, on="date")
    W["R"] = Rl.reindex(pd.MultiIndex.from_frame(W[["date", "permno"]])).to_numpy()
    if np.isnan(W.R).any():
        raise ValueError("holding return missing for a traded stock")
    W["k"] = W.date.map({t: i for i, t in enumerate(sched.date)})
    per = W.assign(wr=W.w * W.R).groupby("k").agg(gross=("wr", "sum"))
    h = W.w * (1 + W.R)
    W["h"] = h / h.groupby([W.k, np.sign(W.w)]).transform("sum").abs()
    drift = W[["k", "permno", "h"]].assign(k=W.k + 1)
    tr = W[["k", "permno", "w"]].merge(drift, on=["k", "permno"], how="outer").fillna(0.0)
    tr = tr[tr.k.isin(per.index)]
    per["turnover"] = (tr.w - tr.h).abs().groupby(tr.k).sum()
    return sched.join(per, how="inner").reset_index(drop=True)


def monthly_params(p, bps):
    q = copy.deepcopy(p)
    q["backtest"].update(periods_per_year=12, cost_bps=[0, 10, 20, 25], main_cost_bps=bps)
    return q


def stats(per, ff, q):
    s = costs.summary(per, ff, q)
    F = costs.period_factors(per, ff, q["backtest"]["factors"])
    s["alpha_gross"], s["alpha_gross_t"] = costs.alpha(per.gross, F)
    s["ff3_alpha_net"], s["ff3_alpha_net_t"] = costs.alpha(costs.net(per, q["backtest"]["main_cost_bps"]),
                                                          F[["Mkt-RF", "SMB", "HML"]])
    s["months"] = s.pop("weeks")
    s["mean_gross"] = float(per.gross.mean())
    return s


def load_inputs(p):
    proc = ROOT / p["paths"]["processed"]
    daily = pd.read_parquet(proc / "daily_total.parquet")
    weekly = pd.read_parquet(proc / "weekly.parquet", columns=["permno", "wdate", "mcap", "siccd"])
    ff = pd.read_parquet(proc / "factors_daily.parquet")
    ff = ff[ff.index <= END]
    ccm = data.pull_ccm(None, p)  # cached in-sample file; no database call
    tnic = data.load_tnic(p, 2013)
    assert daily.date.max() <= END and weekly.wdate.max() <= END and tnic.year.max() <= 2013
    return daily, weekly, ff, ccm, tnic


def run_monthly(p):
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    daily, weekly, ff, ccm, tnic = load_inputs(p)
    R, R12, PRC, MCAP, SIC3, cal = monthly_panel(daily, weekly)
    del weekly
    print(f"panel {R.shape}, {time.time() - t0:.0f}s", flush=True)
    real, null, gse, diag = build_signals(R, R12, PRC, MCAP, SIC3, cal, ccm, tnic, p)
    real.to_parquet(WORK / "signals_real.parquet")
    diag.to_parquet(WORK / "month_diag.parquet")
    gse.to_parquet(WORK / "gse.parquet")
    print(f"signals {len(real)} rows, {time.time() - t0:.0f}s", flush=True)

    sched = schedule(real.date.unique(), daily, p["backtest"]["exec_lag_days"], END)
    pos = real[["date", "permno"]].drop_duplicates().merge(sched, on="date")
    pos["R"] = holding_returns(daily, pos)
    Rl = pos.set_index(["date", "permno"]).R

    # the fast engine must reproduce paper 1's run_backtest on V2 to 1e-10
    v2 = real[real.variant == "V2"]
    ref, _ = run_backtest(v2, "s", daily, monthly_params(p, 10), END)
    mine = fast_bt(v2, sched, Rl)
    gap = max(np.abs(ref.gross.to_numpy() - mine.gross.to_numpy()).max(),
              np.abs(ref.turnover.to_numpy() - mine.turnover.to_numpy()).max())
    if len(ref) != len(mine) or gap > 1e-10:
        raise AssertionError(f"fast_bt disagrees with run_backtest: {len(ref)} vs {len(mine)} periods, gap {gap}")
    del daily
    print(f"engine check ok (gap {gap:.1e}), {time.time() - t0:.0f}s", flush=True)

    res = {"engine_check_gap": gap}
    for v, uni in VARIANTS.items():
        q = monthly_params(p, MAIN_BPS[uni])
        per = fast_bt(real[real.variant == v], sched, Rl)
        per.to_parquet(WORK / f"periods_{v}.parquet")
        s = stats(per, ff, q)
        ns = []
        for d in range(N_DRAWS):
            sd = pd.concat([pd.DataFrame({"date": T, "permno": pm, "s": a[d]}) for T, pm, a in null[v]],
                           ignore_index=True)
            ns.append(costs.sharpe(costs.net(fast_bt(sd, sched, Rl), MAIN_BPS[uni]), 12))
        s.update(null_sharpe_p95=float(np.percentile(ns, 95)), null_sharpe_median=float(np.median(ns)),
                 universe=uni, main_bps=MAIN_BPS[uni])
        res[v] = s
        print(v, {k: round(x, 3) if isinstance(x, float) else x for k, x in s.items()}, flush=True)
    mz, tz = costs.mean_nw(gse.z.to_numpy())
    res["V7"] = {"months": len(gse), "mean_rho": float(gse.rho.mean()),
                 "mean_rho_null": float(gse.rho_null_mean.mean()), "mean_z": mz, "t_nw": tz,
                 "share_z_pos": float((gse.z > 0).mean())}
    res["runtime_s"] = round(time.time() - t0)
    json.dump(res, open(WORK / "monthly_results.json", "w"), indent=1, default=float)
    return res


# ---------------------------------------------------------------- V8: Hoberg-Phillips replication (amendment 1)

HP_LAST_SIGNAL = pd.Period("2012-11", "M")  # predicts 2012-12, HP's last month
HP_BENCH = {"ff3_alpha": 0.017, "ff3_alpha_t": 3.30, "ff3umd_alpha": 0.011, "ff3umd_alpha_t": 3.73, "sharpe": 0.78}


def run_hp(p):
    t0 = time.time()
    WORK.mkdir(parents=True, exist_ok=True)
    daily, weekly, ff, ccm, tnic = load_inputs(p)
    R, R12, PRC, MCAP, SIC3, cal = monthly_panel(daily, weekly)
    del weekly
    yrs = tnic_pairs_by_year(tnic)
    rows = []
    for m in [m for m in R.columns if FIRST_SIGNAL <= m <= HP_LAST_SIGNAL]:
        T = cal[m]
        pool_mask = (PRC[m] >= 1) & R12[m].notna()
        pool = R12[m].index[pool_mask].to_numpy()
        A = adjacency(pool, *yrs[tnic_year_in_force(T, p)], data.links_on(ccm, T, p))
        An, deg = row_norm(A)
        s = An @ R12[m][pool_mask].to_numpy()  # V2's signal, unchanged
        f = deg > 0
        rows.append(pd.DataFrame({"date": T, "permno": pool[f], "s": s[f]}))
    sig = pd.concat(rows, ignore_index=True)
    sig_dates = list(sig.date.unique()) + [cal[HP_LAST_SIGNAL + 1]]  # one extra date closes the last period
    res = {"focal_per_month_median": int(sig.groupby("date").size().median()), "benchmark": HP_BENCH}
    for lag in (0, 1):
        sched = schedule(sig_dates, daily, lag, END)
        pos = sig[["date", "permno"]].merge(sched, on="date")
        pos["R"] = holding_returns(daily, pos)
        per = fast_bt(sig, sched, pos.set_index(["date", "permno"]).R)
        F = costs.period_factors(per, ff, ["Mkt-RF", "SMB", "HML", "Mom", "RMW", "CMA", "ST_Rev"])
        a3, t3 = costs.alpha(per.gross, F[["Mkt-RF", "SMB", "HML"]])
        a4, t4 = costs.alpha(per.gross, F[["Mkt-RF", "SMB", "HML", "Mom"]])
        a7, t7 = costs.alpha(per.gross, F)
        res[f"lag{lag}"] = {"months": len(per), "first": str(per.date.min().date()), "last": str(per.date.max().date()),
                            "mean_gross": float(per.gross.mean()), "sharpe_gross": costs.sharpe(per.gross, 12),
                            "turnover": float(per.turnover.mean()), "ff3_alpha": a3, "ff3_alpha_t": t3,
                            "ff3umd_alpha": a4, "ff3umd_alpha_t": t4, "ff7_alpha": a7, "ff7_alpha_t": t7}
        per.to_parquet(WORK / f"periods_V8_lag{lag}.parquet")
        print(f"lag {lag}", {k: round(v, 4) if isinstance(v, float) else v for k, v in res[f"lag{lag}"].items()},
              flush=True)
    r0 = res["lag0"]
    res["pass"] = bool(r0["ff3_alpha"] >= 0.0085 and r0["ff3_alpha_t"] >= 2.0)
    res["runtime_s"] = round(time.time() - t0)
    json.dump(res, open(WORK / "hp_results.json", "w"), indent=1, default=float)
    print("PASS" if res["pass"] else "FAIL", flush=True)
    return res


# ---------------------------------------------------------------- V1: paper 1 band model with k = 1

def run_v1(p):
    from podseven import estimate
    from podseven.graph import laplacian

    t0 = time.time()
    q = copy.deepcopy(p)
    q["residual"]["cum_weeks"] = 1
    inp = estimate.make_inputs(estimate.load_processed(q), q, END)
    snap = estimate.make_snap(inp)

    def snap_L(t):
        nodes, W, *u = snap(t)
        kept, L = laplacian(nodes, W)
        keep = np.isin(nodes, kept)
        return (kept, L, *(x[keep] for x in u))

    WORK.mkdir(parents=True, exist_ok=True)
    st = estimate.mode_stats(inp["dates"], snap_L, q, END, cache_dir=WORK / "eig_k1")
    est = estimate.rolling_estimates(st, q, END, dates=sorted(inp["nodes"]))
    est.to_parquet(WORK / "v1_band_estimates.parquet")
    start = pd.Timestamp(q["sample"]["insample_start"])
    tab, slope, t_nw = estimate.write_report(est, q, start, END, WORK / "v1_report",
                                             "\n**Paper 2 V1: cum_weeks = 1 (non-overlapping state).**\n")
    e = est[(est.date >= start) & (est.date <= END)].dropna(subset=["a", "beta"])
    a_week = e.groupby("date").a.mean()
    nw = sm.OLS(a_week.to_numpy(), np.ones(len(a_week))).fit(cov_type="HAC", cov_kwds={"maxlags": 156})
    res = {"slope": slope, "slope_t_nw156": t_nw, "mean_a": float(a_week.mean()),
           "mean_a_t_nw156": float(nw.tvalues[0]), "mean_beta": float(e.beta.mean()),
           "underdamped_share": float(e.underdamped.mean()), "weeks": int(e.date.nunique()),
           "band_table": tab.to_string(), "runtime_s": round(time.time() - t0)}
    json.dump(res, open(WORK / "v1_results.json", "w"), indent=1, default=float)
    print(tab.to_string(), f"\nslope {slope:.4f} t {t_nw:.2f}  mean a {res['mean_a']:.4f} t {res['mean_a_t_nw156']:.2f}")
    return res


if __name__ == "__main__":
    part = sys.argv[1] if len(sys.argv) > 1 else "monthly"
    runs = {"monthly": run_monthly, "v1": run_v1, "hp": run_hp}
    if part not in runs:
        sys.exit(f"part must be one of {list(runs)}")
    p = load_params()
    try:
        out = runs[part](p)
        log(part, "completed", f"paper2/work/{part}_results.json, {out.get('runtime_s')} s")
    except BaseException as e:  # every failure (including Ctrl-C) is logged, then re-raised
        log(part, "**failed**", f"{type(e).__name__}: {str(e)[:200]}")
        traceback.print_exc()
        raise
