"""Causal indicators. Every value at index t uses data up to and including bar t only."""
from __future__ import annotations

import numpy as np
import pandas as pd


def atr_wilder(h: np.ndarray, l: np.ndarray, c: np.ndarray, n: int = 14) -> np.ndarray:
    if len(c) == 0:
        return np.empty(0, dtype=float)
    prev_c = np.concatenate(([c[0]], c[:-1]))
    tr = np.maximum.reduce([h - l, np.abs(h - prev_c), np.abs(l - prev_c)])
    return pd.Series(tr).ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean().to_numpy()


def ema(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).ewm(span=n, adjust=False, min_periods=n).mean().to_numpy()


def rsi_wilder(c: np.ndarray, n: int = 14) -> np.ndarray:
    if len(c) == 0:
        return np.empty(0, dtype=float)
    d = pd.Series(c).diff()
    up = d.clip(lower=0.0)
    dn = (-d).clip(lower=0.0)
    au = up.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    ad = dn.ewm(alpha=1.0 / n, adjust=False, min_periods=n).mean()
    rs = au / ad.replace(0.0, np.nan)
    out = 100.0 - 100.0 / (1.0 + rs)
    out = out.where(~((ad == 0.0) & (au > 0.0)), 100.0)
    return out.to_numpy()


def rolling_max(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).rolling(n).max().to_numpy()


def rolling_min(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).rolling(n).min().to_numpy()


def rolling_mean(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).rolling(n).mean().to_numpy()


def rolling_std(x: np.ndarray, n: int) -> np.ndarray:
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).rolling(n).std(ddof=0).to_numpy()


def shift(x: np.ndarray, k: int = 1, fill=np.nan) -> np.ndarray:
    """Delay by k bars (k>0 only: looking backwards is the only legal direction)."""
    if k <= 0:
        raise ValueError("shift must be positive (no look-ahead)")
    if len(x) == 0:
        return np.empty(0, dtype=float)
    out = np.empty_like(x, dtype=float)
    out[:k] = fill
    out[k:] = x[:-k]
    return out


def efficiency_ratio(c: np.ndarray, n: int) -> np.ndarray:
    """Kaufman ER in [0,1]: |net move| / path length over the last n bars (1 = straight trend)."""
    if len(c) == 0:
        return np.empty(0, dtype=float)
    s = pd.Series(c)
    net = (s - s.shift(n)).abs()
    path = s.diff().abs().rolling(n).sum()
    return (net / path.replace(0.0, np.nan)).to_numpy()


def trailing_percentile(x: np.ndarray, window: int) -> np.ndarray:
    """Percentile rank of x_t among the last `window` values (including x_t). Causal."""
    if len(x) == 0:
        return np.empty(0, dtype=float)
    return pd.Series(x).rolling(window).rank(pct=True).to_numpy()
