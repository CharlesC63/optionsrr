# Drift Register — 2026-06-30

**Filename on disk:** `optionsr_logs/audits/drift_register_2026-06-30.md`
**Companion to:** `optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md` (Δ12)
**Applied via:** `OptionsRR_MasterPlan_DeltaPatch_2026-07-03.md` — Slot 2 of 8-slot ceremony
**Authored:** 2026-07-03 (late evening, post-Slot-1)
**Author seam:** Perplexity Computer (memo draft) → Cursor (commit per D55)

---

## Provenance & Composition Note

This register is a **composed consolidation** of pre-existing drift findings recorded across two on-disk sources. It is **not a verbatim copy** of a single prior artifact — the underlying audit surface was distributed across (a) the M12 audit synthesis and (b) the M12 coverage ratification checkpoint. Δ12 of the 2026-06-30 Δ Patch called for a unified register; this file satisfies that Δ.

**Source A** — `optionsr_logs/audits/audit_2026-06-30_synthesis.md` §3 (lines 31-45): DRF-001 through DRF-011.
**Source B** — `optionsr_logs/checkpoints/OptionsRR_M12_coverage_ratification_2026-06-30.md` (lines 92-93): DRF-012 and DRF-013.

Row content below preserves each item's substance from its source; column organization and Slot-1 disposition annotations are added here for register-form utility. No new drift items are introduced.

---

## Register (13 items)

| ID | Item | Severity | Source Lens | Queue | Status (2026-07-03) |
|---|---|---|---|---|---|
| DRF-001 | LOCK-045 still marked "Status: DRAFT (pre-operator-commit)" despite being cited as authority in downstream memos | MEDIUM | audit_synthesis §3 | PR-DOC-002 | OPEN |
| DRF-002 | "175 GB" figure appears in MP v2 lines 1749/1878/2445/2541/2547 vs on-disk reality of 169 GiB (post-M12 coverage ratification) | LOW→HIGH | audit_synthesis §3 | PR-DOC-002 | OPEN |
| DRF-003 | Lessons L20-L23 and L30-L32 lack a home outside checkpoints — `docs/lessons.md` on-disk tail was L05 at register-authoring time | MEDIUM | audit_synthesis §3 | PR-DOC-002 | **RESOLVED 2026-07-03** via Slot 1 SHA `13f1c349…` (Δ11 appended L20-L34 to `docs/lessons.md`) |
| DRF-004 | L32 iCloud mutation-risk lesson exists in checkpoint only; `.gitignore` guard commit is still parked in `stash@{0}` and not applied to working tree | **HIGH** | audit_synthesis §3 | URGENT (pre-PR-CLEAN-002 or standalone hygiene branch) | **OPEN** — stash@{0} still parked; repo still under `~/Documents/` per Todo #41 |
| DRF-005 | M1.5 PIVOT (INGEST→PROBE, fugu HALT cycle) has no companion entry in `optionsr_logs/decisions/` | **HIGH** | audit_synthesis §3 | Before PR-ORATS-INGEST-002 dispatch | OPEN — LOCK-045 am-002 draft is Todo #23 |
| DRF-006 | LOCK-043 header reads "DRAFT v2" while D39 in decisions log records status = PAUSED | LOW | audit_synthesis §3 | PR-DOC-002 | OPEN |
| DRF-007 | LOCK-045 §5.2 transcode contract assumes 39-col schema; probe evidence shows 37↔39 col reality across bulk shards | WARN | audit_synthesis §3 | Before PR-ORATS-INGEST-002 dispatch | OPEN — LOCK-045 §5.2 rewrite is Todo #24 |
| DRF-008 | D40 (operator-only-write on `optionsr_logs/decisions/**` + `LOCK-*.md`) is doctrinal-only; `.github/CODEOWNERS` file is absent | MEDIUM | audit_synthesis §3 | PR-DOC-002 | OPEN — Todo #43 |
| DRF-009 | L24-L29 exist inside the ORATS probe lead prompt only; not yet propagated to `docs/lessons.md` | LOW | audit_synthesis §3 | PR-DOC-002 | **PARTIALLY RESOLVED 2026-07-03** — Slot 1 (Δ11) appended L20-L34, which includes L24-L29 as part of that block; verify range coverage during Slot 7 close-out |
| DRF-010 | `orats-strikes/_docs/` prefix used inside the bucket is not declared in LOCK-045 §4.1 prefix table | LOW | audit_synthesis §3 | PR-DOC-002 | OPEN |
| DRF-011 | `EXPECTED_ZIP_COUNT = 4_905` constant vs on-disk reality of 4,903 shards | INFO | audit_synthesis §3 | PR-DOC-002 | OPEN |
| DRF-012 | Add coverage-floor callout to LOCK-045 §4.1 for the massive-indices prefix (per M12 ratification) | LOW | M12 ratification checkpoint (lines 92-93) | PR-DOC-002 | OPEN |
| DRF-013 | Add clarifying footnote to LOCK-046 §6: "concrete-symbol-list is implementation-defined; degradation surface is `RegimeAxis.available: bool`" | LOW | M12 ratification checkpoint (lines 92-93) | PR-DOC-002 or standalone LOCK-046 amendment | OPEN |

