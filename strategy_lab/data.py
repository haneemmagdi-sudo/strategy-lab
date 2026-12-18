"""Data loading in the Forex Trading System export format: {SYMBOL}_H1.csv with
time (broker server time, naive), open, high, low, close, volume, spread_pips. OHLC are BID prices."""
from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from .instruments import pip_size, pip_value_per_lot

REQUIRED = ["time", "open", "high", "low", "close"]


@dataclass
class SymbolData:
    symbol: str
    df: pd.DataFrame                      # index = naive broker time, cols open/high/low/close/volume/spread_pips
    o: np.ndarray = field(repr=False, default=None)
    h: np.ndarray = field(repr=False, default=None)
    l: np.ndarray = field(repr=False, default=None)
    c: np.ndarray = field(repr=False, default=None)
    spread_pips: np.ndarray = field(repr=False, default=None)
    spread_price: np.ndarray = field(repr=False, default=None)
    pip: float = 0.0001
    pip_value: np.ndarray = field(repr=False, default=None)   # USD per pip per 1.0 lot, per bar
    times_ns: np.ndarray = field(repr=False, default=None)    # int64 ns, naive broker time
    quality: Dict[str, object] = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.c)

    def refresh(self) -> "SymbolData":
        d = self.df
        d.attrs["symbol"] = self.symbol      # v1.1: strategies that need the symbol (external_signals) read it here
        self.o, self.h, self.l, self.c = (d[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.spread_pips = d["spread_pips"].to_numpy(float)
        self.pip = pip_size(self.symbol)
        self.spread_price = self.spread_pips * self.pip
        self.times_ns = d.index.to_numpy("datetime64[ns]").astype("int64")
        return self

    def until(self, ts: pd.Timestamp) -> "SymbolData":
        """Sealed view: only bars strictly before ts (used to keep the holdout unreadable)."""
        sub = self.df.loc[self.df.index < ts]
        out = SymbolData(self.symbol, sub, quality=dict(self.quality)).refresh()
        out.pip_value = self.pip_value[: len(sub)]
        return out


def _spread_and_density(df: pd.DataFrame) -> Dict[str, object]:
    """v1.1 data-quality additions: how trustworthy is the exported spread, and how dense is the history."""
    if not len(df):
        return {"zero_spread_frac": None, "spread_p90_pips": None, "bars_per_year": None}
    sp = df["spread_pips"].to_numpy(float)
    years = max((df.index[-1] - df.index[0]).total_seconds() / (365.25 * 86400.0), 1e-9)
    return {"zero_spread_frac": float((sp <= 0.0).mean()), "spread_p90_pips": float(np.percentile(sp, 90)),
            "bars_per_year": float(len(df) / years)}


def quality_warnings(q: Dict[str, object], min_bars: int = 1000) -> List[str]:
    out = []
    if q.get("inconsistent_ohlc_bars"):
        out.append(f"{q['inconsistent_ohlc_bars']} bars with inconsistent OHLC")
    if q.get("bars", 0) < min_bars:
        out.append(f"only {q.get('bars')} bars (< {min_bars})")
    z = q.get("zero_spread_frac")
    if z is not None and z > 0.20:
        out.append(f"{z:.0%} of bars have spread 0: the cost model understates spread (stress x1.5 of ~0 is meaningless)")
    return out


def load_symbol(path: str, symbol: str, default_spread_pips: float = 1.0) -> SymbolData:
    raw = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in raw.columns]
    if missing:
        raise ValueError(f"{path}: missing columns {missing}")
    raw["time"] = pd.to_datetime(raw["time"])
    raw = raw.sort_values("time")
    n0 = len(raw)
    raw = raw.drop_duplicates(subset="time", keep="first")
    dups = n0 - len(raw)
    for k in ("open", "high", "low", "close"):
        raw[k] = pd.to_numeric(raw[k], errors="coerce")
    bad_nan = int(raw[["open", "high", "low", "close"]].isna().any(axis=1).sum())
    raw = raw.dropna(subset=["open", "high", "low", "close"])
    nonpos = int((raw[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())
    raw = raw[(raw[["open", "high", "low", "close"]] > 0).all(axis=1)]
    if "spread_pips" not in raw.columns:
        raw["spread_pips"] = default_spread_pips
    raw["spread_pips"] = pd.to_numeric(raw["spread_pips"], errors="coerce").fillna(default_spread_pips).clip(lower=0.0)
    if "volume" not in raw.columns:
        raw["volume"] = 0.0
    bad_ohlc = int(((raw["high"] < raw[["open", "close"]].max(axis=1) - 1e-12)
                    | (raw["low"] > raw[["open", "close"]].min(axis=1) + 1e-12)).sum())
    df = raw.set_index("time")[["open", "high", "low", "close", "volume", "spread_pips"]]
    gaps = df.index.to_series().diff().dt.total_seconds().div(3600.0)
    sd = SymbolData(symbol, df).refresh()
    sd.quality = {
        "bars": int(len(df)), "first": str(df.index[0]) if len(df) else None, "last": str(df.index[-1]) if len(df) else None,
        "duplicates_dropped": int(dups), "nan_rows_dropped": bad_nan, "nonpositive_rows_dropped": nonpos,
        "inconsistent_ohlc_bars": bad_ohlc, "max_gap_hours": float(gaps.max()) if len(gaps) > 1 else 0.0,
        "median_spread_pips": float(df["spread_pips"].median()) if len(df) else None,
    }
    sd.quality.update(_spread_and_density(df))
    return sd


def data_path(data_dir: str, symbol: str, timeframe: str = "H1") -> str:
    return os.path.join(data_dir, f"{symbol}_{timeframe}.csv")


def _attach_pip_values(datasets: Dict[str, SymbolData]) -> None:
    for sym, sd in datasets.items():
        quote, base = sym[3:6].upper(), sym[:3].upper()
        rate = None
        if quote != "USD" and base != "USD":
            for other_sym, inv in ((f"{quote}USD", False), (f"USD{quote}", True)):
                if other_sym in datasets:
                    s = datasets[other_sym].df["close"].reindex(sd.df.index, method="ffill")
                    arr = s.to_numpy(float)
                    if np.isnan(arr).any():
                        arr = pd.Series(arr).bfill().to_numpy()
                    rate = 1.0 / arr if inv else arr
                    break
            if rate is None:
                sd.quality["pip_value_note"] = f"no {quote}USD/USD{quote} series loaded: approximated"
        sd.pip_value = pip_value_per_lot(sym, sd.c, rate)


def load_dataset(data_dir: str, symbols: Sequence[str], timeframe: str = "H1",
                 start: Optional[str] = None, end: Optional[str] = None,
                 default_spread_pips: float = 1.0) -> Dict[str, SymbolData]:
    out: Dict[str, SymbolData] = {}
    for sym in symbols:
        p = data_path(data_dir, sym, timeframe)
        if not os.path.exists(p):
            raise FileNotFoundError(f"{p} not found (symbol {sym})")
        sd = load_symbol(p, sym, default_spread_pips)
        if start or end:
            df = sd.df
            if start:
                df = df.loc[df.index >= pd.Timestamp(start)]
            if end:
                df = df.loc[df.index < pd.Timestamp(end)]
            q = dict(sd.quality)
            sd = SymbolData(sym, df, quality=q).refresh()
            sd.quality.update({"bars": int(len(df)), "first": str(df.index[0]) if len(df) else None,
                               "last": str(df.index[-1]) if len(df) else None})
            sd.quality.update(_spread_and_density(df))
        out[sym] = sd
    _attach_pip_values(out)
    return out


def fingerprint(data_dir: str, symbols: Sequence[str], timeframe: str = "H1") -> Dict[str, Dict[str, object]]:
    fp = {}
    for sym in symbols:
        p = data_path(data_dir, sym, timeframe)
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        fp[sym] = {"sha256": h.hexdigest(), "bytes": os.path.getsize(p)}
    return fp


def fingerprint_digest(fp: Dict[str, Dict[str, object]]) -> str:
    h = hashlib.sha256()
    for sym in sorted(fp):
        h.update(f"{sym}:{fp[sym]['sha256']}\n".encode())
    return h.hexdigest()


def sealed(datasets: Dict[str, SymbolData], ts: pd.Timestamp) -> Dict[str, SymbolData]:
    return {k: v.until(ts) for k, v in datasets.items()}
