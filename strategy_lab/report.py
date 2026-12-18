from __future__ import annotations

import json
import os
from typing import Dict, List

import numpy as np

LIMITATIONS = [
    "Bars only (H1/D1): intrabar order of SL/TP inside one bar is unknowable; default policy is adverse (SL first).",
    "No slippage, swap/rollover, requotes or partial fills. Spread is the per-bar exported spread; commission is a flat round-turn rate.",
    "One position per symbol; no portfolio-level exposure cap and no grid/hedge logic. Monte Carlo treats trades as sequential (concurrency ignored).",
    "Exits are ATR stop / ATR target / time stop, plus an ATR trailing stop (v1.1, only when a strategy sets trail_atr). Indicator-based exits are not modelled.",
    "Swap/rollover is not modelled: for multi-day (D1) holds it can be material, positive or negative, and is not in these numbers.",
    "Per-symbol/direction/regime tables are INFORMATIONAL: they are not multiplicity-corrected and must not be used to cherry-pick a subset after the fact.",
    "Passing Gate A is necessary, not sufficient: Shadow (forward), Demo and small live stages must follow before any capital is at risk.",
]


def _f(v, nd=3):
    if v is None:
        return "n/a"
    if isinstance(v, bool):
        return str(v)
    if isinstance(v, int):
        return str(v)
    if isinstance(v, float):
        if v != v:
            return "n/a"
        return f"{v:.{nd}f}"
    return str(v)


def _table(headers: List[str], rows: List[List[object]]) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(_f(x) for x in r) + " |")
    return "\n".join(out)


def _metric_rows(mets: Dict[str, Dict[str, object]]) -> List[List[object]]:
    return [[k, m["n"], m["mean_r"], m.get("mean_gross_r"), m.get("mean_cost_r"), m.get("mean_hold_bars"), m["total_r"],
             m["win_rate"], m["pf"], m["payoff"], m["net_usd"], m["cluster_t"], m["max_dd_r"]] for k, m in mets.items()]


