"""Seeded synthetic market in the exact schemas and on-disk formats of the real sources.

make_market() returns frames shaped like the real loaders' output; write_raw() writes them as the
files those loaders read (CRSP/CCM parquet caches, the TNIC zip, the Ken French zips), so the
unchanged real pipeline runs on synthetic data. Gap dynamics follow PDF eq. (4) on a latent peer
graph from which the yearly TNIC files are drawn (D28).
"""
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import data

SECTOR_SIC = [2000, 3711, 3300, 1311, 2810, 3570, 4813, 4911, 5311, 2834]  # one SIC in each FF12 group 1-10
FACTOR_COLS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "Mom", "ST_Rev"]


def make_market(seed=0, n_firms=300, start="2005-01-03", end="2014-12-31", a=0.3, b=0.5, graph_dynamics=True,
                gap_sigma=0.03, p_in=0.2, p_out=0.005):
    """Daily CRSP rows, delistings, CCM links, TNIC pairs and daily factors. Same seed -> same data."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range(start, end)
    nD, n = len(days), n_firms
    wk = pd.PeriodIndex(days, freq="W-FRI").asi8
    wk = wk - wk[0]
    nW = wk[-1] + 1

    # latent peer graph: dense inside an industry, sparse across, ~5% isolated firms (zero TNIC peers)
    ind = rng.integers(0, len(SECTOR_SIC), n)
    A = np.triu(rng.random((n, n)) < np.where(ind[:, None] == ind[None, :], p_in, p_out), 1)
    iso = rng.random(n) < 0.05
    A[iso, :] = False
    A[:, iso] = False
    S = np.triu(rng.uniform(0.01, 0.3, (n, n)), 1) * A
    S = S + S.T

    # eq. (4) per mode of the latent normalized Laplacian; null modes carry no gap
    g = np.zeros((nW, n))
    deg = S.sum(1)
    live = deg > 0
    if graph_dynamics and live.any():
        s = 1 / np.sqrt(deg[live])
        lam, V = np.linalg.eigh(np.eye(live.sum()) - s[:, None] * S[np.ix_(live, live)] * s[None, :])
        eps = rng.standard_normal((nW, live.sum())) * gap_sigma * (lam > 1e-8)
        c = np.zeros((nW, live.sum()))
        for t in range(1, nW - 1):
            c[t + 1] = c[t] + a * (c[t] - c[t - 1]) - b * lam * c[t] + eps[t]
        g[:, live] = c @ V.T
    gap_w = np.vstack([np.zeros((1, n)), np.diff(g, axis=0)])
    gap_d = gap_w[wk] / np.bincount(wk)[wk][:, None]

    # daily factors (decimals) and stock returns
    F = pd.DataFrame(rng.normal(0, 0.005, (nD, len(FACTOR_COLS))), index=days, columns=FACTOR_COLS)
    F["Mkt-RF"] = rng.normal(3e-4, 0.01, nD)
    F["RF"] = 1e-4
    sector_f = rng.normal(0, 0.006, (nD, len(SECTOR_SIC)))
    beta_m, beta_s = rng.uniform(0.6, 1.4, n), rng.uniform(0.3, 1.0, n)
    logr = (np.log1p(F["RF"].to_numpy())[:, None] + beta_m * F["Mkt-RF"].to_numpy()[:, None]
            + beta_s * sector_f[:, ind] + gap_d + rng.normal(0, 0.012, (nD, n)))

    # lifecycle: late entries, exits with delisting returns
    entry = np.where(rng.random(n) < 0.75, 0, rng.integers(0, int(0.7 * nD), n))
    has_exit = (rng.random(n) < 0.2) & (entry + 300 < nD - 20)
    exit_ = np.array([rng.integers(e + 300, nD - 5) if h else nD - 1 for e, h in zip(entry, has_exit)])
    d_idx = np.arange(nD)[:, None]
    listed = (d_idx >= entry) & (d_idx <= exit_)
    p0 = np.where(rng.random(n) < 0.08, rng.uniform(1, 4, n), np.exp(rng.normal(np.log(30), 0.7, n)))
    cum = np.cumsum(np.where(listed, logr, 0.0), axis=0)
    price = p0 * np.exp(cum - cum[entry, np.arange(n)])
    ret = np.expm1(logr)
    ret[entry, np.arange(n)] = np.nan                      # CRSP: no return on the first day
    ret[rng.random((nD, n)) < 0.001] = np.nan              # sporadic missing returns
    price = np.where(rng.random((nD, n)) < 0.02, -price, price)  # bid/ask midpoints are negative in CRSP

    dd, ff = np.nonzero(listed)
    daily = pd.DataFrame({
        "permno": 10000 + ff, "date": days[dd], "prc": price[dd, ff], "ret": ret[dd, ff],
        "shrout": np.exp(rng.normal(np.log(40000), 1.0, n)).round()[ff],
        "shrcd": np.where(rng.random(n) < 0.7, 10.0, 11.0)[ff],
        "exchcd": np.where(rng.random(n) < 0.03, 4.0, rng.choice([1.0, 2.0, 3.0], n, p=[0.4, 0.1, 0.5]))[ff],
        "siccd": np.asarray(SECTOR_SIC, float)[ind][ff],
    }).sort_values(["permno", "date"], ignore_index=True)

    ex = np.flatnonzero(has_exit)
    perf = rng.random(len(ex)) < 0.5
    dlret = np.where(perf, np.clip(rng.normal(-0.35, 0.15, len(ex)), -1, None), rng.normal(0.02, 0.02, len(ex)))
    dlret[perf & (rng.random(len(ex)) < 0.3)] = np.nan       # missing DLRET on some performance delistings
    delist = pd.DataFrame({
        "permno": 10000 + ex,
        "dlstdt": days[exit_[ex]] + pd.to_timedelta(np.where(rng.random(len(ex)) < 0.3, 1, 0), unit="D"),
        "dlret": dlret, "dlstcd": np.where(perf, rng.choice([552.0, 560.0, 580.0], len(ex)), 233.0)})

    # CCM: mostly open links; some start or end mid-sample; decoy links of wrong type/prim
    kind = rng.random(n)
    linkdt = pd.DatetimeIndex(np.where(kind < 0.1, days[np.minimum(entry + rng.integers(100, 600, n), nD - 1)],
                                       pd.Timestamp("1990-01-01")))
    linkend = pd.DatetimeIndex(np.where((kind >= 0.1) & (kind < 0.2),
                                        days[np.minimum(entry + rng.integers(200, 1500, n), nD - 1)], pd.NaT))
    ccm = pd.DataFrame({"gvkey": 1000 + np.arange(n), "permno": 10000 + np.arange(n),
                        "linktype": np.where(kind < 0.1, "LU", "LC"), "linkprim": "P",
                        "linkdt": linkdt, "linkenddt": linkend})
    decoys = []
    for frac, ltype, lprim, off in [(0.05, "LS", "P", 90000), (0.05, "LC", "C", 80000), (0.03, "LC", "J", 70000)]:
        k = np.flatnonzero(rng.random(n) < frac)
        decoys.append(pd.DataFrame({"gvkey": 1000 + k, "permno": off + k, "linktype": ltype, "linkprim": lprim,
                                    "linkdt": pd.Timestamp("1990-01-01"), "linkenddt": pd.NaT}))
    ccm = pd.concat([ccm, *decoys], ignore_index=True)
    ccm["linkenddt"] = pd.to_datetime(ccm.linkenddt)
    ccm["gvkey"] = ccm.gvkey.map(lambda x: f"{x:06d}")      # WRDS stores gvkey as char(6)

    # TNIC: one file per fiscal year among firms listed that year; 5% of latent edges drop each year
    yr = days.year.to_numpy()
    tn = []
    for y in range(days[0].year - 2, days[-1].year):
        present = listed[yr == y].any(axis=0) if y >= days[0].year else entry == 0
        keep = np.triu(rng.random((n, n)) > 0.05, 1)
        i, j = np.nonzero(A & keep & present[:, None] & present[None, :])
        sc = S[i, j] * np.exp(rng.normal(0, 0.1, len(i)))
        selfp = np.flatnonzero(present)
        tn.append(pd.DataFrame({"year": y, "gvkey1": 1000 + np.r_[i, j, selfp], "gvkey2": 1000 + np.r_[j, i, selfp],
                                "score": np.r_[sc, sc, np.full(len(selfp), np.nan)]}))
    tnic = pd.concat(tn, ignore_index=True).astype({"year": "int16", "gvkey1": "int32", "gvkey2": "int32",
                                                    "score": "float32"})
    truth = {"a": a, "b": b, "industry": ind, "isolated": iso, "entry": days[entry], "has_exit": has_exit,
             "linkdt": linkdt, "linkenddt": linkend}
    return {"daily": daily, "delist": delist, "ccm": ccm, "tnic": tnic, "factors": F, "truth": truth}


def _french_csv(df, title):
    lines = [f"{title} (synthetic)", "", "," + ",".join(df.columns)]
    lines += [d.strftime("%Y%m%d") + "," + ",".join(f"{v * 100:.6f}" for v in row)
              for d, row in zip(df.index, df.to_numpy())]
    return "\r\n".join(lines + ["", "Synthetic data, not from Ken French's library", ""])


def write_raw(m, raw_dir, crsp_start_year):
    """Write the market as the files data.py reads: one CRSP parquet per year from crsp_start_year."""
    raw = Path(raw_dir)
    raw.mkdir(parents=True, exist_ok=True)
    d = m["daily"]
    for y in range(crsp_start_year, d.date.dt.year.max() + 1):
        d[d.date.dt.year == y].reset_index(drop=True).to_parquet(raw / f"crsp_dsf_{y}.parquet")
    last = d.date.max()
    for sfx in {"", data.cache_suffix(last)}:  # a market running past 2014 also gets the sealed runner's names
        m["delist"].to_parquet(raw / f"crsp_dsedelist{sfx}.parquet")
        m["ccm"].to_parquet(raw / f"ccm_lnkhist{sfx}.parquet")
    t = m["tnic"]
    body = "year\tgvkey1\tgvkey2\tscore\r\n" + "".join(
        f"{y}\t{g1}\t{g2}\t{'' if np.isnan(s) else f'{s:.6f}'}\r\n"
        for y, g1, g2, s in zip(t.year, t.gvkey1, t.gvkey2, t.score))
    with zipfile.ZipFile(raw / "tnic3_data.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Readme_tnic3.txt", "Synthetic TNIC-3 file in the library's format.\r\n")
        z.writestr("tnic3_data.txt", body)
    f = m["factors"]
    for fname, cols in [("F-F_Research_Data_5_Factors_2x3_daily_CSV.zip", ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]),
                        ("F-F_Momentum_Factor_daily_CSV.zip", ["Mom"]),
                        ("F-F_ST_Reversal_Factor_daily_CSV.zip", ["ST_Rev"])]:
        with zipfile.ZipFile(raw / fname, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(fname.replace("_CSV.zip", ".CSV"), _french_csv(f[cols], fname))
