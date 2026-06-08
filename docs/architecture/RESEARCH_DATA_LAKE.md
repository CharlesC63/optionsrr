# Research Data Lake — inventory (audited 2026-06-08, live S3 read)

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

*Access: IAM user `MacOptionsRR`. Operator uploaded static access keys to wire this
in — treat as ROTATE-AFTER-USE. Long-term, the loaders should use an instance/role
profile (infra lane), never committed keys.*
