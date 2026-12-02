"""Phase 1 data layer: CRSP daily, CCM links, TNIC, Fama-French factors, weekly panel, residual u.

Every function that touches dated data takes an explicit end date and refuses one on or after
2015-01-01 (hard rule 1). Raw pulls are cached under data/raw, derived tables under data/processed.
"""
import os
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import OOS_START, ROOT, assert_in_sample, load_params, week_of
from .graph import tnic_year_in_force

FRENCH_BASE = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FRENCH_FILES = {
    "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip": ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"],
    "F-F_Momentum_Factor_daily_CSV.zip": ["Mom"],
    "F-F_ST_Reversal_Factor_daily_CSV.zip": ["ST_Rev"],
}

# D11: Fama-French 12 industries, SIC ranges transcribed from Ken French's Siccodes12; the rest is 12 (Other).
FF12 = {
    1: [(100, 999), (2000, 2399), (2700, 2749), (2770, 2799), (3100, 3199), (3940, 3989)],
    2: [(2500, 2519), (2590, 2599), (3630, 3659), (3710, 3711), (3714, 3714), (3716, 3716),
        (3750, 3751), (3792, 3792), (3900, 3939), (3990, 3999)],
    3: [(2520, 2589), (2600, 2699), (2750, 2769), (3000, 3099), (3200, 3569), (3580, 3629),
        (3700, 3709), (3712, 3713), (3715, 3715), (3717, 3749), (3752, 3791), (3793, 3799),
        (3830, 3839), (3860, 3899)],
    4: [(1200, 1399), (2900, 2999)],
    5: [(2800, 2829), (2840, 2899)],
    6: [(3570, 3579), (3660, 3692), (3694, 3699), (3810, 3829), (7370, 7379)],
    7: [(4800, 4899)],
    8: [(4900, 4949)],
    9: [(5000, 5999), (7200, 7299), (7600, 7699)],
    10: [(2830, 2839), (3693, 3693), (3840, 3859), (8000, 8099)],
    11: [(6000, 6999)],
}


def _dir(p, key):
    d = ROOT / p["paths"][key]
    d.mkdir(parents=True, exist_ok=True)
    return d


# ---------------------------------------------------------------- WRDS pulls

def connect():
    """WRDS connection from WRDS_USERNAME + ~/.pgpass only (hard rule 3)."""
    user = os.environ.get("WRDS_USERNAME")
    if not user or not (Path.home() / ".pgpass").exists():
        raise RuntimeError("WRDS auth needs the WRDS_USERNAME env var and ~/.pgpass (see README).")
    import wrds
    return wrds.Connection(wrds_username=user)


def query(db, sql, date_cols=()):
    """Run SQL on the WRDS connection's psycopg2 cursor (D43: pandas 3 rejects wrds' SQLAlchemy 1.4
    connection inside wrds.raw_sql). NUMERIC columns come back as Decimal and are cast to float."""
    from decimal import Decimal

    with db.connection.connection.cursor() as cur:
        cur.execute(sql)
        df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    for c in df.columns:
        if df[c].map(lambda v: isinstance(v, Decimal)).any():
            df[c] = pd.to_numeric(df[c].map(lambda v: None if v is None else float(v)))
    for c in date_cols:
        df[c] = pd.to_datetime(df[c])
    return df


def pull_crsp_daily(db, p, end):
    """CRSP daily rows with the name record valid on each date, one parquet per year (D1, D26)."""
    end = assert_in_sample(end)
    lib, start = p["wrds"]["crsp_library"], pd.Timestamp(p["sample"]["crsp_start"])
    shrcd = ", ".join(str(int(x)) for x in p["universe"]["shrcd"])
    out = []
    for y in range(start.year, end.year + 1):
        path = _dir(p, "raw") / f"crsp_dsf_{y}.parquet"
        if not path.exists():
            lo, hi = max(start, pd.Timestamp(y, 1, 1)), min(end, pd.Timestamp(y, 12, 31))
            query(db, f"""
                select a.permno, a.date, a.prc, a.ret, a.shrout, b.shrcd, b.exchcd, b.siccd
                from {lib}.dsf a
                join {lib}.dsenames b
                  on a.permno = b.permno
                 and a.date between b.namedt and coalesce(b.nameendt, '9999-12-31')
                where a.date between '{lo.date()}' and '{hi.date()}'
                  and b.shrcd in ({shrcd})""", ["date"]).to_parquet(path)
        out.append(pd.read_parquet(path))
    daily = pd.concat(out, ignore_index=True)
    return daily[daily.date <= end]


