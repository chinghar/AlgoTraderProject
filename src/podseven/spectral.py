"""Eigenmodes of L_t, lambda-bands, and same-basis projections.

Eigenvectors are only defined up to sign (and rotation inside a degenerate eigenspace), so a
regression row at date t projects u_{t-1}, u_t and u_{t+1} on the date-t basis only. Coefficients
from two different dates' bases are never differenced.
"""
from pathlib import Path

import numpy as np
import pandas as pd


def eig(L, nodes, key=None, cache_dir=None):
    """(lam ascending, V) of symmetric L via numpy.linalg.eigh, cached on disk by date key."""
    path = Path(cache_dir) / f"{key}.npz" if cache_dir and key else None
    nodes = np.asarray(nodes)
    if path is not None and path.exists():
        z = np.load(path)
        if np.array_equal(z["nodes"], nodes):
            return z["lam"], z["V"]
    lam, V = np.linalg.eigh(L)
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, lam=lam, V=V, nodes=nodes)
    return lam, V


def assign_bands(lam, n_bands, null_tol, tie_tol):
    """Equal-count lambda-bands 0..n_bands-1 per date; null modes get -1 (D16).

    D17: eigenvalues within tie_tol of each other form one group that goes to the lowest band of
    the group, so a degenerate eigenspace never straddles a band boundary.
    """
    lam = np.asarray(lam)
    if np.any(np.diff(lam) < 0):
        raise ValueError("eigenvalues must be sorted ascending")
    band = np.full(len(lam), -1)
    nz = np.flatnonzero(lam >= null_tol)
    b = (np.arange(len(nz)) * n_bands) // max(len(nz), 1)
    group = np.concatenate([[0], np.cumsum(np.diff(lam[nz]) > tie_tol)])
    band[nz] = pd.Series(b).groupby(group).transform("min").to_numpy()
    return band


def project(V, u_prev, u_now, u_next=None):
    """c_t, Δc_t, Δc_{t+1}, all on the same date-t basis V."""
    c = V.T @ u_now
    dc = V.T @ (u_now - u_prev)
    dc_next = None if u_next is None else V.T @ (u_next - u_now)
    return c, dc, dc_next
