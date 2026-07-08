# LOCK-043 — Intrinio Interim Research Substrate, Regime Classifier Service, and Live-Substrate Dormancy

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Status:** RETIRED (permanent, no revival path; superseded by D56 on 2026-07-08)
**Date drafted:** 2026-06-23
**Operator:** Charles Lyding
**Authority:** Master Plan v2 §7 (substrate), §12 (Phase C/D), §14 (decisions & debt); LOCK-040 amendment-001 §A2 (data sources in hypothesis files), §A3 (correlation gate), §A6 (regime classifier forward reference).
**Amends:** D11 (live-source dormancy), D12 (extended doctrine), D26 (trigger restated and superseded), S07 §7.8 and §7.10 (substrate growth path restated), S07 §7.6 (three new sole-writer entries).
**Folds:** —
**Superseded by:** —
**Trigger:** Operator pivot 2026-06-23 to Intrinio-primary research substrate for cost reasons; ORATS and Massive subscriptions paused. This trigger **supersedes** the original §7.8 wording ("Massive options + indices ingest event"); the original trigger is now a historical artifact, not an alternative path.
**Supporting evidence:**
- `/home/user/workspace/intrinio_audit/audit_data_engineering.md` (291 lines)
- `/home/user/workspace/intrinio_audit/audit_quant_research.md` (335 lines)
- `/home/user/workspace/intrinio_audit/audit_governance.md` (510 lines)
- `/home/user/workspace/intrinio_audit/audit_synthesis.md` (108 lines, three-expert convergence)
- `/home/user/workspace/intrinio_audit/lock_043_adversarial_governance.md` (464 lines, 2 blockers + 4 should-fix)
- `/home/user/workspace/intrinio_audit/lock_043_adversarial_ingest.md` (413 lines, 3 blockers + 9 should-fix)
- `/home/user/workspace/intrinio_audit/lock_043_adversarial_quant.md` (293 lines, 7 blockers + 6 should-fix)

---

## Context

The operator has paused both ORATS and Massive subscriptions for cost reasons and pivoted to Intrinio as the primary data source for the OptionsRR research substrate. The pivot is **research-only** — live trading remains paused as it was before this LOCK, and the L1–L6 ladder is not rewired. The Quant Army needs a sanctioned dataset to author memos and run backtests; without LOCK-043 the bucket is unwritable per §7.6 of the master plan (every substrate artifact requires a LOCK with a sole writer).

This LOCK bundles **six** sub-decisions because they share an artifact surface and ratifying them separately would either fragment manifest entries or leave dependent sub-decisions stalled:

| Sub | Subject |
|---|---|
| **R** | Platform regime classifier service |
| **I.stocks** | Intrinio EOD stocks bucket + ingest correctness rules |
| **I.options** | Intrinio EOD options API backfill path |
| **I.index** | VIX + index series ingest (added in v2 to close correlation-gate hole) |
| **Q** | `query_intrinio` deterministic read tool + adjustment math |
| **D** | D11/D12/D26 amendments; S07 §7.8/§7.10 restatement; dormancy-period gate operability rules |

This is the largest substrate change since LOCK-029 named the Massive bars lake as canonical. Three independent adversarial reviewers (governance, ingest, quant) examined the v1 draft; their union of 12 blockers is resolved in this v2 text.

---

## Sub-decisions

### R — Platform Regime Classifier Service

**The platform owns a regime classifier service** at `src/optionsr/research/regime/` with output written to `agents/regime/state.json` on a fixed schedule (EOD, after substrate ingest completes).

**Four regime axes (independent, computed daily):**

| Axis | Levels | Operative input | Provenance class |
|---|---|---|---|
| **Vol regime** | low / normal / high | VIX level + Yang-Zhang RV(SPY, 21d) | Canonical (VIX from §I.index; SPY from §I.stocks) |
| **Gamma regime** | positive / zero-cross / negative | `vix_adjusted_breadth_v1` proxy | **Proxy** — replaced by true dealer gamma when sourced |
| **Trend regime** | trending / ranging | ADX(SPY, 14) | Canonical |
| **Skew regime** | normal / steep-put / steep-call | `spy_put_call_oi_v1` proxy (until options ingest); 25-delta risk reversal on SPX (post-D13) | **Proxy → canonical** at D13 activation |

