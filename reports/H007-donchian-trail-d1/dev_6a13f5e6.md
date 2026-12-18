# DEV report: H007-donchian-trail-d1  ->  **FAIL_DEV**

- Hypothesis hash: `6a13f5e66fe919545d361cb027b48ec106f35881ae7b68faaf7f5680680653c4`  | tool v1.1.0  | seed 1  | permutations 1000
- Strategy: `donchian_trail`  params {"lookback": 55, "sl_atr": 3.0, "trail_atr": 3.0, "tp_atr": 0.0, "max_hold": 250, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP, XAUUSD  | family `r2-d1` (size 3, alpha 0.05 -> adjusted 0.0167)
- Segments: start 2011-12-20 00:00:00 | OOS from 2019-06-19 00:00:00 | HOLDOUT from 2023-03-19 00:00:00 | end 2026-12-17 00:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 3

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 338 | >= | 150 | PASS |  |
| S2 | sample | trades in OOS | 182 | >= | 100 | PASS |  |
| E1 | edge | net expectancy R/trade (IS) | 0.025 | > | 0.000 | PASS |  |
| E2 | edge | net expectancy R/trade (OOS) | 0.009 | > | 0.000 | PASS |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | 0.363 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.017 | PASS | alpha=0.05, family 'r2-d1' size=3 |
| N1 | null | shift-null p-value (DEV mean R) | 0.166 | <= | 0.017 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.275 | <= | 0.017 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.500 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.750 | >= | 0.750 | PASS |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | 0.018 | > | 0.000 | PASS |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 25.379 | <= | 25.000 | FAIL |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R (net) | mean gross R | mean cost R | mean hold bars | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS | 338 | 0.025 | 0.031 | 0.006 | 20.479 | 8.456 | 0.349 | 1.065 | 1.986 | -1995.126 | 0.348 | 26.502 |
| OOS | 182 | 0.009 | 0.014 | 0.005 | 20.538 | 1.569 | 0.357 | 1.025 | 1.845 | 3580.866 | 0.119 | 21.947 |
| DEV | 520 | 0.019 | 0.025 | 0.005 | 20.500 | 10.024 | 0.352 | 1.052 | 1.938 | 1585.740 | 0.363 | 26.502 |

`gross R` = before spread and commission; `cost R` = spread + commission in R units; net = gross - cost. A strategy whose gross R is positive but smaller than cost R is a cost problem, not a signal problem.

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | 0.025 | -0.030 | 0.052 | 87.900 | 0.122 | 1000 |
| shift | OOS | 0.009 | 0.003 | 0.110 | 53.900 | 0.462 | 1000 |
| shift | DEV | 0.019 | -0.020 | 0.044 | 83.500 | 0.166 | 1000 |
| flip | IS | 0.025 | -0.004 | 0.069 | 72.900 | 0.272 | 1000 |
| flip | OOS | 0.009 | 0.003 | 0.102 | 53.800 | 0.463 | 1000 |
| flip | DEV | 0.019 | -0.003 | 0.058 | 72.600 | 0.275 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 82 | -0.070 | True |
| 2 | 80 | 0.297 | True |
| 3 | 90 | -0.133 | True |
| 4 | 86 | 0.028 | True |
| 5 | 88 | 0.169 | True |
| 6 | 94 | -0.141 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| lookback | 0.800 | 44 | 595 | 0.002 | True |
| lookback | 1.200 | 66 | 487 | -0.001 | False |
| sl_atr | 0.800 | 2.400 | 529 | 0.019 | True |
| sl_atr | 1.200 | 3.600 | 520 | 0.016 | True |
| trail_atr | 0.800 | 2.400 | 610 | 0.028 | True |
| trail_atr | 1.200 | 3.600 | 465 | -0.014 | False |
| max_hold | 0.800 | 200 | 520 | 0.019 | True |
| max_hold | 1.200 | 300 | 520 | 0.019 | True |

## Cost stress
spread x1.5, commission x1.5: n=518, mean R=0.018, net USD=1472.30

## Monte Carlo (risk, not edge)
n=520 trades, 5000 paths, risk 0.5% per trade, actual max DD 12.5%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 10.391 | 19.250 | 23.440 | 0.007 | 0.867 | 1.043 | 0.362 |
| block | 13.830 | 25.379 | 31.244 | 0.055 | 0.807 | 1.041 | 0.403 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 56 | -0.050 | -1353.244 |
| USDJPY | 53 | 0.180 | 2184.339 |
| GBPUSD | 50 | 0.129 | 1945.792 |
| AUDUSD | 51 | 0.106 | 1719.247 |
| USDCHF | 52 | -0.089 | -2581.715 |
| NZDUSD | 54 | -0.094 | -1215.292 |
| EURJPY | 53 | -0.059 | -1375.198 |
| GBPJPY | 47 | 0.103 | 43.284 |
| EURGBP | 53 | -0.171 | -2036.575 |
| XAUUSD | 51 | 0.166 | 4255.102 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 262 | 0.064 |
| SHORT | 258 | -0.026 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 2 | -1.003 |
| TRAIL | 518 | 0.023 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| RANGE | 109 | -0.050 |
| MIXED | 261 | 0.077 |
| TREND | 150 | -0.030 |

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
