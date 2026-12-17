"""Parameter-perturbation and cost-stress tests, plus fold stability."""
from __future__ import annotations

from dataclasses import replace
from typing import Dict, List

import numpy as np

from .data import SymbolData
from .engine import CostConfig
from .pipeline import prepare, run
from .regimes import RegimeConfig
from .strategy import Strategy
from .stats import metrics


def perturbed_params(strategy: Strategy, params: Dict[str, object], pct: float) -> List[Dict[str, object]]:
    names = strategy.perturbable
    if names is None:
        names = tuple(k for k, v in params.items() if isinstance(v, (int, float)) and not isinstance(v, bool))
    out = []
    for k in names:
        base = params[k]
        if base is None or isinstance(base, bool):
            continue
        for f in (1.0 - pct, 1.0 + pct):
            nv = base * f
            if isinstance(base, int):
                nv = max(1, int(round(nv)))
                if nv == base:
                    nv = base + (1 if f > 1 else -1)
                    nv = max(1, nv)
            else:
                nv = float(nv)
            p = dict(params)
            p[k] = nv
            out.append({"param": k, "factor": f, "value": nv, "params": p})
    # keep fast < slow style constraints out of scope: strategies must tolerate any combination
    return out


def run_variant(datasets: Dict[str, SymbolData], strategy: Strategy, params, regime: RegimeConfig, cost: CostConfig,
                lo_ns: int, hi_ns: int) -> Dict[str, object]:
    prepared = prepare(datasets, strategy, params, regime)
    tr = run(prepared, cost)
    m = (tr["entry_ns"] >= lo_ns) & (tr["entry_ns"] < hi_ns)
    return metrics(tr["r"][m], tr["usd"][m], tr["entry_ns"][m])


def perturbation_report(datasets, strategy, params, regime, cost, lo_ns, hi_ns, pct, min_trades) -> Dict[str, object]:
    rows = []
    for v in perturbed_params(strategy, params, pct):
        try:
            m = run_variant(datasets, strategy, v["params"], regime, cost, lo_ns, hi_ns)
        except Exception as e:  # invalid combination (e.g. fast >= slow) counts as a failed variant
            rows.append({"param": v["param"], "factor": v["factor"], "value": v["value"], "n": 0, "mean_r": None,
                         "ok": False, "error": str(e)})
            continue
        ok = (m["n"] or 0) >= min_trades and m["mean_r"] is not None and m["mean_r"] > 0
        rows.append({"param": v["param"], "factor": round(v["factor"], 3), "value": v["value"], "n": m["n"],
                     "mean_r": m["mean_r"], "ok": bool(ok)})
    frac = float(np.mean([r["ok"] for r in rows])) if rows else 0.0
    return {"variants": rows, "frac_positive": frac}


def stress_report(datasets, strategy, params, regime, cost, lo_ns, hi_ns, spread_mult, comm_mult) -> Dict[str, object]:
    stressed = replace(cost, spread_mult=cost.spread_mult * spread_mult, commission_mult=cost.commission_mult * comm_mult)
    m = run_variant(datasets, strategy, params, regime, stressed, lo_ns, hi_ns)
    return {"spread_mult": spread_mult, "commission_mult": comm_mult, "n": m["n"], "mean_r": m["mean_r"],
            "net_usd": m["net_usd"]}


def fold_stability(tr: Dict[str, np.ndarray], edges_ns: np.ndarray, min_trades: int) -> Dict[str, object]:
    rows = []
    for i in range(len(edges_ns) - 1):
        m = (tr["entry_ns"] >= edges_ns[i]) & (tr["entry_ns"] < edges_ns[i + 1])
        n = int(m.sum())
        rows.append({"fold": i + 1, "n": n, "mean_r": float(tr["r"][m].mean()) if n else None,
                     "valid": n >= min_trades})
    valid = [r for r in rows if r["valid"]]
    frac = float(np.mean([r["mean_r"] > 0 for r in valid])) if valid else 0.0
    return {"folds": rows, "valid_folds": len(valid), "frac_positive": frac}