**Threshold doctrine (provisional, see K24):**
- Vol: low if `VIX < 14 AND RV21 < 12%`; high if `VIX > 22 OR RV21 > 20%`; else normal.
- Trend: trending if `ADX14 > 25`; ranging if `ADX14 ≤ 25` (conservative — the 20-25 band is treated as ranging until empirical calibration).
- Gamma proxy: positive if `vix_adjusted_breadth_v1 > 0.20`; negative if `< -0.20`; else zero-cross.
- Skew proxy: steep-put if `SPY put OI / SPY call OI > 1.30`; steep-call if `< 0.85`; else normal.

**Output format** (single file, atomic write):

```json
{
  "as_of": "2026-06-23",
  "computed_at_utc": "2026-06-23T20:30:00Z",
  "vol_regime": {"level": "normal", "vix": 16.4, "rv21": 14.2, "class": "canonical"},
  "gamma_regime": {"level": "positive", "value": 0.42, "class": "proxy", "proxy": "vix_adjusted_breadth_v1"},
  "trend_regime": {"level": "trending", "adx14": 28.1, "class": "canonical"},
  "skew_regime": {"level": "normal", "value": 1.08, "class": "proxy", "proxy": "spy_put_call_oi_v1"},
  "computed_by": "scripts/compute_regime_state.py@<git_sha>",
  "substrate_sha": "<sha256 of inputs>"
}
```

**Sole writer:** `scripts/compute_regime_state.py` (deterministic authority class; new S07 §7.6 manifest entry).

**Pre-execution gate (resolves B4):** `compute_regime_state.py` **must not run** until `tests/test_yang_zhang_volatility_v1.py` has been re-pinned against `query_intrinio_stocks(SPY, ...)` output. The re-pinning is recorded as an indicator-correction artifact at `optionsr_logs/decisions/indicator_correction_yang_zhang_volatility_v1_intrinio_repin.md`. The regime service has a startup guard that aborts if the re-pinning artifact is absent. See K23 (revised trigger).

**Proxy-citation rule in hypothesis files (resolves B3):** any hypothesis file conditioning on a proxy-backed axis (gamma, skew pre-D13) must annotate the regime claim with the operative proxy name:

```
gamma_regime (proxy: vix_adjusted_breadth_v1): active in positive, gated in negative
```

When a proxy is retired to canonical (LOCK-043 amendment), the gate re-validates all existing memos against the new axis definition. Memos that empirically relied on proxy-specific behavior must be re-submitted; the gate does not auto-promote.

**Change control:** material threshold changes or proxy replacements require a LOCK-043 amendment. The amendment carries the empirical justification.

**Rationale:** LOCK-040-am-001 §A2 made regime conditioning a required field in every hypothesis file but left the taxonomy as a placeholder. R closes that gap with explicit axes, computable thresholds, a versioned proxy registry, an explicit citation rule for proxy-driven labels, and a runtime guard that prevents the regime service from operating on un-re-pinned indicators.

---

### I.stocks — Intrinio EOD Stocks Sanction (immediate)

**`s3://optionsrr-intrinio-569016464204/stocks/eod/` is sanctioned as the research-time canonical source for US equity EOD OHLCV.**

**Source dataset:** Intrinio US Composite EOD (`stock_prices_uscomp_since_2020-01-24_file-{1..27}.csv`), 27 CSVs, ~3.9 GB uncompressed, ~22.25M rows, 2020-01-24 through 2026-06-22, est. ~32K tickers (broader than Massive due to OTC + preferreds + warrants inclusion).

**Bucket layout (resolves B-2, S-3):**

```
s3://optionsrr-intrinio-569016464204/
├── stocks/eod/figi={FIGI}/year={YYYY}/file.parquet
│   ├── For NULL-FIGI rows, partition is figi=NULL_{SECURITY_ID}/year={YYYY}/
├── corporate_actions/
│   ├── dividends/figi={FIGI}/year={YYYY}/dividends.parquet
│   ├── splits/figi={FIGI}/year={YYYY}/splits.parquet
│   └── overrides/manual_overrides.parquet   (operator-managed; spin-offs, M&A, special-div semantics)
├── options/eod/                              (see §I.options)
├── index/eod/                                (see §I.index)
└── _meta/
    ├── schema/v1.json
    ├── ingest_log/<run_id>.json
    ├── ingest_log/checkpoint.json
    └── universe_manifest.parquet
```

