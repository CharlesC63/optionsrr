# Expert C — AFML Methodology Audit
**Auditor:** Expert C (AFML Methodology Auditor, Lopez de Prado lens)
**Scope:** `optionsrr-703-research-569016464204` (us-east-1), Massive flat-files mirror
**Date:** 2026-07-05

## Executive Summary

- **[P0]** Minute aggregates are the finest granularity available in this mirror — there is no tick/trade-level data. Dollar/volume/imbalance bars per AFML Ch. 2 can only be *approximated* by resampling 1-minute OHLCV bars, not synthesized from true trade-by-trade sequences. This caps precision for imbalance-bar and tick-run techniques.
- **[P1]** Minute-bar granularity is nonetheless sufficient to build approximate dollar/volume bars for liquid names: SPY averaged ~475 transactions/minute and ~$24.9M dollar-volume/minute on the sample day (2024-06-10), implying ~18,000 $1M-dollar-bars/day and ~3,365 10k-share volume-bars/day are constructible at minute resolution — plenty of bar-formation resolution for top-tier underlyings.
- **[P2]** Liquidity is extremely concentrated: of 10,171 tickers on the sample day, only 793 (7.8%) have full regular-session (390-bar) coverage, 4,547 (44.7%) have fewer than 50 minute bars, and 416 have exactly one bar/day. Bar-construction and triple-barrier/meta-labeling techniques are reliable only for a liquid subset of the universe.
- **[P0]** No published restatement/correction policy was found for historical flat files; Massive's own FAQ confirms canceled/busted trades are included in the feed (flagged via a "Trade Correction" field) but does not document whether historical flat-file snapshots are retroactively cleaned or re-published. This is an unverified point-in-time (PIT) risk under AFML §3.
- **[P3]** Spot-check against independent public sources (Benzinga, MarketBeat, Stocktwits) confirms the Massive SPY low of $218.26 on 2020-03-23 matches the widely reported COVID-bottom value exactly — no evidence of restatement in the one case checked.
- **[P1]** `window_start` is confirmed to represent **bar-open**, not bar-close, consistent with Massive/Polygon documentation and independent third-party confirmation. Features computed at `window_start + Δ` are safe from lookahead; naive use of `window_start` alone as an "as-of" feature timestamp without the +Δ offset would leak the bar's own OHLC.
- **[P2]** DST transitions (2024-03-11 spring-forward, 2024-11-04 fall-back) show no phantom hour, no duplicate timestamps, and clean 04:00–19:59 ET extended-session coverage on both days.
- **[P2]** Cross-source join between `us_stocks_sip` (SPY) and `us_indices` (I:SPX) minute aggs is exact: all 390 regular-session `window_start` values match one-to-one on 2024-06-10, with zero offset.
- **[P1]** SPY daily closes across the full 2016-07-05 → 2026-07-02 history (2,513 rows, no gaps beyond calendar holidays) show the textbook AFML pattern: raw price series is non-stationary (ADF p≈0.99) while log-returns are strongly stationary (ADF p≈7.5e-29), fat-tailed (excess kurtosis 15.2, Jarque-Bera p≈0), and negatively skewed (-0.60) — the necessary raw ingredients for fractional differentiation and meta-labeling.
- **[P3]** All five targeted structural-break regimes (COVID crash, post-COVID rally, 2022 bear, 2023 SVB stress, 2024-2025 bull) are clearly visible in rolling 20-day annualized volatility, with the COVID window showing a 6x vol spike (0.61 mean vs 0.15 full-sample mean, peaking at 0.94 on 2020-03-27) and a clean detection of the 2025-04-09 tariff-shock outlier (+9.99% single-day log return) outside the originally specified regime list.
- **[P2]** Indices dataset (`us_indices`) has a materially shorter history (2023-02-14 → 2026-07-03, 848–884 trading days) than stocks (2016-07-05 → 2026-07-02, 2,513 days) and lacks `volume`/`transactions` fields entirely — index-level bars cannot support volume-based bar construction or meta-labeling volatility scaling on their own.

## Findings

### 1. Bar-type feasibility (Ch. 2)

AFML Chapter 2 argues that time bars sampled at fixed clock intervals oversample low-activity periods and undersample high-activity periods, producing serial correlation and non-IID sampling that violates the assumptions behind many statistical tests. AFML instead recommends volume bars, dollar bars, and imbalance bars.

