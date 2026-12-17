"""Signals -> trades for a set of symbols, with regime filtering and the null-model hooks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from . import indicators as ind
from .data import SymbolData
from .engine import CostConfig, ExitSpec, concat_trades, drop_data_end, simulate_symbol
from .regimes import RegimeConfig, allowed_mask, compute_labels
from .strategy import Strategy


@dataclass
class SymbolPrep:
    sd: SymbolData
    atr: np.ndarray
    bars: np.ndarray
    dirs: np.ndarray
    mask: np.ndarray
    trend: np.ndarray
    vol: np.ndarray


@dataclass
class Prepared:
    symbols: List[str]
    preps: List[SymbolPrep]
    exit: ExitSpec
    warmup: int


def prepare(datasets: Dict[str, SymbolData], strategy: Strategy, params: Dict[str, object],
            regime: RegimeConfig) -> Prepared:
    p = strategy.resolve(params)
    ex = strategy.exit_spec(p)
    ex.validate()
    warm = max(strategy.warmup(p), regime.warmup(), ex.atr_period * 3)
    preps, names = [], []
    for sym, sd in datasets.items():
        bars, dirs = strategy.signals(sd.df, p)
        atr = ind.atr_wilder(sd.h, sd.l, sd.c, ex.atr_period)
        tr, vo = compute_labels(sd.h, sd.l, sd.c, regime)
        preps.append(SymbolPrep(sd, atr, np.asarray(bars, dtype=np.int64), np.asarray(dirs, dtype=np.int8),
                                allowed_mask(tr, vo, regime), tr, vo))
        names.append(sym)
    return Prepared(names, preps, ex, warm)


def _filter(prep: SymbolPrep, bars: np.ndarray, dirs: np.ndarray, warmup: int):
    if len(bars) == 0:
        return bars, dirs
    ok = (bars >= warmup) & (bars < prep.sd.n - 1) & prep.mask[bars]
    return bars[ok], dirs[ok]


def run(prepared: Prepared, cost: CostConfig, *, shift_rng: Optional[np.random.Generator] = None,
        flip_rng: Optional[np.random.Generator] = None, min_shift_frac: float = 0.05) -> Dict[str, np.ndarray]:
    """Simulate trades. Optional null models:
         shift_rng: circularly shift every symbol's raw signals by a random offset (breaks timing, keeps structure)
         flip_rng : keep timing, randomise direction (tests directional skill only)
       DATA_END trades are dropped (outcome unknowable)."""
    parts, ids = [], []
    for i, prep in enumerate(prepared.preps):
        bars, dirs = prep.bars, prep.dirs
        n = prep.sd.n
        if shift_rng is not None and len(bars):
            lo = max(500, int(n * min_shift_frac))
            hi = n - lo
            off = int(shift_rng.integers(lo, hi)) if hi > lo else lo
            bars = (bars + off) % n
        bars, dirs = _filter(prep, bars, dirs, prepared.warmup)
        if flip_rng is not None and len(dirs):
            dirs = np.where(flip_rng.random(len(dirs)) < 0.5, -dirs, dirs).astype(np.int8)
        parts.append(simulate_symbol(prep.sd, prep.atr, bars, dirs, prepared.exit, cost))
        ids.append(i)
    tr = concat_trades(parts, ids)
    tr, dropped = drop_data_end(tr)
    tr["_dropped_data_end"] = np.array([dropped])
    return tr
