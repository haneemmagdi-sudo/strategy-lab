"""Time-based segments: IS | OOS | HOLDOUT, plus equal folds over the development span."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd

from .data import SymbolData


@dataclass(frozen=True)
class Segments:
    t0: pd.Timestamp
    t_oos: pd.Timestamp       # start of OOS
    t_hold: pd.Timestamp      # start of HOLDOUT (end of development)
    t_end: pd.Timestamp

    def ns(self) -> Tuple[int, int, int, int]:
        return tuple(int(t.value) for t in (self.t0, self.t_oos, self.t_hold, self.t_end))  # type: ignore

    def describe(self) -> Dict[str, str]:
        return {"start": str(self.t0), "oos_start": str(self.t_oos), "holdout_start": str(self.t_hold), "end": str(self.t_end)}


def compute_segments(datasets: Dict[str, SymbolData], is_frac: float, oos_frac: float, holdout_frac: float) -> Segments:
    if abs(is_frac + oos_frac + holdout_frac - 1.0) > 1e-9:
        raise ValueError("is_frac + oos_frac + holdout_frac must equal 1")
    if min(is_frac, oos_frac, holdout_frac) <= 0:
        raise ValueError("all fractions must be > 0")
    t0 = min(sd.df.index[0] for sd in datasets.values())
    t1 = max(sd.df.index[-1] for sd in datasets.values())
    span = t1 - t0
    cut = lambda f: (t0 + span * f).floor("h")
    return Segments(t0, cut(is_frac), cut(is_frac + oos_frac), t1)


def fold_edges_ns(seg: Segments, folds: int) -> np.ndarray:
    a, b = int(seg.t0.value), int(seg.t_hold.value)
    return np.linspace(a, b, folds + 1).astype(np.int64)
