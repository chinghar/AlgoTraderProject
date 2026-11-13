"""Synthetic market: deterministic, has the required features, round-trips through the real loaders
(format checks), and passes the same point-in-time checks as the hand-built world."""
import numpy as np
import pandas as pd
import pytest

from podseven import load_params
from podseven import data, synthetic as sy
from podseven.graph import tnic_year_in_force
from podseven.universe import universe_on

END = pd.Timestamp("2014-12-31")
T = pd.Timestamp("2010-06-25")  # a Friday deep inside the synthetic sample


@pytest.fixture(scope="module")
def loaded(tmp_path_factory):
    """Synthetic market written to disk and read back by the real loaders."""
    p = load_params()
    raw = tmp_path_factory.mktemp("raw")
    p["paths"]["raw"] = str(raw)
    m = sy.make_market(seed=0)
    sy.write_raw(m, raw, pd.Timestamp(p["sample"]["crsp_start"]).year)
    daily = data.pull_crsp_daily(None, p, END)
    delist = data.pull_delist(None, p, END)
    out = {"p": p, "m": m, "daily": daily, "delist": delist, "ccm": data.pull_ccm(None, p),
           "tnic": data.load_tnic(p, tnic_year_in_force(END, p)), "factors": data.load_factors(p, END)}
    out["weekly"] = data.build_weekly(data.apply_delisting(daily, delist, p), p, END)
    return out


def test_deterministic_and_seeded():
    a, b, c = sy.make_market(seed=3, n_firms=60), sy.make_market(seed=3, n_firms=60), sy.make_market(seed=4, n_firms=60)
    for k in ["daily", "delist", "ccm", "tnic", "factors"]:
        pd.testing.assert_frame_equal(a[k], b[k])
    assert not a["daily"].ret.equals(c["daily"].ret)


@pytest.mark.parametrize("a", [0.3, 0.0, -0.3])
def test_true_a_is_configurable(a):
    m = sy.make_market(seed=1, n_firms=60, a=a, b=0.5)
    assert m["truth"]["a"] == a and np.isfinite(m["daily"].ret.dropna()).all()


def test_has_required_features(loaded):
    m, d = loaded["m"], loaded["daily"]
    start, end = d.date.min(), d.date.max()
    assert d.permno.nunique() >= 200 and (end - start).days >= 6 * 365
    first = d.groupby("permno").date.min()
    last = d.groupby("permno").date.max()
    assert (first > start).sum() > 10 and (last < end).sum() > 10          # entries and exits
    dl = loaded["delist"]
    assert len(dl) > 10 and dl.dlret.isna().any() and dl.dlstcd.between(500, 599).any()
    assert (d.prc.abs() < 5).any() and (d.prc < 0).any()                    # sub-$5 and CRSP negative prices
    real = loaded["tnic"][loaded["tnic"].gvkey1 != loaded["tnic"].gvkey2]
    assert (~np.isin(1000 + np.arange(len(m["truth"]["industry"])), real.gvkey1)).sum() > 5  # zero TNIC peers
    c = loaded["ccm"]
    assert c.linkdt.between(start, end).any() and c.linkenddt.between(start, end).any()  # mid-sample windows
    assert {"LS"} <= set(c.linktype) and {"C", "J"} <= set(c.linkprim)       # decoys the link rules must reject


def test_round_trips_through_real_loaders(loaded):
    m = loaded["m"]
    assert list(loaded["daily"].columns) == ["permno", "date", "prc", "ret", "shrout", "shrcd", "exchcd", "siccd"]
    srt = lambda x: x.sort_values(["permno", "date"]).reset_index(drop=True)  # noqa: E731  loader concatenates by year
    pd.testing.assert_frame_equal(srt(loaded["daily"]), srt(m["daily"][m["daily"].date <= END]), check_dtype=False)
    assert list(loaded["delist"].columns) == ["permno", "dlstdt", "dlret", "dlstcd"]
    assert list(loaded["ccm"].columns) == ["gvkey", "permno", "linktype", "linkprim", "linkdt", "linkenddt"]
    assert loaded["ccm"].gvkey.dtype.kind == "i"
    t = loaded["tnic"]
    assert t.dtypes.astype(str).to_dict() == {"year": "int16", "gvkey1": "int32", "gvkey2": "int32", "score": "float32"}
    pd.testing.assert_frame_equal(t[["year", "gvkey1", "gvkey2"]], m["tnic"][["year", "gvkey1", "gvkey2"]])
    np.testing.assert_allclose(t.score, m["tnic"].score, atol=1e-6)
    f = loaded["factors"]
    assert list(f.columns) == sy.FACTOR_COLS and f.index.max() <= END
    np.testing.assert_allclose(f.to_numpy(), m["factors"].loc[f.index].to_numpy(), atol=1e-8)


def test_tnic_year_unused_before_july(loaded):
    p, w, c, t = loaded["p"], loaded["weekly"], loaded["ccm"], loaded["tnic"]
    for d, y in [(pd.Timestamp("2010-06-25"), 2008), (pd.Timestamp("2010-07-02"), 2009)]:
        nodes, edges, diag = universe_on(d, w, c, t, p)
        assert diag["tnic_year"] == y and len(nodes) > 50
        g2p = data.links_on(c, d, p)
        ty = t[(t.year == y) & (t.gvkey1 != t.gvkey2)]
        allowed = set(zip(g2p.reindex(ty.gvkey1).to_numpy(), g2p.reindex(ty.gvkey2).to_numpy()))
        assert set(zip(edges.permno1, edges.permno2)) <= allowed


def test_links_outside_window_are_not_used(loaded):
    p, w, c, t = loaded["p"], loaded["weekly"], loaded["ccm"], loaded["tnic"]
    nodes, _, _ = universe_on(T, w, c, t, p)
    s = nodes[0]
    for lo, hi in [(T + pd.Timedelta(days=1), pd.NaT), (pd.Timestamp("1990-01-01"), T - pd.Timedelta(days=1))]:
        c2 = c.copy()
        row = (c2.permno == s) & (c2.linktype.isin(["LC", "LU"])) & (c2.linkprim == "P")
        c2.loc[row, "linkdt"], c2.loc[row, "linkenddt"] = lo, hi
        n2, e2, _ = universe_on(T, w, c2, t, p)
        assert s not in n2 and s not in set(e2.permno1) | set(e2.permno2)


def test_universe_ignores_future_data(loaded):
    p, c, t = loaded["p"], loaded["ccm"], loaded["tnic"]
    base = universe_on(T, loaded["weekly"], c, t, p)
    rng = np.random.default_rng(5)
    d = loaded["daily"].copy()
    fut = d.date > T
    d.loc[fut, "prc"] *= rng.uniform(0.01, 100, fut.sum())
    d.loc[fut, "ret"] = rng.normal(0, 0.5, fut.sum())
    d.loc[fut, "shrout"] *= 1e3
    d = d[~(fut & d.permno.isin(base[0][:20]))]
    dl = pd.concat([loaded["delist"], pd.DataFrame({"permno": base[0][:20], "dlstdt": T + pd.Timedelta(days=3),
                                                    "dlret": -0.9, "dlstcd": 552.0})])
    w2 = data.build_weekly(data.apply_delisting(d, dl, p), p, END)
    y = tnic_year_in_force(T, p)
    t2 = t.copy()
    t2.loc[t2.year > y, "score"] = 0.99
    after = universe_on(T, w2, c, t2, p)
    np.testing.assert_array_equal(base[0], after[0])
    pd.testing.assert_frame_equal(base[1], after[1])
