"""Forecast of PDF eq. (6): Δu_hat_{t+1} = Σ_k v_k (a_j(k) Δc_{k,t} - β_j(k) c_{k,t}), demeaned across stocks."""
import numpy as np
import pandas as pd

from . import assert_in_sample, week_of
from .estimate import STAT_COLS, band_stats, est_frame, fit_bands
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
    rows, fc, est, modes = {}, [], [], []
    zero = np.zeros((nb, len(STAT_COLS)))
    for t in pd.DatetimeIndex(dates):
        if t > end:
            raise ValueError(f"{t.date()} is after end {end.date()}")
        nodes, W, u_prev, u_now, u_next = snap_fn(t)
        kept, L = laplacian(nodes, W)
        keep = np.isin(nodes, kept)
        u_prev, u_now = u_prev[keep], u_now[keep]
        lam, V = eig(L, kept, key=t.strftime("%Y%m%d"), cache_dir=cache_dir)
        band = assign_bands(lam, nb, tie)
        w = week_of(t)
        past = [rows[k] for k in range(w - win, w) if k in rows]
        f = fit_bands(np.sum(past, axis=0) if past else zero, len(past), minw)
        est.append(est_frame(t, f))
        ok = np.isfinite(f["a"]).all() and np.isfinite(f["beta"]).all() and np.isfinite(f["beta_fo"]).all()
        if ok:
            fc.append(pd.DataFrame({"date": t, "permno": kept,
                                    "osc": forecast(V, band, f["a"], f["beta"], u_prev, u_now),
                                    "fo": forecast(V, band, np.zeros(nb), f["beta_fo"], u_prev, u_now)}))
        if u_next is not None:
            c, dc, dcn = project(V, u_prev, u_now, u_next[keep])
            if collect_modes and ok:
                modes.append(pd.DataFrame({"date": t, "band": band, "realized": dcn,
                                           "osc": f["a"][band] * dc - f["beta"][band] * c,
                                           "fo": -f["beta_fo"][band] * c}))
            rows[w] = band_stats(lam, band, c, dc, dcn, nb)
        rows.pop(w - win - 1, None)
    fc = pd.concat(fc, ignore_index=True) if fc else pd.DataFrame(columns=["date", "permno", "osc", "fo"])
    return fc, pd.concat(est, ignore_index=True), (pd.concat(modes, ignore_index=True) if collect_modes else None)
