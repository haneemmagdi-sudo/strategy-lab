from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import date

from . import __version__, registry
from .causality import check_causality
from .data import load_dataset, load_symbol, data_path, quality_warnings
from .feasibility import feasibility, to_markdown as feas_md
from .hypothesis import create_lock, load_hypothesis, scaffold, verify_lock
from .report import write_report
from .runner import run_dev, run_holdout
from .strategy import get_strategy, list_strategies


def _root(a) -> str:
    return os.path.abspath(a.root or os.environ.get("LAB_ROOT") or os.getcwd())


def _data_dir(a) -> str:
    return os.path.abspath(a.data_dir or os.environ.get("LAB_DATA_DIR") or "data")


def cmd_list(a):
    for k, v in list_strategies().items():
        print(f"{k:28s} {v}")
        print(f"{'':28s} defaults: {json.dumps(get_strategy(k).default_params)}")


def cmd_validate(a):
    bad = 0
    for s in a.symbols.split(","):
        p = data_path(_data_dir(a), s.strip(), a.timeframe)
        if not os.path.exists(p):
            print(f"[MISSING] {p}")
            bad += 1
            continue
        q = load_symbol(p, s.strip()).quality
        print(f"[ok] {s.strip():8s} {json.dumps(q)}")
        for w in quality_warnings(q, a.min_bars):
            print(f"   WARNING {s.strip()}: {w}")
        if q["inconsistent_ohlc_bars"] or q["bars"] < a.min_bars:
            bad += 1
    return 1 if bad else 0


def cmd_new(a):
    root = _root(a)
    path = os.path.join(root, "hypotheses", f"{a.id}.toml")
    if os.path.exists(path):
        print(f"{path} exists", file=sys.stderr)
        return 2
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(scaffold(a.id, a.strategy, [s.strip() for s in a.symbols.split(",")], a.family, str(date.today()),
                         a.timeframe))
    print(path)


