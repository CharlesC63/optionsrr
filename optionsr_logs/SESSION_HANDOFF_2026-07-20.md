# OptionsRR — Session Handoff (2026-07-20, end of SESSION-15)

Read after `CLAUDE.md` and `optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`.
This captures the delta since the plan's last commit so a fresh session continues seamlessly.

## Where we are
- **origin/main HEAD:** `af9b020` (+ this handoff commit). GATE 4 LIVE; GATE 5 empirical-open.
  Registry unchanged: `current_live={}`, `current_paper={regime_v0_1_0}` (LOCK-006 classifier).
- **Loop PAUSED on console credits** (ticks CRASHED since 2026-07-18T09:17:24Z). Refuel = operator task **A0**.
- The master plan (renamed to `INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`) carries the canonical
  **§11 FULL TASK SEQUENCE** (bands Q1–Q5 + operator lane + empirical). Read `§0`→`§2`→`§11`→`§12`.

## Merged this session (all on origin/main)
- Fugu round 1: **#274** ARCH-7, **#275** IND-8, **#273** A2 (with the provenance fix — see below), **#276** plan sync.
- Direct builds: **#277** SR-26-2 model-risk framework doc (`docs/architecture/model_risk_framework_sr26-2.md`, §9-H),
  **#278** IND-2 originals hash-pin, **#279** ARCH-8 secret-scanner widening.

## A2 — the one that mattered
A2 (replication pre-Board) is `done`, BUT fugu's first build had a GATE-5-fatal blocker I caught + fixed in #273:
the prereg-first commit advances HEAD past the pinned campaign-start commit, so `check_provenance` MISMATCHed →
`CANNOT_VERIFY` → **every survivor parked → GATE 5 unreachable**. Fix: the seam replicates against a detached
worktree at the pinned commit (fail-closed) + a real-seam integration test. Lesson: **verify agent-built PRs
against the real code path, not just green CI.**

## IND-9 — DECIDED, ready to build (do NOT re-litigate)
Hardening the truncation-invariance probe (denser cuts, 2 regime frames) surfaced that SwingLevels'
`swing_high_pivot` / `swing_low_pivot` sub-parts **repaint** (value at the pivot bar appears only ~100 bars
later, at confirmation) — they are documented hindsight pivot-LOCATION markers (`swing_levels.py` docstring
lines ~78-81), **not consumed as features** (four-probe empty), distinct from the causal `swing_high`/`swing_low`
LEVEL series which ARE causal. The existing coarse test (CUTS=400/560/720/899) passes only by luck.
**VERIFIED 2026-07-20:** a dense 2-frame probe across ALL indicators finds **0 OTHER** repainting sub-parts —
only these 2 markers.
**Operator-approved resolution (build this):**
1. Add `_HINDSIGHT_PIVOT_MARKERS = {"swing_high_pivot","swing_low_pivot"}` (with the rationale above).
2. Add a dense multi-frame probe (`_DF2 = _synthetic_ohlcv(seed=27)`, ~15 deterministic cuts from 300→N-1 per
   frame) over `ALL_INDICATORS`, **excluding** those 2 markers; compute once per cut.
3. Apply the SAME exclusion to the existing `test_every_subpart_is_truncation_invariant` so it stops passing by luck.
4. Add a test that PINS the markers' repaint-by-design (justifies the exclusion; fails if they ever become causal).
5. Keep/extend the planted-look-ahead self-test on both frames (non-vacuity).
File: `tests/indicators/tos/test_truncation_invariance.py`. Runtime ~7s. No indicator CODE change.

## Operator-owed (unchanged, gates the loop)
- **A3** — rule the final R1 falsification stance (binding recommended). Last GATE-5 spine item (A2 now done).
- **A0** — +$50 console credits **AND** raise `RESEARCH_LLM_MONTHLY_CEILING_USD` to **≥~$102** in
  `~/Library/LaunchAgents/com.optionsrr.research-cycle.plist`, reload the job. Do A3 in the same sitting.
- **Push the 6 loop-trial commits** on local `main` (backup: `backup/loop-trials-20260720`) — they need the
  operator's push path to reach protected main.

## Next buildable queue (agent, [now]) — after IND-9
ARCH-6 (SHA-pin actions), ARCH-9 (ruleset export/drift), DATA-4 (QA cadence), DATA-9 (vendor-schema probe),
IND-3 (frozen 21/21 pins), A5 remainder (un-park 26 conftest tests = **triage**, delist verification,
iv-validation widening, hygiene batch), **A6** (σ_trial→DSR wiring — DU-1, delicate: gates.py carve-out + LOCK).
Build discipline: branch-per-task `build/<id>-<slug>` (or `fugu/<id>-<slug>`), PR-only, operator merges,
LOCK-adjacent code config-gated OFF + drafts staged under `decisions/_staging/`.

## Housekeeping note
Local `main` working tree is being reconciled to origin/main at session end (loop live-state files —
cemetery/CYCLES_LEDGER/EDGE_BACKLOG — stay uncommitted; that is normal). If a fresh session sees local main
behind origin, run: `git stash push <loop files> && git rebase origin/main && git stash pop`.
