"""PDF §2.7 baselines. Each produces forecasts (date, permno, f) that go through the same backtest."""
import numpy as np
import pandas as pd

from . import assert_in_sample, week_of
from .data import ff12
from .estimate import STAT_COLS, fit_bands
from .graph import laplacian


def panel_forecasts(dates, snap_fn, p, end):
    """(2) unrestricted panel Δu_{t+1} = a Δu_t - b L_t u_t with one (a, b), and (3) own-stock reversal
    Δu_{t+1} = a Δu_t. Both pooled OLS over all stocks on the same rolling window, fit on weeks before t."""
    end = assert_in_sample(end)
    e = p["estimate"]
    win, minw = e["window_weeks"], e["min_weeks"]
    rows, out = {}, []
    for t in pd.DatetimeIndex(dates):
        if t > end:
            raise ValueError(f"{t.date()} is after end {end.date()}")
        nodes, W, u_prev, u_now, u_next = snap_fn(t)
        kept, L = laplacian(nodes, W)
        keep = np.isin(nodes, kept)
        x, c = (u_now - u_prev)[keep], L @ u_now[keep]
        w = week_of(t)
        past = [rows[k] for k in range(w - win, w) if k in rows]
        if len(past) >= minw:
            S = np.sum(past, axis=0)
            f = fit_bands(S[None, :], len(past), minw)
            panel = f["a"][0] * x - f["beta"][0] * c
            own = S[STAT_COLS.index("xy")] / S[STAT_COLS.index("xx")] * x
            out.append(pd.DataFrame({"date": t, "permno": kept, "panel": panel - panel.mean(), "own": own - own.mean()}))
        if u_next is not None:
            y = (u_next - u_now)[keep]
            rows[w] = np.array([len(x), 0.0, x @ x, x @ c, c @ c, x @ y, c @ y, y @ y])
        rows.pop(w - win - 1, None)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=["date", "permno", "panel", "own"])


def sector_reversal(inp, dates):
    """(4) industry-adjusted short-term reversal: f = -(r_t - mean r_t of the stock's FF12 sector in the universe)."""
    ri = inp["ri"].set_index(["wdate", "permno"]).rx
    wk = inp["weekly"].set_index(["wdate", "permno"]).siccd
    out = []
    for t in dates:
        nodes = inp["nodes"][t]
        r = ri.loc[t].reindex(nodes)
        sec = pd.Series(ff12(wk.loc[t].reindex(nodes)), index=nodes)
        adj = r - r.groupby(sec).transform("mean")
        out.append(pd.DataFrame({"date": t, "permno": nodes, "f": -adj.to_numpy()}))
    return pd.concat(out, ignore_index=True).dropna()


def corr_edges_fn(inp, p):
    """(5) trailing 52-week return-correlation graph, k = 10 nearest neighbours (D36)."""
    B = p["baselines"]
    R = inp["ri"].pivot(index="wdate", columns="permno", values="rx").sort_index()

    def edges(t, nodes):
        X = R.loc[:t].iloc[-B["corr_window_weeks"]:].reindex(columns=nodes)
        X = (X - X.mean()).fillna(0.0).to_numpy()
        sd = np.sqrt((X * X).sum(0))
        with np.errstate(divide="ignore", invalid="ignore"):
            C = (X.T @ X) / np.outer(sd, sd)
        C = np.nan_to_num(C, nan=-np.inf)
        np.fill_diagonal(C, -np.inf)
        k = min(B["corr_k"], len(nodes) - 1)
        nb = np.argsort(-C, axis=1)[:, :k]
        i = np.repeat(np.arange(len(nodes)), k)
        j = nb.ravel()
        s = np.clip(C[i, j], 0, None)
        keep = s > 0
        return pd.DataFrame({"permno1": nodes[i[keep]], "permno2": nodes[j[keep]], "score": s[keep]})
    return edges


def year_graphs(inp):
    """The TNIC graph seen by the universe in each in-force TNIC year: union of that year's weekly edges,
    one row per undirected pair (D35)."""
    yr = inp["diag"].set_index("date").tnic_year
    e = inp["edges"].assign(year=lambda x: x.date.map(yr))
    a, b = np.minimum(e.permno1, e.permno2), np.maximum(e.permno1, e.permno2)
    e = e.assign(permno1=a, permno2=b).groupby(["year", "permno1", "permno2"], as_index=False).score.max()
    return {y: g[["permno1", "permno2", "score"]].reset_index(drop=True) for y, g in e.groupby("year")}


def year_edges_fn(inp, graphs):
    """Weekly edges = the (rewired) year graph restricted to that week's nodes."""
    yr = inp["diag"].set_index("date").tnic_year

    def edges(t, nodes):
        g = graphs.get(yr.loc[t])
        if g is None:
            return pd.DataFrame({"permno1": [], "permno2": [], "score": []})
        return g[g.permno1.isin(nodes) & g.permno2.isin(nodes)]
    return edges


def maslov_sneppen(edges, swaps_per_edge, rng):
    """(6a) degree-preserving rewiring: swap endpoints of random edge pairs (a-b, c-d) -> (a-d, c-b),
    rejecting self-loops and duplicate edges. Weights travel with their edge, so every node keeps its
    exact degree and the weight multiset is unchanged."""
    u = edges.permno1.to_numpy().copy()
    v = edges.permno2.to_numpy().copy()
    m = len(u)
    if m < 2:
        return edges.copy()
    have = set(zip(np.minimum(u, v), np.maximum(u, v)))
    n_try = swaps_per_edge * m
    picks, flips = rng.integers(0, m, (n_try, 2)), rng.random(n_try) < 0.5
    for (i, j), fl in zip(picks, flips):
        if i == j:
            continue
        a, b = u[i], v[i]
        c, d = (v[j], u[j]) if fl else (u[j], v[j])
        if a == d or c == b:
            continue
        e1, e2 = (min(a, d), max(a, d)), (min(c, b), max(c, b))
        if e1 in have or e2 in have or e1 == e2:
            continue
        have.discard((min(a, b), max(a, b)))
        have.discard((min(u[j], v[j]), max(u[j], v[j])))
        have.update((e1, e2))
        u[i], v[i], u[j], v[j] = a, d, c, b
    return pd.DataFrame({"permno1": u, "permno2": v, "score": edges.score.to_numpy()})


def erdos_renyi(nodes, m, weights, rng):
    """(6b) G(n, m): exactly m distinct undirected edges uniformly over the node pairs; the original
    weights are randomly reassigned to the new edges."""
    nodes = np.asarray(nodes)
    n = len(nodes)
    idx = rng.choice(n * (n - 1) // 2, size=m, replace=False)
    i = (n - 2 - np.floor(np.sqrt(-8 * idx + 4 * n * (n - 1) - 7) / 2 - 0.5)).astype(int)
    j = (idx + i + 1 - n * (n - 1) // 2 + (n - i) * ((n - i) - 1) // 2).astype(int)
    return pd.DataFrame({"permno1": nodes[i], "permno2": nodes[j], "score": rng.permutation(weights)})

