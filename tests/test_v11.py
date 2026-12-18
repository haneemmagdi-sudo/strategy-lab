"""Strategy Lab v1.1: trailing stop, gross/cost decomposition, feasibility, external signals, D1 strategies,
data quality, MT5 export conversion, and the guarantee that R1 locked hashes are unchanged."""
import glob
import importlib.util
import json
import os

import numpy as np
import pandas as pd
import pytest

from strategy_lab import cli, registry, synthetic
from strategy_lab.causality import check_causality
from strategy_lab.data import load_dataset, load_symbol, quality_warnings, sealed
from strategy_lab.engine import (CostConfig, ExitSpec, REASON_SL, REASON_TIME, REASON_TRAIL, simulate_symbol)
from strategy_lab.feasibility import feasibility
from strategy_lab.hypothesis import create_lock, load_hypothesis, scaffold, verify_lock
from strategy_lab.pipeline import prepare, run
from strategy_lab.regimes import RegimeConfig
from strategy_lab.runner import run_dev
from strategy_lab.stats import cluster_t, metrics
from strategy_lab.strategy import get_strategy
from conftest import make_sd

P = 0.0001
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COST = CostConfig(commission_per_lot=7.0, lot=0.10, max_spread_pips=5.0)
FLAT = (1.1000, 1.1002, 1.0998, 1.1000)


def sim(rows, d, ex, spread=1.0):
    sd = make_sd(rows, spread_pips=spread)
    return simulate_symbol(sd, np.full(len(rows), 0.0010), np.array([0]), np.array([d]), ex, COST)


# ---- R1 locks must still verify -------------------------------------------------------------------------------
def test_r1_locked_hashes_are_unchanged():
    locks = sorted(glob.glob(os.path.join(ROOT, "hypotheses", "*.toml.lock.json")))
    if not locks:
        pytest.skip("no locked hypotheses in this checkout")
    for lp in locks:
        lock = json.load(open(lp, encoding="utf-8"))
        h = load_hypothesis(lp[: -len(".lock.json")])
        assert h.hash() == lock["hash"], f"{os.path.basename(lp)}: v1.1 changed the normalized hypothesis -> lock broken"


def test_r1_strategies_have_no_new_default_params():
    for name in ("donchian_breakout", "ema_cross", "bollinger_rsi_reversion"):
        assert "trail_atr" not in get_strategy(name).default_params
        assert get_strategy(name).exit_spec(get_strategy(name).resolve({})).trail_atr is None


# ---- trailing stop ----------------------------------------------------------------------------------------------
TRAIL = ExitSpec(sl_atr=1.0, tp_atr=None, max_hold=6, trail_atr=0.5)       # SL 10 pips, trail 5 pips


def test_long_trailing_stop_hand_computed_and_no_same_bar_lookahead():
    rows = [FLAT,
            (1.1000, 1.1020, 1.0995, 1.1018),    # entry bar: big high, low above SL 1.0990 -> must NOT stop out
            (1.1018, 1.1019, 1.1010, 1.1012),    # prev high 1.1020 -> stop 1.1015; low 1.1010 <= stop -> TRAIL
            FLAT, FLAT, FLAT, FLAT]
    t = sim(rows, 1, TRAIL)
    assert t["reason"][0] == REASON_TRAIL and t["exit_bar"][0] == 2
    assert t["px_pips"][0] == pytest.approx(14.0)             # entry ask 1.1001 -> exit 1.1015
    assert t["gross_r"][0] == pytest.approx(15.0 / 10.0)      # + 1 pip spread, over a 10-pip stop
    assert t["cost_r"][0] == pytest.approx((1.0 + 0.7) / 10.0)
    assert t["r"][0] == pytest.approx(t["gross_r"][0] - t["cost_r"][0])
    assert t["hold_bars"][0] == 2


def test_long_trailing_gap_fills_at_open():
    rows = [FLAT, (1.1000, 1.1020, 1.0995, 1.1018), (1.1005, 1.1008, 1.1000, 1.1002), FLAT, FLAT, FLAT, FLAT]
    t = sim(rows, 1, TRAIL)
    assert t["reason"][0] == REASON_TRAIL and t["px_pips"][0] == pytest.approx((1.1005 - 1.1001) / P)


