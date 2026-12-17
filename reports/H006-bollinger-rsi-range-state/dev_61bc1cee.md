# DEV report: H006-bollinger-rsi-range-state  ->  **INSUFFICIENT_SAMPLE**

- Hypothesis hash: `61bc1ceefc7b5c50357dd6204afffc678839107aab59e1b032b36f9040f4a64e`  | tool v1.0.0  | seed 1  | permutations 1000
- Strategy: `bollinger_rsi_reversion`  params {"bb_period": 20, "bb_k": 2.0, "rsi_period": 14, "rsi_low": 30.0, "rsi_high": 70.0, "sl_atr": 2.0, "tp_atr": 2.0, "max_hold": 24, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCAD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP  | family `classic-v1` (size 6, alpha 0.05 -> adjusted 0.0083)
- Segments: start 2023-12-18 07:00:00 | OOS from 2025-06-17 18:00:00 | HOLDOUT from 2026-03-18 12:00:00 | end 2026-12-17 06:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 0

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 129 | >= | 200 | FAIL |  |
| S2 | sample | trades in OOS | 48 | >= | 200 | FAIL |  |
| E1 | edge | net expectancy R/trade (IS) | -0.035 | > | 0.000 | FAIL |  |
| E2 | edge | net expectancy R/trade (OOS) | 0.019 | > | 0.000 | PASS |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | -0.226 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.008 | PASS | alpha=0.05, family 'classic-v1' size=6 |
| N1 | null | shift-null p-value (DEV mean R) | 0.150 | <= | 0.008 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.346 | <= | 0.008 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.500 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.071 | >= | 0.750 | FAIL |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | -0.029 | > | 0.000 | FAIL |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 14.659 | <= | 25.000 | PASS |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|
| IS | 129 | -0.035 | -4.505 | 0.496 | 0.931 | 0.946 | -464.482 | -0.313 | 15.925 |
| OOS | 48 | 0.019 | 0.930 | 0.521 | 1.040 | 0.957 | -41.432 | 0.139 | 5.285 |
| DEV | 177 | -0.020 | -3.574 | 0.503 | 0.960 | 0.949 | -505.914 | -0.226 | 15.925 |

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | -0.035 | -0.047 | 0.015 | 62.800 | 0.373 | 1000 |
| shift | OOS | 0.019 | -0.055 | 0.022 | 94.700 | 0.054 | 1000 |
| shift | DEV | -0.020 | -0.050 | -0.004 | 85.100 | 0.150 | 1000 |
| flip | IS | -0.035 | -0.057 | 0.070 | 59.900 | 0.402 | 1000 |
| flip | OOS | 0.019 | -0.022 | 0.211 | 60.500 | 0.396 | 1000 |
| flip | DEV | -0.020 | -0.050 | 0.064 | 65.500 | 0.346 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 31 | -0.140 | True |
| 2 | 28 | -0.218 | True |
| 3 | 33 | 0.170 | True |
| 4 | 37 | 0.009 | True |
| 5 | 26 | 0.202 | True |
| 6 | 22 | -0.196 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| bb_period | 0.800 | 16 | 155 | -0.048 | False |
| bb_period | 1.200 | 24 | 184 | -0.026 | False |
| bb_k | 0.800 | 1.600 | 189 | -0.023 | False |
| bb_k | 1.200 | 2.400 | 131 | -0.025 | False |
| rsi_low | 0.800 | 24.000 | 86 | 0.068 | True |
| rsi_low | 1.200 | 36.000 | 705 | -0.006 | False |
| rsi_high | 0.800 | 56.000 | 1462 | -0.033 | False |
| rsi_high | 1.200 | 84.000 | 97 | -0.156 | False |
| sl_atr | 0.800 | 1.600 | 179 | -0.017 | False |
| sl_atr | 1.200 | 2.400 | 176 | -0.012 | False |
| tp_atr | 0.800 | 1.600 | 177 | -0.052 | False |
| tp_atr | 1.200 | 2.400 | 177 | -0.065 | False |
| max_hold | 0.800 | 19 | 177 | -0.024 | False |
| max_hold | 1.200 | 29 | 177 | -0.018 | False |

## Cost stress
spread x1.5, commission x1.5: n=176, mean R=-0.029, net USD=-493.43

## Monte Carlo (risk, not edge)
n=177 trades, 5000 paths, risk 0.5% per trade, actual max DD 7.7%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 7.783 | 14.659 | 18.310 | 0.000 | 0.878 | 0.981 | 0.610 |
| block | 7.752 | 14.087 | 17.287 | 0.000 | 0.885 | 0.980 | 0.618 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 23 | 0.248 | 109.058 |
| USDJPY | 10 | 0.178 | 77.922 |
| GBPUSD | 19 | 0.031 | 7.577 |
| AUDUSD | 21 | -0.028 | -60.848 |
| USDCAD | 11 | -0.118 | -87.549 |
| USDCHF | 21 | -0.081 | -120.123 |
| NZDUSD | 16 | -0.291 | -127.096 |
| EURJPY | 12 | -0.184 | -139.962 |
| GBPJPY | 18 | -0.351 | -287.815 |
| EURGBP | 26 | 0.197 | 122.921 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 97 | -0.156 |
| SHORT | 80 | 0.145 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 83 | -1.045 |
| TP | 87 | 0.971 |
| TIME | 7 | -0.182 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| RANGE | 177 | -0.020 |

## Data quality
| symbol | bars | first | last | dups | bad OHLC | max gap h | median spread |
|---|---|---|---|---|---|---|---|
| EURUSD | 18647 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |
| USDJPY | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |
| GBPUSD | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.100 |
| AUDUSD | 18647 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |
| USDCAD | 12197 | 2025-01-02 00:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 49.000 | 0.100 |
| USDCHF | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |
| NZDUSD | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |
| EURJPY | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.100 |
| GBPJPY | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.200 |
| EURGBP | 18646 | 2023-12-18 07:00:00 | 2026-12-17 06:00:00 | 0 | 0 | 73.000 | 0.000 |

## Limitations of this test
- Bars only (H1): intrabar order of SL/TP inside one bar is unknowable; default policy is adverse (SL first).
- No slippage, swap/rollover, requotes or partial fills. Spread is the per-bar exported spread; commission is a flat round-turn rate.
- One position per symbol; no portfolio-level exposure cap and no grid/hedge logic. Monte Carlo treats trades as sequential (concurrency ignored).
- Exits are ATR stop / ATR target / time stop only. Trailing or indicator-based exits are not modelled in v1.
- Per-symbol/direction/regime tables are INFORMATIONAL: they are not multiplicity-corrected and must not be used to cherry-pick a subset after the fact.
- Passing Gate A is necessary, not sufficient: Shadow (forward), Demo and small live stages must follow before any capital is at risk.
