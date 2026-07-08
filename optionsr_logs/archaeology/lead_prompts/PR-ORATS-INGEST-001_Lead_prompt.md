# PR-ORATS-INGEST-001 — Lead prompt (M1.5)

**Branch**: `m15/orats-ingest`
**Base**: `main@fd25778` (M1.4 PR-ORATS-LIB-001 merged 2026-06-29)
**Owner**: fugu via codex CLI (read-only on `optionsr_logs/decisions/**` and `LOCK-*.md` per D40 — operator-only-write)
**Operator commit policy**: ALL commits performed by operator at terminal. NO `Co-Authored-By: Claude`. NO `🤖 Generated with Claude Code` trailer. NO `-S` GPG signing (broken — use `-c commit.gpgSign=false`).

---

## §1. Mission

Build the ORATS Strikes transcode + daily ingest pipeline per LOCK-045 §4 + §5, ratified 2026-06-26 at `81bc4fe`. Two new sole-writer scripts plus a canonical expiry calendar library. Reads from `s3://optionsrr-research-lake/orats-strikes/raw/`, writes per-ticker per-year Snappy Parquet under `s3://optionsrr-research-lake/orats-strikes/by-ticker/{TICKER}/{YYYY}.parquet`. Idempotent. Schema-validated. K42-compliant.

