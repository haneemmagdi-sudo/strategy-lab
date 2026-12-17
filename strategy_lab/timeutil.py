"""Broker-server time -> UTC helpers (for session-based strategies). Bars are kept in broker time."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd


def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7 + 7 * (n - 1))
        return d
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    d = nxt - timedelta(days=1)
    d -= timedelta(days=(d.weekday() - weekday) % 7)
    return d


def broker_utc_offset_hours(ts: datetime, mode: str = "us_dst") -> int:
    m = mode.strip().lower()
    if m == "none":
        return 0
    if m.startswith("fixed:"):
        return int(m.split(":", 1)[1])
    d = ts.date()
    if m == "us_dst":
        start, end = _nth_weekday(d.year, 3, 6, 2), _nth_weekday(d.year, 11, 6, 1)
    elif m == "eu_dst":
        start, end = _nth_weekday(d.year, 3, 6, -1), _nth_weekday(d.year, 10, 6, -1)
    else:
        raise ValueError(f"unknown broker tz mode: {mode}")
    return 3 if start <= d < end else 2


def utc_hours(index: pd.DatetimeIndex, mode: str = "us_dst") -> np.ndarray:
    """UTC hour-of-day (0..23) for every broker-time bar."""
    off = np.array([broker_utc_offset_hours(t.to_pydatetime(), mode) for t in index])
    return ((index.hour.to_numpy() - off) % 24).astype(int)
