# Research rounds

## R1 (H1, 10 FX pairs, 2023-12-18 -> 2026-12-17, family `classic-v1`, seed 1, 1000 permutations) - concluded 2026-12-17
Six canonical hypotheses, all evaluated on the development segment only (HOLDOUT from 2026-03-18 12:00 is still sealed and stays sealed: nothing passed).

| id | idea | DEV net mean R | n | cluster t | verdict |
|---|---|---|---|---|---|
| H001 | Donchian 20 breakout | -0.081 | 4636 | -2.84 | FAIL_DEV |
| H002 | EMA 20/50 cross | -0.017 | 2046 | -0.44 | FAIL_DEV |
| H003 | Bollinger + RSI fade | -0.032 | 2511 | -1.24 | FAIL_DEV |
| H004 | Donchian, TREND state only | -0.052 | 1909 | -1.25 | FAIL_DEV |
| H005 | EMA cross, TREND state only | -0.035 | 247 | -0.32 | INSUFFICIENT_SAMPLE |
| H006 | Bollinger+RSI, RANGE state only | -0.020 | 177 | -0.23 | INSUFFICIENT_SAMPLE |

Reading: no canonical H1 rule shows a net edge on these majors; random-timing nulls cost about -0.05 R/trade (commission vs a ~14-pip stop).
H005/H006 were infeasible by design (regime/signal overlap) - the reason `lab feasibility` exists. Spread data had median ~0-0.2 pips, so the spread stress is weak evidence.
Do not tune R1 parameters on this data.

## R2 (D1, long history) - planned, family `r2-d1`
- v1.1 tooling (trailing exit, feasibility, gross/cost, D1 data, external signals).
- Data: D1 for 10 FX pairs + XAUUSD, up to 15 years, exported with `scripts/export_mt5.py --timeframe D1 --years 15 --min-spread-pips 0.5`; USDCAD H1 re-exported
  to the full 3 years.
- Drafts H007 `donchian_trail`, H008 `tsmom`, H009 `ema_cross_trail`: lock only those that `lab feasibility` reports FEASIBLE. At most 3 in the family -> alpha_adj 0.0167.
- Disclosure: the D1 holdout (last 25% of the span, about 2023 onward) overlaps price history whose H1 version was seen in R1. The D1 rules themselves have not been
  evaluated on it, but the window is not virgin market history; weigh a `PASS_HOLDOUT` accordingly and confirm with the Shadow stage.
- Low power is expected (see METHODOLOGY 6b): a `FAIL_DEV` here means *no edge detectable at roughly 0.15-0.2 R*, not *no edge*.
- If nothing passes: the conclusion is about the arena (liquid FX majors on these rules), not about the infrastructure; the next step is a change of signal source or system role.
