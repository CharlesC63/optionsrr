# PR-ORATS-UPLOAD-001 — Lead Prompt (M1.0)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Campaign:** M1.0 — One-shot upload of 175 GB ORATS Historical Bulk to research lake
**Parent doctrine:** LOCK-045 §3.1, §4.1, §4.4, §8.1, §8.2 (substrate topology + IAM split)
**Parent commit:** `main@81bc4fe` (LOCK-045 RATIFIED)
**Branch:** `pr/orats-upload-001`
**Agent surface:** sakana fugu via codex CLI (NOT Claude Code per session doctrine)
**Authority:** Operator-write-only on `optionsr_logs/decisions/**`; agent writes scripts, tests, docs, and config

---

## §1. Mandate

Build and execute the **one-shot bulk upload** of the locally-staged ORATS Historical Strikes archive (175 GB, 4,905 zips, 2007-01-03 → 2026-06-24) from MacBook Pro M3 Max to `s3://optionsrr-research-lake/orats-strikes/raw/`, with full LOCK-045 substrate topology in place (bucket created with all properties, IAM roles bootstrapped, lifecycle policy applied, manifest written, source archive relocated off Desktop).

This PR is the precondition for M1.1 → M1.5.5. Quant code cannot read ORATS via the facade until raw zips exist in S3 and (later M1.5) are transcoded to Parquet.

## §2. Inputs (operator-provided / verified)

- **Local source:** `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/` — 175 GB, 21 entries (2007–2026 year dirs + `ORATS Strikes Description 1.1.docx`)
- **Expected file pattern under each year dir:** `ORATS_SMV_Strikes_YYYYMMDD.zip`
- **Expected total count:** 4,905 zips (verified per master plan §14.5 row 2026-06-25)
- **Target bucket:** `optionsrr-research-lake` (us-east-1) — create if absent, no-op if present
- **Target prefix:** `s3://optionsrr-research-lake/orats-strikes/raw/ORATS_SMV_Strikes_YYYYMMDD.zip` (flat under `raw/`, NOT nested by year — per LOCK-045 §4.1)
- **Companion docx:** `ORATS Strikes Description 1.1.docx` → upload to `s3://optionsrr-research-lake/orats-strikes/_docs/ORATS_Strikes_Description_1.1.docx`
- **Post-upload relocation target:** `/Users/charleslyding/Library/Application Support/optionsrr/orats_historical_bulk_archive/` (off Desktop, retained as local cold backup)

## §3. Deliverables (files to write)

### §3.1 `scripts/upload_orats_bulk.py` (~250-350 LOC)

One-shot uploader. Idempotent. Resumable. Style-match existing `scripts/backfill_massive_lake.py` (boto3.Session with access-key creds; argparse; structured logging).

**Required behavior:**
1. **Argparse:**
   - `--source PATH` (default `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/`)
   - `--bucket` (default `optionsrr-research-lake`)
   - `--prefix` (default `orats-strikes/raw/`)
   - `--region` (default `us-east-1`)
   - `--dry-run` (enumerate + check, no writes)
   - `--manifest-only` (skip upload, regenerate manifest from existing S3 objects)
   - `--yes` (operator-confirmation gate; refuse to run without it unless `--dry-run`)
   - `--max-concurrency` (default 8; tune for residential upstream)
2. **Pre-flight checks (fail fast):**
   - Boto3 STS GetCallerIdentity succeeds; ARN logged
   - Bucket exists OR can be created (HeadBucket → 404 → CreateBucket); create with LocationConstraint=us-east-1 if absent
   - Versioning ENABLED; if not, enable it (PutBucketVersioning)
   - Public access block ALL-true; if not, apply PutPublicAccessBlock with all four flags `true`
   - Default encryption SSE-S3 (AES-256); if not, apply PutBucketEncryption
   - Source directory readable; zip count matches expected (warn if drift from 4,905; fail if <4,500 or >5,200)
3. **Manifest pre-build:**
   - Walk source, compute SHA256 streaming per zip (8 MiB chunks)
   - Write `/tmp/orats_strikes_raw_manifest_pending.sha256` in canonical format `<64-hex>␣␣<basename>` (TWO spaces, basename-only — per operator manifest doctrine D-row 27)
   - Sort lines lexicographically by basename
