"""Bar-level trade simulator with the same cost conventions as the project's replay backtester.

Conventions (documented limitations in docs/METHODOLOGY.md):
  * Signal on CLOSED bar t -> entry at OPEN of bar t+1 (long at ask = open + spread, short at bid = open).
  * OHLC are BID prices. Long exits trigger on bid; short exits trigger on ask (= bid + that bar's spread).
  * SL/TP are placed around the bid open of the entry bar. SL fills at the worse of SL and the bar open (gaps);
    TP fills at the TP price (no price improvement). SL+TP in one bar: 'adverse' (SL first, default) or 'ohlc' path.
  * Time stop exits at the close of the last allowed bar. One position per symbol; no swap, no slippage.
  * Commission = commission_per_lot (round turn) converted to pips with the entry-bar pip value.
  * Trades cut short by the end of the (possibly sealed) data are marked DATA_END and dropped by callers.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from .data import SymbolData

REASON_SL, REASON_TP, REASON_TIME, REASON_DATA_END = 0, 1, 2, 3
REASON_NAMES = {0: "SL", 1: "TP", 2: "TIME", 3: "DATA_END"}


@dataclass(frozen=True)
class ExitSpec:
    sl_atr: float
    tp_atr: Optional[float]
    max_hold: int
    atr_period: int = 14

    def validate(self):
        if not (self.sl_atr and self.sl_atr > 0):
            raise ValueError("sl_atr must be > 0")
        if self.tp_atr is not None and self.tp_atr <= 0:
            raise ValueError("tp_atr must be > 0 or None")
        if self.max_hold < 1:
            raise ValueError("max_hold must be >= 1")


@dataclass(frozen=True)
class CostConfig:
    commission_per_lot: float = 7.0   # USD, round turn, per 1.0 lot (same convention as replay --commission-per-lot)
    lot: float = 0.10
    max_spread_pips: float = 5.0      # skip entries when the entry bar's spread exceeds this (after spread_mult)
    spread_mult: float = 1.0
    commission_mult: float = 1.0
    intrabar: str = "adverse"         # adverse | ohlc


_EMPTY_KEYS = ("sig_bar", "entry_bar", "exit_bar", "direction", "entry_ns", "exit_ns",
               "sl_pips", "px_pips", "spread_pips", "comm_pips", "net_pips", "r", "usd", "reason")


def _empty() -> Dict[str, np.ndarray]:
    return {k: np.empty(0, dtype=np.int64 if k in ("sig_bar", "entry_bar", "exit_bar", "direction", "entry_ns", "exit_ns", "reason") else float)
            for k in _EMPTY_KEYS}


def _tie_first(direction: int, o: float, c: float, policy: str) -> str:
    """Which level is hit first when SL and TP are both touched inside the same bar."""
    if policy == "adverse":
        return "SL"
    bullish = c >= o   # path O->L->H->C
    if direction > 0:
        return "SL" if bullish else "TP"
    return "TP" if bullish else "SL"


def simulate_symbol(sd: SymbolData, atr: np.ndarray, sig_bar: np.ndarray, sig_dir: np.ndarray,
                    exit_: ExitSpec, cost: CostConfig) -> Dict[str, np.ndarray]:
    n = sd.n
    if len(sig_bar) == 0 or n < 3:
        return _empty()
    o, h, l, c = sd.o, sd.h, sd.l, sd.c
    sp = sd.spread_price * cost.spread_mult
    sp_pips = sd.spread_pips * cost.spread_mult
    pip = sd.pip
    pv = sd.pip_value
    ns = sd.times_ns
    order = np.argsort(sig_bar, kind="stable")
    busy = -1
    rows: List[tuple] = []
    max_hold = int(exit_.max_hold)
    tp_mult = exit_.tp_atr
    for j in order:
        t = int(sig_bar[j])
        e = t + 1
        if e >= n or e <= busy:
            continue
        a = atr[t]
        if not (a > 0.0):
            continue
        if sp_pips[e] > cost.max_spread_pips:
            continue
        d = 1 if sig_dir[j] > 0 else -1
        sl_dist = exit_.sl_atr * a
        end = min(n, e + max_hold)
        ref = o[e]
        wl, wh, ws = l[e:end], h[e:end], sp[e:end]
        if d > 0:
            sl = ref - sl_dist
            sl_hit = wl <= sl
            if tp_mult is not None:
                tp = ref + tp_mult * a
                tp_hit = wh >= tp
        else:
            sl = ref + sl_dist
            sl_hit = (wh + ws) >= sl
            if tp_mult is not None:
                tp = ref - tp_mult * a
                tp_hit = (wl + ws) <= tp
        i_sl = int(sl_hit.argmax()) if sl_hit.any() else -1
        i_tp = -1
        if tp_mult is not None:
            i_tp = int(tp_hit.argmax()) if tp_hit.any() else -1
        reason = None
        k = -1
        if i_sl >= 0 and (i_tp < 0 or i_sl < i_tp):
            reason, k = REASON_SL, e + i_sl
        elif i_tp >= 0 and (i_sl < 0 or i_tp < i_sl):
            reason, k = REASON_TP, e + i_tp
        elif i_sl >= 0 and i_tp >= 0:   # same bar
            kk = e + i_sl
            first = _tie_first(d, o[kk], c[kk], cost.intrabar)
            reason, k = (REASON_SL if first == "SL" else REASON_TP), kk
        if reason is None:
            k = end - 1
            reason = REASON_DATA_END if (end == n and e + max_hold > n) else REASON_TIME
        # entry fill
        entry_fill = ref + sp[e] if d > 0 else ref
        # exit fill
        if reason == REASON_SL:
            exit_fill = min(sl, o[k]) if d > 0 else max(sl, o[k] + sp[k])
        elif reason == REASON_TP:
            exit_fill = tp
        else:
            exit_fill = c[k] if d > 0 else c[k] + sp[k]
        px_pips = ((exit_fill - entry_fill) if d > 0 else (entry_fill - exit_fill)) / pip
        spread_paid = sp_pips[e] if d > 0 else sp_pips[k]
        comm_pips = cost.commission_per_lot * cost.commission_mult / pv[e]
        net_pips = px_pips - comm_pips
        sl_pips = sl_dist / pip
        rows.append((t, e, k, d, ns[e], ns[k], sl_pips, px_pips, spread_paid, comm_pips, net_pips,
                     net_pips / sl_pips, net_pips * pv[e] * cost.lot, reason))
        busy = k
    if not rows:
        return _empty()
    arr = list(zip(*rows))
    out = {}
    for key, col in zip(_EMPTY_KEYS, arr):
        out[key] = np.asarray(col, dtype=np.int64 if key in ("sig_bar", "entry_bar", "exit_bar", "direction", "entry_ns", "exit_ns", "reason") else float)
    return out


def concat_trades(parts: List[Dict[str, np.ndarray]], symbol_ids: List[int]) -> Dict[str, np.ndarray]:
    keys = list(_EMPTY_KEYS)
    out = {k: np.concatenate([p[k] for p in parts]) if parts else _empty()[k] for k in keys}
    out["sym"] = np.concatenate([np.full(len(p["r"]), sid, dtype=np.int64) for p, sid in zip(parts, symbol_ids)]) \
        if parts else np.empty(0, dtype=np.int64)
    order = np.argsort(out["entry_ns"], kind="stable")
    return {k: v[order] for k, v in out.items()}


def drop_data_end(tr: Dict[str, np.ndarray]) -> tuple[Dict[str, np.ndarray], int]:
    keep = tr["reason"] != REASON_DATA_END
    return {k: v[keep] for k, v in tr.items()}, int((~keep).sum())
