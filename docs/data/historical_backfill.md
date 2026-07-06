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
| `orats` | `orats_cores.py` | ORATS `/hist/dailies` | IV percentile, iv90d, iv30d — covers full 2010-present window. **Active default.** |
| `orats_gex_real` | `orats_gex_real.py` | ORATS `/hist/strikes` | Real OI-weighted GEX per trade date. Uses single-day `tradeDate` queries (the only form accepted by `/hist/strikes`). Token passed as query-string parameter `?token=…` (curl-verified). Schema: `trade_date`, `ticker`, `gex_total`, `gex_call`, `gex_put`, `spot_gamma_strike`. Replaces `orats_gex_proxy` which returned 502 in production due to range-form `startDate`/`endDate` parameters not accepted by this endpoint. **Active default.** |
| `vix_slope` | `vix_slope.py` | Local compute (no API) | VIX term-structure slope derived from the already-backfilled VIX cores parquet. Formula: `slope = (iv90d - iv30d) / iv30d` (fallback path — M1/M2 columns absent from current schema). Positive slope = contango (low-fear regime); negative = backwardation (elevated fear). Zero API spend. Schema: `trade_date`, `ticker`, `vix_slope`, `vx1`, `vx2`. Replaces dark-pool as the LOCK-006 third feature. **Active default.** |
| `uw_gex` | `uw_gex.py` | Unusual Whales | **Legacy — returns 403 for pre-2022 dates.** Cannot cover the LOCK-006 training window. |
| `uw_darkpool` | `uw_darkpool.py` | Unusual Whales | **Deprecated (PR-P.0.7) — returns 403 for pre-2022 dates.** Dropped from LOCK-006 input. Replaced by `vix_slope`. |
| `orats_gex_proxy` | `orats_gex_proxy.py` | ORATS `/hist/strikes` | **Deprecated (PR-P.0.7) — returned 502 in production** (used range-form `startDate`/`endDate` params not accepted by `/hist/strikes`). Replaced by `orats_gex_real`. |
| `orats_darkpool_proxy` | `orats_darkpool_proxy.py` | ORATS `/hist/strikes` | **Deprecated (PR-P.0.7) — dropped from LOCK-006 input.** Replaced by `vix_slope`. |

> **PR-P.0.7 LOCK-006 5-vector:** The LOCK-006 input was redefined from 6-vector to
> 5-vector dropping dark-pool (no historical depth pre-2022 from either UW or ORATS)
> and replacing it with VIX term-structure slope.  See `docs/handoffs/PR-P_phase8.md`
> PR-P.0.7 section for full rationale.

### Deprecated sources

The following sources are frozen for git history only.  They are still accepted by
the CLI for backwards compatibility with any existing operator scripts but emit a
`DeprecationWarning` and a stderr line when invoked:

- `orats_gex_proxy` — superseded by `orats_gex_real` (502 in production, endpoint
  only accepts single-day `tradeDate`, not range `startDate`/`endDate`).
- `orats_darkpool_proxy` — dark-pool dropped from LOCK-006 input; replaced by `vix_slope`.
- `uw_darkpool` — UW historical Dark-Pool endpoint returns 403 for pre-2022 dates.

---

## LOCK-006 5-vector backfill (PR-P.0.7 — active default)

```bash
python -m optionsr.data.historical backfill SPY VIX \
  --start 2010-01-01 --end 2026-05-01 \
  --source orats,orats_gex_real,vix_slope \
  --out s3://optionsrr-703-research-569016464204/historical/
```

This backfills all three active sources for both SPY and VIX in parallel
(default 4 workers).  `--source` can be comma-separated or repeated.
When `--source` is omitted the CLI defaults to `orats,orats_gex_real,vix_slope`.

## Full backfill command

```bash
python -m optionsr.data.historical backfill SPY VIX \
    --start 2010-01-01 \
    --end 2026-05-01 \
    --out s3://optionsrr-703-research-569016464204/historical/ \
    --source orats,orats_gex_real,vix_slope
```

This runs the three active LOCK-006 sources (ORATS cores+summaries, real OI-weighted
GEX, VIX slope) for both SPY and VIX in parallel (default 4 workers).  Progress is
printed to stderr; final summary (rows fetched) goes to stdout.

Dark-pool sources have been dropped from the LOCK-006 input as of PR-P.0.7 — see
`docs/handoffs/PR-P_phase8.md` PR-P.0.7 for rationale.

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
    --out s3://optionsrr-703-research-569016464204/historical/ \
    --source orats \
    --force-refresh

# Re-run only UW GEX for VIX
python -m optionsr.data.historical backfill VIX \
    --start 2010-01-01 \
    --end 2023-12-31 \
    --out s3://optionsrr-703-research-569016464204/historical/ \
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
    s3://optionsrr-703-research-569016464204/historical/
```

To verify only the LOCK-006 5-vector sources (recommended, and the default):

```bash
python -m optionsr.data.historical verify \
    s3://optionsrr-703-research-569016464204/historical/ \
    --source orats,orats_gex_real,vix_slope
```

Expected output when all six files (2 tickers x 3 active sources) are present
and schema-valid:

```
  [OK  ] SPY    x orats                :    NNNN rows  s3://...
  [OK  ] SPY    x orats_gex_real       :    NNNN rows  s3://...
  [OK  ] SPY    x vix_slope            :    NNNN rows  s3://...
  [OK  ] VIX    x orats                :    NNNN rows  s3://...
  [OK  ] VIX    x orats_gex_real       :    NNNN rows  s3://...
  [OK  ] VIX    x vix_slope            :    NNNN rows  s3://...

Verify: 6/6 files OK, NNNN total rows.
```

Exit code 0 = all OK.  Exit code 1 = one or more files missing or
schema-invalid.  Lead-C must not start Stage 1 until `verify` exits 0.

---

## Expected S3 file layout

```
s3://optionsrr-703-research-569016464204/historical/
  SPY/
    orats_cores_summaries_2010-01-01_2026-05-01.parquet   # active
    orats_gex_real_2010-01-01_2026-05-01.parquet          # active (PR-P.0.7)
    vix_slope_2010-01-01_2026-05-01.parquet               # active (PR-P.0.7)
  VIX/
    orats_cores_summaries_2010-01-01_2026-05-01.parquet   # active
    orats_gex_real_2010-01-01_2026-05-01.parquet          # active (PR-P.0.7)
    vix_slope_2010-01-01_2026-05-01.parquet               # active (PR-P.0.7)
```

---

## LOCK references

- LOCK-001: three-group invariants — Devs-Infra owns data plumbing.
- LOCK-006: regime validation gates — backfill makes them satisfiable.
- LOCK-007: S_IV live-only client is untouched; this is a separate path.

---

### Recovery from partial backfill

If a backfill task fails at the final S3 write (e.g. botocore
endpoints lazy-load race after many hours of HTTP), the parquet is
safe at `/tmp/optionsrr-backfill/<key-path>/`. Recover with:

```bash
python -m optionsr.data.historical upload \
  /tmp/optionsrr-backfill \
  s3://optionsrr-703-research-569016464204/
```

The subcommand walks the local tree, uploads each parquet to the
matching S3 key, and skips files that already exist in S3 with the
same content-length. Safe to re-run.
