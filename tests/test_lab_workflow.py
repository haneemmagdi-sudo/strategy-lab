import json
import os
import shutil

import numpy as np
import pytest

from strategy_lab import cli, registry
from strategy_lab.data import load_dataset
from strategy_lab.hypothesis import create_lock, load_hypothesis, lock_path, scaffold, verify_lock
from strategy_lab.nulls import summarize
from strategy_lab.report import to_markdown, write_report
from strategy_lab.runner import run_dev, run_holdout

SYMS = ["EURUSD", "GBPUSD", "USDJPY"]


def make_hyp(root, data_dir, hid="T1", strategy="donchian_breakout", family="t", extra=""):
    os.makedirs(os.path.join(root, "hypotheses"), exist_ok=True)
    hp = os.path.join(root, "hypotheses", f"{hid}.toml")
    with open(hp, "w") as f:
        f.write(scaffold(hid, strategy, SYMS, family, "2026-01-01") + extra)
    return hp


def lock(root, hp, data_dir):
    lk = create_lock(hp, data_dir)
    registry.append(root, {"event": "lock", "hypothesis_id": lk["hypothesis_id"], "family": lk["family"], "hash": lk["hash"]})
    return lk


def test_scaffold_loads_and_hash_is_stable_across_comments(tmp_path, trend_dir):
    hp = make_hyp(str(tmp_path), trend_dir)
    h1 = load_hypothesis(hp).hash()
    with open(hp, "a") as f:
        f.write("\n# a comment changes nothing\n")
    assert load_hypothesis(hp).hash() == h1


def test_lock_is_immutable_and_detects_edits_and_data_changes(tmp_path, trend_dir):
    root = str(tmp_path / "root")
    hp = make_hyp(root, trend_dir)
    lock(root, hp, trend_dir)
    with pytest.raises(FileExistsError):
        create_lock(hp, trend_dir)
    verify_lock(hp, trend_dir)                                                  # ok
    txt = open(hp).read().replace("lookback = 20", "lookback = 21")
    open(hp, "w").write(txt)
    with pytest.raises(RuntimeError, match="hash mismatch"):
        verify_lock(hp, trend_dir)
    open(hp, "w").write(txt.replace("lookback = 21", "lookback = 20"))
    verify_lock(hp, trend_dir)
    d2 = str(tmp_path / "data2")
    shutil.copytree(trend_dir, d2)
    with open(os.path.join(d2, "EURUSD_H1.csv"), "a") as f:
        f.write("2031-01-01 00:00:00,1.1,1.1,1.1,1.1,1,1\n")
    with pytest.raises(RuntimeError, match="fingerprint"):
        verify_lock(hp, d2)
    with pytest.raises(RuntimeError, match="not locked"):
        verify_lock(make_hyp(root, trend_dir, hid="T2"), trend_dir)


def edit(path, old, new):
    txt = open(path).read()
    assert old in txt
    with open(path, "w") as f:
        f.write(txt.replace(old, new))


def test_bad_hypothesis_files_are_rejected(tmp_path, trend_dir):
    root = str(tmp_path)
    for extra, msg in (("\n[criteria]\nbogus = 1\n", "unknown keys"),):
        hp = make_hyp(root, trend_dir, hid="B1")
        edit(hp, "[criteria]\n", "[criteria]\nbogus = 1\n")
        with pytest.raises(ValueError, match=msg):
            load_hypothesis(hp)
    hp = make_hyp(root, trend_dir, hid="B2")
    edit(hp, "lookback = 20", "lookbak = 20")
    with pytest.raises(KeyError):
        load_hypothesis(hp)
    hp = make_hyp(root, trend_dir, hid="B3")
    edit(hp, "lot = 0.10", "lot = 0.10\nspread_mult = 2.0")
    with pytest.raises(ValueError, match="reserved"):
        load_hypothesis(hp)


def test_summarize_p_value_formula():
    null = np.array([0.0, 0.1, 0.2, 0.3, np.nan])
    s = summarize(0.25, null)
    assert s["valid"] == 4 and s["p_value"] == pytest.approx((1 + 1) / (1 + 4))
    assert summarize(float("nan"), null)["p_value"] is None


def test_dev_run_end_to_end_and_report(tmp_path, trend_dir):
    root = str(tmp_path / "r")
    hp = make_hyp(root, trend_dir)
    lock(root, hp, trend_dir)
    h, _ = verify_lock(hp, trend_dir)
    res = run_dev(h, trend_dir, root, 10, 1)
    assert res["verdict"] in {"PASS_DEV", "FAIL_DEV", "INSUFFICIENT_SAMPLE"}
    ids = [c["id"] for c in res["criteria"]]
    assert {"S1", "S2", "E1", "E2", "E3", "N0", "N1", "N2", "P1", "P2", "P3", "M1", "C1"} <= set(ids)
    md = to_markdown(res)
    assert "Gate criteria" in md and "INFORMATIONAL" in md and "Limitations" in md
    path = write_report(res, root)
    assert os.path.exists(path) and os.path.exists(path.replace(".md", ".json"))
    json.load(open(path.replace(".md", ".json")))
    # permutations too few to resolve alpha: N0 must fail and block a pass
    assert [c for c in res["criteria"] if c["id"] == "N0"][0]["passed"] is False
    assert res["verdict"] != "PASS_DEV"


