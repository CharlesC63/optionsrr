# PR-Data-Split-Adjustment — Lead Prompt (P0 data-integrity fix + re-certification)

**Branch:** `feat/data-split-adjustment`
**Goal:** Fix the one real corruption found by the 2026-06-03 Cowork data-integrity scan — **six unadjusted share splits in the OHLCV cache** — plus two smaller items, then re-run the three Sleeve-A diagnostics on corrected data and append re-certification addenda. This is a data-correction PR: no new hypotheses, no new trials, N unchanged everywhere.

---

## Scan findings (Cowork, 2026-06-03 — independently verify each before fixing)

**F1 — CRITICAL: six unadjusted 2:1 splits.** Massive OHLCV close-to-close shows ~−50% one-day "returns", and ORATS cores (`pxAtmIv`/`priorCls`) shows the SAME halving — i.e., both vendors carry genuine raw market prices through real share splits; nothing in the pipeline adjusts for them:
| Ticker | Split date | Pre→post close |
|---|---|---|
| SMH | 2023-05-05 | 243.61 → 124.38 |
| XLB | 2025-12-05 | ~88 → 44.09 |
| XLE | 2025-12-05 | 92.22 → 45.92 |
| XLK | 2025-12-05 | 291.07 → 146.60 |
| XLU | 2025-12-05 | ~87 → 43.30 |
| XLY | 2025-12-05 | ~238 → 119.73 |

Blast radius: every return, indicator (EMA-89 carries a −50% shock for months), triple-barrier label (fake stop-loss hits), and benchmark spanning those dates for those tickers. SMH is **mid-sample** (contaminates 2023-05 onward); the five sector SPDRs hit the last ~6 months. Notably PR #103's B1 buy-and-hold ate five fake −50% returns on one day (≈ −10.9% fake portfolio day) plus SMH's — B1 was understated.

**F2 — GEX garbage rows (2):** `gex_features.parquet` rows XLI 2024-07-22 and XLP 2024-02-12 carry |values| ~1e222 from degenerate ORATS strikes OI/gamma. Currently only the meta-labeler sanitizes; fix at source.

**F3 — minor (document, don't over-engineer):** (a) no dividend adjustment anywhere (massive has no adj-close; ORATS raw) — all returns are price returns, understating long-only benchmarks ~1.3–2%/yr; (b) ORATS cores `priorCls` glitch on 2024-11-25 (disagrees with both massive and its own 11-22 `pxAtmIv` across many tickers — one-day vendor field glitch; don't use `priorCls` as a feature); (c) summaries `stockPrice` vs massive close differs >0.5% on ~5.6% of days, never >2% (snapshot-timing, benign); (d) strikes sample: 3 crossed quotes / 39,260 rows (guard in sims, benign); (e) cores coverage complete except 1 day each KRE/XLC.

**Clean:** massive has zero gaps/dups/NaN/OHLC violations across 32,545 rows; cores/summaries units and coverage sane; strikes deltas/dte/prices sane.

---

## Tasks (in order)

1. **Corporate-actions table:** `config/corporate_actions.yaml` listing the six splits (ticker, ex-date, ratio). Independently verify each ratio from the data (both vendors) before writing. Hash-pin awareness: do NOT touch `lock_manifest.txt` entries; this is a new config file.
2. **Adjusted loader:** one canonical function (e.g., `optionsr.data.adjusted.load_adjusted_ohlcv()`) that back-adjusts OHLC (+volume forward-adjusts) using the table. **CRITICAL distinction:** indicators/labels/returns/benchmarks use ADJUSTED series; the option sims keep using RAW spot aligned with RAW chains (strikes are contemporaneous market prices — adjusting spot but not strikes would corrupt moneyness). Make the raw-vs-adjusted contract explicit in docstrings.
3. **Ingest guard (permanent):** a data-quality check + test that flags any 1-day close ratio in split bands (0.49–0.51, 1.96–2.04, 0.32–0.345, 2.94–3.06, …) for any ticker not covered by `corporate_actions.yaml` — fail loudly. This is the regression guard so the next split can't silently poison anything.
4. **GEX source sanitization:** in `orats_gex_real.py` (or its consumer), drop/NaN rows with |gamma·OI| beyond a sane bound (e.g., 1e12) and log them; regenerate `gex_features.parquet` if cheap.
5. **Re-certification reruns (same pre-registered analyses, corrected inputs — NOT new trials, N unchanged):** re-run `run_campaign.py --with-h2` (006), `run_underlying_diagnostic.py` (#102), `run_beta_alpha_diagnostic.py` (#103) on adjusted data. Write `optionsr_logs/decisions/SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-XX.md` + a short addendum section in each REPORT with a before/after table for every headline number, stating plainly whether each verdict (006 FAIL, #102 right-signal-wrong-instrument, #103 BETA) stands or changes. Do not editorialize the deltas — report them. If any verdict flips, STOP and surface to the operator before writing conclusions.
6. **Unit tests:** hand-computed adjustment case (synthetic series with a 2:1 split → adjusted returns continuous), guard-trips test, raw-vs-adjusted contract test.

## Hard constraints
- No `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only.
- No LOCK/charter/registry mutation. The reruns are data corrections of already-run pre-registered analyses; label them exactly that.
- Do not "fix" F3 items beyond documenting them (a dividend/total-return upgrade is a separate decision).

## Done means
Branch pushed, PR vs `main`, 9/9 CI green, corporate-actions table + adjusted loader + ingest guard + GEX sanitization landed with tests, the three reruns done with before/after addenda, `PROGRESS.md` + `MASTER_LOG.md` updated, awaiting operator merge.

---
*Origin: Cowork data-integrity scan 2026-06-03 (operator-requested before any new indicator thesis work). Companion: the indicator-verification handoff will follow once the operator uploads the original indicator sources.*