**Partition key rationale:** FIGI is used directly (not a "FIGI-resolved ticker"), eliminating the ticker-collision and FIGI-reissuance failure modes raised in adversarial review S-3. The ticker is stored as a metadata column on each row. The `universe_manifest.parquet` provides the `ticker → FIGI → SECURITY_ID` resolution lookup.

**Sole writer:** `scripts/backfill_intrinio_stocks.py` (deterministic authority class; new S07 §7.6 manifest entry).

**Ingest correctness rules (mandatory; all hold):**

1. **Raw `CLOSE` only — `ADJ_*` columns dropped at ingest.** Intrinio's pre-adjusted columns encode all corporate actions through the download date into every historical row and are look-ahead-biased.
2. **`EX_DIVIDEND` and `SPLIT_RATIO` extracted to `corporate_actions/` tables.** See §I.corp_actions for multi-event ordering and special-case handling.
3. **FIGI is the canonical key and the partition key.** Ticker is a metadata column. NULL-FIGI rows use `figi=NULL_{SECURITY_ID}/`. Joining on raw `TICKER` is rejected by the advancement gate (40+ tickers in file-1 alone map to >1 SECURITY_ID).
4. **Constant-value columns dropped.** `TYPE` ('EOD') and `FREQUENCY` ('daily') carry zero information and are not written.
5. **`fifty_two_week_external_dep` boolean column on every price row** (renamed from `pre_window_data`; resolves S-4). Set `True` iff `DATE < 2021-01-24`, indicating the 52W window references Intrinio's pre-2020 history outside this dump. The values are not necessarily wrong; they are simply unauditable from this dataset alone.

### I.corp_actions — Corporate Actions Doctrine (added in v2; resolves S-2)

**Extraction rules:**
- A dividend row is written for every (FIGI, DATE) where `EX_DIVIDEND ≠ 0`.
- A split row is written for every (FIGI, DATE) where `SPLIT_RATIO ≠ 1`.
- When both fire on the same date, two separate rows are written (one in `dividends/`, one in `splits/`) and both reference the same DATE.

**Order-of-operations for multi-event days (back-adjustment):** splits are applied **first** (multiplying historical raw prices), then dividends are subtracted from the split-adjusted price. This matches CRSP convention. The formula is given in §Q.adjustment.

**Special dividends:** treated as ordinary dividends for adjustment purposes unless the operator adds them to `corporate_actions/overrides/manual_overrides.parquet` with a manual override. Override rows carry: (FIGI, DATE, kind, override_factor, rationale_text, operator_sha).

**Spin-offs and M&A:** out of scope for automated extraction. If a spin-off or cash merger is detected (heuristic: `EX_DIVIDEND > 10% of prior CLOSE`, OR final-row gap > 365 days with no subsequent rows), the ingest script writes a flag entry to `_meta/ingest_log/<run_id>.json` under `requires_manual_review[]` and the row is **excluded** from the auto-extracted `dividends/` table. Operator decides treatment via the override table. See K25.

### I.financial_sector_declaration — Survivorship Bias Mandate (added in v2; resolves S4, B5)

**Trigger expanded (resolves B5):** a strategy is subject to the survivorship-bias declaration mandate if any of:
- (a) its universe at any point in the backtest window includes financial-sector equities (GICS sector 40 Financials OR sector 60 Real Estate), whether held long, short, or as ranking members;
- (b) any cross-sectional ranking, long/short construction, or universe filter operates over a set that contains any GICS 40 or 60 ticker for any date in the backtest window.

In practice, **any strategy operating on the full `liquid_priced` or `optionable_liquid` universe is subject to the mandate** because financial-sector tickers are members of both predicates. Sector-pure strategies (e.g., tech-only) are exempt iff their universe filter is documented as excluding GICS 40 and 60.

**Sector classification source:** the `universe_manifest.parquet` carries a `gics_sector` column. Until GICS classifications are ingested, a temporary lookup at `_meta/sector_overrides/manual_sectors.parquet` is operator-maintained; this is K26 debt.

