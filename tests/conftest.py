import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
import pytest

from strategy_lab.data import SymbolData
from strategy_lab import synthetic, data as data_mod


def make_sd(rows, symbol="EURUSD", spread_pips=1.0, pv=10.0):
    """rows: list of (open, high, low, close). Hourly bars."""
    idx = pd.date_range("2024-01-01", periods=len(rows), freq="h")
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=idx)
    df["volume"] = 1.0
    df["spread_pips"] = spread_pips
    sd = SymbolData(symbol, df).refresh()
    sd.pip_value = np.full(len(df), float(pv))
    return sd


@pytest.fixture(scope="session")
def zero_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("zero")
    synthetic.write_dataset(str(d), "zero", n_bars=9000, seed=5)
    return str(d)


@pytest.fixture(scope="session")
def trend_dir(tmp_path_factory):
    d = tmp_path_factory.mktemp("trend")
    synthetic.write_dataset(str(d), "trend", n_bars=9000, seed=5, drift_frac=0.15)
    return str(d)


@pytest.fixture(scope="session")
def zero_ds(zero_dir):
    return data_mod.load_dataset(zero_dir, ["EURUSD", "GBPUSD", "USDJPY"])
