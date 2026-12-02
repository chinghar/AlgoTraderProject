"""Forecast of PDF eq. (6): Δu_hat_{t+1} = Σ_k v_k (a_j(k) Δc_{k,t} - β_j(k) c_{k,t}), demeaned across stocks."""
import numpy as np
import pandas as pd

from . import assert_in_sample, week_of
from .estimate import STAT_COLS, band_stats, fit_bands, underdamped
from .graph import laplacian
from .spectral import assign_bands, eig, project


def forecast(V, band, a, beta, u_prev, u_now):
    """`band` from assign_bands on date t; `a`, `beta` are the per-band estimates available at t."""
    c, dc, _ = project(V, u_prev, u_now)
    f = V @ (np.asarray(a)[band] * dc - np.asarray(beta)[band] * c)
    return f - f.mean()


def run_strategy(dates, snap_fn, p, end, cache_dir=None, collect_modes=False):
    """One chronological pass over signal dates.

    At each date T: fit every band on rows from weeks [W(T)-window, W(T)-1], forecast eq. (6) for the
    oscillator ("osc") and the a = 0 model ("fo"), and only then add T's own row, whose target
    Δc_{T+1} comes from u_next. Nothing dated after T can reach the forecast at T.

    snap_fn(t) -> (nodes, W, u_prev, u_now, u_next or None); isolated nodes are dropped (no forecast).
    Pass cache_dir only for the TNIC graph (D25).
    Returns (forecasts[date, permno, osc, fo], estimates, out-of-window mode predictions or None).
    """
    end = assert_in_sample(end)
    e = p["estimate"]
    nb, win, minw, tie = e["n_bands"], e["window_weeks"], e["min_weeks"], p["spectral"]["tie_tol"]
    rows, zero = {}, np.zeros((nb, len(STAT_COLS)))
    fc, est, modes = [], [], []
    for t in pd.DatetimeIndex(dates):
        if t > end:
            raise ValueError(f"{t.date()} is after end {end.date()}")
        nodes, W, u_prev, u_now, u_next = snap_fn(t)
        kept, L = laplacian(nodes, W)
        if len(kept) < nb:  # too few connected stocks to fill the bands: no forecast, no row
            continue
        keep = np.isin(nodes, kept)
        u_prev, u_now = u_prev[keep], u_now[keep]
        lam, V = eig(L, kept, key=t.strftime("%Y%m%d"), cache_dir=cache_dir)
        band = assign_bands(lam, nb, tie)
        w = week_of(t)
        past = [rows[k] for k in range(w - win, w) if k in rows]
        f = fit_bands(np.sum(past, axis=0) if past else zero, len(past), minw)
        est.append((t, f))
        # D38: only bands holding a mode at t enter eq. (6); a band empty at t (D17 tie groups) needs no fit
        used = np.unique(band)
        ok = all(np.isfinite(f[k][used]).all() for k in ("a", "beta", "beta_fo"))
        if ok:
            fc.append((t, kept, forecast(V, band, f["a"], f["beta"], u_prev, u_now),
                       forecast(V, band, np.zeros(nb), f["beta_fo"], u_prev, u_now)))
        if u_next is not None:
            c, dc, dcn = project(V, u_prev, u_now, u_next[keep])
            if collect_modes and ok:
                modes.append((t, band, dcn, f["a"][band] * dc - f["beta"][band] * c, -f["beta_fo"][band] * c))
            rows[w] = band_stats(lam, band, c, dc, dcn, nb)
        rows.pop(w - win - 1, None)

    def stack(items, names):
        if not items:
            return pd.DataFrame(columns=names)
        n = [len(x[1]) for x in items]
        cols = {names[0]: pd.DatetimeIndex(np.repeat([x[0] for x in items], n)).astype("datetime64[ns]")}
        cols.update({nm: np.concatenate([x[i] for x in items]) for i, nm in enumerate(names[1:], 1)})
        return pd.DataFrame(cols)

    est_df = pd.DataFrame({
        "date": pd.DatetimeIndex(np.repeat([t for t, _ in est], nb)).astype("datetime64[ns]"), "band": np.tile(np.arange(nb), len(est)),
        **{k: np.concatenate([f[k] for _, f in est]) for k in ("a", "beta", "lam_bar", "beta_fo", "n_rows")},
        "n_weeks": np.repeat([f["n_weeks"] for _, f in est], nb)})
    est_df.insert(5, "underdamped", underdamped(est_df.a, est_df.beta))
    return (stack(fc, ["date", "permno", "osc", "fo"]), est_df,
            stack(modes, ["date", "band", "realized", "osc", "fo"]) if collect_modes else None)
