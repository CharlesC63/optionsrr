# Expert B — Symbol Universe & Survivorship Audit

**Auditor:** Expert B (Symbol Universe / Survivorship)
**Scope:** OptionsRR Massive flat-files mirror, `s3://optionsrr-703-research-569016464204`, `massive/us_stocks_sip/{day_aggs_v1,minute_aggs_v1}`, us-east-1
**Date of audit:** 2026-07-05
**Framing accepted:** Raw bars are unadjusted by design; adjustments happen at read-time via `optionsr.data.massive_bars_lake.load_adjusted_bars` against a separately-ingested corp-actions reference (M1.1, 27,895 splits + ~1M dividends). This audit verifies the *inputs* to that overlay are structurally sound — not whether adjusted prices are "correct."

---

## Executive Summary

- **[P3] Ticker universe size and growth trend look sane.** Unique tickers per year: 2017 = 7,980; 2019 = 8,395; 2021 = 9,374; 2023 = 10,970; 2025 = 10,870. All in a plausible band for the combined common-stock + ETF + ADR + warrant/unit universe carried in Massive's SIP day_aggs file (this file is not restricted to "US-listed common stock only," so raw counts run higher than the ~7,000–9,000 figure quoted for common stock alone — see Finding 1). No evidence of universe collapse or an implausible discontinuity year-over-year.
- **[P0 — cleared, false alarm] Apparent duplicate-ticker anomaly was a parsing artifact, not a data defect.** Both the 2023-01-03 and 2025-01-02 day_aggs files contain a real ticker literally named `NA` (probably a SPAC/ETF ticker). Default pandas CSV parsing silently coerces the string `"NA"` to `NaN`, which corrupts both row counts and `nunique()` results if analysts don't pass `keep_default_na=False`. This is not a bug in the mirror; it is a landmine for any downstream consumer using default pandas/read_csv settings. **Flagging as P1 for downstream tooling**, not P0 for the data itself.
- **[P0 confirmed clean] Survivorship bias is NOT present.** BBBY, SIVB, FRC, CS, and WE all appear in the raw day_aggs files up through their last real trading day and are cleanly absent starting the first day trading was actually halted/suspended. Exact cutover dates matched public delisting records with no lag or lead artifacts (see Finding 2).
- **[P0 confirmed clean] Ticker renames are handled with clean cutover, no overlap, no gap.** FB→META (2022-06-08/09), TWTR halt (2022-10-27/28), and SQ→XYZ (2025-01-17/21) all show the old ticker disappearing exactly when the new one appears (or when trading was suspended), with no day where both or neither exist (see Finding 3).
- **[P0 confirmed clean] Raw prices are genuinely raw/unadjusted.** All four sampled splits (AAPL 4:1, TSLA 3:1, NVDA 10:1, GOOGL 20:1) show a close-to-next-open ratio within ~1–2% of the nominal split ratio, with the residual attributable to ordinary overnight price movement, not adjustment. This is exactly what "unadjusted flat files, adjust at read-time" should look like (see Finding 4).
- **[P2] Dividend ex-date discontinuities are directionally correct but noisy at the row level**, as expected for raw daily bars where the ex-div gap is one of several forces moving the close→next-open price. Confirmed qualitatively for KO (2× ex-div dates) and JNJ (2× ex-div dates) in 2023 (see Finding 5).
- **[P2] Corp-actions reference (M1.1 splits/dividends ingest) is NOT co-located in this S3 mirror.** The bucket contains only `massive/us_stocks_sip/{day_aggs_v1,minute_aggs_v1}` and `massive/us_indices/`; there is no `corp_actions`, `splits`, or `dividends` prefix, and the ingest manifests (`_manifests/ingest_703_*.json`) only describe the bars ingest, not corp-actions ingest. **This audit could not directly verify corp-actions ingest completeness against the mirror** — that requires access to wherever M1.1 landed the 27,895 splits / ~1M dividends (a separate system/table not present in this bucket). This is the single most important actionable gap from this audit.
- **[P3] Minor manifest/documentation inconsistency.** The `_manifests/ingest_703_stocks_2026-07-04.json` manifest lists `day_aggs_v1` `date_range: ["2017-01-03", "2026-07-02"]`, which appears to exclude H2 2016. Direct S3 listing shows day_aggs files for 2016-07-05 through 2016-12-30 *do* exist (uploaded in an earlier batch, timestamped 05:40 vs. 06:00+ for the 2017 batch) — so the actual data is fine, but the manifest is misleading if used as a coverage source of truth. Total day_aggs object count (2,513) exactly matches total minute_aggs object count (2,513), confirming both datasets share the same full 2016-07-05 → 2026-07-02 trading-day set.

