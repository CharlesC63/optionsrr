# SPX 0DTE data foundation — capture clock + approximation pricer (2026-06-04)

**Date:** 2026-06-04
**Type:** DATA + INSTRUMENT foundation — **no thesis/backtest/signal work, no
advancement claim.** Mutates no charter/registry/LOCK/`lock_manifest.txt`.
**Origin:** operator pivot 2026-06-03/04 — a **discretionary SPX 0DTE options
system traded manually on thinkorswim**, built later on the 13 clean-room `tos`
indicators (PR #105) + incoming TrendSpider uploads.

## Operator pivot recorded (do not relitigate)

The operator activated a new **intraday** track: discretionary SPX 0DTE.
Decisions (2026-06-04): underlying = **SPX only** (SPXW PM-settled 0DTE);
structures (a later PR) = both premium-selling and directional; data =
**approximate + capture**. TrendSpider indicators arrive as screenshots
separately (out of scope here). The daily **trend-direction family stays closed**
(per `STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md`) — 0DTE is a *new intraday
family*, not a reopening. The `_0DTE` sleeve already exists in the 12-sleeve
roster; this PR builds its data foundation only.

## Access matrix (Task-0 probe — measured with real calls, 2026-06-04)

| Surface | ORATS (EOD) | UW (standalone token) | Massive |
|---|---|---|---|
| SPX EOD chain (`hist/strikes`, `dte=0,1`) | ✅ | ✅ `option-contracts` | — |
| SPX EOD smile (`hist/monies/implied`) | ✅ | — | — |
| SPX EOD OHLC/IV (`hist/dailies`,`hist/cores`) | ✅ | — | — |
| SPX intraday option chain | ❌ EOD-only (403) | ✅ `option-contracts` | — |
| SPX GEX by strike/expiry | (derivable) | ✅ `greek-exposure/strike-expiry` | — |
| SPX market-tide flow | — | ✅ `market/market-tide` | — |
| SPX spot | ✅ EOD | ✅ `stock-state` (intraday) | — |
| **SPX intraday underlying OHLC** | ❌ | ❌ "no permission for index ticker SPX" | ❌ absent |
| SPY intraday OHLC | ❌ | ✅ 5m/15m/30m/1h (≤~2500 bars/call) | daily adj only |

Full detail in `docs/zero_dte/DATA_FOUNDATION.md`. **Nothing critical is
MCP-only** — the standalone `UNUSUAL_WHALES_TOKEN` covers chains/GEX/flow/spot and
SPY candles, so the capture daemon runs unattended. Polygon/ThetaData unused
(hard constraint), despite a `POLYGON_API_KEY` in the env.

## Capture clock

**Started 2026-06-04** (`data/capture/zero_dte/capture_manifest.json`
→ `clock_start`). First real snapshot verified on disk: SPX spot 7553.68, 0DTE
expiry 2026-06-04, ORATS 284-row chain + UW 182 + GEX 240 + tide. Cadence: every
30 min RTH (UW) + EOD authoritative ORATS chain; idempotent append-only parquet,
schema-drift + duplicate-snapshot + session-gap guards, manifest per run. Install
the scheduler per `docs/zero_dte/CAPTURE_SETUP.md` to keep it running unattended.

## Approximation contract

- **SPX intraday underlying = SPY×10 PROXY** (`load_spx_proxy_intraday`), every
  row flagged `is_proxy=True` / `proxy_source="SPYx10"`; `load_intraday("SPX")`
  **raises**. Basis risk is documented loudly; placeholder until a real SPX
  intraday feed is sourced.
- **0DTE option pricing = frozen prior-EOD ORATS smile** Black-Scholes reprice
  (`optionsr.sims.zero_dte_pricer`), TTE decaying to the 4:00 PM ET cash
  settlement. Frozen-smile error (intraday IV dynamics unmodelled) is **not tuned
  away** — it is the quantity the capture exists to measure. The error MODEL is
  the next PR's deliverable; `scripts/zero_dte/validate_pricer.py` is the hook.

## Deliverables landed

- `src/optionsr/sims/zero_dte_pricer.py` (BSM + frozen smile + structures; 12
  hand-computed tests) — instrument only.
- `src/optionsr/data/intraday.py` (UW SPY intraday loader, ET-based RTH +
  session-gap guards, flagged SPX proxy; 6 tests) + `scripts/zero_dte/backfill_intraday.py`.
- `scripts/zero_dte/capture_spx.py` (the daemon) + `validate_pricer.py` + the
  launchd plist + `docs/zero_dte/{DATA_FOUNDATION,CAPTURE_SETUP}.md`.

## Next (queued, separate)

PR-TrendSpider-Indicators (post-upload; intraday branches of the 13 `tos`
indicators from the originals), then the **pre-registered 0DTE signal study**
(where the error model and any "does it predict?" work live).

## Cross-references

- Handoff: `optionsr_logs/handoffs/PR-0DTE-Data-Foundation_Lead_prompt.md`
- Indicator layer: PR #105 (`optionsr.indicators.tos`)
- Data adjustment foundation: PR #104
