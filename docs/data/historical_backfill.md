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

## Sources

| Source | Module | Vendor | Notes |
|---|---|---|---|
| `orats` | `orats_cores.py` | ORATS `/hist/dailies` | IV percentile, iv90d, iv30d — covers full 2010-present window |
| `orats_gex_proxy` | `orats_gex_proxy.py` | ORATS `/hist/strikes` | Per-trade-date GEX (gamma x OI). Preferred replacement for `uw_gex` for the LOCK-006 window. Schema: `trade_date`, `ticker`, `gex_total`, `gex_call`, `gex_put`, `spot_gamma_strike`. |
| `orats_darkpool_proxy` | `orats_darkpool_proxy.py` | ORATS `/hist/strikes` | Block-flow unusual-volume proxy (5x rolling-avg + OI-change gate). Preferred replacement for `uw_darkpool` for the LOCK-006 window. Schema: `trade_date`, `ticker`, `block_flow_score`, `block_call_score`, `block_put_score`, `n_unusual_strikes`. Warm-up rows (first 5 trade dates) have NaN scores — trim before model training. |
| `uw_gex` | `uw_gex.py` | Unusual Whales | **Legacy — returns 403 for pre-2022 dates.** Cannot cover the LOCK-006 training window. Use `orats_gex_proxy` instead. |
| `uw_darkpool` | `uw_darkpool.py` | Unusual Whales | **Legacy — returns 403 for pre-2022 dates.** Cannot cover the LOCK-006 training window. Use `orats_darkpool_proxy` instead. |

> **UW historical endpoints return 403 for pre-2022** — prefer the ORATS proxies
> (`orats_gex_proxy`, `orats_darkpool_proxy`) for the LOCK-006 window (2010-01-01
> through present).  The UW modules remain in the codebase as legacy and will be
> deprecated separately.

---

## Full backfill command

```bash
python -m optionsr.data.historical backfill SPY VIX \
    --start 2010-01-01 \
    --end 2026-05-01 \
    --out s3://optionsrr-data-569016464204/historical/ \
    --source orats --source orats_gex_proxy --source orats_darkpool_proxy
```

This runs the three ORATS sources (cores+summaries, GEX proxy, dark-pool proxy)
for both SPY and VIX in parallel (default 4 workers).  Progress is printed
to stderr; final summary (rows fetched) goes to stdout.

To also run the legacy UW sources (post-2022 dates only):

```bash
python -m optionsr.data.historical backfill SPY VIX \
    --start 2022-01-01 \
    --end 2026-05-01 \
    --out s3://optionsrr-data-569016464204/historical/ \
    --source uw_gex --source uw_darkpool
```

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

To verify only the three ORATS sources needed for LOCK-006 (recommended):

```bash
python -m optionsr.data.historical verify \
    s3://optionsrr-data-569016464204/historical/ \
    --source orats --source orats_gex_proxy --source orats_darkpool_proxy
```

Expected output when all six files (2 tickers x 3 ORATS sources) are present
and schema-valid:

```
  [OK  ] SPY    x orats                :    NNNN rows  s3://...
  [OK  ] SPY    x orats_gex_proxy      :    NNNN rows  s3://...
  [OK  ] SPY    x orats_darkpool_proxy :    NNNN rows  s3://...
  [OK  ] VIX    x orats                :    NNNN rows  s3://...
  [OK  ] VIX    x orats_gex_proxy      :    NNNN rows  s3://...
  [OK  ] VIX    x orats_darkpool_proxy :    NNNN rows  s3://...

Verify: 6/6 files OK, NNNN total rows.
```

Exit code 0 = all OK.  Exit code 1 = one or more files missing or
schema-invalid.  Lead-C must not start Stage 1 until `verify` exits 0.

---

## Expected S3 file layout

```
s3://optionsrr-data-569016464204/historical/
  SPY/
    orats_cores_summaries_2010-01-01_2026-05-01.parquet
    orats_gex_proxy_2010-01-01_2026-05-01.parquet
    orats_darkpool_proxy_2010-01-01_2026-05-01.parquet
    uw_gex_2022-01-01_2026-05-01.parquet          # legacy, post-2022 only
    uw_darkpool_2022-01-01_2026-05-01.parquet     # legacy, post-2022 only
  VIX/
    orats_cores_summaries_2010-01-01_2026-05-01.parquet
    orats_gex_proxy_2010-01-01_2026-05-01.parquet
    orats_darkpool_proxy_2010-01-01_2026-05-01.parquet
    uw_gex_2022-01-01_2026-05-01.parquet          # legacy, post-2022 only
    uw_darkpool_2022-01-01_2026-05-01.parquet     # legacy, post-2022 only
```

---

## LOCK references

- LOCK-001: three-group invariants — Devs-Infra owns data plumbing.
- LOCK-006: regime validation gates — backfill makes them satisfiable.
- LOCK-007: S_IV live-only client is untouched; this is a separate path.