def cache_suffix(end):
    """In-sample caches keep their plain names; a pull reaching past 2014 (sealed runner only) gets its own file."""
    return "" if pd.Timestamp(end) < OOS_START else f"_to{pd.Timestamp(end).year}"


def pull_delist(db, p, end):
    end = assert_in_sample(end)
    path = _dir(p, "raw") / f"crsp_dsedelist{cache_suffix(end)}.parquet"
    if not path.exists():
        query(db, f"""
            select permno, dlstdt, dlret, dlstcd from {p['wrds']['crsp_library']}.dsedelist
            where dlstdt between '{p['sample']['crsp_start']}' and '{end.date()}'""",
                   ["dlstdt"]).to_parquet(path)
    d = pd.read_parquet(path)
    return d[d.dlstdt <= end]


def pull_ccm(db, p, end=None):
    """Raw CCM link history up to `end` (default data_end); validity rules are applied per date in links_on (D8)."""
    end = assert_in_sample(p["sample"]["data_end"] if end is None else end)
    path = _dir(p, "raw") / f"ccm_lnkhist{cache_suffix(end)}.parquet"
    if not path.exists():
        # hard rule 1 in SQL: links starting after `end` are not pulled; an end date after `end` is
        # stored as missing, which links_on already reads as "still active" (D8), so no date > end lands on disk
        query(db, f"""
            select gvkey, lpermno as permno, linktype, linkprim, linkdt,
                   case when linkenddt > '{end.date()}' then null else linkenddt end as linkenddt
            from crsp.ccmxpf_lnkhist
            where lpermno is not null and linkdt <= '{end.date()}'""",
                   ["linkdt", "linkenddt"]).to_parquet(path)
    ccm = pd.read_parquet(path)
    ccm["gvkey"] = ccm.gvkey.astype(int)
    ccm["permno"] = ccm.permno.astype(int)
    return ccm


def links_on(ccm, date, p):
    """gvkey -> permno links in force on `date` (hard rule 2, D8). Returns a Series indexed by gvkey."""
    d = pd.Timestamp(date)
    end = ccm.linkenddt.fillna(pd.Timestamp("2099-12-31"))  # missing LINKENDDT = link still active
    m = (ccm.linktype.isin(p["links"]["linktype"]) & ccm.linkprim.isin(p["links"]["linkprim"])
         & (ccm.linkdt <= d) & (d <= end))
    L = ccm[m].assign(_rank=lambda x: (x.linkprim != "P").astype(int))
    L = L.sort_values(["_rank", "permno", "gvkey"])
    L = L.drop_duplicates("gvkey").drop_duplicates("permno")
    return pd.Series(L.permno.to_numpy(), index=L.gvkey.to_numpy())


def apply_delisting(daily, delist, p):
    """Total daily return including DLRET (D2). Delistings without a trading row get their own row."""
    dl = delist.dropna(subset=["dlstdt"]).copy()
    perf = dl.dlstcd.between(500, 599)
    dl["dlret"] = dl.dlret.where(dl.dlret.notna(), np.where(perf, p["delisting"]["missing_perf_dlret"], 0.0))
    dl = dl.rename(columns={"dlstdt": "date"})[["permno", "date", "dlret"]]
    d = daily.merge(dl, on=["permno", "date"], how="outer").sort_values(["permno", "date"])
    d[["shrcd", "exchcd", "siccd"]] = d.groupby("permno")[["shrcd", "exchcd", "siccd"]].ffill()
    d = d[d.shrcd.notna()]  # delistings of securities never in the common-stock pull
    ret = d.ret.where(d.ret >= -1)  # guard against CRSP sentinel codes
    both_missing = ret.isna() & d.dlret.isna()
    d["ret"] = ((1 + ret.fillna(0)) * (1 + d.dlret.fillna(0)) - 1).where(~both_missing)
    return d.drop(columns="dlret").reset_index(drop=True)