**Declaration text (gate hard-stop check):** the hypothesis file's data section must contain the case-insensitive phrase **"survivorship bias for FDIC and bankruptcy delistings"** in a sentence that explicitly applies the limitation to the strategy's universe. The gate parses the hypothesis file and rejects any submission triggered by the mandate that lacks the phrase. This is a hard-stop, not a warning.

### I.stocks rationale

Three independent auditors converged on the same five correctness issues plus the partition-key NULL-FIGI gap plus the financial-sector trigger gap. Encoding all of these as ingest invariants and gate-enforced rules (rather than as best-effort scripts) is the only way to prevent look-ahead, ticker-instability, and survivorship-bias bugs from contaminating downstream research.

---

### I.options — Intrinio EOD Options Backfill Path (immediate sanction; rate-limited ingest)

**`s3://optionsrr-intrinio-569016464204/options/eod/` is sanctioned as the research-time canonical source for US equity EOD options chains with IV and Greeks.**

**Source:** Intrinio EOD options chains API (per-ticker pull, not bulk export). API key held by operator; rate limit is the operational constraint.

**Bucket layout:**

```
s3://optionsrr-intrinio-569016464204/options/eod/
└── underlying_figi={FIGI}/year={YYYY}/month={MM}/chain.parquet
```

**Chain row schema (canonical, resolves §4 ingest-review gap):**

| Column | Type | Notes |
|---|---|---|
| `underlying_figi` | string | partition key |
| `underlying_ticker` | string | metadata column, ticker as of pull date |
| `as_of_date` | date | trading date |
| `expiry` | date | option expiry |
| `strike` | decimal(18,4) | strike price |
| `right` | string | 'C' or 'P' |
| `contract_id` | string | Intrinio contract identifier |
| `bid`, `ask`, `last`, `mark` | decimal(18,4) | nullable |
| `volume`, `open_interest` | int64 | nullable |
| `implied_volatility` | decimal(10,6) | nullable |
| `delta`, `gamma`, `vega`, `theta`, `rho` | decimal(10,6) | nullable |
| `underlying_close` | decimal(18,4) | spot at EOD |
| `pulled_at_utc` | timestamp_us | provenance |

**Sole writer:** `scripts/backfill_intrinio_options.py` (deterministic authority class; new S07 §7.6 manifest entry).

**Backfill discipline:**
- First backfill scope: current `liquid_priced` predicate universe evaluated **at the run_id timestamp** (this resolves the ambiguity flagged in §3 S-6). The universe membership is frozen for the run and recorded in `_meta/ingest_log/<run_id>.json`.
- Backfill horizon: 2020-01-24 to current date.
- Subsequent daily ingest runs append the previous trading day's chains for the active universe.
- Universe expansion or contraction is logged with rationale; the script respects API rate limits via `_meta/ingest_log/checkpoint.json`.

**`is_optionable(ticker, date)` definition (resolves S-1):** returns `True` iff there are **at least 20 distinct strike-expiry rows** in `options/eod/underlying_figi={resolve_figi(ticker)}/...` for `date` where `open_interest > 0`. The threshold of 20 is provisional; calibration is K27 debt.

**D13 transition window (resolves B7):** during the period between the first options ingest run and the operator's D13 activation entry in §14.5, **`is_optionable` must not be used as a universe predicate in any hypothesis file or backtest code.** The operative universe predicate remains `liquid_priced`. Any memo chartered after D13 activation that uses `liquid_priced` instead of `optionable_liquid` must declare the reason explicitly in the hypothesis file.

**D13 activation:** upon the first successful options ingest run that covers the full `liquid_priced` universe for at least one trading day, the operator writes a §14.5 status-log entry citing D35. Activation takes effect at the start of the **next trading day** after the entry is written (resolves S2 race condition). Existing memos that declared `liquid_priced` are not retroactively rewritten.

**Q-A minimum options backfill (resolves B2):** `QA_MIN_OPTIONS_BACKFILL_TRADING_DAYS` is registered as a named constant with provisional value **252 trading days (~1 calendar year)**. Q-A campaign memos may not be submitted to the advancement gate until the options backfill covers at least this many trading days for the strategy's universe. The constant is enforced at the chartering stage, not the gate stage. Calibration is K28 debt.

---

### I.index — VIX and Index Series Ingest (added in v2; resolves B6)

