from __future__ import annotations

from typing import Dict, Optional

import numpy as np

WEEK_NS = 7 * 24 * 3600 * 10**9


def cluster_t(r: np.ndarray, times_ns: np.ndarray, cluster_ns: int = WEEK_NS) -> float:
    """t-statistic of the mean of r with errors clustered by calendar block (ratio estimator)."""
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 3:
        return float("nan")
    cid = (np.asarray(times_ns).astype(np.int64) // np.int64(cluster_ns))   # int64 explicitly (Windows default int is 32-bit)
    uniq, inv = np.unique(cid, return_inverse=True)
    g = len(uniq)
    if g < 3:
        return float("nan")
    sums = np.bincount(inv, weights=r, minlength=g)
    cnts = np.bincount(inv, minlength=g).astype(float)
    mean = r.sum() / n
    resid = sums - mean * cnts
    var = (g / (g - 1.0)) * float((resid ** 2).sum()) / (n ** 2)
    return float(mean / np.sqrt(var)) if var > 0 else float("nan")


def metrics(r: np.ndarray, usd: np.ndarray, times_ns: np.ndarray, gross_r: Optional[np.ndarray] = None,
            cost_r: Optional[np.ndarray] = None, hold_bars: Optional[np.ndarray] = None) -> Dict[str, Optional[float]]:
    n = len(r)
    if n == 0:
        return {"n": 0, "mean_r": None, "total_r": 0.0, "win_rate": None, "pf": None, "payoff": None,
                "net_usd": 0.0, "cluster_t": None, "median_r": None, "max_dd_r": 0.0,
                "mean_gross_r": None, "mean_cost_r": None, "mean_hold_bars": None}
    wins = r[r > 0]
    losses = r[r < 0]
    pf = float(wins.sum() / -losses.sum()) if losses.sum() < 0 else None
    payoff = float(wins.mean() / -losses.mean()) if len(wins) and len(losses) else None
    eq = np.cumsum(r)
    dd = float((np.maximum.accumulate(np.concatenate(([0.0], eq)))[1:] - eq).max())
    t = cluster_t(r, times_ns)
    return {"n": int(n), "mean_r": float(r.mean()), "total_r": float(r.sum()), "win_rate": float((r > 0).mean()),
            "pf": pf, "payoff": payoff, "net_usd": float(usd.sum()),
            "cluster_t": None if t != t else t, "median_r": float(np.median(r)), "max_dd_r": dd,
            "mean_gross_r": None if gross_r is None else float(np.mean(gross_r)),
            "mean_cost_r": None if cost_r is None else float(np.mean(cost_r)),
            "mean_hold_bars": None if hold_bars is None else float(np.mean(hold_bars))}
