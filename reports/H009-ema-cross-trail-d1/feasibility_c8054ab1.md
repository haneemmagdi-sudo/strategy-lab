# FEASIBILITY: H009-ema-cross-trail-d1 -> **FEASIBLE**

- hash `c8054ab136929f630727a8e83bd9f48a925599d15c209430d8c44d93ccd841be` | tool v1.1.0 | family `r2-d1` size if locked now: 3
- strategy `ema_cross_trail` {'fast': 20, 'slow': 100, 'sl_atr': 3.0, 'trail_atr': 3.0, 'tp_atr': 0.0, 'max_hold': 250, 'atr_period': 14}
- segments: start 2011-12-20 00:00:00 | OOS 2019-06-19 00:00:00 | HOLDOUT (sealed) 2023-03-19 00:00:00
- counts only: no returns, win rates or exit mix are computed or stored

## Checks
| id | check | value | need | ok |
|---|---|---|---|---|
| S1 | trades in IS | 191 | 150 | OK  |
| S2 | trades in OOS | 114 | 100 | OK  |
| P1 | expected trades per fold (valid fold needs min_trades_fold; >= min_valid_folds folds) | 50.8 | 10 | OK  |
| N0 | permutations=1000 resolve alpha_adj=0.0167 (family size 3) | 0.000999 | 0.016667 | OK  |
| N-shift | history long enough for the shift null (needs > 1000 bars per symbol) | 2918 | 1000 | OK  |
| H1 | expected trades in HOLDOUT (scaled from DEV) | 102 | 60 | OK  |

## Trades
IS 191 | OOS 114 | DEV 305

| symbol | dev bars | first bar | trades IS | trades OOS |
|---|---|---|---|---|
| EURUSD | 2918 | 2011-12-20 00:00:00 | 16 | 11 |
| USDJPY | 2918 | 2011-12-20 00:00:00 | 21 | 6 |
| GBPUSD | 2918 | 2011-12-20 00:00:00 | 16 | 9 |
| AUDUSD | 2918 | 2011-12-20 00:00:00 | 18 | 9 |
| USDCHF | 2918 | 2011-12-20 00:00:00 | 26 | 13 |
| NZDUSD | 2918 | 2011-12-20 00:00:00 | 16 | 13 |
| EURJPY | 2918 | 2011-12-20 00:00:00 | 13 | 16 |
| GBPJPY | 2918 | 2011-12-20 00:00:00 | 20 | 17 |
| EURGBP | 2918 | 2011-12-20 00:00:00 | 22 | 10 |
| XAUUSD | 2939 | 2011-12-20 00:00:00 | 23 | 10 |

## Raw signals by trend state (informational)
UNKNOWN: 0, RANGE: 148, MIXED: 138, TREND: 61

Minimum detectable mean net R/trade (heuristic): 0.192
2.8 x sigma_R(1.2) / sqrt(n_DEV): a rough guide only; trades are clustered in time so the true detectable edge is larger.
