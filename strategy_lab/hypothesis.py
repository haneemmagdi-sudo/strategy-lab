"""Pre-registered hypotheses (TOML) + lock files. A locked hypothesis cannot be edited without changing its hash."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tomllib
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Optional

from . import __version__
from .data import fingerprint, fingerprint_digest
from .engine import CostConfig
from .regimes import RegimeConfig
from .strategy import get_strategy


@dataclass(frozen=True)
class Criteria:
    alpha: float = 0.05                    # family-wise: divided by the number of hypotheses locked in the family
    holdout_alpha: float = 0.10
    min_trades_is: int = 200
    min_trades_oos: int = 200
    min_trades_holdout: int = 100
    min_expectancy_r: float = 0.0          # net mean R per trade must be strictly greater
    min_cluster_t: float = 2.0
    min_trades_fold: int = 15
    min_valid_folds: int = 3
    min_fold_positive_frac: float = 0.67
    perturb_pct: float = 0.20
    min_perturb_positive_frac: float = 0.75
    stress_spread_mult: float = 1.5
    stress_commission_mult: float = 1.5
    risk_per_trade_pct: float = 0.5
    max_dd_pct_p95: float = 25.0


@dataclass(frozen=True)
class Hypothesis:
    id: str
    title: str
    author: str
    created: str
    family: str
    idea: str
    strategy: str
    params: Dict[str, object]
    symbols: List[str]
    timeframe: str
    start: str
    end: str
    costs: CostConfig
    regime: RegimeConfig
    is_frac: float
    oos_frac: float
    holdout_frac: float
    folds: int
    criteria: Criteria

    def normalized(self) -> Dict[str, object]:
        d = {
            "id": self.id, "title": self.title, "author": self.author, "created": self.created, "family": self.family,
            "idea": self.idea.strip(),
            "strategy": {"name": self.strategy, "params": get_strategy(self.strategy).resolve(self.params)},
            "data": {"symbols": list(self.symbols), "timeframe": self.timeframe, "start": self.start, "end": self.end},
            "costs": asdict(self.costs),
            "regime": {**asdict(self.regime), "allowed_trend": list(self.regime.allowed_trend),
                       "allowed_vol": list(self.regime.allowed_vol)},
            "splits": {"is_frac": self.is_frac, "oos_frac": self.oos_frac, "holdout_frac": self.holdout_frac,
                       "folds": self.folds},
            "criteria": asdict(self.criteria),
        }
        return d

    def hash(self) -> str:
        blob = json.dumps(self.normalized(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _sub(d: dict, key: str) -> dict:
    v = d.get(key, {})
    if not isinstance(v, dict):
        raise ValueError(f"[{key}] must be a table")
    return v


def _build(cls, table: dict, name: str):
    allowed = set(cls.__dataclass_fields__)
    unknown = set(table) - allowed
    if unknown:
        raise ValueError(f"[{name}] unknown keys: {sorted(unknown)} (allowed: {sorted(allowed)})")
    return cls(**table)


def load_hypothesis(path: str) -> Hypothesis:
    with open(path, "rb") as f:
        raw = tomllib.load(f)
    for k in ("id", "strategy"):
        if k not in raw:
            raise ValueError(f"{path}: missing '{k}'")
    st, data, splits = _sub(raw, "strategy"), _sub(raw, "data"), _sub(raw, "splits")
    if "name" not in st:
        raise ValueError(f"{path}: [strategy] needs name")
    reg = dict(_sub(raw, "regime"))
    for k in ("allowed_trend", "allowed_vol"):
        if k in reg:
            reg[k] = tuple(reg[k])
    strat = get_strategy(st["name"])
    params = strat.resolve(st.get("params", {}))
    syms = list(data.get("symbols", []))
    if not syms:
        raise ValueError(f"{path}: [data] symbols is empty")
    h = Hypothesis(
        id=str(raw["id"]), title=str(raw.get("title", "")), author=str(raw.get("author", "")),
        created=str(raw.get("created", "")), family=str(raw.get("family", "default")), idea=str(raw.get("idea", "")),
        strategy=st["name"], params=params, symbols=syms, timeframe=str(data.get("timeframe", "H1")),
        start=str(data.get("start", "")), end=str(data.get("end", "")),
        costs=_build(CostConfig, dict(_sub(raw, "costs")), "costs"), regime=_build(RegimeConfig, reg, "regime"),
        is_frac=float(splits.get("is_frac", 0.50)), oos_frac=float(splits.get("oos_frac", 0.25)),
        holdout_frac=float(splits.get("holdout_frac", 0.25)), folds=int(splits.get("folds", 6)),
        criteria=_build(Criteria, dict(_sub(raw, "criteria")), "criteria"),
    )
    if h.costs.spread_mult != 1.0 or h.costs.commission_mult != 1.0:
        raise ValueError("[costs] spread_mult/commission_mult are reserved for stress tests; keep them at 1.0")
    return h


def lock_path(hyp_path: str) -> str:
    return hyp_path + ".lock.json"


def _git_commit(cwd: str) -> Optional[str]:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


def create_lock(hyp_path: str, data_dir: str) -> Dict[str, object]:
    h = load_hypothesis(hyp_path)
    get_strategy(h.strategy).validate_params(get_strategy(h.strategy).resolve(h.params))
    lp = lock_path(hyp_path)
    if os.path.exists(lp):
        raise FileExistsError(f"{lp} already exists: a locked hypothesis is immutable. Create a new id/version instead.")
    fp = fingerprint(data_dir, h.symbols, h.timeframe)
    lock = {"hypothesis_id": h.id, "family": h.family, "hash": h.hash(),
            "locked_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tool_version": __version__,
            "git_commit": _git_commit(os.path.dirname(os.path.abspath(hyp_path))),
            "data_fingerprint": fp, "data_digest": fingerprint_digest(fp), "normalized": h.normalized()}
    with open(lp, "w", encoding="utf-8") as f:
        json.dump(lock, f, indent=2, sort_keys=True, ensure_ascii=False)
    return lock


def verify_lock(hyp_path: str, data_dir: str) -> tuple[Hypothesis, Dict[str, object]]:
    lp = lock_path(hyp_path)
    if not os.path.exists(lp):
        raise RuntimeError(f"{hyp_path} is not locked (run: lab lock {hyp_path}). Unlocked hypotheses cannot be evaluated.")
    with open(lp, "r", encoding="utf-8") as f:
        lock = json.load(f)
    h = load_hypothesis(hyp_path)
    if h.hash() != lock["hash"]:
        raise RuntimeError("Hypothesis file differs from its lock (hash mismatch). Pre-registration is violated: "
                           "revert the file or register a NEW hypothesis id.")
    fp = fingerprint(data_dir, h.symbols, h.timeframe)
    if fingerprint_digest(fp) != lock["data_digest"]:
        raise RuntimeError("Data files differ from the fingerprint recorded at lock time. "
                           "Register a NEW hypothesis version for the new data.")
    return h, lock


TEMPLATE = '''id = "{id}"
title = "{title}"
author = ""
created = "{created}"
family = "{family}"          # multiple-testing family: every locked id in a family raises the bar for the others
idea = """
Describe, BEFORE running anything: what market behaviour does this exploit, why should it persist,
in which environment should it work, and what result would convince you it does not work.
"""

[strategy]
name = "{strategy}"
[strategy.params]
{params}

[data]
symbols = [{symbols}]
timeframe = "{timeframe}"
start = ""                   # optional ISO date (inclusive)
end = ""                     # optional ISO date (exclusive)

[costs]
commission_per_lot = 7.0     # USD round turn per 1.0 lot (same as the project's replay --commission-per-lot)
lot = 0.10
max_spread_pips = 5.0
intrabar = "adverse"         # SL-before-TP when both are touched inside one bar

[regime]
enabled = false              # set true to restrict entries to the allowed states below
allowed_trend = ["RANGE", "MIXED", "TREND"]
allowed_vol = ["LOW", "NORMAL", "HIGH"]

[splits]
is_frac = 0.50
oos_frac = 0.25
holdout_frac = 0.25
folds = 6

[criteria]
min_trades_oos = 200
min_trades_is = 200
min_trades_holdout = 100
'''


def scaffold(hyp_id: str, strategy: str, symbols: List[str], family: str, created: str, timeframe: str = "H1") -> str:
    s = get_strategy(strategy)
    params = "\n".join(f"{k} = {json.dumps(v)}" for k, v in s.default_params.items())
    return TEMPLATE.format(id=hyp_id, title=s.description, created=created, family=family, strategy=strategy,
                           params=params, symbols=", ".join(f'"{x}"' for x in symbols), timeframe=timeframe)