def to_markdown(res: Dict[str, object]) -> str:
    hyp = res["hypothesis"]
    L: List[str] = []
    L.append(f"# {res['phase'].upper()} report: {hyp['id']}  ->  **{res['verdict']}**")
    L.append("")
    L.append(f"- Hypothesis hash: `{res['hash']}`  | tool v{res['tool_version']}  | seed {res['seed']}  | permutations {res['permutations']}")
    L.append(f"- Strategy: `{hyp['strategy']['name']}`  params {json.dumps(hyp['strategy']['params'])}")
    L.append(f"- Symbols: {', '.join(hyp['data']['symbols'])}  | family `{hyp['family']}`"
             + (f" (size {res['family_size']}, alpha {res['alpha']} -> adjusted {res['alpha_adj']:.4f})" if "alpha_adj" in res else ""))
    seg = res["segments"]
    L.append(f"- Segments: start {seg['start']} | OOS from {seg['oos_start']} | HOLDOUT from {seg['holdout_start']} | end {seg['end']}")
    if res["phase"] == "dev":
        L.append(f"- Prior dev runs of this hash: {res['prior_dev_runs']}" + ("  (**RERUN flagged**)" if res.get("rerun") else ""))
    L.append(f"- Trades dropped because the data ended before the exit: {res['dropped_data_end_trades']}")
    L.append("")
    L.append("## Gate criteria")
    L.append(_table(["id", "kind", "criterion", "value", "op", "threshold", "pass", "note"],
                    [[c["id"], c["kind"], c["name"], c["value"], c["op"], c["threshold"], "PASS" if c["passed"] else "FAIL", c["note"]]
                     for c in res["criteria"]]))
    L.append("")
    L.append("## Performance by segment (net of spread + commission, R = net pips / stop distance)")
    L.append(_table(["segment", "n", "mean R (net)", "mean gross R", "mean cost R", "mean hold bars", "total R", "win rate",
                     "PF", "payoff", "net USD", "cluster t", "max DD (R)"], _metric_rows(res["metrics"])))
    L.append("")
    L.append("`gross R` = before spread and commission; `cost R` = spread + commission in R units; net = gross - cost. "
             "A strategy whose gross R is positive but smaller than cost R is a cost problem, not a signal problem.")
    L.append("")
    L.append("## Null models (statistic: mean net R per trade)")
    if res["phase"] == "dev":
        rows = []
        for kind in ("shift", "flip"):
            for seg_name in ("IS", "OOS", "DEV"):
                s = res["nulls"][kind][seg_name]
                rows.append([kind, seg_name, s["observed"], s["null_p50"], s["null_p95"], s["percentile"], s["p_value"], s["valid"]])
        L.append(_table(["null", "window", "observed", "null median", "null p95", "percentile", "p-value", "valid perms"], rows))
    else:
        rows = [[kind, res["nulls"][kind]["observed"], res["nulls"][kind]["null_p50"], res["nulls"][kind]["null_p95"],
                 res["nulls"][kind]["percentile"], res["nulls"][kind]["p_value"], res["nulls"][kind]["valid"]]
                for kind in ("shift", "flip")]
        L.append(_table(["null", "observed", "null median", "null p95", "percentile", "p-value", "valid perms"], rows))
    L.append("")
    L.append("`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). "
             "`flip` = real entry times, random direction.")
    L.append("")
    if res["phase"] == "dev":
        L.append("## Period stability (equal-time folds over IS+OOS)")
        L.append(_table(["fold", "n", "mean R", "valid"], [[f["fold"], f["n"], f["mean_r"], f["valid"]] for f in res["folds"]["folds"]]))
        L.append("")
        L.append("## Parameter perturbation")
        L.append(_table(["param", "factor", "value", "n", "mean R", "ok"],
                        [[v["param"], v["factor"], v["value"], v["n"], v["mean_r"], v["ok"]] for v in res["perturbation"]["variants"]]))
        L.append("")
    s = res["stress"]
    L.append("## Cost stress")
    L.append(f"spread x{s['spread_mult']}, commission x{s['commission_mult']}: n={s['n']}, mean R={_f(s['mean_r'])}, net USD={_f(s['net_usd'], 2)}")
    L.append("")
    mc = res["monte_carlo"]
    L.append("## Monte Carlo (risk, not edge)")
    if "error" in mc:
        L.append(f"not computed: {mc['error']}")
    else:
        L.append(f"n={mc['n']} trades, {mc['paths']} paths, risk {mc['risk_per_trade_pct']}% per trade, actual max DD {_f(mc['actual_max_dd_pct'], 1)}%")
        L.append(_table(["bootstrap", "DD p50 %", "DD p95 %", "DD p99 %", f"P(DD>={mc['dd_limit_pct']}%)", "final p05", "final p50", "P(loss)"],
                        [[k, mc[k]["dd_p50"], mc[k]["dd_p95"], mc[k]["dd_p99"], mc[k]["p_dd_over_limit"], mc[k]["final_p05"],
                          mc[k]["final_p50"], mc[k]["p_loss"]] for k in ("iid", "block")]))
    L.append("")
    if res["phase"] == "dev":
        L.append(f"## Causality check: {'OK' if res['causality']['ok'] else 'FAILED'} ({res['causality']['cuts_checked']} cut points)")
        if res["causality"].get("note"):
            L.append("")
            L.append(res["causality"]["note"])
        L.append("")
    bd = res.get("breakdown_informational") or {}
    if bd:
        L.append("## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)")
        for name, d in bd.items():
            L.append(f"**{name}**")
            L.append(_table(["key", "n", "mean R"] + (["net USD"] if name == "by_symbol" else []),
                            [[k, v["n"], v["mean_r"]] + ([v["net_usd"]] if name == "by_symbol" else []) for k, v in d.items()]))
            L.append("")
    L.append("## Data quality")
    L.append(_table(["symbol", "bars", "first", "last", "dups", "bad OHLC", "max gap h", "median spread", "spread p90",
                     "zero-spread frac", "bars/year"],
                    [[s, q["bars"], q["first"], q["last"], q["duplicates_dropped"], q["inconsistent_ohlc_bars"],
                      q["max_gap_hours"], q["median_spread_pips"], q.get("spread_p90_pips"), q.get("zero_spread_frac"),
                      q.get("bars_per_year")] for s, q in res["data_quality"].items()]))
    L.append("")
    L.append("## Limitations of this test")
    L += [f"- {x}" for x in LIMITATIONS]
    return "\n".join(L) + "\n"


def _enc(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def write_report(res: Dict[str, object], root: str) -> str:
    hid = res["hypothesis"]["id"]
    d = os.path.join(root, "reports", hid)
    os.makedirs(d, exist_ok=True)
    base = os.path.join(d, f"{res['phase']}_{res['hash'][:8]}")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=_enc, ensure_ascii=False)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(to_markdown(res))
    return base + ".md"
