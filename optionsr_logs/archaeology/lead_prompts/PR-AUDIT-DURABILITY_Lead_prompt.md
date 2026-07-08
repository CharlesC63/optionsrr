# PR-AUDIT-DURABILITY — Anchor the evidence chain against working-tree resets

**Branch:** `pr/audit-durability` off `main` (must include PR #149 / PERSIST-034 — this PR
builds directly on its `persist.py` + `refs/heads/research-evidence` machinery).
Open as PR vs `main`. Do not self-merge.
**Why:** the second of the two LOCK-034-named Phase-0 gates (with PERSIST-034, merged).
FABLE5 audit S2-V6 (sustained FAIL) found three evidence losses in 24h; PERSIST-034 closed
the orphaned-prereg leg. This PR closes the remaining two: the **lost trial-manifest
increment** (a working-tree write reverted by a later checkout — the global N under-counted
adjudicated trials, corrupting every future DSR deflation) and the **ledger gap** (a cycle
run in another worktree wrote its activity JSONL to that worktree's copy, which was then
deleted). After this PR merges, the LOCK-034 condition is satisfied and MINE-01 may dispatch.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Scope: `scripts/log_trial.py`, `scripts/research/run_loop_cycle.py`,
  `src/optionsr/lib/**` (incl. `activity_log.py`, `persist.py`), tests, docs, hooks/CI if
  needed. Do NOT touch `lib/afml/gates.py` constants, `contracts.py`,
  `models/registry.yaml`, loop disposition logic in `agents/research/loop.py`, or any
  `LOCK-*.md`.
- READ `.github/workflows/trial_manifest_guard.yml` FIRST and comply — the manifest has its
  own CI guard; this PR's commit pattern must satisfy it, not weaken it.
- A durability failure must never crash or block a cycle (same posture as PERSIST-034):
  log `persist.trial_commit_failed` / equivalent and continue; the loud failure mode is the
  verifier (below), not the hot path.
- Use the hook-fixed per-file ruff (post-#149); never repo-wide formatting.

## Scope

### 1. Trial increments become commits, not working-tree writes
Extend `scripts/log_trial.py --increment`: after the atomic manifest write, immediately
`git add optionsr_logs/trial_manifest.json && git commit` (message
`trial: n=<N> (<correlation_id>)`, correlation id passed via a new `--cid` arg from the
loop's call site in `run_loop_cycle.py:_make_trial_increment_fn`) and push
`HEAD:refs/heads/research-evidence` via the PERSIST-034 push helper. Failure → ledger event
+ continue. Result: an increment can no longer be silently destroyed by a checkout/reset —
it is reachable from a pushed ref within its own cycle.

### 2. HEAD-ancestry verification before counting
Before incrementing, `log_trial.py` verifies the manifest's recorded `git_commit` (the last
increment's commit) is an ancestor of current HEAD (`git merge-base --is-ancestor`). If it
is NOT — i.e. history was rewound past a counted trial — REFUSE to increment, print the
reconciliation instructions, and exit non-zero. The loop call site treats that as a cycle
error (it must surface, not silently re-issue the same N — that is exactly the S2-V6
failure where two campaigns both logged n=5).

### 3. Canonical activity root (closes the ledger-gap leg)
`activity_log.ACTIVITY_ROOT` currently derives from `__file__`, so a worktree session
writes its ledger into the worktree (deleted with it). Add env override
`OPTIONSRR_ACTIVITY_ROOT`; teach the swarm launcher (`agents/swarm/launcher.py`) to set it
to the MAIN repo's `optionsr_logs/activity/` when spawning worktree Leads; default behavior
unchanged otherwise. Document the convention in the module docstring.

### 4. The verifier (loud, operator/CI-runnable)
`scripts/verify_evidence_chain.py`: cross-checks (a) manifest `n` vs the count of
`research.trial_logged` events across `optionsr_logs/activity/research/*.jsonl` (flag
duplicate-N events — the S2-V6 signature), (b) every `research.prereg_committed` event's
path has a commit reachable from `research-evidence` or `main`, (c) cemetery row count vs
`research.cemetery_write` events. Exit non-zero on any divergence, with a per-finding
report. Wire a CI job that runs it in report-only mode (non-blocking initially; flipping it
to blocking is a follow-up decision).

### 5. Tests (hermetic)
Tmp-git-repo fixtures: increment-commits land with the right message/trailer-free format
and satisfy `trial_manifest_guard` semantics; ancestry check refuses after a simulated
reset; duplicate-N detection in the verifier; env-override activity root; push failures
swallowed + ledgered. No network, no real pushes (stub the push helper).

### 6. Docs + PROGRESS
Extend `docs/architecture/persistence.md` with the trial/ledger durability section;
PROGRESS.md dated section.

## Acceptance criteria
1. All CI green incl. `trial_manifest_guard`; new tests green; per-file ruff clean.
2. Simulated S2-V6 replay (reset past an increment) → `log_trial.py` refuses with non-zero
   exit and a clear message (test-proven).
3. `scripts/verify_evidence_chain.py` runs clean on the repo's real artifacts, or its
   findings are listed in the PR body (pre-existing divergences like the morning/evening
   duplicate n=5 are EXPECTED findings — report, do not "fix" history).
4. PR body cites S2-V6 and states: with this merge, both LOCK-034 Phase-0 gates are
   satisfied and MINE-01 is formally unblocked.

**Out of scope:** mining/dashboard code, cemetery calendar fix (PR-CEMETERY-CAL),
cycle tombstone (PR-CYCLE-TOMBSTONE), any rewrite of historical manifest entries.

**End of PR-AUDIT-DURABILITY handoff.**
