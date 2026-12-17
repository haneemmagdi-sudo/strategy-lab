import numpy as np
import pytest

from strategy_lab.engine import (CostConfig, ExitSpec, REASON_DATA_END, REASON_SL, REASON_TIME, REASON_TP,
                                 concat_trades, drop_data_end, simulate_symbol)
from conftest import make_sd

P = 0.0001
EX = ExitSpec(sl_atr=1.0, tp_atr=2.0, max_hold=5)
COST = CostConfig(commission_per_lot=7.0, lot=0.10, max_spread_pips=5.0)


def atr_const(n, v=0.0010):
    return np.full(n, v)


def sim(rows, sigs, dirs, ex=EX, cost=COST, spread=1.0):
    sd = make_sd(rows, spread_pips=spread)
    return simulate_symbol(sd, atr_const(len(rows)), np.array(sigs), np.array(dirs), ex, cost)


FLAT = (1.1000, 1.1002, 1.0998, 1.1000)


def test_long_take_profit_hand_computed():
    rows = [FLAT, (1.1000, 1.1008, 1.0995, 1.1005), (1.1005, 1.1022, 1.1000, 1.1018), FLAT, FLAT, FLAT]
    t = sim(rows, [0], [1])
    assert len(t["r"]) == 1 and t["reason"][0] == REASON_TP and t["exit_bar"][0] == 2
    assert t["px_pips"][0] == pytest.approx(19.0)              # entry at ask 1.1001, TP fill 1.1020
    assert t["comm_pips"][0] == pytest.approx(0.7)             # 7 USD / 10 USD per pip
    assert t["net_pips"][0] == pytest.approx(18.3)
    assert t["r"][0] == pytest.approx(1.83)                    # stop distance = 10 pips
    assert t["usd"][0] == pytest.approx(18.3 * 10 * 0.10)


def test_long_stop_loss_and_gap_fill():
    rows = [FLAT, (1.1000, 1.1003, 1.0988, 1.0992), FLAT, FLAT, FLAT, FLAT]
    t = sim(rows, [0], [1])
    assert t["reason"][0] == REASON_SL and t["px_pips"][0] == pytest.approx((1.0990 - 1.1001) / P)
    gap = [FLAT, (1.1000, 1.1003, 1.0996, 1.0998), (1.0980, 1.0985, 1.0975, 1.0978), FLAT, FLAT, FLAT]
    t = sim(gap, [0], [1])
    assert t["reason"][0] == REASON_SL and t["exit_bar"][0] == 2
    assert t["px_pips"][0] == pytest.approx((1.0980 - 1.1001) / P)    # filled at the gap open, worse than the SL


def test_short_uses_ask_for_exits():
    # short ref(bid open)=1.1000, TP=1.0980 triggers when low+spread <= 1.0980
    near = [FLAT, (1.1000, 1.1004, 1.0981, 1.0990), FLAT, FLAT, FLAT, FLAT]   # low+sp = 1.0982 -> no hit
    t = sim(near, [0], [-1])
    assert t["reason"][0] != REASON_TP
    hit = [FLAT, (1.1000, 1.1004, 1.0978, 1.0990), FLAT, FLAT, FLAT, FLAT]    # low+sp = 1.0979 -> hit
    t = sim(hit, [0], [-1])
    assert t["reason"][0] == REASON_TP and t["px_pips"][0] == pytest.approx(20.0)
    sl = [FLAT, (1.1000, 1.1012, 1.0998, 1.1008), FLAT, FLAT, FLAT, FLAT]      # high+sp = 1.1013 >= 1.1010
    t = sim(sl, [0], [-1])
    assert t["reason"][0] == REASON_SL and t["px_pips"][0] == pytest.approx((1.1000 - 1.1010) / P)


def test_same_bar_policy():
    both = [FLAT, (1.1000, 1.1025, 1.0985, 1.1010), FLAT, FLAT, FLAT, FLAT]    # bullish bar touches SL and TP
    assert sim(both, [0], [1])["reason"][0] == REASON_SL                       # adverse default
    ohlc = CostConfig(intrabar="ohlc")
    assert sim(both, [0], [1], cost=ohlc)["reason"][0] == REASON_SL            # bullish path O->L->H: long SL first
    bear = [FLAT, (1.1000, 1.1025, 1.0985, 1.0990), FLAT, FLAT, FLAT, FLAT]    # bearish path O->H->L: long TP first
    assert sim(bear, [0], [1], cost=ohlc)["reason"][0] == REASON_TP
    assert sim(bear, [0], [1])["reason"][0] == REASON_SL


def test_time_stop_and_data_end():
    ex = ExitSpec(sl_atr=1.0, tp_atr=2.0, max_hold=2)
    rows = [FLAT, (1.1000, 1.1004, 1.0997, 1.1002), (1.1002, 1.1005, 1.0999, 1.1004), FLAT, FLAT, FLAT]
    t = sim(rows, [0], [1], ex=ex)
    assert t["reason"][0] == REASON_TIME and t["exit_bar"][0] == 2
    assert t["px_pips"][0] == pytest.approx((1.1004 - 1.1001) / P)
    late = sim(rows, [4], [1], ex=ExitSpec(1.0, 2.0, 5))                       # entry bar 5 is the last bar
    assert late["reason"][0] == REASON_DATA_END
    tr = concat_trades([late], [0])
    kept, dropped = drop_data_end(tr)
    assert dropped == 1 and len(kept["r"]) == 0


def test_one_position_at_a_time_and_reentry_boundary():
    quiet = (1.1000, 1.1003, 1.0997, 1.1000)
    rows = [FLAT] + [quiet] * 9
    ex = ExitSpec(1.0, 2.0, 3)                                                  # exits by time at bar e+2
    t = sim(rows, [0, 1, 2, 3, 4], [1, 1, 1, 1, 1], ex=ex)
    # trade 1: entry 1 exit 3. signal 1 (entry 2) and 2 (entry 3) skipped; signal 3 (entry 4) allowed
    assert list(t["entry_bar"]) == [1, 4]


def test_spread_filter_and_atr_guard():
    sd = make_sd([FLAT] * 6, spread_pips=6.0)
    t = simulate_symbol(sd, atr_const(6), np.array([0]), np.array([1]), EX, COST)
    assert len(t["r"]) == 0
    sd2 = make_sd([FLAT] * 6)
    t2 = simulate_symbol(sd2, np.full(6, np.nan), np.array([0]), np.array([1]), EX, COST)
    assert len(t2["r"]) == 0


def test_cost_multipliers_scale_costs():
    rows = [FLAT, (1.1000, 1.1008, 1.0995, 1.1005), (1.1005, 1.1022, 1.1000, 1.1018), FLAT, FLAT, FLAT]
    base = sim(rows, [0], [1])
    hi = sim(rows, [0], [1], cost=CostConfig(spread_mult=2.0, commission_mult=2.0))
    assert hi["net_pips"][0] == pytest.approx(base["net_pips"][0] - 1.0 - 0.7)  # +1 pip spread, +0.7 pip commission


def test_exit_spec_validation():
    with pytest.raises(ValueError):
        ExitSpec(0.0, 1.0, 5).validate()
    with pytest.raises(ValueError):
        ExitSpec(1.0, 1.0, 0).validate()
