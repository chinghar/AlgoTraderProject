"""Forecast of PDF eq. (6): Δu_hat_{t+1} = Σ_k v_k (a_j(k) Δc_{k,t} - β_j(k) c_{k,t}), demeaned across stocks."""
import numpy as np

from .spectral import project


def forecast(V, band, a, beta, u_prev, u_now):
    """`band` from assign_bands on date t; `a`, `beta` are the per-band estimates available at t."""
    c, dc, _ = project(V, u_prev, u_now)
    m = band >= 0
    pred = np.zeros_like(c)
    pred[m] = np.asarray(a)[band[m]] * dc[m] - np.asarray(beta)[band[m]] * c[m]
    f = V @ pred
    return f - f.mean()
