# LOCK-040 amendment 004 — ledger forward integrity (no SILENT manifest mutation)

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to make LOCK fixes (SESSION-19, 2026-07-23: "I give you authority for
fixes including lock fixes. please fix."), acting on the Fable-5 institutional
audit (`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, finding G4 /
Recommendation R2(a)). Ratified under that delegation via the am-002/am-003
ceremony (file landed in `optionsr_logs/decisions/`, sha256 appended to
`lock_manifest.txt` in the same commit).

**Date drafted:** 2026-07-23
**Operator:** Charles Lyding
**Amends:** LOCK-040 (Per-Quant Charter / authority classes) — the LOCK in which
write authority over governed paths lives. This amendment governs write authority
over one governed file, `optionsr_logs/decisions/lock_manifest.txt`. It changes no
authority class, no quant charter, and no `write_scope`.
**Folds:** —
**Superseded by:** —
**Supporting evidence:** `FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:58` (G4) and
`:152` (R2); a full replay of the enforcement classifier over every commit in
main's history that touched `lock_manifest.txt` (Appendix A).

**Citation convention.** Every `file:line` reference in this record is pinned to
commit `c3f4d85` — the base of the remediation tranche that ratified it. Other
items in the same tranche edit some of these files; the citations are statements
about `c3f4d85`, not about a later `main`. Claims about CLAUDE.md are deliberately
anchored on heading + content, never on a line number, for the same reason.

---

## Context — the defect (audit G4)

`.github/workflows/lock_integrity.yml` verifies ledger **state**. Its manifest
loop (`:40-57` at `c3f4d85`) hashes every file named in the current manifest
against the current working tree, and its coverage loop (`:60-66`) checks that every
`LOCK-*.md` on disk is named. Neither consults a parent revision. Consequently an
**edit + re-hash landed in one diff passes cleanly**: the ledger is append-only in
name and mutable in practice. `scripts/verify_lock_manifest.py` is the local
replica of the same state check and shares the same blind spot by design.

This is integrity-of-state without forward integrity.

## Decision A1 — the rule: never SILENT, not never

A `lock_manifest.txt` line, once merged to `main`, is never removed and never
re-pinned **without an in-repo citation**.

Re-pinning is **legitimate and frequent**. It is how the house completes a
ratification (`DRAFT` → `ACTIVE`/`RATIFIED` status flip), how a successor-note
sweep records a superseded dependency across several LOCKs at once, and how a
ratified charter re-etch lands. Measured over main's own history at `c3f4d85`, 83
commits touched the manifest and **23 of them removed or re-pinned a line**
(Appendix A). A rule of "never re-pin" would retroactively condemn ~23 ratified
acts and would make the ratification ceremony itself unperformable.

What this amendment forbids is the **silent** case: a removal or re-pin for which
the repository contains no citation at all — the reader of a future audit can see
that a hash changed, but nothing in the tree says why, by whose authority, or
under which instrument.

A citation is a **disclosure** requirement. It records that a mutation happened;
it does **not** grant authority to perform it. Authority for editing a ratified
record continues to come from a ratified instrument and its named exceptions.
A `MANIFEST-REPIN:` line is not a licence to edit a LOCK body.

## Decision A2 — the two accepted citations

**Route (i) — a ratified waiver record.** The same change ADDS a decision record
under `optionsr_logs/decisions/` (repository root of that directory, not
`_staging/`), APPENDS that record's sha256 to `lock_manifest.txt` in the SAME
commit, and the record carries one line per affected entry:

    MANIFEST-WAIVER: <manifest path exactly as written in the manifest> REMOVE — <reason>
    MANIFEST-WAIVER: <manifest path exactly as written in the manifest> REPIN — <reason>

An unmanifested note cannot waive the ledger; being hash-pinned in the same
commit **is** the ratification act. Route (i) is the **only** route for a REMOVE,
and the only route for a binary artifact (the manifest pins 13 `.parquet` files
and 1 `.png` at `c3f4d85`) that cannot carry a comment line.

**Route (ii) — the re-pinned artifact self-cites.** For a REPIN of a text
artifact, the file being re-pinned carries a self-citation line that is **new in
this change**:

    MANIFEST-REPIN: RATIFICATION|SUCCESSOR-NOTE|RE-ETCH|<reason> — <detail>

A leading comment marker (`#`, `//`, `<!--`), Markdown bullet or blockquote is
accepted, so a YAML charter or a Python module can carry the line as a comment.

"New in this change" is load-bearing. A citation carried over byte-unchanged from
the base revision cannot license a fresh re-pin — otherwise one line written once
would waive that entry forever. Every re-pin costs one new citation line.

## Decision A3 — enforcement

`.github/workflows/lock_manifest_history.yml` (added by this amendment) diffs
`optionsr_logs/decisions/lock_manifest.txt` against its base revision — merge-base
on `pull_request`, `github.event.before` on `push` to `main` — and fails on any
line REMOVED or RE-PINNED that carries neither citation. Additions always pass;
when the manifest is untouched the job exits 0 as a no-op. It runs on every PR to
`main` with no workflow-level `paths:` filter, per the `registry_guard.yml` /
`promo_branch_guard.yml` house style, so a branch-protection required check is
always satisfied deterministically.

Whether the `lock_manifest_history` context is promoted to a **required** status
check on the `main-protection` ruleset is an operator action outside this
amendment. Until it is promoted the job reports but does not block; and the
ruleset's `bypass_actors` entry (RepositoryRole 5, `bypass_mode: always`) means
even then this is a tripwire on the normal path, not an absolute bar.

## Decision A4 — CLAUDE.md scoping correction

CLAUDE.md's `## Retired by Charter v2 (LOCK-034)` bullet beginning "The 30
LOCK-023 v1 strategy charters" previously read "still hash-pinned, untouched". The
claim is **true but ambiguous**, and the ambiguity is what the audit caught:

* Scoped to v1 it is accurate. The last commit to revise any
  `feature_registry/strategy_charter/` (v1) manifest pin is `8fddab0`
  (2026-06-03), which precedes the Charter v2 etch `d5cf9c5` (2026-06-10).
* Read generally it is false. The **v2** etchings under
  `feature_registry/strategy_charter_v2/` are live and their pins have been
  revised in place by ratified re-etch (`37c8547`, `ca010ed`, `06298fe`).

The bullet is re-worded in the same commit to say so, and to define "hash-pinned"
as *every revision is recorded and cited*, never as *frozen*. This is a scoping
correction, not a retraction: the audit's inference that a false claim had been
inscribed does not survive the v1/v2 distinction.

## Decision A5 — corrections of record

These corrections are entered so that this amendment does not inscribe an
inaccurate self-criticism into the ledger, and so that the audit's own record is
repaired at the point of remediation rather than left standing.

1. **`aa414f1` re-pinned LOCK-045 amendment 002, not LOCK-040 amendment 002.**
   The audit (`:58`) names the wrong record. The modified line is
   `LOCK-045_amendment_002_vendor_mirror_bucket.md`. The behaviour described is
   real; the record named is not. This is the **only** commit in main's history
   that is unambiguously an uncited post-ratification content edit: its subject is
   "docs(lock-manifest): refresh am-002 hash after post-ratification addendum",
   its body is empty, and no record in the tree cites it.
2. **`5c1660d` is a ratification-completion flip, not tampering.** The audit
   (`:58`) reads it as "changed LOCK-048 am-001's hash the day it was ratified".
   `5c1660d` is the squash-merge of PR #221; the in-PR commit carrying the
   identical hash pair is `eda752b` (a PR-branch commit, not on `main`), whose
   subject is "fix(pr-checks): amendment status DRAFT->RATIFIED post hand-commit
   (manifest re-pinned; operator merge ratifies the byte change)". That is
   completion of the ceremony that `lock-ratification-completeness.yml`
   presupposes: at `c3f4d85` that workflow explicitly allowlisted the qualified
   status `DRAFT (pre-operator-commit)`, which only makes sense if a later flip
   to a ratified status — and the re-pin it forces — is a legitimate act. That is
   post-hoc completion, not post-hoc mutation.
3. **`fad6f5e` is a documented CI-unblocking orphan prune.** Its body reads
   "Prunes 23 manifest entries referencing files removed by PR-CLEAN-002 … Unblocks
   lock_integrity and pytest required CI checks on main". It is the largest
   mutation in the ledger's history (23 REMOVE + 2 REPIN) and it was uncited in
   the tree — but it was not concealed, and under this amendment it would have
   been legal with a waiver record attached.
4. **Counts in the audit are stale.** `:58` says "All 140 lines verify today". The
   manifest is 142 lines at `c3f4d85` and all 142 verify. `:58` and `:152` cite
   "CLAUDE.md:146-147"; the text was at `CLAUDE.md:134-135` at `c3f4d85` and moves
   again in this same remediation cycle — which is why Decision A4 above and the
   guard both anchor on content, never on a line number.
5. **The audit's G4 finding survives; three of its four exemplars do not.** The
   hole is real and was used. Only one of the four cited instances is abuse.

## Decision A6 — what this amendment does NOT do

* It does not retroactively invalidate any of the 23 historical mutations in
  Appendix A. They are recorded, not condemned.
* It does not require a citation for an ADDITION. Appending a line is the normal
  ceremony and stays frictionless.
* It does not chain the manifest (audit R2's alternative: each appended line
  hashing the previous ledger state). A sidecar chain remains an open operator
  option; it is deliberately not shipped here, and a third in-band column is ruled
  out because it breaks the two-column `sha256sum -c` format that
  `lock_integrity.yml:43-50` and `scripts/verify_lock_manifest.py:36` (both at
  `c3f4d85`) parse.
* It does not address audit R2(b) (signed commits for
  `optionsr_logs/decisions/**`). That remains an open operator decision, and the
  audit's framing of it is itself incomplete: GitHub squash-merges on `main` are
  already signed by the web-flow key; what is unsigned is the operator's direct
  hand-commits, which happen to be the ratification commits. The cheapest real
  fix is procedural — ratify by PR, not by hand-commit — which also puts every
  ratification through this guard before it lands.

---

## Appendix A — measured blast radius

Method: the enforcement classifier was replayed over every commit reachable from
`c3f4d85` that touched `optionsr_logs/decisions/lock_manifest.txt`, comparing each
commit to its first parent.

* **83** commits touched the manifest; **23** removed or re-pinned at least one
  line (28%); **60** were additions-only and are unaffected.
* Counting unmerged PR-branch commits as well (`--all --full-history`): **120**
  commits touched it, **37** would trip.
* Of the 23, **9** already ADDED and MANIFESTED a decision record in the same
  commit — they satisfy route (i) structurally and would need only the
  `MANIFEST-WAIVER:` lines added to that record's body.
* The remaining **14** would need route (ii), or a newly minted record.

The 23, oldest first, with the class of act:

| commit | date | REMOVE | REPIN | class |
|---|---|---|---|---|
| `9956847` | 2026-05-20 | 0 | 2 | early LOCK-body wording correction (LOCK-001, LOCK-006) |
| `1b39490` | 2026-05-21 | 0 | 1 | early LOCK-body wording correction (LOCK-009) |
| `70584cb` | 2026-05-21 | 0 | 1 | early LOCK-body wording correction (LOCK-009) |
| `e22c594` | 2026-05-21 | 0 | 1 | early LOCK-body wording correction (LOCK-014) |
| `e02455f` | 2026-05-24 | 0 | 1 | early LOCK-body wording correction (LOCK-019) |
| `cf2ad91` | 2026-05-25 | 0 | 1 | pre-v2 strategy-005 iteration (feature card) |
| `6ce8d74` | 2026-05-25 | 0 | 2 | pre-v2 strategy-005 iteration (card + v1 charter) |
| `54b6d95` | 2026-05-26 | 0 | 2 | pre-v2 strategy-005 iteration (card + v1 charter) |
| `b6669b3` | 2026-05-26 | 0 | 2 | pre-v2 strategy-005 iteration (pinned source files) |
| `df90b10` | 2026-05-26 | 0 | 1 | pre-v2 strategy-005 iteration (v1 charter) |
| `1ec9c63` | 2026-05-29 | 0 | 1 | pre-v2 strategy-005 iteration (pinned source file) |
| `8fddab0` | 2026-06-03 | 0 | 4 | pre-v2 strategy-005 iteration — LAST v1-charter re-pin |
| `29d1eee` | 2026-06-10 | 0 | 1 | ratification status flip (LOCK-034 → ACTIVE) |
| `37c8547` | 2026-06-12 | 0 | 1 | ratified charter re-etch (`strategy_charter_v2/H3`) |
| `ca010ed` | 2026-06-12 | 0 | 1 | ratified charter re-etch (review follow-up) |
| `e181fae` | 2026-06-20 | 0 | 1 | ratification status flip (LOCK-040 DRAFT → ACTIVE) |
| `0fe55d2` | 2026-06-20 | 0 | 1 | ratification status flip (LOCK-041 DRAFT → ACTIVE) |
| `26582f0` | 2026-06-23 | 1 | 0 | manifest-row format repair (4-column → 2-column) |
| `aa414f1` | 2026-07-04 | 0 | 1 | **uncited post-ratification content edit** (LOCK-045 am-002) |
| `107f1f0` | 2026-07-05 | 0 | 7 | successor-note sweep (LOCK-045 am-003) |
| `fad6f5e` | 2026-07-09 | 23 | 2 | CI-unblocking orphan prune (PR-CLEAN-003) |
| `06298fe` | 2026-07-11 | 0 | 3 | ratified charter re-etch (universe-by-policy) |
| `5c1660d` | 2026-07-11 | 0 | 1 | ratification status flip (LOCK-048 am-001 DRAFT → RATIFIED) |

Going-forward cost, stated plainly so it is on the record before ratification:
every future ratification status flip, successor-note sweep, charter re-etch and
manifest repair now carries a one-line citation obligation. At the historical rate
that is **not rare**: 23 events across the manifest's 68-day life (`f683341`
2026-05-16 → `c3f4d85` 2026-07-23) is one about every 3 days; restricted to the
post-Charter-v2 regime (2026-06-10 onward) it is 11 events in 43 days, about one
every 4 days. This is a real, recurring tax on the ceremony, not a theoretical
one, and it is the price of the audit trail.

## Appendix B — this amendment's own compliance

This amendment is itself a pure APPEND to `lock_manifest.txt` and therefore passes
its own guard without any waiver. Where the same remediation tranche re-pins an
existing line — the LOCK-045 / LOCK-046 `DRAFT (pre-operator-commit)` → `ACTIVE`
ratification-completion flips — that re-pin is licensed by the route-(i)
`MANIFEST-WAIVER` records below, one per re-pinned manifest line. Route (ii) — an
in-body line matching the guard's `CITE_RE` (a line beginning `MANIFEST-REPIN:`) — is
DEFINED by this amendment but is **not exercised this cycle**: the LOCK-045 / LOCK-046
body edits carry only the prose sentence "Manifest hash re-pinned in the same commit,"
which does not contain the `MANIFEST-REPIN:` token and therefore does not match
`CITE_RE` at `.github/workflows/lock_manifest_history.yml` (the `CITE_RE=` assignment).
The two re-pins are thus licensed **solely** by the route-(i) waivers immediately
below; route (ii) remains defined-but-unused, awaiting its first real use in a later
cycle.

MANIFEST-WAIVER: LOCK-045_research_lake_substrate_and_facade.md REPIN — ratification-completion status flip (`DRAFT (pre-operator-commit)` → `ACTIVE`), tranche-2 remediation; sole licence for this re-pin (route (ii) not exercised this cycle).
MANIFEST-WAIVER: LOCK-046_regime_feature_surface.md REPIN — ratification-completion status flip (`DRAFT (pre-operator-commit)` → `ACTIVE`), tranche-2 remediation; sole licence for this re-pin (route (ii) not exercised this cycle).