# ---------------------------------------------------------------- TNIC and factors

def load_tnic(p, max_year):
    """TNIC-3 pairs (year, gvkey1, gvkey2, score) for fiscal years <= max_year (D9, D23)."""
    raw = _dir(p, "raw")
    cached = raw / f"tnic3_upto{max_year}.parquet"
    if cached.exists():
        return pd.read_parquet(cached)
    zpath = raw / "tnic3_data.zip"
    if not zpath.exists():
        urllib.request.urlretrieve(p["tnic"]["url"], zpath)
    first_year = pd.Timestamp(p["sample"]["crsp_start"]).year - 2
    with zipfile.ZipFile(zpath) as z:
        # the zip also holds Readme_tnic3.txt; the data file is the large tab-separated one
        name = max((i for i in z.infolist() if i.filename.lower().endswith(".txt")), key=lambda i: i.file_size).filename
        keep = []
        for ch in pd.read_csv(z.open(name), sep="\t", chunksize=5_000_000):
            ch.columns = ch.columns.str.lower()
            if not {"year", "gvkey1", "gvkey2", "score"} <= set(ch.columns):
                raise ValueError(f"unexpected TNIC columns {list(ch.columns)}")
            keep.append(ch.loc[ch.year.between(first_year, max_year), ["year", "gvkey1", "gvkey2", "score"]])
    t = pd.concat(keep, ignore_index=True).astype({"year": "int16", "gvkey1": "int32", "gvkey2": "int32",
                                                   "score": "float32"})
    t.to_parquet(cached)
    return t


def _parse_french(text):
    lines = text.splitlines()
    h = next(i for i, line in enumerate(lines) if line.startswith(","))
    cols = [c.strip() for c in lines[h].split(",")[1:]]
    rows = []
    for line in lines[h + 1:]:
        parts = [x.strip() for x in line.split(",")]
        if not (len(parts[0]) == 8 and parts[0].isdigit()):
            break
        rows.append(parts)
    idx = pd.to_datetime([r[0] for r in rows], format="%Y%m%d")
    return pd.DataFrame([r[1:] for r in rows], columns=cols, index=idx).astype(float)


def load_factors(p, end):
    """Daily FF5 + Mom + ST_Rev in decimals, truncated to `end` before anything is returned or cached (D23)."""
    end = assert_in_sample(end)
    frames = []
    for fname, cols in FRENCH_FILES.items():
        path = _dir(p, "raw") / fname
        if not path.exists():
            urllib.request.urlretrieve(FRENCH_BASE + fname, path)
        with zipfile.ZipFile(path) as z:
            f = _parse_french(z.read(z.namelist()[0]).decode("latin-1"))
        f = f[f.index <= end]
        if not set(cols) <= set(f.columns):
            raise ValueError(f"{fname}: expected {cols}, got {list(f.columns)}")
        frames.append(f[cols])
    return pd.concat(frames, axis=1, join="inner") / 100.0


# ---------------------------------------------------------------- weekly panel

def ff12(sic):
    s = pd.to_numeric(pd.Series(sic), errors="coerce").to_numpy()
    out = np.full(len(s), 12)
    for ind, ranges in FF12.items():
        for lo, hi in ranges:
            out[(s >= lo) & (s <= hi)] = ind
    return out


def build_weekly(daily, p, end):
    """One row per (permno, week) with values known at the week's last trading day (D3-D6)."""
    end = assert_in_sample(end)
    d = daily[daily.date <= end].sort_values(["permno", "date"]).copy()
    d["week"] = pd.PeriodIndex(d.date, freq="W-FRI").asi8
    # D3: a week whose Friday falls after `end` is a stub (e.g. Mon-Wed 2014-12-29..31); drop it
    d = d[d.week <= week_of(end) - int(pd.Period(end, freq="W-FRI").end_time.normalize() > end)]
    cal = d[d.prc.notna()].groupby("week").date.max().rename("wdate")
    d["lr"] = np.log1p(d.ret.where(d.ret >= -1))
    g = d.groupby(["permno", "week"])
    w = g[["prc", "shrout", "shrcd", "exchcd", "siccd"]].last()
    w["logret"] = g.lr.sum().where(g.size() == g.lr.count())  # D4: any missing day -> missing week
    w = w.reset_index().merge(cal.reset_index(), on="week")
    w["prc"] = w.prc.abs()
    w["mcap"] = w.prc * w.shrout
    weeks = cal.index.to_numpy()
    if np.any(np.diff(weeks) != 1):
        raise ValueError("calendar has a week with no trading day")
    ok = w.pivot(index="week", columns="permno", values="logret").reindex(weeks).notna()
    nhist = ok.cumsum().stack()  # D6: weekly returns observed up to and including t
    w["nhist"] = nhist.reindex(pd.MultiIndex.from_frame(w[["week", "permno"]])).to_numpy()
    return w


