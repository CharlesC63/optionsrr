# SPX 0DTE data foundation

The data + instrumentation foundation for the discretionary **SPX 0DTE** track
(SPXW PM-settled). **Instruments and data only — no thesis, backtest, or signal
work.** The binding constraint: our ORATS subscription is **EOD**, and 0DTE
options expire same-day, so EOD chains cannot price them intraday. Two prongs:
**(A) forward-capture now** (every uncaptured day is validation history lost),
and **(B) a documented approximation path** so backtesting can begin on what
exists.

## Access matrix (Task-0 probe, measured 2026-06-04 — real calls, not assumed)

| Surface | ORATS (EOD sub) | UW (standalone `UNUSUAL_WHALES_TOKEN`) | Massive cache |
|---|---|---|---|
| SPX EOD option chain (bid/ask/IV/greeks/OI/vol) | ✅ `hist/strikes` `ticker=SPX`, `dte=0,1` → 0DTE/1DTE | ✅ `option-contracts` (SPXW symbols) | — |
| SPX EOD IV smile (by moneyness/expiry) | ✅ `hist/monies/implied` | — | — |
| SPX EOD OHLC / IV metrics | ✅ `hist/dailies`, `hist/cores` | — | — |
| SPX **intraday** option chain (RTH) | ❌ EOD-only (`one-minute/*`, `hist/strikes/intraday` → 403) | ✅ `option-contracts` (intraday marks) | — |
| SPX GEX by strike (per expiry) | (derivable from strikes) | ✅ `greek-exposure/strike-expiry` | — |
| SPX flow / market-tide | — | ✅ `market/market-tide` | — |
| SPX spot | ✅ `hist/dailies.clsPx` (EOD) | ✅ `stock-state` (intraday `tape_time`) | — |
| **SPX intraday underlying OHLC** | ❌ EOD-only | ❌ **"no permission for index ticker SPX"** | ❌ SPX absent |
| **SPY** intraday underlying OHLC | ❌ | ✅ 5m (~2wk) / 15m (~2mo) / 30m (~3.5mo) / 1h (~7.5mo) — capped ~2500 bars/call | daily adjusted only |
| **SPY** dark-pool prints (price/size/time/condition) | — | ✅ `darkpool/SPY` (off-exchange tape; the MobyTick-rebuild source) | — |

**Nothing critical is MCP-only.** The standalone UW token covers SPX chains,
GEX, flow, spot, and SPY candles — so the capture daemon runs unattended without
a Cowork/Claude session. (UW MCP would add nothing here; SPX index OHLC is blocked
at the token tier regardless.) **Polygon/ThetaData are not used** (hard
constraint), even though a `POLYGON_API_KEY` exists in the env.

## What EXISTS (usable today)

- **EOD SPX 0DTE chains + smile** from ORATS → the pricer's frozen-smile input
  and the authoritative EOD leg of the capture.
- **SPY intraday candles** (UW) cached under `data/cache/intraday/SPY/` behind
  `optionsr.data.intraday.load_intraday("SPY", resolution)`.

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
minimum). **First real snapshots verified on disk 2026-06-04** (SPX 7553.68,
0DTE expiry 2026-06-04; ORATS 284-row chain + UW 91 + GEX 240 + tide; **34 SPY
dark-pool prints ≥ 50k shares**, idempotent across a re-pull).

## What is APPROXIMATED (and the honest caveats)

1. **SPX intraday underlying → SPY×10 proxy.** No programmatic SPX intraday
   feed exists, so `optionsr.data.intraday.load_spx_proxy_intraday()` returns
   SPY candles spliced by a ratio (default 10). **Basis risk is real and loud:**
   SPY is a dividend-paying ETF with its own auctions; `SPY×10` tracks the SPX
   *level* only approximately and the ratio drifts with dividends/basis/tracking
   error. **Every proxy row is flagged** `is_proxy=True`, `proxy_source="SPYx10"`;
   `load_intraday("SPX")` **raises** rather than silently proxy. This is a
   placeholder until a real SPX intraday feed is sourced.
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
