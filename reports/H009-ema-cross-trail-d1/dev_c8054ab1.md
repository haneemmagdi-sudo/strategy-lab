# DEV report: H009-ema-cross-trail-d1  ->  **FAIL_DEV**

- Hypothesis hash: `c8054ab136929f630727a8e83bd9f48a925599d15c209430d8c44d93ccd841be`  | tool v1.1.0  | seed 1  | permutations 1000
- Strategy: `ema_cross_trail`  params {"fast": 20, "slow": 100, "sl_atr": 3.0, "trail_atr": 3.0, "tp_atr": 0.0, "max_hold": 250, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP, XAUUSD  | family `r2-d1` (size 3, alpha 0.05 -> adjusted 0.0167)
- Segments: start 2011-12-20 00:00:00 | OOS from 2019-06-19 00:00:00 | HOLDOUT from 2023-03-19 00:00:00 | end 2026-12-17 00:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 5

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 191 | >= | 150 | PASS |  |
| S2 | sample | trades in OOS | 114 | >= | 100 | PASS |  |
| E1 | edge | net expectancy R/trade (IS) | 0.008 | > | 0.000 | PASS |  |
| E2 | edge | net expectancy R/trade (OOS) | -0.046 | > | 0.000 | FAIL |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | -0.216 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.017 | PASS | alpha=0.05, family 'r2-d1' size=3 |
| N1 | null | shift-null p-value (DEV mean R) | 0.463 | <= | 0.017 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.500 | <= | 0.017 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.500 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.200 | >= | 0.750 | FAIL |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | -0.015 | > | 0.000 | FAIL |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 18.635 | <= | 25.000 | PASS |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R (net) | mean gross R | mean cost R | mean hold bars | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| IS | 191 | 0.008 | 0.014 | 0.006 | 21.822 | 1.530 | 0.351 | 1.022 | 1.892 | -599.551 | 0.102 | 20.927 |
| OOS | 114 | -0.046 | -0.041 | 0.005 | 22.509 | -5.242 | 0.368 | 0.871 | 1.493 | -1531.474 | -0.627 | 15.248 |
| DEV | 305 | -0.012 | -0.006 | 0.006 | 22.079 | -3.712 | 0.357 | 0.966 | 1.737 | -2131.025 | -0.216 | 20.927 |

`gross R` = before spread and commission; `cost R` = spread + commission in R units; net = gross - cost. A strategy whose gross R is positive but smaller than cost R is a cost problem, not a signal problem.

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | 0.008 | -0.027 | 0.106 | 67.000 | 0.331 | 1000 |
| shift | OOS | -0.046 | -0.006 | 0.171 | 35.200 | 0.648 | 1000 |
| shift | DEV | -0.012 | -0.019 | 0.086 | 53.800 | 0.463 | 1000 |
| flip | IS | 0.008 | -0.017 | 0.091 | 61.600 | 0.385 | 1000 |
| flip | OOS | -0.046 | -0.006 | 0.130 | 32.600 | 0.674 | 1000 |
| flip | DEV | -0.012 | -0.012 | 0.072 | 50.000 | 0.500 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 27 | -0.096 | True |
| 2 | 38 | 0.020 | True |
| 3 | 69 | -0.118 | True |
| 4 | 57 | 0.202 | True |
| 5 | 46 | 0.198 | True |
| 6 | 68 | -0.211 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| fast | 0.800 | 16 | 333 | -0.019 | False |
| fast | 1.200 | 24 | 285 | -0.000 | False |
| slow | 0.800 | 80 | 358 | -0.013 | False |
| slow | 1.200 | 120 | 286 | -0.065 | False |
| sl_atr | 0.800 | 2.400 | 312 | -0.005 | False |
| sl_atr | 1.200 | 3.600 | 305 | -0.011 | False |
| trail_atr | 0.800 | 2.400 | 321 | 0.039 | True |
| trail_atr | 1.200 | 3.600 | 294 | 0.007 | True |
| max_hold | 0.800 | 200 | 305 | -0.012 | False |
| max_hold | 1.200 | 300 | 305 | -0.012 | False |

## Cost stress
spread x1.5, commission x1.5: n=304, mean R=-0.015, net USD=-2351.88

## Monte Carlo (risk, not edge)
n=305 trades, 5000 paths, risk 0.5% per trade, actual max DD 10.0%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 9.288 | 17.276 | 20.443 | 0.001 | 0.859 | 0.976 | 0.616 |
| block | 10.116 | 18.635 | 22.659 | 0.003 | 0.846 | 0.977 | 0.594 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 27 | -0.177 | -1742.339 |
| USDJPY | 27 | -0.111 | -651.626 |
| GBPUSD | 25 | 0.093 | 858.574 |
| AUDUSD | 27 | 0.371 | 1917.058 |
| USDCHF | 39 | -0.261 | -2898.335 |
| NZDUSD | 29 | 0.126 | 274.960 |
| EURJPY | 29 | -0.191 | -1340.943 |
| GBPJPY | 37 | -0.093 | -1814.565 |
| EURGBP | 32 | -0.158 | -1523.583 |
| XAUUSD | 33 | 0.372 | 4789.772 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 154 | 0.012 |
| SHORT | 151 | -0.037 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 1 | -1.003 |
| TRAIL | 304 | -0.009 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| RANGE | 122 | -0.056 |
| MIXED | 127 | 0.070 |
| TREND | 56 | -0.104 |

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
