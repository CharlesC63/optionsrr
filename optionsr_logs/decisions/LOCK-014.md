# LOCK-014 · Massive vendor-prefix carve-out under LOCK-012
> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

Date: 2026-05-21
Status: ACTIVE

## Decision

A vendor-prefix carve-out is reserved beneath LOCK-012 for Massive-sourced
historical data:

    s3://optionsrr-data-569016464204/historical/massive/

AWS account `569016464204`, region `us-east-1`.

LOCK-012 governs the broader `optionsrr-data-569016464204` bucket and the
sister ORATS bucket `optionsrr-orats-569016464204`. LOCK-014 *amends*
LOCK-012 by reserving the `historical/massive/...` prefix to a single
writer; it does **not** replace LOCK-012 and does not touch the ORATS
bucket.

### Partition layout

    s3://optionsrr-data-569016464204/historical/massive/indices/{^TICKER}/yyyy=YYYY/mm=MM/{^TICKER}_indices_{YYYY-MM}.parquet
    s3://optionsrr-data-569016464204/historical/massive/equities/{TICKER}/yyyy=YYYY/mm=MM/{TICKER}_equities_{YYYY-MM}.parquet

One parquet + one sibling JSON manifest per (asset_class, ticker,
calendar month). The manifest carries the parquet sha256 plus an
order-invariant primary-key hash; idempotency is enforced via
`Manifest.verify_manifest_matches_bytes` exactly as for the ORATS
backfill (PR-Q.1 / LOCK-012).

The `^` prefix on index tickers is preserved literally in the S3 key —
the universe yaml writes `^VIX`, `^SPX`, etc., and downstream readers
match on the original universe symbol. Vendor-side ticker re-mapping
(e.g. Polygon-family `I:VIX` namespace) is handled in
`src/optionsr/ingest/massive/pullers.py::resolve_vendor_ticker` only;
nothing reaches S3 in vendor-namespaced form.

### Sole legal writer

`scripts/backfill_massive.py` (authored in PR-Q.2) is the **sole legal
writer** to `s3://optionsrr-data-569016464204/historical/massive/`.

No subagent, no sleeve, no signal, no agent runtime node, and no manual
operation may produce objects under `historical/massive/...` outside the
backfill script. This is the same shape as LOCK-002 (`promote.py` for
`models/registry.yaml`), LOCK-011 (`log_trial.py` for the trial manifest),
LOCK-012 (`backfill_orats.py` for the ORATS bucket), and LOCK-013
(`fit_per_ticker_d.py` for per-ticker `frac_diff:` blocks). LOCK-014 is the
fifth sole-legal-writer LOCK in the registry.

### Vendor-bucket coexistence map

| Prefix | Vendor | Sole writer | LOCK |
|---|---|---|---|
| `s3://optionsrr-orats-569016464204/historical/{ticker}/{source}/...` | ORATS (13 sources) | `scripts/backfill_orats.py` | LOCK-012 |
| `s3://optionsrr-data-569016464204/historical/massive/indices/...` | Massive | `scripts/backfill_massive.py` | LOCK-014 |
| `s3://optionsrr-data-569016464204/historical/massive/equities/...` | Massive | `scripts/backfill_massive.py` | LOCK-014 |
| `s3://optionsrr-data-569016464204/historical/SPY/`, `historical/VIX/` (legacy regime data, Phase 8) | Pre-Phase-9 ingest | (frozen, read-only) | LOCK-010 |

The `historical/SPY/` and `historical/VIX/` paths predate LOCK-014 and
remain readable for Phase 8 regime-model rollback. They are NOT inside
the LOCK-014 carve-out (different prefix). New Massive writes go to
`historical/massive/...` only.

## Scope

LOCK-014 covers daily-OHLCV partitions only (Phase 9 v2 timeframe per
LOCK-009 v2). Intraday Massive feeds and WebSocket streaming are out of
scope for v2; when v3 introduces them, a successor LOCK will amend the
partition layout in the same PR.

## Idempotency contract

A re-run treats a (asset_class, ticker, year, month) cell as already
landed iff:

  1. `{TICKER}_{asset_class}_{YYYY-MM}.parquet` exists in the partition
     directory, AND
  2. `{TICKER}_{asset_class}_{YYYY-MM}.manifest.json` exists, AND
  3. `sha256(parquet bytes) == manifest.parquet_sha256`.

Any other state (missing manifest, missing parquet, sha mismatch) is
treated as partial and triggers a re-fetch. Schema validation failure
or write exception during the new fetch rolls back any half-written
objects in the cell before the partition is marked `fail`.

## Schema contract

Both asset classes share one OHLCV column set, declared in
`src/optionsr/ingest/massive/schemas.py`:

    required: trade_date, ticker, open, high, low, close, volume
    extended: vwap, n_trades
    primary key: (trade_date, ticker)

Difference between indices and equities:

  - **indices** tolerate `volume == 0` on every row (some indices such
    as `^VIX` are calculated levels with no transactional volume).
  - **equities** reject all-zero-volume partitions as a vendor anomaly.

`pydantic` extra="forbid" plus a strict unknown-column gate guarantees
that any vendor schema drift surfaces loudly before a non-conforming
parquet lands.

## Out of scope (this LOCK)

- ORATS bucket / partition layout — unchanged, LOCK-012 still governs.
- Pre-Phase-9 `historical/SPY/` + `historical/VIX/` regime data — frozen,
  not inside this carve-out.
