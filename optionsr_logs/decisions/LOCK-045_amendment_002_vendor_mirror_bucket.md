# LOCK-045 Amendment 002 — Vendor-Mirror Bucket Carve-Out (PR-INGEST-703-001)

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

**Status:** ACTIVE — ratified by operator 2026-07-04 ("proceed — LOCK-045 Amendment 002 text ratified as drafted"); numbering ruling: am-002 stands, DRF-005 rationale renumbers to am-003
**Date drafted:** 2026-07-04
**Operator:** Charles Lyding
**Amends:** LOCK-045 (Research Lake: Substrate Topology, Facade Contract, and Cache Freshness) — §3/§4.2 (OD-D scope), §6.1 (facade sole-reader), §8.2 (credentials), §8.3 (CI allowlist)
**Authority:** Operator ruling 2026-07-04 ("proceed — push authorized" sequence, Item 3: vendor-mirror bucket carve-out); PR-INGEST-703-001 Lead prompt
**Supporting evidence:** PR-INGEST-703-001 (Computer, 2026-07-04); `OptionsRR_Checkpoint_2026-07-03_post_DeltaPatch.md`

---

## Numbering note (operator attention required at ratification)

`docs/HANDOFF_STATE.md` v1 reserves "LOCK-045 amendment-002" for the DRF-005
M1.5 PIVOT rationale (Claude co-work, PENDING). The operator's 2026-07-04
sequence ruling explicitly assigned **this** carve-out to Amendment 002.
Consequence if ratified as-is: the DRF-005 rationale amendment becomes
**LOCK-045 am-003**, and the HANDOFF_STATE row is updated at its next
revision. If the operator prefers to preserve 002 for DRF-005, this file is
renamed to `LOCK-045_amendment_003_vendor_mirror_bucket.md` before
ratification — no other content changes required.

---

## Context

PR-INGEST-703-001 creates a **verbatim vendor-mirror S3 bucket**
`optionsrr-703-research-569016464204` (account 569016464204, us-east-1)
holding byte-identical copies of three vendor datasets: Massive stocks
day+minute aggregates, Massive indices day+minute aggregates, and the
ORATS SMV Strikes bulk (4,903 zips, 2007→2026).

LOCK-045 OD-D established a **single-bucket doctrine** for the research
lake (`optionsrr-research-lake`): substrate isolation by prefix, not
bucket, to minimize IAM/lifecycle/CloudTrail surface area (§4.2). A second
bucket therefore requires an explicit doctrine carve-out, not a silent
exception. This amendment provides it.

**Why a separate bucket rather than a prefix in the lake:** the mirror
tier is (a) verbatim vendor bytes with no transcode/curation — mixing it
into the curated lake blurs the §5 transcode contract's provenance
boundary; (b) the future substrate for the 4-expert data-integrity audit
(PR-AUDIT-INTEGRITY-703-001 → LOCK-047 Data Validation Doctrine), which
wants an immutable, quant-inaccessible reference copy; (c) writable by a
vendor-credential ingest path that should never hold IAM rights to the
curated lake (blast-radius isolation).

---

## Sub-decisions

### am-002-1 — OD-D scope clarification + mirror-bucket charter

OD-D's single-bucket doctrine is scoped to the **curated research lake**.
It remains fully in force: all curated/transcoded/quant-readable substrates
live in `optionsrr-research-lake` under prefix isolation per §4.

`optionsrr-703-research-569016464204` is chartered as the **verbatim
vendor-mirror tier**, outside the lake:

- Content: byte-identical vendor objects only (no gzip re-encoding, no
  schema mutation, no transcode, no curation).
- Layout: `massive/us_stocks_sip/{day_aggs_v1,minute_aggs_v1}/...`,
  `massive/us_indices/{day_aggs_v1,minute_aggs_v1}/...`,
  `orats/smv_strikes/YYYY/ORATS_SMV_Strikes_YYYYMMDD.zip`,
  `_manifests/ingest_703_*.json`.
- Configuration: private ACL, all public access blocked, versioning
  ENABLED, default SSE-S3 (AES256) encryption.
- Immutability discipline: objects are write-once; corrections happen by
  re-ingest (versioning preserves history), never by in-place mutation.

### am-002-2 — Read/write paths (facade unchanged)

- `src/optionsr/data/query_lake.py` does **NOT** gain access to the mirror
  bucket. §6.1 sole-entry-point doctrine is unchanged: quant, agent, and
  backtest code never reads the mirror.
- Legal writers to the mirror: `scripts/ingest_massive_flatfiles.py`
  (Massive flat-files → mirror, streaming GetObject→PutObject) and
  operator-run `aws s3 sync` (local ORATS bulk → mirror).
- Legal readers of the mirror: the forthcoming PR-AUDIT-INTEGRITY-703-001
  audit tooling (scoped when LOCK-047 is inscribed) and operator ad-hoc
  inspection.
- §8.3 CI allowlist gains exactly ONE entry in the same PR that adds the
  script: `scripts/ingest_massive_flatfiles.py`. No other allowlist
  changes.

