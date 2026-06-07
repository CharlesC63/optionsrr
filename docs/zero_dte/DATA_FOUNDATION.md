# SPX 0DTE data foundation

The data + instrumentation foundation for the discretionary **SPX 0DTE** track
(SPXW PM-settled). **Instruments and data only — no thesis, backtest, or signal
work.** The binding constraint: our ORATS subscription is **EOD**, and 0DTE
options expire same-day, so EOD chains cannot price them intraday. Two prongs:
**(A) forward-capture now** (every uncaptured day is validation history lost),
and **(B) a documented approximation path** so backtesting can begin on what
exists.

## Access matrix (Task-0 probe, measured 2026-06-04 — real calls, not assumed)

| Surface | ORATS (EOD sub) | UW (`UNUSUAL_WHALES_TOKEN`) | Massive REST (`MASSIVE_API_KEY`, probed 2026-06-04) |
|---|---|---|---|
| SPX EOD option chain (bid/ask/IV/greeks/OI/vol) | ✅ `hist/strikes` `ticker=SPX`, `dte=0,1` → 0DTE/1DTE | ✅ `option-contracts` (SPXW symbols) | — *(options ORATS-only per operator rule)* |
| SPX EOD IV smile (by moneyness/expiry) | ✅ `hist/monies/implied` | — | — |
| SPX EOD OHLC / IV metrics | ✅ `hist/dailies`, `hist/cores` | — | — |
| SPX **intraday** option chain (RTH) | ❌ EOD-only (403) | ✅ `option-contracts` (intraday marks) | ❌ `snapshot/options/SPX` → **403 NOT_AUTHORIZED** |
| Options contracts listing / per-contract 1m bars | (via strikes) | — | ✅ `reference/options/contracts` + `/v2/aggs O:…` — **probe-only; NOT used (options = ORATS)** |
| SPX GEX by strike (per expiry) | (derivable) | ✅ `greek-exposure/strike-expiry` | — |
| SPX flow / market-tide | — | ✅ `market/market-tide` | — |
| SPX spot | ✅ `hist/dailies.clsPx` (EOD) | ✅ `stock-state` (intraday `tape_time`) | (via I:SPX bars) |
| **SPX/I:SPX intraday underlying OHLC** | ❌ EOD-only | ❌ "no permission for index ticker SPX" | ✅ **`I:SPX` 1m + 5m, ≥2y** (`/v2/aggs/ticker/I:SPX/…`) — retires the SPY×10 proxy |
| **SPY** intraday underlying OHLC | ❌ | ✅ 5m/15m/30m/1h, ~2500-bar cap (shallow) | ✅ **1m + 5m, ≥5y depth** (`/v2/aggs/ticker/SPY/…`) — the deep source |
| **SPY** dark-pool prints (price/size/time/condition) | — | ✅ `darkpool/SPY` (discrete prints; MobyTick-rebuild source) | ≈ `/stocks/v1/short-volume` (daily venue-aggregated ATS — different shape) |

**Massive REST enabled 2026-06-04** (key `MASSIVE_API_KEY`). Equities/index bars are
unrestricted (existing lake vendor); **options are ORATS-only** per the operator
vendor rule (2026-06-04) — Massive options endpoints were probed but are not used.
**Nothing critical is MCP-only**; **Polygon/ThetaData are not used** (hard
constraint). Full probe matrix: `data/cache/massive_probe.json` (gitignored) +
the decision record.

## What EXISTS (usable today)

- **EOD SPX 0DTE chains + smile** from ORATS → the pricer's frozen-smile input
  and the authoritative EOD leg of the capture.
- **Deep intraday minute bars** (Massive) under `data/cache/intraday_massive/`
  behind `optionsr.data.intraday.load_intraday(ticker, res, source="auto")`
  (prefers Massive, falls back to the UW cache):
  - **SPY 1m: 422,159 bars / 5m: 94,864** (2024-06-03 → 2026-06-03, dups=0).
  - **I:SPX 1m: 195,606 bars / 5m: 39,362** (2024-06-03 → 2026-06-03, RTH-only
    index, dups=0) — the real SPX index series, so the SPY×10 proxy is now
    fallback-only.
  - Resumable to the full subscription depth (SPY 1m goes back ≥5y) via
    `scripts/zero_dte/backfill_massive_intraday.py`. Store layout:
    `data/cache/intraday_massive/<TICKER>/<RES>/yyyy=YYYY/mm=MM.parquet` (`I:SPX`
    → dir `I_SPX`), gitignored.
- **Shallow SPY intraday candles** (UW) under `data/cache/intraday/SPY/` remain
  the `source="uw"` fallback.

## Known I:SPX 1m feed gaps (LOCK-027 repair, 2026-06-07)

The validation audit (`optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`)
found two sessions where SPY had a full 390-bar RTH 1m count but I:SPX/1m was
starved — the `method="ffill"` reindex silently injected prior spot. Re-ingested
2026-06-07 (`backfill_massive_intraday.py` semantics, force-overwrite of the two
month partitions). Outcome:

| Session | SPY 1m RTH | I:SPX 1m RTH (before) | After re-pull | Status |
|---|---:|---:|---:|---|
| 2025-09-09 | 390 | 182 (morning missing) | **390** | **REPAIRED** — Massive now serves the full session |
| 2024-08-22 | 390 | 121 (only 09:30–11:30) | 121 | **FEED-PERMANENT** — Massive serves only the morning; no afternoon I:SPX bars exist upstream |

2024-08-22 is a **feed-permanent** upstream gap; it is **not** silently tolerated:
the LOCK-027 I:SPX **staleness guard** (`confluence.build_confluence_events`, > 5 min
stale ⇒ skip + `n_skipped_stale`) drops any event whose entry/exit label has no fresh
I:SPX bar, and the loader assertion
(`confluence.ispx_session_coverage_warnings`, SPY ≥ 380 1m but I:SPX/1m < 300 ⇒ loud
warning) flags the session at load time. Integrity report:
`optionsr_logs/audits/ISPX_REPAIR_INTEGRITY_2026-06-07.md`. (The store itself is
gitignored; only this documentation and the integrity report are committed.)

## Hold-grid backtestability (operator scalp tiers)

The scalp profile (typical hold 5–10 min, hard max 30–60 min) maps to the
hold-grid `{5, 10, 15, 30, 60}` min. With the Massive backfill, **every tier is
now backtestable on ≥2y of real underlying minute bars** (SPY *and* the I:SPX
index): the 5/10-min scalp tier reads 1m bars; 15/30/60-min tiers read 5m (or
resampled 1m). Option-leg P&L over those holds remains the **frozen-smile BSM
approximation** (ORATS smile) — measured-PnL via real option bars is out of scope
(options are ORATS-only; Massive option bars were probed but not adopted).

## What is CAPTURED (the data clock — started 2026-06-04)

`scripts/zero_dte/capture_spx.py` (see `CAPTURE_SETUP.md`) appends, per snapshot:
SPX spot, the SPXW 0DTE chain (strikes ±5% of spot), GEX by strike, market-tide,
and **SPY dark-pool prints** (`darkpool/SPY`, price/size/`executed_at`/condition,
≥ 50,000 shares; `--darkpool-min-size` overridable) — UW intraday + ORATS at the
close. Append-only partitioned parquet under `data/capture/zero_dte/<table>/
date=YYYY-MM-DD.parquet` (gitignored), idempotent, schema-checked, manifested.
The **dark-pool partition dedups on the PRINT identity** (`tracking_id`,
`executed_at`, `price`, `size`) rather than the snapshot key, so overlapping
intraday pulls collapse to one row per print — the partition is the day's
deduplicated off-exchange tape regardless of cadence (dark pool runs at EOD at
minimum). At **EOD** it also appends a **candles partition** — the day's SPY 1m +
5m bars from Massive (`source` of record; UW cannot serve 1m), dedup on bar
identity (ticker, resolution, bar_ts). **Real snapshots verified on disk
2026-06-04** (SPX 7553.68; ORATS 284-row chain + UW 91 + GEX 240 + tide; **34 SPY
dark-pool prints ≥ 50k**; **1,104 SPY candle bars** for the prior session — both
idempotent across a re-pull).

## What is APPROXIMATED (and the honest caveats)

1. **SPX intraday underlying → SPY×10 proxy is now FALLBACK-ONLY.** As of the
   Massive expansion (2026-06-04) the **real I:SPX index 1m/5m** is available
   (`load_intraday("I:SPX", res, source="auto")`), so level-anchored work should
   use it. `load_spx_proxy_intraday()` (SPY×ratio, every row flagged
   `is_proxy=True`/`proxy_source="SPYx10"`) remains only for pre-backfill windows
   or as a coarse cross-check; the basis-risk caveat (dividends/basis/tracking
   error, SPY's own auctions) still applies and `load_intraday("SPX", source="uw")`
   still raises rather than silently proxy.
2. **0DTE option pricing → frozen prior-EOD smile** (`optionsr.sims.zero_dte_pricer`).
   Black-Scholes reprice of any SPX 0DTE leg/vertical/fly/condor at any intraday
   timestamp, off the prior-EOD ORATS smile held **constant** through the day,
   time-to-expiry decaying to the 4:00 PM ET cash settlement (SPXW PM-settled).
   **Known, intentional error:** real 0DTE IV moves violently intraday; on
   vol-spike/crush days this mis-prices. That error is NOT tuned away here —
   quantifying it is the whole point of the capture.

## Error-model plan (the NEXT PR, not this one)

`scripts/zero_dte/validate_pricer.py` reprices captured legs with the frozen
smile and reports the error distribution (pricer mark − captured mid) by
moneyness/time-of-day. As captures accrue, that becomes a fitted **error model**
(e.g. an intraday IV-dynamics correction or an empirical residual surface) — a
deliverable of the pre-registered 0DTE signal study that follows, never asserted
in this instrument-only PR.

## Scope / guardrails

This PR mutates no charter/registry/LOCK. The `_0DTE` sleeve already exists in
the 12-sleeve roster; this is its data foundation, not an advancement. The daily
trend-direction family stays **closed** (PR #103) — 0DTE is a distinct intraday
family. No "does it predict?" question is in scope here.