def test_short_trailing_stop_uses_ask():
    rows = [FLAT,
            (1.1000, 1.1004, 1.0980, 1.0982),    # entry bar: best ask low = 1.0981; high+sp 1.1005 < SL 1.1010
            (1.0984, 1.0990, 1.0978, 1.0980),    # stop = 1.0981+5 pips = 1.0986; high+sp = 1.0991 >= stop -> TRAIL
            FLAT, FLAT, FLAT, FLAT]
    t = sim(rows, -1, TRAIL)
    assert t["reason"][0] == REASON_TRAIL
    assert t["px_pips"][0] == pytest.approx(14.0)             # entry bid 1.1000 -> buy back at 1.0986
    assert t["gross_r"][0] == pytest.approx(1.5)


def test_trailing_that_never_ratchets_is_a_plain_stop_and_unhit_trail_times_out():
    wide = ExitSpec(sl_atr=1.0, tp_atr=None, max_hold=6, trail_atr=3.0)     # trail 30 pips behind: level stays at SL
    rows = [FLAT, (1.1000, 1.1003, 1.0988, 1.0992), FLAT, FLAT, FLAT, FLAT, FLAT]
    assert sim(rows, 1, wide)["reason"][0] == REASON_SL
    calm = [FLAT] + [(1.1000, 1.1004, 1.0996, 1.1000)] * 6
    t = sim(calm, 1, ExitSpec(sl_atr=1.0, tp_atr=None, max_hold=3, trail_atr=3.0))
    assert t["reason"][0] == REASON_TIME


def test_trail_validation_and_identity_on_random_walk(zero_ds):
    with pytest.raises(ValueError):
        ExitSpec(1.0, None, 5, trail_atr=0.0).validate()
    s = get_strategy("donchian_trail")
    prepared = prepare(zero_ds, s, {"lookback": 20, "max_hold": 60}, RegimeConfig())
    tr = run(prepared, COST)
    assert len(tr["r"]) > 30
    assert np.allclose(tr["r"], tr["gross_r"] - tr["cost_r"])
    assert (tr["hold_bars"] >= 1).all()
    assert REASON_TRAIL in set(tr["reason"].tolist())


# ---- stats -------------------------------------------------------------------------------------------------------
def test_cluster_t_is_platform_int_safe():
    rng = np.random.default_rng(0)
    r = rng.standard_normal(500) + 0.1
    t64 = (np.arange(500, dtype=np.int64) * 3600 * 10**9)
    a = cluster_t(r, t64)
    assert a == pytest.approx(cluster_t(r, t64.astype(float)))
    assert a == pytest.approx(cluster_t(r, list(map(int, t64))))


def test_metrics_gross_cost_hold():
    r = np.array([1.0, -0.5, 0.2, 0.3])
    m = metrics(r, r * 10, np.arange(4, dtype=np.int64) * 10**9, r + 0.1, np.full(4, 0.1), np.array([1, 2, 3, 4]))
    assert m["mean_gross_r"] == pytest.approx(r.mean() + 0.1) and m["mean_cost_r"] == pytest.approx(0.1)
    assert m["mean_hold_bars"] == pytest.approx(2.5)
    assert metrics(r, r, np.arange(4, dtype=np.int64))["mean_gross_r"] is None


# ---- new strategies ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def d1_trend(tmp_path_factory):
    d = tmp_path_factory.mktemp("d1trend")
    synthetic.write_dataset(str(d), "trend", n_bars=3000, seed=4, timeframe="D1", drift_frac=0.15, mean_run=60)
    return str(d)


@pytest.fixture(scope="module")
def d1_zero(tmp_path_factory):
    d = tmp_path_factory.mktemp("d1zero")
    synthetic.write_dataset(str(d), "zero", n_bars=3000, seed=4, timeframe="D1")
    return str(d)


@pytest.mark.parametrize("name", ["donchian_trail", "ema_cross_trail", "tsmom"])
def test_new_strategies_are_causal_and_produce_signals(name, d1_trend):
    ds = load_dataset(d1_trend, ["EURUSD"], "D1")
    s = get_strategy(name)
    bars, dirs = s.signals(ds["EURUSD"].df, s.resolve({}))
    assert len(bars) > 5
    assert check_causality(s, ds["EURUSD"].df, {})["ok"]