### am-002-3 — Vendor credential handling

- Massive flat-files credentials (endpoint `https://files.massive.com`,
  bucket `flatfiles`) live ONLY in AWS Secrets Manager under secret name
  `optionsrr/massive_flatfiles` with keys `access_key_id`,
  `secret_access_key`, `endpoint`, `bucket`.
- Never committed to the repo; no dotenv files; no env-var exports in
  committed scripts. The ingest script reads Secrets Manager at runtime.
- The key pair circulated in the 2026-07-04 PR-INGEST-703-001 directive is
  COMPROMISED by definition (pasted into chat/screenshot). Sequence:
  Secrets Manager write of current key → operator rotates on Massive
  dashboard → Secrets Manager updated with rotated key → only then may
  ingest run. First ingest run against the un-rotated key is a doctrine
  violation.

### am-002-4 — Manifest discipline

Every ingest run writes a JSON manifest to
`s3://optionsrr-703-research-569016464204/_manifests/` (per-dataset), and
the merged master manifest is committed to the repo at
`data/manifests/ingest_703_master_YYYY-MM-DD.json` (object counts, byte
totals, date ranges, source endpoints, SHA256 where computed). The
repo-committed manifest is the durable audit record; the in-bucket copy is
the operational record.

---

## Non-goals

This amendment does **not**:

- Modify lake topology (§3), prefix layout (§4), transcode contract (§5),
  facade API (§6), or cache SLA (§7) for `optionsrr-research-lake`.
- Authorize any quant-code read path against the mirror bucket.
- Authorize deletion or migration of any legacy bucket.
- Pre-ratify LOCK-047 (Data Validation Doctrine) — that LOCK is drafted
  after the PR-AUDIT-INTEGRITY-703-001 audit panel reports.
- Touch trades/quotes/values vendor files (out of PR-INGEST-703-001 scope).

## Manifest entry

Upon ratification, the operator appends to
`optionsr_logs/decisions/lock_manifest.txt`:

```
<sha256>  LOCK-045_amendment_002_vendor_mirror_bucket.md
```

Separate manifest entry, not a modification of LOCK-045's existing entry,
per the LOCK-023 / LOCK-029 / LOCK-040 amendment precedent.

## Cross-references

- **LOCK-045** — §3/§4.2 (OD-D single-bucket, now scoped to curated lake),
  §6.1 (facade sole-reader, unchanged), §8.2 (credentials), §8.3 (CI
  allowlist, +1 entry).
- **LOCK-047 (forthcoming)** — Data Validation Doctrine; will scope audit
  tooling's read access to the mirror.
- **PR-INGEST-703-001** — the ingest this amendment authorizes.
- **DRF-005** — M1.5 PIVOT rationale amendment renumbers to LOCK-045
  am-003 (see Numbering note).
- **D40** — operator-only-write on `optionsr_logs/decisions/**`; this file
  drafted by Cursor under explicit operator clearance (2026-07-04 sequence
  ruling), ratification pending.
- **D54/D55** — four-orchestrator model; Cursor sole commit seam.

## Provenance

Drafted by Cursor (Fable 5) under operator directive 2026-07-04, from
PR-INGEST-703-001 (Computer) and LOCK-045 on-disk text. DRAFT until the
operator ACKs the amendment text; the ACK is recorded by flipping Status to
ACTIVE in a follow-up commit.

---

**End of amendment.**

---

## Post-ratification addendum — 2026-07-04 (empirical)

This addendum records field observations from PR-INGEST-703-001 Phase 2 smoke; it does **not** amend the ratified decision.

**Rolling-floor granularity (see L41):** Massive Developer plan enforces retention at object granularity on GetObject, not at prefix granularity on List. Mirror runs near the today−10y boundary will observe a mix of granted and denied objects within a single prefix. Manifest schema was extended additively with `skipped_403_objects` and `skipped_403_dates` to capture this without failing the run.

**Retry catch-set:** Network-layer retry policy for GetObject/PutObject uses botocore `ConnectionError`, `EndpointConnectionError`, `HTTPClientError`, `ReadTimeoutError` and stdlib `ConnectionError`, `TimeoutError`. Each retry re-runs the full GetObject→PutObject closure; no partial-stream resume. `AccessDenied` (403) is explicitly outside the retry set and is handled by the counting path above.

**Smoke evidence:** 2026-07-04 re-run on `us_stocks_sip/day_aggs_v1/2016/` — 252 listed, 126 already-present (idempotent), 126 skipped_403_objects across dates `[2016-01-04, 2016-07-01]`, 0 copied, 0 non-403 errors, manifest byte-identical between S3 (`_manifests/ingest_703_stocks_2026-07-04.json`) and repo (`data/manifests/…`).

**Operator override still in effect:** am-002-3 credential rotation deferred until smoke-green ingest path is proven end-to-end. This smoke satisfies the object-copy path; full stocks ingest (day+minute, 2016→2026) is the next proof point. Rotation remains queued and un-executed.