---

## Queue Summary

- **URGENT (pre-INGEST-002 or standalone hygiene branch):** DRF-004, DRF-005, DRF-007
- **PR-DOC-002 sweep:** DRF-001, DRF-002, DRF-006, DRF-008, DRF-009, DRF-010, DRF-011, DRF-012, DRF-013 (Todo #44)
- **Already resolved by Slot 1:** DRF-003 (fully), DRF-009 (partially — verify)

## Field Definitions

- **Severity** — Impact classification from source audit. `WARN` and `INFO` are audit-native tags; `LOW/MEDIUM/HIGH` are impact-weighted.
- **Source Lens** — Which on-disk audit surface first recorded the item.
- **Queue** — Where the item is scheduled for disposition per current Todo list + LOCK-045 amendment cadence.
- **Status** — Snapshot as of 2026-07-03 late evening (post-Slot-1 of Δ Patch 2026-07-03 application).

---

## Notes on Register Discipline (forward)

1. Future drift items land here first, then either flow into PR-DOC-002 sweep or a targeted PR / LOCK amendment.
2. Any status change (OPEN → RESOLVED) must reference the resolving commit SHA in the Status column.
3. Register is operator-only-write via D40 gate (this file lives under `optionsr_logs/audits/`, which inherits from `optionsr_logs/**` protection scope — confirm during CODEOWNERS install per DRF-008).
4. If a future audit surface introduces new items, append DRF-014+ preserving numeric monotonicity — do not reuse retired IDs.

---

## 2026-07-05 — LOCK-045 am-002 factually inconsistent at ratification

- **Ratified:** 2026-07-04 (post `aa414f1`)
- **Named substrate:** `optionsrr-research-lake`
- **Substrate state at ratification:** DELETED 2026-07-04 00:47:52 EDT (before am-002 was written)
- **Detected:** 2026-07-05 ~21:10 EDT via CloudTrail forensics during Phase 3.5 audit debrief
- **Resolution:** LOCK-045 am-003 (bucket successor rename), full drift-scrub PR (PR-DRIFT-045-am-003)
- **Consequence:** M1.1 corp-actions reference lost with `optionsrr-research-lake`; re-pull from Massive REST tracked as Phase 3.5 P0-Coverage
- **Lesson:** L42 (docs/lessons.md)

---

## 2026-07-07 — Δ9 memo draft contains known-false D50 dividends figure (unapplied-memo hazard)

2026-07-07 — Δ9 memo draft (`optionsr_logs/archaeology/doctrine_memos/OptionsRR_MasterPlan_DeltaPatch_2026-06-30.md`) contains D50 row with known-false "1,000,000 dividends" figure (pagination-cap artifact). True count 2,032,074 per PR #192 (61feafd). Any future Δ20 that applies this memo verbatim MUST substitute the corrected figure. Confabulation event triggered this entry (see PR #192 comment).

---

**End of register.**
