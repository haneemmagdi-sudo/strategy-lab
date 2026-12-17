"""Fast/slow EMA crossover (trend following)."""
from __future__ import annotations

import numpy as np

from .. import indicators as ind
from ..strategy import Strategy, fresh, pack, register


@register
class EmaCross(Strategy):
    name = "ema_cross"
    description = "Enter long when the fast EMA crosses above the slow EMA, short on the opposite cross."
    default_params = {"fast": 20, "slow": 50, "sl_atr": 2.0, "tp_atr": 4.0, "max_hold": 72, "atr_period": 14}
    perturbable = ("fast", "slow", "sl_atr", "tp_atr", "max_hold")

    def warmup(self, params):
        return max(250, 4 * int(params["slow"]))

    def signals(self, df, params):
        c = df["close"].to_numpy(float)
        f, s = ind.ema(c, int(params["fast"])), ind.ema(c, int(params["slow"]))
        with np.errstate(invalid="ignore"):
            above = np.nan_to_num(f - s, nan=0.0) > 0
            below = np.nan_to_num(f - s, nan=0.0) < 0
        return pack(fresh(above), fresh(below))
