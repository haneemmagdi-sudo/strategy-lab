"""Monte Carlo of RISK (not of edge): bootstrap the realised net-R sequence into equity paths.

Compounding equity: E_{k+1} = E_k * (1 + risk_pct/100 * R_k). Reports drawdown / final-equity distributions.
Concurrency across symbols is NOT modelled (trades are treated as sequential): see METHODOLOGY.md.
"""
from __future__ import annotations

from typing import Dict

import numpy as np


def _paths(r: np.ndarray, idx: np.ndarray, risk_frac: float) -> tuple[np.ndarray, np.ndarray]:
    x = r[idx]                                       # (paths, n)
    growth = np.clip(1.0 + risk_frac * x, 0.0, None)
    eq = np.cumprod(growth, axis=1)
    eq = np.concatenate([np.ones((eq.shape[0], 1)), eq], axis=1)
    peak = np.maximum.accumulate(eq, axis=1)
    dd = 1.0 - eq / peak
    return dd.max(axis=1) * 100.0, eq[:, -1]


def monte_carlo(r: np.ndarray, risk_per_trade_pct: float, paths: int = 5000, block: int = 10, seed: int = 1,
                dd_limit_pct: float = 25.0) -> Dict[str, object]:
    r = np.asarray(r, dtype=float)
    n = len(r)
    if n < 20:
        return {"n": n, "error": "too few trades"}
    rng = np.random.default_rng(seed)
    rf = risk_per_trade_pct / 100.0
    out: Dict[str, object] = {"n": n, "paths": paths, "risk_per_trade_pct": risk_per_trade_pct, "block": block}
    actual_eq = np.concatenate(([1.0], np.cumprod(np.clip(1.0 + rf * r, 0.0, None))))
    out["actual_max_dd_pct"] = float((1.0 - actual_eq / np.maximum.accumulate(actual_eq)).max() * 100.0)
    out["actual_final_equity"] = float(actual_eq[-1])
    # iid bootstrap
    idx = rng.integers(0, n, size=(paths, n))
    dd_i, fin_i = _paths(r, idx, rf)
    # block bootstrap (keeps short-range clustering of losses)
    nb = int(np.ceil(n / block))
    starts = rng.integers(0, n, size=(paths, nb))
    idx_b = ((starts[:, :, None] + np.arange(block)[None, None, :]) % n).reshape(paths, -1)[:, :n]
    dd_b, fin_b = _paths(r, idx_b, rf)
    for name, dd, fin in (("iid", dd_i, fin_i), ("block", dd_b, fin_b)):
        out[name] = {"dd_p50": float(np.percentile(dd, 50)), "dd_p95": float(np.percentile(dd, 95)),
                     "dd_p99": float(np.percentile(dd, 99)), "p_dd_over_limit": float((dd >= dd_limit_pct).mean()),
                     "final_p05": float(np.percentile(fin, 5)), "final_p50": float(np.percentile(fin, 50)),
                     "p_loss": float((fin < 1.0).mean())}
    out["dd_p95_worst"] = max(out["iid"]["dd_p95"], out["block"]["dd_p95"])
    out["dd_limit_pct"] = dd_limit_pct
    return out
