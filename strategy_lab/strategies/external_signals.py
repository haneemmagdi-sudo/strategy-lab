"""Signals produced OUTSIDE the lab (another program, another AI, a hand-built list), evaluated with the same
engine, costs, nulls and gates as built-in strategies.

CSV columns: symbol,time,direction     (direction: 1/-1 or long/short/buy/sell)
Params (all part of the locked hash):
  path             location of the CSV (resolved as given; if relative and missing, under $LAB_ROOT)
  signals_sha256   sha256 of the CSV bytes; verified at lock time and at every run
  attestation      free text from the author about how the signals were produced and why they are causal
  time_semantics   "signal_bar_open": time is the open time of the bar whose CLOSE triggered the signal
                   "entry_bar_open" : time is the open time of the bar the trade should be entered on
Honest limit: the lab cannot recompute external signals on truncated data, so criterion C1 only checks that an
attestation exists and the file hash matches. It is NOT a machine verification of causality; the report says so.
"""
from __future__ import annotations

import hashlib
import os
from functools import lru_cache
from typing import Dict, Optional

import numpy as np
import pandas as pd

from ..strategy import Strategy, pack, register

_DIR = {"1": 1, "-1": -1, "+1": 1, "long": 1, "short": -1, "buy": 1, "sell": -1}
MAX_UNMATCHED_FRAC = 0.05


def _resolve(path: str) -> str:
    if os.path.exists(path):
        return os.path.abspath(path)
    root = os.environ.get("LAB_ROOT")
    if root and os.path.exists(os.path.join(root, path)):
        return os.path.abspath(os.path.join(root, path))
    raise FileNotFoundError(f"external signals file not found: {path}")


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@lru_cache(maxsize=8)
def _load(abs_path: str, sha: str) -> pd.DataFrame:
    got = file_sha256(abs_path)
    if got != sha:
        raise RuntimeError(f"external signals sha256 mismatch: file {got[:12]}.. != locked {sha[:12]}..")
    raw = pd.read_csv(abs_path)
    for k in ("symbol", "time", "direction"):
        if k not in raw.columns:
            raise ValueError(f"{abs_path}: missing column '{k}'")
    raw["time"] = pd.to_datetime(raw["time"])
    d = raw["direction"].astype(str).str.strip().str.lower().map(_DIR)
    if d.isna().any():
        raise ValueError(f"{abs_path}: unknown direction values (use 1/-1 or long/short/buy/sell)")
    raw["direction"] = d.astype(int)
    raw["symbol"] = raw["symbol"].astype(str).str.upper().str.strip()
    return raw.sort_values(["symbol", "time"], kind="stable")


@register
class ExternalSignals(Strategy):
    name = "external_signals"
    description = "Entries read from an external CSV (symbol,time,direction); exits are the lab's ATR stop/target/time stop."
    default_params = {"path": "", "signals_sha256": "", "attestation": "", "time_semantics": "signal_bar_open",
                      "sl_atr": 2.0, "tp_atr": 0.0, "max_hold": 48, "atr_period": 14}
    perturbable = ("sl_atr", "max_hold")

    def warmup(self, params):
        return 50

    def validate_params(self, params):
        if not params["path"]:
            raise ValueError("external_signals: params.path is required")
        if params["time_semantics"] not in ("signal_bar_open", "entry_bar_open"):
            raise ValueError("time_semantics must be 'signal_bar_open' or 'entry_bar_open'")
        p = _resolve(str(params["path"]))
        if file_sha256(p) != params["signals_sha256"]:
            raise RuntimeError(f"signals_sha256 in the hypothesis does not match {p} (actual {file_sha256(p)})")
        if not str(params["attestation"]).strip():
            raise ValueError("external_signals: a non-empty attestation (how the signals were made, why causal) is required")

    def signals(self, df, params):
        sym = str(df.attrs.get("symbol", "")).upper()
        if not sym:
            raise RuntimeError("external_signals needs df.attrs['symbol'] (set by the lab data loader)")
        ext = _load(_resolve(str(params["path"])), str(params["signals_sha256"]))
        e = ext[ext["symbol"] == sym].drop_duplicates(subset="time", keep="first")
        if e.empty or df.empty:
            return pack(np.zeros(len(df), bool), np.zeros(len(df), bool))
        last = df.index[-1]
        t = e["time"]
        in_range = (t >= df.index[0]) & (t <= last)           # anything later than the (sealed) data is ignored
        e, t = e[in_range], t[in_range]
        pos = df.index.get_indexer(pd.DatetimeIndex(t))
        unmatched = int((pos < 0).sum())
        if len(t) and unmatched / len(t) > MAX_UNMATCHED_FRAC:
            raise RuntimeError(f"{sym}: {unmatched}/{len(t)} external signal times do not match any bar open "
                               f"(> {MAX_UNMATCHED_FRAC:.0%}); check timezone / timeframe / time_semantics")
        ok = pos >= 0
        pos, dirs = pos[ok], e["direction"].to_numpy()[ok]
        if params["time_semantics"] == "entry_bar_open":
            pos = pos - 1
            keep = pos >= 0
            pos, dirs = pos[keep], dirs[keep]
        lm = np.zeros(len(df), bool)
        sm = np.zeros(len(df), bool)
        lm[pos[dirs > 0]] = True
        sm[pos[dirs < 0]] = True
        return pack(lm, sm)

    def custom_causality(self, df, params) -> Optional[Dict[str, object]]:
        ok = bool(str(params["attestation"]).strip()) and bool(params["signals_sha256"])
        try:
            ok = ok and file_sha256(_resolve(str(params["path"]))) == params["signals_sha256"]
        except FileNotFoundError:
            ok = False
        return {"strategy": self.name, "cuts_checked": 0, "ok": bool(ok), "mismatches": [],
                "note": "NOT machine-verified: external signals cannot be recomputed on truncated data. "
                        "Pass = attestation present and file hash matches. Attestation: " + str(params["attestation"])[:300]}
