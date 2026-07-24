# Numbering note — LOCK-047 is RESERVED (Data Validation Doctrine), deliberately unwritten

**Date:** 2026-07-23
**Status:** INFORMATIONAL (not a ratified LOCK; intentionally NOT named `LOCK-047.md`
so it is excluded from the `lock_integrity` manifest check, from
`lock-ratification-completeness`, and from `lock-ledger-disk-sync` — the
`SEQUENCE_NOTE_LOCK-021_reserved.md` convention)
**Authority:** LOCK-050 D4.2

## The reservation

LOCK-047 is reserved for the **Data Validation Doctrine**. The reservation is
load-bearing: three obligations in ratified/active records point at it, and all three
remain open.

| Source | Obligation |
|---|---|
| `LOCK-045_amendment_002_vendor_mirror_bucket.md:127-128` | This amendment does not "Pre-ratify LOCK-047 (Data Validation Doctrine) — that LOCK is drafted after the PR-AUDIT-INTEGRITY-703-001 audit panel reports." |
| `LOCK-045_amendment_002_vendor_mirror_bucket.md:148-149` | "**LOCK-047 (forthcoming)** — Data Validation Doctrine; will scope audit tooling's read access to the mirror." |
| `LOCK-045_amendment_003_bucket_successor.md:51-52` | "**CI guard (deferred to LOCK-047):** `scripts/audit_substrate.py` will list all AWS resources named in LOCKs and fail CI if absent." |

Four-probe on 2026-07-23: no `LOCK-047*.md` exists on disk or anywhere in git history
(`git log --all -- 'optionsr_logs/decisions/LOCK-047*'` returns empty).

## Why it is not written now

Writing it today would inscribe placeholders — the LOCK-033 failure mode one number
later. Its inputs are open by the repo's own record:

- `optionsr_logs/audits/OptionsRR_Checkpoint_2026-07-07_M17_pre_drift_audit.md:136` —
  "**LOCK-047 Data Validation Doctrine** — blocked on Phase 4.5 findings".
- `optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md:433` — "to-be-created AFTER Phase
  4.5; LOCK drafting = operator (D40)".

Decisive inputs still unresolved at the time of this note: the sigma_trial /
sigma_SR measurement question, the R5 payoff-structure transport question, and DU-4
delisted-underlier retention.

## What governs in the meantime (nothing is ungoverned)

- **LOCK-048 amendment 002 Decision A3** (RATIFIED 2026-07-16,
  `LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md:134-139`):
  per-column validation with acceptance criteria declared BEFORE the run; NaN
  boundaries into `config/data_coverage.yaml`; alias/dedup registration so LOCK-035
  multiplicity binds from trial one; extended to `underlying_features` and the mirrors
  (row-count / coverage / PIT checks).
- **The publication-time rail in the same amendment**
  (`LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md:117-118`): every
  row carries `(event_date, published_at)`; features join only on `published_at ≤ t`;
  reader-enforced.
- **The §12A data-foundation audit conditions**: multiplicity and look-ahead controls
  are DF-6 preconditions, not parallel work, and the discovery budget is finite.

## Unblock condition

LOCK-047 is drafted when ALL of the following hold: (1) the DF-4 data-foundation work
is complete; (2) DU-4 delisted-underlier retention is verified against the Massive bar
histories; (3) the R5 payoff-transport validation campaign has reported. Its skeleton
already exists at
`optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md:117-139`
("## LOCK-047 doctrine — what should land"), including a proposed amendment-001
scheduling corp-actions reference audits against every corp-actions ingest, and can be
lifted when the gate opens.

Until then the number **047 stays RESERVED and MUST NOT be taken by another record.**