def test_tsmom_signals_hand_computed():
    n = 60
    close = np.linspace(1.0, 1.6, n)
    df = pd.DataFrame({"open": close, "high": close * 1.001, "low": close * 0.999, "close": close},
                      index=pd.date_range("2020-01-01", periods=n, freq="D"))
    s = get_strategy("tsmom")
    bars, dirs = s.signals(df, s.resolve({"lookback": 10, "rebalance": 5}))
    assert list(bars) == [10, 15, 20, 25, 30, 35, 40, 45, 50, 55] and set(dirs.tolist()) == {1}
    down = df.copy()
    down["close"] = close[::-1]
    bars, dirs = s.signals(down, s.resolve({"lookback": 10, "rebalance": 5}))
    assert set(dirs.tolist()) == {-1}
    assert s.exit_spec(s.resolve({"rebalance": 5})).max_hold == 5


# ---- feasibility ------------------------------------------------------------------------------------------------
def _d1_hyp(root, hid, strat, syms=("EURUSD", "GBPUSD", "USDJPY"), extra_criteria=""):
    os.makedirs(os.path.join(root, "hypotheses"), exist_ok=True)
    hp = os.path.join(root, "hypotheses", f"{hid}.toml")
    with open(hp, "w") as f:
        f.write(scaffold(hid, strat, list(syms), "t", "2026-01-01", "D1") + extra_criteria)
    return hp


def test_feasibility_reports_counts_only_and_flags_infeasible(tmp_path, d1_trend):
    root = str(tmp_path)
    hp = _d1_hyp(root, "FZ1", "tsmom")
    h = load_hypothesis(hp)
    assert h.timeframe == "D1"
    res = feasibility(h, d1_trend, family_size_after_lock=3, permutations=1000)
    assert res["trades"]["IS"] > 50 and res["trades"]["DEV"] == res["trades"]["IS"] + res["trades"]["OOS"]
    assert {c["id"] for c in res["checks"]} >= {"S1", "S2", "P1", "N0", "H1"}
    n0 = [c for c in res["checks"] if c["id"] == "N0"][0]
    assert n0["ok"] and abs(res["alpha_adj"] - 0.05 / 3) < 1e-12
    txt = json.dumps(res)
    for forbidden in ('"mean_r"', '"win_rate"', '"net_usd"', '"gross_r"', '"px_pips"', '"by_exit"', '"r"'):
        assert forbidden not in txt
    assert res["verdict"] == "INFEASIBLE_AS_DESIGNED"          # 3 pairs cannot reach 200 trades/segment on D1
    easy = _d1_hyp(root, "FZ2", "tsmom", extra_criteria="")
    import re
    t = open(easy).read()
    t = re.sub(r"min_trades_oos = 200", "min_trades_oos = 20", t)
    t = re.sub(r"min_trades_is = 200", "min_trades_is = 20", t)
    t = re.sub(r"min_trades_holdout = 100", "min_trades_holdout = 20", t)
    open(easy, "w").write(t)
    assert feasibility(load_hypothesis(easy), d1_trend, 1, 1000)["verdict"] == "FEASIBLE"


def test_feasibility_flags_too_few_permutations(tmp_path, d1_trend):
    hp = _d1_hyp(str(tmp_path), "FZ3", "tsmom")
    res = feasibility(load_hypothesis(hp), d1_trend, family_size_after_lock=3, permutations=19)
    n0 = [c for c in res["checks"] if c["id"] == "N0"][0]
    assert not n0["ok"] and "--permutations >=" in n0["hint"]


def test_feasibility_cli_works_on_unlocked_and_logs_event_without_touching_family(tmp_path, d1_trend, capsys):
    root = str(tmp_path / "root")
    hp = _d1_hyp(root, "FZ4", "donchian_trail")
    rc = cli.main(["--root", root, "--data-dir", d1_trend, "feasibility", hp])
    assert rc == 0
    ev = registry.load(root)
    assert [e["event"] for e in ev] == ["feasibility"] and registry.family_size(root, "t") == 0
    assert os.path.exists(os.path.join(root, "reports", "FZ4"))
    assert "FEASIBILITY FZ4" in capsys.readouterr().out
    assert cli.main(["--root", root, "status"]) in (0, None)


