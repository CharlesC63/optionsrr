# PR-TrendSpider-Indicators — Lead Prompt (clean-room TrendSpider layer + intraday branches)

**Branch:** `feat/trendspider-indicators`
**Run AFTER PR #105 merges; ideally after `PR-0DTE-Data-Foundation` (its capture store feeds the UW adapters — if it hasn't run yet, build the adapters against direct pulls with a documented fallback to the capture-store schema).**
**Goal:** clean-room build of the operator's TrendSpider indicator set into a new canonical package, from the staged ground truth `docs/indicators/originals/ORIGINALS_trendspider.md` (operator upload 2026-06-04, READ-ONLY — transcribed param strings, settings panels, screen values, and 3 verbatim scripts). Plus: **intraday parameter branches for the 13 existing `optionsr.indicators.tos` classes.** This is the indicator substrate for the discretionary SPX 0DTE track. **Instrument-building only — NO thesis/backtest/strategy work, no tuning.**

Roster change is **operator-authorized** (documented, not silent). `B3Ensemble` stays excluded.

---

## Classification (from the staging doc — binding)

- **Group A (full source → rebuild exact):** Flowbot, MAEC, Turtle (reference).
- **Group B (public algorithm + visible params + screen goldens → rebuild from spec):** KDE Support & Resistance, Gann Swing (2-Bar/Continuation), Harmonic Patterns, MobyTick Dark Pool Levels (→ **rebuild natively from UW dark-pool prints**), Chande Adaptive Donchian, BlueMoon MA-line systems (lines exact; trigger logic = canonical, flagged), Daily Pivot Breakout (canonical, params unconfirmed — flag).
- **Group C (proprietary black boxes → EXCLUDED):** ExtremeEdge Pro, AdaptiveTrend, PullbackPro, ZoneCast-Base (TrendPulse); GRM, SGE-A2C, TOF (DAFE). **No pseudo-rebuilds from eyeballing paint. They never enter the feature registry, any backtest, or any feature set.** Their *concepts* get transparent plainly-named equivalents later (strike walls / flow pressure land in the 0DTE signal-study PR from captured raw data — out of scope here except `dark_pool_levels` + `flow_panel`, which ARE in scope because their raw data sources exist now).

## Tasks (in order)