**NOT IN SCOPE (HALT if you find yourself doing any of these):**
- ❌ Derived 8 LOCK-045 §6.2 helpers (`iv30d`, `iv60d`, `iv90d`, `or_fcst_20d`, `slope`, `deriv`, `contango`, `iv_rank_1y`) — deferred to M1.6
- ❌ Any changes to `src/optionsr/data/query_lake.py` — M1.4-locked surface, do not touch
- ❌ Replacing the §14.5 Phase 2 placeholder golden record Parquet — that is an M1.6 deliverable
- ❌ Mac mini launchd daemon or `scripts/sync_lake_cache.py` — M1.5.5
- ❌ Touching the `_manifests/orats-strikes-raw.sha256` writer (lives in `upload_orats_bulk.py`, already shipped at PR #174)
- ❌ Any LOCK-045 amendment, any LOCK-*.md edit, any `optionsr_logs/decisions/**` edit
- ❌ Any cache-layer logic — your transcode reads ONLY from S3 raw/, writes ONLY to S3 by-ticker/

---

## §2. Verified ground truth (assume nothing — these are checked facts)

### §2.1 Source data
- Location: `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` (verified 2026-06-29 00:27 EDT)
- Layout: `YYYY/ORATS_SMV_Strikes_YYYYMMDD.zip`
- Year coverage: **2007 through 2026** (latest: 2026-06-24, 4 trading days ago)
- Total: **4,903 zips**, **169 GB**
- Each zip contains: one CSV `ORATS_SMV_Strikes_YYYYMMDD.csv` (~320 MB uncompressed recent days)
- Schema: **39 columns** — see §2.4 below
- Tickers per day: ~5,931 unique (recent sample 2026-06-24)
- Row granularity: ONE row per `(ticker, expirDate, strike)` — both call and put fields in the same row

### §2.2 S3 destination (verified live 2026-06-29 00:51 EDT)
- Bucket: **`optionsrr-research-lake`** (us-east-1) — created via `upload_orats_bulk.py` preflight 2026-06-29 00:51:21
- Versioning: **Enabled** (LOCK-045 §3 compliant; applied by script preflight, NOT a separate step)
- Public Access Block: **all four flags true** (BlockPublicAcls, IgnorePublicAcls, BlockPublicPolicy, RestrictPublicBuckets)
- Default encryption: **SSE-S3 (AES256)** — bucket-default, applied by preflight
- Storage tier: **per-object** via `StorageClass='INTELLIGENT_TIERING'` at each PutObject call (K42 Path A — no bucket-wide lifecycle policy)
- Raw prefix (READ): **`orats-strikes/raw/ORATS_SMV_Strikes_YYYYMMDD.zip`**
- Transcoded prefix (WRITE): **`orats-strikes/by-ticker/{TICKER}/{YYYY}.parquet`** — LOCK-045 §4.1 verbatim, flat (NO `year=YYYY` Hive segment, NO filename prefix)
- Provenance manifest (WRITE): **`_manifests/orats-strikes-parquet.sha256`** (LOCK-045 §4.1)
- Source-zip provenance: `upload_orats_bulk.py` stamps `x-amz-meta-orats_source_sha256` on each uploaded zip. You MAY read this via HeadObject to skip re-hashing during transcode (optimization; not required for correctness).

### §2.3 K42 storage doctrine (mandatory)
- Every `PutObject` for `.parquet` MUST set `StorageClass='INTELLIGENT_TIERING'` at write time
- Manifest `PutObject` (`_manifests/orats-strikes-parquet.sha256`) stays in default Standard tier
- Lifecycle policy does NOT auto-assign tier — writers do it explicitly
- Reference pattern: `scripts/backfill_massive_bars.py` (M1.1, merged 2026-06-26)

### §2.4 ORATS Strikes CSV schema (39 fields, verified from `ORATS_SMV_Strikes_20260624.csv`)

```
ticker, cOpra, pOpra, stkPx, expirDate, yte, strike,
cVolu, cOi, pVolu, pOi,
cBidPx, cValue, cAskPx, pBidPx, pValue, pAskPx,
cBidIv, cMidIv, cAskIv, smoothSmvVol, pBidIv, pMidIv, pAskIv,
iRate, divRate, residualRateData,
delta, gamma, theta, vega, rho, phi, driftlessTheta,
extVol, extCTheo, extPTheo, spot_px, trade_date
```

**Date fields** (string in CSV, both M/D/YYYY format with no leading zeros — e.g. `7/17/2026`, `6/24/2026`):
- `expirDate` — expiration
- `trade_date` — snapshot date

**Numeric peculiarities to handle:**
- Scientific notation present (e.g. `1.1002835562102704e-17`, `0.000000000000038452544642332553`) — pandas read should preserve as float64
- Some volume/OI columns may be 0 (integers); ensure consistent dtype
- `cOpra` / `pOpra` are OPRA symbol strings (e.g. `A260717C00060000`, `A260717P00060000`)

### §2.5 LOCK-045 §5.2 transcode contract (verbatim, mandatory)
1. **Idempotent** — re-running on same source zip produces byte-identical Parquet (pinned compression level, deterministic row ordering, NO timestamp metadata in Parquet footer)
2. **Schema-validated** — 39-field schema enforced; any deviation → CI red
3. **Sorted** — rows sorted by `(ticker, trade_date, expirDate, strike)` for predictable row-group pruning (4-field sort, ticker first)
4. **Provenance-stamped** — source-zip SHA256 embedded in Parquet key-value metadata under key `orats_source_sha256`
5. **Snappy-compressed**

### §2.6 LOCK-045 §8 allowlist update (mandatory CI test additions)
`tests/test_lake_access_allowlist.py` (M1.4) currently allowlists:
- `src/optionsr/data/query_lake.py`
- (Plus 5 BASELINE_PREEXISTING grandfathered S3 callers)

**M1.5 must add** these new authorized writers to the allowlist:
- `scripts/transcode_orats_to_parquet.py`
- `scripts/orats_daily_ingest.py`

Update both `tests/test_lake_access_allowlist.py` and `tests/governance/test_lake_access_allowlist.py` if both exist; verify they aren't duplicates first.

---

## §3. Deliverable inventory

### §3.1 New files

```
src/optionsr/ingest/orats/
├── config.py             — LakeConfig dataclass + load_config (mirror massive_bars/config.py)
├── transcode.py          — Core transcode library (zip → DataFrame → Parquet bytes); pure functions, no I/O side effects
├── ingest.py             — Orchestrator (S3 reader → transcode → S3 writer + manifest); mirror massive_bars/ingest.py shape
├── paths.py              — Path/prefix constants + key construction (mirror massive_bars/paths.py)
├── schemas.py            — ORATS strikes 39-field pyarrow schema + validation (extend existing schemas.py if compatible; otherwise add new symbol)
└── expiry_calendar.py    — Canonical expiry calendar (SPX/SPY/QQQ monthly third-Friday + weekly Mon/Wed/Fri + EOM); holiday-aware via pandas market calendar

scripts/
├── transcode_orats_to_parquet.py — Operator/CI entry point for bulk + per-date transcode
└── orats_daily_ingest.py         — Daily wrapper: download yesterday's zip from S3 raw/, transcode, upload, manifest

tests/
├── test_orats_transcode_unit.py     — Per-function unit tests (csv parsing, schema validation, sort order, idempotency hash)
├── test_orats_transcode_golden.py   — Golden-record test: ticker 'A' from 2007-01-03 → fixed Parquet bytes hash
├── test_orats_daily_ingest_unit.py  — Daily ingest unit tests (S3 mock, exit codes, dead-letter)
├── test_orats_expiry_calendar.py    — Expiry calendar tests (third-Friday, holiday substitution, weekly schedule)
└── fixtures/orats/
    └── sample_strikes_A_20070103.csv  — Tiny ticker-A-only slice from real 2007-01-03 zip (~50 rows, hand-curated)
```

### §3.2 Modified files

```
src/optionsr/ingest/orats/__init__.py — export the new public symbols
tests/test_lake_access_allowlist.py    — add new allowlist entries (see §2.6)
tests/governance/test_lake_access_allowlist.py — same, if separate file
```

### §3.3 EXPLICITLY untouched files (changing these is auto-HALT)

```
src/optionsr/data/query_lake.py
src/optionsr/data/__init__.py
tests/test_query_lake_unit.py
tests/test_query_lake_golden_record.py
tests/golden/query_lake_reference.parquet
tests/fixtures/lake/_build_synthetic_lake.py
scripts/upload_orats_bulk.py
docs/master_plan/MASTER_PLAN_v2.md
optionsr_logs/decisions/**
LOCK-*.md
```

---

## §4. Architecture spec

### §4.1 `transcode.py` — pure functions

```python
def csv_bytes_to_dataframe(csv_bytes: bytes) -> pd.DataFrame:
    """Parse one ORATS Strikes CSV into a typed DataFrame. Enforces dtype map."""

def dataframe_to_parquet_bytes(df: pd.DataFrame, source_sha256: str) -> bytes:
    """Sort by (ticker, trade_date, expirDate, strike), write Snappy Parquet
    with `orats_source_sha256` in key-value metadata, no timestamp footer.
    Returns deterministic bytes (idempotency requirement)."""

def split_dataframe_by_ticker_year(df: pd.DataFrame) -> dict[tuple[str, int], pd.DataFrame]:
    """Group by (ticker, year-of-trade_date). One zip's CSV spans only ONE
    trade_date so year is constant per zip — but split by ticker for write."""

ORATS_STRIKES_SCHEMA: pyarrow.Schema  # the 39-field schema, version-pinned
```

### §4.2 `ingest.py` — orchestrator

```python
@dataclass
class TranscodeReport:
    zip_keys_processed: list[str]
    tickers_written: int
    partitions_written: int
    partitions_unchanged: int
    bytes_written: int
    rows_total: int

def transcode_one_day(s3_zip_key: str, config: LakeConfig, dest_client) -> TranscodeReport:
    """1. GET zip from S3 raw/
    2. Compute source SHA256 (or read from object metadata if upload_orats_bulk stamped it)
    3. Unzip → CSV bytes → DataFrame
    4. Split by (ticker, year) — exactly one year per zip
    5. For each ticker: read existing partition if exists, append/replace this trade_date's rows,
       sort, write byte-identical-on-rerun Parquet, skip if hash matches existing
    6. Update _manifests/orats-strikes-parquet.sha256
    Return TranscodeReport."""

def transcode_date_range(start: date, end: date, config: LakeConfig, dest_client) -> TranscodeReport:
    """Iterate trading days, call transcode_one_day per date.
    Resumable via _ingest_state/orats-strikes/year=YYYY/done markers."""
```

**Append-vs-overwrite idempotency strategy**:
The existing partition `{TICKER}/{YYYY}.parquet` accumulates 252-ish trade_dates per ticker per year. Re-running transcode for one date inside that year must produce byte-identical output. Two valid approaches:

1. **Read-modify-write**: GET existing parquet, replace rows where `trade_date == this_date`, sort, PUT
2. **Full-year rebuild from S3 raw/**: list all zips for that year, transcode all in one pass

Choose **(1) read-modify-write** for daily ingest; **(2) full-year rebuild** as an explicit `--rebuild-year YYYY` flag for the bulk-transcode path. Both must produce byte-identical results for the same input set — verify via a unit test.

### §4.3 `paths.py`

```python
RAW_PREFIX = "orats-strikes/raw"
BYTICKER_PREFIX = "orats-strikes/by-ticker"
MANIFEST_RELKEY = "_manifests/orats-strikes-parquet.sha256"
INGEST_STATE_PREFIX = "_ingest_state/orats-strikes"  # internal markers, outside by-ticker/

def raw_key(trade_date: date) -> str:
    return f"{RAW_PREFIX}/ORATS_SMV_Strikes_{trade_date:%Y%m%d}.zip"

def byticker_key(ticker: str, year: int) -> str:
    return f"{BYTICKER_PREFIX}/{ticker}/{year}.parquet"
```

### §4.4 `expiry_calendar.py`

Hardcoded business-day rules using `pandas.tseries.offsets` + a US-market-holidays calendar (use `pandas_market_calendars` if available, else `pandas.tseries.holiday.USFederalHolidayCalendar`). Provide:

```python
def standard_monthly_expiries(year: int) -> list[date]:
    """Third Friday of each month, shifted to Thursday if Friday is a market holiday."""

def weekly_expiries(year: int) -> list[date]:
    """Mon/Wed/Fri SPX/SPY/QQQ weeklies (skip dates that coincide with monthly)."""

def end_of_month_expiries(year: int) -> list[date]:
    """Last trading day of each month."""

def all_expiries(year: int, symbol: str = "SPY") -> list[date]:
    """Union of the three above, deduped + sorted."""

def is_expiry(trade_date: date, expiry_date: date, symbol: str = "SPY") -> bool:
    """Check membership."""
```

**No CBOE/OCC HTTP calls.** Pure local computation. M1.6+ may upgrade.

### §4.5 `transcode_orats_to_parquet.py` — operator CLI

```
usage: transcode_orats_to_parquet.py [-h] (--date YYYY-MM-DD | --start YYYY-MM-DD --end YYYY-MM-DD | --rebuild-year YYYY)
                                       [--smoke] [--local-root PATH] [--dry-run] [--yes]

  --date            Single trading day
  --start --end     Inclusive date range
  --rebuild-year    Full-year rebuild from raw/ (idempotent)
  --smoke           Use synthetic 50-row fixture; --local-root mandatory
  --local-root      Write to file:// lake instead of s3:// (for smoke/dev)
  --dry-run         List what would be transcoded; no writes
  --yes             Required for any S3 write (operator confirmation)
```

Examples in docstring (mirror `backfill_massive_bars.py`).

### §4.6 `orats_daily_ingest.py` — launchd-friendly daily wrapper

```
usage: orats_daily_ingest.py [-h] [--for-date YYYY-MM-DD] [--retries N]

Default behavior:
  1. Determine yesterday's trading date (US/Eastern, skip weekends/holidays via expiry_calendar)
  2. Check S3 raw/ for ORATS_SMV_Strikes_YYYYMMDD.zip exists
  3. If exists: transcode_one_day. Exit 0 on success.
  4. If missing: log + exit 2 (data not yet posted by ORATS — mini retries via launchd later)
  5. On transcode failure: write traceback to s3://.../_failed/orats-strikes/YYYYMMDD/{timestamp}.log, exit 1

Exit codes (for launchd):
  0   success
  1   transcode error (already dead-lettered; mini should alert operator)
  2   source zip not yet available (transient; mini retries)
  3   misconfiguration (no AWS creds, etc. — alert operator)
```

NOT in scope for M1.5: the launchd plist itself, the mini-side scheduling, the alerting webhook. Just the script with clean exit codes.

---

## §5. Idempotency contract — make this provable

For ANY (date, ticker) combination, running transcode N times produces byte-identical Parquet output. Tests must verify:

1. `dataframe_to_parquet_bytes(df, sha) == dataframe_to_parquet_bytes(df, sha)` — pure-function determinism
2. `transcode_one_day(key, ...).bytes_written == 0` on second run with no new data
3. SHA256 of the resulting Parquet object in S3 is stable across reruns
4. `--rebuild-year YYYY` followed by `--date YYYY-MM-DD` for any date in YYYY produces identical bytes to `--rebuild-year` alone

**Determinism levers** (must be set explicitly):
- Sort: `(ticker, trade_date, expirDate, strike)` — 4-field stable sort
- pyarrow `pq.write_table(use_dictionary=True, compression='snappy', compression_level=None, store_schema=True, write_statistics=True)` — same options every time
- pandas Categorical → pyarrow Dictionary mapping must be deterministic (use sorted categories)
- NO Parquet `creator` metadata stamp with pyarrow/pandas version (suppress via `version='2.6'` + explicit schema)
- Set `pa.Table.from_pandas(..., preserve_index=False)` always
- No timestamp metadata in footer

---

## §6. Schema strictness

`schemas.py` defines `ORATS_STRIKES_SCHEMA` as a `pyarrow.Schema` with explicit types. Field-by-field:

```python
ORATS_STRIKES_SCHEMA = pa.schema([
    pa.field("ticker", pa.string(), nullable=False),
    pa.field("cOpra", pa.string(), nullable=True),
    pa.field("pOpra", pa.string(), nullable=True),
    pa.field("stkPx", pa.float64(), nullable=False),
    pa.field("expirDate", pa.date32(), nullable=False),
    pa.field("yte", pa.float64(), nullable=False),
    pa.field("strike", pa.float64(), nullable=False),
    pa.field("cVolu", pa.int64(), nullable=False),
    pa.field("cOi", pa.int64(), nullable=False),
    pa.field("pVolu", pa.int64(), nullable=False),
    pa.field("pOi", pa.int64(), nullable=False),
    pa.field("cBidPx", pa.float64(), nullable=False),
    pa.field("cValue", pa.float64(), nullable=False),
    pa.field("cAskPx", pa.float64(), nullable=False),
    pa.field("pBidPx", pa.float64(), nullable=False),
    pa.field("pValue", pa.float64(), nullable=False),
    pa.field("pAskPx", pa.float64(), nullable=False),
    pa.field("cBidIv", pa.float64(), nullable=False),
    pa.field("cMidIv", pa.float64(), nullable=False),
    pa.field("cAskIv", pa.float64(), nullable=False),
    pa.field("smoothSmvVol", pa.float64(), nullable=False),
    pa.field("pBidIv", pa.float64(), nullable=False),
    pa.field("pMidIv", pa.float64(), nullable=False),
    pa.field("pAskIv", pa.float64(), nullable=False),
    pa.field("iRate", pa.float64(), nullable=False),
    pa.field("divRate", pa.float64(), nullable=False),
    pa.field("residualRateData", pa.float64(), nullable=False),
    pa.field("delta", pa.float64(), nullable=False),
    pa.field("gamma", pa.float64(), nullable=False),
    pa.field("theta", pa.float64(), nullable=False),
    pa.field("vega", pa.float64(), nullable=False),
    pa.field("rho", pa.float64(), nullable=False),
    pa.field("phi", pa.float64(), nullable=False),
    pa.field("driftlessTheta", pa.float64(), nullable=False),
    pa.field("extVol", pa.float64(), nullable=False),
    pa.field("extCTheo", pa.float64(), nullable=False),
    pa.field("extPTheo", pa.float64(), nullable=False),
    pa.field("spot_px", pa.float64(), nullable=False),
    pa.field("trade_date", pa.date32(), nullable=False),
])
```

**If you parse a real ORATS zip and discover any column violates `nullable=False`, HALT** and report the discovery (it's a real data condition, not a bug — but it needs an explicit doctrine decision before relaxing the schema).

**Date parsing**: ORATS uses `M/D/YYYY` format with no leading zeros (e.g. `7/17/2026`). Use `pd.to_datetime(s, format='%m/%d/%Y').dt.date` or equivalent. Verify on the 2007-01-03 zip during development.

---

## §7. Test strategy

### §7.1 Unit tests (`test_orats_transcode_unit.py`)

- `test_csv_bytes_to_dataframe_schema()` — parsed dtypes match `ORATS_STRIKES_SCHEMA`
- `test_csv_bytes_to_dataframe_date_parsing()` — `M/D/YYYY` parsed correctly (verify on `7/17/2026` → `date(2026, 7, 17)`)
- `test_dataframe_to_parquet_bytes_deterministic()` — same input → same bytes (run 5 times, assert all equal)
- `test_dataframe_to_parquet_bytes_provenance()` — source SHA256 present in Parquet metadata
- `test_split_by_ticker_year()` — N tickers in input → N output groups, year correct
- `test_sort_order()` — output rows obey `(ticker, trade_date, expirDate, strike)` sort

### §7.2 Golden-record test (`test_orats_transcode_golden.py`)

Use `tests/fixtures/orats/sample_strikes_A_20070103.csv` (a ~50-row hand-curated slice of ticker 'A' from 2007-01-03). Transcode it. Assert:
- Output Parquet bytes SHA256 matches a pinned constant (compute once, hardcode)
- All 39 fields present
- Row count matches expected
- Source SHA256 metadata stamped correctly

**Generate this fixture**: dispatch the operator to unzip `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/2007/ORATS_SMV_Strikes_20070103.zip`, grep for `^A,` lines, take the first 50, paste to `tests/fixtures/orats/sample_strikes_A_20070103.csv` with the header. Capture the resulting Parquet SHA in the test.

### §7.3 Daily ingest tests (`test_orats_daily_ingest_unit.py`)

Use `moto` or `botocore.stub.Stubber` for S3 mocking.
- Source-zip-exists path → exit 0
- Source-zip-missing path → exit 2, no writes
- Transcode-exception path → exit 1, dead-letter written to `_failed/`
- AWS-creds-missing path → exit 3

### §7.4 Expiry calendar tests (`test_orats_expiry_calendar.py`)

- Third-Friday of 2026-07 = 2026-07-17 (known)
- Good Friday 2026 = 2026-04-03; if it's a Friday and would be expiry → check substitution behavior (ORATS practice is Thursday before)
- 2026 weekly schedule has Mon/Wed/Fri for SPX/SPY/QQQ — at least 100 expiries in a year
- No overlap between standard-monthly and weekly (the third-Friday weekly IS the monthly)

### §7.5 Allowlist tests (modify `tests/test_lake_access_allowlist.py` and `tests/governance/test_lake_access_allowlist.py`)

Add to the allowlist:
- `scripts/transcode_orats_to_parquet.py`
- `scripts/orats_daily_ingest.py`

The "no new S3 caller outside allowlist" test should pass with these additions.

### §7.6 NOT required (out of scope)

- ❌ Integration test against real S3 raw/ (no AWS creds in CI; smoke-mode + moto are sufficient)
- ❌ Tests against the 169 GB bulk
- ❌ End-to-end daily ingest with real ORATS daily delivery

---

## §8. CI gates (must pass before operator merge)

All 19 PR-CI-GUARDS-001 checks (from PR #181) plus:

1. `pytest tests/test_orats_transcode_unit.py -v` — all green
2. `pytest tests/test_orats_transcode_golden.py -v` — golden bytes match
3. `pytest tests/test_orats_daily_ingest_unit.py -v` — all green
4. `pytest tests/test_orats_expiry_calendar.py -v` — all green
5. `pytest tests/test_lake_access_allowlist.py -v` — 3 tests pass with new entries
6. `pytest tests/governance/test_lake_access_allowlist.py -v` (if separate) — same
7. `ruff check src/optionsr/ingest/orats/ scripts/transcode_orats_to_parquet.py scripts/orats_daily_ingest.py` — no issues
8. `ruff format --check` on same paths — formatted
9. `mypy src/optionsr/ingest/orats/` — type-clean
10. `import_linter` — no LOCK-007 layer violations
11. `ship-rule` — no banned promo word in commit message; promo→"advancement gate"
12. Full pytest suite green (per M1.4 lesson L10, CI auto-loads pythonpath)

---

## §9. Operator verify gates — exact commands you will run before merge

You MUST run each gate and report PASS/FAIL with output excerpt. HALT on any FAIL.

```bash
# Gate 1: Unit tests
cd ~/Documents/Projects/optionsrr
PYTHONPATH=src .venv/bin/python -m pytest tests/test_orats_transcode_unit.py -v 2>&1 | tail -20

# Gate 2: Golden record
PYTHONPATH=src .venv/bin/python -m pytest tests/test_orats_transcode_golden.py -v 2>&1 | tail -20

# Gate 3: Daily ingest tests
PYTHONPATH=src .venv/bin/python -m pytest tests/test_orats_daily_ingest_unit.py -v 2>&1 | tail -20

# Gate 4: Expiry calendar tests
PYTHONPATH=src .venv/bin/python -m pytest tests/test_orats_expiry_calendar.py -v 2>&1 | tail -20

# Gate 5: Allowlist (must show 3 passed, no new violations)
PYTHONPATH=src .venv/bin/python -m pytest tests/test_lake_access_allowlist.py tests/governance/test_lake_access_allowlist.py -v 2>&1 | tail -30

# Gate 6: Idempotency proof (run transcode twice, byte-compare)
PYTHONPATH=src .venv/bin/python -c "
from optionsr.ingest.orats.transcode import csv_bytes_to_dataframe, dataframe_to_parquet_bytes
import hashlib
with open('tests/fixtures/orats/sample_strikes_A_20070103.csv', 'rb') as f:
    csv = f.read()
df = csv_bytes_to_dataframe(csv)
src_sha = hashlib.sha256(csv).hexdigest()
b1 = dataframe_to_parquet_bytes(df, src_sha)
b2 = dataframe_to_parquet_bytes(df, src_sha)
b3 = dataframe_to_parquet_bytes(df, src_sha)
assert b1 == b2 == b3, 'NONDETERMINISTIC'
print(f'OK: deterministic; {len(b1)} bytes; sha256={hashlib.sha256(b1).hexdigest()[:16]}...')
"

# Gate 7: Schema enforcement (deliberately bad input must raise)
PYTHONPATH=src .venv/bin/python -c "
from optionsr.ingest.orats.transcode import csv_bytes_to_dataframe
try:
    csv_bytes_to_dataframe(b'ticker,wrong_columns\nA,1')
    print('FAIL: did not raise on bad schema')
except (ValueError, KeyError, AssertionError) as e:
    print(f'OK: raises on bad schema: {type(e).__name__}: {e}')
"

# Gate 8: query_lake.py untouched (M1.4 surface frozen)
git diff main -- src/optionsr/data/query_lake.py
# Must show NO output

# Gate 9: Ruff
.venv/bin/ruff check src/optionsr/ingest/orats/ scripts/transcode_orats_to_parquet.py scripts/orats_daily_ingest.py 2>&1
.venv/bin/ruff format --check src/optionsr/ingest/orats/ scripts/transcode_orats_to_parquet.py scripts/orats_daily_ingest.py 2>&1

# Gate 10: mypy
PYTHONPATH=src .venv/bin/python -m mypy src/optionsr/ingest/orats/ 2>&1 | tail -10

# Gate 11: import_linter
PYTHONPATH=src .venv/bin/python -m importlinter --config pyproject.toml 2>&1 | tail -10

# Gate 12: Full suite (per L10, this must be green in CI even if local has subprocess-env issues)
PYTHONPATH=src .venv/bin/python -m pytest -q 2>&1 | tail -20

# Gate 13: Smoke mode against local file:// lake (no AWS creds needed)
PYTHONPATH=src .venv/bin/python scripts/transcode_orats_to_parquet.py --smoke --local-root /tmp/orats_smoke --yes 2>&1 | tail -10
ls -la /tmp/orats_smoke/orats-strikes/by-ticker/A/ 2>&1
```

---

## §10. HALT triggers (mandatory — return control to operator if ANY)

1. Real ORATS zip parsing reveals nullable columns where schema says non-null
2. Date format is NOT `M/D/YYYY` (e.g. ISO 8601 or different)
3. CSV has more or fewer than 39 columns
4. `pyarrow.parquet.write_table` produces non-deterministic bytes across runs even with all determinism levers set
5. Any required tool/library is missing from the project's `pyproject.toml` (e.g. `pandas_market_calendars` if you decide to use it — add to deps)
6. You find yourself wanting to touch any file in §3.3 (untouched list)
7. The LOCK-045 §8 allowlist test fails after your additions and you can't see why
8. You find a real bug in `upload_orats_bulk.py` — flag it, do not fix it (M1.5 scope is read-only on that script)
9. The §14.5 entry or any LOCK-045 amendment becomes necessary — operator decides, not you
10. Anything contradicts §2 verified facts — surface the contradiction, do not silently work around it

---

## §11. Commit message template (operator will use)

```
feat(ingest): M1.5 PR-ORATS-INGEST-001 — ORATS Strikes transcode + daily ingest per LOCK-045 §4/§5

Implements LOCK-045 §4 + §5 ORATS Strikes ingest pipeline. Closes M1.5.

Implementation:
- src/optionsr/ingest/orats/transcode.py — pure transcode functions (CSV → DataFrame → deterministic Snappy Parquet)
- src/optionsr/ingest/orats/ingest.py — orchestrator (S3 raw/ → transcode → S3 by-ticker/ + manifest)
- src/optionsr/ingest/orats/paths.py — LOCK-045 §4.1 prefix constants + key builders
- src/optionsr/ingest/orats/schemas.py — 39-field pyarrow schema, version-pinned
- src/optionsr/ingest/orats/expiry_calendar.py — canonical SPX/SPY/QQQ expiry rules
- scripts/transcode_orats_to_parquet.py — operator CLI (bulk + per-date + rebuild-year)
- scripts/orats_daily_ingest.py — launchd-friendly daily wrapper with clean exit codes

LOCK-045 §5.2 contract:
1. Idempotent — byte-identical Parquet across reruns
2. Schema-validated — 39-field pyarrow schema, no relaxation
3. Sorted — (ticker, trade_date, expirDate, strike)
4. Provenance — orats_source_sha256 in Parquet key-value metadata
5. Snappy-compressed
6. K42 Path A — StorageClass=INTELLIGENT_TIERING at PutObject time

CI allowlist additions (LOCK-045 §8 / D44):
- scripts/transcode_orats_to_parquet.py
- scripts/orats_daily_ingest.py

Tests (N passed, M skipped):
- test_orats_transcode_unit.py — schema, dtype, sort, determinism
- test_orats_transcode_golden.py — pinned-SHA byte-identical golden record (ticker A, 2007-01-03)
- test_orats_daily_ingest_unit.py — exit codes, dead-letter, S3 mocking via moto
- test_orats_expiry_calendar.py — third-Friday, holiday substitution, weekly schedule

Out of scope (per LOCK-045 §6, charter §1):
- 8 derived helpers (iv30d, etc.) — deferred to M1.6 with LOCK-045 §6.2.1 amendment
- query_lake.py changes — M1.4 surface frozen
- Mac mini launchd daemon — M1.5.5
- §14.5 Phase 2 golden record replacement — M1.6

References: LOCK-045 §4.1, §4.4, §5.1, §5.2, §5.3, §8; D44 (single bucket + allowlist),
K42 (Path A storage), master plan §7.12.
```

---

## §12. Workflow

1. **You (fugu)** receive this prompt and read §1 through §11 in full
2. **You** create branch `m15/orats-ingest` from `main@fd25778`
3. **You** scaffold the file tree per §3.1
4. **You** implement, running unit tests locally as you go
5. **You** request operator to generate `tests/fixtures/orats/sample_strikes_A_20070103.csv` from the real bulk (see §7.2) — provide exact `cat`/`awk` commands the operator can paste
6. **You** finish all tests and run §9 gates 1-13
7. **HALT** and write a complete HALT report to `/Users/charleslyding/Documents/Projects/optionsrr/m15_halt_report.md`. Report MUST include:
   - File tree of what was created/modified
   - Gate-by-gate PASS/FAIL with output excerpts
   - Any deviations from this charter (with justification per L9-style explicit documentation)
   - Specific instruction to operator: "I have HALTed. Please review changes locally, then commit."

**Operator will then run the M14-style commit ceremony** (verify gates → stage → commit → push → PR → CI watch → squash merge), informed by your HALT report.

---

## §13. Parallel operator task (independent of this prompt)

**Current status (2026-06-29 00:55 EDT):** The operator is mid-upload of the full 169 GB / 4,903-zip ORATS bulk via `scripts/upload_orats_bulk.py` to `s3://optionsrr-research-lake/orats-strikes/raw/`. ETA ~1.5–6 hours depending on residential upload speed (observed ~10 MB/s sustained at start). The script is idempotent (HeadObject probes skip already-uploaded objects), so partial completion is safe.

**Why no sample/Phase-A staging:** The script has a hardcoded safety bound (4500–5200 zips) and no `--limit` flag, so subset uploads are rejected. Full bulk is the only operating mode — by design. (See L13 in the session bank.)

**Implications for your work:**
- DO NOT block on the upload. Build entirely against the local Desktop bulk (`/Users/charleslyding/Desktop/ORATS_Historical_Bulk/`) for §7.2 fixture generation, and against `moto`-mocked S3 for all unit/integration tests.
- DO NOT submit any real-S3 integration test as part of this PR — CI has no AWS credentials, and partial-bulk states would make such tests flaky.
- DO NOT touch `scripts/upload_orats_bulk.py` (writer is M1.0-frozen). If you find a bug, surface it via HALT report; do not fix in this PR.
- Once the upload completes (operator will confirm via session message), the operator may run a one-off smoke against real S3 raw/ to validate `transcode_orats_to_parquet.py --date 2007-01-03 --dry-run` end-to-end. That's an operator post-merge action, NOT part of your gates.

---

## §13.5. Session bank — operational facts you should be aware of

Lessons L13–L19 from the 2026-06-29 operator-execution session. These are NOT requirements you must enforce, but context that explains why §2.2 / §13 read the way they do:

- **L13**: `upload_orats_bulk.py` has hardcoded safety bound 4500–5200 zips, NO `--limit` flag. Full-bulk one-shot only.
- **L14**: `AWS_PROFILE=optionsrr` is NOT persisted in `~/.zshrc` — must be `export`ed per shell session. Relevant only if you do any local AWS probing during development (you shouldn't need to).
- **L15** (now obsolete): Bucket did not exist pre-2026-06-29; preflight created it on first real `--yes` run. Bucket is live now.
- **L16**: "Merged PR" ≠ "operator workflow executed." The M1.0/M1.1/M1.2 PR bodies all listed post-merge operator steps that hadn't been run as of session start. Your PR body MUST clearly separate "what merging this PR delivers" from "post-merge operator steps the operator must run" if any.
- **L17**: Dry-run with `writes=0` confirms enumeration-only path is correct before any real PUT happens.
- **L18**: `upload_orats_bulk.py` preflight auto-applies bucket versioning + BPA + SSE-S3 on `create_bucket`. LOCK-045 §3 compliance is NOT a separate operator step. If you ship a follow-on writer in a future PR, follow this pattern — do NOT assume the operator will run `aws s3api put-bucket-*` after merge.
- **L19**: Upload throughput observed at ~10 MB/s = ~85 Mbps with default `--max-concurrency`. 169 GB → ~1.5–6 hours. The HeadObject-based idempotent resume means re-invoking the script with the same args picks up where it left off — safe to interrupt and restart.

---

**End of prompt. Acknowledge §1, §2, §10 explicitly when you start work.**
