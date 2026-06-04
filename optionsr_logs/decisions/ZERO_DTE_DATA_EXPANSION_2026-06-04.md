# 0DTE data expansion — Massive intraday backfill + capture-gap closure (2026-06-04)

**Date:** 2026-06-04
**Type:** INSTRUMENT/DATA EXPANSION — deepen the 0DTE program's intraday history.
**Advances nothing, mutates no charter/registry/LOCK/`lock_manifest.txt`, N unchanged.**
No thesis/backtest/signal work; loaders fail loud; nothing silently proxies or
substitutes synthetic data.
**Origin:** operator scalp requirements (typical hold 5–10 min, hard max 30–60 min,
2026-06-04) + operator-enabled **Massive.com REST API** (`MASSIVE_API_KEY`) +
the `massive-api` skill. Builds on PR #106 (capture store) and PR #108 (dark-pool
partition). The dark-pool partition was shipped separately as #108 and is NOT
re-implemented here.

## Why this PR

Two gaps capped the 0DTE program: (1) intraday history was too shallow — UW serves
~6 RTH days of 1-min bars (2500-bar cap) and refuses SPX index OHLC, so the
5–10 min hold tier could not be backtested; (2) the SPY×10 proxy was the only SPX
intraday "level." Massive (already the equities-lake vendor) was enabled to close
both.

## Vendor rule (operator decision, recorded)

The standing rule is "options data: ORATS only, never Polygon/ThetaData." Massive
options data was probed under this PR's gate. **Operator decision 2026-06-04:
"options should always use ORATS."** Therefore:

- **Equities / index bars from Massive: adopted** (unrestricted — existing vendor,
  same asset class as the lake).
- **Options data from Massive: PROBED ONLY, NOT USED.** ORATS remains the options
  vendor of record. `ORATS_BASE_URL` untouched. The probe confirmed Massive *does*
  serve options contracts + per-contract 1m bars (chain snapshot 403), but per the
  operator rule none of it is adopted — **Task 3 (Massive options pilot) is
  declined**, not merely deferred. No `validate_pricer_vs_massive` was built; the
  0DTE pricer error model stays the frozen-smile BSM approximation pending a future
  ORATS-based measurement.

## Task 0 — Massive entitlement matrix (real calls, 2026-06-04)

Key `MASSIVE_API_KEY` resolved env → `~/.optionsrr/.env` (fail-loud; auth =
`Authorization: Bearer`). Full artifact: `data/cache/massive_probe.json`.

| Surface | Result |
|---|---|
| SPY 1m aggregates | ✅ deep — bars returned at 30d / 1y / 2y / **5y** lookback |
| I:SPX index 1m | ✅ entitled (recent + ≥2y backfilled) — retires the SPY×10 proxy |
| I:SPX daily | ✅ ~2y depth (5y window empty) |
| Options contracts listing (`/v3/reference/options/contracts`) | ✅ entitled (sample `O:SPX260618C…`) |
| Per-contract option 1m bars (`/v2/aggs O:…`) | ✅ entitled — but **not used** (options = ORATS) |
| Option chain snapshot (`/v3/snapshot/options/SPX`) | ❌ 403 NOT_AUTHORIZED |
| Short volume (`/stocks/v1/short-volume`) | ✅ entitled — daily venue-aggregated ATS (different shape from UW's discrete prints) |
| WebSocket | not probed (no streaming work this PR) |

Pagination follows `next_url`; observed limit max 50000/page; no rate-limit
throttling hit during the probe/backfill (client has 429 backoff regardless).

## What was built

- **`optionsr.data.massive`** — Polygon-style REST client: `resolve_massive_token`
  (env → dotfile, fail-loud, never hardcoded), Bearer auth, `next_url` pagination,
  429 retry/backoff, typed errors, `bars_to_frame`. 12 hermetic tests.
- **Capture candles partition** (`scripts/zero_dte/capture_spx.py`) — at EOD,
  appends the day's SPY 1m + 5m bars from Massive; dedup on **bar identity**
  (ticker, resolution, bar_ts); same append-only/schema-drift/manifest/fail-loud
  pattern as the other five partitions. Verified: 1,104 real SPY bars for the prior
  session on disk, idempotent re-run (+0). 5 dedup tests.
- **Massive minute-bar backfill** (`scripts/zero_dte/backfill_massive_intraday.py`)
  — resumable month-by-month into `data/cache/intraday_massive/<TICKER>/<RES>/
  yyyy=YYYY/mm=MM.parquet` (gitignored), per-series fail-loud integrity report.
- **`load_intraday(..., source="auto"|"massive"|"uw")`** — prefers the Massive
  store, falls back to the UW cache; I:SPX served from Massive; index OHLC still
  raises on the UW path. 9 hermetic source-routing tests; existing 6 intraday
  tests still green.

## Backfill inventory (24 months landed, all dups=0)

| Series | Bars | Span |
|---|---:|---|
| SPY 1m | 422,159 | 2024-06-03 → 2026-06-03 |
| SPY 5m | 94,864 | 2024-06-03 → 2026-06-03 |
| I:SPX 1m | 195,606 (RTH-only) | 2024-06-03 → 2026-06-03 |
| I:SPX 5m | 39,362 (RTH-only) | 2024-06-03 → 2026-06-03 |

Resumable to the full subscription depth (SPY 1m ≥5y). Store size ~26 MB
(gitignored).

## Hold-grid backtestability (the deliverable)

The scalp hold-grid `{5, 10, 15, 30, 60}` min is now backtestable on **≥2y of real
underlying minute bars** for SPY *and* the I:SPX index (5/10-min from 1m;
15/30/60-min from 5m or resampled 1m), through one loader (`load_intraday(...,
source="auto")`). Option-leg P&L over those holds remains the frozen-smile BSM
approximation (options = ORATS-only; Massive option bars probed but not adopted).

## Constraints honoured

`MASSIVE_API_KEY` via env/dotfile only (never hardcoded); `ORATS_BASE_URL`
untouched; options ORATS-only; `ib_async` only; "advancement gate" terminology;
no Claude trailers. Touches no LOCK / charter / `models/registry.yaml` /
`lock_manifest.txt`. import-linter clean (`optionsr.data.massive` sits in the data
layer; `intraday`/scripts → `data.massive` is a same/downward dependency).
