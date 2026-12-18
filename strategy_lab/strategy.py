"""Strategy interface + registry.

A strategy turns a bar DataFrame into entry signals using ONLY information available at each signal bar
(enforced by validation/causality tests). Exits in v1 are ATR-multiple stop, optional ATR-multiple target
and a time stop; they are part of the pre-registered parameters.
"""
from __future__ import annotations

from typing import Dict, Optional, Tuple, Type

import numpy as np
import pandas as pd

from .engine import ExitSpec


class Strategy:
    name: str = "base"
    description: str = ""
    default_params: Dict[str, object] = {}
    # parameters that perturbation tests may vary (None -> every numeric non-bool parameter)
    perturbable: Tuple[str, ...] | None = None

    def resolve(self, params: Dict[str, object] | None) -> Dict[str, object]:
        p = dict(self.default_params)
        for k, v in (params or {}).items():
            if k not in self.default_params:
                raise KeyError(f"{self.name}: unknown parameter '{k}' (known: {sorted(self.default_params)})")
            p[k] = v
        return p

    def warmup(self, params: Dict[str, object]) -> int:
        return 250

    def signals(self, df: pd.DataFrame, params: Dict[str, object]) -> Tuple[np.ndarray, np.ndarray]:
        """Return (bars, directions): bar indices (signal known at the CLOSE of that bar) and +1/-1."""
        raise NotImplementedError

    def exit_spec(self, params: Dict[str, object]) -> ExitSpec:
        tp = params.get("tp_atr")
        tr = params.get("trail_atr")           # v1.1: only strategies that declare trail_atr can use a trailing stop
        return ExitSpec(sl_atr=float(params["sl_atr"]), tp_atr=None if tp in (None, 0, 0.0) else float(tp),
                        max_hold=int(params["max_hold"]), atr_period=int(params.get("atr_period", 14)),
                        trail_atr=None if tr in (None, 0, 0.0) else float(tr))

    def validate_params(self, params: Dict[str, object]) -> None:
        """Hook run when a hypothesis is locked (e.g. external_signals checks its file hash). Raise to refuse."""

    def custom_causality(self, df: pd.DataFrame, params: Dict[str, object]) -> Optional[Dict[str, object]]:
        """Strategies whose signals cannot be recomputed on a truncated frame (external files) override this.
        Return None to use the standard truncation test."""
        return None


_REGISTRY: Dict[str, Type[Strategy]] = {}


def register(cls: Type[Strategy]) -> Type[Strategy]:
    _REGISTRY[cls.name] = cls
    return cls


def get_strategy(name: str) -> Strategy:
    from . import strategies  # noqa: F401  (import side effect: registration)
    if name not in _REGISTRY:
        raise KeyError(f"unknown strategy '{name}' (available: {sorted(_REGISTRY)})")
    return _REGISTRY[name]()


def list_strategies() -> Dict[str, str]:
    from . import strategies  # noqa: F401
    return {k: v.description for k, v in sorted(_REGISTRY.items())}


def pack(long_mask: np.ndarray, short_mask: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    lb = np.flatnonzero(np.nan_to_num(long_mask.astype(float)) > 0)
    sb = np.flatnonzero(np.nan_to_num(short_mask.astype(float)) > 0)
    bars = np.concatenate([lb, sb]).astype(np.int64)
    dirs = np.concatenate([np.ones(len(lb), dtype=np.int8), -np.ones(len(sb), dtype=np.int8)])
    order = np.argsort(bars, kind="stable")
    return bars[order], dirs[order]


def fresh(mask: np.ndarray) -> np.ndarray:
    """True only on the bar where a condition turns on (rising edge)."""
    m = np.asarray(mask, dtype=bool)
    if len(m) == 0:
        return m
    prev = np.concatenate(([False], m[:-1]))
    return m & ~prev