def test_dev_rerun_is_blocked_unless_flagged(tmp_path, trend_dir):
    root = str(tmp_path / "r")
    hp = make_hyp(root, trend_dir)
    lock(root, hp, trend_dir)
    h, _ = verify_lock(hp, trend_dir)
    res = run_dev(h, trend_dir, root, 30, 1)
    registry.append(root, {"event": "dev_run", "hypothesis_id": h.id, "family": h.family, "hash": res["hash"], "verdict": res["verdict"]})
    with pytest.raises(RuntimeError, match="already exists"):
        run_dev(h, trend_dir, root, 30, 2)
    again = run_dev(h, trend_dir, root, 30, 2, rerun=True)
    assert again["rerun"] and again["prior_dev_runs"] == 1


def test_family_size_tightens_alpha(tmp_path, trend_dir):
    root = str(tmp_path / "r")
    hp1 = make_hyp(root, trend_dir, "F1", family="fam")
    lock(root, hp1, trend_dir)
    hp2 = make_hyp(root, trend_dir, "F2", family="fam")
    lock(root, hp2, trend_dir)
    hp3 = make_hyp(root, trend_dir, "F3", family="other")
    lock(root, hp3, trend_dir)
    assert registry.family_size(root, "fam") == 2 and registry.family_size(root, "other") == 1
    h, _ = verify_lock(hp1, trend_dir)
    res = run_dev(h, trend_dir, root, 30, 1)
    assert res["family_size"] == 2 and res["alpha_adj"] == pytest.approx(0.025)


def test_holdout_is_sealed_from_the_dev_run(tmp_path, trend_dir):
    """Changing ONLY holdout-period prices must not change any dev-run number."""
    import pandas as pd
    root = str(tmp_path / "r")
    hp = make_hyp(root, trend_dir)
    lock(root, hp, trend_dir)
    h, _ = verify_lock(hp, trend_dir)
    base = run_dev(h, trend_dir, root, 40, 3)
    d2 = str(tmp_path / "d2")
    shutil.copytree(trend_dir, d2)
    t_hold = pd.Timestamp(base["segments"]["holdout_start"])
    rng = np.random.default_rng(0)
    for s in SYMS:
        p = os.path.join(d2, f"{s}_H1.csv")
        df = pd.read_csv(p, parse_dates=["time"])
        m = df["time"] >= t_hold
        noise = np.exp(np.cumsum(rng.normal(0, 0.01, int(m.sum()))))
        for col in ("open", "high", "low", "close"):
            df.loc[m, col] = df.loc[m, col].to_numpy() * noise
        df.to_csv(p, index=False)
    h2 = load_hypothesis(hp)
    other = run_dev(h2, d2, root, 40, 3, rerun=True)
    keys = ("metrics", "nulls", "folds", "perturbation", "stress", "monte_carlo")
    for k in keys:
        assert json.dumps(base[k], sort_keys=True, default=float) == json.dumps(other[k], sort_keys=True, default=float), k
    assert base["segments"] == other["segments"]


def test_holdout_requires_pass_and_is_one_shot(tmp_path, trend_dir):
    root = str(tmp_path / "r")
    hp = make_hyp(root, trend_dir)
    lock(root, hp, trend_dir)
    h, _ = verify_lock(hp, trend_dir)
    with pytest.raises(RuntimeError, match="stays sealed"):
        run_holdout(h, trend_dir, root, 30, 1)
    registry.append(root, {"event": "dev_run", "hypothesis_id": h.id, "family": h.family, "hash": h.hash(), "verdict": "PASS_DEV", "report_path": "x"})
    res = run_holdout(h, trend_dir, root, 60, 1)
    assert res["phase"] == "holdout" and res["verdict"].endswith("HOLDOUT") or res["verdict"].startswith("INSUFFICIENT")
    assert "Gate criteria" in to_markdown(res)
    registry.append(root, {"event": "holdout_run", "hypothesis_id": h.id, "family": h.family, "hash": h.hash(), "verdict": res["verdict"]})
    with pytest.raises(RuntimeError, match="already used"):
        run_holdout(h, trend_dir, root, 30, 1)


def test_cli_selftest_end_to_end():
    assert cli.main(["selftest", "--bars", "9000", "--permutations", "100"]) == 0


def test_cli_status_and_list_and_new(tmp_path, capsys):
    root = str(tmp_path)
    assert cli.main(["--root", root, "list"]) in (0, None)
    assert "donchian_breakout" in capsys.readouterr().out
    assert cli.main(["--root", root, "new", "H9", "--strategy", "ema_cross"]) in (0, None)
    assert os.path.exists(os.path.join(root, "hypotheses", "H9.toml"))
    assert cli.main(["--root", root, "new", "H9", "--strategy", "ema_cross"]) == 2
    assert cli.main(["--root", root, "status"]) in (0, None)
