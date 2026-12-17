"""Null models. Each returns the distribution of the SAME statistic under 'no skill' so a real result can be ranked.

  shift : circular time-shift of the raw signals (keeps signal clustering/frequency/exits/costs; breaks alignment)
  flip  : keep the real entry times, randomise the direction
Statistic = mean net R per trade within a window (IS / OOS / DEV). One-sided p = (1+#{null>=obs})/(1+B_valid).
"""
from __future__ import annotations

from typing import Callable, Dict, Optional, Tuple

import numpy as np

from .engine import CostConfig
from .pipeline import Prepared, run

MIN_NULL_TRADES = 10


def window_mean_r(tr: Dict[str, np.ndarray], lo_ns: int, hi_ns: int) -> Tuple[float, int]:
    m = (tr["entry_ns"] >= lo_ns) & (tr["entry_ns"] < hi_ns)
    n = int(m.sum())
    return (float(tr["r"][m].mean()) if n else float("nan")), n


def null_distribution(prepared: Prepared, cost: CostConfig, windows: Dict[str, Tuple[int, int]],
                      kind: str, permutations: int, seed: int) -> Dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    out = {k: np.full(permutations, np.nan) for k in windows}
    counts = {k: np.zeros(permutations, dtype=int) for k in windows}
    for b in range(permutations):
        sub = np.random.default_rng(rng.integers(0, 2**63 - 1))
        if kind == "shift":
            tr = run(prepared, cost, shift_rng=sub)
        elif kind == "flip":
            tr = run(prepared, cost, flip_rng=sub)
        else:
            raise ValueError(kind)
        for k, (lo, hi) in windows.items():
            m, n = window_mean_r(tr, lo, hi)
            counts[k][b] = n
            out[k][b] = m if n >= MIN_NULL_TRADES else np.nan
    out.update({f"{k}__n": v for k, v in counts.items()})
    return out


def summarize(observed: float, null: np.ndarray) -> Dict[str, Optional[float]]:
    v = null[~np.isnan(null)]
    if len(v) == 0 or observed != observed:
        return {"observed": None if observed != observed else float(observed), "p_value": None, "valid": int(len(v)),
                "null_mean": None, "null_p50": None, "null_p95": None, "percentile": None}
    p = (1.0 + float((v >= observed).sum())) / (1.0 + len(v))
    return {"observed": float(observed), "p_value": p, "valid": int(len(v)), "null_mean": float(v.mean()),
            "null_p50": float(np.percentile(v, 50)), "null_p95": float(np.percentile(v, 95)),
            "percentile": float((v < observed).mean() * 100.0)}
