"""Agreement, kappa, Wilson and Newcombe intervals, and the county-cluster bootstrap."""
import numpy as np
import pandas as pd
from scipy.stats import norm

Z = norm.ppf(0.975)


def wilson(k, n, z=Z):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (centre - half, centre + half)


def newcombe(k1, n1, k2, n2):
    """95% interval for p1 - p2 (Newcombe's hybrid score method)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p1 - p2
    return (d - np.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2), d + np.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2))


def confusion(y, pred):
    """Counts a = both deny, b = rules deny / bank approve, c = rules approve / bank deny, d = both approve."""
    y, pred = np.asarray(y), np.asarray(pred)
    return np.array([((pred == 1) & (y == 1)).sum(), ((pred == 1) & (y == 0)).sum(),
                     ((pred == 0) & (y == 1)).sum(), ((pred == 0) & (y == 0)).sum()], dtype=float)


def agreement_kappa(m):
    """m is (..., 4) confusion counts; returns agreement share and Cohen's kappa."""
    a, b, c, d = np.moveaxis(m, -1, 0)
    n = a + b + c + d
    po = (a + d) / n
    pe = ((a + b) * (a + c) + (c + d) * (b + d)) / (n * n)
    return po, (po - pe) / (1 - pe)


def cluster_bootstrap(y, pred, clusters, draws, seed):
    """Resample clusters with replacement; percentile 95% intervals for agreement and kappa."""
    per = pd.DataFrame({"g": clusters, "a": (pred == 1) & (y == 1), "b": (pred == 1) & (y == 0),
                        "c": (pred == 0) & (y == 1), "d": (pred == 0) & (y == 0)}).groupby("g").sum()
    counts = per.to_numpy(float)
    k = len(counts)
    w = np.random.default_rng(seed).multinomial(k, np.full(k, 1 / k), size=draws)
    po, kap = agreement_kappa(w @ counts)
    return tuple(np.percentile(po, [2.5, 97.5])), tuple(np.percentile(kap, [2.5, 97.5]))


def width(iv):
    return iv[1] - iv[0]