- Derivation pipelines (e.g. `gex_real`, `vix_slope`) — those live in
  the ORATS bucket per LOCK-009 v2 §6.1, written by Lead-C post-Q.3, not
  by the Massive driver.
- Massive intraday + WebSocket — deferred to v3.

## Evidence

- `optionsr_logs/decisions/LOCK-009-v2.md` §5 (Massive index list) + §6.2
  (carve-out path layout).
- `optionsr_logs/decisions/LOCK-012.md` (broader bucket discipline this
  LOCK amends).
- `optionsr_logs/handoffs/Phase9_v2_plan.md` §4 (PR-Q.2 scope drafting
  this LOCK in the same PR as the writer).
- `scripts/backfill_massive.py` (sole writer, PR-Q.2).

## Revoke conditions

Revoke only if:

- The AWS account number changes (bucket rename required) — author
  successor LOCK in the rename PR.
- A vendor swap retires Massive — author successor LOCK in the swap PR.
- A project-wide bucket-naming convention change is ratified by all
  three guild leads — author successor LOCK in the rename PR.

Direct mutation of the bucket name, carve-out prefix, or sole-writer
filename in source code without a successor LOCK is never permitted.

## Signatures

- Auditor: Lead-Infra (PR-Q.2)
- Tester:  Lead-Infra (PR-Q.2 pytest suite, 52+ cases against
           local + mocked-S3 backends)
- Risk:    Charles Lyding (per-PR "merge it" gate)

---

## v2 Amendment — Massive flat-file pivot (PR-Q.2.1, 2026-05-21)

**Authorised by:** Charles Lyding (OOB pre-flight discovery 2026-05-21 ~04:34 EDT)

### What changed

The REST driver introduced in PR-Q.2 (`api.massive.io`) was replaced with an
S3 flat-file driver against `https://files.massive.com`.  The credentials
Charles already held in Secrets Manager (`optionsr/massive-api-key`) are S3
Access Key + Secret, not a REST bearer token.  Flat-file mode is the correct
architecture for bulk historical backfill: one gzipped CSV per trading day per
asset class, no rate limits, ~10-15 min wall clock for 10 yr of indices +
equities.

### Bucket layout (discovered 2026-05-21 via `boto3 list_objects_v2`)

    s3://flatfiles/us_indices/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz
    s3://flatfiles/us_stocks_sip/day_aggs_v1/{YYYY}/{MM}/{YYYY-MM-DD}.csv.gz

Indices CSV columns : `ticker, open, close, high, low, window_start`
Equities CSV columns: `ticker, volume, open, close, high, low, window_start, transactions`

`window_start` is nanoseconds since epoch UTC.  Indices have no `volume` or
`transactions` columns in the vendor file; zeros are synthesised for schema
uniformity (`zero_volume_ok=True` per LOCK-014 §"Schema contract").

Vendor ticker format: indices use the `I:` prefix (`I:VIX`, `I:SPX`);
`resolve_vendor_ticker` / `pull_day_aggregates` reverse this mapping so only
universe symbols (`^VIX`, `^SPX`) appear in LOCK-014 partition paths.

### Changed files

- `src/optionsr/ingest/massive/pullers.py` — replaced REST client with
  `pull_day_aggregates` (S3 flat-file), `resolve_massive_s3_creds`,
  `make_massive_s3_client`, `day_s3_key`.
- `src/optionsr/ingest/massive/schemas.py` — `AssetClassSchema.endpoint`
  renamed to `s3_prefix`; values updated to vendor bucket prefixes.
- `scripts/backfill_massive.py` — outer loop changed from `(ticker, month)`
  REST cells to `(asset_class, day)` flat-file cells with monthly fan-out.
  `--max-rps` default changed from 5 (REST) to 10 (S3).  `_real_fetcher_factory`
  now takes `(access_key, secret_key, tickers_set)` instead of a token string.
- `tests/data/historical/test_backfill_massive.py` — 68 tests (up from 49),
  all green; HTTP mocks replaced with S3 GetObject stubs.

### Credential secret rename (post-merge action — Charles only)

After merge, Charles should:
1. Create `optionsr/prod/massive/s3` in AWS Secrets Manager:
   `{"access_key": "<value>", "secret_key": "<value>"}`
2. Delete the old `optionsr/massive-api-key` secret.

The driver's `resolve_massive_s3_creds` already references
`optionsr/prod/massive/s3` as the SM secret name (priority 1).

### Invariants preserved from PR-Q.2

- LOCK-014 partition layout unchanged.
- LOCK-012 sole-writer rule unchanged: `scripts/backfill_massive.py` remains
  the only legal writer to `s3://optionsrr-data-569016464204/historical/massive/`.
- Idempotency contract unchanged (parquet + manifest sha256 check).
- Per-partition rollback on write failure unchanged.
- `--dry-run`, `--report`, `--verbose`, `--asset-class`, `--ticker`, `--out`,
  `--years`, `--start`, `--end`, `--limit` flags all preserved.

### Rate-limit semantics

`--max-rps` now caps S3 GETs/sec against the Massive `flatfiles` bucket
(default 10), not REST RPM against `api.massive.io`.

### v2 Amendment Signatures

- Auditor: Lead-Infra (PR-Q.2.1)
- Tester:  Lead-Infra (PR-Q.2.1 pytest suite, 68 cases)
- Risk:    Charles Lyding (per-PR "merge it" gate)
