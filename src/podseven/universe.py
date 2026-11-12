"""Weekly point-in-time universe (PDF §2.3) and its TNIC peer edges."""
import numpy as np
import pandas as pd

from . import assert_in_sample, week_of
from .data import links_on
from .graph import tnic_year_in_force


def candidates(rows, p):
    """Top-N by market cap among stocks passing the share, exchange, price and history filters (D7)."""
    u = p["universe"]
    m = (rows.shrcd.isin(u["shrcd"]) & rows.exchcd.isin(u["exchcd"]) & (rows.prc > u["min_price"])
         & (rows.nhist >= u["history_weeks"]) & rows.mcap.notna())
    return rows[m].sort_values(["mcap", "permno"], ascending=[False, True]).head(u["n_top"])


def universe_on(date, weekly, ccm, tnic, p):
    """(nodes, edges, diagnostics) on rebalance date t using only data known at t's close.

    `date` must be the last trading day of its week, so every weekly row used is dated t.
    """
    t = assert_in_sample(date)
    rows = weekly[weekly.week == week_of(t)]
    if len(rows) == 0 or not (rows.wdate == t).all():
        raise ValueError(f"{t.date()} is not the last trading day of its week")
    cand = candidates(rows, p)
    g2p = links_on(ccm, t, p)
    g2p = g2p[g2p.isin(cand.permno)]
    y = tnic_year_in_force(t, p)
    e = tnic[(tnic.year == y) & tnic.gvkey1.isin(g2p.index) & tnic.gvkey2.isin(g2p.index)]
    edges = pd.DataFrame({"permno1": g2p.loc[e.gvkey1].to_numpy(), "permno2": g2p.loc[e.gvkey2].to_numpy(),
                          "score": e.score.to_numpy()})
    edges = edges[edges.permno1 != edges.permno2].reset_index(drop=True)
    nodes = np.intersect1d(cand.permno.to_numpy(), np.union1d(edges.permno1, edges.permno2))
    diag = {"date": t, "tnic_year": y, "n_candidates": len(cand), "n_linked": len(g2p),
            "n_universe": len(nodes), "share_zero_peer": 1 - len(nodes) / max(len(cand), 1)}
    return nodes, edges, diag


def build_universes(weekly, ccm, tnic, p, start, end):
    end = assert_in_sample(end)
    dates = np.sort(weekly.loc[(weekly.wdate >= pd.Timestamp(start)) & (weekly.wdate <= end), "wdate"].unique())
    uni, edges, diag = [], [], []
    for t in dates:
        nodes, e, d = universe_on(t, weekly, ccm, tnic, p)
        uni.append(pd.DataFrame({"date": t, "permno": nodes}))
        edges.append(e.assign(date=t))
        diag.append(d)
    return pd.concat(uni, ignore_index=True), pd.concat(edges, ignore_index=True), pd.DataFrame(diag)
