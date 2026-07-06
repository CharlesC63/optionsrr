# PR-VolSell-Massive-Loader — Lead-Platform handoff

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Branch:** `feat/strategy-005-massive-ohlcv-loader`
**Depends on:** PR #87 (amendment 004 multi-knob bands + first four-metric verdict) merged on `main`
**Campaign:** Strategy 005 build follow-up (Vol-Sell PR-3.9 of N — read-side OHLCV loader to unblock L1 indicator wiring)
**Output:** Add a read-side Massive OHLCV loader mirroring the ORATS loader pattern (`src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py`). Reuses the existing `src/optionsr/ingest/massive/` package (LOCK-014 v2). Produces a tested, cached `load_massive_panel(tickers, start, end) -> pd.DataFrame` ready for L1 indicator consumption in the follow-up PR.

---

## Objective

PR #87 produced the first real four-metric verdict (AUC 0.4457 FAIL, path-IC -0.0389 FAIL) and identified the root cause: **9 of 10 meta features stubbed at 0.0 in `live_panel.py::_stub_l1_features_panel`**. The L1 indicator modules already exist (`src/optionsr/indicators/*.py`), but the indicators consume **daily equity OHLCV bars** — and the repo has the **ingest/write side** (`src/optionsr/ingest/massive/`, `scripts/backfill_massive.py`) but **no read-side loader**.

This PR adds the missing read-side loader. Scope is deliberately narrow:

