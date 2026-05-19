# Historical Data Backfill — Operator Runbook

Phase 8 Stage 1 prerequisite.  Run manually by Charles (paid API pulls).
Do NOT run in CI.  Do NOT let Lead-C trigger this.

---

## Environment variables required

| Variable | Source | Notes |
|---|---|---|
| `ORATS_TOKEN` | `~/.optionsrr/.env` or env | ORATS API token |
| `UW_API_KEY` or `UNUSUAL_WHALES_TOKEN` | `~/.optionsrr/.env` or env | Unusual Whales API key (either name works) |
| `AWS_PROFILE` | `~/.aws/credentials` profile `optionsrr` | Account 569016464204, region us-east-1 |

Resolution order for each token: AWS Secrets Manager first, then environment
variable, then `~/.optionsrr/.env`.  For local runs, the `.env` file is
sufficient.

AWS Secrets Manager paths (production):
- `optionsr/prod/orats/token`
- `optionsr/prod/uw/token`

---

## Full backfill command

```bash
python -m optionsr.data.historical backfill SPY VIX \
    --start 2010-01-01 \
    --end 2023-12-31 \
    --out s3://optionsrr-data-569016464204/historical/
```

This runs all three sources (ORATS cores+summaries, UW GEX, UW Dark-Pool)
for both SPY and VIX in parallel (default 4 workers).  Progress is printed
to stderr; final summary (rows fetched) goes to stdout.

---

## Estimated wall time and cost

- **ORATS** (`/hist/dailies`): ~3,500 trade days (2010-2023), 2 tickers.
  Single-request range fetch (one HTTP call per year chunk per ticker).
  Estimated ~10 requests total.  Wall time: < 1 minute.
  Cost: TBD — confirm with ORATS vendor.  ORATS charges per API call on
  paid plans; historical endpoint pricing varies by plan tier.

- **UW GEX** and **UW Dark-Pool**: ~3,500 weekdays × 2 tickers × 2 sources
  = ~14,000 requests.  With a 0.25s pause between requests: ~1 hour per
  source per ticker, ~4 hours total.  Wall time: **3–5 hours**.
  Cost: TBD — confirm with Unusual Whales vendor.  Paid plans are typically
  rate-limited, not per-call.

Actual times depend on network conditions and vendor rate limits.

---

## Re-running a single ticker × source

```bash
# Re-run only ORATS for SPY
python -m optionsr.data.historical backfill SPY \
    --start 2010-01-01 \
    --end 2023-12-31 \
    --out s3://optionsrr-data-569016464204/historical/ \
    --source orats \
    --force-refresh

# Re-run only UW GEX for VIX
python -m optionsr.data.historical backfill VIX \
    --start 2010-01-01 \
    --end 2023-12-31 \
    --out s3://optionsrr-data-569016464204/historical/ \
    --source uw_gex \
    --force-refresh
```

Without `--force-refresh`, the CLI skips any ticker × source pair that
already has a cached parquet file at the output URI.

---

## Local development (offline)

Use `file://` prefix for a local cache path:

```bash
python -m optionsr.data.historical backfill SPY \
    --start 2023-01-01 \
    --end 2023-01-31 \
    --out file:///tmp/backfill_test/
```

This writes parquet files to `/tmp/backfill_test/historical/SPY/` and does
not require AWS credentials.

---

## Verifying success

Run after the backfill completes (or at any time to check status):

```bash
python -m optionsr.data.historical verify \
    s3://optionsrr-data-569016464204/historical/
```

Expected output when all six files are present and schema-valid:

```
  [OK  ] SPY    x orats       :    NNNN rows  s3://...
  [OK  ] SPY    x uw_gex      :    NNNN rows  s3://...
  [OK  ] SPY    x uw_darkpool :    NNNN rows  s3://...
  [OK  ] VIX    x orats       :    NNNN rows  s3://...
  [OK  ] VIX    x uw_gex      :    NNNN rows  s3://...
  [OK  ] VIX    x uw_darkpool :    NNNN rows  s3://...

Verify: 6/6 files OK, NNNN total rows.
```

Exit code 0 = all OK.  Exit code 1 = one or more files missing or
schema-invalid.  Lead-C must not start Stage 1 until `verify` exits 0.

---

## Expected S3 file layout

```
s3://optionsrr-data-569016464204/historical/
  SPY/
    orats_cores_summaries_2010-01-01_2023-12-31.parquet
    uw_gex_2010-01-01_2023-12-31.parquet
    uw_darkpool_2010-01-01_2023-12-31.parquet
  VIX/
    orats_cores_summaries_2010-01-01_2023-12-31.parquet
    uw_gex_2010-01-01_2023-12-31.parquet
    uw_darkpool_2010-01-01_2023-12-31.parquet
```

---

## LOCK references

- LOCK-001: three-group invariants — Devs-Infra owns data plumbing.
- LOCK-006: regime validation gates — backfill makes them satisfiable.
- LOCK-007: S_IV live-only client is untouched; this is a separate path.
