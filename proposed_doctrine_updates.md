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
