"""Instrument conventions shared with the Forex Trading System project (pip size, pip value)."""
from __future__ import annotations

import numpy as np

CONTRACT_SIZE = {"XAU": 100.0, "XAG": 5000.0}  # FX default 100000
APPROX_USD_RATES = {"JPY": 1 / 150.0, "GBP": 1.27, "EUR": 1.08, "CHF": 1.12, "CAD": 0.73, "AUD": 0.65, "NZD": 0.60}


def pip_size(symbol: str) -> float:
    s = (symbol or "").upper()
    if "XAU" in s:
        return 0.1
    if "XAG" in s or "JPY" in s:
        return 0.01
    return 0.0001


def contract_size(symbol: str) -> float:
    s = symbol.upper()
    return next((v for k, v in CONTRACT_SIZE.items() if k in s), 100000.0)


def pip_value_per_lot(symbol: str, close: np.ndarray, usd_rate_of_quote: np.ndarray | None) -> np.ndarray:
    """USD value of one pip for one standard lot, per bar.

    quote == USD            -> constant
    base  == USD            -> per_pip_quote / price
    cross (quote != USD)    -> per_pip_quote * USD-per-quote rate (series, if supplied; else approximation)
    """
    sym = symbol.upper()
    per_pip_quote = pip_size(sym) * contract_size(sym)
    base, quote = sym[:3], sym[3:6]
    if quote == "USD":
        return np.full(len(close), per_pip_quote)
    if base == "USD":
        return per_pip_quote / close
    if usd_rate_of_quote is not None:
        return per_pip_quote * usd_rate_of_quote
    return np.full(len(close), per_pip_quote * APPROX_USD_RATES.get(quote, 1.0))
