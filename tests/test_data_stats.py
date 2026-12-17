import numpy as np
import pandas as pd
import pytest

from strategy_lab import data as D
from strategy_lab.montecarlo import monte_carlo
from strategy_lab.stats import cluster_t, metrics


def test_load_symbol_cleans_and_reports(tmp_path):
    df = pd.DataFrame({"time": ["2024-01-01 00:00", "2024-01-01 01:00", "2024-01-01 01:00", "2024-01-01 03:00", "2024-01-01 04:00"],
                       "open": [1.1, 1.1, 1.1, "x", 1.1], "high": [1.101] * 5, "low": [1.099] * 5, "close": [1.1] * 5})
    p = tmp_path / "EURUSD_H1.csv"
    df.to_csv(p, index=False)
    sd = D.load_symbol(str(p), "EURUSD", default_spread_pips=0.8)
    q = sd.quality
    assert q["duplicates_dropped"] == 1 and q["nan_rows_dropped"] == 1 and sd.n == 3
    assert (sd.spread_pips == 0.8).all()                       # missing spread column -> default


def test_missing_columns_raise(tmp_path):
    p = tmp_path / "X_H1.csv"
    pd.DataFrame({"time": ["2024-01-01"], "open": [1.0]}).to_csv(p, index=False)
    with pytest.raises(ValueError):
        D.load_symbol(str(p), "X")


def test_fingerprint_changes_with_content(zero_dir, tmp_path):
    a = D.fingerprint(zero_dir, ["EURUSD"])
    import shutil
    shutil.copy(f"{zero_dir}/EURUSD_H1.csv", tmp_path / "EURUSD_H1.csv")
    assert D.fingerprint(str(tmp_path), ["EURUSD"]) == a
    with open(tmp_path / "EURUSD_H1.csv", "a") as f:
        f.write("2030-01-01 00:00:00,1,1,1,1,1,1\n")
    assert D.fingerprint(str(tmp_path), ["EURUSD"]) != a


def test_sealed_view_has_no_future_bars(zero_ds):
    sd = zero_ds["EURUSD"]
    cut = sd.df.index[len(sd.df) // 2]
    s = D.sealed(zero_ds, cut)["EURUSD"]
    assert s.df.index.max() < cut and s.n == len(s.pip_value) == len(s.c)


def test_pip_value_cross_uses_quote_series(zero_ds):
    # USDJPY: base USD -> per_pip_quote/price ; check against manual
    sd = zero_ds["USDJPY"]
    assert sd.pip_value[10] == pytest.approx(0.01 * 100000 / sd.c[10])
    assert zero_ds["EURUSD"].pip_value[0] == pytest.approx(10.0)


def test_cluster_t_matches_plain_t_for_iid_and_is_lower_for_clustered():
    rng = np.random.default_rng(1)
    r = rng.normal(0.05, 1.0, 4000)
    t = np.arange(4000, dtype=np.int64) * 3600 * 10**9
    plain = r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))
    assert cluster_t(r, t) == pytest.approx(plain, rel=0.2)
    # strongly clustered: one shared shock per week -> clustered t must shrink
    weeks = (t // (7 * 24 * 3600 * 10**9)).astype(int)
    shock = rng.normal(0, 1.0, weeks.max() + 1)[weeks]
    rc = shock + rng.normal(0.0, 0.3, len(shock))
    plain_c = rc.mean() / (rc.std(ddof=1) / np.sqrt(len(rc)))
    assert abs(cluster_t(rc, t)) < abs(plain_c)


def test_metrics_basic():
    r = np.array([1.0, -0.5, 2.0, -1.0])
    m = metrics(r, r * 10, np.arange(4, dtype=np.int64) * 10**9)
    assert m["n"] == 4 and m["mean_r"] == pytest.approx(0.375) and m["pf"] == pytest.approx(3.0 / 1.5)
    assert m["win_rate"] == 0.5 and m["max_dd_r"] == pytest.approx(1.0)
    assert metrics(np.array([]), np.array([]), np.array([]))["n"] == 0


def test_monte_carlo_properties():
    flat = monte_carlo(np.full(200, 0.1), 1.0, paths=300, seed=1)
    assert flat["dd_p95_worst"] == pytest.approx(0.0, abs=1e-9) and flat["iid"]["p_loss"] == 0.0
    rng = np.random.default_rng(2)
    r = rng.normal(0.0, 1.0, 400)
    lo = monte_carlo(r, 0.5, paths=500, seed=3)["dd_p95_worst"]
    hi = monte_carlo(r, 2.0, paths=500, seed=3)["dd_p95_worst"]
    assert hi > lo > 0
    assert monte_carlo(r[:5], 1.0)["n"] == 5 and "error" in monte_carlo(r[:5], 1.0)
    a = monte_carlo(r, 1.0, paths=200, seed=9)
    b = monte_carlo(r, 1.0, paths=200, seed=9)
    assert a == b                                                # deterministic
