# FEASIBILITY: H008-tsmom-d1 -> **FEASIBLE**

- hash `2bc5a55588e9e8706019aefef2be666146a5b5dcda1af2a32f5dfac5b9781d6e` | tool v1.1.0 | family `r2-d1` size if locked now: 3
- strategy `tsmom` {'lookback': 252, 'rebalance': 21, 'sl_atr': 4.0, 'tp_atr': 0.0, 'max_hold': 21, 'atr_period': 14}
- segments: start 2011-12-20 00:00:00 | OOS 2019-06-19 00:00:00 | HOLDOUT (sealed) 2023-03-19 00:00:00
- counts only: no returns, win rates or exit mix are computed or stored

## Checks
| id | check | value | need | ok |
|---|---|---|---|---|
| S1 | trades in IS | 801 | 150 | OK  |
| S2 | trades in OOS | 451 | 100 | OK  |
| P1 | expected trades per fold (valid fold needs min_trades_fold; >= min_valid_folds folds) | 208.7 | 10 | OK  |
| N0 | permutations=1000 resolve alpha_adj=0.0167 (family size 3) | 0.000999 | 0.016667 | OK  |
| N-shift | history long enough for the shift null (needs > 1000 bars per symbol) | 2918 | 1000 | OK  |
| H1 | expected trades in HOLDOUT (scaled from DEV) | 417 | 60 | OK  |

## Trades
IS 801 | OOS 451 | DEV 1252

| symbol | dev bars | first bar | trades IS | trades OOS |
|---|---|---|---|---|
| EURUSD | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| USDJPY | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| GBPUSD | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| AUDUSD | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| USDCHF | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| NZDUSD | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| EURJPY | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| GBPJPY | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| EURGBP | 2918 | 2011-12-20 00:00:00 | 80 | 45 |
| XAUUSD | 2939 | 2011-12-20 00:00:00 | 81 | 46 |

## Raw signals by trend state (informational)
UNKNOWN: 0, RANGE: 664, MIXED: 361, TREND: 236

Minimum detectable mean net R/trade (heuristic): 0.095
2.8 x sigma_R(1.2) / sqrt(n_DEV): a rough guide only; trades are clustered in time so the true detectable edge is larger.