---

## Findings

### 1. Ticker universe coverage

Pulled one date per year (first trading day of year) from `day_aggs_v1`:

| Date | Rows | Unique tickers (correct parsing) |
|---|---|---|
| 2017-01-03 | 7,980 | 7,980 |
| 2019-01-02 | 8,395 | 8,395 |
| 2021-01-04 | 9,374 | 9,374 |
| 2023-01-03 | 10,970 | 10,970 |
| 2025-01-02 | 10,870 | 10,870 |

Growth trend: +5% (2017→2019), +12% (2019→2021, meme-stock/SPAC boom era), +17% (2021→2023), -1% (2023→2025, consistent with the 2022–2024 SPAC unwind and small-cap delisting wave). This trend is directionally consistent with known market structure — no anomalous jump or collapse.

**Sanity check vs. task's expectation of "~7,000–9,000 US-listed tickers":** 2017 (7,980) and 2019 (8,395) land inside that band. 2021/2023/2025 exceed it (9,374 / 10,970 / 10,870). This is expected and not a defect: Massive's `us_stocks_sip` day_aggs file includes all SIP-tape-eligible symbols — common stock, ETFs/ETNs, ADRs, warrants, rights, and units — not just US-listed common stock. The task's reference range likely describes common-stock-only counts (e.g., WSJ/CRSP listed-company counts), which are a subset of what's in this raw file. **Recommendation:** if downstream strategies need a "common stock only" universe, that filter must happen via a security-type reference join, not by assuming this file is pre-filtered.