**`s3://optionsrr-intrinio-569016464204/index/eod/` is sanctioned as the research-time canonical source for US volatility and broad-market index series.**

**Initial sanctioned series:** `^VIX` (CBOE volatility index), `^SPX` (S&P 500 cash index), `^VVIX` (vol of vol), `^SKEW` (CBOE Skew Index). Source: Intrinio index endpoint (free tier covers VIX and SPX; VVIX and SKEW per operator subscription).

**Bucket layout:**

```
index/eod/symbol={SYMBOL}/year={YYYY}/file.parquet
```

**Schema:** `as_of_date`, `open`, `high`, `low`, `close`, `volume` (nullable for cash indices).

**Sole writer:** `scripts/backfill_intrinio_indices.py` (deterministic authority class; new S07 §7.6 manifest entry). This is the **third** sole-writer added by LOCK-043.

**Consequence for the correlation gate (LOCK-040-am-001 §A3):** with VIX now available, the §A3 factor set (SPX β, VIX level Δ, VIX skew Δ, momentum) is fully computable for the dormancy period from Intrinio alone:
- SPX β: from `^SPX` daily returns
- VIX level Δ: from `^VIX` daily levels
- VIX skew Δ: from `^SKEW` daily levels (Intrinio skew index is a documented proxy for 25-delta risk reversal; calibration to true RR is K29 debt, but the substitution is sanctioned)
- Momentum: from per-ticker `query_intrinio_stocks` over a rolling 252-day window

No LOCK-040-am-001 amendment is required; the factor set names are unchanged, only the sources are now Intrinio-sanctioned.

---

### Q — `query_intrinio` Deterministic Read Tool and Adjustment Math

**The sole read interface to the Intrinio lake is `query_intrinio`** at `src/optionsr/research/data/query_intrinio.py`. Quants and the advancement gate consume Intrinio data only through this tool; direct S3 access from strategy code is rejected by the gate.

**Public interface (v1):**

```python
def query_intrinio_stocks(
    symbols: list[str] | str,
    start: str, end: str,
    adjusted: bool = True,
    fields: list[str] | None = None,
) -> pd.DataFrame: ...

def query_intrinio_options(
    underlying: str,
    start: str, end: str,
    expiry_filter: callable | None = None,
    strike_filter: callable | None = None,
) -> pd.DataFrame: ...

def query_intrinio_index(
    symbol: str, start: str, end: str,
) -> pd.DataFrame: ...

def is_optionable(ticker: str, date: str) -> bool: ...

def query_intrinio_corp_actions(
    symbols: list[str] | str, start: str, end: str,
    kind: Literal["dividends", "splits", "both"] = "both",
) -> pd.DataFrame: ...
```

### Q.adjustment — Read-Time Adjustment Math (resolves B-1)

**Method:** chained back-adjustment with splits applied first, then cash dividends subtracted. The current epoch is **the most recent date in the dataset for that FIGI**, not the operator's run date — this guarantees reproducibility across runs.

**SPLIT_RATIO convention (operator-confirmed pre-ratification):** `SPLIT_RATIO` is the **price multiplier** applied on the ex-date. A 4-for-1 forward split has `SPLIT_RATIO = 0.25` (post-split price = pre-split price × 0.25). A 1-for-3 reverse split has `SPLIT_RATIO = 3.0`. (If operator verification reverses this convention pre-ratification, this paragraph is the single edit point and no other math changes.)

**Back-adjustment formula for a historical close `CLOSE(t)`:**

```
cumulative_split_factor(t) = ∏ SPLIT_RATIO(s)  for all s where s > t and SPLIT_RATIO(s) ≠ 1
cumulative_dividend(t)     = ∑ EX_DIV(s) × cumulative_split_factor(s)  for all s where s > t and EX_DIV(s) ≠ 0

adjusted_close(t) = CLOSE(t) × cumulative_split_factor(t) - cumulative_dividend(t)
```

The ex-date row itself is treated as **post-event** (i.e., the split or dividend factor at `s = t` is **not** included in the cumulative product for date `t`). All historical dates before `t` accumulate the factor.

**Dividend treatment:** **price-return method** (cash dividends subtracted from historical close). Total-return reinvestment is out of scope for LOCK-043; if a quant needs total-return series, they construct it from the price-return series and the dividends table.

