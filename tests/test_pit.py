"""Point-in-time tests: (a) TNIC year y never used before July 1 of y+1, (b) CCM links only inside
their date window, (c) the universe on t uses no data after t, plus the rolling-window and seal guards."""
import numpy as np
import pandas as pd
import pytest

from conftest import LATE, OTC, PENNY, PREF, make_tnic
from podseven import assert_in_sample, week_of
from podseven.data import build_weekly, links_on
from podseven.estimate import STAT_COLS, rolling_estimates, write_report
from podseven.graph import tnic_year_in_force
from podseven.universe import universe_on

T = pd.Timestamp("2003-03-07")  # a Friday with > 52 weeks of synthetic history
END = pd.Timestamp("2003-12-31")


def universe(daily, ccm, tnic, p, t=T):
    return universe_on(t, build_weekly(daily, p, END), ccm, tnic, p)


# ---------------------------------------------------------------- (a) TNIC timing

def test_tnic_year_boundaries():
    assert tnic_year_in_force("2005-06-30") == 2003
    assert tnic_year_in_force("2005-07-01") == 2004
    for d in pd.date_range("1998-01-01", "2014-12-31"):
        y = tnic_year_in_force(d)
        assert pd.Timestamp(y + 1, 7, 1) <= d < pd.Timestamp(y + 2, 7, 1), d


def test_tnic_year_unused_before_july(world, p):
    daily, ccm, _ = world
    tnic = make_tnic(years=[2001])  # the only graph: fiscal 2001, usable from 2002-07-01
    nodes, edges, d = universe(daily, ccm, tnic, p, pd.Timestamp("2002-06-28"))
    assert d["tnic_year"] == 2000 and len(nodes) == 0 and len(edges) == 0
    nodes, edges, d = universe(daily, ccm, tnic, p, pd.Timestamp("2002-07-05"))
    assert d["tnic_year"] == 2001 and len(nodes) > 0


# ---------------------------------------------------------------- (b) link windows

def test_links_respect_window_type_and_prim(p):
    ccm = pd.DataFrame({
        "gvkey":    [1, 2, 3, 4, 5, 5],
        "permno":   [11, 12, 13, 14, 15, 16],
        "linktype": ["LC", "LU", "LS", "LC", "LC", "LC"],
        "linkprim": ["P", "C", "P", "J", "C", "P"],
        "linkdt":    pd.to_datetime(["2001-01-01", "2001-06-01", "2000-01-01", "2000-01-01", "2000-01-01", "2000-01-01"]),
        "linkenddt": pd.to_datetime(["2001-12-31", None, None, None, None, None]),
    })
    on = lambda d: links_on(ccm, d, p).to_dict()  # noqa: E731
    assert on("2000-12-31") == {5: 16}
    assert on("2001-01-01") == {1: 11, 5: 16}
    assert on("2001-12-31") == {1: 11, 2: 12, 5: 16}
    assert on("2002-01-01") == {2: 12, 5: 16}


@pytest.mark.parametrize("window", [("2003-03-08", None), ("1990-01-01", "2003-03-06")])
def test_universe_drops_stock_outside_link_window(world, p, window):
    daily, ccm, tnic = world
    nodes, _, _ = universe(daily, ccm, tnic, p)
    big = nodes.max()  # a stock that is in the universe while its link is valid
    ccm = ccm.copy()
    row = ccm.permno == big
    ccm.loc[row, "linkdt"] = pd.Timestamp(window[0])
    ccm.loc[row, "linkenddt"] = pd.Timestamp(window[1]) if window[1] else pd.NaT
    nodes, edges, _ = universe(daily, ccm, tnic, p)
    assert big not in nodes and big not in set(edges.permno1) | set(edges.permno2)


# ---------------------------------------------------------------- (c) universe uses no data after t

def test_universe_filters(world, p):
    nodes, edges, d = universe(*world, p)
    assert 0 < len(nodes) <= p["universe"]["n_top"]
    assert not {LATE, PENNY, PREF, OTC} & set(nodes)
    assert set(edges.permno1) | set(edges.permno2) <= set(nodes)


def test_universe_ignores_future_data(world, p):
    daily, ccm, tnic = world
    base = universe(daily, ccm, tnic, p)
    rng = np.random.default_rng(42)
    d = daily.copy()
    fut = d.date > T
    d.loc[fut, "prc"] *= rng.uniform(0.01, 100, fut.sum())
    d.loc[fut, "ret"] = rng.normal(0, 0.5, fut.sum())
    d.loc[fut, "shrout"] *= 1e4
    d.loc[fut, "shrcd"] = 12
    d = d[~(fut & (d.permno == 10020))]                       # delisted right after t
    new = pd.DataFrame({"permno": 99999, "date": pd.bdate_range(T + pd.Timedelta(days=1), END),
                        "prc": 1e4, "ret": 0.0, "shrout": 1e9, "shrcd": 10, "exchcd": 1, "siccd": 3570})
    d = pd.concat([d, new], ignore_index=True)                # giant listed after t
    c = pd.concat([ccm, pd.DataFrame({"gvkey": [9999], "permno": [99999], "linktype": ["LC"], "linkprim": ["P"],
                                      "linkdt": [T + pd.Timedelta(days=1)], "linkenddt": [pd.NaT]})])
    y = tnic_year_in_force(T)
    tn = pd.concat([tnic[tnic.year <= y], make_tnic(seed=9, years=range(y + 1, 2006), density=0.9)])
    after = universe(d, c, tn, p)
    np.testing.assert_array_equal(base[0], after[0])
    pd.testing.assert_frame_equal(base[1], after[1])


