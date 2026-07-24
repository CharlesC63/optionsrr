# LOCK-049 — The One-Way Ratification Channel (plan PROPOSES · LOCK BINDS) + retroactive ratification of four plan-bound decisions

**Status:** RATIFIED — effective on the operator's squash-merge of the pull request
that lands this file, which `docs/master_plan/MASTER_PLAN_v2.md` §6.4 step 5 defines as
"the constitutional commit". Drafted by the build session under the operator's explicit
in-session delegation of LOCK-fix authority (SESSION-19, 2026-07-23: "I give you
authority for fixes including lock fixes. please fix."), acting on the Fable-5
institutional LOCK/architecture audit
(`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, finding **G7** /
Recommendation **R4**). This is a NEW top-level LOCK, not an amendment: MASTER_PLAN_v2
§6.4 step 4 (Board review for high-stakes LOCKs) therefore applies unless the operator
waives it on the PR. The merge records that call either way; nothing in this file
asserts that a Board review occurred.

**Drafted:** 2026-07-23 (build session, SESSION-19 governance remediation, tranche 2)

**Citation convention (binding on this file).** This LOCK follows the SAME citation
doctrine as LOCK-051: a reference to a **mutable source file** (the two master plans,
`docs/architecture/data_dictionary.md`, handoffs, build artifacts, audits) is a
**CONTENT citation** — path plus the exact row, symbol, or sentence relied on, in
backticks — never a bare line number, because a line number would silently falsify this
byte-immutable record (D1.4) on the next refactor or, as here, on a same-PR mover. Line
numbers appear ONLY for **ratified, hash-pinned LOCK ledger entries** (the
`optionsr_logs/decisions/LOCK-*.md` files carried in `lock_manifest.txt`), which are
never edited in place and whose lines therefore cannot drift. Every reference below was
re-derived by hand at worktree HEAD **`c3f4d85`**.

**Number provenance.** At `c3f4d85` the highest LOCK on disk is LOCK-048 (`ls
optionsr_logs/decisions/`). LOCK-044 is reserved by
`LOCK-043_intrinio_substrate_and_regime_service.md:410` ("any future live-trading
substrate decision"). LOCK-047 is reserved by reference for the Data Validation Doctrine
(`LOCK-048_quant_army_activation_and_strikes_universe.md:7-9`). LOCK-021 and LOCK-033 are
sequence-note slots rather than free numbers: only `SEQUENCE_NOTE_LOCK-021_reserved.md`
is on disk, and at `c3f4d85` the §6.1 row for LOCK-033 in
`docs/master_plan/MASTER_PLAN_v2.md` still read
*"(reserved — sequence note, no LOCK file) — pending `SEQUENCE_NOTE_LOCK-033_reserved.md`
per LOCK-021 convention | RESERVED"*, i.e. that note had not been written. LOCK-029 is
the live-risk umbrella and is not reusable. LOCK-038 was folded into LOCK-040 §D6 and its
id is expressly reserved-not-reused (`LOCK-038_folded_into_LOCK-040.md` on disk:
"**Status:** FOLDED (no standalone ratification)" … "The LOCK-038 id is reserved (not
reused)"). **049** is the next unreferenced number —
four-probe negative run 2026-07-23 at `c3f4d85`: exact-path `ls
optionsr_logs/decisions/LOCK-049*.md` empty; `find . -name 'LOCK-049*' -not -path
'./.git/*'` empty; `find . -name decisions -type d` returns the directory, which holds no
049; `grep -RHn 'LOCK-049' src/ tests/ scripts/ docs/` empty. The single prior *proposal*
to use 049 — the `"paper-promotion operator bridge"` fix suggested in
`optionsr_logs/build_2026_07_10/plan_redteam_findings.json` — was NOT taken: that decision landed instead as
`LOCK-030_amendment_001_operator_squash_merge_promotion.md`, which is on disk and
manifested. A proposal in a findings artifact carries no reservation force.

**Amends:** none. No existing LOCK file is edited by the commit that lands this record.
This LOCK is **additive**: it inscribes as binding a channel rule that
`docs/master_plan/MASTER_PLAN_v2.md` §6.4 already states informally —
notably the sentence `Once ratified, a LOCK can only be amended — never silently
overwritten` — and it gives four decisions that until now bound only from plan prose a
LOCK home.

**Authority:** MASTER_PLAN_v2 §6.4 (how a LOCK is born); LOCK-001
(three-group authority boundaries); LOCK-030 D1 (`:28`, bounded full autonomy, paper
only) and D5 (`:82`, preconditions the loop refuses to start without); LOCK-040 §D4
(`optionsr_logs/decisions/**` is operator-only); and the operator's in-session delegation
of LOCK-fix authority, 2026-07-23.

**Trigger:** Fable-5 audit finding **G7 — "A parallel ratification channel exists"**
(audit finding **G7**, `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`) and Recommendation **R4**.
Forward-referenced by `LOCK-048_amendment_005_df2_strikes_field_recovery.md:63` ("The
plan/ledger channel PROPOSES; a LOCK BINDS (see the omnibus one-way rule the same
remediation lands)") — this file is that rule, and it lands in that same remediation
programme.

---

## Supporting evidence — all re-derived at `c3f4d85`, not taken on the audit's word

- `docs/master_plan/MASTER_PLAN_v2.md` §14.1 ledger row **D56**
  (`| D56 | Intrinio permanently retired; …`), status `RATIFIED`, retiring LOCK-043
  and voiding its amendment-001.
- `optionsr_logs/decisions/LOCK-043_intrinio_substrate_and_regime_service.md:8` —
  `**Status:** RETIRED (permanent, no revival path; superseded by D56 on 2026-07-08)`.
- `optionsr_logs/decisions/LOCK-043_amendment_001_security_master_and_fundamentals.md:3` —
  `**Status:** VOIDED (superseded by D56 on 2026-07-08)`.
- `optionsr_logs/decisions/lock_manifest.txt` carries a sha256 line for each of
  `LOCK-043_intrinio_substrate_and_regime_service.md` and
  `LOCK-043_amendment_001_security_master_and_fundamentals.md` — both are **manifested**.
  D56 therefore changed the status of manifested LOCK material from outside the LOCK
  system.
- `git show 538350b --stat` — the commit *"docs(mp): §14.1 rows D49–D56 land — Δ20
  forensic (Intrinio retired)"* touched exactly three files: `MASTER_PLAN_v2.md` (8
  insertions) and **both manifested LOCK-043 files, edited in place** (1 line changed
  each). At that instant neither had the status the retirement implies: the base read
  `**Status:** DRAFT v2 (post-adversarial review; awaiting operator ratification)` and
  amendment-001 read `**Status:** ACTIVE` — verifiable by piping
  `git show 538350b -- <path>` into `grep -E '^[-+]\*\*Status'`.
  The two manifest hashes were refreshed only
  later, at `fad6f5e` ("PR-CLEAN-003 — Unblock main CI: prune 23 manifest orphans +
  refresh 2 LOCK-043 hashes …", PR #197), so `main` carried a failing `lock_integrity`
  between those commits. The base's DRAFT-v2-under-an-ACTIVE-amendment state is itself
  the supersession inversion the same audit flags as **G6**
  (finding **G6**, `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`); it is not cured here and is not in scope.
- `optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` — the
  research-loop HARD-PAUSE clause (`**The loop is HARD-PAUSED** … must NOT resume
  until the **full DF-6 gate** clears`), binding from plan prose alone.
- `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` — the five
  UW-capture-dependent signal sleeves `**set aside by operator, 2026-07-22**`.
- `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` — the three
  2026-07-22 operator build directives recorded in its §12A data-foundation sequence.
- `optionsr_logs/decisions/LOCK-007.md:10` — the six canonical signal sleeves.
- Four-probe negative, 2026-07-23 at `c3f4d85`, over `optionsr_logs/decisions/`:
  `grep -rHn 'HARD-PAUSE\|hard-pause'`, `grep -rHn 'research/KILL\|launchctl
  bootout\|loop pause'`, `grep -rHn '2026-07-22'`, `grep -rHn
  'S-FLOW\|S-GEX\|S-NETP\|S-DP\|S-SM'` — **no LOCK binds any of the three plan-side
  items**; the sleeve grep returns only roster and audit mentions, never a set-aside.

---

## §1 — Purpose

The fund has two decision channels: the **LOCK ledger** (`optionsr_logs/decisions/**` +
`lock_manifest.txt`, guarded by `lock_integrity`, `lock-ratification-completeness`,
`lock-ledger-disk-sync`, `lint-doctrine-numbering`) and the **planning documents**
(MASTER_PLAN_v2 §6 / §14 ledger rows;
`INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`). In practice **both have been
able to bind**. That is how the DF-2 contradiction arose — the plan ordered an in-place
strikes rewrite that ratified LOCK-048 am-002 forbade (audit G1/T1; resolved 2026-07-23
by am-005). LOCK-049 closes the channel and gives the four plan-bound decisions a LOCK
home.

---

## D1 — The one-way rule (binding)

**D1.1** Planning documents and their ledger rows — MASTER_PLAN_v2 §6.x / §14.x rows,
`INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`, `CONSOLIDATED_PLAN_*.md`,
audits, memos, checkpoints, handoffs, WORKLOGs — **PROPOSE and RECORD**. They may
describe, sequence, schedule and report. They never **BIND**.

**D1.2** Only a ratified LOCK or LOCK amendment may **BIND** a change to any of:

  (a) **the status of a manifested LOCK or amendment** — ACTIVE / RATIFIED / PAUSED /
      RETIRED / VOIDED / SUPERSEDED / VACATED;
  (b) **a data contract** — dataset schema, column roles/aliases, byte-stability or
      versioning rails, publish ceilings, `config/data_coverage.yaml` bindings, and
      anything carrying `@stable_contract`;
  (c) **a standing-process gate** — the four-metric ship rule and its constants
      (`lib/afml/gates.py`, LOCK-027), the research loop's run/pause authority
      (LOCK-030 D1/D5), promotion authority (LOCK-002, LOCK-030), universe membership
      (LOCK-009 / LOCK-009-v2), `models/registry.yaml` (LOCK-002), and the six signal
      sleeves (LOCK-007) / four holding-period books / 21 clean-room indicator rosters
      (LOCK-034 D1/D2/D9).

Every item enumerated in D1.2(c) is already governed by the named LOCK. The enumeration
confers no new authority; it makes the rule self-applying without a lookup.

**D1.3** Where a plan row and a LOCK conflict, **the LOCK governs**; the plan row is void
as to binding effect until an amendment lands. An agent or quant that finds such a
conflict MUST stop and file an amendment. It MUST NOT execute the plan row.

**D1.4** A ratified LOCK file is **byte-immutable — its `Status:` line included**. A
status change, a correction, and a substantive revision are each effected by a NEW file
(an amendment `LOCK-NNN_amendment_MMM_*.md`, or a superseding LOCK), never by editing the
ratified file. There is no typographical, cosmetic, or "changes no decision" exception:
the agent proposing an in-place edit is not a competent adjudicator of its own
significance, which is precisely the hole audit **G4+G7** identify (`FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`).

*Temporal scope of D1.4.* D1.4 binds from the constitutional commit that ratifies this
LOCK **forward**. It does not adjudicate any act completed in or before that commit —
including `538350b`, and including any in-place correction expressly authorized by
another LOCK ratified in the same governance-remediation programme. History stands as
history; D1.4 governs what happens next.

**D1.5 Ratification ceremony (binding).** A LOCK or amendment is ratified when the
constitutional commit contains, **together and in that one commit**:

  (i) the file at its **final path** under `optionsr_logs/decisions/` (not a
      subdirectory);
  (ii) a `Status:` line whose value is **not** a bare `DRAFT`; and
  (iii) the file's sha256 appended to `optionsr_logs/decisions/lock_manifest.txt`
      as `<sha256><two spaces><basename>`.

A commit that does fewer than all three is an **incomplete ratification** and must be
completed before merge. Drafting first in `optionsr_logs/decisions/_staging/` is
**permitted and optional** — it is a convenience, not a requirement, and no ratification
is invalid for having skipped it. This is the invariant `lock_integrity` and
`lock-ratification-completeness` already enforce; MASTER_PLAN_v2 §6.4 step 2
(`draft the LOCK as a Markdown file in optionsr_logs/decisions/`) describes the same
route, and it is the route `LOCK-048_amendment_005_df2_strikes_field_recovery.md` took at
`c3f4d85`. D1.5 does not alter §6.4 steps 4 (Board review) or 5 (operator squash-merge);
it states what the commit must physically contain, not who may authorize it.

---

## D2 — Retroactive ratification (four items)

Each item below has been binding in practice from plan text. D2 gives each a LOCK home.
**No substantive term is changed** — this is a channel correction, not a re-decision.

### D2.1 — D56 (Intrinio permanently retired) is ratified as a LOCK-level decision

`LOCK-043` is **RETIRED** (permanent, no revival path) and
`LOCK-043_amendment_001_security_master_and_fundamentals.md` is **VOIDED**, effective
2026-07-08 as recorded at the §14.1 **D56** row of `MASTER_PLAN_v2.md`. The research substrate is
ORATS + Massive-stocks + Massive-indices in `s3://optionsrr-703-research-569016464204`,
read only through `src/optionsr/data/query_lake.py` (affirms D38/D44; no bypass).

*Process finding recorded, not cured retroactively:* the retirement was executed by
editing **both manifested LOCK-043 files in place** in `538350b` — the base then at
`DRAFT v2 (post-adversarial review; awaiting operator ratification)` and amendment-001
then `ACTIVE` — with the manifest hashes refreshed separately at `fad6f5e`. Under
**D1.4** that route is forbidden going forward. The two edited files are left byte-as-is
(re-editing them would repeat the offence); **this LOCK is their authoritative status of
record from its ratification forward.** The LOCK-043 doctrine row in `MASTER_PLAN_v2.md`
§6.3, which at `c3f4d85` still read PAUSED, is corrected to RETIRED in the same
commit as a D1.1 *recording* act.

*Reservation preserved:* `LOCK-044` remains reserved by
`LOCK-043_intrinio_substrate_and_regime_service.md:410` for any future live-substrate
decision. LOCK-043's retirement does not release that number.

### D2.2 — The research-loop HARD-PAUSE is ratified

The autonomous research loop authorized by **LOCK-030 D1** (`:28`, bounded full autonomy,
paper only) and populated per **LOCK-048 D1** is **SUSPENDED**, effective 2026-07-22, by
the physical pair `optionsr_logs/research/KILL` (present; gitignored) plus `launchctl
bootout` of `com.optionsrr.research-cycle`. The suspension is **not** a revocation of
LOCK-030; it is an added start-precondition in the sense of LOCK-030 D5 (`:82`).

**Resume authority is the operator's alone**, and only when the DF-6 gate (the
`| **DF-6** | Resume the loop | operator |` row of
`INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`) is met **in full**: DF-1…DF-4
landed **AND** A3 (the final `MC-R1` falsification stance) ruled binding, the `MC-R4`
LLM-look-ahead flags ON, the A6 minimum slice built, and DU-4 verified. (That row states
the same two controls as bare `R1` / `R4`; per D3.1 they are written with their register
prefix here.) Removing `KILL` or
re-bootstrapping the launchd job before that gate clears is a LOCK breach. D2.2 ratifies
the pause; it does not adjudicate whether or when the gate is met.

### D2.3 — The five-sleeve research set-aside is ratified

Of the six canonical signal sleeves (`LOCK-007.md:10` — S-IV, S-FLOW, S-GEX, S-NETP,
S-DP, S-SM), the five Unusual-Whales-capture-dependent sleeves **S-FLOW, S-GEX, S-NETP,
S-DP, S-SM** are **set aside from research-panel work**, effective 2026-07-22, because UW
exposes no historical API and so cannot support a backtest panel. They remain chartered
and are **NOT retired**: they return as a forward-only, paper-phase build. **S-IV** is the
only signal sleeve currently backtestable against the lake. This narrows research
availability only; it changes no roster and amends neither LOCK-007 nor LOCK-034. No
revival trigger is named here — naming one would be a new policy commitment, which D2
does not make; a trigger, if wanted, belongs in a follow-on amendment argued on its
merits.

### D2.4 — The 2026-07-22 operator build directives are ratified

1. **Recover all 39 ORATS Strikes columns** — as executed under **LOCK-048 amendment
   005** (versioned `strikes_ext`; frozen `strikes` v1 byte-identical), **not** as an
   in-place re-transcode. The plan's earlier "widen the transcode … re-upload" wording is
   void under D1.3.
2. **Massive stocks + indices column completeness** — confirmed by the 2026-07-22 lake
   audit; no action.
3. **Materialize the 21 clean-room indicators into the lake as loop-visible *discovery*
   features** — recorded as a directive. Because this would promote the indicator layer
   beyond LOCK-034 D2's confirmation-only status, **D2.4(3) is a directive, not the
   charter**: no discovery-eligibility takes effect until the DF-4 charter LOCK named in the
   `| **DF-4** | **IND-10** …` row of
   `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` ratifies.

---

## D3 — Identifier namespaces (closes the "R3" collision)

Bare `R<n>` identifiers are ambiguous across at least five live registers. Ratified LOCK
text is immutable (D1.4), so this decision **renames nothing already written**; it fixes
the FORWARD convention and supplies a resolution map for existing text.

### D3.1 Forward convention (mandatory in all new text — LOCKs, plans, audits, code comments)

| Register | Prefix | Meaning |
|---|---|---|
| Lake write rails R1–R11, primed variants R3′/R9′ (label `Rails R1–R11 binding` in `optionsr_logs/build_2026_07_10/HANDOFF.md`) | `RAIL-R3`, `RAIL-R3′`, `RAIL-R4` … | R3 = atomic immutable writes / partition byte-stability · R3′ = versioned re-derivation · R4 = budget ceilings + HALT-never-degrade · R8 = bucket-only fetch isolation · R9 = t+1 entry shift, R9′ = publication-time filter |
| Methodology controls R1–R5 (the `| **R1–R5** | Methodology controls: …` row of `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`) | `MC-R1` … `MC-R5` | R1 falsification audit · R2 K_eff/ΔZ + σ_trial · **R3 binding PBO/CPCV** · R4 LLM look-ahead controls · R5 payoff-transport |
| Per-audit recommendation registers | `<AUDIT-SLUG>-R<n>` | `F5LA-R*` (Fable-5 LOCK/arch, 2026-07-23) · `F5DF-R*` (Fable-5 data-foundation, 2026-07-22) · `IG717-R*` (institutional-grade re-audit / Phase-0 rulings, 2026-07-16/17) |
| LOCK-030 promotion-rung register (primed) | `RUNG-R6′` | e.g. `LOCK-030_amendment_001_operator_squash_merge_promotion.md:42` |
| Review rounds | `round-2`, never `R2` | e.g. `LOCK-046_regime_feature_surface.md:5,9,31` means PR-REGIME-001 round 2 |

Bare `R<n>` in new text is **deprecated**. A blanket rule of the form "bare `R<n>` inside
`optionsr_logs/decisions/` always means a rail" would be FALSE — see the review-round and
audit-recommendation rows above — and is expressly NOT adopted.

### D3.2 Resolution map for existing text (read-only; no file is edited by this LOCK)

Line numbers below are as verified at `c3f4d85`.

- **`RAIL-R3` / `RAIL-R3′`** — `LOCK-048_quant_army_activation_and_strikes_universe.md:87`;
  `LOCK-048_amendment_001_cores_summaries_universe.md:80`;
  `LOCK-048_amendment_002_derived_chain_features_and_free_mirrors.md:26,89`;
  `LOCK-048_amendment_004_realized_vol_family.md:92`;
  `LOCK-048_amendment_005_df2_strikes_field_recovery.md:14,38,41,54`;
  and the `RAIL-R3` byte-stability / partition uses in
  `docs/architecture/data_dictionary.md`.
- **`R4` is the one genuinely mixed token and must be read from context.** In
  `LOCK-048_amendment_004_realized_vol_family.md`, `:19` and `:76` mean **`F5DF-R4`**
  (range-based realized vol, the Fable-5 data-foundation audit recommendation) while
  `:91` and `:163` mean **`RAIL-R4`** (the budget HALT). Elsewhere in the LOCK-048 family
  `R4` is always `RAIL-R4`: base `:88,:99`; am-001 `:81`; am-003 `:20,25,39`; am-005
  `:54`; and the `RAIL-R4` budget-HALT use in `docs/architecture/data_dictionary.md`. In
  `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` the rail-sense uses mean
  `RAIL-R4` (the budget HALT) and the methodology-register uses mean **`MC-R4`**
  (LLM look-ahead controls); the two are disambiguated by context.
- **Every `R<n>` occurrence under `src/optionsr/ingest/` is a rail.** Verified
  exhaustively at `c3f4d85`: 76 occurrences across 16 modules, all of them R3 / R3′ / R4 /
  R8 / R9, reproducible with
  `grep -rnoE "\bR(1[01]|[1-9])[′]?\b" src/optionsr/ingest/`. No methodology control and
  no audit recommendation appears in that tree.
- **`R1`** in `LOCK-048_amendment_005_df2_strikes_field_recovery.md:7,81` means
  **`F5LA-R1`** (this audit's Recommendation R1), not `RAIL-R1` and not `MC-R1`.
- **`R3` and "R3 HELD" are the SAME referent**, not two items: both mean **`MC-R3`**
  (binding PBO/CPCV), whose status is HELD —
  the R1–R5 register row of
  `…INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md` (status inline) and its
  task-sequence row `| 4 | Binding PBO/CPCV | R3 (operator LOCK) | ⏸️ **HELD**
  for LOCK call |`. The audit's framing of these as distinct referents is
  corrected here.
- **`R3`/`R4` in the 2026-07-16/17 remediation register** are `IG717-R*`:
  `optionsr_logs/decisions/SHIP_RULE_YAML_PIN_2026-07-17.md` (`The R3 branch
  (fix/r3-ship-constants-single-source)`) and
  `optionsr_logs/decisions/PHASE0_RULINGS_2026-07-16.md:32` ("constant single-sourcing
  R3/R4").
- **`R6′`** at `LOCK-030_amendment_001_operator_squash_merge_promotion.md:42` belongs to
  the LOCK-030 promotion-rung register, not to the rails.

---

## Conditions

1. No gate constants, book/sleeve/indicator rosters, `liquid_priced` thresholds, publish
   ceilings, or the four-metric ship rule change. No arming (GATE 4), paper, or live
   (LOCK-029) authority is granted or implied.
2. D2 changes no substantive term of any of the four items. If a future reader finds a
   substantive difference between this LOCK and the plan text it ratifies, **this LOCK
   governs** (D1.3) and the discrepancy is an amendment trigger.
3. D2.4(3) confers no discovery-eligibility on the indicator layer; the DF-4 charter LOCK
   is still required.
4. D1.4 is not retroactive punishment: `538350b`'s in-place edits stand as history. Any
   in-place status or body edit of a ratified LOCK **after** this LOCK's constitutional
   commit fails this LOCK.
5. This LOCK grants no new write scope. `optionsr_logs/decisions/**` remains operator-only
   (LOCK-040 §D4).
6. D3 renames nothing already written and requires no edit to any ratified LOCK. It binds
   new text only.

---

## Scope / non-scope

**In scope:** the channel rule (D1), the four retroactive ratifications (D2), the
identifier namespaces (D3).

**Out of scope:** whether the loop SHOULD resume (operator, DF-6); the UW subscription
decision; the DF-4 indicator charter; the ledger-history chaining/signing hardening
(audit finding **G4** / Recommendation **R2**, `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`), which is a
separate CI change; and the G6 supersession-inversion cure for permanently-DRAFT LOCK
bases (audit finding **G6**), which is a separate instrument.

---

## Acceptance criteria

LOCK-049 is in force when ALL of the following hold:

1. This file sits at `optionsr_logs/decisions/LOCK-049_one_way_ratification_channel.md`
   with a non-DRAFT `Status:`, and its sha256 is appended to
   `optionsr_logs/decisions/lock_manifest.txt` in the SAME commit (D1.5).
2. `docs/master_plan/MASTER_PLAN_v2.md` carries a `| **LOCK-049** |` row inside the
   §6.1→§6.4 region — required by `.github/workflows/lock-ledger-disk-sync.yml`, whose
   filename skip pattern `^LOCK-[0-9]{3}_amendment_.*\.md$` this file does not match.
3. `lock_integrity`, `lock-ratification-completeness`, `lock-ledger-disk-sync` and
   `lint-doctrine-numbering` are green on the PR.
4. The operator squash-merges the PR (MASTER_PLAN_v2 §6.4 step 5).

---

## Authority & write scope

**Owner:** Operator (Charles Lyding).
**Write scope:** `optionsr_logs/decisions/LOCK-049_*.md` — operator-only (LOCK-040 §D4).
**Edit policy:** amendments only, as numbered files `LOCK-049_amendment_NNN_*.md`; never
in place (D1.4).
**Retraction:** a future LOCK-N (N > 49) MAY supersede; until then LOCK-049 is the
authoritative channel doctrine.

---

## Signatures

- Operator: Charles Lyding — ratifying act is the squash-merge of the PR that lands this
  file (MASTER_PLAN_v2 §6.4 step 5).
- Drafted by: build session (Claude, SESSION-19 governance remediation, tranche 2) under
  the operator's explicit 2026-07-23 in-session delegation of LOCK-fix authority, acting
  on Fable-5 audit G7 / Recommendation R4.

---

**END LOCK-049.**