def cmd_feasibility(a):
    root = _root(a)
    h = load_hypothesis(a.hypothesis)
    locked = os.path.exists(a.hypothesis + ".lock.json")
    fam = a.family_size if a.family_size else registry.family_size(root, h.family) + (0 if locked else 1)
    res = feasibility(h, _data_dir(a), fam, a.permutations)
    d = os.path.join(root, "reports", h.id)
    os.makedirs(d, exist_ok=True)
    base = os.path.join(d, f"feasibility_{res['hash'][:8]}")
    with open(base + ".json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    with open(base + ".md", "w", encoding="utf-8") as f:
        f.write(feas_md(res))
    registry.append(root, {"event": "feasibility", "hypothesis_id": h.id, "family": h.family, "hash": res["hash"],
                           "verdict": res["verdict"], "report_path": os.path.relpath(base + ".md", root)})
    print(f"=== FEASIBILITY {h.id}: {res['verdict']} (trades IS {res['trades']['IS']} / OOS {res['trades']['OOS']}) ===")
    for c in res["checks"]:
        print(f"  [{'OK' if c['ok'] else 'NO'}] {c['id']:7s} {c['name']}: {c['value']} (need {c['need']}) {c.get('hint', '')}")
    print(f"report: {base}.md")
    return 0


def cmd_lock(a):
    root = _root(a)
    h = load_hypothesis(a.hypothesis)
    lock = create_lock(a.hypothesis, _data_dir(a))
    registry.append(root, {"event": "lock", "hypothesis_id": h.id, "family": h.family, "hash": lock["hash"],
                           "data_digest": lock["data_digest"], "tool_version": __version__})
    print(f"locked {h.id}  hash={lock['hash']}  data_digest={lock['data_digest'][:16]}  family size={registry.family_size(root, h.family)}")


def _announce(res, path):
    print(f"\n=== {res['phase'].upper()} verdict: {res['verdict']} ===")
    for c in res["criteria"]:
        print(f"  [{'PASS' if c['passed'] else 'FAIL'}] {c['id']:3s} {c['name']}: {c['value']} {c['op']} {c['threshold']}")
    print(f"report: {path}")


def cmd_dev(a):
    root = _root(a)
    h, _ = verify_lock(a.hypothesis, _data_dir(a))
    res = run_dev(h, _data_dir(a), root, a.permutations, a.seed, rerun=a.rerun)
    path = write_report(res, root)
    registry.append(root, {"event": "dev_run", "hypothesis_id": h.id, "family": h.family, "hash": res["hash"],
                           "verdict": res["verdict"], "seed": a.seed, "permutations": a.permutations,
                           "rerun": bool(a.rerun), "report_path": os.path.relpath(path, root)})
    _announce(res, path)
    return 0


def cmd_holdout(a):
    root = _root(a)
    h, _ = verify_lock(a.hypothesis, _data_dir(a))
    res = run_holdout(h, _data_dir(a), root, a.permutations, a.seed)
    path = write_report(res, root)
    registry.append(root, {"event": "holdout_run", "hypothesis_id": h.id, "family": h.family, "hash": res["hash"],
                           "verdict": res["verdict"], "seed": a.seed, "permutations": a.permutations,
                           "report_path": os.path.relpath(path, root)})
    _announce(res, path)
    return 0


def cmd_causality(a):
    h = get_strategy(a.strategy)
    ds = load_dataset(_data_dir(a), [a.symbol], a.timeframe)
    r = check_causality(h, ds[a.symbol].df, {})
    print(json.dumps(r, indent=1))
    return 0 if r["ok"] else 1


def cmd_status(a):
    ev = registry.load(_root(a))
    if not ev:
        print("registry is empty")
        return
    for e in ev:
        print(f"{e['ts_utc']}  {e['event']:12s} {e['hypothesis_id']:32s} {e.get('verdict', ''):28s} {e['hash'][:8]}")


def cmd_selftest(a):
    """Zero-edge data must NOT pass; planted-edge data must pass. Proves the machinery end to end."""
    from .synthetic import write_dataset
    tmp = tempfile.mkdtemp(prefix="lab_selftest_")
    ok = True
    try:
        for kind, strat, expect in (("zero", "donchian_breakout", False), ("trend", "donchian_breakout", True)):
            data = os.path.join(tmp, f"data_{kind}")
            root = os.path.join(tmp, f"root_{kind}")
            write_dataset(data, kind, n_bars=a.bars, seed=11, drift_frac=0.15 if kind == "trend" else 0.0)
            os.makedirs(os.path.join(root, "hypotheses"), exist_ok=True)
            hp = os.path.join(root, "hypotheses", f"ST-{kind}.toml")
            with open(hp, "w") as f:
                f.write(scaffold(f"ST-{kind}", strat, ["EURUSD", "GBPUSD", "USDJPY"], "selftest", "2026-01-01"))
            create_lock(hp, data)
            registry.append(root, {"event": "lock", "hypothesis_id": f"ST-{kind}", "family": "selftest",
                                   "hash": load_hypothesis(hp).hash()})
            h, _ = verify_lock(hp, data)
            res = run_dev(h, data, root, a.permutations, 1)
            passed = res["verdict"] == "PASS_DEV"
            fail_ids = [c["id"] for c in res["criteria"] if not c["passed"]]
            print(f"selftest {kind:5s}: verdict={res['verdict']}  failing={fail_ids}  expected_pass={expect}")
            ok &= (passed == expect)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("SELFTEST", "OK" if ok else "FAILED")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="lab", description="Strategy Lab: pre-registered, sealed, cost-aware strategy research.")
    p.add_argument("--root", default=None, help="lab root (hypotheses/, registry/, reports/); default $LAB_ROOT or cwd")
    p.add_argument("--data-dir", default=None, help="folder with {SYMBOL}_{TF}.csv; default $LAB_DATA_DIR or ./data (read-only use)")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    v = sub.add_parser("validate-data")
    v.add_argument("--symbols", required=True)
    v.add_argument("--timeframe", default="H1")
    v.add_argument("--min-bars", type=int, default=1000)
    v.set_defaults(fn=cmd_validate)
    n = sub.add_parser("new")
    n.add_argument("id")
    n.add_argument("--strategy", required=True)
    n.add_argument("--symbols", default="EURUSD,GBPUSD,USDJPY,AUDUSD,USDCAD,USDCHF,NZDUSD,EURJPY,GBPJPY,EURGBP")
    n.add_argument("--family", default="default")
    n.add_argument("--timeframe", default="H1")
    n.set_defaults(fn=cmd_new)
    fz = sub.add_parser("feasibility", help="counts-only check that a (locked or unlocked) hypothesis can reach the gates")
    fz.add_argument("hypothesis")
    fz.add_argument("--permutations", type=int, default=1000)
    fz.add_argument("--family-size", type=int, default=None,
                    help="planned number of hypotheses in the family once locked (default: locked so far + this one)")
    fz.set_defaults(fn=cmd_feasibility)
    l = sub.add_parser("lock")
    l.add_argument("hypothesis")
    l.set_defaults(fn=cmd_lock)
    for name, fn in (("dev", cmd_dev), ("holdout", cmd_holdout)):
        d = sub.add_parser(name)
        d.add_argument("hypothesis")
        d.add_argument("--permutations", type=int, default=1000)
        d.add_argument("--seed", type=int, default=1)
        if name == "dev":
            d.add_argument("--rerun", action="store_true", help="engineering re-run of an already evaluated hash (logged, flagged)")
        d.set_defaults(fn=fn)
    c = sub.add_parser("causality")
    c.add_argument("--strategy", required=True)
    c.add_argument("--symbol", default="EURUSD")
    c.add_argument("--timeframe", default="H1")
    c.set_defaults(fn=cmd_causality)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    s = sub.add_parser("selftest")
    s.add_argument("--bars", type=int, default=12000)
    s.add_argument("--permutations", type=int, default=200)
    s.set_defaults(fn=cmd_selftest)
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        rc = a.fn(a)
    except (RuntimeError, FileNotFoundError, FileExistsError, ValueError, KeyError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    return int(rc or 0)


if __name__ == "__main__":
    sys.exit(main())