0. **Commit the staged ground truth** `docs/indicators/originals/ORIGINALS_trendspider.md` as-is (READ-ONLY; treat exactly like `ORIGINALS_thinkscript.md`).
1. **Package** `src/optionsr/indicators/tsp/` mirroring the `tos` pattern: `Indicator` ABC, params dataclasses, every meaningful internal state exposed as a named numeric sub-part, package `__init__` with `ALL_TSP_INDICATORS`.
2. **Group A exact rebuilds (from the verbatim scripts):**
   - `maec.py` — Market Absorption & Efficiency Classifier: efficiency ratio, absorption detector (small-range + rejection-wick branches), 7-state machine, purple-sequence counter (incl. negative end-of-streak marker), absorption S/R levels (note: the script's levels paint retroactively from the zone bar — make level *publication* causal: a level exists from its detection bar forward), volume/price divergence, transition signals. Hand-computed tests for each branch.
   - `flow_panel.py` — Flowbot's aggregation engine, **data-source-agnostic**: takes a normalized flow DataFrame (`type/size/strike/dte/premium/timestamp`), parameterized DTE window **including 0DTE**; outputs sentiment, pc_vol, pc_premium, totals, top-expiry/top-strike tables as sub-parts. UW adapter (flow alerts/option trades → that schema; prefer the capture store, fail-loud direct-pull fallback).
   - `turtle.py` — low priority, reference port (NVDA 15m golden: plots 217.550/214.510/232.280/214.510/217.725).
3. **Group B spec rebuilds (causality is the hard part — apply the Swing-Levels lesson):**
   - `kde_support_resistance.py` — pivots (L=8/R=8 → a pivot is KNOWN only `pivot_right` bars after it forms), rolling sample 220 pivots, Gaussian KDE (Silverman auto-bandwidth ×1, ATR-bandwidth mult 0.45, min bandwidth 8 ticks), grid 120 bins, top-4 peaks/side with peak filter 0.32 + min separation 0.65×ATR(14), zone half-width 0.22×ATR, lookback 420. Sub-parts: level prices, KDE strengths, distance-to-nearest-S/R. **Goldens:** $SPX 5m 2026-06-03 → R 7595.03/96.3%, S 7567.22/100.0%, R 7530.87/78.5%, S 7501.75/84.9% (feed differs — assert level proximity + ordering + count within documented tolerance, not exact floats).
   - `gann_swing.py` — 2-bar Gann swing with Continuation outside-bar logic; swing line + direction + bars-since-turn sub-parts; swing turns confirm causally. Golden: $SPX 5m value 7553.650.
   - `harmonic_patterns.py` — XABCD engine, pivots (5/1), tolerance 0.05, published ratio tables for: Gartley, Bat, Alt Bat, Crab, Deep Crab, Butterfly, Shark, Cypher, 5-0, Nen Star, **Three Drives (Standard)**. PRZ box, targets (R:R auto, multiple 2), SL. Pattern confirmed only at D + `pivot_right` bars (causal). Scope control: detection + levels as sub-parts; no trade management. **Golden:** the staged $SPX BEAR 3 DRIVES (entry 7597.27, SL 7599.64, T1–T4, AD/XA 1.754, R:R 4.42).
   - `dark_pool_levels.py` — **UW-native**: top-N dark-pool prints by share size over a date window (defaults: 30 days, N=30, min 50k shares) → level prices + sizes + dates + rank; reads the capture store (fallback: direct UW pull, fail loud). **Cross-vendor validation:** compare against the staged MobyTick top-30 SPY table (2026-06-03) — document match rate and any vendor print-filtering differences honestly.
   - `chande_adaptive_donchian.py` — adaptive Donchian (channel 10–30, offset 10–20 adapted per Chande's published volatility-ranking approach); document the chosen interpretation; NVDA 15m goldens 223.640/214.580.
   - `ma_lines.py` — the BlueMoon line sets as plain MA utilities (EMA 10/21/50/200 + ATR-buffer stop line; SMA 32/64/128/200 band set): lines are exact-testable; any LONG/EXIT trigger logic is implemented as a *canonical, flagged* interpretation, clearly marked NOT-vendor-verified.
   - `daily_pivots.py` — canonical floor-trader daily pivots (P/R1-R3/S1-S3) computed from prior RTH session; params unconfirmed — flag.
4. **Group C record:** decision-record section listing the seven black boxes as EXCLUDED with the staged evidence (GRM's own panel WR 24.0%/NetPnL −1.09%; SGE-A2C's own IS-vs-OOS split 52.4%→33.3% labeled "trained, not predictive"; TOF [SYN] synthetic walls; AdaptiveTrend label-density unfalsifiability note). No code.
5. **Intraday branches for the 13 `tos` indicators:** parameterize for 5-min/15-min use per `ORIGINALS_thinkscript.md` — use each script's intraday aggregation blocks where they exist (e.g., HiLoElite's per-aggregation OB/OS tables); where the original only specifies daily params, the daily params apply per-bar on intraday data and the catalog says so explicitly. No formula changes; truncation suite must stay green on intraday indexes (5-min DatetimeIndex test fixtures — verify `iso_week_id`/weekly-cadence paths behave on intraday timestamps; QuantPivots' week handling included).
6. **Truncation-invariance suite (BLOCKING, permanent)** extended over EVERY sub-part of every new `tsp` indicator + the intraday-branch runs, with the planted-look-ahead self-test pattern.
7. **Docs:** extend `docs/indicators/catalog.md` with the `tsp` section (classification table, sub-part enumeration, causality notes, golden-vector tolerances); write `optionsr_logs/decisions/TRENDSPIDER_INDICATORS_2026-06-04.md` (operator-authorized roster addition; Group C exclusions; flagged canonical interpretations). Touch no LOCK/charter/registry/`lock_manifest.txt`.

## Hard constraints
- Staged originals file is read-only ground truth. **No thesis/backtest/strategy work; no tuning; no "does it predict?" questions.**
- Black boxes: no pseudo-rebuilds; exclusion documented. Flagged-canonical interpretations clearly labeled in code + catalog.
- Real-data computations use the split-adjusted loader for OHLCV; UW adapters fail loud; nothing silently substitutes synthetic data (the TOF [SYN] lesson).
- import-linter 6/6; full pytest green; no `Co-Authored-By: Claude` / no "Generated with Claude Code"; "advancement gate" terminology; ORATS only among paid options vendors (`ORATS_BASE_URL` untouched); `ib_async` only.

## Done means
Branch pushed, PR vs `main`, 9/9 CI green: staged originals committed; Group A exact rebuilds + Group B spec rebuilds landed with golden-vector tests (documented tolerances) + the dark-pool cross-vendor validation report; Group C exclusions recorded; intraday branches of the 13 tos indicators tested; truncation suite green over everything; catalog + decision record; `PROGRESS.md`/`MASTER_LOG.md` updated; awaiting operator merge. **Deliverable: the complete, causal, ground-truth-documented indicator substrate for the pre-registered 0DTE signal study.**

---
*Origin: operator pivot 2026-06-03/04 (discretionary SPX 0DTE on TOS) + TrendSpider upload 2026-06-04 (14 screenshots, 3 verbatim scripts, 11 store links) staged at `docs/indicators/originals/ORIGINALS_trendspider.md`.*
