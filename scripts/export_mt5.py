"""Export OHLC + spread from a running MetaTrader 5 terminal into the lab's CSV format (v1.1).

Why a separate exporter: the project's replay exporter is H1-only. The lab needs D1 history (10-15 years) to test
slow strategies with enough trades. This script only READS from the terminal and writes CSVs into --out-dir
(outside the git repos). It never trades.

  python scripts/export_mt5.py --timeframe D1 --years 15 --out-dir F:\\config\\_lab_data\\d1 --symbols EURUSD,USDJPY
  python scripts/export_mt5.py --timeframe H1 --years 3  --out-dir F:\\config\\_lab_data\\h1 --symbols USDCAD

Output per symbol: {SYMBOL}_{TF}.csv with columns time,open,high,low,close,volume,spread_pips (OHLC are BID, time is
broker server time, naive) + symbol_info.json (swap, point, digits, contract size) + export_meta.json.

The newest bar is dropped by default because it may still be forming (--keep-last-bar disables this).
Exports are NOT reproducible later (new bars appear every day): once a hypothesis is locked on an export, never re-export
into the same folder; keep a backup copy of the folder.

--min-spread-pips replaces recorded spreads below that floor (non-metal symbols only) when the broker records 0 for
many bars. The floor is written to export_meta.json; the data fingerprint covers the final CSV, so it is locked.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

TF_NAMES = ("D1", "H4", "H1")


def pip_size(symbol: str) -> float:
    s = symbol.upper()
    if "XAU" in s:
        return 0.1
    if "XAG" in s or "JPY" in s:
        return 0.01
    return 0.0001


def rates_to_frame(rates, point: float, symbol: str, min_spread_pips: float = 0.0) -> pd.DataFrame:
    """Pure conversion of MT5 rate records (structured array / list of dicts) to the lab CSV frame."""
    df = pd.DataFrame(rates)
    if df.empty:
        return pd.DataFrame(columns=["time", "open", "high", "low", "close", "volume", "spread_pips"])
    df["time"] = pd.to_datetime(df["time"], unit="s")          # MT5 returns broker-server time as epoch seconds
    vol = df["tick_volume"] if "tick_volume" in df.columns else df.get("volume", 0.0)
    pip = pip_size(symbol)
    sp = df["spread"].astype(float) * float(point) / pip
    sp = sp.round(2)
    if min_spread_pips > 0 and "XAU" not in symbol.upper() and "XAG" not in symbol.upper():
        sp = sp.clip(lower=float(min_spread_pips))
    out = pd.DataFrame({"time": df["time"], "open": df["open"], "high": df["high"], "low": df["low"],
                        "close": df["close"], "volume": vol, "spread_pips": sp})
    out = out.drop_duplicates(subset="time", keep="first").sort_values("time")
    return out.reset_index(drop=True)


def drop_forming_bar(df: pd.DataFrame) -> pd.DataFrame:
    """The newest bar returned by the terminal may still be forming (incomplete OHLC). Always drop it."""
    return df.iloc[:-1].reset_index(drop=True) if len(df) else df


def _fetch(mt5, symbol: str, tf, start: datetime, end: datetime, retries: int = 6):
    last = 0
    for i in range(retries):
        rates = mt5.copy_rates_range(symbol, tf, start, end)
        n = 0 if rates is None else len(rates)
        # history may still be downloading from the broker: retry until the count stops growing
        if n > 0 and n == last:
            return rates
        last = n
        time.sleep(1.5 + i)
    return rates


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--timeframe", choices=TF_NAMES, required=True)
    ap.add_argument("--symbols", required=True, help="comma separated, broker symbol names without suffix")
    ap.add_argument("--years", type=float, default=15.0)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--suffix", default="", help="broker symbol suffix, e.g. .m (file names stay suffix-free)")
    ap.add_argument("--min-spread-pips", type=float, default=0.0)
    ap.add_argument("--keep-last-bar", action="store_true", help="do NOT drop the newest (possibly still forming) bar")
    a = ap.parse_args(argv)
    try:
        import MetaTrader5 as mt5  # type: ignore
    except ImportError:
        print("ERROR: pip install MetaTrader5 (Windows only) and keep the MT5 terminal open and logged in", file=sys.stderr)
        return 2
    if not mt5.initialize():
        print(f"ERROR: mt5.initialize failed: {mt5.last_error()}", file=sys.stderr)
        return 2
    tf = {"D1": mt5.TIMEFRAME_D1, "H4": mt5.TIMEFRAME_H4, "H1": mt5.TIMEFRAME_H1}[a.timeframe]
    os.makedirs(a.out_dir, exist_ok=True)
    end = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(days=2)
    start = end - timedelta(days=int(365.25 * a.years) + 2)
    info, meta, rc = {}, {"timeframe": a.timeframe, "years": a.years, "min_spread_pips": a.min_spread_pips,
                          "exported_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "symbols": {}}, 0
    try:
        for sym in [s.strip() for s in a.symbols.split(",") if s.strip()]:
            bsym = sym + a.suffix
            mt5.symbol_select(bsym, True)
            si = mt5.symbol_info(bsym)
            if si is None:
                print(f"[MISSING] {bsym}: not offered by this broker")
                rc = 1
                continue
            rates = _fetch(mt5, bsym, tf, start, end)
            if rates is None or len(rates) == 0:
                print(f"[EMPTY] {bsym}: no rates returned ({mt5.last_error()})")
                rc = 1
                continue
            df = rates_to_frame(rates, si.point, sym, a.min_spread_pips)
            if not a.keep_last_bar:
                df = drop_forming_bar(df)
            path = os.path.join(a.out_dir, f"{sym}_{a.timeframe}.csv")
            df.to_csv(path, index=False)
            info[sym] = {"point": si.point, "digits": si.digits, "contract_size": si.trade_contract_size,
                         "swap_long": si.swap_long, "swap_short": si.swap_short, "swap_mode": si.swap_mode,
                         "spread_float": bool(si.spread_float), "currency_profit": si.currency_profit}
            zero = float((df["spread_pips"] <= 0).mean())
            meta["symbols"][sym] = {"bars": int(len(df)), "first": str(df["time"].iloc[0]), "last": str(df["time"].iloc[-1]),
                                    "zero_spread_frac": zero}
            print(f"[ok] {sym:8s} {len(df):6d} bars  {df['time'].iloc[0]} -> {df['time'].iloc[-1]}  zero-spread {zero:.0%}")
    finally:
        mt5.shutdown()
    with open(os.path.join(a.out_dir, "symbol_info.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    with open(os.path.join(a.out_dir, "export_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    return rc


if __name__ == "__main__":
    sys.exit(main())