def weekly_factors(ff, end):
    """Weekly log market excess return and log risk-free rate on the W-FRI week key."""
    f = ff[ff.index <= assert_in_sample(end)]
    wk = pd.PeriodIndex(f.index, freq="W-FRI").asi8
    out = pd.DataFrame({"mkt": np.log1p(f["Mkt-RF"] + f["RF"]).to_numpy(),
                        "rf": np.log1p(f["RF"]).to_numpy()}, index=wk).groupby(level=0).sum()
    out["mkt_x"] = out.mkt - out.rf
    return out[["mkt_x", "rf"]]


def residual_inputs(weekly, wf, p):
    """Excess log returns of stock (rx), market (mx) and its leave-one-out FF12 sector (sx) (D11, D12)."""
    w = weekly.sort_values(["permno", "week"]).copy()
    w["sector"] = ff12(w.siccd)
    g = w.groupby("permno")
    w["mlag"] = g.mcap.shift(1).where(g.week.diff() == 1)
    r = np.expm1(w.logret)
    valid = r.notna() & w.mlag.notna() & w.exchcd.isin(p["universe"]["exchcd"])
    w["wr"] = np.where(valid, w.mlag * r, 0.0)
    w["wm"] = np.where(valid, w.mlag, 0.0)
    tot = w.groupby(["week", "sector"])[["wr", "wm"]].transform("sum")
    with np.errstate(divide="ignore", invalid="ignore"):
        sr = (tot.wr - w.wr) / (tot.wm - w.wm)
    w = w.join(wf, on="week")
    w["rx"] = w.logret - w.rf
    w["mx"] = w.mkt_x
    w["sx"] = np.log1p(sr.where(np.isfinite(sr))) - w.rf
    return w[["permno", "week", "wdate", "rx", "mx", "sx"]]


def _shift(X, h):
    """Row t of the result holds row t+h of X."""
    out = np.full_like(X, np.nan)
    if h > 0:
        out[:-h] = X[h:]
    elif h < 0:
        out[-h:] = X[:h]
    else:
        out[:] = X
    return out