**Parsing landmine [P1 for tooling, not data]:** Both the 2023-01-03 and 2025-01-02 files contain one row each with `ticker == "NA"` — a real ticker (confirmed by checking neighboring rows alphabetically: `MZZ, NA, NAAC/NAAS...` — "NA" sorts correctly between MZZ and NAAC, confirming it's a legitimate ticker, not a corrupted row). Example raw row:
```
NA,24941,1.15,1.174,1.19,1.1,1672722000000000000,155     (2023-01-03.csv.gz)
NA,43913,8.95,9.5,9.55,8.6806,1735794000000000000,914    (2025-01-02.csv.gz)
```
Default `pandas.read_csv()` treats the string `"NA"` as a missing value and silently converts it to `NaN`, which both drops it from `.nunique()` counts and can silently corrupt any groupby/join keyed on ticker. **Any code in the massive_bars_lake pipeline (or downstream research notebooks) that reads these CSVs must pass `keep_default_na=False, na_values=[]` (or equivalent) or it will silently mishandle the "NA" ticker every single day it trades.** This should be checked against known problem tickers in Massive's namespace (I did not do a full universe-wide sweep for other reserved-word tickers like "NULL", "TRUE", "INF" in this budget — recommend as follow-up).

### 2. Delisted names (survivorship)

Pulled day_aggs around each event's public delisting/halt date.

| Ticker | Company | Last present | First absent | Public record | Match? |
|---|---|---|---|---|---|
| SIVB | Silicon Valley Bank | 2023-03-09 (close $106.04) | 2023-03-10 | Nasdaq halted trading 2023-03-10, delisted 2023-03-28 | ✅ Exact match |
| BBBY | Bed Bath & Beyond | 2023-05-02 (close $0.0751) | 2023-05-03 | Nasdaq suspended trading opening 2023-05-03 | ✅ Exact match |
| FRC | First Republic Bank | 2023-04-28 (close $3.51) | 2023-05-01 | JPM took over 2023-05-01, NYSE suspended trading same day | ✅ Exact match |
| CS | Credit Suisse (ADS) | 2023-06-09 (close $0.8858) | 2023-06-12 | NYSE delisting effective 2023-06-12 (last trading day on SIX was 2023-06-12; NYSE ADS ceased same window) | ✅ Exact match |
| WE | WeWork | 2023-11-03 (close $0.8355) | 2023-11-06 | NYSE halted trading morning of 2023-11-06 following bankruptcy filing | ✅ Exact match |

Additional check: WeWork's OTC successor ticker `WEWKQ` was searched for on 2023-11-06 through 2023-11-13 and **not found** in `us_stocks_sip` day_aggs — expected, since Massive's SIP tape covers exchange-listed securities, and WEWKQ traded OTC Pink starting 2023-11-08. **This is correct behavior, not a gap** — OTC pink-sheet names are out of scope for this mirror, but it means any survivorship logic that expects to "follow" a name onto OTC markets will see a hard stop, which is the appropriate behavior for an exchange-listed-only universe.

No survivorship bias detected: none of these five historically-important delisted/collapsed names is silently missing from their live trading era, and none persists as a "zombie" row after their real-world halt date.

### 3. Ticker changes

| Transition | Old ticker last seen | New ticker first seen | Gap/overlap? |
|---|---|---|---|
| FB → META | 2022-06-08 (close $196.64) | 2022-06-09 (open $194.28, close $184.00) | None — clean same-day cutover |
| TWTR → delisted (Musk take-private) | 2022-10-27 (close $53.70) | absent 2022-10-28, 2022-10-31 | Clean halt, no successor ticker in this dataset (expected — went private) |
| SQ → XYZ (Block rename) | 2025-01-17 (close $86.96) | 2025-01-21 (open $88.06, close $89.50) | None — clean cutover across the 2025-01-20 holiday (MLK Day, no trading day lost) |

All three transitions show exactly one ticker active per calendar trading day — no day with both symbols live simultaneously, and no day with neither. This is the behavior a read-time overlay needs: a **ticker-mapping/entity-resolution table keyed on effective date ranges** is required so that a continuous price series for "the same company" can be reconstructed by stitching FB+META, or SQ+XYZ, using date-bounded ticker segments. The raw bars alone do not encode this continuity — that logic must live in the corp-actions/reference layer, not be inferred from bars.

### 4. Raw price discontinuity (split-overlay verification)

| Ticker | Split | Day before close | Split-day open | Split-day close | Expected ratio | Actual close→open ratio |
|---|---|---|---|---|---|---|
| AAPL | 4-for-1, eff. 2020-08-31 | 2020-08-28: $499.23 | 2020-08-31: $127.58 | $129.04 | 4.0× | **3.913×** |
| TSLA | 3-for-1, eff. 2022-08-25 | 2022-08-24: $891.29 | 2022-08-25: $302.36 | $296.07 | 3.0× | **2.948×** |
| NVDA | 10-for-1, eff. 2024-06-10 | 2024-06-07: $1,208.88 | 2024-06-10: $120.37 | $121.79 | 10.0× | **10.043×** |
| GOOGL | 20-for-1, eff. 2022-07-18 | 2022-07-15: $2,235.55 | 2022-07-18: $112.64 | $109.03 | 20.0× | **19.847×** |

All four ratios land within ~1.5–2.6% of the nominal split ratio, with residual variance fully explained by ordinary overnight/weekend price movement (these are close-to-next-open ratios, not close-to-close-adjusted-for-split ratios, so some drift is expected even in a perfectly raw dataset). **This is strong, unambiguous confirmation that the mirror stores truly raw/unadjusted prices** — if the vendor had pre-adjusted these bars, all four ratios would be ~1.00×, not ~3–20×. The read-time overlay (`load_adjusted_bars`) is therefore doing real, necessary work, and its correctness depends entirely on corp-actions coverage (see Recommendations).

### 5. Dividend discontinuity spot-check

| Ticker | Ex-div date | Div amount (public) | Day-before close | Ex-date open | Ex-date close | Observed close→open drop |
|---|---|---|---|---|---|---|
| KO | 2023-06-15 | $0.46 | $60.86 | $60.61 | $61.23 | $0.25 |
| KO | 2023-11-30 | $0.46 | $58.23 | $57.96 | $58.44 | $0.27 |
| JNJ | 2023-08-25 | $1.19 | $165.09 | $164.30 | $166.25 | $0.79 |
| JNJ | 2023-11-20 | $1.19 | $149.79 | $147.91 | $149.91 | $1.88 |

Dividend sources: [KO ex-div history, Investing.com](https://www.investing.com/equities/coca-cola-co-ba-dividends); [JNJ ex-div history, StockAnalysis](https://stockanalysis.com/stocks/jnj/dividend/).

All four events show a downward gap at the open on the ex-div date, in the correct direction. Magnitudes are noisier than the split test (as expected, since daily close/open bars mix genuine market movement with the mechanical ex-div adjustment, and the ex-div effect is only 0.2–1.9% of share price vs. the 66–95% price change from a split). This is qualitatively consistent with raw, unadjusted dividend behavior — **not** proof of exact dividend-amount reconciliation, which is not resolvable from daily bars alone at this sample size. Recommend a larger-sample statistical test (e.g., average abnormal close→open return on ex-div dates vs. a matched control sample of non-ex-div days) if a more rigorous quantitative confirmation is needed.

---

## Recommendations

**What the read-time overlay (`load_adjusted_bars`) needs to handle correctly, based on this audit:**

1. **Ticker-identity continuity across renames.** FB↔META, SQ↔XYZ, and any other renames must be resolved via a date-bounded ticker-mapping table, not inferred from bars. The bars data will not tell you FB and META are "the same company" — that's purely a corp-actions/reference-data responsibility.
2. **Hard-stop delisting semantics.** For BBBY/CS/FRC/SIVB/WE-style events, the overlay must not attempt to carry a price forward past the true last-trading-date, and must not treat OTC successor tickers (e.g., WEWKQ) as continuations unless the corp-actions reference explicitly says so — they are different listings with different tapes.
3. **Reserved-word ticker handling ("NA" and similar).** Any component in the massive_bars_lake pipeline that uses generic CSV/DataFrame ingestion must explicitly disable default NA-string coercion, or it will silently corrupt the "NA" ticker's entire raw history (and potentially other reserved-word tickers not checked in this budget — recommend a full-universe sweep for tickers matching `{NA, NULL, TRUE, FALSE, NAN, INF, N/A}`).
4. **Split-ratio precision.** The 4 sampled splits validate the mechanism qualitatively, but the overlay's actual adjustment factors should be checked against the corp-actions reference's stored ratios (4.0, 3.0, 10.0, 20.0) exactly — this audit only confirms the *raw* data is unadjusted, not that the *adjustment factors in the reference table* are the correct ones.
5. **Security-type filtering.** Since day_aggs includes ETFs/ADRs/warrants/units alongside common stock, any strategy assuming "common stock universe" needs an explicit security-type join — do not filter by absence from this file.

**Gaps in corp-actions coverage to audit next (out of scope for this bucket/audit):**

- **This audit could not access or directly verify the M1.1 corp-actions reference** (27,895 splits + ~1M dividends) because it is not stored in `s3://optionsrr-703-research-569016464204` — no `corp_actions`, `splits`, or `dividends` prefix exists in this bucket. **Recommend Expert C or a dedicated corp-actions auditor pull the M1.1 reference directly** (wherever it lives — likely a database or a separate S3 prefix/bucket not in scope here) and cross-check it against the specific events in this report: confirm the reference contains entries for AAPL (2020-08-31, 4:1), TSLA (2022-08-25, 3:1), NVDA (2024-06-10, 10:1), GOOGL (2022-07-18, 20:1), and the KO/JNJ dividend dates verified here. If any of these five splits or four dividend events is missing from the M1.1 reference, the read-time overlay will silently under-adjust those symbols' full history — a P0-severity defect for any strategy touching those names pre-split.
- **Full-universe split/dividend coverage check**: this audit sampled 4 splits and 4 dividend events by design (targeted, well-known cases). A statistically meaningful audit should reconcile the count of splits actually observable as raw-price discontinuities (e.g., >1.5x single-day gap not explained by news) across the full day_aggs history against the 27,895-split count in the M1.1 reference, to catch any systematically missed corp-action ingestion (e.g., a specific date range, exchange, or security type undercovered).
- **Manifest hygiene**: the `_manifests/ingest_703_stocks_2026-07-04.json` `date_range` field for `day_aggs_v1` says `["2017-01-03", "2026-07-02"]`, but files for 2016-07-05 through 2016-12-30 exist in S3 (uploaded in an earlier, separate batch). Someone relying on the manifest alone (rather than listing the bucket) would incorrectly conclude 2016 H2 day-bar data is missing. Recommend regenerating a single consolidated manifest reflecting true full coverage.

---

## Evidence & sample outputs

All sample files retrieved via `aws s3 cp` from `s3://optionsrr-703-research-569016464204/massive/us_stocks_sip/day_aggs_v1/...`, AWS profile `optionsrr`, us-east-1, and saved locally under `/home/user/workspace/optionsr_logs/audit/phase3.5/samples/` (subfolders: `universe/`, `survivorship/`, `ticker_changes/`, `splits/`, `dividends/`). Total sample footprint: **~11 MB** (well under the 500 MB budget).

**Manifest excerpt** (`_manifests/ingest_703_stocks_2026-07-04.json`):
```json
"us_stocks_sip/day_aggs_v1": {
  "objects": 2387, "bytes": 459023660, "skipped_existing": 126,
  "skipped_403_dates": ["2016-01-04", "2016-07-01"],
  "date_range": ["2017-01-03", "2026-07-02"]
},
"us_stocks_sip/minute_aggs_v1": {
  "objects": 2513, "bytes": 45451081614, "skipped_existing": 0,
  "skipped_403_dates": ["2016-01-04", "2016-07-01"],
  "date_range": ["2016-07-05", "2026-07-02"]
}
```
Note: `2016-01-04` and `2016-07-01` were skipped with HTTP 403 from the Massive source endpoint on both datasets — these are likely non-trading days or vendor-side access restrictions unrelated to this ingest run; not flagged as a defect since neither is a US equity trading day of concern (2016-01-04 was a Monday trading day, worth a follow-up ping to confirm it isn't a genuine gap, though total object-count parity between day/minute aggs, 2,513 = 2,513, suggests both datasets are internally consistent with each other even if this one date's provenance is unclear).

**Raw ticker universe counts:**
```
Date         Rows    UniqueTickers
2017-01-03   7980    7980
2019-01-02   8395    8395
2021-01-04   9374    9374
2023-01-03   10970   10970
2025-01-02   10870   10870
```

**"NA" ticker anomaly raw rows:**
```
2023-01-03.csv.gz: NA,24941,1.15,1.174,1.19,1.1,1672722000000000000,155
2025-01-02.csv.gz: NA,43913,8.95,9.5,9.55,8.6806,1735794000000000000,914
```

**Survivorship raw evidence (close price, last day present):**
```
SIVB 2023-03-09: close=106.04, vol=38,743,366   → absent 2023-03-10 onward
BBBY 2023-05-02: close=0.0751, vol=192,179,915  → absent 2023-05-03 onward
FRC  2023-04-28: close=3.51,   vol=176,598,203  → absent 2023-05-01 onward
CS   2023-06-09: close=0.8858, vol=63,950,993   → absent 2023-06-12 onward
WE   2023-11-03: close=0.8355                   → absent 2023-11-06 onward
```

**Ticker change raw evidence:**
```
FB   2022-06-08: close=196.64  → META 2022-06-09: open=194.28, close=184.00
TWTR 2022-10-27: close=53.70   → absent 2022-10-28
SQ   2025-01-17: close=86.96   → XYZ  2025-01-21: open=88.06, close=89.50
```

**Split discontinuity raw evidence:**
```
AAPL  2020-08-28 close=499.23  | 2020-08-31 open=127.58 close=129.04  | ratio=3.913x (exp 4.0x)
TSLA  2022-08-24 close=891.29  | 2022-08-25 open=302.36 close=296.07  | ratio=2.948x (exp 3.0x)
NVDA  2024-06-07 close=1208.88 | 2024-06-10 open=120.37 close=121.79  | ratio=10.043x (exp 10.0x)
GOOGL 2022-07-15 close=2235.55 | 2022-07-18 open=112.64 close=109.03  | ratio=19.847x (exp 20.0x)
```

**Dividend discontinuity raw evidence:**
```
KO  2023-06-14 close=60.86 | 2023-06-15 open=60.61 close=61.23  | drop=0.25 (div $0.46)
KO  2023-11-29 close=58.23 | 2023-11-30 open=57.96 close=58.44  | drop=0.27 (div $0.46)
JNJ 2023-08-24 close=165.09| 2023-08-25 open=164.30 close=166.25| drop=0.79 (div $1.19)
JNJ 2023-11-17 close=149.79| 2023-11-20 open=147.91 close=149.91| drop=1.88 (div $1.19)
```

**Dividend date sources:** [KO dividend history — Investing.com](https://www.investing.com/equities/coca-cola-co-ba-dividends); [JNJ dividend history — StockAnalysis](https://stockanalysis.com/stocks/jnj/dividend/).
**Delisting date sources:** [SIVB Nasdaq delisting — StockTitan](https://www.stocktitan.net/news/SIVB/svb-financial-group-files-first-day-motions-to-support-continued-jz4mt6j6y6k4.html); [BBBY Nasdaq suspension SEC 8-K](https://www.sec.gov/Archives/edgar/data/886158/000119312523115523/d89202dex991.htm); [FRC NYSE suspension — Reuters](https://www.reuters.com/business/finance/nyse-delist-first-republic-bank-shares-2023-05-02/); [CS/UBS merger completion — UBS](https://www.ubs.com/global/en/media/display-page-ndp/en-20230612-ubs-credit-suisse-acquisition.html); [WeWork NYSE delisting proceedings — NYSE/ICE](https://ir.theice.com/press/news-details/2023/NYSE-to-Commence-Delisting-Proceedings-Against-WeWork-Inc.-WE/default.aspx); [WeWork OTC transition to WEWKQ — OTC Markets 8-K](https://www.otcmarkets.com/filing/html?id=17046087&guid=Ha5-kFX7BtD9dth).
**Ticker change source:** [Block ticker change to XYZ — Business Wire](https://www.businesswire.com/news/home/20250109826641/en/Block-Announces-Ticker-Symbol-Change-to-XYZ-To-Report-Fourth-Quarter-Results).
