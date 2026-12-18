"""Look-ahead detector: signals at bar t must not change when bars after t are removed."""
from __future__ import annotations

from typing import Dict

import numpy as np

from .strategy import Strategy


def check_causality(strategy: Strategy, df, params: Dict[str, object], cuts: int = 8, seed: int = 7) -> Dict[str, object]:
    p = strategy.resolve(params)
    custom = strategy.custom_causality(df, p)
    if custom is not None:
        return custom
    bars_f, dirs_f = strategy.signals(df, p)
    full = {(int(b), int(d)) for b, d in zip(bars_f, dirs_f)}
    n = len(df)
    rng = np.random.default_rng(seed)
    lo = min(max(400, strategy.warmup(p) + 50), n - 2)
    cut_points = sorted(set(int(x) for x in rng.integers(lo, n, size=cuts)))
    mismatches = []
    for c in cut_points:
        b, d = strategy.signals(df.iloc[:c], p)
        sub = {(int(x), int(y)) for x, y in zip(b, d)}
        ref = {s for s in full if s[0] < c}
        if sub != ref:
            diff = sorted(sub ^ ref)
            mismatches.append({"cut": c, "n_diff": len(diff), "example": diff[:3]})
    return {"strategy": strategy.name, "cuts_checked": len(cut_points), "ok": not mismatches, "mismatches": mismatches}