- **In scope:** Read-side `load_massive_panel(tickers, start, end, *, cache_dir=...)` returning a MultiIndex `(trade_date, ticker)` DataFrame with OHLCV columns. Parquet cache. Reuses Massive ingest schemas + S3 paths. Tests. Verify S3 backfill coverage for the 23-ETF pilot universe + indices needed (e.g. `^VIX`) over Dec 2021 → May 2026.
- **Out of scope:** L1 indicator wiring into `live_panel.py` (that's the next PR — `PR-VolSell-L1-Indicators-Wire`). Universe expansion. New asset classes. Intraday data.

The deliverable is a clean, tested loader that the follow-up L1 wire PR can call as a one-liner.

---

## What already exists (reuse, don't reinvent)

- `src/optionsr/ingest/massive/__init__.py` — exposes `ASSET_CLASSES`, `get_schema`, `validate_dataframe`
- `src/optionsr/ingest/massive/schemas.py` — `AssetClassSchema` for `indices` + `equities`; shared OHLCV column set: `trade_date, ticker, open, high, low, close, volume, vwap, n_trades`
- `src/optionsr/ingest/massive/paths.py` — `parse_out_uri`, `iter_months`, `asset_prefix`; `CANONICAL_BUCKET = "optionsrr-data-569016464204"`; partition layout: `historical/massive/{asset_class}/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_{asset_class}_{YYYY-MM}.parquet`
- `src/optionsr/ingest/massive/pullers.py` — `pull_day_aggregates`, `resolve_massive_s3_creds`, `make_massive_s3_client`
- `scripts/backfill_massive.py` — write-side backfill driver (sole legal writer to the carve-out)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py` — **pattern reference**: subprocess/HTTP pull → parquet cache → MultiIndex DataFrame return

---

## Deliverables

### 1. Loader module

`src/optionsr/strategies/strategy_005_vrp_ic_index/massive_loader.py`

Public API:

```python
def load_massive_panel(
    tickers: Sequence[str],
    *,
    start: dt.date,
    end: dt.date,
    asset_class: str = "equities",          # "equities" | "indices"
    cache_dir: Path | None = Path("data/cache/massive"),
    s3_bucket: str = "optionsrr-data-569016464204",
    s3_prefix: str = "historical/massive",
) -> pd.DataFrame:
    """Load daily Massive OHLCV bars for a ticker set into a MultiIndex panel.

    Args:
        tickers: e.g. ["SPY", "QQQ", "IWM", ...]
        start: Inclusive first trade-date
        end: Inclusive last trade-date
        asset_class: "equities" (default) or "indices"
        cache_dir: Local parquet cache root; None disables caching
        s3_bucket: Source bucket (default canonical)
        s3_prefix: Source prefix under bucket (default LOCK-014 carve-out)

    Returns:
        DataFrame indexed by MultiIndex (trade_date, ticker), columns:
        open, high, low, close, volume, vwap, n_trades.
    """
```

Behavior:
1. Resolve (asset_class, ticker, year, month) partitions needed for [start, end].
2. For each partition, check local cache first: `<cache_dir>/<asset_class>/<TICKER>/yyyy=YYYY/mm=MM/<TICKER>_<asset_class>_<YYYY-MM>.parquet`. Reuse the path layout from `paths.py` — do NOT invent a new one.
3. On cache miss, fetch from S3 (`boto3` via `resolve_massive_s3_creds` + `make_massive_s3_client`).
4. Validate each pulled DataFrame via `validate_dataframe(df, asset_class)` — fail loud on schema violations.
5. Stitch all partitions; filter to [start, end]; set MultiIndex; sort.
6. Reindex onto full `(business_dates × tickers)` cartesian (use `pd.bdate_range`) so missing cells surface as NaN, not silent drops — same pattern as `orats_loader._ensure_orats_index_complete`.
7. Return.

Errors:
- Missing partition on S3 (404 NoSuchKey) → log warning, NaN-fill that partition's cells, continue. Aggregate missing-partition list → emit a single summary log line at end.
- Schema validation failure → raise (no silent corruption).
- Empty result → raise `RuntimeError("Massive loader returned empty panel; check S3 backfill coverage")`.

### 2. Backfill coverage verification

Before the loader is useful, S3 must actually have data. Add a small CLI script:

`scripts/strategy_005/verify_massive_coverage.py`

Usage:
```bash
.venv/bin/python scripts/strategy_005/verify_massive_coverage.py \
    --tickers SPY,QQQ,IWM,DIA,XLK,XLF,XLE,XLV,XLI,XLC,XLU,XLY,XLP,XLRE,XLB,SMH,XBI,KRE,ITB,IYR,XOP,GDX,ARKK \
    --start 2021-12-01 --end 2026-05-26 --asset-class equities
```

Output a per-ticker coverage table:
```
ticker  expected_months  found_months  missing_months  pct_coverage
SPY     54               54            0               100.0%
QQQ     54               53            1 (2022-03)     98.1%
...
```

If coverage <100% for any ticker, the script exits with a clear summary and prints the `scripts/backfill_massive.py` command needed to fill the gaps. **No automatic backfill from this PR** — that's a separate operator action requiring AWS creds in real Terminal.

If S3 has no Massive data at all for the carve-out, **STOP and report**. That's a separate question (Massive backfill never ran or carve-out was cleared); not a loader-PR problem.

### 3. Tests

`tests/strategies/test_strategy_005_massive_loader.py`

- Unit: cache-hit path returns DataFrame without S3 client invocation (use `monkeypatch` to fail-loud the S3 client).
- Unit: cache-miss path invokes S3 client with correct key.
- Unit: schema validation failure propagates.
- Unit: empty result raises.
- Unit: missing-partition (404) → NaN cells, no raise.
- Unit: MultiIndex reindexing fills missing (date, ticker) cells with NaN.
- Integration (skipped by default with `@pytest.mark.s3` marker): real S3 pull of one (ticker, month) cell — verifies live wire.
- Fixture: a synthetic OHLCV DataFrame matching the schema, used across unit tests.

### 4. Module wiring

- Update `src/optionsr/strategies/strategy_005_vrp_ic_index/__init__.py` if it re-exports loader symbols (mirror what `orats_loader.py` does there).
- No changes to `live_panel.py` or `extractors.py` (next PR's job).

### 5. Lock manifest

Pin new files:
- `src/optionsr/strategies/strategy_005_vrp_ic_index/massive_loader.py`
- `scripts/strategy_005/verify_massive_coverage.py`

Manifest grows ~71 → ~73. Verify with `shasum -c`.

### 6. PROGRESS.md update

Append entry:
- Read-side Massive loader added (LOCK-014 v2 conformant; reuses ingest schemas)
- Coverage verification script added; current backfill coverage snapshot for 23-ETF universe
- Unblocks PR-VolSell-L1-Indicators-Wire (next PR)
- Note: no S3 writes in this PR; loader is read-only

---

## Acceptance criteria

1. `load_massive_panel` implemented with the signature above.
2. Parquet cache layout matches the LOCK-014 v2 partition structure (reuse `paths.py`, do not invent).
3. Schema validation via `validate_dataframe` on every pulled partition.
4. MultiIndex reindexing onto `(business_dates × tickers)` cartesian.
5. Coverage verification script returns a per-ticker table; exits non-zero on incomplete coverage.
6. Unit tests cover: cache hit, cache miss, schema failure, empty result, missing partition, reindex correctness.
7. Full `pytest tests/` green except the same 5 pre-existing failures on `tests/scripts/test_compute_ship_metrics.py`.
8. `lock_manifest.txt` — all entries `shasum -c` verify; manifest grows by 2 new entries.
9. PR description includes:
   - File map (new modules)
   - Public API signature
   - Coverage script sample output for the 23-ETF universe
   - Statement of what's NOT in this PR (L1 wiring, write-side changes, universe expansion)
10. **`ORATS_BASE_URL` untouched.**
11. **No `Co-Authored-By: Claude` / `🤖 Generated with Claude Code` trailers.**
12. No charter / card YAML changes.
13. No LOCK contract or amendment record (LOCK-014 v2 already governs Massive carve-out; this PR is implementation only).
14. **No new equity-data source** — Massive is already-governed infra under LOCK-014. If S3 coverage turns out to be empty or thin, STOP and report. Do NOT introduce yfinance, alpaca, polygon, tiingo, etc.
15. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #87 merged.
2. Branch `feat/strategy-005-massive-ohlcv-loader`.
3. Read pattern reference: `src/optionsr/strategies/strategy_005_vrp_ic_index/orats_loader.py` end-to-end. Mirror its cache-then-fetch structure, parameter shape, and reindex pattern.
4. Read ingest contract: `src/optionsr/ingest/massive/{schemas.py, paths.py, pullers.py}`. Identify reusable functions.
5. Implement `massive_loader.py`. Commit:
   - `strategy-005: implement read-side Massive OHLCV loader (LOCK-014 v2)`
6. Implement coverage verification script. Commit:
   - `strategy-005: verify_massive_coverage.py — per-ticker backfill audit`
7. Add tests. Commit:
   - `strategy-005: tests for Massive loader (cache, schema, reindex, errors)`
8. Run `pytest tests/strategies/test_strategy_005_massive_loader.py -v` — confirm green.
9. Run full `pytest tests/` — confirm green except known 5 failures.
10. Run coverage verification on the 23-ETF universe + any indices that L1 indicators consume (e.g. `^VIX` if any indicator uses it):
    ```bash
    .venv/bin/python scripts/strategy_005/verify_massive_coverage.py \
        --tickers SPY,QQQ,IWM,DIA,XLK,XLF,XLE,XLV,XLI,XLC,XLU,XLY,XLP,XLRE,XLB,SMH,XBI,KRE,ITB,IYR,XOP,GDX,ARKK \
        --start 2021-12-01 --end 2026-05-26 --asset-class equities
    ```
    Capture output; include in PR description. If coverage incomplete, **report it but do NOT block the PR** — the PR ships the loader regardless; backfill gaps are a separate ops item the operator handles in real Terminal with AWS creds.
11. Re-pin `lock_manifest.txt`. Commit:
    - `LOCK-014 lock_manifest re-pin — Massive loader + coverage script`
12. Update `PROGRESS.md`. Commit:
    - `strategy-005: PROGRESS.md — Vol-Sell PR-3.9 (Massive OHLCV loader)`
13. Pre-flight: trailer check.
14. Push branch.
15. `gh pr create --draft --title "PR-VolSell-Massive-Loader: read-side OHLCV loader (LOCK-014 v2) — unblocks L1 indicator wire"`.
16. Monitor CI. All 9 green required.
17. Report PR URL + coverage summary table. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No NEW LOCK contract; no LOCK-014 amendment (existing carve-out governance is sufficient)
- No charter or card YAML edits
- `config/ship_rule.yaml` untouched
- Pre-existing ~50-file formatter drift on `main` left alone
- ORATS exclusively for options data; `ORATS_BASE_URL` untouched
- **No new equity-data source.** Massive is the only OHLCV path; if S3 coverage is empty, STOP and report — do not introduce a substitute.
- The "advancement gate" / "LOCK-018 gate" language replaces the 8-letter forbidden word
- Pre-existing 5 test failures on `tests/scripts/test_compute_ship_metrics.py` left alone

---

## Operator-action callouts (NOT for Lead, but flag in PR description)

1. **AWS creds.** Loader reads from `s3://optionsrr-data-569016464204/`. Lead's sandbox doesn't have AWS creds; the loader's S3 path will not exercise in CI. Coverage verification script must run in real Terminal with creds. Lead can implement and unit-test the loader; **operator runs the live coverage check**.
2. **If coverage incomplete:** Operator runs `scripts/backfill_massive.py` in real Terminal — outside the scope of this PR.
3. **Cache pre-warming.** First L1 wire run will trigger S3 pulls. To pre-warm, operator can run a loader script for the 23-ETF universe before PR-VolSell-L1-Indicators-Wire — optional.

---

## Notes for the follow-up PR (PR-VolSell-L1-Indicators-Wire)

This loader makes the next PR a clean implementation diff:
```python
# In live_panel.py:
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import load_massive_panel

def build_live_feature_panel(tickers, start, end, *, cache_dir=...):
    orats_summaries, orats_ivrank = load_orats_panel(...)
    ohlcv = load_massive_panel(tickers, start=start - timedelta(days=400), end=end)  # warmup
    gex_panel = _stub_gex_panel(orats_summaries.index)
    l1_features_panel = _build_l1_features_panel(orats_summaries.index, ohlcv=ohlcv)
    return build_feature_panel(orats_summaries, orats_ivrank, gex_panel, l1_features_panel)
```

400-day warmup is conservative for long-window indicators (e.g. 200-day SMA). The L1 wire PR will refine the warmup window based on actual indicator requirements.
