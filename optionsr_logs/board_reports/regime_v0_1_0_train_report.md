# Regime MODEL v0.1.0 — training report

- Verdict: **FAIL — upstream data unavailable**
- Feature matrix after dropna: 0 rows < 200 minimum
- Pre-imputation coverage: {
  "x1_spy_logret_lag1": 1.0,
  "x2_spy_atm30iv": 0.0,
  "x3_spy_vix_slope": 0.0,
  "x4_spy_gex_total": 0.9909876079609463,
  "x5_spy_gex_cp_ratio": 0.9909876079609463,
  "x6_gex_available": 1.0
}

The LOCK-006 5-vector requires x1 (SPY log-return), x2 (SPY 30D ATM IV),
x3 (SPY VIX-slope), x4 (SPY GEX total), x5 (SPY GEX call/put ratio).
Inspection of the six historical parquets shows that the
`orats_cores_summaries` and `vix_slope` parquets are all-NaN across
the full 2010-2026 window — only the GEX parquets carry real numbers.
Therefore x2 and x3 are universally missing and rows are dropped
during the dropna step.

## Debug plan

1. Re-run the orats_cores_summaries backfill — the response parser may
   be reading `data.tradeDate` rows but never extracting the
   `iv30d` / `iv90d` / `ivPctile1y` fields.  Sample a single trade-date
   curl against `/datav2/hist/dailies` and compare against the
   `_parse_rows` logic in `src/optionsr/data/historical/orats_cores.py`.
2. Re-run the vix_slope backfill — confirm the underlying CBOE VIX
   futures source is still being scraped correctly; the all-NaN
   `vx1` / `vx2` columns indicate the parquet schema was created but
   never populated.
3. After both upstream backfills are non-NaN, re-invoke
   `python -m optionsr.sleeves._regime.train`.  No model code changes
   required — the LOCK-006 gates apply at the training step, not the
   data layer.