**OHL adjustment:** for high, low, open, the multiplicative factor is applied; the additive dividend is applied uniformly to each (this is the standard simplification — exact dividend impact on intraday H/L cannot be reconstructed from EOD data).

**`adjusted=False` semantics:** returns raw `CLOSE`, `OPEN`, `HIGH`, `LOW`, `VOLUME` unmodified — for diagnostic and replication uses only.

**Live-substrate enforcement (resolves S1):** the advancement gate rejects any strategy whose code directly or indirectly imports `query_intrinio` in any module within the L1–L6 execution path (`src/optionsr/ladder/`). Research-only is enforced at the gate, not merely stated in prose. The gate's static-import check is itself an indicator-class artifact at `src/optionsr/gate/static_checks/no_intrinio_in_ladder_v1.py`.

---

### D — Live-Substrate Dormancy, D11/D12/D26 Amendments, S07 Restatement

**D11 amended.** Original: *"Massive bars lake (`s3://optionsrr-massive-bars-569016464204`) is the sole live data source."*

**Amended text (effective on ratification):**

> *"Massive bars lake (`s3://optionsrr-massive-bars-569016464204`) is the sanctioned live-trading data source; subscription is paused 2026-06-23 and the bucket is dormant pending operator resubscription. While dormant, the bucket is hash-pinned for ledger continuity; data is preserved and not deleted. No research or live operation may consume Massive data during the dormancy; the L1–L6 ladder remains wired to Massive at the code level, but no live trading runs are executed while the substrate is dormant. Reactivation requires an operator decision recorded as a §14.5 status-log entry; no new LOCK is required for reactivation provided the bucket contents and schema are unchanged."*

**D12 unchanged in spirit, extended in scope.** ORATS remains dormant exactly as D12 records. The dormancy-and-preservation doctrine now applies symmetrically to Massive.

**D26 amended (resolves B1 of governance review).** Original: *"LOCK-043 trigger is the Massive options + indices ingest event, not a date."*

**Amended text (effective on ratification):** *"LOCK-043 was triggered by the operator pivot to Intrinio-primary research substrate on 2026-06-23 for cost reasons. The original §7.8 wording ('Massive options + indices ingest event') is **superseded** and is preserved only as historical artifact in this amendment record. Any future Massive options + indices ingest event will trigger LOCK-044 or a LOCK-043 amendment, not a second activation of this LOCK."*

**S07 §7.8 restatement (resolves B2 of governance review).** Phase 2 of the substrate growth path is restated in the same ratification commit as:

> *"Phase 2 — LOCK-043 ratified 2026-06-23 via Intrinio pivot. Intrinio sanctioned as research-time substrate for stocks (immediate bulk CSV ingest), options (API rate-limited backfill), and index series (VIX/SPX/VVIX/SKEW). Massive bars lake dormant alongside ORATS. The original Phase 2 trigger (Massive options + indices arrival) is deferred indefinitely; if it occurs, it activates LOCK-044 or a LOCK-043 amendment."*

**S07 §7.10 restatement (resolves B2 of governance review).** Updated to:

> *"Massive bars lake dormant; ORATS bucket dormant; Intrinio lake operational as research-time substrate per LOCK-043; index series ingest enables full correlation-gate factor neutralization during dormancy."*

**S07 §7.6 single-writer table** receives three new entries (added in the same ratification commit):

| Artifact | Sole writer | Authority |
|---|---|---|
| `s3://optionsrr-intrinio-…/stocks/` and `corporate_actions/` | `scripts/backfill_intrinio_stocks.py` | LOCK-043 §I.stocks |
| `s3://optionsrr-intrinio-…/options/eod/` | `scripts/backfill_intrinio_options.py` | LOCK-043 §I.options |
| `s3://optionsrr-intrinio-…/index/eod/` | `scripts/backfill_intrinio_indices.py` | LOCK-043 §I.index |
| `agents/regime/state.json` | `scripts/compute_regime_state.py` | LOCK-043 §R |

### Dormancy-period gate operability (resolves B1, B6, S3 of quant review)

**Correlation gate behavior during dormancy:** with zero deployed strategies and zero live PnL, the pairwise correlation check in LOCK-040-am-001 §A3 is **vacuously satisfied** (no peers to correlate against). This is the operative rule until the first strategy passes the gate and reaches paper trading. The first deployment anchors the live PnL series, after which §A3's normal rules resume (rolling 63-day window with cold-start fallback at 21 days).

