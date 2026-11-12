"""Peer graph W_t and its symmetric normalized Laplacian L_t = I - D^-1/2 W D^-1/2 (PDF eq. 1)."""
import numpy as np
import pandas as pd


def tnic_year_in_force(date, p=None):
    """Most recent TNIC fiscal year y usable on `date`: y is usable from July 1 of y+1 (PDF §2.2)."""
    d = pd.Timestamp(date)
    month = 7 if p is None else p["tnic"]["available_month"]
    return d.year - 1 if d >= pd.Timestamp(d.year, month, 1) else d.year - 2


def build_W(nodes, edges):
    """Symmetric similarity matrix on `nodes` from edges (permno1, permno2, score); D10: max of both directions."""
    idx = pd.Index(nodes)
    i, j = idx.get_indexer(edges["permno1"]), idx.get_indexer(edges["permno2"])
    s = np.asarray(edges["score"], dtype=float)
    keep = (i >= 0) & (j >= 0) & (i != j)
    if (s[keep] < 0).any():
        raise ValueError("negative similarity score")
    W = np.zeros((len(idx), len(idx)))
    np.maximum.at(W, (i[keep], j[keep]), s[keep])
    return np.maximum(W, W.T)


def laplacian(nodes, W):
    """Drop isolated nodes, then L = I - D^-1/2 W D^-1/2. Returns (kept nodes, L)."""
    nodes = np.asarray(nodes)
    deg = W.sum(axis=1)
    keep = deg > 0
    W, deg = W[np.ix_(keep, keep)], deg[keep]
    s = 1.0 / np.sqrt(deg)
    return nodes[keep], np.eye(len(deg)) - s[:, None] * W * s[None, :]