def test_cli_new_with_timeframe_and_validate_min_bars(tmp_path, d1_trend, capsys):
    root = str(tmp_path / "root")
    assert cli.main(["--root", root, "--data-dir", d1_trend, "new", "N1", "--strategy", "tsmom", "--symbols", "EURUSD",
                     "--timeframe", "D1"]) in (0, None)
    assert load_hypothesis(os.path.join(root, "hypotheses", "N1.toml")).timeframe == "D1"
    assert cli.main(["--data-dir", d1_trend, "validate-data", "--symbols", "EURUSD", "--timeframe", "D1", "--min-bars", "2000"]) == 0
    assert cli.main(["--data-dir", d1_trend, "validate-data", "--symbols", "EURUSD", "--timeframe", "D1", "--min-bars", "5000"]) == 1


# ---- data quality -------------------------------------------------------------------------------------------------
def test_zero_spread_quality_flag(tmp_path):
    d = str(tmp_path)
    synthetic.write_dataset(d, "zero", symbols=("EURUSD",), n_bars=2000, seed=2, timeframe="D1")
    p = os.path.join(d, "EURUSD_D1.csv")
    df = pd.read_csv(p)
    df.loc[: int(len(df) * 0.5), "spread_pips"] = 0.0
    df.to_csv(p, index=False)
    q = load_symbol(p, "EURUSD").quality
    assert q["zero_spread_frac"] > 0.45 and q["spread_p90_pips"] > 0 and 240 < q["bars_per_year"] < 270
    assert any("spread 0" in w for w in quality_warnings(q))
    assert any(w.startswith("only") for w in quality_warnings(load_symbol(p, "EURUSD").quality, min_bars=10**6))


def test_symbol_attr_survives_sealing_and_slicing(d1_trend):
    ds = load_dataset(d1_trend, ["EURUSD", "GBPUSD"], "D1")
    s = sealed(ds, ds["EURUSD"].df.index[1500])
    assert s["GBPUSD"].df.attrs["symbol"] == "GBPUSD"
    assert s["GBPUSD"].df.iloc[:100].attrs.get("symbol") == "GBPUSD"


# ---- external signals ---------------------------------------------------------------------------------------------
def _ext_csv(tmp_path, ds, semantics="signal_bar_open", mutate=None):
    """Export donchian_breakout signals as an external file (so results must match the built-in strategy)."""
    s = get_strategy("donchian_breakout")
    base_warmup = s.warmup(s.resolve({}))
    rows = []
    for sym, sd in ds.items():
        bars, dirs = s.signals(sd.df, s.resolve({}))
        for b, d in zip(bars, dirs):
            if b < base_warmup:        # the built-in strategy ignores signals before its own warm-up
                continue
            if semantics == "entry_bar_open":
                if b + 1 >= sd.n:
                    continue
                t = sd.df.index[b + 1]
            else:
                t = sd.df.index[b]
            rows.append((sym.lower() if sym == "GBPUSD" else sym, t, "long" if d > 0 else "short"))
    df = pd.DataFrame(rows, columns=["symbol", "time", "direction"])
    if mutate:
        df = mutate(df)
    p = tmp_path / f"sig_{semantics}.csv"
    df.to_csv(p, index=False)
    return str(p)


def _sha(p):
    from strategy_lab.strategies.external_signals import file_sha256
    return file_sha256(p)


def _ext_params(p, **kw):
    d = {"path": p, "signals_sha256": _sha(p), "attestation": "generated from closed bars only", "sl_atr": 2.0,
         "tp_atr": 4.0, "max_hold": 48}
    d.update(kw)
    return d


@pytest.mark.parametrize("sem", ["signal_bar_open", "entry_bar_open"])
def test_external_signals_reproduce_builtin_strategy(tmp_path, zero_ds, sem):
    p = _ext_csv(tmp_path, zero_ds, sem)
    ext, base = get_strategy("external_signals"), get_strategy("donchian_breakout")
    params = ext.resolve(_ext_params(p, time_semantics=sem))
    ext.validate_params(params)
    a = run(prepare(zero_ds, ext, params, RegimeConfig()), COST)
    b = run(prepare(zero_ds, base, base.resolve({}), RegimeConfig()), COST)
    assert len(a["r"]) == len(b["r"]) > 50
    assert np.allclose(a["r"], b["r"])


