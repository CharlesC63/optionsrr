# BUCKET STUDY — s3://optionsrr-703-research-569016464204 (2026-07-10 ~14:00 EDT)

Operator order: *"please study the optionsrr-703-research-569016464204 bucket"*
(+ *"dont pull anything from Massive websites S3 for research right now"* —
bars_deep was stopped at 13:42:34 before this study; resume-safe).
Method: 5 parallel surveyors, delimiter-listing + targeted sampling (no blind
recursive lists). Region us-east-1. **6 top-level prefixes, zero loose objects.**

## 1. `massive/` — vendor flat-file mirror (operator-built 2026-07-04/05)

| Family | Coverage | Files | Size |
|---|---|---|---|
| `us_stocks_sip/day_aggs_v1` | **2016-07-05 → 2026-07-02, GAP-FREE** (counts match NYSE calendar exactly, incl. 2025-01-09 closure) | 2,513 | 478 MB |
| `us_stocks_sip/minute_aggs_v1` | same range, same counts | 2,513 | 45.5 GB |
| `us_indices/day_aggs_v1` | 2023-02-14 → 2026-07-03 | 884 | 321 MB |
| `us_indices/minute_aggs_v1` | 2023-02-14 → 2026-07-03 | 884 | 116.6 GB |

No options/trades/quotes families. Pre-2016-07-05 stock days were 403 at the
vendor (entitlement floor — recorded in the ingest manifest as 126 skipped_403
for 2016-01-04→2016-07-01). **Consequence: the 2016H2→2021 deep-bars work can
run ENTIRELY from this bucket** — no files.massive.com contact — once the
driver's source is repointed from the vendor endpoint to this mirror (unit R-5,
small config/code change; `make_source_s3_client(endpoint=…)` already exists).

## 2. `massive-stocks/` — derived by-ticker bars lake (built TODAY)

- `by-ticker/`: **24,387 tickers**, `{TICKER}/{YYYY}.parquet`, ~97k objects ≈ 1.5 GB.
- Complete + done-marked: **2016, 2017, 2018, 2019, 2022, 2023, 2024, 2025**.
  2026 fully written (through today) but unmarked.
- **2020 partial** — alphabetical frontier stopped at ticker "FE" when the
  operator stop landed (13:42:33). **2021 entirely missing** (pass never
  started). Missing markers: 2020, 2021, 2026.
- Resume plan (after R-5 repoint): 2020 from FENC→Z, all of 2021, stamp the
  three markers. Zero rework — year done-markers held through both kills today.
- `corpactions/`: dividends.parquet 148.2 MB + splits.parquet 2.2 MB (2026-07-06).
- `_ingest_state/`: the 8 year markers above.

## 3. `orats/` — ORATS SMV mirror + transcode manifests

- `smv_strikes/`: **2007-01-03 → 2026-06-24, 4,903 day zips, 20 contiguous
  years, ~181.5 GB** — byte-total matches the M1.0 reference exactly (ingest
  manifest `ingest_703_orats_2026-07-06.json`, objects_match=true). Source was
  operator-local bulk (`~/Desktop/ORATS_Historical_Bulk` sync), not vendor pulls.
- Truncated-day inventory sharpened: exactly **80 files < 20 MB in 2022–2026**
  (2022:13, 2024:18, 2025:25, 2026:24; three are sub-1KB: 20220806=210 B,
  20241208=388 B, 20241215=388 B). These are the known re-mirror repair items;
  they heal on transcode resume once replaced. Pre-2022 small files are natural
  (2007 days run 7–10 MB).
- Mirror currency: latest day is **2026-06-24** — the strikes lake can never be
  fresher than the mirror; a periodic mirror top-up is the operator-side cadence.
- `orats/_manifests/`: `strikes_transcode/` 140 monthly JSONs (2007-01→2026-07,
  written today by O-2/O-3) + `strikes_universe.parquet` (812 KB, 13:43 today).
  No cores/iv_surface manifests yet (iv_surface is GATE 3).

## 4. `historical/` — the research lake (by-ticker, LOCK-048 shape)

- **8,008 tickers, strikes/ ONLY** — verified on headline names + a 46-ticker
  random sample; zero non-strikes datasets anywhere (cores/summaries confirmed
  absent bucket-wide, consistent with the GATE 3 findings).
- Partitions: **2022-01 → 2026-06** (bounded by the mirror's 2026-06-24 edge).
  No 2007+ partitions yet — O-3 is running but every pre-~2011 day so far fails
  the 37-col vintage header (O-3b fix pending); deep partitions will appear
  from whichever year the modern header starts.
- Scale reference: AAPL = 108 objects / 83 MiB (54 months × parquet+manifest).
  Ticker naming: OPRA-root style (BRK_B, SPXW as own partitions).

## 5. `_manifests/` (top-level) — ingest provenance

Three run manifests with per-object sha256 (indices 2026-07-05, stocks
2026-07-04, orats 2026-07-06 with reference-match) + `massive-stocks.sha256`
(66,107 hashed parquets, 10:07 today). Ingest provenance is in good shape.

## 6. `research_mirror/` — loop artifact mirror

`Charless-MacBook-Pro-2.local/`: 160 objects (2.2 MB), synced 12:40:46–58
today — the post-cycle `_mirror_after_cycle` push: all 91 decision files incl.
LOCK-048 + manifest, activity ledgers 2026-06-08→07-10, prereg, cemetery +
trial-manifest snapshots with `.latest` pointers, audits. The research loop's
durable artifacts ARE mirrored off-box.

## Verdicts

1. **The operator's statement holds:** Massive stocks (2016H2→now, day+minute),
   Massive indices (2023-02→now, day+minute), and ORATS strikes (2007→2026-06)
   are all on the bucket, gap-free in range, with provenance manifests.
2. **Nothing on the research path needs any vendor endpoint** once R-5 lands:
   deep bars read `massive/us_stocks_sip/` on this bucket; strikes transcodes
   already read `orats/smv_strikes/`; iv_surface (GATE 3) derives from the
   strikes lake locally.
3. Gaps to know about: stocks pre-2016-07-05 (vendor floor — unobtainable
   without vendor contact), indices pre-2023-02-14, strikes mirror edge
   2026-06-24, the 80 truncated strike days, bars 2020(FENC→Z)+2021 (resume
   after R-5), deep strikes pending O-3b vintage-header fix.
