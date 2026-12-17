"""Donchian channel breakout (canonical Turtle-style entry)."""
from __future__ import annotations

import numpy as np

from .. import indicators as ind
from ..strategy import Strategy, fresh, pack, register


@register
class DonchianBreakout(Strategy):
    name = "donchian_breakout"
    description = "Enter in the direction of a fresh close beyond the prior N-bar high/low channel."
    default_params = {"lookback": 20, "sl_atr": 2.0, "tp_atr": 4.0, "max_hold": 48, "atr_period": 14}
    perturbable = ("lookback", "sl_atr", "tp_atr", "max_hold")

    def warmup(self, params):
        return max(250, 3 * int(params["lookback"]))

    def signals(self, df, params):
        h, l, c = df["high"].to_numpy(float), df["low"].to_numpy(float), df["close"].to_numpy(float)
        n = int(params["lookback"])
        upper = ind.shift(ind.rolling_max(h, n), 1)   # highest high of the PREVIOUS n bars
        lower = ind.shift(ind.rolling_min(l, n), 1)
        with np.errstate(invalid="ignore"):
            up = c > upper
            dn = c < lower
        return pack(fresh(up), fresh(dn))
