# Proposed doctrine updates for PR-ORATS-UPLOAD-001

Agent-authored proposal artifact only. Per D40/operator-write-only doctrine, this PR does **not** modify `optionsr_logs/decisions/**` or any `LOCK-*.md` files. Operator should copy/edit these rows into the canonical doctrine files after dry-run and upload validation.

## §14.1 D-row proposal

| Row | Date | Text |
|---|---|---|
| D45 | 2026-06-26 | M1.0 ORATS bulk upload landed `<SHA>`; 4,905 zips at `s3://optionsrr-research-lake/orats-strikes/raw/`; manifest `s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256`. |

## §14.2 K-row proposals

| Row | Date | Text |
|---|---|---|
| K41 | 2026-06-26 | Secrets Manager rotation for lake IAM DEFERRED; static access keys in operator's `~/.aws/credentials` is M1.0 credential surface. Future PR `pr/lake-iam-secrets-rotation`. |
| K42 | 2026-06-26 | Lake tier-assignment doctrine = Path A: `StorageClass='INTELLIGENT_TIERING'` set at PutObject time by every writer; lifecycle policy carries only the `orats-raw → Glacier IR after 180d` and `_manifests/ noncurrent expiry 90d` rules. All future writers (M1.1, M1.2, M1.5) MUST follow this pattern. |

## §14.5 status-log row proposal

| Date | Status |
|---|---|
| 2026-06-26 | M1.0 ORATS bulk upload COMPLETE; substrate populated; M1.1 unblocked. |

## Operator fill-ins before doctrine commit

- Replace `<SHA>` in D45 with the merge/upload validation SHA the operator wants recorded.
- If upload completes after 2026-06-26, update row dates to the actual completion date.
- Confirm the S3 raw object count is 4,905 and the manifest verifies before marking §14.5 COMPLETE.

---

# Proposed doctrine updates for PR-MASSIVE-TOPUP-001 (M1.1)

Agent-authored proposal artifact only. Per D40/operator-write-only doctrine, this PR does **not** modify `optionsr_logs/decisions/**` or any `LOCK-*.md` files. Operator should copy/edit these rows into the canonical doctrine files after dry-run and top-up validation.

## §14.1 D-row proposal

| Row | Date | Text |
|---|---|---|
| D46 | 2026-06-XX | M1.1 Massive equities daily-bars top-up writer redirected to the research lake `<SHA>`; destination `s3://optionsrr-research-lake/massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited); corpactions at `massive-stocks/corpactions/{splits,dividends}.parquet`; manifest at `_manifests/massive-stocks.sha256`; legacy `s3://optionsrr-massive-bars-569016464204` ORPHANED (operator decides decommission timing). |

## §14.2 K-row proposal

| Row | Date | Text |
|---|---|---|
| K43 | 2026-06-XX | Partition shape `by-ticker/{TICKER}/{YYYY}.parquet` (flat — no `year=YYYY` Hive segment, no `{TICKER}_bars_` filename prefix) is the canonical lake form for per-ticker time-series substrates. M1.2 (indices `by-symbol/{SYM}/{YYYY}.parquet`) and M1.5 (ORATS transcode `by-ticker/{TICKER}/{YYYY}.parquet`) MUST follow. Manifest second column is the lake-relative key, not the basename, because flat by-ticker basenames (`{YYYY}.parquet`) collide across tickers; two-space delimiter + lexicographic sort preserved per LOCK-045 §4.4. |

## §14.5 status-log row proposal

| Date | Status |
|---|---|
| 2026-06-XX | M1.1 PR-MASSIVE-TOPUP-001 merged at main@`<SHA>`; Massive daily-bars top-up writer redirected to the research lake; Path A enforced at PutObject on bars + corpactions; M1.2 (indices) unblocked. |

## Operator fill-ins before doctrine commit

- Replace `<SHA>` in D46 and §14.5 with the merge SHA the operator wants recorded.
- Update the `2026-06-XX` dates to the actual merge/top-up date.
- Ratify (or amend) the manifest key-column deviation noted in K43 and `docs/runbooks/M1.1_massive_topup.md` §4.

---

# Proposed doctrine updates for PR-MASSIVE-INDICES-001 (M1.2)

Agent-authored proposal artifact only. Per D40/operator-write-only doctrine, this PR does **not** modify `optionsr_logs/decisions/**` or any `LOCK-*.md` files. Operator should copy/edit these rows into the canonical doctrine files after dry-run and backfill validation.

## §14.1 D-row proposal

| Row | Date | Text |
|---|---|---|
| D47 | 2026-06-XX | M1.2 Massive indices sole-writer landed `<SHA>`; destination `s3://optionsrr-research-lake/massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; storage class `INTELLIGENT_TIERING` set at PutObject time (Path A / K42 inherited); manifest at `_manifests/massive-indices.sha256`; `^` prefix preserved literally in S3 keys; vendor `I:` to universe `^` mapping via existing `optionsr.ingest.massive.pullers`; ~26 symbols across 3 tiers; legacy `s3://optionsrr-data-569016464204/historical/massive/indices/` ORPHANED (not modified by this PR; future cleanup PR). |

## §14.2 K-row proposal

| Row | Date | Text |
|---|---|---|
| K44 | 2026-06-XX | `by-symbol/{SYM}/{YYYY}.parquet` is the canonical partition form for index substrates where the symbol is a non-tradable calculated level (for example `^VIX`) or cash-settled index (for example `^SPX`). Future index substrates follow `by-symbol`; the flat `{YYYY}.parquet` file shape and lake-relative manifest key precedent from K43 still apply. |

## §14.5 status-log row proposal

| Date | Status |
|---|---|
| 2026-06-XX | M1.2 PR-MASSIVE-INDICES-001 merged at main@`<SHA>`; indices substrate online at `massive-indices/by-symbol/{SYM}/{YYYY}.parquet`; M1.3 regime service unblocked for the first downstream consumer of the indices lake facade. |

## Operator fill-ins before doctrine commit

- Replace `<SHA>` in D47 and §14.5 with the merge SHA the operator wants recorded.
- Update the `2026-06-XX` dates to the actual merge/backfill validation date.
- If vendor coverage excludes `^MOVE` or another specialty index, record the documented exclusion rather than blocking the M1.2 code PR.