def test_external_signals_guards(tmp_path, zero_ds):
    p = _ext_csv(tmp_path, zero_ds)
    ext = get_strategy("external_signals")
    with pytest.raises(RuntimeError, match="signals_sha256"):
        ext.validate_params(ext.resolve(_ext_params(p, signals_sha256="0" * 64)))
    with pytest.raises(ValueError, match="attestation"):
        ext.validate_params(ext.resolve(_ext_params(p, attestation="  ")))
    with pytest.raises(ValueError, match="time_semantics"):
        ext.validate_params(ext.resolve(_ext_params(p, time_semantics="whenever")))
    # file edited after locking -> refused at run time
    params = ext.resolve(_ext_params(p))
    with open(p, "a") as f:
        f.write("EURUSD,2024-02-01 00:00:00,long\n")
    from strategy_lab.strategies.external_signals import _load
    _load.cache_clear()
    with pytest.raises(RuntimeError, match="sha256 mismatch"):
        ext.signals(zero_ds["EURUSD"].df, params)
    # times that match no bar -> refused
    bad = _ext_csv(tmp_path, zero_ds, mutate=lambda d: d.assign(time=pd.to_datetime(d["time"]) + pd.Timedelta(minutes=17)))
    with pytest.raises(RuntimeError, match="do not match any bar"):
        ext.signals(zero_ds["EURUSD"].df, ext.resolve(_ext_params(bad)))


def test_external_signals_ignore_future_dups_and_causality_note(tmp_path, zero_ds):
    def add_future_and_dup(d):
        last = pd.to_datetime(d["time"]).max() + pd.Timedelta(days=400)
        extra = pd.DataFrame([("EURUSD", last, "long"), (d.iloc[0]["symbol"], d.iloc[0]["time"], "short")], columns=d.columns)
        return pd.concat([d, extra], ignore_index=True)
    p = _ext_csv(tmp_path, zero_ds, mutate=add_future_and_dup)
    ext, base = get_strategy("external_signals"), get_strategy("donchian_breakout")
    params = ext.resolve(_ext_params(p))
    sd = zero_ds["EURUSD"]
    b1, _ = ext.signals(sd.df, params)
    b2, _ = base.signals(sd.df, base.resolve({}))
    b2 = [b for b in b2 if b >= base.warmup(base.resolve({}))]
    assert list(b1) == list(b2)                          # future time ignored, duplicate time keeps the first row
    c = check_causality(ext, sd.df, params)
    assert c["ok"] and "NOT machine-verified" in c["note"]
    nope = ext.resolve(_ext_params(p, attestation=""))
    assert check_causality(ext, sd.df, nope)["ok"] is False


def test_external_signals_full_dev_run_and_report_note(tmp_path, zero_dir):
    ds = load_dataset(zero_dir, ["EURUSD", "GBPUSD", "USDJPY"])
    p = _ext_csv(tmp_path, ds)
    root = str(tmp_path / "root")
    os.makedirs(os.path.join(root, "hypotheses"))
    hp = os.path.join(root, "hypotheses", "EX1.toml")
    open(hp, "w").write(scaffold("EX1", "external_signals", ["EURUSD", "GBPUSD", "USDJPY"], "t", "2026-01-01"))
    txt = open(hp).read()
    for k, v in (("path", json.dumps(p)), ("signals_sha256", json.dumps(_sha(p))),
                 ("attestation", '"closed-bar donchian export (test)"')):
        import re
        txt = re.sub(rf"^{k} = .*$", lambda _m, s=f"{k} = {v}": s, txt, flags=re.M)
    txt = txt.replace("tp_atr = 0.0", "tp_atr = 4.0")
    open(hp, "w").write(txt)
    lk = create_lock(hp, zero_dir)
    registry.append(root, {"event": "lock", "hypothesis_id": "EX1", "family": "t", "hash": lk["hash"]})
    h, _ = verify_lock(hp, zero_dir)
    res = run_dev(h, zero_dir, root, 10, 1)
    assert res["verdict"] != "PASS_DEV"
    assert "NOT machine-verified" in res["causality"]["note"]
    from strategy_lab.report import to_markdown
    md = to_markdown(res)
    assert "NOT machine-verified" in md and "mean gross R" in md and "zero-spread frac" in md