4. **Upload phase:**
   - Parallel upload (ThreadPoolExecutor, `max_concurrency` workers)
   - For each zip: HeadObject on target key
     - If absent → multipart Put with `Metadata={"orats_source_sha256": <hex>}` + ContentType=`application/zip` + **`StorageClass='INTELLIGENT_TIERING'`** (Path A lock-in — see §3.3)
     - If present → ETag/size compare; SKIP if size matches AND object metadata `orats_source_sha256` matches local hash (true idempotency); RE-UPLOAD if mismatch and log to `re_uploaded.log`
   - Progress: log every 50 uploads (count, MB transferred, elapsed, ETA)
   - Per-file failure: retry 3× with exponential backoff (1s, 4s, 16s); then mark in `failed_uploads.log` and continue
   - Post-loop: if any failed, exit 2; else continue
5. **Companion docx upload:**
   - PUT `ORATS Strikes Description 1.1.docx` to `s3://optionsrr-research-lake/orats-strikes/_docs/ORATS_Strikes_Description_1.1.docx`
   - Same metadata + idempotency rules + **`StorageClass='INTELLIGENT_TIERING'`**
6. **Manifest finalization:**
   - PUT manifest to `s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256` (LOCK-045 §4.1)
   - Set ContentType=`text/plain`; **omit StorageClass** (manifest is small text, will stay in Standard / Frequent Access tier naturally; Intelligent-Tiering 128 KiB monitoring floor would no-op anyway)
   - Verify by GetObject → byte-identical to local
7. **Post-upload local relocation (only on full success, opt-in via `--relocate`):**
   - `mkdir -p /Users/charleslyding/Library/Application Support/optionsrr/orats_historical_bulk_archive/`
   - `mv` source year dirs + docx into archive path
   - Leave a stub `/Users/charleslyding/Desktop/ORATS_Historical_Bulk/README.txt` pointing to new location + S3 URI
8. **Exit codes:** 0 success, 1 pre-flight failure, 2 partial-upload failure, 3 manifest mismatch, 4 missing `--yes`

### §3.2 `scripts/bootstrap_lake_iam.py` (~150-200 LOC)

IAM provisioning. **Run-once-then-document.** Idempotent (CreateRole returns EntityAlreadyExists → skip).

**Behavior:**
1. Create IAM role `OptionsRR-DevSurface-MacBook`:
   - Trust policy: trust this AWS account root (operator assumes via access key + STS)
   - Inline policy (`OptionsRR-LakeRW`) granting:
     - `s3:GetObject`, `s3:PutObject`, `s3:DeleteObject` on `arn:aws:s3:::optionsrr-research-lake/*`
     - `s3:ListBucket`, `s3:GetBucketLocation`, `s3:GetBucketVersioning` on `arn:aws:s3:::optionsrr-research-lake`
   - Tag `OptionsRR=DevSurface`
2. Create IAM role `OptionsRR-ExecutionHost-MacMini`:
   - Trust policy: trust this AWS account root
   - Inline policy (`OptionsRR-LakeRO`) granting:
     - `s3:GetObject` on `arn:aws:s3:::optionsrr-research-lake/*`
     - `s3:ListBucket`, `s3:GetBucketLocation` on `arn:aws:s3:::optionsrr-research-lake`
   - Explicit `Deny` on all `s3:Put*`, `s3:Delete*`, `s3:CreateBucket*`, `s3:PutBucketPolicy` on the lake bucket
   - Tag `OptionsRR=ExecutionHost`
3. Print STS AssumeRole sample commands for both roles to stdout for operator runbook
4. Write `infra/iam/optionsrr_lake_iam_state.json` capturing role ARNs + policy SHA256 + creation timestamps (versioned in git for audit)

**Note:** v1 does NOT wire Secrets Manager rotation (LOCK-045 §8.2 mentions Secrets Manager but defers to a later PR). For M1.0 the operator's local `~/.aws/credentials` is the only credential surface; both Mac mini and MacBook will use static access keys for now. A K-row in §14.2 should document this debt.

### §3.3 `scripts/apply_lake_lifecycle.py` (~100-150 LOC)

Apply lifecycle policy per LOCK-045 §3.1. Idempotent (PutBucketLifecycleConfiguration is a full replace; safe to re-run).

