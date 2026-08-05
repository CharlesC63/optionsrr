# Research Data Lake — Data Dictionary

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** The three buckets
> described below were deleted on 2026-07-04 (root-user consolidation
> sweep). The active substrate is `optionsrr-703-research-569016464204`;
> the layouts documented here are historical and pending a LOCK-047-era
> rewrite. See LOCK-045 amendment 003.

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

## ⚠ Adjustment conventions — the three price surfaces are NOT the same scale

The lake carries price in **three different split conventions**. Mixing them across a split
is a 2–4× error. Verified against the live lake 2026-06-08 (SMH's known 2:1 split is the
control; XOP's 1:4 reverse confirms the reverse case).

| Surface | Convention | Use it for | Never |
|---|---|---|---|
| `optionsrr-data` Massive bars | **RAW** (unadjusted — shows splits) | back-adjusted returns/vol/indicators via `load_adjusted_ohlcv`; **split detection** | feeding raw across a split into a time-series feature |
| ORATS `dailies` | **ADJUSTED** (back-adjusted — continuous) | a ready-made continuous daily close | **split detection** (structurally blind); **moneyness vs raw strikes** |
| ORATS `strikes` | **AS-TRADED / RAW** (tracks the raw underlying) | the chain; per-row moneyness against a **raw** underlying | pairing with `dailies` (adjusted) for moneyness |

Proof (2023-05-05, SMH 2:1): Massive 243.61→**124.38** (halves, raw) · `dailies`
120.54→123.09 (**flat**, adjusted) · `strikes` range 95–475→47.5–237.5 (halves, as-traded).

> **MONEYNESS LANDMINE.** Computing strike-relative / moneyness features by joining ORATS
> `dailies` (adjusted) close to `strikes` (raw) gives a **2–4× error across every split**.
> Moneyness MUST pair `strikes` with a **raw** underlying — the Massive RAW bars or the
> strikes' own as-of underlying — **never** adjusted `dailies` and **never** back-adjusted
> bars. Back-adjusted series are for time-series/returns/vol features only.
>
> **SPLIT DETECTION** (`detect_unregistered_splits`, the audit's split-jump scan) MUST run
> on the **raw** Massive bars over **full history** — `dailies` are adjusted and will report
> a clean series across a real split (the bug that briefly de-registered XOP).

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

**Eight** datasets exist (`DATASET ∈ {cores, dailies, hvs, ivrank, monies_forecast,
monies_implied, strikes, summaries}` = `orats_lake.DATASETS`). The legacy REST backfill
materialised all eight for the 22 ETFs and `dailies` only for single names; since the
SMV strikes transcode (LOCK-048 D2), `strikes` exists for the full optionable market —
8,000+ chain-bearing tickers per the coverage manifest. The old "single names carry
`dailies` only" doctrine is falsified.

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

### `iv_surface` — chain-DERIVED constant-maturity IV features (versioned-derived)

**Provenance (LOCK-048 am-001 A3 — binding honesty):** derived per
`(ticker, trade_date)` from the transcoded `strikes` lake by
`optionsr.ingest.orats.iv_surface` (driver `scripts/ingest/derive_iv_surface.py`) —
NOT the vendor's smoothed surface, and never written into the frozen
`cores`/`summaries` dataset names. Same MonthPartition shape
(`historical/{ticker}/iv_surface/yyyy=/mm=/`). Coverage manifest:
`orats/_manifests/iv_surface_universe.parquet`, one row per published
`(ticker, yyyy, mm)` **including its `derivation_version`** — re-derivation
(e.g. re-deriving warm-up-affected months after the 2007–2021 deep window
lands) happens ONLY via an explicit `--derivation-version` bump above the
recorded version; a same-version overwrite with different bytes is a hard
error (R3′), never silent.

| Column | Type | Units / notes |
|---|---|---|
| `trade_date` `ticker` | str / str | |
| `atm_iv_30d` `atm_iv_60d` `atm_iv_90d` | float | **decimal** (≈ 0.11 — deliberately not the cores percent scale); per-expiry ATM IV interpolated at call delta 0.50, then total-variance interpolation to constant maturity between expiries bracketing 30/60/90d (dte ≥ 5; flat fallback within [T−10, T+15]; else NaN) |
| `skew_30d` | float | decimal; 25Δ putIV − 25Δ callIV at the 30d node, sqrt-time-weighted across the bracket. NOT the cores `slope` ratio |
| `term_slope_30_90` | float | `atm_iv_90d − atm_iv_30d` (NaN if either is) |
| `iv_pctile_1y` | float | 0–100 percentile rank of `atm_iv_30d` among the trailing **252 observations** (today included). **Warm-up rule (binding): NaN until ≥ 252 trailing observations exist for the ticker** — spans month boundaries; also covers new listings |
| `n_expiries_used_30d` | int | expiries feeding the 30d node (2 bracket / 1 exact-or-flat / 0 none) |
| `atm_support_30d` | int | min per-expiry count of calls with 0.25 ≤ δ ≤ 0.75 and finite `mid_iv` among the 30d-node expiries |

- **Consumption basis (R9):** EOD-derived → **t+1 entry**. Specs triggered on
  `iv_surface` columns enter at the next session, never same-day.
- **Validation:** golden comparison vs the frozen vendor `cores` ground truth
  (SPY/QQQ overlap) + 25-name internal-consistency diagnostics, with
  pre-declared acceptance criteria (`iv_surface_validation.ACCEPTANCE_THRESHOLDS`;
  fail = stop). Report: `optionsr_logs/build_2026_07_10/iv_surface_validation.json`.
- **Alias note (cemetery/dedup):** `cores.atm_iv_30d ≡ iv_surface.atm_iv_30d`
  (and the 60/90d twins) up to the vendor-smoothing difference — moratoria keyed
  on the cores vocabulary survive the rename. **Shipped (P1.4):** the alias
  registry is the in-code table
  `optionsr.agents.research.column_aliases.COLUMN_ALIASES`, applied by
  `generated_hypothesis.canonical_column_key` inside both
  `occupied_column_keys` and `validate_generated_proposal` (and mirrored into
  the quant prompt's do-not-re-propose list). Exactly the three `atm_iv_*`
  twins are aliased; `skew_30d` and `iv_pctile_1y` are NOT (different
  estimators / percentile baselines). Table changes are LOCK-governed.

### `underlying_features` — bars-DERIVED per-underlying return features (versioned-derived)

**Provenance (LOCK-048 am-002 A1b — binding honesty):** derived per
`(ticker, trade_date)` from the LOCAL Massive bars mirror (substrate 2016-07+;
NOT an ORATS source at all) by `optionsr.ingest.massive_bars.underlying_features`
(operator-run driver `scripts/ingest/derive_underlying_features.py`). Published
into the same MonthPartition store
(`historical/{ticker}/underlying_features/yyyy=/mm=/`) and read via
`orats_lake.load_iv(..., "underlying_features", ...)`. Coverage manifest:
`_manifests/underlying_features_universe.parquet` (bars-lake `_manifests/`
prefix, not `orats/`), one row per published `(ticker, yyyy, mm)` including its
`derivation_version` — a same-version overwrite with different bytes is a hard
error (R3′). Return basis: split- AND dividend-back-adjusted close-to-close,
using the exact adjustment code of the research reader
(`optionsr.data.massive_bars_lake`); every window is trailing-only (data ≤ t).

| Column | Type | ROLE (am-002 Condition 3, binding) | Units / notes |
|---|---|---|---|
| `trade_date` `ticker` | str / str | | |
| `idio_vol_21d` | float | alpha_candidate (Cao & Han ANCHOR family) | daily-return units (not annualized); std (ddof=1) of trailing-21-pair residuals under the date-t OLS of ticker return on SPY over the trailing 252 pairs (`min_periods=126`; residual window `min_periods=15`); NaN on missing-SPY days and when window SPY variance is 0 |
| `correl_spy_252d` | float | programme input + conditioner — **never a standalone alpha trial** | Pearson correlation vs SPY over the trailing 252 paired obs (`min_periods=126`) |
| `ret_21d` | float | alpha_candidate input (ONE family with `dollar_vol_pctile_21d`) | `adj_close(t)/adj_close(t−21 obs) − 1` over the ticker's own observation grid; NaN until 22 obs |
| `dollar_vol_pctile_21d` | float | alpha_candidate input (same single family) | cross-sectional average-rank percentile (0, 100] of the trailing-21-obs mean of RAW close × RAW volume (`min_periods=15`) among the run roster's finite values that day — the DISCLOSED turnover proxy until the A2 security master delivers shares outstanding. **Roster-dependent by construction**: a roster change is a re-derivation (version bump), never a silent overwrite |
| `volume` | float | alpha_candidate | **split-adjusted daily share volume** (ORATS `dailies.volume` parity; DF-3(b) am-004 A5) — the Massive-volume surface the ETF-volume campaign triggers on; finite from the first bar, fractional in the recent era, continuous through splits. `dailies.volume` folds here |
| `hv_5d` `hv_10d` `hv_20d` `hv_60d` | float | alpha_candidate (cc canonical) | **close-to-close realized vol, ORATS `clsHv{N}d` parity** — `sqrt(252) ×` ddof=1 std of `ln(C_t/C_{t-1})` over the trailing N returns (needs N+1 closes), total-return (adjusted) closes. `{20, 60}` added in derivation_version 2 (am-004); `{5, 10}` in derivation_version 3 (the am-004-anticipated extension at the PREREGISTERED windows of `GEN-hv5-overshoot-vrp` / `GEN-rv10spike-dipbuy-cdv-01`, `generated_edges.json`). NaN warm-up (full window required — a short listing publishes NaN, never a spuriously small vol) |
| `hv_{5,10,20,60}d_yz` | float | folds to `hv_{N}d` (alias) | **Yang-Zhang** realized vol: `sqrt(252 × (σ²_o + k·σ²_c + (1−k)·σ²_rs))`, overnight + open-close (ddof=1 var over N) + Rogers-Satchell (mean over N), `k = 0.34/(1.34+(N+1)/(N−1))`. Handles overnight gaps/drift, ~5–7× more efficient than cc (Molnár 2012) |
| `hv_{5,10,20,60}d_gk` | float | folds to `hv_{N}d` (alias) | **Garman-Klass** realized vol: `sqrt(252 × mean_N(0.5·ln(H/L)² − (2 ln2 − 1)·ln(C/O)²))`. Within-day only → finite one row before cc/YZ (needs N bars, no prior close). Range-based cross-check on YZ |

- **Consumption basis (R9):** EOD-derived → **t+1 entry**.
- **Missing-SPY-day rule:** the ticker-vs-SPY pairing skips days without a
  finite SPY return (never interpolates); `idio_vol_21d`/`correl_spy_252d` are
  NaN on those dates, `ret_21d`/`dollar_vol_pctile_21d`/`hv_*` are unaffected
  (the hv family is single-ticker, not SPY-paired).
- **Realized-vol adjustment (am-004):** the hv family reads the SAME single-factor
  split-and-dividend-adjusted OHLC, so within-day terms (GK, RS, open-close) are
  back-adjustment-invariant and cross-day terms (cc, overnight) are corp-action-
  neutral — an ex-date is never a fake gap.
- **Alias note (cemetery/dedup):** `column_aliases` entries (LOCK-048 am-004):
  `hvs.hv_{5,10,20,60}d ≡ underlying_features.hv_{5,10,20,60}d` (same
  total-return realized-vol estimand; `underlying_features` canonical as the
  materialized dataset the loop can extend), and `hv_{N}d_yz`/`hv_{N}d_gk ≡
  hv_{N}d` for every window N (three estimators of ONE estimand → one LOCK-035
  family per window), and `dailies.volume ≡
  underlying_features.volume` (DF-3(b) — the ETF-volume campaign's Massive-volume
  surface). `idio_vol_21d` stays un-aliased (residual, not total-return, vol).
  Roles + warm-up boundaries in `config/data_coverage.yaml`
  `datasets.underlying_features`.
- **Status:** code + pinned spec only; the full-roster derivation runs
  post-merge at derivation_version 2 (am-004; overwrites the partial v1 lake)
  under the LOCK-048 am-003 ceilings (4M S3 requests / 15 GB up, code-enforced
  in the writer and the driver).

### `dailies`, `hvs`, `ivrank`, `monies_forecast`, `monies_implied`

Auxiliary EOD analytics (realised-vol history, IV-rank series, ORATS moneyness
forecast/implied surfaces). Columns confirmed at audit; consumed as needed. `dailies` is
the only ORATS dataset present for non-chain single names.

`monies_forecast` is a forecast **surface** keyed `(trade_date, ticker, tenor_days,
moneyness, iv_forecast)` where `moneyness` is a **0–100 delta grid** (steps of 5, so
**ATM == 50**, NOT a strike ratio ≈ 1.0) and `tenor_days` is the **actual DTE to each
listed expiry** (sparse, varies by date — an exact 20-DTE row is rarely present).

#### Derived columns (read-time enrichment — NOT in the parquet on S3)

`orats_lake.load_iv("…","monies_forecast",…)` attaches two columns at read time via
`_derive_monies_forecast`. They are computed in memory on every read; the on-disk lake is
**unchanged** (no backfill), so the integrity audit (`scripts/audit_research_lake.py`) is
unaffected and they are intentionally **absent from `required_columns`** in
`ingest/orats/schemas.py`.

| column | scale | definition |
|---|---|---|
| `iv_fcst_ratio` | ratio (≈ 0.8–1.5) | `summaries.iv_30d_smv ÷ iv_forecast_ATM20`, per `(trade_date, ticker)`, broadcast to every row of that date |
| `iv_fcst_ratio_pctile_1y` | 0–100 | trailing-252-trading-day percentile rank of `iv_fcst_ratio` (`min_periods=63`); shaped like `cores.iv_pctile_1y` |

where `iv_forecast_ATM20` is the ATM (`moneyness == 50`) `iv_forecast` **linearly
interpolated in DTE to exactly 20 days** (ORATS `orFcst20d` convention). Both inputs are
decimal IV (`summaries`/forecast are decimals; no 100× normalisation), so the ratio is
scale-consistent.

- **Tenor mismatch is deliberate.** The numerator is the 30-day implied; the denominator is
  the ~20-day forecast. The ~10-day stagger is the stretched-vs-expected gauge EDGE-01's
  mechanism relies on, matching ORATS' published `orFcst20d` field.
- **ATM / fallback rule.** Pick `moneyness == 50`; interpolate `iv_forecast` between the two
  listed tenors bracketing 20 DTE; if 20 is outside the listed range, use the nearest listed
  tenor within ±10 DTE; otherwise the day's ratio is `NaN` and a structured
  `orats_lake.iv_fcst_ratio.no_atm` WARN is emitted. A missing/empty `summaries` window logs
  `orats_lake.iv_fcst_ratio.no_implied` and yields `NaN`.
- **Threshold convention.** `iv_fcst_ratio > 1.15` ⇒ implied vol rich vs the realized-vol
  forecast (sell premium); `iv_fcst_ratio < 0.85` ⇒ cheap (buy premium). Source: ORATS
  published signal threshold (see vendor skill / methodology). The empirical distribution on
  `(SPY, QQQ, IWM, DIA)` over 2023-01 → 2025-06 puts the median at ≈ 1.0 with p95 ≈ 1.11–1.22
  by ticker (max ≈ 1.23 in 2023-01→2024-06). Thresholds outside this band produce `n=0` and
  break the advancement gate — EDGE-01's seed `trigger_threshold` is `1.15` accordingly
  (PR-EDGE-01-threshold-tune).

---

## ⚠ IV-scale foot-gun (audited)

`cores` IV is **percent**; `summaries` and `strikes` IV are **decimals**. Mixing them is a
100× error. `orats_lake.load_iv(..., normalize_iv=True)` (default) divides the `cores`
percent IV columns (`atm_iv_30d/60d/90d`) by 100 so every IV in the system is decimal.
`iv_pctile_1y` (a percentile) and `skew_30d` (a ratio) are left untouched.

---

## Options-research universe — predicate-derived (LOCK-048 D2, ratified 2026-07-10)

The chain universe is **predicate-derived**: a ticker is chain-bearing iff it has ≥1
transcoded `strikes` partition per the transcoder coverage manifest
(`orats/_manifests/strikes_universe.parquet`) — 8,000+ tickers and growing as the deep
transcode lands. `chain_bearing_tickers()` is the sole membership source;
`load_iv("strikes", …)` / `load_chain(…)` raise `NonChainTickerError` for any ticker
absent from the manifest, and `StrikesUniverseManifestError` if the manifest itself is
unreadable (fail-LOUD — no roster fallback, RESEARCH_COMPLETE P0.4). Research-universe
membership additionally applies the `liquid_priced` predicate (Charter §6.1).
SPX/SPXW are absent EOD — express SPX theses via SPY.

**As-of policy (P1.4, documented):** the predicate itself is a single-date as-of
evaluator, but operationally the liquid_chain universe is resolved **once per cycle
as-of the discovery-window end** and cached
(`optionsr.data.universe.resolve_liquid_chain_universe`;
`optionsr_logs/research/liquid_universe.json`, keyed by `(as_of, w, max_candidates)`),
then applied retroactively across the discovery window and forward into OOS.
Per-date honesty downstream comes only from absent lake partitions being absent.
This carries a **residual liquidity-momentum bias** (standing A1 known-debt flag,
MASTER_PLAN §14.2 K49): names that grew liquid/priced by discovery end are
conditioned on having risen, mid-window delistings are excluded, and only the
top-1500 chain-bearing candidates by manifest `n_rows` are liquidity-evaluated —
optimistic for long-side momentum edges. See also `config/data_coverage.yaml`
`universe:` block.

The 22 ETFs below are the **legacy REST-built partition set** (`orats_lake.CHAIN_UNIVERSE`,
retained ONLY as the transcoder's write-protection list — NOT a universe):

```
SPY QQQ IWM DIA
XLB XLC* XLE XLF XLI XLK XLP XLRE XLU XLV XLY
SMH GDX XBI KRE ITB IYR XOP
```

`*` `XLC` has a shorter chain history (~2018+); the integrity audit emits the per-ticker
first/last chain date.

---

## Split surface (back-adjustment) — `config/corporate_actions.yaml`

The whole adjustment surface for the legacy 22-ETF partition set is **7 events** in 10y, verified
against the **raw** lake surfaces (Massive bars / ORATS strikes) 2026-06-03 / 2026-06-08:

| Ticker | Ex-date | Ratio | Kind |
|---|---|---|---|
| SMH | 2023-05-05 | 2.0 | 2:1 forward |
| XLB XLE XLK XLU XLY | 2025-12-05 | 2.0 | 2:1 forward |
| XOP | 2020-03-30 | 0.25 | 1:4 reverse |

> **XOP correction (2026-06-08):** an earlier pass *removed* XOP after checking ORATS
> `dailies` (flat 27.99 → 27.89) and calling it "phantom." That check was **structurally
> invalid** — ORATS `dailies` are split-**adjusted** and can never show a split (SMH's
> known 2:1 also reads flat in dailies). The **raw** Massive bars show XOP **8.03 → 32.01
> (4×)** — a real reverse split. XOP is re-instated; split checks must use a raw source.

Single-name splits (AAPL/TSLA/NVDA) are **moot for options work** — those names have no
chains. Equity bars are back-adjusted at read by `load_adjusted_ohlcv`, whose
`detect_unregistered_splits` guard fails loudly on any split-band jump not in the table.

---

## Free-source mirrors — `mirrors/` prefix (LOCK-048 am-002 A2)

Operator-run ingestion (`scripts/ingest/mirror_free_sources.py`) mirrors six free
public source families into the research bucket; the research loop consumes ONLY
the mirrored parquet (R8) through the rail reader
`optionsr.ingest.mirrors.rail.MirrorReader` (local cache `data/cache/mirrors/`).

Layout (writer: `optionsr.ingest.mirrors.lake`):

```
mirrors/{source}/yyyy=YYYY/mm=MM/{source}_{YYYY-MM}.parquet          # month kind
mirrors/{source}/snapshot_date=YYYY-MM-DD/{source}_{DATE}.parquet   # snapshot kind
mirrors/_manifests/{source}_coverage.parquet                        # coverage + versions
```

Month-kind partitions key on the **published_at UTC month** so closed months freeze
(R3 byte-stability); re-mirroring a partition with different bytes requires an explicit
`--mirror-version` bump above the coverage manifest's recorded version (R3′), never a
silent overwrite — the coverage manifest is saved after every changed partition, and an
S3 partition found WITHOUT a coverage record is HEAD/ETag-verified before any write.
Every partition carries a provenance `.manifest.json` (source URLs, fetch instant,
sha256, row-key hash). Mirror runs are budget-capped in code at the LOCK-048 am-002
condition-2 pin — 100k S3 requests / 10 GB up
(`optionsr.ingest.mirrors.lake.mirrors_budget`; overrun HALTs, rail R4).

**Namespace note (LOCK-049 D3).** `R3` / `R3′` / `R4` in this document, throughout
`optionsr_logs/decisions/LOCK-048*` and everywhere under `src/optionsr/ingest/` are the
**lake write rails** — write them `RAIL-R3` / `RAIL-R3′` / `RAIL-R4` in new text. The
identically-spelled **methodology controls** `MC-R3` (binding PBO/CPCV) and `MC-R4` (LLM
look-ahead), and the per-audit recommendation ids (`F5DF-R4`, `F5LA-R1`, …), are
unrelated items. Full resolution map: **LOCK-049 D3**.

> **⚠ THE R9′ PUBLICATION-TIME RAIL (binding, reader-enforced).** Every mirrored row
> carries `(event_date, published_at)`: the economic date of the datum and the UTC
> instant it became publicly knowable. Features may join mirror rows **only** where
> `published_at ≤ t`. This is enforced IN CODE by the common loader
> (`optionsr.ingest.mirrors.rail`: `pit_filter` / `pit_join` / `MirrorReader`) — a row
> published after *t* cannot enter a feature frame at *t*; frames lacking the rail
> columns, naive timestamps, and null `published_at` are hard errors. A plain-date
> `as_of` is pinned to 23:59:59 US/Eastern of that date. There is no unfiltered load.

| Dataset | Kind | event_date | published_at | Key columns |
|---|---|---|---|---|
| `sec_8k` | month | CONFORMED PERIOD OF REPORT (the earnings announcement date for Item 2.02) | `<ACCEPTANCE-DATETIME>` ET→UTC; fallback = filing date 23:59:59 ET | `cik`, `accession`, `items`, **`is_item_2_02`** (the realized earnings-event flag, Aug 2004→present, survivorship-free), `filing_date` |
| `sec_master` | **snapshot** | = `snapshot_date` | mirror-run fetch instant | `cik`, `ticker`, `sic`, `sic_description`, `shares_outstanding` (dei fact, itself PIT-selected on `filed ≤ snapshot_date`), `shares_asof`, `shares_filed` |
| `fred` | month | observation date | ALFRED vintage (`realtime_start`) 23:59:59 ET→UTC; every vintage kept | `series_id`, `value`, `realtime_start` |
| `cboe_index` | month | index trade date | event date 23:59:59 ET→UTC (same-evening publication pin) | `index_symbol` ∈ {VIX, VIX3M, VVIX, SKEW}, OHLC |
| `finra_regsho` | month | trade date | event date 23:59:59 ET→UTC (published same evening) | `ticker`, `short_volume`, `short_exempt_volume`, `total_volume`, `market` |
| `finra_short_interest` | month | settlement date | FINRA **dissemination date** (REQUIRED operator input; ~T+2wks) 23:59:59 ET→UTC | `ticker`, `short_interest_shares`, `avg_daily_volume`, `days_to_cover` |
| `finra_ats` | month | week start date | FINRA publication date (REQUIRED; 2/4-week tier delay) 23:59:59 ET→UTC | `ticker`, `total_weekly_shares`, `total_weekly_trades`, `tier` — **issue-level aggregates only**: feed the `weeklySummary` dataset; the per-venue ATS/MPID breakdown is deliberately out of scope for the pinned schema (its grain collides on the PK and would need a further amendment) |
| `form4` | month | insider transaction date | filing `<ACCEPTANCE-DATETIME>` ET→UTC (up to T+2bd after the trade) | `issuer_cik`, `issuer_ticker`, `reporting_owner_cik`, `txn_seq` (transaction ordinal within the filing), `transaction_code`, `acquired_disposed`, `shares`, `price_per_share`, `is_derivative` — joint filings emit **one row per (reporting owner, transaction)** (PK `(accession, reporting_owner_cik, txn_seq)`); issuer-level share sums must dedupe on `(accession, txn_seq)` first |
| `form13f` | month | quarter end (period of report) | filing `<ACCEPTANCE-DATETIME>` ET→UTC (up to 45d after quarter end) | `manager_cik`, `cusip`, `value_usd` (thousands→dollars cutover keyed to the **acceptance instant ≥ 2023-01-03 ET**, never `periodOfReport` — Q4-2022-period reports and post-cutover amendments are already dollars), `shares`, `share_type`, `put_call` (`""`/`Put`/`Call` — options list under the underlying's CUSIP, so this is the only column separating stock from calls/puts; never aggregate across it) |

- **Security-master point-in-time rule:** each mirror run appends one dated snapshot;
  readers use `MirrorReader.load_security_master(as_of)` = latest
  `snapshot_date ≤ t`, with the row-level rail still applied on top. Never join the
  latest snapshot retroactively. `load_security_master` can return an **empty** frame
  (when the only date-eligible snapshot was itself published after `as_of`); consumers
  must treat empty as **"no data knowable at t"**, never as "no listings" — it is a
  conservative rail cut, not a statement about the universe.
- **Consumption basis:** as with the rest of the lake, EOD-published data enters
  features at t+1 (R9); the rail makes that mechanical rather than doctrinal.
- Column sets are pinned in `optionsr.ingest.mirrors.schemas.MIRROR_SOURCES`; additions
  or role changes require a LOCK amendment (LOCK-048 am-002 condition 4).
- **R8 isolation:** the fetch code exists ONLY in the operator script;
  `optionsr.ingest.mirrors` imports no network-capable module (CI-enforced by
  `tests/ingest/mirrors/test_r8_isolation.py`).

---

*Access: IAM user `MacOptionsRR` / boto3 `optionsrr` profile (Devs-Infra lane). Static keys
are ROTATE-AFTER-USE and never committed (enforced by `.github/workflows/secret_scan.yml`).*
