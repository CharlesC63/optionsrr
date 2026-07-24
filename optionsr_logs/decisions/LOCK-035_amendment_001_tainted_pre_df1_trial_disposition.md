# LOCK-035 amendment 001 — Tainted pre-DF-1 generated trials: results VOID, multiplicity spend COUNTED

**Status:** RATIFIED — the operator granted the build session explicit in-session
authority to make LOCK fixes (SESSION-19, 2026-07-23: "I give you authority for
fixes including lock fixes. please fix."), acting on the Fable-5 institutional
audit (`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`, Top Risk #1 /
Finding A1 / Finding T4 / Recommendation R13). Ratified under that delegation via
the LOCK-048 am-002/am-003/am-005 ceremony (file lands in
`optionsr_logs/decisions/`, sha256 appended to `lock_manifest.txt` in the SAME
commit).

**Amends:** LOCK-035 (ACTIVE, 2026-06-13, *Cumulative generated-family
multiplicity must deflate the advancement gate*) — **Decision D1 only, as a
CLARIFICATION, not an override.** No constant in `lib/afml/gates.py` changes; no
four-metric threshold (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0)
changes; the aggregation rule in `config/generated_multiplicity.yaml` is
untouched. This record rules only on the **disposition of four already-adjudicated
generated campaigns** whose substrate is now known to have been dishonest, and on
the reconciliation procedure that disposition forces.

**Interacts with:** LOCK-011 (`optionsr_logs/trial_manifest.json` sole-writer),
LOCK-036 (generated-manifest durability / monotonic high-water mark),
LOCK-048 amendments 004 + 005 (the DF-2/DF-3 versioned-extension line this
remediation lands alongside).

**Scope of change:** `optionsr_logs/decisions/**` (this record),
`src/optionsr/agents/research/checkout_preflight.py` (new),
`scripts/research/run_loop_cycle.py` (one seam function + one armed-tick guard),
`tests/**`. **No change** to `lib/afml/**`, `models/registry.yaml`,
`src/optionsr/contracts.py`, `config/generated_multiplicity.yaml`,
`config/costs.yaml`, `agents/swarm/**`, `infra/**`, or any sleeve / signal /
indicator module.

**Citation pin.** Every `file:line` in this record is pinned at repository commit
`c3f4d85dc337646aeb63715d10f7ed45c023f685` (= `origin/main` `b28f8e4` + PR #293).
Line numbers may drift under later commits; the **symbol names** given alongside
them are the durable anchor.

---

## Background (the facts this record rules on)

Between 2026-07-18T08:00Z and 2026-07-21T01:38Z the research loop adjudicated
**four generated-edge campaigns** on a checkout of `main` that did **not** contain
the DF-1 honest-data gate (`src/optionsr/agents/research/data_gate.py` — absent
from that checkout, present at `c3f4d85`). The campaigns and their grid sizes,
read from `optionsr_logs/generated_trial_manifest.json`:

| Correlation id | Edge id | grid_size | running n_configurations |
|---|---|---|---|
| `CAMP-7e58b8cbec974100` | `GEN-termslope-calm-condor-01` | 4 | 17 |
| `CAMP-e572eae594284ea7` | `GEN-ivrank-elevated-condor-h3` | 3 | 20 |
| `CAMP-1e81d85375a44322` | `GEN-rv10spike-dipbuy-cdv-01` | 3 | 23 |
| `CAMP-9159cf1c124148be` | `GEN-hvregime-longput-etf-01` | 4 | 27 |

Net effect on the two counters: the generated-family manifest moved
`n_campaigns` 3 → 7 and `n_configurations` 13 → 27 (+4 campaigns / **+14
configurations**, = 4+3+3+4); the global LOCK-011 trial manifest moved `n` 18 → 22
(entries n=19…22). These increments live in **eight local-only commits** that
touch the two manifest files and **nothing else** — zero result artifacts, zero
code (`git diff --stat 075cd5c 43716e1` → the two manifests, 63 insertions).

Three further generated edges (`GEN-etf-volflush-pcs-01`,
`GEN-defvol-regime-pdv-01`, `GEN-ivrankhigh-condor-01`) were **admitted to
`optionsr_logs/research/EDGE_BACKLOG.md` on 2026-07-22 but never adjudicated** —
those cycles crashed on LLM-credit exhaustion. They consumed **zero** LOCK-035
spend and are **not** subject to A1. *Admitted* is not *adjudicated*; only the
four campaigns above spent multiplicity.

---

## Decision A1 — Results are VOID; multiplicity spend is COUNTED, permanently

**(a) Results VOID.** No gate verdict, DSR, path-IC, AUC, Sharpe, PBO, backtest
statistic, Board opinion, or cemetery burial produced by the four campaigns in
the table above carries **any** adjudicative weight. None may be cited — for or
against any edge, family, sleeve, indicator, or system — in a prereg, edge
report, Board record, promotion memo, master-plan row, or any later LOCK. They
are retained as **history** and are stamped VOID by this record. Any conclusion
these campaigns appear to support must be re-derived from scratch on the
post-DF-1 substrate before it may be relied on.

**(b) Spend COUNTED.** The +14 configurations / +4 campaigns and the global
trial-manifest entries n=19…22 **remain counted, permanently**, in the LOCK-035
cumulative-family floor and the LOCK-011 global trial manifest. Dishonest input
data does not un-run a hypothesis test: the selection surface was genuinely
searched, and un-counting it would silently LOWER the `n_study` floor for every
future generated campaign, weakening exactly the false-discovery protection
LOCK-035 exists to provide. The counters are a **monotonic, non-decreasing
high-water mark** — this record makes that explicit for the specific case of a
VOID result.

**(c) The asymmetry is the ruling.** Evidence is destroyed by a dishonest
substrate; multiple-testing debt is not. Whenever the two conflict, spend wins.

## Decision A2 — The reconciliation MUST preserve the counters, and `git reset --hard` is prohibited for this purpose

A1(b) is **already half-enforced in code** and this record inscribes the existing
invariant rather than creating a new one:

- `src/optionsr/agents/research/generated_manifest.py:69` — `_DURABLE_REFS =
  ("HEAD", "refs/heads/research-evidence", "origin/research-evidence")`;
- `…/generated_manifest.py:175` `committed_high_water()` takes the **element-wise
  max** of `n_campaigns` / `n_configurations` across those refs;
- `…/generated_manifest.py:205` `check_not_regressed()` raises
  `GeneratedManifestResetError` at `…:231` when either working-tree counter falls
  below that mark;
- `src/optionsr/agents/research/loop.py:799` gates the read-before-gate seam on
  `campaign.generated and cfg.generated_family_count_fn is not None`, and `…:808`
  converts the exception into `anomaly.record(..., critical=True)` plus a
  `stage="halted"` `CycleOutcome`.

`refs/heads/research-evidence` currently carries `n_campaigns=7 /
n_configurations=27` and `trial_manifest.n=22`. A `git reset --hard origin/main`
would therefore leave the working tree at 3/13 — **below** the durable
high-water mark — and every subsequent *generated* campaign would halt fail-closed
at the read-before-gate seam. (Precise scope, corrected: the halt is **per
process and per generated campaign**. `AnomalyMonitor`
(`src/optionsr/agents/research/controls.py:36`) is an in-memory dataclass with no
persisted state, and the guard is reached only for generated campaigns; it is not
a durable, repo-wide brick. It is still a hard stop for the generative programme,
which is the whole current research programme.)

**Therefore:** the reconciliation of the diverged execution surface is performed by
**REPLAY (rebase)** of the eight sole-writer commits, never by discarding them.
This is also the only CI-legal route: `.github/workflows/trial_manifest_guard.yml`
(per-commit loop lines 46–54, trailer regex line 48) and
`.github/workflows/generated_trial_manifest_guard.yml` (loop 48–56, regex 50)
**fail any commit that touches a manifest without the `X-Trial-Logged-By:
log_trial.py` / `X-Generated-Trial-Logged-By: log_generated_trial.py` trailer.**
All eight existing commits carry theirs; a hand-written merged JSON, or an
appended "void_results_counted_spend" block, would carry none and would hard-fail
both guards.

## Decision A3 — The rebase target is resolved at execution time, never hardcoded

The Fable-5 audit's R13 names `7b337d5` as the rebase target. **That target is
superseded and MUST NOT be used**: `origin/main` has since advanced to `b28f8e4`
(DF-3) and beyond. The reconciliation rebases onto **the `origin/main` resolved at
execution time after `git fetch origin`**, and the executor records the resolved
SHA in the reconciliation commit / PR body. Rebasing onto any hardcoded SHA is
prohibited under this record because it re-creates the divergence it is meant to
close.

The replay is conflict-free by construction for these eight commits: `origin/main`
changed neither manifest file between the merge-base `075cd5c` and `b28f8e4`.

## Decision A4 — The evidence ref must be made durable, and evidence refs are never force-written

The counted spend A1(b) protects currently has **no witness off this machine**:
local `refs/heads/research-evidence` (`0e812d1`) carries 7/27 and n=22, while
`origin/research-evidence` (`9e5a58e`) is stale at 1/5 and n=16. The two refs have
**genuinely diverged** — merge-base `d174a9d`, 11 commits remote-only / 160
local-only — so a plain `git push origin research-evidence` is **not** a
fast-forward and will be rejected.

Binding rules:

1. **`--force` and `--force-with-lease` are prohibited on any evidence ref**
   (`refs/heads/research-evidence`, `origin/research-evidence`) under this record
   and under LOCK-036. A rejected push is a signal to reconcile, never to
   overwrite.
2. The local ref **must not be deleted or reset** before an off-machine witness
   exists: `scripts/log_trial.py` tolerates the recorded `git_commit` values via
   that ref (`scripts/log_trial.py:342-343`), and the last recorded commits
   (`245545e`, `991fe86`) are reachable from it and from no other ref that
   survives the rebase.
3. Durability MUST be established by a procedure that adds history and takes no
   content from the remote lineage. **Which such procedure is used is an OPERATOR
   ELECTION, not a decision of this record** — see the reconciliation runbook's
   residual-decision register. Whichever is elected, the resulting remote state
   MUST satisfy: (i) the pushed tree is byte-identical to the local evidence tree
   (7/27, n=22); (ii) `9e5a58e` remains reachable; (iii) no ref was force-written.

## Decision A5 — Working-tree disposition: narrative is PRESERVED; VOID adjudicative artifacts do not bind

At the time of this record the stale `main` checkout holds five uncommitted files.
Their disposition:

**(a) PRESERVED — the loop-provenance narrative.** `PROGRESS.md`,
`optionsr_logs/MASTER_LOG.md`, `optionsr_logs/research/CYCLES_LEDGER.md`, and
`optionsr_logs/research/EDGE_BACKLOG.md` are **pure appends** (zero deletions on
every one) and are the honest, contemporaneous record of what the loop did,
including the crashes. They **MUST be carried forward** onto the reconciled
branch. They are *narrative*, not *evidence*: they may be cited for what happened,
never for what is true about an edge. The append line counts MUST be re-derived at
execution time from `git diff --numstat` — they are not fixed, because the
scheduler has continued to append to `CYCLES_LEDGER.md`.

**(b) NOT BINDING — adjudicative artifacts of the four VOID campaigns.** Any
cemetery burial, moratorium, death certificate, or gate verdict produced by the
four campaigns in the table above is VOID under A1(a) and **MUST NOT bind future
research**. In particular, a moratorium derived from a VOID gate FAIL does not
block re-proposal of the same edge on the post-DF-1 substrate. Whether such an
artifact is physically removed or physically retained with a VOID marker is an
**OPERATOR ELECTION** (the currently uncommitted 19th `data/cemetery.parquet`
row for `GEN-termslope-calm-condor-01` is the only live instance); either way
A1(a) governs its weight, and the campaign remains fully recorded in the two
manifests, in `CYCLES_LEDGER.md`, and in the `PROGRESS.md` narrative.

**(c) The three unadjudicated 2026-07-22 edges are unaffected.**
`GEN-etf-volflush-pcs-01`, `GEN-defvol-regime-pdv-01`, and
`GEN-ivrankhigh-condor-01` are prereg *proposals* that consumed zero spend; their
`EDGE_BACKLOG.md` entries stand, and re-deriving their grids against the post-DF-3
lake at run time is expected, not a violation.

## Decision A6 — Structural fix: an ARMED tick refuses a checkout it cannot show to be current

`src/optionsr/agents/research/checkout_preflight.py` (new) exposes
`checkout_halt_reason(repo_root)`, wired into `scripts/research/run_loop_cycle.py`
through the seam `_checkout_preflight_reason()`. It is evaluated **only when the
tick is ARMED and only AFTER `SafetyControls.preflight_halt_reason()`
(`src/optionsr/agents/research/controls.py:133`)**, so a disabled / killed /
capped / over-budget tick is byte-identical to its behaviour before this record
and still touches no network. On refusal the tick logs `disposition=HALTED` with
the reason and returns 0.

The gate refuses on the first of:

- **(i) enumerated required modules missing.** A named list of governance modules
  — initially `src/optionsr/agents/research/data_gate.py`, the DF-1 honest-data
  gate — must exist in the running checkout. This is stated honestly as an
  **enumerated tripwire list**, not a general proof of currency; extending the
  list is a code change, not an amendment.
- **(ii) HEAD does not contain the newest `origin/main` known to the checkout.**
  The comparison is `git merge-base --is-ancestor origin/main HEAD`. **The loop
  performs no unconditional fetch**, so `origin/main` is a remote-tracking ref of
  bounded-but-unknown age; whether the gate refreshes it first, and how it behaves
  when that refresh fails, is set by the operator-configured policy knob
  `OPTIONSR_CHECKOUT_PREFLIGHT_FETCH` (`off` / `soft` / `hard`) — **this record
  does not choose that value.** An unresolvable `origin/main` is a refusal
  (fail-closed): a checkout with no upstream witness cannot be shown to be
  current.
- **(iii) a tracked governance path is dirty.** Compared with `git diff
  --name-only HEAD -- <paths>`, i.e. **tracked modifications only** — untracked
  files are deliberately NOT a trigger. The path list is a module constant.

**Honest limitation, inscribed deliberately.** Clause (ii) as implemented with
`OPTIONSR_CHECKOUT_PREFLIGHT_FETCH=off` proves only that HEAD contains the
**last-fetched** `origin/main`; it can pass against an arbitrarily stale
remote-tracking ref. It would **not** by itself have caught the 2026-07-18/20
incident this record disposes of (local `main` was *ahead* of the then-cached
`origin/main`, and `data_gate.py` did not exist on any ref until 2026-07-22).
Clause (i) is what would have caught that incident. This amendment does **not**
claim clause (ii) makes A1's class of taint unrepeatable; it claims the
combination narrows it, and it names the residual gap so no later record can
mistake the gate for more than it is.

## Conditions and non-grants

1. **No arming.** This record grants no GATE-4 arming authority and no
   paper/live authority; LOCK-029 is untouched. `optionsr_logs/research/KILL`
   stays in place and the loop stays hard-paused until an explicit, separate
   operator act.
2. **No gate math.** No constant in `lib/afml/gates.py`, no four-metric
   threshold, no `config/generated_multiplicity.yaml` value, no book roster, no
   ship rule changes.
3. **No un-counting, ever.** Any future proposal to reduce either manifest
   counter requires its own amendment and must state, on the record, which
   already-searched configurations it proposes to make invisible to the gate.
4. **Numbering.** This record takes `LOCK-035 amendment 001`; LOCK-035 had zero
   amendments at `c3f4d85`. The three unratified drafts under
   `optionsr_logs/decisions/_staging/` hold no reserved number — numbers are
   assigned at ratification.

## Cross-references

- LOCK-035 (`LOCK-035_generated_family_multiplicity.md`) — the record amended.
- LOCK-036 (`LOCK-036_generated_manifest_durability.md`) — the durability /
  monotonicity invariant A2 inscribes.
- LOCK-011 (`LOCK-011.md`) — the global trial manifest's sole-writer rule.
- LOCK-048 amendments 004 and 005 — the DF-2/DF-3 versioned-extension line this
  remediation lands alongside. *(Present on the tranche base `c3f4d85`; if PR #293
  is closed unmerged, this bullet must be struck before ratification.)*
- `optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md` — Top Risk #1,
  Findings A1 and T4, Recommendation R13.

## Signatures

- Operator: Charles Lyding — RATIFIED via explicit in-session delegation of
  LOCK-fix authority to the build session (2026-07-23), acting on the Fable-5
  audit R13.
- Drafted + ratified by: build session (Claude, SESSION-19/20 governance
  remediation, tranche 2) under that delegation.
