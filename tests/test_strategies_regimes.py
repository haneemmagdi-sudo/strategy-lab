import numpy as np
import pytest

from strategy_lab import indicators as ind
from strategy_lab.causality import check_causality
from strategy_lab.regimes import RegimeConfig, allowed_mask, compute_labels
from strategy_lab.robustness import perturbed_params
from strategy_lab.strategy import Strategy, fresh, get_strategy, list_strategies, pack


@pytest.mark.parametrize("name", ["donchian_breakout", "ema_cross", "bollinger_rsi_reversion"])
def test_registered_strategies_are_causal_and_produce_signals(name, zero_ds):
    st = get_strategy(name)
    df = zero_ds["EURUSD"].df
    bars, dirs = st.signals(df, st.default_params)
    assert len(bars) > 20 and set(np.unique(dirs)) <= {-1, 1}
    assert np.all(np.diff(bars) >= 0)
    r = check_causality(st, df, {}, cuts=6)
    assert r["ok"], r


class _Lookahead(Strategy):
    name = "_lookahead"
    default_params = {"sl_atr": 1.0, "tp_atr": 1.0, "max_hold": 5}

    def signals(self, df, params):
        c = df["close"].to_numpy()
        nxt = np.concatenate((c[1:], [c[-1]]))            # uses the NEXT bar: illegal
        return pack(nxt > c, nxt < c)


def test_causality_detector_catches_lookahead(zero_ds):
    r = check_causality(_Lookahead(), zero_ds["EURUSD"].df, {}, cuts=6)
    assert not r["ok"] and r["mismatches"]


def test_unknown_param_and_strategy_rejected():
    st = get_strategy("donchian_breakout")
    with pytest.raises(KeyError):
        st.resolve({"lookbak": 10})
    with pytest.raises(KeyError):
        get_strategy("nope")
    assert "ema_cross" in list_strategies()


def test_donchian_fires_only_on_fresh_breakouts():
    st = get_strategy("donchian_breakout")
    import pandas as pd
    n = 60
    c = np.concatenate([np.full(40, 1.0), np.linspace(1.0, 1.3, 20)])
    df = pd.DataFrame({"open": c, "high": c + 0.001, "low": c - 0.001, "close": c})
    bars, dirs = st.signals(df, {"lookback": 20})
    longs = bars[dirs > 0]
    assert list(longs) == [41]                      # one signal at the first breakout, not one per bar


def test_fresh_and_pack_helpers():
    m = np.array([0, 1, 1, 0, 1], dtype=bool)
    assert list(np.flatnonzero(fresh(m))) == [1, 4]
    b, d = pack(np.array([0, 1, 0, 0]), np.array([0, 0, 0, 1]))
    assert list(b) == [1, 3] and list(d) == [1, -1]


def test_indicator_shift_rejects_lookahead_and_atr_is_causal():
    with pytest.raises(ValueError):
        ind.shift(np.arange(5.0), -1)
    rng = np.random.default_rng(0)
    c = 1 + np.cumsum(rng.normal(0, 0.001, 400))
    h, l = c + 0.001, c - 0.001
    full = ind.atr_wilder(h, l, c, 14)
    part = ind.atr_wilder(h[:300], l[:300], c[:300], 14)
    assert np.allclose(full[:300], part, equal_nan=True)
    assert np.allclose(ind.efficiency_ratio(c, 30)[:300], ind.efficiency_ratio(c[:300], 30)[:300], equal_nan=True)


def test_regime_labels_and_causality():
    n = 600
    trend = 1 + np.arange(n) * 0.0005
    alt = 1 + 0.0005 * ((-1.0) ** np.arange(n))
    cfg = RegimeConfig(enabled=True, vol_window=100)
    t1, _ = compute_labels(trend + 0.0002, trend - 0.0002, trend, cfg)
    t2, _ = compute_labels(alt + 0.0002, alt - 0.0002, alt, cfg)
    assert (t1[200:] == 3).all() and (t2[200:] == 1).all()          # TREND / RANGE
    rng = np.random.default_rng(1)
    c = 1 + np.cumsum(rng.normal(0, 0.001, n))
    a, b = compute_labels(c + 0.001, c - 0.001, c, cfg)
    a2, b2 = compute_labels(c[:400] + 0.001, c[:400] - 0.001, c[:400], cfg)
    assert (a[:400] == a2).all() and (b[:400] == b2).all()
    only_trend = RegimeConfig(enabled=True, allowed_trend=("TREND",), vol_window=100)
    m = allowed_mask(a, b, only_trend)
    assert m.sum() < len(m) and not m[a != 3].any()
    assert allowed_mask(a, b, RegimeConfig(enabled=False)).all()


def test_perturbation_set():
    st = get_strategy("donchian_breakout")
    p = st.resolve({})
    v = perturbed_params(st, p, 0.2)
    assert len(v) == 8
    lb = [x for x in v if x["param"] == "lookback"]
    assert {x["value"] for x in lb} == {16, 24}
    assert all(isinstance(x["params"]["lookback"], int) for x in lb)
    assert all(x["value"] != p[x["param"]] for x in v)
