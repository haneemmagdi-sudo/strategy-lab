"""Orchestration of Gate A: development run (IS/OOS, sealed holdout) and the one-shot holdout run."""
from __future__ import annotations

import json
import os
from dataclasses import replace
from typing import Dict, List

import numpy as np

from . import __version__, registry
from .causality import check_causality
from .data import load_dataset, sealed
from .engine import REASON_NAMES
from .hypothesis import Hypothesis
from .montecarlo import monte_carlo
from .nulls import null_distribution, summarize, window_mean_r
from .pipeline import prepare, run
from .robustness import fold_stability, perturbation_report, stress_report
from .splits import compute_segments, fold_edges_ns
from .stats import metrics
from .strategy import get_strategy

HOUR_NS = 3600 * 10**9


def _crit(cid: str, kind: str, name: str, value, op: str, threshold, passed: bool, note: str = "") -> Dict[str, object]:
    return {"id": cid, "kind": kind, "name": name, "value": value, "op": op, "threshold": threshold,
            "passed": bool(passed), "note": note}


def _seg_metrics(tr: Dict[str, np.ndarray], lo: int, hi: int) -> Dict[str, object]:
    m = (tr["entry_ns"] >= lo) & (tr["entry_ns"] < hi)
    return metrics(tr["r"][m], tr["usd"][m], tr["entry_ns"][m], tr["gross_r"][m], tr["cost_r"][m], tr["hold_bars"][m])


def _breakdowns(tr: Dict[str, np.ndarray], prepared, lo: int, hi: int) -> Dict[str, object]:
    m = (tr["entry_ns"] >= lo) & (tr["entry_ns"] < hi)
    out: Dict[str, object] = {}
    if not m.any():
        return out
    sym, r, usd, d = tr["sym"][m], tr["r"][m], tr["usd"][m], tr["direction"][m]
    out["by_symbol"] = {prepared.symbols[i]: {"n": int((sym == i).sum()), "mean_r": float(r[sym == i].mean()),
                                              "net_usd": float(usd[sym == i].sum())} for i in np.unique(sym)}
    out["by_direction"] = {("LONG" if v > 0 else "SHORT"): {"n": int((d == v).sum()), "mean_r": float(r[d == v].mean())}
                           for v in (1, -1) if (d == v).any()}
    reasons = tr["reason"][m]
    out["by_exit"] = {REASON_NAMES[int(v)]: {"n": int((reasons == v).sum()), "mean_r": float(r[reasons == v].mean())}
                      for v in np.unique(reasons)}
    tl = np.array([prepared.preps[s].trend[b] for s, b in zip(sym, tr["sig_bar"][m])])
    names = {0: "UNKNOWN", 1: "RANGE", 2: "MIXED", 3: "TREND"}
    out["by_trend_state"] = {names[int(v)]: {"n": int((tl == v).sum()), "mean_r": float(r[tl == v].mean())}
                             for v in np.unique(tl)}
    return out


def _data_summary(datasets) -> Dict[str, object]:
    return {s: sd.quality for s, sd in datasets.items()}


def _common(h: Hypothesis, data_dir: str, root: str):
    datasets = load_dataset(data_dir, h.symbols, h.timeframe, h.start or None, h.end or None)
    seg = compute_segments(datasets, h.is_frac, h.oos_frac, h.holdout_frac)
    strat = get_strategy(h.strategy)
    n_family = max(1, registry.family_size(root, h.family))
    alpha_adj = h.criteria.alpha / n_family
    return datasets, seg, strat, n_family, alpha_adj


