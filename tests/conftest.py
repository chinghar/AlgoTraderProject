"""Hand-built fixtures: a small synthetic CRSP/CCM/TNIC world. No real data is read."""
import copy

import numpy as np
import pandas as pd
import pytest

from podseven import load_params

N_STOCKS = 30
LATE = 10006    # listed in Nov 2002: under 52 weeks of history in early 2003
PENNY = 10008   # trades near $2
PREF = 10009    # SHRCD 12
OTC = 10010     # EXCHCD 4


@pytest.fixture
def p():
    q = copy.deepcopy(load_params())
    q["universe"]["n_top"] = 10
    return q


def make_daily(seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2000-06-01", "2003-12-31")
    out = []
    for k in range(N_STOCKS):
        permno = 10001 + k
        dd = days[days >= pd.Timestamp("2002-11-01")] if permno == LATE else days
        ret = rng.normal(0, 0.02, len(dd))
        prc = (2.0 if permno == PENNY else 20.0) * np.exp(np.cumsum(np.log1p(ret)))
        out.append(pd.DataFrame({
            "permno": permno, "date": dd, "prc": prc, "ret": ret,
            "shrout": 1000.0 * (k + 1) * (50 if permno in (PENNY, PREF, OTC, LATE) else 1),
            "shrcd": 12 if permno == PREF else 10, "exchcd": 4 if permno == OTC else 1 + k % 3,
            "siccd": 2000 + 100 * (k % 5)}))
    return pd.concat(out, ignore_index=True)


def make_ccm():
    return pd.DataFrame({"gvkey": 1001 + np.arange(N_STOCKS), "permno": 10001 + np.arange(N_STOCKS),
                         "linktype": "LC", "linkprim": "P", "linkdt": pd.Timestamp("1990-01-01"),
                         "linkenddt": pd.NaT})


def make_tnic(seed=1, years=range(1997, 2004), density=0.3):
    rng = np.random.default_rng(seed)
    g = 1001 + np.arange(N_STOCKS)
    out = []
    for y in years:
        i, j = np.nonzero(np.triu(rng.random((N_STOCKS, N_STOCKS)) < density, 1))
        s = rng.uniform(0.01, 0.3, len(i))
        out.append(pd.DataFrame({"year": y, "gvkey1": np.r_[g[i], g[j]], "gvkey2": np.r_[g[j], g[i]],
                                 "score": np.r_[s, s]}))
    return pd.concat(out, ignore_index=True)


@pytest.fixture
def world():
    return make_daily(), make_ccm(), make_tnic()


def through_loaders(m, raw_dir, p, end):
    """Write a synthetic market to disk and read it back with the real loaders (the --synthetic path)."""
    from podseven import data, synthetic as sy
    from podseven.graph import tnic_year_in_force

    p = copy.deepcopy(p)
    p["paths"]["raw"] = str(raw_dir)
    sy.write_raw(m, raw_dir, pd.Timestamp(p["sample"]["crsp_start"]).year)
    return (data.pull_crsp_daily(None, p, end), data.pull_delist(None, p, end), data.pull_ccm(None, p),
            data.load_tnic(p, tnic_year_in_force(end, p)), data.load_factors(p, end))
