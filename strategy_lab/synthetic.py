"""Synthetic FX data for self-tests: 'zero' (martingale: no edge exists) and 'trend' (planted persistent drifts)."""
from __future__ import annotations

import os
from typing import Dict, Sequence

import numpy as np
import pandas as pd

from .instruments import pip_size

START_PRICE = {"EURUSD": 1.10, "GBPUSD": 1.27, "USDJPY": 150.0, "AUDUSD": 0.65, "USDCAD": 1.36,
               "USDCHF": 0.88, "NZDUSD": 0.60, "EURJPY": 163.0, "GBPJPY": 190.0, "EURGBP": 0.86, "XAUUSD": 1900.0}


def make_symbol(symbol: str, kind: str, n_bars: int, seed: int, start: str = "2022-01-03",
                sigma_pips: float | None = None, drift_frac: float = 0.35, mean_run: int = 150,
                timeframe: str = "H1") -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    pip = pip_size(symbol)
    p0 = START_PRICE.get(symbol, 1.0)
    if sigma_pips is None:
        sigma_pips = 45.0 if timeframe == "D1" else 4.0
    if timeframe == "D1":
        idx = pd.bdate_range(start, periods=n_bars)
    else:
        idx = pd.date_range(start, periods=int(n_bars * 7 / 5) + 50, freq=pd.Timedelta(hours=1))
        idx = idx[idx.dayofweek < 5][:n_bars]
    sig = sigma_pips * pip / p0                                   # relative per-bar volatility
    eps = rng.standard_normal(n_bars)
    if kind == "zero":
        mu = np.zeros(n_bars)
    elif kind == "trend":
        mu = np.zeros(n_bars)
        i = 0
        while i < n_bars:
            run = max(10, int(rng.geometric(1.0 / mean_run)))
            mu[i:i + run] = rng.choice([-1.0, 0.0, 1.0], p=[0.35, 0.30, 0.35]) * drift_frac
            i += run
    else:
        raise ValueError(kind)
    logret = sig * (eps + mu)
    close = p0 * np.exp(np.cumsum(logret))
    open_ = np.concatenate(([p0], close[:-1]))
    ext_h = np.abs(rng.standard_normal(n_bars)) * sig * 0.5
    ext_l = np.abs(rng.standard_normal(n_bars)) * sig * 0.5
    high = np.maximum(open_, close) * (1 + ext_h)
    low = np.minimum(open_, close) * (1 - ext_l)
    spread = np.clip(rng.lognormal(mean=np.log(0.6), sigma=0.35, size=n_bars), 0.1, 6.0)
    return pd.DataFrame({"time": idx, "open": open_, "high": high, "low": low, "close": close,
                         "volume": rng.integers(100, 2000, n_bars), "spread_pips": np.round(spread, 2)})


def write_dataset(out_dir: str, kind: str, symbols: Sequence[str] = ("EURUSD", "GBPUSD", "USDJPY"),
                  n_bars: int = 12000, seed: int = 1, timeframe: str = "H1", **kw) -> Dict[str, str]:
    os.makedirs(out_dir, exist_ok=True)
    paths = {}
    for k, s in enumerate(symbols):
        df = make_symbol(s, kind, n_bars, seed * 1000 + k, timeframe=timeframe, **kw)
        p = os.path.join(out_dir, f"{s}_{timeframe}.csv")
        df.to_csv(p, index=False)
        paths[s] = p
    return paths
