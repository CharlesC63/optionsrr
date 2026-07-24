# LOCK-050 — Ledger ratification completeness, amendment-base integrity, and phantom-number release

**Status:** RATIFIED — drafted by the build session under the operator's explicit
in-session delegation of LOCK-fix authority (SESSION-19, 2026-07-23: "I give you
authority for fixes including lock fixes. please fix."), acting on the Fable-5
institutional LOCK/architecture audit
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, findings G5 / G6 / G9,
Recommendations R7 / R8). Effective on the operator's squash-merge of the pull request
that lands this file, which `docs/master_plan/MASTER_PLAN_v2.md` §6.4 step 5 defines as
"the constitutional commit". This is a NEW top-level LOCK, not an amendment; nothing in
this file asserts that ratification has already occurred.
**Date:** 2026-07-23
**Amends:** LOCK-041 §D6 (registry immutable-field list) — narrowly, per D1.2 below.
LOCK-045 and LOCK-046 status lines are CORRECTED, not amended (D2). **LOCK-040 is NOT
amended and its §D5 charter gate is not exercised**: hermes is RETIRED, not instantiated
(D1).
**Supersedes:** nothing.
**Number provenance:** LOCK-048 is the highest LOCK record on disk at drafting time.
LOCK-044 is reserved by `LOCK-043_intrinio_substrate_and_regime_service.md:410`
("**LOCK-044 (provisional name):** any future live-trading substrate decision").
LOCK-047 is reserved by reference for the Data Validation Doctrine
(`LOCK-045_amendment_002_vendor_mirror_bucket.md:127-128` and `:148-149`;
`LOCK-045_amendment_003_bucket_successor.md:51-52`) and is deliberately NOT taken
here (D4.2). LOCK-049 is allocated in this same governance cycle to the one-way
ratification-channel record. This record takes **050**.
**Scope:** `optionsr_logs/decisions/**`, `quants/_registry.yaml`,
`.github/workflows/lock-ratification-completeness.yml`, the ORATS/Massive data-source
hard rule in `CLAUDE.md`, and the §6 LOCK-ledger rows of
`docs/master_plan/MASTER_PLAN_v2.md`.
**No change to:** `lib/afml/gates.py` constants, the four-metric ship rule,
LOCK-027 / LOCK-035 / LOCK-036 methodology, any broker or ladder code,
`src/optionsr/contracts.py`, `models/registry.yaml`, book rosters, the strikes
universe, or any data-substrate decision. `optionsr_logs/research/KILL` stays
present and the research loop stays hard-paused.
**Bundling rationale:** these four decisions share one artifact surface — the LOCK
ledger's own ratification ceremony. Ratifying them separately would fragment
manifest entries and leave dependent sub-decisions stalled (the LOCK-043
six-sub-decision precedent).

---

## D1 — hermes RETIREMENT, and correction authority over registry immutable fields