# ---- D1 end to end ------------------------------------------------------------------------------------------------
def test_d1_dev_run_end_to_end(tmp_path, d1_zero):
    root = str(tmp_path / "root")
    hp = _d1_hyp(root, "D1A", "donchian_trail")
    lk = create_lock(hp, d1_zero)
    registry.append(root, {"event": "lock", "hypothesis_id": "D1A", "family": "t", "hash": lk["hash"]})
    h, _ = verify_lock(hp, d1_zero)
    res = run_dev(h, d1_zero, root, 20, 1)
    assert res["verdict"] in {"INSUFFICIENT_SAMPLE", "FAIL_DEV"}          # zero-edge data must never pass
    m = res["metrics"]["DEV"]
    assert m["mean_gross_r"] is not None and m["mean_cost_r"] > 0 and m["mean_hold_bars"] >= 1
    assert "TRAIL" in json.dumps(res["breakdown_informational"]) or "SL" in json.dumps(res["breakdown_informational"])


# ---- MT5 export conversion ---------------------------------------------------------------------------------------
def _load_export():
    spec = importlib.util.spec_from_file_location("export_mt5", os.path.join(ROOT, "scripts", "export_mt5.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_export_rates_to_frame():
    ex = _load_export()
    dt = np.dtype([("time", "i8"), ("open", "f8"), ("high", "f8"), ("low", "f8"), ("close", "f8"),
                   ("tick_volume", "i8"), ("spread", "i4"), ("real_volume", "i8")])
    rates = np.array([(1704067200, 1.1, 1.2, 1.0, 1.15, 100, 12, 0), (1704153600, 1.15, 1.2, 1.1, 1.18, 90, 0, 0),
                      (1704153600, 9, 9, 9, 9, 1, 5, 0)], dtype=dt)
    df = ex.rates_to_frame(rates, point=0.00001, symbol="EURUSD")
    assert list(df.columns) == ["time", "open", "high", "low", "close", "volume", "spread_pips"]
    assert len(df) == 2 and df["time"].iloc[0] == pd.Timestamp("2024-01-01")
    assert df["spread_pips"].tolist() == [1.2, 0.0]                       # 12 points * 1e-5 / 1e-4
    floored = ex.rates_to_frame(rates, 0.00001, "EURUSD", min_spread_pips=0.5)
    assert floored["spread_pips"].tolist() == [1.2, 0.5]
    jpy = ex.rates_to_frame(rates, 0.001, "USDJPY")
    assert jpy["spread_pips"].iloc[0] == pytest.approx(1.2)               # 12 * 0.001 / 0.01
    gold = ex.rates_to_frame(rates, 0.01, "XAUUSD", min_spread_pips=0.5)
    assert gold["spread_pips"].iloc[1] == 0.0                             # floor never applied to metals
    assert ex.rates_to_frame([], 0.0001, "EURUSD").empty


def test_all_hypothesis_files_load_and_drafts_are_d1_unlocked():
    for p in sorted(glob.glob(os.path.join(ROOT, "hypotheses", "*.toml"))):
        h = load_hypothesis(p)
        assert len(h.hash()) == 64
        if os.path.basename(p)[:4] in ("H007", "H008", "H009"):
            assert h.timeframe == "D1" and h.family == "r2-d1" and not os.path.exists(p + ".lock.json")
            assert h.criteria.min_trades_is == 150 and "XAUUSD" in h.symbols


def test_export_drops_forming_bar_and_feasibility_family_size_option(tmp_path, d1_trend, capsys):
    ex = _load_export()
    df = pd.DataFrame({"time": pd.date_range("2024-01-01", periods=4), "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0,
                       "volume": 1, "spread_pips": 0.5})
    out = ex.drop_forming_bar(df)
    assert len(out) == 3 and out["time"].iloc[-1] == pd.Timestamp("2024-01-03")
    assert ex.drop_forming_bar(df.iloc[:0]).empty
    root = str(tmp_path / "root")
    hp = _d1_hyp(root, "FZ5", "tsmom")
    assert cli.main(["--root", root, "--data-dir", d1_trend, "feasibility", hp, "--family-size", "3"]) == 0
    res = json.load(open(os.path.join(root, "reports", "FZ5", os.listdir(os.path.join(root, "reports", "FZ5"))[0]
                                      if os.listdir(os.path.join(root, "reports", "FZ5"))[0].endswith(".json")
                                      else [f for f in os.listdir(os.path.join(root, "reports", "FZ5")) if f.endswith(".json")][0])))
    assert res["family_size_after_lock"] == 3 and abs(res["alpha_adj"] - 0.05 / 3) < 1e-12
