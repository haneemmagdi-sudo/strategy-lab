# DEV report: H001-donchian-all  ->  **FAIL_DEV**

- Hypothesis hash: `8d1bcf25b6568b69ade91fc61d92a884e9e0a150d1fe4e6b3c718663c71a66d3`  | tool v1.0.0  | seed 1  | permutations 1000
- Strategy: `donchian_breakout`  params {"lookback": 20, "sl_atr": 2.0, "tp_atr": 4.0, "max_hold": 48, "atr_period": 14}
- Symbols: EURUSD, USDJPY, GBPUSD, AUDUSD, USDCAD, USDCHF, NZDUSD, EURJPY, GBPJPY, EURGBP  | family `classic-v1` (size 6, alpha 0.05 -> adjusted 0.0083)
- Segments: start 2023-12-18 07:00:00 | OOS from 2025-06-17 18:00:00 | HOLDOUT from 2026-03-18 12:00:00 | end 2026-12-17 06:00:00
- Prior dev runs of this hash: 0
- Trades dropped because the data ended before the exit: 8

## Gate criteria
| id | kind | criterion | value | op | threshold | pass | note |
|---|---|---|---|---|---|---|---|
| S1 | sample | trades in IS | 3021 | >= | 200 | PASS |  |
| S2 | sample | trades in OOS | 1615 | >= | 200 | PASS |  |
| E1 | edge | net expectancy R/trade (IS) | -0.085 | > | 0.000 | FAIL |  |
| E2 | edge | net expectancy R/trade (OOS) | -0.074 | > | 0.000 | FAIL |  |
| E3 | edge | cluster-robust t of net R (DEV, weekly clusters) | -2.840 | >= | 2.000 | FAIL |  |
| N0 | null | permutations resolve alpha_adj (1/(B+1) <= alpha_adj) | 0.001 | <= | 0.008 | PASS | alpha=0.05, family 'classic-v1' size=6 |
| N1 | null | shift-null p-value (DEV mean R) | 0.927 | <= | 0.008 | FAIL |  |
| N2 | null | flip-null p-value (DEV mean R) | 0.970 | <= | 0.008 | FAIL |  |
| P1 | robust | folds with positive net R (>= 3 valid folds) | 0.167 | >= | 0.670 | FAIL | valid folds=6/6 |
| P2 | robust | parameter perturbations (+/-20%) with positive net R | 0.000 | >= | 0.750 | FAIL |  |
| P3 | robust | net R under cost stress (spread x1.5, commission x1.5) | -0.098 | > | 0.000 | FAIL |  |
| M1 | risk | Monte Carlo p95 max drawdown % at 0.5% risk/trade | 95.534 | <= | 25.000 | FAIL |  |
| C1 | integrity | causality (no look-ahead in signals) | True | == | True | PASS |  |

## Performance by segment (net of spread + commission, R = net pips / stop distance)
| segment | n | mean R | total R | win rate | PF | payoff | net USD | cluster t | max DD (R) |
|---|---|---|---|---|---|---|---|---|---|
| IS | 3021 | -0.085 | -256.884 | 0.336 | 0.874 | 1.724 | -8274.875 | -2.370 | 265.766 |
| OOS | 1615 | -0.074 | -119.579 | 0.344 | 0.889 | 1.692 | -3453.114 | -1.547 | 153.758 |
| DEV | 4636 | -0.081 | -376.463 | 0.339 | 0.879 | 1.713 | -11727.988 | -2.840 | 395.422 |

## Null models (statistic: mean net R per trade)
| null | window | observed | null median | null p95 | percentile | p-value | valid perms |
|---|---|---|---|---|---|---|---|
| shift | IS | -0.085 | -0.046 | -0.003 | 6.400 | 0.936 | 1000 |
| shift | OOS | -0.074 | -0.065 | -0.005 | 37.900 | 0.621 | 1000 |
| shift | DEV | -0.081 | -0.051 | -0.019 | 7.300 | 0.927 | 1000 |
| flip | IS | -0.085 | -0.047 | -0.007 | 4.100 | 0.959 | 1000 |
| flip | OOS | -0.074 | -0.050 | 0.000 | 20.700 | 0.793 | 1000 |
| flip | DEV | -0.081 | -0.048 | -0.018 | 3.000 | 0.970 | 1000 |

`shift` = signals circularly shifted in time (keeps frequency/clustering/exits/costs, breaks alignment). `flip` = real entry times, random direction.

## Period stability (equal-time folds over IS+OOS)
| fold | n | mean R | valid |
|---|---|---|---|
| 1 | 690 | -0.159 | True |
| 2 | 741 | 0.030 | True |
| 3 | 739 | -0.110 | True |
| 4 | 853 | -0.102 | True |
| 5 | 796 | -0.039 | True |
| 6 | 817 | -0.109 | True |

## Parameter perturbation
| param | factor | value | n | mean R | ok |
|---|---|---|---|---|---|
| lookback | 0.800 | 16 | 5033 | -0.097 | False |
| lookback | 1.200 | 24 | 4251 | -0.071 | False |
| sl_atr | 0.800 | 1.600 | 5039 | -0.096 | False |
| sl_atr | 1.200 | 2.400 | 4292 | -0.064 | False |
| tp_atr | 0.800 | 3.200 | 5119 | -0.072 | False |
| tp_atr | 1.200 | 4.800 | 4331 | -0.062 | False |
| max_hold | 0.800 | 38 | 4848 | -0.077 | False |
| max_hold | 1.200 | 58 | 4539 | -0.071 | False |

## Cost stress
spread x1.5, commission x1.5: n=4627, mean R=-0.098, net USD=-13638.40

## Monte Carlo (risk, not edge)
n=4636 trades, 5000 paths, risk 0.5% per trade, actual max DD 87.5%
| bootstrap | DD p50 % | DD p95 % | DD p99 % | P(DD>=25.0%) | final p05 | final p50 | P(loss) |
|---|---|---|---|---|---|---|---|
| iid | 87.510 | 94.023 | 95.659 | 1.000 | 0.064 | 0.137 | 1.000 |
| block | 88.476 | 95.534 | 97.071 | 1.000 | 0.051 | 0.136 | 0.999 |

## Causality check: OK (8 cut points)

## Breakdowns (INFORMATIONAL ONLY - not multiplicity-corrected)
**by_symbol**
| key | n | mean R | net USD |
|---|---|---|---|
| EURUSD | 503 | -0.073 | -1192.766 |
| USDJPY | 510 | 0.016 | -342.981 |
| GBPUSD | 515 | -0.043 | -617.138 |
| AUDUSD | 492 | -0.184 | -2307.325 |
| USDCAD | 253 | -0.002 | -229.028 |
| USDCHF | 485 | -0.072 | -1212.281 |
| NZDUSD | 497 | -0.153 | -1567.022 |
| EURJPY | 465 | -0.035 | -1560.115 |
| GBPJPY | 484 | -0.039 | -1242.717 |
| EURGBP | 432 | -0.206 | -1456.614 |

**by_direction**
| key | n | mean R |
|---|---|---|
| LONG | 2450 | -0.072 |
| SHORT | 2186 | -0.091 |

**by_exit**
| key | n | mean R |
|---|---|---|
| SL | 2955 | -1.039 |
| TP | 1270 | 1.970 |
| TIME | 411 | 0.466 |

**by_trend_state**
| key | n | mean R |
|---|---|---|
| RANGE | 1949 | -0.095 |
| MIXED | 1422 | -0.067 |
| TREND | 1265 | -0.077 |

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
