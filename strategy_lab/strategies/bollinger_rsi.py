"""Bollinger-band + RSI mean reversion (fade stretched closes)."""
from __future__ import annotations

import numpy as np

from .. import indicators as ind
from ..strategy import Strategy, fresh, pack, register


@register
class BollingerRsiReversion(Strategy):
    name = "bollinger_rsi_reversion"
    description = "Fade a close outside the Bollinger band when RSI is stretched (long below, short above)."
    default_params = {"bb_period": 20, "bb_k": 2.0, "rsi_period": 14, "rsi_low": 30.0, "rsi_high": 70.0,
                      "sl_atr": 2.0, "tp_atr": 2.0, "max_hold": 24, "atr_period": 14}
    perturbable = ("bb_period", "bb_k", "rsi_low", "rsi_high", "sl_atr", "tp_atr", "max_hold")

    def warmup(self, params):
        return max(250, 4 * int(params["bb_period"]), 4 * int(params["rsi_period"]))

    def signals(self, df, params):
        c = df["close"].to_numpy(float)
        p, k = int(params["bb_period"]), float(params["bb_k"])
        ma, sd = ind.rolling_mean(c, p), ind.rolling_std(c, p)
        rsi = ind.rsi_wilder(c, int(params["rsi_period"]))
        with np.errstate(invalid="ignore"):
            lo = (c < ma - k * sd) & (rsi < float(params["rsi_low"]))
            hi = (c > ma + k * sd) & (rsi > float(params["rsi_high"]))
        return pack(fresh(lo), fresh(hi))
