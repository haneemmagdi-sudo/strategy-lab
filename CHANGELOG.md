# Changelog

## 1.1.0
- Engine: optional ATR **trailing stop** (`ExitSpec.trail_atr`, exit reason `TRAIL`); trades now carry `gross_r`, `cost_r`, `hold_bars`.
- New strategies (new names, so R1 locks are untouched): `donchian_trail`, `ema_cross_trail`, `tsmom`, `external_signals`.
- `lab feasibility`: counts-only check before locking; `lab new --timeframe`; `lab validate-data --min-bars`.
- Data quality: zero-spread fraction, spread p90, bars/year; warnings in `validate-data` and reports.
- Reports: gross/cost/hold columns, spread quality columns, causality note for external signals.
- `scripts/export_mt5.py`: D1/H4/H1 exporter (read-only on the terminal; drops the possibly-forming newest bar).
- `lab feasibility --family-size N`: plan the multiple-testing family before locking.
- Fix: `stats.cluster_t` coerces time to int64 (Windows 32-bit default int); test fixtures made int64-safe.
- Guard: `tests/test_v11.py::test_r1_locked_hashes_are_unchanged` fails if any change alters a locked R1 hypothesis hash.
- Synthetic D1 generator for tests/calibration.