We pulled `minute_aggs_v1/2024/06/2024-06-10.csv.gz` (top-volume day, all US stocks, 1,443,514 rows, 10,171 tickers) and isolated SPY, QQQ, AAPL, TSLA, NVDA:

| Ticker | Minute bars | Total volume | Total transactions | Total $ volume | Avg vol/min | Avg txn/min | Avg $/min | Implied $1M dollar-bars/day | Implied 10k-vol bars/day |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SPY  | 724 | 33,648,811  | 343,284   | $17.99B | 46,476  | 474.1  | $24.85M | 17,992 | 3,365 |
| QQQ  | 784 | 20,182,291  | 223,360   | $9.36B  | 25,743  | 284.9  | $11.94M | 9,360  | 2,018 |
| AAPL | 873 | 89,282,796  | 1,113,665 | $17.37B | 102,271 | 1,275.7| $19.89M | 17,367 | 8,928 |
| TSLA | 827 | 47,785,782  | 782,552   | $8.39B  | 57,782  | 946.3  | $10.14M | 8,386  | 4,779 |
| NVDA | 960 | 299,582,401 | 2,798,132 | $36.27B | 312,065 | 2,914.7| $37.78M | 36,273 | 29,958|

(Full detail: `data/bartype_results.csv`.)

**Assessment:**
- For these five names, minute bars carry hundreds to thousands of transactions per bar, so a $1M-dollar-bar or 10k-volume-bar boundary can be reasonably approximated by accumulating consecutive minute bars until the running dollar/volume threshold is crossed. This is standard practice when only OHLCV-minute data is available and is what most practitioners do absent tick data.
- **Fundamental limitation (flagged per task brief):** minute aggs are pre-aggregated OHLCV — the true intra-minute trade sequence, individual trade sizes, and trade-by-trade tick direction are lost. True **tick-imbalance bars** and **volume/dollar-imbalance bars** (AFML §2.3.2-2.3.3), which require signed trade flow at the tick level, **cannot be constructed** from this dataset. Only volume/dollar *bars proper* (accumulation-threshold bars) can be approximated, and only approximately — a $1M threshold crossed mid-minute will be misallocated to bar-boundary granularity of ±1 minute of volume/dollar exposure.
- Liquidity concentration is a second-order constraint on this technique: only 793/10,171 tickers (7.8%) had full 390-bar regular-session coverage on the sample day; for the "long tail" of the universe, minute granularity itself becomes the effective bar resolution because there is often less than one trade cluster per minute.

**Severity: P0** for tick-level/imbalance-bar techniques (blocked entirely); **P1** for volume/dollar-bar approximation on liquid names (feasible with caveats); **P2** for the broader universe (liquidity-gated).

### 2. Structural breaks / regime detectability

SPY day_aggs were pulled for the **full mirrored history**, 2016-07-05 → 2026-07-02 (2,513 trading days, zero gaps beyond calendar holidays — max gap observed was 4 calendar days around long weekends). Rolling 20-day annualized volatility of log returns was computed.

| Regime | Days | Mean ann. vol | Max ann. vol | Min ann. vol |
|---|---:|---:|---:|---:|
| COVID crash (Feb–Mar 2020) | 41 | 0.6065 | 0.9425 | 0.1341 |
| Post-COVID rally (2020–2021) | 402 | 0.1477 | 0.3066 | 0.0648 |
| 2022 bear (rate hikes) | 251 | 0.2374 | 0.3541 | 0.1338 |
| 2023 SVB / regional-bank stress | 23 | 0.1712 | 0.1920 | 0.1465 |
| 2024–2025 bull | 502 | 0.1407 | 0.5374 | 0.0566 |
| **Full sample (baseline)** | 2,512 | **0.1494** | — | — |

