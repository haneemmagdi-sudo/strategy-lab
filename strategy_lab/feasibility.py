"""Feasibility check BEFORE locking a hypothesis (v1.1).

R1 lesson: two of six hypotheses (H005/H006) could never reach the sample criteria because the regime filter left
too few trades, and that was only discovered after locking. This module answers "can this hypothesis even
reach the gates?" using ONLY counts, on the sealed development data (the holdout is physically absent):
  * trades per segment (IS / OOS / DEV) and per symbol, after regime filter and one-position-per-symbol
  * raw signals per trend-regime state
  * expected trades per fold, permutation resolution vs the adjusted alpha, shift-null resolution
  * a heuristic minimum detectable mean net R per trade
It never prints, stores or returns any trade return (r, gross_r, pips, USD), win rates or exit mix.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np

from . import __version__
from .data import load_dataset, sealed
from .hypothesis import Hypothesis
from .pipeline import prepare, run
from .splits import compute_segments, fold_edges_ns
from .strategy import get_strategy

SIGMA_R_HEURISTIC = 1.2      # per-trade std of R observed in R1 (H1, ATR exits); trailing exits may be larger
Z_DETECT = 2.8               # ~ alpha 0.05 two-sided with 80% power


def feasibility(h: Hypothesis, data_dir: str, family_size_after_lock: int, permutations: int = 1000) -> Dict[str, object]:
    c = h.criteria
    datasets = load_dataset(data_dir, h.symbols, h.timeframe, h.start or None, h.end or None)
    seg = compute_segments(datasets, h.is_frac, h.oos_frac, h.holdout_frac)
    t0, t_oos, t_hold, _ = seg.ns()
    dev = sealed(datasets, seg.t_hold)
    strat = get_strategy(h.strategy)
    prepared = prepare(dev, strat, h.params, h.regime)
    tr = run(prepared, h.costs)
    tr.pop("_dropped_data_end", None)
    e = tr["entry_ns"]
    in_is = (e >= t0) & (e < t_oos)
    in_oos = (e >= t_oos) & (e < t_hold)
    n_is, n_oos = int(in_is.sum()), int(in_oos.sum())
    per_symbol = {}
    for i, sym in enumerate(prepared.symbols):
        m = tr["sym"] == i
        per_symbol[sym] = {"bars_dev": int(prepared.preps[i].sd.n), "trades_IS": int((m & in_is).sum()),
                           "trades_OOS": int((m & in_oos).sum()),
                           "first": str(prepared.preps[i].sd.df.index[0]) if prepared.preps[i].sd.n else None}
    names = {0: "UNKNOWN", 1: "RANGE", 2: "MIXED", 3: "TREND"}
    sig_by_state = {v: 0 for v in names.values()}
    for p in prepared.preps:
        for b in p.bars:
            if b >= prepared.warmup and b < p.sd.n - 1:
                sig_by_state[names[int(p.trend[b])]] += 1
    n_dev = n_is + n_oos
    n_folds = h.folds
    per_fold = n_dev / n_folds if n_folds else 0.0
    alpha_adj = c.alpha / max(1, family_size_after_lock)
    min_p = 1.0 / (1 + permutations)
    need_perm = math.ceil(1.0 / alpha_adj - 1) if alpha_adj > 0 else None
    min_bars = min(p.sd.n for p in prepared.preps)
    detect = (Z_DETECT * SIGMA_R_HEURISTIC / math.sqrt(n_dev)) if n_dev > 0 else None
    checks: List[Dict[str, object]] = [
        {"id": "S1", "name": "trades in IS", "value": n_is, "need": c.min_trades_is, "ok": n_is >= c.min_trades_is},
        {"id": "S2", "name": "trades in OOS", "value": n_oos, "need": c.min_trades_oos, "ok": n_oos >= c.min_trades_oos},
        {"id": "P1", "name": "expected trades per fold (valid fold needs min_trades_fold; >= min_valid_folds folds)",
         "value": round(per_fold, 1), "need": c.min_trades_fold, "ok": per_fold >= c.min_trades_fold},
        {"id": "N0", "name": f"permutations={permutations} resolve alpha_adj={alpha_adj:.4f} (family size {family_size_after_lock})",
         "value": round(min_p, 6), "need": round(alpha_adj, 6), "ok": min_p <= alpha_adj,
         "hint": f"use --permutations >= {need_perm}" if (need_perm and min_p > alpha_adj) else ""},
        {"id": "N-shift", "name": "history long enough for the shift null (needs > 1000 bars per symbol)",
         "value": min_bars, "need": 1000, "ok": min_bars > 1000,
         "hint": ("short history: " + ", ".join(f"{p.sd.symbol}={p.sd.n}" for p in prepared.preps if p.sd.n <= 1000)
                  if min_bars <= 1000 else "")},
    ]
    holdout_expected = int(round(n_dev * h.holdout_frac / max(1e-9, (h.is_frac + h.oos_frac))))
    checks.append({"id": "H1", "name": "expected trades in HOLDOUT (scaled from DEV)", "value": holdout_expected,
                   "need": c.min_trades_holdout, "ok": holdout_expected >= c.min_trades_holdout})
    verdict = "FEASIBLE" if all(x["ok"] for x in checks) else "INFEASIBLE_AS_DESIGNED"
    return {"phase": "feasibility", "tool_version": __version__, "hypothesis": h.normalized(), "hash": h.hash(),
            "verdict": verdict, "segments": seg.describe(), "family_size_after_lock": family_size_after_lock,
            "alpha_adj": alpha_adj, "trades": {"IS": n_is, "OOS": n_oos, "DEV": n_dev}, "per_symbol": per_symbol,
            "raw_signals_by_trend_state": sig_by_state, "folds": n_folds,
            "min_detectable_mean_r_heuristic": detect,
            "heuristic_note": f"{Z_DETECT} x sigma_R({SIGMA_R_HEURISTIC}) / sqrt(n_DEV): a rough guide only; trades are "
                              "clustered in time so the true detectable edge is larger.",
            "checks": checks, "leak_note": "counts only: no returns, win rates or exit mix are computed or stored"}


def to_markdown(res: Dict[str, object]) -> str:
    hyp = res["hypothesis"]
    L = [f"# FEASIBILITY: {hyp['id']} -> **{res['verdict']}**", "",
         f"- hash `{res['hash']}` | tool v{res['tool_version']} | family `{hyp['family']}` size if locked now: {res['family_size_after_lock']}",
         f"- strategy `{hyp['strategy']['name']}` {hyp['strategy']['params']}",
         f"- segments: start {res['segments']['start']} | OOS {res['segments']['oos_start']} | HOLDOUT (sealed) {res['segments']['holdout_start']}",
         f"- {res['leak_note']}", "", "## Checks", "| id | check | value | need | ok |", "|---|---|---|---|---|"]
    for c in res["checks"]:
        L.append(f"| {c['id']} | {c['name']} | {c['value']} | {c['need']} | {'OK' if c['ok'] else 'NO'} {c.get('hint', '')} |")
    L += ["", "## Trades", f"IS {res['trades']['IS']} | OOS {res['trades']['OOS']} | DEV {res['trades']['DEV']}", "",
          "| symbol | dev bars | first bar | trades IS | trades OOS |", "|---|---|---|---|---|"]
    for s, v in res["per_symbol"].items():
        L.append(f"| {s} | {v['bars_dev']} | {v['first']} | {v['trades_IS']} | {v['trades_OOS']} |")
    L += ["", "## Raw signals by trend state (informational)",
          ", ".join(f"{k}: {v}" for k, v in res["raw_signals_by_trend_state"].items()), "",
          f"Minimum detectable mean net R/trade (heuristic): {res['min_detectable_mean_r_heuristic']:.3f}" if res["min_detectable_mean_r_heuristic"] else "",
          res["heuristic_note"], ""]
    return "\n".join(L)
