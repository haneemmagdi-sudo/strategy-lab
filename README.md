# Strategy Lab

A research bench that sits **next to** the Forex Trading System (Zone Trade) project. Strategies are built, attacked and
either rejected or promoted here. Nothing reaches the production project until it has survived the gates below.

> Status of every strategy is **unproven until Gate A (holdout) is passed, then Shadow, Demo and small live stages**.
> This is research tooling, not investment advice.

## Why it exists
The project's diagnostic (Dec 2026) found no demonstrated edge in the current council signals. The lab answers one
question for any candidate: *does it make money after spread and commission, in its own environment, better than chance,
on data it never saw?* Failing is an acceptable and cheap outcome; being fooled is not.

## What is different from an ordinary backtest
| Safeguard | How |
|---|---|
| Pre-registration | A TOML hypothesis (idea, parameters, symbols, regime, acceptance criteria) is **locked** (hash + data fingerprint) before any run. Edit it and the run is refused. |
| Sealed holdout | The last 25% of time is physically removed from development runs, and can be opened **once**, only after a recorded `PASS_DEV`. |
| Honest nulls | The result is ranked against (a) circularly time-shifted signals and (b) random direction at the real entry times, with the same exits and costs. |
| Multiple testing | Every locked hypothesis in a `family` tightens alpha for all (Bonferroni) and is logged in `registry/registry.jsonl`. Re-running a hash to chase a pass is refused. |
| Robustness | Period folds, +/-20% parameter perturbation, cost stress (spread x1.5, commission x1.5). |
| Risk | Monte Carlo (iid + block bootstrap) of drawdown at a stated risk per trade. This measures risk, not edge. |
| Integrity | Causality test: signals must not change when future bars are removed. |

## Quick start
```bash
python -m pip install numpy pandas pytest
python -m pytest -q                      # unit + end-to-end tests
python -m strategy_lab selftest          # zero-edge data must FAIL, planted-edge data must PASS
python -m strategy_lab list
```
Data: `{SYMBOL}_H1.csv` in the project's export format (`time` broker server time, `open high low close volume spread_pips`,
OHLC = bid). Point the lab at a folder **outside the lab and outside the project's tracked files**:
```bash
set LAB_DATA_DIR=F:\config\_lab_data\h1_3y          # Windows (or pass --data-dir)
python -m strategy_lab validate-data --symbols EURUSD,USDJPY,GBPUSD            # add --timeframe D1 for daily data
python -m strategy_lab feasibility hypotheses/H001-donchian-all.toml            # counts-only check BEFORE locking (v1.1)
python -m strategy_lab lock hypotheses/H001-donchian-all.toml
python -m strategy_lab dev  hypotheses/H001-donchian-all.toml --permutations 1000 --seed 1
python -m strategy_lab holdout hypotheses/H001-donchian-all.toml     # only after PASS_DEV; one shot
python -m strategy_lab status
```
Reports are written to `reports/<hypothesis-id>/` (markdown + json) and are committed; data and trade tables are not.

## Layout
```
strategy_lab/   engine, strategies/, regimes, nulls, robustness, montecarlo, feasibility, hypothesis(lock), registry, runner, report, cli
scripts/        export_mt5.py (D1/H4/H1 exporter from a running MT5 terminal; read-only)
hypotheses/     H001..H006 (R1, locked, evaluated) and H007..H009 (R2 drafts, D1, unlocked until the owner approves)
registry/       append-only research log (committed)
reports/        gate reports (committed)
docs/           METHODOLOGY.md, WORKFLOW.md, ROUNDS.md (what each research round tested and concluded)
tests/          pytest suite
```

## Adding a strategy
Subclass `Strategy` (`strategy_lab/strategy.py`), return `(bars, directions)` using only data up to each signal bar, register it
with `@register`, add a causality test, then `lab new H0xx --strategy your_strategy`. Keep parameters few and canonical.

See `docs/METHODOLOGY.md` for the statistics and calibration, `docs/WORKFLOW.md` for the path from lab to production.
