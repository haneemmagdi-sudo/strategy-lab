# DEV report: H004-donchian-trend-state  ->  **FAIL_DEV**

- Hypothesis hash: `16f80cb14d1690d6065ffef25e54526ae5d002b15594c897b48334913bddae98`  | tool v1.0.0  | seed 1  | permutations 1000
- Strategy: `donchian_breakout`  params {"lookback": 20, "sl_atr": 2.0, "tp_atr": 4.0, "max_hold": 48, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCAD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP  | family `classic-v1` (size 6, alpha 0.05 -> adjusted 0.0083)
- Segments: start 2023-12-18 07:00:00 | OOS from 2025-06-17 18:00:00 | HOLDOUT from 2026-03-18 12:00:00 | end 2026-12-17 06:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 4

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 1262 | >= | 200 | PASS |  |
| S2 | sample | trades in OOS | 647 | >= | 200 | PASS |  |
| E1 | edge | net expectancy R/trade (IS) | -0.092 | > | 0.000 | FAIL |  |
| E2 | edge | net expectancy R/trade (OOS) | 0.026 | > | 0.000 | PASS |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | -1.252 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.008 | PASS | alpha=0.05, family 'classic-v1' size=6 |
| N1 | null | shift-null p-value (DEV mean R) | 0.417 | <= | 0.008 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.384 | <= | 0.008 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.167 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.000 | >= | 0.750 | FAIL |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | -0.066 | > | 0.000 | FAIL |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 72.373 | <= | 25.000 | FAIL |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|
| IS | 1262 | -0.092 | -116.293 | 0.330 | 0.863 | 1.749 | -3760.264 | -1.711 | 139.903 |
| OOS | 647 | 0.026 | 16.920 | 0.379 | 1.042 | 1.709 | 424.985 | 0.417 | 35.228 |
| DEV | 1909 | -0.052 | -99.373 | 0.347 | 0.921 | 1.735 | -3335.279 | -1.252 | 165.399 |

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | -0.092 | -0.054 | 0.017 | 18.300 | 0.817 | 1000 |
| shift | OOS | 0.026 | -0.068 | 0.023 | 95.400 | 0.047 | 1000 |
| shift | DEV | -0.052 | -0.058 | -0.003 | 58.400 | 0.417 | 1000 |
| flip | IS | -0.092 | -0.070 | -0.022 | 25.500 | 0.745 | 1000 |
| flip | OOS | 0.026 | -0.039 | 0.037 | 91.300 | 0.088 | 1000 |
| flip | DEV | -0.052 | -0.061 | -0.017 | 61.700 | 0.384 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 267 | -0.112 | True |
| 2 | 352 | -0.003 | True |
| 3 | 312 | -0.263 | True |
| 4 | 331 | -0.010 | True |
| 5 | 332 | -0.027 | True |
| 6 | 315 | 0.082 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| lookback | 0.800 | 16 | 1959 | -0.052 | False |
| lookback | 1.200 | 24 | 1893 | -0.042 | False |
| sl_atr | 0.800 | 1.600 | 2003 | -0.060 | False |
| sl_atr | 1.200 | 2.400 | 1863 | -0.031 | False |
| tp_atr | 0.800 | 3.200 | 2065 | -0.036 | False |
| tp_atr | 1.200 | 4.800 | 1808 | -0.047 | False |
| max_hold | 0.800 | 38 | 1926 | -0.039 | False |
| max_hold | 1.200 | 58 | 1907 | -0.047 | False |

## Cost stress
spread x1.5, commission x1.5: n=1904, mean R=-0.066, net USD=-3911.51

## Monte Carlo (risk, not edge)
n=1909 trades, 5000 paths, risk 0.5% per trade, actual max DD 57.6%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 48.989 | 67.196 | 72.557 | 0.975 | 0.356 | 0.581 | 0.968 |
| block | 52.217 | 72.373 | 78.232 | 0.983 | 0.312 | 0.588 | 0.924 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 214 | -0.118 | -559.889 |
| USDJPY | 225 | 0.041 | -49.069 |
| GBPUSD | 203 | -0.005 | -34.423 |
| AUDUSD | 199 | -0.180 | -1052.648 |
| USDCAD | 100 | 0.031 | 89.390 |
| USDCHF | 200 | 0.051 | 162.436 |
| NZDUSD | 195 | 0.011 | 85.774 |
| EURJPY | 209 | 0.024 | -135.475 |
| GBPJPY | 199 | -0.150 | -1235.677 |
| EURGBP | 165 | -0.227 | -605.698 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 1028 | -0.059 |
| SHORT | 881 | -0.044 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 1201 | -1.037 |
| TP | 544 | 1.970 |
| TIME | 164 | 0.449 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| TREND | 1909 | -0.052 |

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
