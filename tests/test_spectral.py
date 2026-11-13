"""Basis ambiguity: estimates and forecasts must not depend on eigenvector sign or on the rotation
inside a degenerate eigenspace, and Δc must never mix two dates' bases."""
import numpy as np
import pandas as pd

from podseven.estimate import band_stats
from podseven.graph import build_W, laplacian
from podseven.signal import forecast
from podseven.spectral import assign_bands, eig, project

NB, NULL, TIE = 10, 1e-8, 1e-10  # NULL: tolerance for spotting null modes in tests


def mixed_graph(seed=0):
    """K5 + K4 + C6 (heavily degenerate spectra) + a random weighted 20-node graph."""
    rng = np.random.default_rng(seed)
    e = []
    for off, n in [(0, 5), (5, 4)]:
        e += [(off + i, off + j, 1.0) for i in range(n) for j in range(i + 1, n)]
    e += [(9 + i, 9 + (i + 1) % 6, 1.0) for i in range(6)]
    i, j = np.nonzero(np.triu(rng.random((20, 20)) < 0.3, 1))
    e += [(15 + a, 15 + b, w) for a, b, w in zip(i, j, rng.uniform(0.1, 1, len(i)))]
    edges = pd.DataFrame(e, columns=["permno1", "permno2", "score"])
    nodes = np.arange(35)
    return laplacian(nodes, build_W(nodes, edges))


def rebase(lam, V, rng):
    """Random orthogonal change of basis inside every degenerate group (includes sign flips)."""
    V2 = V.copy()
    group = np.concatenate([[0], np.cumsum(np.diff(lam) > TIE)])
    for g in np.unique(group):
        idx = np.flatnonzero(group == g)
        Q, _ = np.linalg.qr(rng.standard_normal((len(idx), len(idx))))
        V2[:, idx] = V[:, idx] @ Q
    return V2


def test_degenerate_groups_share_a_band():
    nodes, L = mixed_graph()
    lam, _ = np.linalg.eigh(L)
    band = assign_bands(lam, NB, TIE)
    assert (lam < NULL).sum() == 4 and (band[lam < NULL] == 0).all()  # D16: null modes sit in band 0
    assert set(band) == set(range(NB))
    for v in np.unique(np.round(lam, 8)):
        b = band[np.isclose(lam, v, atol=1e-8)]
        assert len(set(b)) == 1, f"eigenvalue {v} split across bands {set(b)}"
    assert np.all(np.diff(band) >= 0)


def test_estimator_and_forecast_invariant_to_basis():
    rng = np.random.default_rng(1)
    nodes, L = mixed_graph()
    lam, V = np.linalg.eigh(L)
    band = assign_bands(lam, NB, TIE)
    u_prev, u_now, u_next = rng.standard_normal((3, len(nodes)))
    a, beta = rng.uniform(-0.3, 0.3, NB), rng.uniform(0, 1, NB)
    for _ in range(5):
        V2 = rebase(lam, V, rng)
        np.testing.assert_allclose(V2.T @ L @ V2, np.diag(lam), atol=1e-10)
        s1 = band_stats(lam, band, *_cdc(V, u_prev, u_now, u_next), NB)
        s2 = band_stats(lam, band, *_cdc(V2, u_prev, u_now, u_next), NB)
        np.testing.assert_allclose(s1, s2, atol=1e-10)
        f1, f2 = forecast(V, band, a, beta, u_prev, u_now), forecast(V2, band, a, beta, u_prev, u_now)
        np.testing.assert_allclose(f1, f2, atol=1e-10)
        assert abs(f1.mean()) < 1e-12


def _cdc(V, u_prev, u_now, u_next):
    return project(V, u_prev, u_now, u_next)


def test_same_basis_projection_vs_cross_basis_difference():
    rng = np.random.default_rng(2)
    nodes, L = mixed_graph()
    lam, V = np.linalg.eigh(L)
    u_prev, u_now, u_next = rng.standard_normal((3, len(nodes)))
    c, dc, dcn = project(V, u_prev, u_now, u_next)
    np.testing.assert_allclose(dc, V.T @ u_now - V.T @ u_prev, atol=1e-12)
    np.testing.assert_allclose(dcn, V.T @ (u_next - u_now), atol=1e-12)
    V_prev = rebase(lam, V, rng)  # what an eigensolver may return for the same graph a week earlier
    naive = V.T @ u_now - V_prev.T @ u_prev
    assert not np.allclose(naive, dc), "cross-basis differencing should be wrong"


def test_eig_cache(tmp_path):
    nodes, L = mixed_graph()
    lam, V = eig(L, nodes, key="20030307", cache_dir=tmp_path)
    assert (tmp_path / "20030307.npz").exists()
    lam2, V2 = eig(np.zeros_like(L), nodes, key="20030307", cache_dir=tmp_path)  # served from cache
    np.testing.assert_array_equal(V, V2)
    lam3, _ = eig(np.zeros_like(L), nodes[::-1], key="20030307", cache_dir=tmp_path)  # node list changed
    np.testing.assert_array_equal(lam3, 0)