def run_dev(h: Hypothesis, data_dir: str, root: str, permutations: int, seed: int, rerun: bool = False) -> Dict[str, object]:
    c = h.criteria
    datasets, seg, strat, n_family, alpha_adj = _common(h, data_dir, root)
    prior = registry.find(root, "dev_run", h.id, h.hash())
    if prior and not rerun:
        raise RuntimeError(f"A dev run for {h.id} (same hash) already exists. Re-running to chase a pass is "
                           f"selection bias; use --rerun only for engineering reasons (it is logged).")
    t0, t_oos, t_hold, t_end = seg.ns()
    dev = sealed(datasets, seg.t_hold)                      # the holdout is physically absent from this run
    prepared = prepare(dev, strat, h.params, h.regime)
    tr = run(prepared, h.costs)
    dropped = int(tr.pop("_dropped_data_end")[0])
    windows = {"IS": (t0, t_oos), "OOS": (t_oos, t_hold), "DEV": (t0, t_hold)}
    mets = {k: _seg_metrics(tr, lo, hi) for k, (lo, hi) in windows.items()}
    obs = {k: window_mean_r(tr, lo, hi)[0] for k, (lo, hi) in windows.items()}
    nulls = {}
    for kind in ("shift", "flip"):
        dist = null_distribution(prepared, h.costs, windows, kind, permutations, seed + (0 if kind == "shift" else 7919))
        nulls[kind] = {k: summarize(obs[k], dist[k]) for k in windows}
        nulls[kind]["median_trades_DEV"] = float(np.median(dist["DEV__n"])) if permutations else None
    edges = fold_edges_ns(seg, h.folds)
    dev_mask = (tr["entry_ns"] >= t0) & (tr["entry_ns"] < t_hold)
    tr_dev = {k: v[dev_mask] for k, v in tr.items()}
    folds = fold_stability(tr_dev, edges, c.min_trades_fold)
    perturb = perturbation_report(dev, strat, h.params, h.regime, h.costs, t0, t_hold, c.perturb_pct, c.min_trades_fold)
    stress = stress_report(dev, strat, h.params, h.regime, h.costs, t0, t_hold, c.stress_spread_mult, c.stress_commission_mult)
    mc = monte_carlo(tr_dev["r"], c.risk_per_trade_pct, seed=seed, dd_limit_pct=c.max_dd_pct_p95)
    causal = check_causality(strat, next(iter(dev.values())).df, h.params)

    # ---- criteria -------------------------------------------------------------------------------
    cr: List[Dict[str, object]] = []
    cr.append(_crit("S1", "sample", "trades in IS", mets["IS"]["n"], ">=", c.min_trades_is, mets["IS"]["n"] >= c.min_trades_is))
    cr.append(_crit("S2", "sample", "trades in OOS", mets["OOS"]["n"], ">=", c.min_trades_oos, mets["OOS"]["n"] >= c.min_trades_oos))
    for k, cid in (("IS", "E1"), ("OOS", "E2")):
        v = mets[k]["mean_r"]
        cr.append(_crit(cid, "edge", f"net expectancy R/trade ({k})", v, ">", c.min_expectancy_r,
                        v is not None and v > c.min_expectancy_r))
    t = mets["DEV"]["cluster_t"]
    cr.append(_crit("E3", "edge", "cluster-robust t of net R (DEV, weekly clusters)", t, ">=", c.min_cluster_t,
                    t is not None and t >= c.min_cluster_t))
    min_p = 1.0 / (1 + permutations)
    cr.append(_crit("N0", "null", "permutations resolve alpha_adj (1/(B+1) <= alpha_adj)", round(min_p, 6), "<=",
                    round(alpha_adj, 6), min_p <= alpha_adj,
                    f"alpha={c.alpha}, family '{h.family}' size={n_family}"))
    for kind, cid in (("shift", "N1"), ("flip", "N2")):
        p = nulls[kind]["DEV"]["p_value"]
        cr.append(_crit(cid, "null", f"{kind}-null p-value (DEV mean R)", p, "<=", round(alpha_adj, 6),
                        p is not None and p <= alpha_adj))
    cr.append(_crit("P1", "robust", f"folds with positive net R (>= {c.min_valid_folds} valid folds)",
                    folds["frac_positive"], ">=", c.min_fold_positive_frac,
                    folds["valid_folds"] >= c.min_valid_folds and folds["frac_positive"] >= c.min_fold_positive_frac,
                    f"valid folds={folds['valid_folds']}/{h.folds}"))
    cr.append(_crit("P2", "robust", f"parameter perturbations (+/-{int(c.perturb_pct*100)}%) with positive net R",
                    perturb["frac_positive"], ">=", c.min_perturb_positive_frac,
                    perturb["frac_positive"] >= c.min_perturb_positive_frac))
    sm = stress["mean_r"]
    cr.append(_crit("P3", "robust", f"net R under cost stress (spread x{c.stress_spread_mult}, commission x{c.stress_commission_mult})",
                    sm, ">", c.min_expectancy_r, sm is not None and sm > c.min_expectancy_r))
    ddv = mc.get("dd_p95_worst")
    cr.append(_crit("M1", "risk", f"Monte Carlo p95 max drawdown % at {c.risk_per_trade_pct}% risk/trade",
                    ddv, "<=", c.max_dd_pct_p95, ddv is not None and ddv <= c.max_dd_pct_p95))
    cr.append(_crit("C1", "integrity", "causality (no look-ahead in signals)", causal["ok"], "==", True, causal["ok"]))
    if any((not x["passed"]) and x["kind"] == "sample" for x in cr):
        verdict = "INSUFFICIENT_SAMPLE"
    elif all(x["passed"] for x in cr):
        verdict = "PASS_DEV"
    else:
        verdict = "FAIL_DEV"

    result = {
        "phase": "dev", "verdict": verdict, "hypothesis": h.normalized(), "hash": h.hash(), "tool_version": __version__,
        "seed": seed, "permutations": permutations, "alpha": c.alpha, "alpha_adj": alpha_adj, "family_size": n_family,
        "prior_dev_runs": len(prior), "rerun": bool(rerun),
        "segments": seg.describe(), "data_quality": _data_summary(datasets), "dropped_data_end_trades": dropped,
        "metrics": mets, "nulls": nulls, "folds": folds, "perturbation": perturb, "stress": stress, "monte_carlo": mc,
        "causality": causal, "criteria": cr,
        "breakdown_informational": _breakdowns(tr, prepared, t0, t_hold),
    }
    return result