- COVID crash mean vol (0.61) is **~4x** the full-sample baseline (0.15), peaking at 0.94 (annualized) on 2020-03-27; the worst single-day log return in that window was -11.6% on 2020-03-16.
- The 2023 SVB window shows only a modest vol uptick (mean 0.17 vs baseline 0.15) — appropriately smaller than COVID/2022, since SVB stress was concentrated in regional bank names, not broad-market SPY; the worst single day in that window was 2023-03-09 (-1.86%), consistent with the timeline of Silicon Valley Bank's collapse.
- The 2024-2025 bull window shows a max vol spike to 0.54 — this is picked up automatically and corresponds to the 2025-04-09 tariff-shock day (log return +9.99%), an out-of-brief but correctly detected regime event, confirming the data captures unscripted/undocumented shocks too, not just the five prescribed regimes.
- **Fat tails / vol clustering (full sample, 2,512 daily log returns):** excess kurtosis = 15.21 (vs. 0 for normal), skew = -0.60, Jarque-Bera stat = 24,366 (p ≈ 0, strongly rejects normality). Autocorrelation of squared returns (ARCH proxy) = 0.42 at lag 1, 0.29 at lag 5, 0.10 at lag 20 — confirms textbook volatility clustering and slow decay.
- Top-10 most extreme single-day moves are dominated by March 2020 (7 of 10 days) plus two 2025 tariff-shock days and one 2020-06-11 "second-wave" selloff — exactly the events an AFML-style regime/fractional-diff pipeline should be able to detect and label.

**Severity: P3 (informational/confirmatory)** — all requested regimes are clearly detectable; data quality supports fractional-diff and meta-labeling regime work well.

### 3. Point-in-time correctness (§3)