**D1.1 — hermes is RETIRED, not instantiated.** The quant `hermes` was scaffolded on
branch `quant/hermes` (`57f50c4`) on 2026-07-08, but its charter was never landed to
`main` and the LOCK-040 §D5 instantiation ceremony was never completed. Under
`LOCK-040_per_quant_charter.md:111` ("a charter failing any of §D5 (1)–(4) is treated as
not instantiated"), hermes has therefore never been a live quant, and its registry
`status: active` is a false ledger fact. LOCK-048 D1.2 then SUPERSEDED the
persistent-registry single-quant experiment as the GENERATIVE path with the ephemeral
Quant Army; LOCK-041 §D9 (`LOCK-041_quant_worktree_infra.md:297-299`) had already
self-excluded "the first actual quant" from LOCK-041's own scope. hermes has effectively
zero footprint on `main` — the only occurrence outside `quants/` and its own stale branch
is a lint-test fixture string (`tests/quants/test_lint_quant_charter.py:275-276`). This
record RETIRES the identity so the ledger states something true. It does NOT delete the
entry, the `quant/hermes` branch, or any worktree: LOCK-041 §D6 preserves retired history.

**D1.2 — Correction exception (this is the amendment to LOCK-041 §D6).** LOCK-041 §D6's
immutable-field rule (`LOCK-041_quant_worktree_infra.md:214-215`: "Existing entries'
`id`, `authority_class`, `created_at`, `lock_ref` are IMMUTABLE.") is amended by adding
the following standing exception. LOCK-041's body is NOT edited in place; the exception
is inscribed here and binds by reference.

> **Correction exception (LOCK-050 D1.2).** An `authority_class` or `lock_ref` value on
> an existing `quants/_registry.yaml` entry MAY be corrected by a ratified LOCK that
> names the entry, the old value, the new value, and the defect being corrected. The
> correction is recorded in that LOCK, not in a YAML comment. Immutability binds every
> actor EXCEPT a ratified LOCK; absent this exception a mis-recorded field would be
> permanently unfixable, which is not what §D6 was written to achieve. `id` and
> `created_at` remain unconditionally immutable, and `status` continues to move only
> under the §D6 `active -> retired` rule.

**D1.3 — Applying D1.2 and the §D6 retirement rule to the `hermes` entry of
`quants/_registry.yaml`:**

| Field | Old value | New value | Basis |
|---|---|---|---|
| `authority_class` | `llm_advisory` | `hybrid` | Correction under D1.2. The operator's 2026-07-10 ruling was written into the file at `b79cf7b` before any LOCK authorized the mutation; LOCK-048 D1.4 (`LOCK-048_quant_army_activation_and_strikes_universe.md:36-44`) recorded the ruling and disclaimed LOCK-040 §D4 / §D6, but never reached LOCK-041 §D6 — the section the mutation actually violated. The value already reads `hybrid` on disk; this record ratifies that value rather than changing it. |
| `status` | `active` | `retired` | The identity was never instantiated (D1.1). This is the ordinary LOCK-041 §D6 `active -> retired` transition, not a D1.2 correction. |
| `retired_at` | `null` | `"2026-07-24"` | Set in the SAME commit as the status flip, per LOCK-041 §D6. |
| `retired_lock_ref` | `null` | `LOCK-050` | This record is the retiring authority. |

`id`, `created_at`, and `lock_ref` are UNCHANGED. `lock_ref` is deliberately left at its
2026-07-08 append value `LOCK-041`: a RETIRED identity is not being ratified, so no
`lock_ref` correction is warranted, and leaving it avoids a second immutable-field
mutation. Only `authority_class` (already `hybrid` on disk), `status`, `retired_at`, and
`retired_lock_ref` are touched — a four-field edit.

**D1.4 — Enforcement note, stated accurately.** `.claude/hooks/quant-registry-check.sh`
exists in the tree but is **not installed as a git hook in this repository**:
`.git/hooks/pre-commit` is a symlink to `.claude/hooks/quant-charter-check.sh`,
`core.hooksPath` is unset, worktrees share that hooks directory, and no workflow under
`.github/workflows/` invokes `scripts/lint_quant_registry.py`. The D1.3 registry edit
therefore trips no live gate. Because `authority_class` is unchanged on disk and the
`status`/`retired_at`/`retired_lock_ref` moves are the ordinary §D6 retirement transition,
`scripts/lint_quant_registry.py --base origin/main` reports NO immutable-field violation
(unlike a `lock_ref` mutation, which this retirement deliberately avoids). **`git commit
--no-verify` MUST NOT be used** for any commit in this record: the hook that IS installed
is the LOCK-040 §D5(1) charter lint, and suppressing it is never warranted. Wiring the
registry hook to git is NOT authorized by this record and is left as an open operator item.

---

## D2 — LOCK-045 and LOCK-046 are ratified as-is by status-line correction

**D2.1.** LOCK-045 and LOCK-046 were ratified by the operator on 2026-06-26 — at
`81bc4fe` ("lock: ratify LOCK-045 research lake substrate and facade") and at
`8eecc31` ("PR-REGIME-001: regime feature surface (LOCK-046) (#177)") respectively —
and are already recorded ACTIVE, with those ratification commits named, in the
master-plan §6.3 data-substrate ledger. Only their `**Status:**` header lines were
never flipped from `DRAFT (pre-operator-commit)`. This is a ceremony omission, not an
open question of authority; the ledger and the LOCK files were in direct contradiction.

**D2.2.** Both are RATIFIED AS-IS. They are NOT re-issued under new numbers. Re-issue
is rejected because: (a) an ACTIVE amendment (LOCK-045 amendment 002) and a further
amendment record (amendment 003) already chain to LOCK-045; (b) LOCK-046 is
load-bearing in shipped code — `src/optionsr/contracts.py` declares `RegimeAxis`,
`RegimeFeatures`, `RegimeCalendar`, and `RegimeSnapshot` under
`@stable_contract(version="1.0.0", lock="LOCK-046")`, so re-numbering would force a
contract-compat break to fix a header; (c) the master-plan ledger already asserts
ACTIVE for both.

**D2.3.** The status-line edit is a CORRECTION and is permitted here by the LOCK-048
amendment 001 precedent (`LOCK-048_amendment_001_cores_summaries_universe.md:4-7`:
"This status line was mechanically updated from the staged DRAFT header in the same PR
that ships the authorized P1.3 work (operator merge ratifies the byte change; manifest
hash re-pinned in the same commit …)"). No other byte of either LOCK changes. Both
manifest hashes are re-pinned in the SAME commit, per the `lock_integrity` contract.
This is the only re-pin of an existing `lock_manifest.txt` line that LOCK-050
authorizes.

**D2.4.** After D2.3, zero manifested LOCK records carry a DRAFT status of any kind.
That is the precondition for D3.4.

---

## D3 — No ACTIVE-class amendment sits on a non-ACTIVE base

**D3.1 — Rule, stated to match the enforcement exactly.** An amendment record whose
filename matches `LOCK-NNN_amendment_*.md` may carry an ACTIVE-class status (`ACTIVE`,
`RATIFIED`, `LOCKED`, or `ESTABLISHED`) only if at least one **non-amendment**
`LOCK-NNN*.md` file on disk carries an ACTIVE-class status. An amendment whose base is
`DRAFT`, `Proposed for amendment`, `VOIDED`, `RETIRED`, `FOLDED`, or carries no Status
line at all may be staged in `optionsr_logs/decisions/_staging/`, but may not be
ratified until the base is ratified or a superseding base is named in a new record.

**D3.2 — Explicit scope limit (do not read D3.1 more broadly than this).** The base is
resolved from the FILENAME number `NNN`. This rule does NOT parse the `**Amends:**`
line, and it does NOT bind LOCK records that amend another record while carrying a
plain `LOCK-NNN_<slug>.md` name. `LOCK-035` (Amends: LOCK-027), `LOCK-036` (Amends:
LOCK-035), and `LOCK-043` (Amends: D11 / D12 / D26 — not LOCK ids) are therefore OUT of
scope, as is the intra-chain reference in `LOCK-045_amendment_003_bucket_successor.md`
("LOCK-045 body + amendment 002"). Extending the rule to `Amends:`-declared bases
requires a NEW LOCK that also ships the matching enforcement. No rule is inscribed here
that the CI does not implement.

**D3.3 — Enforcement (CI).** `.github/workflows/lock-ratification-completeness.yml`,
step **"Verify no ACTIVE amendment sits on a non-ACTIVE base (LOCK-050 D3)"**.
Amendments whose OWN status is not ACTIVE-class are skipped — they assert no authority.
An amendment named for a base number with no non-amendment file on disk is an error.

**D3.4 — Corollary: the DRAFT qualifier allowlist is DELETED** from the first step of
the same workflow. The `DRAFT v2` and `DRAFT (pre-operator-commit)` exemptions are
removed. The only two files the allowlist ever covered were LOCK-045 and LOCK-046,
whose DRAFT headers were the ratification-ceremony omissions corrected in D2. Staged
drafts live in `optionsr_logs/decisions/_staging/` and are never manifested; a
manifested LOCK is by definition past the ratification boundary. A qualifier allowlist
MUST NOT be reintroduced.

**D3.5 — Known residual hole, recorded and deliberately NOT closed.** Four manifested
records carry no `**Status:**` line at all — `LOCK-023_amendment_001_strategy_005_card_reconciliation.md`,
`LOCK-023_closeout_all_30_strategies_etched.md`, `LOCK-024_decision_record.md`, and
`LOCK-045_amendment_003_bucket_successor.md` — and therefore pass both guards
vacuously. Retrofitting a Status line onto an already-ratified record would be an
in-place edit of ratified text and is NOT authorized here. A future LOCK may require a
Status line for NEW records only.

---

## D4 — Phantom-number release: LOCK-033 vacated, LOCK-047 formally reserved

**D4.1 — LOCK-033 is VACATED PERMANENTLY.** It was never written (four-probe negative
including full git history: `git log --all -- 'optionsr_logs/decisions/LOCK-033*'` is
empty). It was reserved by `LOCK-034_charter_v2.md:16-18` for "the in-flight
universe-expansion record (Massive-canonical-bars + 134-ticker tiers)", and
`LOCK-035_generated_family_multiplicity.md:20` already declared it unused. Its entire
intended substance has since been ratified elsewhere: universe expansion by LOCK-048
Decision 2 (predicate-derived strikes-chain membership), and the vendor/ingress
doctrine that carries the Massive-canonical-bars half by LOCK-048 amendment 001
Decision A1 (`LOCK-048_amendment_001_cores_summaries_universe.md:21-30`). The number is
retired; **no future record may take it.**
`optionsr_logs/decisions/SEQUENCE_NOTE_LOCK-033_vacated.md` records this. Every
doctrine sentence anchored to "pending LOCK-033" is re-anchored — in particular the
ORATS/Massive hard rule in `CLAUDE.md`, which is corrected under this decision to cite
**both** LOCK-048 D2 and LOCK-048 am-001 A1. (Citing D2 alone, as Fable-5 R8 proposed,
would be insufficient: LOCK-048 Decision 2 governs the ORATS strikes universe and
mentions neither Massive nor bars.)

**D4.2 — LOCK-047 remains RESERVED and is NOT written now.** Its inputs are still open
by the repo's own record:
`optionsr_logs/audits/OptionsRR_Checkpoint_2026-07-07_M17_pre_drift_audit.md:136`
("**LOCK-047 Data Validation Doctrine** — blocked on Phase 4.5 findings") and
`optionsr_logs/memos/BUILDOUT_PLAN_2026-07-08.md:433` ("to-be-created AFTER Phase 4.5;
LOCK drafting = operator (D40)"). Writing it today would inscribe placeholders — the
LOCK-033 failure mode one number later. Nothing is ungoverned in the interim: LOCK-048
amendment 002 Decision A3 is RATIFIED and binding, and the §12A audit conditions bind
DF-6. `optionsr_logs/decisions/SEQUENCE_NOTE_LOCK-047_reserved.md` names the three
dangling forward-references, the interim governing doctrine, and the explicit unblock
condition. The number **047 stays reserved and MUST NOT be taken by another record.**

---

## Conditions

1. No gate constants, book rosters, thresholds, ship-rule metrics, or data-substrate
   decisions change.
2. No paper or live authority is granted or implied. LOCK-029 remains reserved for the
   live-risk charter; the human gate behind LOCK-029 is untouched.
3. LOCK-050 grants hermes no capability: the identity is RETIRED and holds no
   `write_scope`. Its `quant/hermes` branch and any worktree are preserved per LOCK-041
   §D6 (retired history is not deleted). The LOCK-040 §D4 forbidden paths remain binding
   on every actor.
4. `optionsr_logs/research/KILL` stays present; the research loop stays hard-paused.
5. Nothing in this record authorizes any write to `data/cache/**` or to any worktree
   other than the one carrying this change.

## Signatures

- Operator: Charles Lyding — delegated authority, SESSION-19 2026-07-23; hermes
  retirement confirmed SESSION-21 2026-07-24
- Drafted by: build session 2026-07-23 (recut for hermes retirement 2026-07-24), under
  the delegation recited in the Status line
