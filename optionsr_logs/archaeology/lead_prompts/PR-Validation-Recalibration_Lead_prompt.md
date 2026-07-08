# PR-Validation-Recalibration — fix the false-negative machinery (LOCK-027 amendment + engine/data fixes; NO thesis, NO new predictive claims)

**Branch:** `feat/validation-recalibration`
**Run order:** next PR. Precondition: #114 merged. One PR at a time.
**Basis:** `optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md` — read
it first, end-to-end. Three independent audits found the engine bit-for-bit correct and
the data clean, but the gates structurally miscalibrated toward false negatives, plus
two corrupt I:SPX sessions and four anti-conservative conventions. This PR fixes the
machinery. It does NOT re-run any study, re-test any hypothesis, or produce any new
hit-rate/IC/Sharpe claim. The re-adjudication campaign is a separate handoff
(`PR-NearMiss-OOS-Readjudication`) that runs only after this merges.

## Task 0 — LOCK-027 decision record (commit FIRST)

`optionsr_logs/decisions/LOCK-027_validation_recalibration.md`, tagline verbatim:
**"LOCK-023 charter amendment per decision record"** — operator-authorized 2026-06-07
("make sure our backtesting and forwardtesting and overall strategy validation … is
100% accurate and robust so we are not getting false negatives"). Contents — the
amended methodology, each item citing the audit finding it remediates:

1. **Stage-A screen (event/crossing triggers):** the all-bars path-IC ≥ 0.04 arm is
   DEMOTED to a reported diagnostic (column stays, gate removed). New screen, all three
   required: (a) one-sided binomial vs the **in-window drift null** — null prob =
   unconditional P(fwd_return > 0) over the SAME frame/window/hold population, computed
   once per (frame, window, hold) and reported; (b) minimum economic effect: mean net
   ≥ 1.0 bp/event AND t-stat ≥ 2 (cluster-robust: Newey-West on the event series with
   lag = max overlapping holds); (c) **BH-FDR q = 0.10** across the study grid on the
   drift-null binomial p-values. n ≥ 30 unchanged.
2. **Stage-B / advancement gate:** the four-metric ship rule (AUC≥0.55, path-IC≥0.04,
   DSR>0.95, net Sharpe>1.0) is UNCHANGED for live advancement, but is now evaluated
   **only when n_events ≥ minBTL** (`lib/afml/minbtl.py`, target SR = the gate's
   implied per-event SR at the study's trial count). Below minBTL the verdict is
   **UNDERPOWERED** — reported, no FAIL, no cemetery row; the cell may accrue events
   via paper/forward capture. Rule-based constant-edge triggers (edge constant at fire
   bars): AUC and path-IC legs are N/A-by-design (declared per cell), not NaN→auto-FAIL.
3. **Annualization:** per-event Sharpe annualized by √(events/year) measured on the
   cell's own event series. The legacy √252 column is kept, renamed `sharpe_legacy252`,
   for cross-study comparability. All gates read the honest column.
4. **Delta-1 stop semantics:** the level-invalidation exit is renamed
   `breach_close_exit` (it is not a stop order). Tables report BOTH `net_engine` (old
   convention) and `net_stopfill` (exit at `min(low[i], open[j])` on the breach bar).
   Gates evaluate `net_stopfill`.
5. **Paper protocol kill rule** (supersedes the N≥30 rule in the playbook): kill iff
   Wilson-80% upper bound of hit-rate < 0.55, evaluated one-shot at N=50 and N=100
   (audited false-kill on a true 60% edge: ~6% vs 29–51% under the old rule). Cum-net
   rule: kill iff cum net < 0 at N=100 (not 30).
6. **Trial accounting (documentation only):** manifest counts +1 per campaign; DSR
   deflates at the study-internal pre-registered cell count. Both stated in every
   prereg; no numeric change.
7. **Root cause + single-source-gate rule (the LOCK-025 recurrence).** Record the
   root cause explicitly: LOCK-025 (2026-06-03) already fixed minBTL enforcement (D6)
   and demoted a miscalibrated path-IC gate (D4) — but only at the three production
   call-sites in its scope. The 0DTE study engine was written the NEXT DAY (commits
   6c5158a/379a716, 2026-06-04), hand-rolled its own gate from the un-amended manual
   §5 text, imported only the low-level `deflated_sharpe` primitive, and thereby
   re-created both failure modes. Therefore, binding rule: **no module outside
   `lib/afml/` may hand-roll an advancement/screen verdict.** New canonical helper
   `lib/afml/gates.py::study_gate(...)` encapsulates the LOCK-027 Stage-A screen and
   Stage-B gate (incl. minBTL/UNDERPOWERED and N/A-by-design legs); the study engine
   calls it; manual §5 is amended IN THIS PR so the source of truth can never again
   lag the locked methodology.

## Task 1 — engine fixes (`src/optionsr/sims/zero_dte_study/`)

1. `stage_a.py`: add `drift_null` per (frame, window, hold); binomial vs drift null
   (keep `binom_p_vs_half` column); add BH-FDR pass flag; demote IC per LOCK-027 §1;
   cluster-robust t on mean net.
2. `stage_b.py` + `oos_trial.py`: minBTL wiring + UNDERPOWERED verdict path; N/A-by-
   design AUC/IC for constant-edge cells; √(events/yr) annualization + legacy column.
3. `confluence.py`:
   - `build_confluence_events`: **I:SPX staleness guard** — per session precompute
     minutes-since-last-real-I:SPX-bar at each SPY label; any event whose entry or exit
     label is > 5 min stale ⇒ skip (count + report `n_skipped_stale`). The audit found
     ffill silently injected prior-session spot on 2024-08-22 / 2025-09-09.
   - `delta1_table`: add `net_stopfill` per LOCK-027 §4.
   - Tag `is_half_day` on events; exclude session-last-bar events in POWER (fwd≡0
     guaranteed-loss artifact) with a reported exclusion count.
4. Loader assertion: any session where SPY has ≥380 RTH 1m bars but I:SPX/1m has <300
   ⇒ loud warning listing the session (would have caught both bad sessions).
5. `lib/afml/gates.py` per LOCK-027 §7 (mypy --strict clean is NOT required — only
   `contracts.py` is; but keep it typed) + refactor `stage_a.py`/`stage_b.py`/
   `oos_trial.py` to call it. CI guard: a test that greps `src/optionsr/sims/**` for
   hand-rolled gate literals (`> 0.95`, `>= 0.04`, `>= 0.55` in comparison context
   outside `lib/afml/`) and fails with a pointer to LOCK-027 §7 — crude but effective
   recurrence tripwire.

## Task 2 — data repair

Re-ingest I:SPX 1m for **2024-08-22** and **2025-09-09** via the Massive backfill
script (resumable, skip-existing semantics — force these two partitions). If Massive
still serves the gaps, document them as feed-permanent in the store README and rely on
the Task-1 staleness guard. Integrity report either way.

## Task 3 — tests

Hermetic: drift-null binomial golden (hand-computed small fixture); BH-FDR golden;
minBTL/UNDERPOWERED path; constant-edge N/A path; staleness-guard fixture (synthetic
session with a 4-hour I:SPX hole ⇒ events skipped, counter correct); stopfill-vs-engine
exit fixture (breach bar that closes back above the level ⇒ stopfill < engine);
half-day tag; POWER last-bar exclusion; annualization (events/yr ≠ 252 case).
Truncation-invariance suite still BLOCKING and green.

## Task 4 — docs + logs + PR

Manual §5 amendment paragraph (cites LOCK-027); playbook §risk-rules paper-protocol
update (the Wilson rule, marked "supersedes 2026-06-06 rule per LOCK-027");
PROGRESS + MASTER_LOG; PR vs `main`, 9/9 CI green.

## Hard constraints

NO new predictive statistics anywhere in this PR (no re-runs of any study grid — the
fixtures are synthetic); ORATS untouched; `ORATS_BASE_URL` untouched; `ib_async` only;
no Claude trailers; "advancement gate" terminology; hermetic tests; deterministic;
root CLAUDE.md untouched; no edits to historical results/prereg/decision records —
the old studies' numbers STAND as recorded (the audit is the reinterpretation layer).

## Done means

LOCK-027 committed first; engine fixes + tests green (9/9); I:SPX repair attempted and
documented; manual/playbook amended; PR open vs `main`; awaiting operator merge.
**No study verdict changes in this PR — machinery only.**

---
*Origin: operator 2026-06-07 — "make sure our backtesting and forwardtesting and
overall strategy validation test with data hygiene is 100% accurate and robust so we
are not getting false negatives" → three-agent oversight audit → this remediation.*
