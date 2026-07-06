# LOCK-012 · Canonical ORATS historical bucket is `optionsrr-orats-569016464204`
> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

Date: 2026-05-21
Status: ACTIVE

## Decision

The canonical S3 bucket for ORATS vendor historical option-chain data is:

    s3://optionsrr-orats-569016464204/

AWS account `569016464204`, region `us-east-1`.

### Partition layout

    s3://optionsrr-orats-569016464204/historical/{ticker}/{ticker}_{YYYY-MM-DD}.parquet

The layout is one parquet file per ticker per trade date, matching the format
produced by the Phase 8 ORATS backfill.  (The Manual §10 canonical form
`historical/{ticker}/year=YYYY/month=MM/` is the target for future Lead-Infra
PR-Q.0.2 re-partitioning; the per-date layout is the current on-disk reality
migrated from `optionsr-research-raw-2026/orats_data/`.)

### Sole legal writer

`scripts/backfill_orats.py` (to be authored by Lead-Infra in PR-Q.0.2) is the
sole legal writer to `s3://optionsrr-orats-569016464204/historical/`.  No
subagent, no sleeve, and no manual operation may write to this prefix outside
the backfill script.  PR-Q.0.2 references this LOCK.

### Bucket distinction (scope)

Two S3 buckets are active in account `569016464204`:

| Bucket | Purpose |
|---|---|
| `optionsrr-orats-569016464204` | ORATS vendor historical option-chain data (this LOCK) |
| `optionsrr-data-569016464204` | Other data: IBKR equity bars, non-ORATS sources (regime model, etc.) |

Any code path that reads or writes ORATS historical chain data MUST use
`optionsrr-orats-569016464204`.  Code paths for other data sources remain on
`optionsrr-data-569016464204`.  The two buckets are NOT interchangeable.

## Migration record

On 2026-05-21 (PR-Q.0.4), 79 tickers were migrated from the staging bucket:

    s3://optionsr-research-raw-2026/orats_data/

to the canonical bucket:

    s3://optionsrr-orats-569016464204/historical/

Pre-migration count: 54,110 objects (~4.1 GB).
Post-migration count must match (verified by `aws s3 ls --recursive --summarize`).

The staging bucket `optionsr-research-raw-2026` is marked **read-only** from
2026-05-21 and is scheduled for **deletion on 2026-06-21** (30-day retention
window).  No new writes should target it.  Lead-Infra owns the deletion step.

## Universe binding

The 79 migrated tickers are a subset of the 113-ticker LOCK-009 universe
(sha256 `36fd08f8bb7fec1d01284693daebf734544e3794bd80b826d4cbe3db9ff2cf1e`
after PR-Q.0.4's `data_status` update; previous sha256 was
`9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`).

The 34 remaining tickers (SPY, QQQ, IWM, AAPL, AMZN, GOOGL, META, MSFT,
NVDA, TSLA, XLB, XLE, XLF, XLI, XLK, XLP, XLRE, XLU, XLV, XLY, GLD, TLT,
USO, UUP, UVXY, VXX, BRKB, HD, JPM, MSTR, SMCI, UNH, V, XOM) are absent from
both buckets and are the subject of Lead-Infra PR-Q.0.2.

`frac_diff` values are valid only for the universe version recorded in the same
per-ticker YAML.  See LOCK-013 (per-ticker `frac_diff` sole-writer rule).

## Evidence

- `optionsr_logs/handoffs/Phase9_blockers_to_Lead-Platform.md` (Blockers 4a + 4b)
- `optionsr_logs/handoffs/Phase9_LeadPlatform_unblock_kickoff_prompt.md`
- `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §10 Step 9.2
- LOCK-009: universe sha256 binding

## Revoke conditions

Revoke only if:
- The AWS account number changes (bucket rename required); author successor LOCK.
- A project-wide bucket-naming convention change is ratified by all three guild
  leads; author successor LOCK in the same PR that renames the bucket.

Direct mutation of the bucket name in source code without a successor LOCK is
never permitted.

## Signatures

- Auditor: Charles Lyding
- Tester:  Lead-Platform (2026-05-21)
- Risk:    Charles Lyding