def run_holdout(h: Hypothesis, data_dir: str, root: str, permutations: int, seed: int) -> Dict[str, object]:
    c = h.criteria
    dev_events = [e for e in registry.find(root, "dev_run", h.id, h.hash()) if e.get("verdict") == "PASS_DEV"]
    if not dev_events:
        raise RuntimeError("No PASS_DEV run is recorded for this exact hypothesis hash: the holdout stays sealed.")
    if registry.find(root, "holdout_run", h.id, h.hash()):
        raise RuntimeError("The holdout for this hypothesis hash was already used. It can be used exactly once; "
                           "register a new hypothesis id/version (it will be a new test on new evidence).")
    datasets, seg, strat, n_family, alpha_adj = _common(h, data_dir, root)
    t0, t_oos, t_hold, t_end = seg.ns()
    prepared = prepare(datasets, strat, h.params, h.regime)
    tr = run(prepared, h.costs)
    dropped = int(tr.pop("_dropped_data_end")[0])
    win = {"HOLDOUT": (t_hold, t_end + 1)}
    mt = _seg_metrics(tr, *win["HOLDOUT"])
    obs = window_mean_r(tr, *win["HOLDOUT"])[0]
    nulls = {}
    for kind in ("shift", "flip"):
        dist = null_distribution(prepared, h.costs, win, kind, permutations, seed + (0 if kind == "shift" else 7919))
        nulls[kind] = summarize(obs, dist["HOLDOUT"])
    stress = stress_report(datasets, strat, h.params, h.regime, h.costs, *win["HOLDOUT"],
                           c.stress_spread_mult, c.stress_commission_mult)
    mc = monte_carlo(tr["r"][(tr["entry_ns"] >= t_hold)], c.risk_per_trade_pct, seed=seed, dd_limit_pct=c.max_dd_pct_p95)
    cr = [_crit("H1", "sample", "trades in HOLDOUT", mt["n"], ">=", c.min_trades_holdout, mt["n"] >= c.min_trades_holdout),
          _crit("H2", "edge", "net expectancy R/trade (HOLDOUT)", mt["mean_r"], ">", c.min_expectancy_r,
                mt["mean_r"] is not None and mt["mean_r"] > c.min_expectancy_r)]
    min_p = 1.0 / (1 + permutations)
    cr.append(_crit("H0", "null", "permutations resolve holdout_alpha", round(min_p, 6), "<=", c.holdout_alpha, min_p <= c.holdout_alpha))
    for kind, cid in (("shift", "H3"), ("flip", "H4")):
        p = nulls[kind]["p_value"]
        cr.append(_crit(cid, "null", f"{kind}-null p-value (HOLDOUT mean R)", p, "<=", c.holdout_alpha,
                        p is not None and p <= c.holdout_alpha))
    sm = stress["mean_r"]
    cr.append(_crit("H5", "robust", "net R under cost stress (HOLDOUT)", sm, ">", c.min_expectancy_r,
                    sm is not None and sm > c.min_expectancy_r))
    if any((not x["passed"]) and x["kind"] == "sample" for x in cr):
        verdict = "INSUFFICIENT_SAMPLE_HOLDOUT"
    elif all(x["passed"] for x in cr):
        verdict = "PASS_HOLDOUT"
    else:
        verdict = "FAIL_HOLDOUT"
    return {"phase": "holdout", "verdict": verdict, "hypothesis": h.normalized(), "hash": h.hash(),
            "tool_version": __version__, "seed": seed, "permutations": permutations, "holdout_alpha": c.holdout_alpha,
            "segments": seg.describe(), "data_quality": _data_summary(datasets), "dropped_data_end_trades": dropped,
            "metrics": {"HOLDOUT": mt}, "nulls": nulls, "stress": stress, "monte_carlo": mc, "criteria": cr,
            "breakdown_informational": _breakdowns(tr, prepared, *win["HOLDOUT"]),
            "dev_run_ref": dev_events[-1].get("report_path")}
