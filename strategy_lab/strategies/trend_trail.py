"""v1.1 trend-following strategies with a trailing-stop exit (meant for D1; defaults are D1-scaled).

They are NEW strategy names on purpose: the R1 strategies' default parameters must never change, because the
parameters are part of the locked hypothesis hash.

donchian_trail  : N-bar breakout entry, wide initial stop, ATR trailing stop, no fixed target (let winners run).
ema_cross_trail : fast/slow EMA cross entry, same exit style.
tsmom           : time-series momentum: every `rebalance` bars take the sign of the last `lookback`-bar return.
"""
from __future__ import annotations

import numpy as np

from .. import indicators as ind
from ..strategy import Strategy, fresh, pack, register


@register
class DonchianTrail(Strategy):
    name = "donchian_trail"
    description = "Donchian N-bar breakout entry; initial ATR stop that ratchets as an ATR trailing stop; no target."
    default_params = {"lookback": 55, "sl_atr": 3.0, "trail_atr": 3.0, "tp_atr": 0.0, "max_hold": 250, "atr_period": 14}
    perturbable = ("lookback", "sl_atr", "trail_atr", "max_hold")

    def warmup(self, params):
        return max(60, 2 * int(params["lookback"]))

    def signals(self, df, params):
        h, l, c = df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)
        n = int(params["lookback"])
        upper = ind.shift(ind.rolling_max(h, n), 1)
        lower = ind.shift(ind.rolling_min(l, n), 1)
        with np.errstate(invalid="ignore"):
            up, dn = c > upper, c < lower
        return pack(fresh(up), fresh(dn))


@register
class EmaCrossTrail(Strategy):
    name = "ema_cross_trail"
    description = "Fast/slow EMA cross entry; initial ATR stop that ratchets as an ATR trailing stop; no target."
    default_params = {"fast": 20, "slow": 100, "sl_atr": 3.0, "trail_atr": 3.0, "tp_atr": 0.0, "max_hold": 250,
                      "atr_period": 14}
    perturbable = ("fast", "slow", "sl_atr", "trail_atr", "max_hold")

    def warmup(self, params):
        return max(60, 2 * int(params["slow"]))

    def signals(self, df, params):
        c = df["close"].to_numpy(float)
        f, s = ind.ema(c, int(params["fast"])), ind.ema(c, int(params["slow"]))
        with np.errstate(invalid="ignore"):
            above = np.nan_to_num(f - s, nan=0.0) > 0
            below = np.nan_to_num(f - s, nan=0.0) < 0
        return pack(fresh(above), fresh(below))


@register
class TimeSeriesMomentum(Strategy):
    name = "tsmom"
    description = "Every `rebalance` bars go long/short by the sign of the last `lookback`-bar return (time-series momentum)."
    default_params = {"lookback": 252, "rebalance": 21, "sl_atr": 4.0, "tp_atr": 0.0, "max_hold": 21, "atr_period": 14}
    perturbable = ("lookback", "rebalance", "sl_atr")

    def warmup(self, params):
        return int(params["lookback"]) + 5

    def exit_spec(self, params):
        # the holding period is the rebalance interval; keep the exit coherent when `rebalance` is perturbed
        spec = super().exit_spec(params)
        return type(spec)(sl_atr=spec.sl_atr, tp_atr=spec.tp_atr, max_hold=min(int(params["max_hold"]), int(params["rebalance"])),
                          atr_period=spec.atr_period, trail_atr=None)

    def signals(self, df, params):
        c = df["close"].to_numpy(float)
        n, k = int(params["lookback"]), max(1, int(params["rebalance"]))
        idx = np.arange(len(c))
        ret = np.full(len(c), np.nan)
        ret[n:] = c[n:] / c[:-n] - 1.0
        with np.errstate(invalid="ignore"):
            on = (idx % k == 0) & ~np.isnan(ret)
            return pack(on & (ret > 0), on & (ret < 0))
