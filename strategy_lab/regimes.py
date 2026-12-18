"""Causal regime labelling used for pre-registered regime filters (and for informational breakdowns).

Trend state  : Kaufman efficiency ratio over er_window bars -> RANGE (<= er_range), TREND (>= er_trend), else MIXED.
Volatility   : ATR/close percentile within a trailing window -> LOW (<= vol_low), HIGH (>= vol_high), else NORMAL.
Codes        : trend 0=unknown 1=RANGE 2=MIXED 3=TREND ; vol 0=unknown 1=LOW 2=NORMAL 3=HIGH
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Tuple

import numpy as np

from . import indicators as ind

TREND_CODES = {"RANGE": 1, "MIXED": 2, "TREND": 3}
VOL_CODES = {"LOW": 1, "NORMAL": 2, "HIGH": 3}


@dataclass(frozen=True)
class RegimeConfig:
    enabled: bool = False
    er_window: int = 30
    er_trend: float = 0.30
    er_range: float = 0.15
    vol_window: int = 250
    vol_low: float = 0.25
    vol_high: float = 0.75
    allowed_trend: Tuple[str, ...] = ("RANGE", "MIXED", "TREND")
    allowed_vol: Tuple[str, ...] = ("LOW", "NORMAL", "HIGH")

    def warmup(self) -> int:
        return (max(self.er_window, self.vol_window + 14) + 5) if self.enabled else 0


def compute_labels(h: np.ndarray, l: np.ndarray, c: np.ndarray, cfg: RegimeConfig) -> Tuple[np.ndarray, np.ndarray]:
    if len(c) == 0:
        return np.zeros(0, dtype=np.int8), np.zeros(0, dtype=np.int8)
    er = ind.efficiency_ratio(c, cfg.er_window)
    trend = np.zeros(len(c), dtype=np.int8)
    ok = ~np.isnan(er)
    trend[ok & (er <= cfg.er_range)] = 1
    trend[ok & (er > cfg.er_range) & (er < cfg.er_trend)] = 2
    trend[ok & (er >= cfg.er_trend)] = 3
    rel_atr = ind.atr_wilder(h, l, c, 14) / c
    pct = ind.trailing_percentile(rel_atr, cfg.vol_window)
    vol = np.zeros(len(c), dtype=np.int8)
    okv = ~np.isnan(pct)
    vol[okv & (pct <= cfg.vol_low)] = 1
    vol[okv & (pct > cfg.vol_low) & (pct < cfg.vol_high)] = 2
    vol[okv & (pct >= cfg.vol_high)] = 3
    return trend, vol


def allowed_mask(trend: np.ndarray, vol: np.ndarray, cfg: RegimeConfig) -> np.ndarray:
    if not cfg.enabled:
        return np.ones(len(trend), dtype=bool)
    t_ok = np.isin(trend, [TREND_CODES[s] for s in cfg.allowed_trend])
    v_ok = np.isin(vol, [VOL_CODES[s] for s in cfg.allowed_vol])
    return t_ok & v_ok
