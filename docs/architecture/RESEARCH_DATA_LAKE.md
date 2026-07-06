# Research Data Lake — inventory (audited 2026-06-08, live S3 read)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** The three buckets
> described below were deleted on 2026-07-04 (root-user consolidation
> sweep). The active substrate is `optionsrr-703-research-569016464204`;
> the layouts documented here are historical and pending a LOCK-047-era
> rewrite. See LOCK-045 amendment 003.

The canonical research data for OptionsRR lives in three S3 buckets (account
569016464204, us-east-1), audited 2026-06-08 with a read-only listing + schema
sample. **All research data is DAILY / EOD** — there is no intraday data in the
lake. (The local `data/cache/intraday_massive/` SPY-1m carve-out used by the paused
0DTE track came from the Massive *REST* intraday endpoint, NOT these buckets.)

## `optionsrr-data-569016464204` — underlying daily bars

- `historical/massive/equities/<TICKER>/yyyy=YYYY/mm=MM/*.parquet` — **141** liquid
  names + ETFs (AAPL…XOM, the SPDR sector set XLE/XLF/XLK/…, vol products
  VXX/UVXY/SVXY, ARKK/QQQ/IWM/DIA, single names incl. NVDA/TSLA/PLTR/COIN). Coverage
  yyyy=2016→2026.
- `historical/massive/indices/<IDX>/yyyy=YYYY/mm=MM/*.parquet` — **19** indices:
  `^SPX ^NDX ^RUT ^OEX ^DJI`, full vol complex `^VIX ^VIX9D ^VIX3M ^VIX6M ^VVIX
  ^OVX ^GVZ ^RVX ^SKEW`, rates `^IRX ^FVX ^TNX ^TYX`. Coverage yyyy=2023→2026.
- **Schema (bars):** `trade_date, ticker, open, high, low, close, volume, vwap,
  n_trades`. One row per trading day. **Indices have `volume=0`** (the I:SPX lesson:
  volume-gated signals must use equity/ETF volume, never an index).
- `historical/SPY/`, `historical/VIX/` — present but EMPTY (legacy dirs).
- Top-level `orats_cores_summaries_2010-01-01_2026-05-01.parquet` — a long-history
  cores/summaries roll-up (2010→2026).

## `optionsrr-orats-569016464204` — EOD option chains + IV analytics

- `historical/<TICKER>/<DATASET>/yyyy=YYYY/mm=MM/*.parquet` — **134** underlyings
  (SPY, QQQ, IWM, sector ETFs, single names). **SPX/SPXW absent** — options are on
  SPY/ETFs/equities only; index strategies express via SPY or the liquid proxy.
- **9 datasets per ticker** — confirmed present: `cores, dailies, hvs, ivrank,
  strikes, summaries` (+ 3 more to enumerate at wiring time). Coverage ~2015/2016
  → 2026-05.
- **`strikes`** (the chain): `trade_date, ticker, expir_date, strike, option_type,
  bid, ask, mid_iv, delta, gamma, theta, vega, open_interest, volume` — full EOD
  chain across all listed expiries (~170k rows/month for SPY). This is the
  authoritative options research surface and the option-PnL pricer input.
- **`summaries`:** `trade_date, ticker, iv_30d_smv, iv_60d_smv, iv_90d_smv,
  dlt25Iv30d, dlt75Iv30d` (constant-maturity IV + 25/75-delta wings).
- **`cores`:** `trade_date, ticker, atm_iv_30d/60d/90d, iv_pctile_1y, skew_30d`
  (ATM term structure, IV percentile, skew).

## `optionsrr-models-569016464204` — `_regime/` + model artifacts (write via promote.py only)

## Consequences for the research track

1. EOD lake ⇒ the original-design sleeves are **daily/swing options strategies**
   (VRP, IC, term-structure, skew, vol-carry) — the strategy_005 VRP/IC family is
   the template, not the intraday 0DTE engine.
2. ORATS remains the options source (operator rule intact); these buckets ARE that
   source at full history. tastytrade is execution + live feed only (LIVE), never
   a research-data source.
3. Universe = the 134 ORATS names ∩ 141 bar series (≈ the ORATS set; confirm the
   intersection at wiring). Vol-complex indices are signal/context inputs.
4. SPX options unavailable EOD ⇒ any SPX thesis is expressed through SPY (10×
   notional) or stays a signal-only input from `^SPX` bars.

## ⚠ Adjustment conventions (verified live 2026-06-08)

The lake carries price in **three different split conventions** — mixing them across a
split is a 2-4x error. Full table + the moneyness landmine in
`docs/architecture/data_dictionary.md` ("Adjustment conventions").

| Surface | Convention |
|---|---|
| Massive bars (`optionsrr-data`) | **RAW** — shows splits; source of truth for split detection + back-adjustment |
| ORATS `dailies` | **ADJUSTED** — continuous; blind to splits (do NOT use for split detection or re-adjust) |
| ORATS `strikes` | **AS-TRADED / RAW** — tracks the raw underlying; pair moneyness with a RAW underlying only |

Control: SMH's known 2:1 split (2023-05-05) reads 243.61 -> 124.38 in Massive (raw,
halves) but a flat 120.54 -> 123.09 in `dailies` (adjusted). Split detection
(`detect_unregistered_splits`, the audit's split scan) MUST run on the raw Massive bars
over full history — this is what briefly de-registered the real XOP 1:4 reverse split.

*Access: IAM user `MacOptionsRR`. Operator uploaded static access keys to wire this
in — treat as ROTATE-AFTER-USE. Long-term, the loaders should use an instance/role
profile (infra lane), never committed keys.*