def residual_u(ri, permnos, p, end):
    """u_{t-1}, u_t, u_{t+1} per (t, permno), all under the betas estimated on the window ending at t (D13, D14).

    u = trailing cum_weeks sum of rx - alpha - b_m mx - b_s sx. Rows whose week t+1 is not in the
    data (the last week) are not produced, so no target ever reaches past `end`.
    """
    end = assert_in_sample(end)
    ri = ri[ri.permno.isin(permnos) & (ri.wdate <= end)]
    weeks = np.sort(ri.week.unique())
    if np.any(np.diff(weeks) != 1):
        raise ValueError("weekly calendar has gaps")
    R = ri.pivot(index="week", columns="permno", values="rx").reindex(weeks)
    S = ri.pivot(index="week", columns="permno", values="sx").reindex(weeks)
    M = ri.groupby("week").mx.first().reindex(weeks).to_numpy()
    Mw = pd.DataFrame(np.repeat(M[:, None], R.shape[1], axis=1), index=R.index, columns=R.columns)
    ok = R.notna() & S.notna() & Mw.notna()
    r, s, m, one = R.where(ok), S.where(ok), Mw.where(ok), ok.astype(float).where(ok)

    win, k = p["residual"]["window_weeks"], p["residual"]["cum_weeks"]
    roll = lambda X: X.rolling(win, min_periods=win).sum().to_numpy()  # noqa: E731
    n, sm, ss, smm, sms, sss = roll(one), roll(m), roll(s), roll(m * m), roll(m * s), roll(s * s)
    sr, smr, ssr = roll(r), roll(m * r), roll(s * r)
    A = np.stack([np.stack([n, sm, ss], -1), np.stack([sm, smm, sms], -1), np.stack([ss, sms, sss], -1)], -2)
    b = np.stack([sr, smr, ssr], -1)
    good = np.isfinite(A).all((-1, -2)) & np.isfinite(b).all(-1)
    beta = np.full(b.shape, np.nan)
    try:
        beta[good] = np.linalg.solve(A[good], b[good][..., None])[..., 0]
    except np.linalg.LinAlgError:
        beta[good] = (np.linalg.pinv(A[good]) @ b[good][..., None])[..., 0]

    roll4 = lambda X: X.rolling(k, min_periods=k).sum().to_numpy()  # noqa: E731
    R4, M4, S4 = roll4(r), roll4(m), roll4(s)

    def u_at(h):
        return _shift(R4, h) - k * beta[..., 0] - beta[..., 1] * _shift(M4, h) - beta[..., 2] * _shift(S4, h)

    wdate = ri.groupby("week").wdate.first().reindex(weeks).to_numpy()
    out = pd.DataFrame({
        "week": np.repeat(weeks, R.shape[1]),
        "wdate": np.repeat(wdate, R.shape[1]),
        "permno": np.tile(R.columns.to_numpy(), len(weeks)),
        "u_prev": u_at(-1).ravel(), "u_now": u_at(0).ravel(), "u_next": u_at(1).ravel(),
    })
    out = out[out.week < weeks[-1]]  # target week t+1 must exist inside the in-sample data
    return out[np.isfinite(out.u_now)].reset_index(drop=True)


# ---------------------------------------------------------------- Phase 1 entry point

def main(argv=None):
    """Phase 1: raw pulls (WRDS, or the seeded synthetic market with --synthetic) -> data/processed tables."""
    import argparse

    from . import synthetic as sy
    from .estimate import PROCESSED, prepare

    ap = argparse.ArgumentParser(description="Phase 1: pull/load raw data and build the processed tables")
    ap.add_argument("--synthetic", action="store_true", help="write and use the seeded synthetic market (no WRDS)")
    args = ap.parse_args(argv)
    p = load_params(synthetic=args.synthetic)
    end = assert_in_sample(p["sample"]["data_end"])
    raw, proc = _dir(p, "raw"), _dir(p, "processed")
    if args.synthetic:
        if not (raw / "ccm_lnkhist.parquet").exists():
            s = p["synthetic"]
            m = sy.make_market(seed=s["seed"], n_firms=s["n_firms"], start=s["start"], end=s["end"], a=s["a"], b=s["b"])
            sy.write_raw(m, raw, pd.Timestamp(p["sample"]["crsp_start"]).year)
        db = None  # every loader reads its cached file, so no query is sent
    else:
        db = connect()
        print("WRDS test query:", query(db, "select 1 as ok").iloc[0, 0])
    daily_raw, delist, ccm = pull_crsp_daily(db, p, end), pull_delist(db, p, end), pull_ccm(db, p)
    if db is not None:
        db.close()
    tnic = load_tnic(p, tnic_year_in_force(end, p))
    out = prepare(daily_raw, delist, ccm, tnic, load_factors(p, end), p, end)
    for k, name in PROCESSED.items():
        out[k].to_parquet(proc / f"{name}.parquet")

    daily, diag = out["daily"], out["diag"]
    print("SYNTHETIC" if args.synthetic else "REAL IN-SAMPLE")
    print("\nCRSP daily rows per year:\n", daily.groupby(daily.date.dt.year).size().to_string())
    print("\nTNIC pairs per fiscal year:\n", tnic.groupby("year").size().to_string())
    n = diag.n_universe
    print(f"\nUniverse size per week: min {n.min()}, median {n.median():.0f}, max {n.max()} over {len(n)} weeks")
    z = diag.share_zero_peer
    print(f"Share of top-{p['universe']['n_top']} with zero TNIC peers: mean {z.mean():.3f}, "
          f"min {z.min():.3f}, max {z.max():.3f}")


if __name__ == "__main__":
    main()
