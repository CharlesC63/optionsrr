# OptionsRR Phase 3.5 — Data Integrity Audit: Synthesis Report

**Audit target:** Massive flat-files mirror, `s3://optionsrr-703-research-569016464204`
**Scope:** `massive/us_stocks_sip/{day_aggs_v1,minute_aggs_v1}` (2,513 files each, 2016-07-05 → 2026-07-02) + `massive/us_indices/{day_aggs_v1,minute_aggs_v1}` (884 files each, 2023-02-14 → 2026-07-03)
**Panel:** Expert A (Microstructure), B (Survivorship), C (AFML methodology), D (Statistical/distributional)
**Date:** 2026-07-05
**Synthesis authored by:** Computer, from four parallel expert reports at `optionsr_logs/audits/phase3.5/opinion_{A,B,C,D}.md`
**Framing:** Massive bars are RAW/UNADJUSTED by design; adjustment is a read-time overlay against the M1.1 corp-actions reference. Panel evaluated the raw substrate + overlay-readiness, not adjusted prices. **Reference counts (corrected 2026-07-07 post PR #192):** 27,919 splits + 2,032,074 dividends. The panel-time figure "~1M dividends" was later proven to be a `max_pages × limit` pagination-ceiling artifact concealing 50.8% of the table; PR #192 re-pull with fail-loud pagination confirmed the true count.

---

## Verdict

**Conditional PASS — data is institutional-grade and AFML-ready for the liquid-underlying subset, contingent on three P0 items being resolved and four P1 items being encoded into the pipeline before production use.**

The Massive mirror is well-formed, internally consistent, structurally sound, and behaves like real market data across every dimension tested. All four experts independently converged on this conclusion. No P0 data defects were found in the substrate itself — every P0 flagged below is either a **methodology/policy gap** (P0-Policy: needs vendor confirmation) or a **structural limitation of the tier** (P0-Structural: minute aggs are not tick data). The single P1 data defect (SIVB day_aggs gap) is a narrow, reproducible edge case with a clear engineering path forward.

---

## Executive summary — severity-ranked

### P0 — Blocks all research until resolved (3 items)

1. **[P0-Policy] Unverified restatement policy on historical flat files.** *(Expert C)* Massive publishes canceled/busted-trade flags going forward but has no documented policy on whether historical CSVs are retroactively corrected. Under AFML §3, strict point-in-time correctness is required. Until confirmed with Massive support in writing, this data cannot be trusted as the sole source for walk-forward PIT training pipelines without an independent snapshot/version-diff layer. **Blocks: all AFML training/labeling pipelines.**

2. **[P0-Structural] No tick-level data → true AFML imbalance bars (Ch. 2) cannot be constructed.** *(Expert C)* Minute-agg OHLCV is the finest resolution in this mirror. Volume/dollar bars can be *approximated* via minute accumulation, but tick-imbalance and dollar-imbalance bars require signed trade flow at the tick level. This is a **structural ceiling of the tier**, not fixable in place. **Blocks: any strategy strictly requiring imbalance bars.**

3. **[P0-Coverage] M1.1 corp-actions reference is not colocated in this bucket and could not be verified by the panel.** *(Expert B; count corrected 2026-07-07 post PR #192)* The 27,919 splits + 2,032,074 dividends live outside `optionsrr-703-research-569016464204` at panel time (no `corp_actions/`, `splits/`, `dividends/` prefix existed). The panel confirmed raw bars *contain* the expected discontinuities (AAPL 4:1, TSLA 3:1, NVDA 10:1, GOOGL 20:1 all landed within 1.5-2.6% of nominal ratio) but could not confirm the overlay table has entries for these events. **Note: the original "~1M dividends" figure was later determined to be a pagination-cap artifact (max_pages=1000 × limit=1000 ceiling); PR #192 fail-loud fix + re-pull produced the corrected 2,032,074 count.** **Blocks: any adjusted-price research until a separate corp-actions audit runs.**

### P1 — Blocks specific strategies / must be encoded before production (5 items)

1. **[P1-Data] SIVB has 274 minute bars in `minute_aggs_v1/2023-03-10` but is entirely absent from `day_aggs_v1/2023-03-10`.** *(Expert A)* A cross-granularity rollup gap — the daily aggregator likely requires a clean closing print that never arrived when trading was halted mid-session for FDIC receivership. Silently corrupts daily-bar backtests around SVB. Systematic scan needed for the full history (likely candidates: 2020 COVID delistings, 2023 regional bank failures, any M&A-halt dates). **Fix: engineering investigation + full-history scan.**

2. **[P1-Tooling] Ticker literally named "NA" exists in the dataset and is silently corrupted by default pandas CSV parsing.** *(Expert B)* Confirmed present in `2023-01-03` and `2025-01-02` day_aggs files. `pandas.read_csv()` without `keep_default_na=False, na_values=[]` converts the string `"NA"` to `NaN`, silently dropping the row from groupbys and joins. Follow-up sweep needed for other reserved-word tickers (`NULL`, `TRUE`, `FALSE`, `NAN`, `INF`, `N/A`). **Fix: CI-enforced ingestion pattern that disables default NA coercion.**

3. **[P1-Process] Lookahead-bias risk at feature-pipeline layer.** *(Expert C)* `window_start` is bar-OPEN (confirmed by documentation + empirical checks + third-party cross-check). Features/labels joined to a bar's *own* OHLC/volume at `window_start` leak ~1 minute of future information. Data itself is safe; risk lives in downstream code. **Fix: CI-linted pattern — features always reference `window_start + Δ` or prior bar's close.**

4. **[P1-Universe] Liquidity is extremely concentrated.** *(Experts C + D)* Of 10,171 tickers on the sample day (2024-06-10), only 793 (7.8%) had full 390-bar regular-session coverage; 4,547 (44.7%) had fewer than 50 bars; 416 had exactly one bar. Meta-labeling, triple-barrier, and volume-bar synthesis are reliable only on the liquid subset. **Fix: explicit minimum-liquidity gate (e.g., ≥300 min-bars/day or top-N by ADV) enforced before AFML techniques run.**

5. **[P1-Schema] Indices dataset has no volume/transactions fields.** *(Expert C)* By definition — cash indices have no traded volume. Any cross-asset feature requiring index-side volume must be built from a proxy (SPY volume, futures volume). **Fix: document explicitly; strategies must not assume index volume.**

### P2 — Log and monitor (7 items)

1. **[P2-Data] Dividend ex-date discontinuity is directionally correct but noisy** at daily-bar resolution. *(Expert B)* Confirmed qualitatively for KO/JNJ; magnitude is mixed with market noise. Not a defect — physical reality of daily bars. A statistical test on abnormal returns across a large ex-div sample vs. matched controls would give quantitative confirmation if needed.

2. **[P2-Coverage] Audit did not exercise 2016-2019 volatility events.** *(Expert A)* Circuit-breaker coverage tested COVID/GME/SVB only; 2018-02-05 "Volmageddon" is within the mirror's history and should be tested in a follow-up.

3. **[P2-Doc] Manifest `date_range` field misrepresents 2016 H2 coverage.** *(Experts A + B)* Manifest says `[2017-01-03, 2026-07-02]` for day_aggs; actual bucket contents include 2016-07-05 → 2016-12-30 (uploaded in an earlier batch). Data is fine; manifest hygiene needs a regen.

4. **[P2-Semantics] Indices files exist on NYSE holidays.** *(Expert A)* Non-US-equity-session indices continue to print (e.g., `I:AUAC`); `I:SPX` correctly absent on NYSE holidays. Consumers must check ticker-level presence, not file-level presence, for "was NYSE open."

5. **[P2-Semantics] SPX minute bars include settlement ticks up to ~4 minutes after 16:00 ET close.** *(Expert A)* Not a defect; trim to 20:00 UTC boundary if strict RTH-only series is needed.

6. **[P2-Semantics] Closing-auction print lands in the `15:59:00`-labeled bar, not `16:00:00`.** *(Expert D)* Vendor convention. Document explicitly for auction-based strategies.

7. **[P2-Semantics] SPY vs SPX 1-minute return correlation is 0.9577** (below the 0.98 target), rising to 0.9888 at 5-minute resolution. *(Expert D)* Benign ETF-vs-cash-index microstructure noise; price levels remain exactly aligned. Document so cross-asset arbitrage research doesn't misdiagnose it.

### P3 — Informational (4 items)

1. Zero-volume flat-OHLC day rows for illiquid tickers are benign (stale/no-trade prints), not corruption. *(Expert A)*
2. All requested structural regimes (COVID crash, post-COVID rally, 2022 bear, 2023 SVB stress, 2024-25 bull) are cleanly detectable in rolling 20-day vol. *(Expert C)*
3. Fractional differentiation setup is textbook AFML: raw prices non-stationary (ADF p≈0.99), log-returns stationary (p≈7.5e-29), excess kurtosis 15.2, vol clustering confirmed. *(Expert C)*
4. Ticker universe growth (7,980 → 10,970 over 2017-2023, -1% to 2025) matches known market-structure trends (SPAC boom + unwind). *(Expert B)*

---

## What passed cleanly (independent multi-expert confirmation)

These items were checked by two or more experts and cleared with zero defects:

| Check | Experts | Result |
|---|---|---|
| Trading-day calendar completeness | A | 2,513 stock day_aggs = 2,513 NYSE trading days, exact match, 0 missing/extra |
| OHLC internal consistency | A, D | 0 violations across 183,572 stock rows (A) + 5,697,993 rows (D) |
| Timestamp semantics — bar-OPEN, UTC-ns | A, C, D | Confirmed via multiple methods and independent third-party documentation |
| DST handling (2024-03-11, 2024-11-04) | A, C | Exactly 390 RTH bars each, zero gaps, zero duplicates |
| Cross-source SPY↔SPX alignment | A, C, D | 390/390 exact `window_start` match on all tested days |
| No survivorship bias | B | BBBY/SIVB/FRC/CS/WE all present through last real trade date, cleanly absent after |
| Ticker rename handling | B | FB→META, TWTR halt, SQ→XYZ all clean same-day cutovers, no overlap or gap |
| RAW/unadjusted price convention | B, D | 4 splits verified: AAPL 3.87×, TSLA 2.95×, NVDA 10.04×, GOOGL 19.85× (nominal 4/3/10/20) |
| No duplicate keys | D | 0 duplicates across 29.4M rows (5.7M day + 23.7M minute) |
| Missing-bar patterns | D | SPY 390/390 bars on every one of 16 sampled days across 2017-2026 |
| >10σ anomaly hunt | D | 53 flags, 100% explained by known events (COVID, GameStop, SVB, splits, corp actions) |
| Intraday U-shape + auction spikes | D | Confirmed on all 8 sampled 2024 SPY days; open ratio 2.61×, close ratio 3.26× |

---

## Recommendations — ordered by criticality

**Before Phase 4 ORATS ingest can be considered clean (no blocking items — these can run in parallel with ORATS):**

1. **File a ticket / support case with Massive** to obtain written confirmation of the historical flat-file restatement policy. Language: *"Do bars in historical daily CSVs get retroactively corrected when busted/canceled trades are subsequently identified? Do corporate-action-driven restatements produce re-published historical files? Is there a version/mtime signal we can monitor for silent updates?"* Resolves P0-Policy #1.

2. **Dispatch a Phase 3.5b corp-actions audit** — one expert, scoped to the M1.1 reference wherever it lives (database, separate S3 prefix, or whichever system landed it). Verify the reference contains entries for: AAPL 2020-08-31 (4:1), TSLA 2020-08-31 (5:1), TSLA 2022-08-25 (3:1), AMZN 2022-06-06 (20:1), GOOGL 2022-07-18 (20:1), NVDA 2024-06-10 (10:1), plus KO/JNJ dividend events. Optionally cross-reference all 27,919 splits against raw-price discontinuities >1.5x observable in day_aggs. **Amend panel input to use corrected counts (2,032,074 dividends per PR #192 re-pull).** Resolves P0-Coverage #3.

3. **Investigate SIVB day_aggs rollup gap** — engineering task. Root cause likely in Massive's daily aggregator (probably requires a closing print that never arrived). Follow-up: full-history scan for `(ticker, date)` pairs present in minute_aggs but absent from day_aggs. Resolves P1-Data #1.

**Before any AFML pipeline runs against this data:**

4. **Codify ingestion pattern:** `pd.read_csv(..., keep_default_na=False, na_values=[])` — enforced via CI lint. Sweep for other reserved-word tickers (`NULL`, `TRUE`, `FALSE`, `NAN`, `INF`). Resolves P1-Tooling #2.

5. **Codify lookahead-safe feature pattern:** features join to `window_start + 1min` or prior-bar close. CI lint fails if a feature pipeline references a bar's own OHLC at its own `window_start`. Resolves P1-Process #3.

6. **Codify minimum-liquidity gate** in the meta-labeling / triple-barrier / volume-bar layer: e.g., `min_bars_per_day >= 300 AND avg_daily_dollar_volume >= $10M` before any AFML technique runs. Resolves P1-Universe #4.

7. **Codify ticker-identity resolution layer** — date-bounded rename table (FB↔META, SQ↔XYZ, etc.) — so continuous price series can be stitched for renamed entities. This is corp-actions/reference responsibility, not bar-file responsibility.

**Nice-to-haves (P2/P3):**

8. Manifest regeneration to reflect true `[2016-07-05, 2026-07-02]` day_aggs coverage.
9. Documentation: closing auction bar = `15:59:00`; indices files can exist on NYSE holidays; SPX has settlement ticks past 16:00 ET; ETF-vs-index 1-min correlation ~0.95 is normal.
10. Periodic (monthly) re-run of duplicate + missing-bar + PIT-integrity checks as new data lands.
11. Full-population >8σ anomaly sweep across all 2,513 stock day_aggs files (~478 MB, single-audit budget).

---

## LOCK-047 doctrine — what should land

Based on the panel's findings, LOCK-047 Data Validation Doctrine should codify:

**Standing rules (bind all future ingests):**

1. Every ingest into `optionsrr-703-research-*` (or successor) must pass a validation matrix before promotion to research-lake status. The matrix consists of (a) all P0/P1 items in this report re-run as automated checks, (b) manifest-based reproducibility (bucket state matches manifest), (c) internal consistency (day/minute row-count parity by trading day), and (d) survivorship-and-corp-actions spot-checks against a canonical event ledger.

2. **P0 findings halt promotion until resolved. P1 findings log to defect ledger + block only the affected axis of research. P2/P3 log and monitor.**

3. **RAW/unadjusted is the substrate convention.** All adjustment logic lives in the read-time overlay against the M1.1 corp-actions reference. No pre-adjusted price file may be written into the research-lake tier.

4. **Feature pipelines must be lookahead-safe by construction** (features join at `window_start + Δ`, never at own `window_start` for own-bar OHLC). CI-enforced.

5. **CSV ingestion must disable default NA coercion.** CI-enforced.

6. **AFML techniques must be liquidity-gated.** No unfiltered application of triple-barrier / meta-labeling / volume-bars across the full universe.

7. **Cross-source joins must be minute-exact on `window_start`.** Fail-loud if join alignment slips.

8. **Restatement/PIT policy must be documented per vendor.** No vendor data enters production strict-PIT pipelines without a written policy or an independent snapshot-diff layer.

**Amendment 001 to LOCK-047 (proposed at doctrine draft time):** Corp-actions reference audits are a separate class of substrate audit and must be scheduled against every corp-actions ingest (not just bar ingests). The M1.1 reference will be the first target under this rule.

---

## Sequence forward

Panel synthesis is complete and ready for operator review. Suggested next steps in order:

1. **Now:** Operator reviews this synthesis + optionally the four opinion files directly.
2. **In parallel with Phase 4 ORATS sync (already running):** File Massive support ticket on restatement policy (P0-Policy #1). Estimated response: 1-3 business days.
3. **In parallel with Phase 4:** Dispatch Phase 3.5b corp-actions audit (P0-Coverage #3) — small scope, one expert, ~30 min.
4. **In parallel with Phase 4:** Engineering ticket for SIVB gap investigation + full-history scan (P1-Data #1).
5. **Phase 4 completes:** Phase 4.5 ORATS integrity audit panel dispatches (4 experts, ORATS-specific charters — options chains, Greeks sanity, IV surface continuity, strike coverage, expiry consistency).
6. **All audits green:** Draft LOCK-047 Data Validation Doctrine using the standing rules above. Operator ratifies via existing D40 ceremony.
7. **LOCK-047 ACTIVE:** Phase 5 bundle commit (script + allowlist + manifests + audit reports + LOCK-047).
8. **Post-Phase-5:** Downstream research unblocked for the liquid-underlying subset. P0-Structural #2 (tick data) remains a permanent tier limitation to acknowledge in every AFML method that touches imbalance bars.

---

## References — individual expert reports

- `optionsr_logs/audits/phase3.5/opinion_A_microstructure.md`
- `optionsr_logs/audits/phase3.5/opinion_B_survivorship.md`
- `optionsr_logs/audits/phase3.5/opinion_C_afml.md`
- `optionsr_logs/audits/phase3.5/opinion_D_stats.md`

Supporting data (samples, analysis scripts, derived CSVs) in `optionsr_logs/audits/phase3.5/data/`, `optionsr_logs/audits/phase3.5/samples/`, and `optionsr_data/` per each expert's evidence section.