**Tier-assignment doctrine — Path A (LOCKED-IN):** Storage class is assigned at PutObject time, NOT via post-hoc lifecycle transition. Every writer (`upload_orats_bulk.py` in M1.0; `backfill_massive_bars.py` top-up in M1.1; the indices writer in M1.2; the ORATS transcode in M1.5; daily ORATS ingest in M1.5) MUST pass `StorageClass='INTELLIGENT_TIERING'` on every PutObject EXCEPT manifest writes to `_manifests/` (small text, stays Standard naturally).

**Rationale:** Avoids per-object lifecycle transition fees; objects land in correct tier instantly (no 24-48h Standard window for newly-uploaded data); sidesteps the S3 lifecycle `NotPrefix` limitation; one fewer rule to audit.

**Lifecycle rules (TWO total):**
1. **Rule `orats-raw-to-glacier-ir`:** Filter prefix `orats-strikes/raw/` → Transition to `GLACIER_IR` after 180 days from object creation. NoncurrentVersionExpiration 30 days. (Cold archive of raw zips once Parquet exists — per LOCK-045 §3.1.)
2. **Rule `manifest-versioning-cleanup`:** Filter prefix `_manifests/` → NoncurrentVersionExpiration 90 days. (Keeps old manifest versions for forensic recovery; expires after 90d.)

Write resulting policy JSON to `infra/lifecycle/optionsrr_lake_lifecycle.json` (versioned in git).

**Precedent for M1.1, M1.2, M1.5:** All future writers MUST follow the same Path A pattern. Inscribe this as K42 in the proposed doctrine updates (§3.6).

### §3.4 `tests/scripts/test_upload_orats_bulk.py`

Unit tests using `moto[s3]` (already a project dev-dep; if not, add to `pyproject.toml`):
- Bucket creation idempotency (run twice, same state)
- SHA256 manifest generation matches expected format (TWO spaces, basename only, sorted)
- Idempotent re-upload (HeadObject hit + metadata match → SKIP)
- Mismatched metadata triggers re-upload
- `--dry-run` writes nothing
- Public-access-block + versioning + encryption applied correctly
- **Every uploaded zip has `StorageClass='INTELLIGENT_TIERING'`** (assert via HeadObject in test)
- **Manifest object does NOT set StorageClass** (defaults to Standard)
- Lifecycle rules apply cleanly (exactly TWO rules: `orats-raw-to-glacier-ir` + `manifest-versioning-cleanup`)

### §3.5 `docs/runbooks/M1.0_orats_bulk_upload.md` (~200 lines)

Operator runbook. Walk through:
1. Pre-flight: `aws sts get-caller-identity`, disk space check, network sanity
2. Run `bootstrap_lake_iam.py` (one-time)
3. Run `upload_orats_bulk.py --dry-run` (verify counts + bucket state + IAM)
4. Run `upload_orats_bulk.py --yes` (the upload, ~estimated 6-12 hours wall clock at residential upstream)
5. Run `apply_lake_lifecycle.py` (one-time, post-upload)
6. Verify: `aws s3 ls s3://optionsrr-research-lake/orats-strikes/raw/ | wc -l` → 4,905
7. Verify: `aws s3api get-object --bucket optionsrr-research-lake --key _manifests/orats-strikes-raw.sha256 /tmp/m.txt && shasum -c /tmp/m.txt` (after re-pointing paths)
8. Operator runs `--relocate` step manually as final action
9. Rollback procedure (delete-versions to undo, only if catastrophic)

Include exact commands; include expected output snippets; include failure-mode triage.

### §3.6 Doctrine updates

In the same PR, append these rows (operator commits separately per D40 — agent only writes the proposed diff in a `proposed_doctrine_updates.md` artifact at repo root, NOT touching `optionsr_logs/decisions/**`):

