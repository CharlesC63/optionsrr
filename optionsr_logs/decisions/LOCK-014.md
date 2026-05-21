# LOCK-014 · Massive vendor-prefix carve-out under LOCK-012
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
