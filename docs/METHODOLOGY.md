# Methodology

## 1. Simulation conventions (`engine.py`)
Same cost conventions as the project's `backtest/replay_backtest.py`:
- Signal on a closed bar *t* -> entry at the open of bar *t+1*. OHLC are **bid**. Long enters at ask (`open + spread`), short at bid.
- Long exits trigger on bid prices; short exits trigger on ask (`bid + that bar's spread`).
- SL/TP are ATR multiples measured at the signal bar and placed around the entry-bar bid open. SL fills at the worse of SL and the bar open
  (gaps); TP fills at the TP price. Both touched in one bar: SL first (`adverse`, default) or the O-L-H-C / O-H-L-C path (`ohlc`).
- Time stop exits at the close of the last allowed bar. One position per symbol. No swap, no slippage.
- Commission = `commission_per_lot` (round turn) / pip value at entry, converted to pips. `R = net pips / stop-distance pips`.
- Trades whose exit would fall after the end of the (possibly sealed) data are marked `DATA_END` and **dropped**; the count is reported.

## 2. Segments and sealing
The time span of the data is split by **time**: IS (50%) | OOS (25%) | HOLDOUT (25%). Development runs receive a dataset truncated at the
holdout start (`SymbolData.until`), so the holdout is not merely ignored but absent (tested: altering holdout prices does not change any
development number). The holdout run uses the full history for indicator warm-up and counts only entries after the holdout start.

## 3. Null models (`nulls.py`)
Statistic: mean net R per trade in a window.
- **shift**: every symbol's raw signals are circularly shifted by a random offset (>= max(500 bars, 5% of the series)), then regime/warm-up filters
  are applied at the new bars and the same exits/costs are simulated. Keeps frequency, clustering, volatility context and costs; breaks the
  alignment between signal and future price.
- **flip**: real entry times, direction randomised with p = 0.5 (tests directional skill only).
p = (1 + #{null >= observed}) / (1 + B). Permutations with fewer than 10 trades are discarded (and counted).
Gate criterion `N0` requires `1/(B+1) <= alpha_adj`, otherwise a pass is impossible: raise `--permutations`.

## 4. Multiple testing
`alpha_adj = alpha / (number of hypotheses locked in the same family)`. Hypotheses in the family are locked **before** results are seen,
so the family size cannot be reduced after the fact. Dev re-runs of a hash are refused unless flagged `--rerun`.
The holdout is a second, independent test (`holdout_alpha`, default 0.10), so a zero-edge strategy passes both with probability of order
`alpha_adj * holdout_alpha`, before the other criteria.

## 5. Gate A criteria (defaults, all pre-registered per hypothesis)
Development: sample size (IS, OOS), net expectancy > 0 in IS **and** OOS, cluster-robust t >= 2 (weekly clusters), shift- and flip-null
p <= alpha_adj, >= 67% of equal-time folds positive (>= 3 valid folds), >= 75% of +/-20% parameter variants positive, positive under
spread x1.5 and commission x1.5, Monte Carlo p95 drawdown <= 25% at 0.5% risk per trade, causality test clean.
Verdicts: `INSUFFICIENT_SAMPLE` (not enough trades to conclude), `FAIL_DEV`, `PASS_DEV`; then `PASS_HOLDOUT` / `FAIL_HOLDOUT` (one shot).

## 6. What the numbers can and cannot tell you (calibration on synthetic data)
Measured with this tool on synthetic H1 data (3 symbols x 12,000 bars unless noted; Donchian 20, realistic spread + $7/lot):
- **No edge, no costs** (20 datasets): shift/flip p-values averaged 0.34-0.51 across the two strategies and fell below 0.05 in 2 of 20 runs (nominal 5%); `PASS_DEV` 2/20 for Donchian,
  0/20 for EMA cross. This is the false-positive level of a single development test, before the holdout and the family correction.
- **No edge, with costs**: fails (expectancy is negative), as it should.
- **Planted persistent-drift edge, 10 symbols x 18,000 bars (about 4,900 trades):**
  drift 0.03-0.06 sigma/bar gave net-negative expectancy after costs; drift 0.10 gave 0.03-0.09 R/trade and was *not* promoted in any of 4 datasets
  (the best case, 0.089 R with t 4.1, failed only the drawdown criterion: p95 31% vs the 25% limit); drift 0.13 and 0.16 gave 0.21 R (t 8.7) and 0.32 R (t 12.8) and passed.
- Practical reading: with data of the size the project can export (about 10 symbols x 3 years), expect to **detect net edges of roughly >= 0.1-0.2 R per trade**.
  Smaller real edges will end as `FAIL_DEV` or `INSUFFICIENT_SAMPLE`. That conservatism is deliberate: a false promotion is much more expensive than a miss.

## 7. Known limitations
H1 bars only; no slippage/swap; one position per symbol and no portfolio-level cap; Monte Carlo ignores concurrency across symbols;
exits are ATR stop/target/time only (no trailing in v1); regime states use a simple efficiency-ratio / volatility-percentile definition
fixed in the hypothesis; breakdown tables are informational and uncorrected; broker time is kept as-is (use `timeutil.utc_hours` for session rules);
the 3-way time split assumes the data is long enough for each segment to have a few hundred trades.
