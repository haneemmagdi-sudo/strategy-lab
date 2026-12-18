# FEASIBILITY: H007-donchian-trail-d1 -> **FEASIBLE**

- hash `6a13f5e66fe919545d361cb027b48ec106f35881ae7b68faaf7f5680680653c4` | tool v1.1.0 | family `r2-d1` size if locked now: 3
- strategy `donchian_trail` {'lookback': 55, 'sl_atr': 3.0, 'trail_atr': 3.0, 'tp_atr': 0.0, 'max_hold': 250, 'atr_period': 14}
- segments: start 2011-12-20 00:00:00 | OOS 2019-06-19 00:00:00 | HOLDOUT (sealed) 2023-03-19 00:00:00
- counts only: no returns, win rates or exit mix are computed or stored

## Checks
| id | check | value | need | ok |
|---|---|---|---|---|
| S1 | trades in IS | 338 | 150 | OK  |
| S2 | trades in OOS | 182 | 100 | OK  |
| P1 | expected trades per fold (valid fold needs min_trades_fold; >= min_valid_folds folds) | 86.7 | 10 | OK  |
| N0 | permutations=1000 resolve alpha_adj=0.0167 (family size 3) | 0.000999 | 0.016667 | OK  |
| N-shift | history long enough for the shift null (needs > 1000 bars per symbol) | 2918 | 1000 | OK  |
| H1 | expected trades in HOLDOUT (scaled from DEV) | 173 | 60 | OK  |

## Trades
IS 338 | OOS 182 | DEV 520

| symbol | dev bars | first bar | trades IS | trades OOS |
|---|---|---|---|---|
| EURUSD | 2918 | 2011-12-20 00:00:00 | 33 | 23 |
| USDJPY | 2918 | 2011-12-20 00:00:00 | 33 | 20 |
| GBPUSD | 2918 | 2011-12-20 00:00:00 | 34 | 16 |
| AUDUSD | 2918 | 2011-12-20 00:00:00 | 31 | 20 |
| USDCHF | 2918 | 2011-12-20 00:00:00 | 37 | 15 |
| NZDUSD | 2918 | 2011-12-20 00:00:00 | 34 | 20 |
| EURJPY | 2918 | 2011-12-20 00:00:00 | 35 | 18 |
| GBPJPY | 2918 | 2011-12-20 00:00:00 | 32 | 15 |
| EURGBP | 2918 | 2011-12-20 00:00:00 | 33 | 20 |
| XAUUSD | 2939 | 2011-12-20 00:00:00 | 36 | 15 |

## Raw signals by trend state (informational)
UNKNOWN: 0, RANGE: 140, MIXED: 505, TREND: 673

Minimum detectable mean net R/trade (heuristic): 0.147
2.8 x sigma_R(1.2) / sqrt(n_DEV): a rough guide only; trades are clustered in time so the true detectable edge is larger.
