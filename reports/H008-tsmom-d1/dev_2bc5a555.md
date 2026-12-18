# DEV report: H008-tsmom-d1  ->  **FAIL_DEV**

- Hypothesis hash: `2bc5a55588e9e8706019aefef2be666146a5b5dcda1af2a32f5dfac5b9781d6e`  | tool v1.1.0  | seed 1  | permutations 1000
- Strategy: `tsmom`  params {"lookback": 252, "rebalance": 21, "sl_atr": 4.0, "tp_atr": 0.0, "max_hold": 21, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP, XAUUSD  | family `r2-d1` (size 3, alpha 0.05 -> adjusted 0.0167)
- Segments: start 2011-12-20 00:00:00 | OOS from 2019-06-19 00:00:00 | HOLDOUT from 2023-03-19 00:00:00 | end 2026-12-17 00:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 9

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 801 | >= | 150 | PASS |  |
| S2 | sample | trades in OOS | 451 | >= | 100 | PASS |  |
| E1 | edge | net expectancy R/trade (IS) | 0.013 | > | 0.000 | PASS |  |
| E2 | edge | net expectancy R/trade (OOS) | 0.034 | > | 0.000 | PASS |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | 0.642 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.017 | PASS | alpha=0.05, family 'r2-d1' size=3 |
| N1 | null | shift-null p-value (DEV mean R) | 0.116 | <= | 0.017 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.069 | <= | 0.017 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.500 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.667 | >= | 0.750 | FAIL |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | 0.020 | > | 0.000 | PASS |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 27.321 | <= | 25.000 | FAIL |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R (net) | mean gross R | mean cost R | mean hold bars | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS | 801 | 0.013 | 0.017 | 0.004 | 19.615 | 10.542 | 0.511 | 1.047 | 1.004 | 10828.415 | 0.375 | 34.733 |
| OOS | 451 | 0.034 | 0.038 | 0.004 | 19.678 | 15.350 | 0.494 | 1.126 | 1.151 | 890.875 | 0.528 | 15.761 |
| DEV | 1252 | 0.021 | 0.025 | 0.004 | 19.638 | 25.892 | 0.505 | 1.075 | 1.055 | 11719.289 | 0.642 | 34.733 |

`gross R` = before spread and commission; `cost R` = spread + commission in R units; net = gross - cost. A strategy whose gross R is positive but smaller than cost R is a cost problem, not a signal problem.

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | 0.013 | -0.012 | 0.031 | 81.200 | 0.189 | 1000 |
| shift | OOS | 0.034 | 0.002 | 0.056 | 82.500 | 0.176 | 1000 |
| shift | DEV | 0.021 | -0.007 | 0.031 | 88.500 | 0.116 | 1000 |
| flip | IS | 0.013 | -0.005 | 0.034 | 77.700 | 0.224 | 1000 |
| flip | OOS | 0.034 | -0.014 | 0.037 | 93.200 | 0.069 | 1000 |
| flip | DEV | 0.021 | -0.008 | 0.023 | 93.200 | 0.069 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 111 | 0.079 | True |
| 2 | 230 | 0.078 | True |
| 3 | 230 | -0.001 | True |
| 4 | 230 | -0.070 | True |
| 5 | 230 | 0.085 | True |
| 6 | 221 | -0.019 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| lookback | 0.800 | 202 | 1280 | 0.014 | True |
| lookback | 1.200 | 302 | 1231 | -0.012 | False |
| rebalance | 0.800 | 17 | 1553 | 0.011 | True |
| rebalance | 1.200 | 25 | 1052 | -0.005 | False |
| sl_atr | 0.800 | 3.200 | 1252 | 0.022 | True |
| sl_atr | 1.200 | 4.800 | 1252 | 0.016 | True |

## Cost stress
spread x1.5, commission x1.5: n=1251, mean R=0.020, net USD=11381.60

## Monte Carlo (risk, not edge)
n=1252 trades, 5000 paths, risk 0.5% per trade, actual max DD 16.1%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 10.200 | 18.680 | 23.349 | 0.006 | 0.913 | 1.125 | 0.172 |
| block | 14.813 | 27.321 | 33.228 | 0.084 | 0.833 | 1.126 | 0.267 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 125 | 0.005 | 1002.257 |
| USDJPY | 125 | 0.108 | 4608.304 |
| GBPUSD | 125 | 0.033 | 1010.740 |
| AUDUSD | 125 | 0.024 | 398.669 |
| USDCHF | 125 | -0.051 | -1553.189 |
| NZDUSD | 125 | 0.026 | 167.763 |
| EURJPY | 125 | 0.065 | 3288.906 |
| GBPJPY | 125 | 0.100 | 6755.078 |
| EURGBP | 125 | -0.060 | -2499.381 |
| XAUUSD | 127 | -0.042 | -1459.859 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 621 | 0.012 |
| SHORT | 631 | 0.029 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 203 | -1.004 |
| TIME | 1049 | 0.219 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| RANGE | 655 | 0.058 |
| MIXED | 361 | -0.003 |
| TREND | 236 | -0.046 |

## Data quality
| symbol | bars | first | last | dups | bad OHLC | max gap h | median spread | spread p90 | zero-spread frac | bars/year |
|---|---|---|---|---|---|---|---|---|---|---|
| EURUSD | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.700 | 0.000 | 259.530 |
| USDJPY | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.900 | 0.000 | 259.530 |
| GBPUSD | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 1.100 | 0.000 | 259.530 |
| AUDUSD | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.900 | 0.000 | 259.530 |
| USDCHF | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.900 | 0.000 | 259.530 |
| NZDUSD | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 2.100 | 0.000 | 259.530 |
| EURJPY | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.900 | 0.000 | 259.530 |
| GBPJPY | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 2.900 | 0.000 | 259.530 |
| EURGBP | 3891 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.500 | 0.700 | 0.000 | 259.530 |
| XAUUSD | 3908 | 2011-12-20 00:00:00 | 2026-12-17 00:00:00 | 0 | 0 | 96.000 | 0.000 | 0.200 | 0.731 | 260.664 |

## Limitations of this test
- Bars only (H1/D1): intrabar order of SL/TP inside one bar is unknowable; default policy is adverse (SL first).
- No slippage, swap/rollover, requotes or partial fills. Spread is the per-bar exported spread; commission is a flat round-turn rate.
- One position per symbol; no portfolio-level exposure cap and no grid/hedge logic. Monte Carlo treats trades as sequential (concurrency ignored).
- Exits are ATR stop / ATR target / time stop, plus an ATR trailing stop (v1.1, only when a strategy sets trail_atr). Indicator-based exits are not modelled.
- Swap/rollover is not modelled: for multi-day (D1) holds it can be material, positive or negative, and is not in these numbers.
- Per-symbol/direction/regime tables are INFORMATIONAL: they are not multiplicity-corrected and must not be used to cherry-pick a subset after the fact.
- Passing Gate A is necessary, not sufficient: Shadow (forward), Demo and small live stages must follow before any capital is at risk.
