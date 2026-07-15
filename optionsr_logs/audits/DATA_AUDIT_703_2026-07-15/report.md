# DATA_AUDIT_703 — 2026-07-15

**Verdict: FAIL**

Six-dimension institutional AFML data audit (RESEARCH_COMPLETE P1.5; GATE 4 prerequisite). Thresholds were declared in code before the run; every violating row/day is in `exceptions.parquet`.

## Dimension verdicts

| Dimension | Status | Checks | Exceptions |
|---|---|---:|---:|
| d1_completeness — Completeness vs the NYSE calendar | FAIL | 6 | 5187 |
| d2_integrity — Integrity / keys / schema conformance | PASS | 6 | 0 |
| d3_pit — Point-in-time honesty | FAIL | 1 | 0 |

## Checks

| Check | Status | Pre-declared threshold | Measured | Exceptions |
|---|---|---|---|---:|
| `bars_manifest_reconciliation` | PASS | every year 2016..2025 has >0 by-ticker partitions and per-year count >= floor = 8000 | 2016=8844, 2017=9452, 2018=9641, 2019=9895, 2020=10574, 2021=13149, 2022=13323, 2023=13040, 2024=12642, 2025=13418 | 0 |
| `bars_session_gaps` | FAIL | interior missing-session rate per sampled ticker <= = 0.0050 | 25 ticker(s) sampled; worst interior gap rate 0.8390; 16 over threshold; 0 unreadable manifest claim(s) | 5187 |
| `strikes_manifest_vs_sidecars` | PASS | each sampled in-window complete month: manifest tickers (n_rows>0) == sidecar published (rows>0) = exact set equality | 12 of 120 in-window complete month(s) sampled (stratified, endpoints pinned); 0 (month,ticker) mismatch(es) | 0 |
| `strikes_month_metadata_recon` | PASS | complete in-window months with manifest/sidecar metadata inconsistency (any manifest n_days > sidecar staged-day count, or published-ticker count (rows>0) != manifest ticker count (n_rows>0)) <= = 0 | 120 complete in-window month(s) reconciled; 0 inconsistent | 0 |
| `truncated_days_inventory` | PASS | live failed-day set == disclosed set AND len(disclosed) == DISCLOSED_TRUNCATED_COUNT = 83 days | 83 live failed day(s) vs 83 disclosed (pre-declared 83) | 0 |
| `iv_surface_denominator` | PASS | iv_surface coverage of strikes (n_rows>0) months within the derivation window == = 1.0 | coverage 1.0000 over 1029500 in-window strikes month(s) | 0 |
| `strikes_pk_uniqueness` | PASS | 0 | 0 duplicate PK rows across 25 sampled strikes partition(s) | 0 |
| `bars_pk_uniqueness` | PASS | 0 | 0 duplicate (trade_date,ticker) rows across 25 sampled ticker(s) | 0 |
| `schema_conformance_bars` | PASS | 0 column/dtype violations | 0 column/dtype violation(s) across 25 sampled ticker(s) | 0 |
| `schema_conformance_strikes` | PASS | 0 column/dtype violations | 0 column/dtype violation(s) across 25 sampled partition(s) | 0 |
| `schema_conformance_iv_surface` | PASS | 0 missing required columns | 0 missing required column(s) across 25 sampled partition(s) | 0 |
| `identity_nonnull` | PASS | 0 | max identity null rate 0.0000 across 51 sampled frame(s) | 0 |
| `d3_pit__crashed` | FAIL | dimension completes without raising | unhandled exception | 0 |

## Pre-declared thresholds (verbatim constants)

