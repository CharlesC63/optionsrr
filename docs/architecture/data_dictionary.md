# Research Data Lake — Data Dictionary

Companion to `RESEARCH_DATA_LAKE.md` (the bucket inventory, audited 2026-06-08).
This file is the **column-level contract** the lake reader (`optionsr.data.orats_lake`)
and the integrity audit (`scripts/audit_research_lake.py`) conform to. Schema rows are
transcribed from the 2026-06-08 audit sample; the integrity audit re-confirms them
against the live parquets and any drift is corrected here first.

All data is **DAILY / EOD**. One row per (trade_date, ...) per file.

---

## Buckets & layout

| Bucket | Contents | Partition layout |
|---|---|---|
| `optionsrr-data-569016464204` | underlying daily bars (equities + indices) | `historical/massive/{equities\|indices}/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_{ac}_{YYYY-MM}.parquet` |
| `optionsrr-orats-569016464204` | EOD option chains + IV analytics | `historical/{TICKER}/{DATASET}/yyyy=YYYY/mm=MM/{TICKER}_{DATASET}_{YYYY-MM}.parquet` |
| `optionsrr-models-569016464204` | `_regime/` + model artifacts | write via `promote.py` only |

The ORATS lake partition is the LOCK-009-v2 `MonthPartition` (`ingest/orats/paths.py`),
which `orats_lake.py` reuses for both S3 keys and the local cache mirror.

---

## Underlying bars — `optionsrr-data-…/historical/massive/`

Read via `optionsr.data.adjusted.load_adjusted_ohlcv` (back-adjusted) for anything that
compares prices across time; raw via `…massive_loader.load_massive_panel` for option-sim
spot. Indexed `(trade_date, ticker)`.

| Column | Type | Units / notes |
|---|---|---|
| `trade_date` | date | one row per trading day |
| `ticker` | str | equity/ETF symbol, or `^IDX` for indices |
| `open` `high` `low` `close` | float | **RAW** vendor price (split-unadjusted — see split surface below) |
| `volume` | float | shares; **indices carry `volume = 0`** (never volume-gate on an index) |
| `vwap` | float | raw |
| `n_trades` | int | trade count (not share-denominated; never split-adjusted) |

- Equities: **141** names, coverage `yyyy=2016→2026`.
- Indices: **19** (`^SPX ^NDX ^RUT ^OEX ^DJI`, vol complex `^VIX ^VIX9D ^VIX3M ^VIX6M
  ^VVIX ^OVX ^GVZ ^RVX ^SKEW`, rates `^IRX ^FVX ^TNX ^TYX`), coverage `yyyy=2023→2026`.

---

## ORATS datasets — `optionsrr-orats-…/historical/{TICKER}/{DATASET}/`

**Eight** datasets exist for the chain universe; single names carry `dailies` only.
`DATASET ∈ {cores, dailies, hvs, ivrank, monies_forecast, monies_implied, strikes,
summaries}` (= `orats_lake.DATASETS`).

### `strikes` — the option chain (authoritative options research surface)

Indexed by row; ~170k rows/month for SPY (~37 expiries × ~242 strikes/day).

| Column | Type | Units / notes |
|---|---|---|
| `trade_date` | date | |
| `ticker` | str | |
| `expir_date` | date | option expiry |
| `strike` | float | |
| `option_type` | str | `C` / `P` |
| `bid` `ask` | float | EOD quote |
| `mid_iv` | float | **decimal** (≈ 0.21) |
| `delta` | float | call δ∈[0,1], put δ∈[-1,0] |
| `gamma` `theta` `vega` | float | greeks |
| `open_interest` `volume` | float | contract counts |

### `summaries` — constant-maturity IV (+ wings)

| Column | Type | Units |
|---|---|---|
| `trade_date` `ticker` | date / str | |
| `iv_30d_smv` `iv_60d_smv` `iv_90d_smv` | float | **decimal** (≈ 0.107) |
| `dlt25Iv30d` `dlt75Iv30d` | float | decimal, 25/75-delta wings |

Coverage ends 2025 — **2026 missing** (back-fill needed; the audit flags the gap).

### `cores` — ATM term structure, IV percentile, skew

| Column | Type | Units |
|---|---|---|
| `trade_date` `ticker` | date / str | |
| `atm_iv_30d` `atm_iv_60d` `atm_iv_90d` | float | **vendor PERCENT** (≈ 10.7) — see foot-gun |
| `iv_pctile_1y` | float | 0–100 percentile (NOT normalised) |
| `skew_30d` | float | ratio |

### `dailies`, `hvs`, `ivrank`, `monies_forecast`, `monies_implied`

Auxiliary EOD analytics (realised-vol history, IV-rank series, ORATS moneyness
forecast/implied surfaces). Columns confirmed at audit; consumed as needed. `dailies` is
the only ORATS dataset present for non-chain single names.

---

## ⚠ IV-scale foot-gun (audited)

`cores` IV is **percent**; `summaries` and `strikes` IV are **decimals**. Mixing them is a
100× error. `orats_lake.load_iv(..., normalize_iv=True)` (default) divides the `cores`
percent IV columns (`atm_iv_30d/60d/90d`) by 100 so every IV in the system is decimal.
`iv_pctile_1y` (a percentile) and `skew_30d` (a ratio) are left untouched.

---

## Options-research universe — the chain-bearing ETFs

`strikes` exists for **22 chain-bearing ETFs** (`orats_lake.CHAIN_UNIVERSE`); single names
have **no chains** (`dailies` only) and are underlying/regime-feature inputs only. SPX/SPXW
are absent EOD — express SPX theses via SPY.

```
SPY QQQ IWM DIA
XLB XLC* XLE XLF XLI XLK XLP XLRE XLU XLV XLY
SMH GDX XBI KRE ITB IYR XOP
```

`*` `XLC` has a shorter chain history (~2018+). `RESEARCH_DATA_LAKE.md` calls this "21
ETFs" but enumerates 22 (the 21 full-history + `XLC`); the integrity audit emits the
per-ticker first/last chain date that settles the exact count. `load_iv("strikes", …)` /
`load_chain(…)` raise `NonChainTickerError` for any ticker outside this set.

---

## Split surface (back-adjustment) — `config/corporate_actions.yaml`

The whole adjustment surface for the chain universe is **6 events** in 10y, all
vendor-verified 2026-06-03 and re-confirmed against the live lake 2026-06-08:

| Ticker | Ex-date | Ratio | Kind |
|---|---|---|---|
| SMH | 2023-05-05 | 2.0 | 2:1 forward |
| XLB XLE XLK XLU XLY | 2025-12-05 | 2.0 | 2:1 forward |

The handoff additionally claimed an **XOP 1:4 reverse (2020-03-30)**; the 2026-06-08
live-lake audit **refuted** it — XOP's full 2016-2026 `dailies` history shows **zero**
split-band jumps (close 27.99 → 27.89 across 2020-03-27 → 03-30). XOP is therefore **not
registered**; registering it would inject a phantom 4x discontinuity into a clean series.

Single-name splits (AAPL/TSLA/NVDA) are **moot for options work** — those names have no
chains. Equity bars are back-adjusted at read by `load_adjusted_ohlcv`, whose
`detect_unregistered_splits` guard fails loudly on any split-band jump not in the table.

---

*Access: IAM user `MacOptionsRR` / boto3 `optionsrr` profile (Devs-Infra lane). Static keys
are ROTATE-AFTER-USE and never committed (enforced by `.github/workflows/secret_scan.yml`).*