def test_history_counts_all_weeks_not_only_trailing(world, p):
    """D6: '≥ 52 weeks of returns' counts every weekly return up to t, so one missing week stays eligible."""
    daily, ccm, tnic = world
    nodes, _, _ = universe(daily, ccm, tnic, p)
    s = nodes.max()
    d = daily.copy()
    d.loc[(d.permno == s) & (d.date == pd.Timestamp("2003-01-15")), "ret"] = np.nan  # one missing week
    w = build_weekly(d, p, END)
    row = w[(w.permno == s) & (w.wdate == T)].iloc[0]
    assert row.nhist == w[(w.permno == s) & (w.wdate <= T)].logret.notna().sum() >= 52
    assert s in universe(d, ccm, tnic, p)[0]


def test_stub_week_after_end_is_dropped(world, p):
    w = build_weekly(world[0], p, pd.Timestamp("2003-12-31"))  # a Wednesday; its Friday is 2004-01-02
    assert w.wdate.max() == pd.Timestamp("2003-12-26")


def test_universe_rejects_mid_week_date(world, p):
    with pytest.raises(ValueError, match="last trading day"):
        universe(*world, p, pd.Timestamp("2003-03-05"))


# ---------------------------------------------------------------- rolling window and seal

def test_estimate_at_T_uses_only_rows_before_T(p):
    rng = np.random.default_rng(0)
    dates = pd.date_range("1990-01-05", periods=400, freq="W-FRI")
    nb = p["estimate"]["n_bands"]
    stats = pd.DataFrame(rng.uniform(0.5, 2, (len(dates) * nb, len(STAT_COLS))), columns=STAT_COLS)
    stats["date"] = np.repeat(dates, nb)
    stats["week"] = [week_of(t) for t in stats.date]
    stats["band"] = np.tile(np.arange(nb), len(dates))
    t = dates[300]
    base = rolling_estimates(stats, p, dates[-1], dates=[t])
    s2 = stats.copy()
    s2.loc[s2.date >= t, STAT_COLS] *= 7.0
    pd.testing.assert_frame_equal(base, rolling_estimates(s2, p, dates[-1], dates=[t]))
    s2.loc[s2.date == dates[299], STAT_COLS] *= 7.0  # the newest row inside the window does matter
    assert not np.allclose(base.a, rolling_estimates(s2, p, dates[-1], dates=[t]).a)


def test_oos_is_sealed(world, p, tmp_path):
    assert_in_sample("2014-12-31")
    with pytest.raises(ValueError, match="sealed"):
        assert_in_sample("2015-01-01")
    with pytest.raises(ValueError, match="sealed"):
        universe_on(pd.Timestamp("2015-01-02"), None, None, None, p)
    est = pd.DataFrame({"date": pd.to_datetime(["2014-12-26", "2015-01-02"]), "band": 0, "a": 0.1, "beta": 0.2,
                        "lam_bar": 1.0, "underdamped": False, "beta_fo": 0.2})
    with pytest.raises(ValueError, match="after the report end"):
        write_report(est, p, "2003-01-01", "2014-12-31", tmp_path)


def test_every_wrds_query_is_date_bounded_in_sql(p, tmp_path):
    """Hard rule 1 in the SQL text itself: a fake connection records each query the loaders send."""
    import re

    from podseven import data

    class FakeDB:  # mimics wrds.Connection().connection.connection (psycopg2) as used by data.query
        def __init__(self):
            self.sql = []
            self.connection = self
            self.description = [("permno",), ("gvkey",), ("date",), ("dlstdt",), ("linkdt",), ("linkenddt",)]

        def cursor(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            self.sql.append(sql)

        def fetchall(self):
            return []

    q = {**p, "paths": {**p["paths"], "raw": str(tmp_path)}}
    db = FakeDB()
    data.pull_crsp_daily(db, q, "2014-12-31")
    data.pull_delist(db, q, "2014-12-31")
    data.pull_ccm(db, q)
    assert len(db.sql) == 2014 - 1997 + 1 + 2
    for s in db.sql:
        dates = re.findall(r"'(\d{4}-\d{2}-\d{2})'", s)
        assert dates and max(d for d in dates if d != "9999-12-31") <= "2014-12-31", s


def test_query_casts_numeric_and_dates():
    """D43: data.query reads the psycopg2 cursor; NUMERIC (Decimal) -> float, NULL -> NaN, dates parsed."""
    from decimal import Decimal

    from podseven.data import query

    class Cur:
        description = [("permno",), ("ret",), ("date",)]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def execute(self, sql):
            pass

        def fetchall(self):
            return [(10001, Decimal("-0.0125"), "2014-12-31"), (10002, None, "2014-12-30")]

    class DB:
        pass

    db = DB()
    db.connection = DB()
    db.connection.connection = DB()
    db.connection.connection.cursor = Cur
    df = query(db, "select 1 where date <= '2014-12-31'", ["date"])
    assert df.ret.dtype == "float64" and df.ret.iloc[0] == -0.0125 and np.isnan(df.ret.iloc[1])
    assert str(df.date.dtype).startswith("datetime64") and df.date.max() == pd.Timestamp("2014-12-31")