**Factor neutralization input set:** with §I.index sanctioning VIX and SKEW ingest, the §A3 factor set (SPX β, VIX level Δ, VIX skew Δ, momentum) is fully computable from Intrinio alone for the dormancy period. No §A3 amendment is required.

**Replacement candidate path (LOCK-040-am-001 §A4):** structurally inert during dormancy (no incumbents to replace). Activates automatically once the first strategy reaches paper trading.

**Consequence for the L1–L6 ladder:** the ladder code (PR #167 L4, PR #168 L1, PR #169 L2, PR #170 L5) remains in main. No code is removed or modified by LOCK-043. The ladder is dormant in the same sense as the buckets: built, manifest-pinned, idle. Wave β (PR-L3 Risk + PR-L6 Monitor) is paused per operator decision dated 2026-06-23; resumption is sequenced after LOCK-043 ratification and a first Intrinio-substrate strategy charter.

---

## Manifest entry and ratification commit checklist

Upon ratification, the same commit must:

1. Append to `optionsr_logs/decisions/lock_manifest.txt`:
   ```
   <sha256>  LOCK-043_intrinio_substrate_and_regime_service.md
   ```
2. Update `docs/master_plan/S07_substrate.md` §7.8 Phase 2 (text in §D above).
3. Update `docs/master_plan/S07_substrate.md` §7.10 (text in §D above).
4. Add the three sole-writer rows to `docs/master_plan/S07_substrate.md` §7.6 table.
5. Append new decisions D31–D35 to `docs/master_plan/S14_decisions_debt.md` §14.1.
6. Append new debt entries K19–K29 to `docs/master_plan/S14_decisions_debt.md` §14.2.
7. Append §14.5 status-log entry:
   ```
   | 2026-06-23 | LOCK-043 ratified (Intrinio pivot: stocks/options/index substrate + regime service + dormancy). | <sha> on main. Manifest entry 148. |
   ```

Any commit that fails to perform all seven actions is incomplete and must be rejected at PR review.

---

## What LOCK-043 does **not** change

- The runtime trading stack (LOCK-029 umbrella; L1–L6 ladder is unaffected at the code level — only the substrate it would have read is dormant).
- The per-quant operational charter from LOCK-040 (worktrees, branches, sign-offs, peer review).
- LOCK-040 amendment-001 (research governance: family mandates, hypothesis discipline, correlation gate **mechanism**, indicator library, six-stage promotion). The factor set in §A3 is unchanged (only its inputs are now Intrinio-sourced via §I.index). The hypothesis-file data-source field now accepts Intrinio entries.
- LOCK-041 (Quant Army worktree infrastructure). Write-scope grants are unchanged; quants consume Intrinio via `query_intrinio` like any other deterministic tool.
- LOCK-042 (Retire Guilds).
- The advancement gate's statistical bars (AUC, path-IC, DSR, Sharpe, PBO). Numeric thresholds are unchanged.
- D13 (predicate-only universe). The predicate definition is unchanged; LOCK-043.I.options merely activates the `optionable` sub-predicate once options ingest completes.

---

## New decision entries (additions to S14 §14.1)

| # | Decision | Justified in |
|---|---|---|
| D31 | Intrinio is the sanctioned research-time substrate at `s3://optionsrr-intrinio-569016464204` for stocks (immediate, from bulk CSV), options (immediate, via API backfill), and index series (VIX/SPX/VVIX/SKEW). | LOCK-043 §I.stocks, §I.options, §I.index |
| D32 | Platform regime classifier service writes to `agents/regime/state.json` on four axes (vol, gamma, trend, skew) with documented proxies for axes pending canonical input; proxy-citation rule operative in hypothesis files. | LOCK-043 §R |
| D33 | `query_intrinio` is the sole read interface for the Intrinio lake; the advancement gate rejects strategies that import `query_intrinio` inside `src/optionsr/ladder/`. | LOCK-043 §Q |
| D34 | Massive bars lake is dormant pending operator resubscription; symmetric treatment with ORATS dormancy. Reactivation requires only a §14.5 status-log entry, not a new LOCK. | LOCK-043 §D |
| D35 | `optionable_liquid` predicate activates on the trading day following the operator's §14.5 entry citing the first successful options ingest run that covered the full `liquid_priced` universe for ≥1 trading day. | LOCK-043 §I.options |

## New debt entries (additions to S14 §14.2)

| # | Debt | Why we take it | Trigger to address |
|---|---|---|---|
| K19 | Intrinio US Composite has survivorship bias for failure-mode delistings (SIVB absent). | Dataset is what we have; bias is gate-enforced in every affected memo. | Resubscription to Massive or addition of a delisted-equities supplement. |
| K20 | Pre-2021-01-24 `FIFTY_TWO_WEEK_HIGH/LOW` values reference Intrinio's pre-2020 history outside this dump; flagged via `fifty_two_week_external_dep=True`. Quant doctrine: drop flagged rows from any feature window requiring 52W values, or recompute 52W from in-dataset raw OHLC. | Recomputable from raw OHLC for any in-range date; flag makes the limit explicit. | Indefinite — chosen cost. |
| K21 | Gamma and skew regime axes use proxies (`vix_adjusted_breadth_v1`, `spy_put_call_oi_v1`) until canonical Intrinio inputs are sourced. | Regime conditioning is required by §A2; proxies are better than placeholder text. | First Intrinio options ingest completes; replace skew proxy with 25-delta RR derived from chains. |
| K22 | Intrinio options backfill is API-rate-limited (no bulk export). | Operator's current subscription tier is API-only. | Subscription upgrade or ORATS/Massive resubscription. |
| K23 | Yang-Zhang volatility indicator re-pinning against `query_intrinio` output. | Indicator library is substrate-agnostic by design; pinned tests reference fixed datasets. | **Before `compute_regime_state.py` runs for the first time on Intrinio** (gated by runtime guard). |
| K24 | Vol-regime (VIX 14/22, RV21 12%/20%) and trend-regime (ADX14 25) thresholds carried from practitioner defaults; no empirical calibration against the OptionsRR substrate. | Workable defaults; better than no values. | Before the first regime-gated backtest cites these thresholds as part of signal construction. |
| K25 | Spin-offs and cash mergers excluded from auto-extracted `corporate_actions/`; require operator entry in `overrides/manual_overrides.parquet`. | Heuristic detection cannot distinguish reliably; manual review is correct here. | First spin-off or M&A flagged in `requires_manual_review[]` of an ingest log. |
| K26 | GICS sector classifications not yet ingested; `_meta/sector_overrides/manual_sectors.parquet` is operator-maintained. | GICS licensing not yet procured; manual override covers the gate-enforcement need. | When GICS or an equivalent free classification is ingested. |
| K27 | `is_optionable` minimum chain viability threshold (20 strike-expiry rows with `OI > 0`) is provisional. | Better than the one-row default; calibration requires real options data. | After first full options backfill completes; calibrate against empirical chain liquidity. |
| K28 | `QA_MIN_OPTIONS_BACKFILL_TRADING_DAYS = 252` is provisional. | One annual IV cycle is a defensible starting point. | After first Q-A campaign runs; calibrate against empirical event counts. |
| K29 | CBOE `^SKEW` index is used as a proxy for VIX 25-delta risk reversal in the §A3 factor set. | The §SKEW index is documented as a skew proxy; full RR requires SPX options chain. | When Intrinio options backfill covers SPX for at least 252 trading days. |

---

## Open items deferred to subsequent decisions

- **LOCK-044 (provisional name):** any future live-trading substrate decision, whether resumption of Massive or migration to Intrinio's live tier. LOCK-043 explicitly preserves the optionality.
- **First Q-B strategy charter under LOCK-040 + LOCK-042:** queued after LOCK-043 ratifies, `compute_regime_state.py` produces its first `state.json` (gated by K23 completion), and `scripts/backfill_intrinio_stocks.py` completes a verified ingest run.
- **First Q-A strategy charter:** queued after `QA_MIN_OPTIONS_BACKFILL_TRADING_DAYS` is met (K28).

---

*Drafted 2026-06-23 by Computer under operator pivot directive. Adversarial-reviewed by three independent subagents; v2 incorporates all 12 blockers and 19 should-fix items. Awaiting operator ratification.*