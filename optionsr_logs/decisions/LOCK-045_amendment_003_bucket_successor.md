# LOCK-045 — Amendment 003 — Bucket Successor Rename

**Amendment date:** 2026-07-05
**Amends:** LOCK-045 body + amendment 002 (no amendment 001 exists for LOCK-045; the prompt's reference to "am-001" was a discovery-pass artifact)
**Operator:** Charles Lyding (root user, account 569016464204)
**Ratified via:** PR-DRIFT-045-am-003

## Change summary

The S3 bucket `optionsrr-research-lake` — named as the research substrate in
LOCK-045 body and amendment 002 — was **deleted** by the operator on
**2026-07-04 00:47:52 EDT** as part of a consolidation sweep that removed six
legacy buckets. The successor substrate is
**`optionsrr-703-research-569016464204`**, created 2026-07-04 01:29:16 EDT and
in active use since.

## CloudTrail evidence

Six DeleteBucket events on 2026-07-04 EDT (root user, console):

- 00:43:39 `optionsr-tf-state-569016464204`
- 00:44:06 `optionsrr-models-569016464204`
- 00:45:07 `optionsrr-orats-569016464204`
- 00:45:46 `optionsrr-data-569016464204`
- **00:47:52 `optionsrr-research-lake`**
- 00:50:03 `optionsrr-massive-bars-569016464204`

One CreateBucket event:

- 01:29:16 `optionsrr-703-research-569016464204`

## Ratifications

1. **Canonical bucket name:** `optionsrr-703-research-569016464204`.
2. **Symbolic access:** all Python code MUST reference the bucket via
   `optionsr.lib.buckets.OPTIONSRR_RESEARCH_BUCKET`. Literal
   `optionsrr-703-research-569016464204` is a lint failure **except**:
   (a) `src/optionsr/lib/buckets.py` (source of truth for the default),
   (b) `.env.example` (env-var documentation),
   (c) YAML/JSON configs (declarative, non-code — must carry
   canonical-source comment). All other occurrences in `src/**`,
   `scripts/**`, `tests/**` are lint failures.
3. **Doctrine preservation:** prior LOCKs (009-v2, 012, 013, 014, 043,
   045 body, 045 am-002) retain their original bucket names as ratified.
   Each gets a successor-note callout at the top pointing here. **No LOCK
   body rewrite.**
4. **M1.1 corp-actions loss:** the M1.1 corporate-actions reference dataset
   was deleted with `optionsrr-research-lake` and MUST be re-pulled from
   Massive REST before any strategy consuming corp-actions can run. Tracked
   as Phase 3.5 P0-Coverage.
5. **CI guard (deferred to LOCK-047):** `scripts/audit_substrate.py` will
   list all AWS resources named in LOCKs and fail CI if absent.
6. **Environment override:** `OPTIONSRR_RESEARCH_BUCKET` env var overrides
   the default in `src/optionsr/lib/buckets.py` — used for local dev /
   sandbox / paper-testing against a scratch bucket.

## Non-goals

- Rewriting historical LOCK bodies.
- Restoring the deleted `optionsrr-research-lake` contents (impossible — no
  cross-region replication was configured; operator confirmed teardown was
  intentional).
- Rotating the compromised Massive access key (deferred per LOCK-045
  am-002 §3 override; separate ticket).

## Manifest

- Hash-refresh required: LOCK-045 body and am-002, plus LOCK-009-v2,
  LOCK-012, LOCK-013, LOCK-014, LOCK-043 (each gets a successor-note
  byte-change).
- New manifest entry for this amendment (am-003).
- Verify with `scripts/verify_lock_manifest.py` (shipped in the same PR —
  first amendment to require simultaneous multi-LOCK hash refresh).