- **Documentation review:** Massive's public FAQ ([massive.com/knowledge-base/categories/faq](https://massive.com/knowledge-base/categories/faq)) states aggregate bars are built from trades meeting eligible "Sale Conditions," that no bar is emitted for a period with no eligible trades, and that **canceled/busted trades are still included in the feed but flagged via a Trade Correction field ('e')**. Flat-files quickstart documentation ([massive.com/docs/flat-files/quickstart](https://massive.com/docs/flat-files/quickstart)) states daily flat files become available "by approximately 11:00 AM ET the following day," implying at least a T+1 publication lag — itself a PIT consideration for live/paper-trading simulation design (a backtest must not use "today's" flat file until the following morning).
- **No explicit restatement policy was found.** Neither the FAQ nor the flat-files documentation states whether historical CSVs are corrected/re-published after busted trades are identified, corporate-action adjustments occur, or SIP consolidated-tape corrections are issued. This is a documented gap, not an observed defect — but AFML §3's strict PIT requirement means this must be **explicitly verified with Massive support or via file-hash/mtime monitoring** before this dataset is trusted for point-in-time training-label construction.
- **Spot-check against independent sources:** We compared the Massive SPY day_agg low for 2020-03-23 ($218.26 in our extract) against three independent public sources — [Benzinga](https://www.benzinga.com/etfs/broad-u-s-equity-etfs/22/03/26263530/if-you-invested-1-000-in-the-spy-etf-at-its-covid-19-pandemic-low-heres-how-much-youd-), [MarketBeat](https://www.marketbeat.com/originals/heres-where-the-s-and-p-500-should-bottom/), and [Stocktwits](https://stocktwits.com/news-articles/markets/equity/retail-traders-fear-steep-sell-off-for-spy/chf1D5zRb7F) — all reporting the SPY COVID-bottom intraday low as exactly $218.26 on 2020-03-23. **Exact match, no evidence of restatement** in this case.
- OHLC integrity checks on the full SPY day_agg series found **zero** violations: no negative prices, no high<low, no close outside [low, high], no zero-volume days across all 2,513 rows.

**Severity: P0** for the *unverified restatement policy* (must be confirmed with vendor before production use in strict-PIT training pipelines); **P3** for the one spot-check performed (passed cleanly).

### 4. Timestamp semantics / lookahead bias

- `window_start` is nanoseconds-since-epoch UTC and is confirmed via independent documentation ([Concretum Group backtesting notebook](https://concretumgroup.com/daily-1545-ohlcv-database-for-reliable-backtesting/): *"Massive timestamps intraday bars using the start of each interval... A bar labeled t contains all trades from t up to, but not including, t+Δ"*) to represent **bar-OPEN**, not bar-close.
- Empirical confirmation: the SPY minute bar at `window_start` = 09:30:00 ET on both 2024-03-11 and 2024-11-04 has open/close/high/low consistent with the opening minute of the regular session (e.g., 2024-03-11: open=510.48, matching pre-market continuity), and the earliest bar of the day appears at 04:00:00 ET (start of the extended/pre-market session) — both consistent with open-labeling, not close-labeling.
- **Implication for feature construction:** any feature or label using bar data at time `window_start` is safe only if it consumes data available at bar-open — i.e., **the OHLC/volume fields of that same bar are NOT known until `window_start + 60s`.** A naive pipeline that joins a bar's own `close`/`high`/`low`/`volume` to a feature timestamped at `window_start` would leak ~1 minute of future information. This is a **process risk to flag to the engineering team**, not a data defect — the data itself is fine; the risk lives in downstream feature-pipeline implementation.
- **DST checks:** Spring-forward Monday 2024-03-11 and fall-back Monday 2024-11-04 both show clean, contiguous 04:00–19:59 ET bar coverage (805 and 763 bars respectively — the difference in bar count between the two days is due to normal trading-activity variation, not DST artifacts), **zero duplicate ET timestamps**, and **zero duplicate UTC timestamps**. No phantom hour, no repeated hour — Massive appears to store and label bars in a way that is DST-transition-safe (consistent with underlying UTC storage + ET-session business logic rather than naive local-clock bucketing).

**Severity: P1** — `window_start`=open semantics confirmed safe, but the "own-bar-is-not-yet-known" nuance is a **process risk that must be encoded into the feature pipeline** (e.g., always join features to `window_start + 1min` or use the *prior* bar's close), otherwise it becomes a P0 lookahead bug at the application layer.

### 5. Meta-labeling readiness (Ch. 3)

AFML's triple-barrier method requires: (a) high-frequency price data to observe upper/lower/vertical barrier hits, (b) volume information for volatility/threshold scaling, (c) sufficient event density so barriers are hit before the vertical (time) barrier in a meaningful fraction of cases.

Five randomly sampled tickers from the 2024-06-10 universe (seed=42, weighted toward all non-zero-volume names):

| Ticker | Total minute bars | Regular-session bars (of 390 possible) | Coverage % | Total volume | Total transactions | Max gap between bars (min) | Day price range |
|---|---:|---:|---:|---:|---:|---:|---:|
| FBIN | 363 | 361 | 92.6% | 758,887 | 19,465 | 2.0 | 1.48 |
| SNTG | 14  | 14  | 3.6%  | 10,109  | 48     | 68.0 | 0.0935 |
| DFE  | 6   | 6   | 1.5%  | 11,131  | 20     | 215.0| 0.509 |
| ARKO | 207 | 206 | 52.8% | 186,099 | 4,251  | 10.0 | 0.21 |
| PWB  | 14  | 14  | 3.6%  | 5,230   | 31     | 94.0 | 0.80 |

- Both `(a)` price data and `(b)` volume are present at minute granularity for all names — the schema itself supports triple-barrier construction universally.
- `(c)` event density is highly ticker-dependent. FBIN (a mid-cap industrial) has near-full session coverage and a 2-minute max gap — triple-barrier labeling is reliable. SNTG, DFE, and PWB (thinly traded names/ETFs) have only 6-14 bars/day with gaps up to 215 minutes — a triple-barrier applied to these would frequently hit the vertical (time) barrier by default rather than a genuine price/vol barrier, biasing meta-labels toward "no touch" and understating true edge.
- Universe-wide (10,171 tickers, same day): only 793 tickers (7.8%) have full 390-bar regular-session coverage; 4,547 (44.7%) have fewer than 50 bars/day; 416 (4.1%) have exactly one bar/day (essentially a single VWAP snapshot, unusable for triple-barrier work intraday).

**Severity: P1** — meta-labeling is fully supported for liquid, actively-traded names (which is likely the primary universe for an options-research platform: underlyings with listed, liquid options chains), but **must be gated by a minimum liquidity/event-density filter** before triple-barrier labeling is applied blindly across the full ticker universe.

### 6. Fractional differentiation feasibility (Ch. 5)

Using the full SPY day_agg history (2016-07-05 → 2026-07-02, 2,513 observations, 2,512 daily log returns):

| Series | ADF statistic | p-value | Stationary at 5%? |
|---|---:|---:|---|
| Raw close price | 0.7413 | 0.9906 | No |
| log(price) | -0.3857 | 0.9125 | No |
| Log-returns (Δlog price) | -15.9404 | 7.55e-29 | **Yes** |

(Critical values at 5%: -2.8627.)

This is the textbook AFML Ch. 5 setup: the raw price series (and log-price series) carries a unit root and is non-stationary — a naive ADF test fails to reject the null of a unit root (p≈0.99 / p≈0.91) — while first-differencing (standard log-returns, equivalent to a differencing order d=1) fully restores stationarity (p≈7.5e-29), at the well-known cost of destroying essentially all memory/predictive structure in the level. This is precisely the motivation AFML gives for **fractional differentiation**: finding a differencing order 0<d<1 that achieves stationarity while retaining maximal memory. The data supports this technique directly — no data-quality obstruction was found. Full daily series with derived returns and rolling vol saved to `data/spy_daily_with_stats.csv`.

**Severity: P3 (confirmatory)** — data pattern is exactly what fractional-diff methodology expects; no blocking issues.

### 7. Cross-source join-safety

For 2024-06-10, SPY minute_aggs (`us_stocks_sip`) and I:SPX minute_aggs (`us_indices`) were joined directly on raw `window_start` (epoch nanoseconds, no timezone conversion needed on either side since both are UTC epoch ns by construction):

- SPY: 724 minute bars, spanning 04:00–19:59 ET (extended + regular session).
- SPX: 393 minute bars, spanning 09:30–16:02 ET (index calculated only during/just after regular session).
- Regular session (09:30–16:00 ET) comparison: SPY=390 bars, SPX=390 bars, **matched=390 (100%)** — every single regular-session `window_start` value is present and identical in both feeds, with zero offset.
- Sample verified rows (`window_start`, SPY open/close, SPX open/close) confirm minute-by-minute alignment, e.g. `window_start=1718026200000000000` → 09:30:00 ET in both feeds simultaneously.
- Note: the indices schema (`ticker,open,close,high,low,window_start`) omits `volume`/`transactions` entirely (index values have no traded volume), so any cross-asset feature requiring index-side volume/liquidity information cannot be sourced from this dataset and must come from a proxy (e.g., SPY volume) or a futures/options-based source.

**Severity: P2** — join is exact and safe for regime-state/price-level cross-asset features; **P1** for any cross-asset feature design that assumes index-side volume, which does not exist in this schema and must be explicitly worked around.

## Verdict: is this data AFML-ready?

**Conditional yes, with material caveats — not yet "AFML-ready" for production without the fixes below.**

The data is well-formed, internally consistent (no OHLC integrity violations across the full 2,513-day SPY series), timestamped safely for lookahead purposes (`window_start`=bar-open, confirmed via documentation and empirical spot-checks), DST-transition-safe, and cross-source-joinable to exact minute alignment. The statistical character of the data (fat tails, vol clustering, unit-root prices vs. stationary returns, clearly detectable regime shifts) is exactly what AFML techniques are designed to exploit — this is genuinely good research-grade data for liquid, actively-traded underlyings.

However, three gaps prevent an unconditional "yes":

1. **No tick-level data** means true AFML imbalance bars (Ch. 2) cannot be built — only volume/dollar-bar approximations from minute OHLCV. This is a structural, not fixable-in-place, limitation of this data tier.
2. **No documented restatement/correction policy** for historical flat files is a P0 PIT-integrity gap under AFML §3 — must be confirmed with Massive directly (support ticket / SLA documentation) or independently monitored (e.g., periodic re-download + diff of a date-stamped set of historical files) before this data is trusted for strict point-in-time model training.
3. **Liquidity is extremely concentrated** (7.8% of tickers have full session coverage on a sample day) — meta-labeling, triple-barrier, and bar-synthesis techniques are reliable only when gated to a liquid subset (which is likely fine for an options-research platform focused on optionable underlyings, but must be an explicit, enforced filter, not an assumption).

## Recommendations

1. **[P0]** Obtain explicit written confirmation from Massive on historical flat-file restatement/correction policy (do corrected bars get re-published? Are busted trades retroactively removed from historical CSVs, or only flagged going forward?). Until confirmed, treat all historical bars as potentially subject to silent revision and avoid using this feed as the sole source for strict walk-forward PIT backtests without an independent snapshot/versioning layer.
2. **[P0]** Establish a minimum-liquidity gate (e.g., ≥300 minute bars/day, or top N tickers by ADV) before applying triple-barrier labeling, volume-bar synthesis, or meta-labeling pipelines — do not run these techniques blindly across the full 10,000+ ticker universe.
3. **[P1]** Encode the bar-open semantics explicitly in the feature-engineering layer: features/labels must reference `window_start + Δ` (next bar) or the prior bar's close, never the current bar's own OHLCV fields at `window_start`. Add an automated lint/test that fails CI if a feature pipeline joins a bar's own OHLC to its own `window_start`.
4. **[P1]** For imbalance-bar or tick-rule-dependent AFML techniques, either (a) accept the volume/dollar-bar approximation from minute OHLCV as the ceiling of feasibility on this data tier, or (b) source a genuine tick/trade-level feed (Massive also offers full tick data) if imbalance bars are a hard research requirement.
5. **[P1]** Treat `us_indices` volume-dependent features as unavailable — build any index-side volume/liquidity proxy from correlated instruments (e.g., SPY/futures volume) rather than assuming the index schema will ever carry a volume field.
6. **[P2]** Automate a periodic (e.g., monthly) point-in-time integrity check: re-download a sample of historical files from several years back and diff against previously archived copies to detect silent restatement, since no vendor SLA on this currently exists.
7. **[P2]** Document the extended-hours inclusion (04:00–19:59 ET) explicitly in any feature spec — regular-session-only strategies must filter to 09:30–16:00 ET, as roughly 47% of SPY's daily minute-bar count on the sample day fell outside regular hours.

## Evidence

- Raw data pulled directly from `s3://optionsrr-703-research-569016464204/` (AWS profile `optionsrr`, us-east-1):
  - `massive/us_stocks_sip/day_aggs_v1/**/*.csv.gz` — full sync, 2,513 files, 462MB (`data/day_aggs_all/`)
  - `massive/us_indices/day_aggs_v1/**/*.csv.gz` — full sync, 884 files, 309MB (`data/indices_day_all/`)
  - `massive/us_stocks_sip/minute_aggs_v1/2024/06/2024-06-10.csv.gz` — 17MB (`data/2024-06-10.csv.gz`)
  - `massive/us_indices/minute_aggs_v1/2024/06/2024-06-10.csv.gz` — 120MB (`data/indices_minute_2024-06-10.csv.gz`)
  - `massive/us_stocks_sip/minute_aggs_v1/2024/03/2024-03-11.csv.gz` — 18MB DST spring-forward (`data/stocks_minute_2024-03-11.csv.gz`)
  - `massive/us_stocks_sip/minute_aggs_v1/2024/11/2024-11-04.csv.gz` — 19MB DST fall-back (`data/stocks_minute_2024-11-04.csv.gz`)
- Analysis scripts (reproducible):
  - `data/analyze_bartype.py` — Section 1 bar-type feasibility
  - `data/build_spy_daily.py` — SPY/SPX full-history extraction via DuckDB
  - `data/analyze_regimes_stationarity.py` — Sections 2 & 6 (regimes, fat tails, ADF tests)
  - `data/analyze_dst_timestamps.py` — Sections 4 & 7 (DST, bar-open verification, cross-source join)
  - `data/analyze_metalabeling.py` — Section 5 meta-labeling spot-check
- Derived output tables: `data/bartype_results.csv`, `data/metalabeling_spotcheck.csv`, `data/spy_daily_full.csv`, `data/spy_daily_with_stats.csv`, `data/spx_daily_full.csv`
- External documentation and cross-checks:
  - [Massive Flat Files Quickstart](https://massive.com/docs/flat-files/quickstart) — schema confirmation, T+1 publication timing, bar-open labeling example
  - [Massive Knowledge Base FAQ](https://massive.com/knowledge-base/categories/faq) — aggregate-bar construction rules, canceled-trade handling, missing-aggregate policy
  - [Concretum Group — Daily + 15:45 OHLCV backtesting notebook](https://concretumgroup.com/daily-1545-ohlcv-database-for-reliable-backtesting/) — independent confirmation that Massive/Polygon intraday bars are timestamped at interval start
  - [Benzinga — SPY COVID-19 pandemic low](https://www.benzinga.com/etfs/broad-u-s-equity-etfs/22/03/26263530/if-you-invested-1-000-in-the-spy-etf-at-its-covid-19-pandemic-low-heres-how-much-youd-) — independent confirmation of $218.26 SPY low on 2020-03-23
  - [MarketBeat — S&P 500 (SPY) bottom analysis](https://www.marketbeat.com/originals/heres-where-the-s-and-p-500-should-bottom/) — independent confirmation of $218.26 SPY low on 2020-03-23
  - [Stocktwits — SPY COVID pandemic-low reference](https://stocktwits.com/news-articles/markets/equity/retail-traders-fear-steep-sell-off-for-spy/chf1D5zRb7F) — independent confirmation of $218.26 SPY low on 2020-03-23