| Check | Threshold | Rationale |
|---|---|---|
| `bars_manifest_reconciliation` | every year 2016..2025 has >0 by-ticker partitions and per-year count >= floor = 8000 | smallest observed year 2016=8844, so an 8000 floor is conservative and non-derived |
| `bars_session_gaps` | interior missing-session rate per sampled ticker <= = 0.0050 | listings are sparse BY DESIGN; only gaps INTERIOR to a ticker's own [first,last] count, and 0.5% tolerates isolated vendor day-drops without masking a real hole; a sampled ticker whose manifest claims in-window partitions but whose bars load returns zero rows is a FAIL (manifest_claims_bars_but_none_readable), never a skip |
| `strikes_manifest_vs_sidecars` | each sampled in-window complete month: manifest tickers (n_rows>0) == sidecar published (rows>0) = exact set equality | the manifest is re-merged across resumes and may be a superset; equality (not containment) catches a partition published with no manifest row and vice versa; the 12-month sample is restricted to [start,end] and stratified evenly across it, always including the earliest and latest in-window complete month |
| `strikes_month_metadata_recon` | complete in-window months with manifest/sidecar metadata inconsistency (any manifest n_days > sidecar staged-day count, or published-ticker count (rows>0) != manifest ticker count (n_rows>0)) <= = 0 | metadata-only reconciliation of EVERY complete month in [start,end] (no partition reads) closes the coverage hole beyond the 12-month deep sample: a manifest row can never claim more days than its mirror staged, and the published/manifest ticker counts must agree at COUNT level |
| `truncated_days_inventory` | live failed-day set == disclosed set AND len(disclosed) == DISCLOSED_TRUNCATED_COUNT = 83 days | 83 disclosed truncated-zip casualties (79 in 2022-2026 + 4 deep-window), pinned in BOTH directions: set equality catches live drift, and the pre-declared count constant catches a disclosure-file edit that skips updating the code in the same PR |
| `iv_surface_denominator` | iv_surface coverage of strikes (n_rows>0) months within the derivation window == = 1.0 | the DONE-LINE denominator: every derived-window strikes month must carry an iv_surface row |
| `strikes_pk_uniqueness` | Duplicate (trade_date,ticker,expir_date,strike,option_type) rows in sampled strikes partitions = 0 | PK must be unique; the SPXW/SPX collision produced duplicate expiry-strike keys — zero tolerance keeps the chain addressable. |
| `bars_pk_uniqueness` | Duplicate (trade_date,ticker) rows in the sampled Massive bars panel = 0 | One bar per ticker per session; a duplicate signals a partition-concat or survivorship-merge defect. |
| `schema_conformance_bars` | Sampled Massive bars panel vs pinned reader contract (massive_bars.schemas BARS_SCHEMA / BAR_VALUE_COLUMNS): value columns present, (trade_date,ticker) identity present after index promotion, dtype family match = 0 column/dtype violations | volume is float64 BY DESIGN — the recent-era flat files report fractional share volume, so an int volume FAILS: it means a different writer produced the partition. OHLC are float; transactions/window_start_ns numeric. |
| `schema_conformance_strikes` | Sampled strikes frame vs pinned lake contract (schemas._STRIKES): required columns present and dtype family match = 0 column/dtype violations | Column or dtype drift silently corrupts downstream pricing; the str/float/numeric families track the O-0 pinned parquet contract. |
| `schema_conformance_iv_surface` | Sampled iv_surface frame vs pinned lake contract (schemas._IV_SURFACE): required columns present = 0 missing required columns | Presence-only — the derivation is in flight (P1.3); a missing column is a hard gate, dtype conformance is deferred until it stabilises. |
| `identity_nonnull` | Null rate of trade_date and ticker across every sampled frame = 0 | trade_date+ticker are the join keys for every downstream merge; a null identity value orphans the row. |
| `strikes_day_ticker_pit` | Strikes rows honor the vendor sidecar day = 0 (date,ticker) rows on an absent/failed sidecar day; observed ticker count == sidecar n_tickers on full-universe loads; 0 sampled tickers whose strikes manifest claims in-window rows but whose read returns none; >=1 observed day when load_iv is wired | Point-in-time honesty: a vendor day that was never staged (absent) or failed at source cannot legitimately yield strikes rows — such rows are post-hoc backfill. Symmetrically, a manifest that claims rows the read cannot produce means partitions were deleted, and a wired seam observing nothing is a broken read path, not evidence. |
| `universe_manifest_asof` | No coverage dated after the audit end month = 0 (ticker,month) manifest rows with n_rows>0 for a month after ctx.end | As-of honesty: coverage for a calendar month later than the audit end date could not have existed at as-of time (future-dated = look-ahead). |
| `raw_adjusted_separation` | RAW bars jump across a registered split = |observed_close_ratio - split_ratio| / split_ratio <= 0.15 for every detectable split; splits with |ratio - 1| <= 0.15 are excluded as undetectable (counted in measured, SKIPPED if all are excluded) | RAW Massive bars must show splits; a flat series across a real split means split-ADJUSTED data leaked into the RAW surface (the XOP de-registration bug). The band tolerates real one-day drift, so a near-1 split ratio inside the band cannot be distinguished from a flat series and must not count as confirming evidence. |
| `corpactions_spot_check` | Splits reference table is internally consistent = 0 violations: ratio == split_to/split_from AND no duplicate (ticker,ex_date) | The splits table is the sole registered-action source for the split-jump scan; a wrong ratio or a duplicate ex_date corrupts back-adjustment. |
| `quote_sanity` | bid<=ask and bid>=0 violation rate = == 0 | A crossed or negative EOD quote is impossible for a real book — any such row is a transcode/vendor defect, not tolerable noise. |
| `nonneg_prices_oi` | negative strike/open_interest/volume (strikes) or OHLC (bars) rows = == 0 | Prices, strikes and contract counts are non-negative by construction; a negative cell is corruption. |
| `iv_bounds` | non-zero-bid mid_iv in (0, 5.0] violation rate = == 0 | A finite IV must be positive and below 500 vol-points; zero-bid rows are the disclosed O-0 vendor class (bidIv==0 averaged in) — characterized, not failed. |
| `greek_ranges` | call delta in [0,1], put delta in [-1,0], gamma>=0, vega>=0 rate per partition = <= 0.1% | Signed deltas and non-negative gamma/vega are definitional; a thin per-ticker tolerance absorbs vendor rounding at deep-OTM/ITM wings. |
| `bars_ohlc_coherence` | low<=min(o,c)<=max(o,c)<=high (tol 1e-9) and volume>=0 violations = == 0 | OHLC ordering and non-negative volume are arithmetic invariants of a bar; a break is a corrupt bar. |
| `dod_distribution_shift` | fraction of day-over-day |Δ row count| > 60% (trip rate) = <= 5% of days | Per-day chain row counts churn with the expiry cycle, so an isolated >60% jump is flagged but tolerated; a systemic trip rate signals coverage loss. |
| `stkpx_vs_massive_close` | ORATS stkPx vs Massive RAW close relative-difference distribution = median rel diff <= 0.1% AND p99 rel diff <= 2% | Both are as-traded EOD prints. O-5 #4 assumed the settlement basis immaterial without measuring it; this measures the full distribution. |
| `settlement_basis_contract` | reconciled (ticker, date) pairs required to close the O-5 #4 debt = n >= 500 | Below the minimum sample the residual-basis claim is unproven, so the debt stays OPEN rather than being silently closed. |
| `stkpx_spotpx_consistency` | ORATS raw-SMV stkPx vs spot_px per-row relative-difference distribution = median rel diff <= 0.1% AND p99 rel diff <= 1% | Same vendor file, same underlying, two spot fields — material divergence means a parsing/vintage defect (d4 directive; the check lives here because both fields exist only in the raw SMV sample). |
| `split_registration` | unregistered split-band close jumps on the sampled RAW bars = 0 unregistered | A split-band close jump absent from corpactions injects a fake ~+-50% return into every cross-source comparison; reuses detect_unregistered_splits. |
| `iv_surface_validation_appendix` | the P1.3 chain-derived iv_surface validation gate verdict = verdict == PASS | The derived IV surface must already clear its own pre-declared C-0 gate before recon appends it as a reconciled source of truth. |
| `event_time_hygiene` | event-time hygiene violations across sampled bars/strikes/iv_surface frames = 0 | triple-barrier labelling and CPCV positional purging (cpcv.py:110-124) assume a strictly-sorted, unique, tz-naive calendar-date event index; a tz-aware, unsorted, duplicated or intraday-timestamped key silently corrupts the embargo geometry. Bars are asserted per bar (one row per session); chain frames (strikes/iv_surface, PK includes expiration/strike/type) are aggregated to distinct session dates first |
| `barrier_gap_inventory` | max interior missing-XNYS-session run per sampled ticker (report-only inventory) = < 10 sessions (>= 10 => FAIL) | an interior run of missing sessions shortens a horizon-counted barrier without changing the bar count; a run >= 10 can halve a 20-bar vertical barrier, so it escalates from inventory to FAIL while shorter runs are reported for the record |
| `liquid_priced_computable` | fraction of sampled tickers whose bars carry finite close+volume = >= 0.99 | the Charter §6.1 liquid_priced predicate needs a finite close and volume per name; a partition with a missing/all-NaN close or volume makes the predicate uncomputable |
| `trial_manifest_integrity` | trial-manifest integrity violations (n>=entries, non-negative, keys present, monotonic) = 0 | the DSR multiplicity deflation is only honest if the recorded trial count cannot be under-stated below the number of logged trials or run backwards |
| `cemetery_integrity` | cemetery integrity violations (schema cols, non-null signal_id, unique key, parseable dates) = 0 | moratoria and dedup index on (signal_id, retirement_date) with a parseable moratorium_until_date; a missing column, null id, duplicate key or unparseable date would let a buried signal be re-mined |
| `alias_registry_honored` | occupied-key fold of the synthetic cores ATM-IV row = == {('iv_surface','atm_iv_30d','gt')}  (no raw cores key) | proves the P1.4 alias table is honored at audit time: a raw cores.atm_iv_30d trigger must occupy exactly its canonical iv_surface key so a cemetery-blind twin cannot be re-admitted as a 'new' trigger. The fold is produced by ctx.alias_fold_probe (driver-injected; the data layer may not import the agents-layer producer, LOCK-007) |

## Non-PASS detail

- **d1_completeness / `bars_session_gaps` (FAIL)** — 16 ticker(s) exceed the interior gap rate; 0 manifest-claimed ticker(s) loaded zero bars
- **d3_pit / `d3_pit__crashed` (FAIL)** — R4 budget HALT: S3 budget ceiling hit: requests 20001/20000, bytes 215065917/8589934592. HALTED (rail R4) — resume requires an explicit operator proceed with a raised ceiling.