- **§14.1 D-row** (new D45): "M1.0 ORATS bulk upload landed `<SHA>`; 4,905 zips at `s3://optionsrr-research-lake/orats-strikes/raw/`; manifest `s3://optionsrr-research-lake/_manifests/orats-strikes-raw.sha256`"
- **§14.2 K-row** (new K41): "Secrets Manager rotation for lake IAM DEFERRED; static access keys in operator's `~/.aws/credentials` is M1.0 credential surface. Future PR `pr/lake-iam-secrets-rotation`."
- **§14.2 K-row** (new K42): "Lake tier-assignment doctrine = Path A: `StorageClass='INTELLIGENT_TIERING'` set at PutObject time by every writer; lifecycle policy carries only the `orats-raw → Glacier IR after 180d` and `_manifests/ noncurrent expiry 90d` rules. All future writers (M1.1, M1.2, M1.5) MUST follow this pattern."
- **§14.5 status-log row 2026-06-26 (or later)**: "M1.0 ORATS bulk upload COMPLETE; substrate populated; M1.1 unblocked."

## §4. Out of scope (DO NOT do)

- Transcoding zips to Parquet (that's M1.5 PR-ORATS-INGEST-001)
- Writing `query_lake.py` (that's M1.4 PR-ORATS-LIB-001)
- Mac mini cache daemon (that's M1.5.5 PR-MINI-CACHE-001)
- Massive bars top-up (that's M1.1)
- Massive indices (that's M1.2)
- Regime service (that's M1.3)
- Any commits to `optionsr_logs/decisions/**` or `LOCK-*.md` (operator-only per D40)
- Any `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers (session doctrine)
- GPG signing on commits (`-S` BROKEN; drop it)

## §5. CI requirements

All existing CI must remain GREEN. New tests in §3.4 must run under `pytest`. The workflow set is the canonical 15 (per PR #173 baseline). Specifically:
- `pytest` green (incl. new moto-based tests)
- `lock_integrity` — manifest line count consistent (no changes to `lock_manifest.txt` expected; new LOCK files NOT created by this PR)
- `secret_scan` — no access keys committed (use env vars / boto3 default chain)
- `import_linter` — `scripts/` does NOT import from `src/optionsr/data/query_lake.py` (facade doesn't exist yet; ensure no premature import)

## §6. Commit / PR shape

- Branch: `pr/orats-upload-001` off `main@81bc4fe`
- Commits, in this order:
  1. `feat(scripts): add upload_orats_bulk.py + lifecycle + IAM bootstrap`
  2. `test(scripts): add moto-based tests for orats bulk upload`
  3. `docs(runbook): add M1.0 ORATS bulk upload runbook`
  4. `chore(infra): add lake IAM + lifecycle JSON state snapshots`
  5. `docs(proposal): proposed doctrine updates for D45/K41/2026-XX-XX status row`
- PR title: `feat(M1.0): ORATS bulk upload to research lake (PR-ORATS-UPLOAD-001)`
- PR body references LOCK-045 §3.1, §4.1, §8.1, §8.2 + master plan §14.5 2026-06-25 row
- Open PR; do NOT merge. Operator merges after dry-run validation.

## §7. Deliverable verification checklist (for operator review)

- [ ] `scripts/upload_orats_bulk.py` exists, argparse matches §3.1
- [ ] `scripts/bootstrap_lake_iam.py` exists, role names match LOCK-045 §8.2
- [ ] `scripts/apply_lake_lifecycle.py` exists, prefix rules match LOCK-045 §3.1
- [ ] `tests/scripts/test_upload_orats_bulk.py` exists, all moto tests pass locally
- [ ] `docs/runbooks/M1.0_orats_bulk_upload.md` exists, includes 9 sections per §3.5
- [ ] `infra/iam/optionsrr_lake_iam_state.json` (placeholder until bootstrap runs)
- [ ] `infra/lifecycle/optionsrr_lake_lifecycle.json` exists
- [ ] `proposed_doctrine_updates.md` at repo root exists for operator review
- [ ] No commits to `optionsr_logs/decisions/**` or `LOCK-*.md`
- [ ] No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`
- [ ] No `-S` GPG flag in any commit
- [ ] All 15 CI checks green
- [ ] PR open against `main`, branch `pr/orats-upload-001`

## §8. Estimated wall-clock

- Agent build phase: 2-4 hours (3 scripts + tests + runbook + doctrine proposal)
- Operator dry-run phase: 15-30 min
- Operator IAM bootstrap: 5 min
- Operator actual upload: 6-12 hours (175 GB at residential upstream; varies)
- Operator lifecycle apply + verify + relocate: 30 min
- PR merge: 5 min post-CI-green

**Total elapsed M1.0:** 1-2 days (mostly upload wait)

---

**Begin.**
