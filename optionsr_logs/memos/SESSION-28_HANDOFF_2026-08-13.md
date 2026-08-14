# SESSION-28 HANDOFF — 2026-08-13 ~23:55 ET (operator context-limit transition)

**Read order for SESSION-29:** CLAUDE.md (its read-order applies; the two
SESSION-27 staleness notes still hold — indicators 24/363, the loop's halt
is `optionsr_logs/research/CREDIT_HALT` not the KILL — plus one NEW
staleness note: the WHAT-EXISTS "research loop HARD-PAUSED / condor fix
pending" text predates today: **the ENTIRE R1 arc is now MERGED**) → this
file → PROGRESS.md SESSION-28 addenda 1–7 (the day's complete record;
addendum 6 = the R1-core merge, the review catches, and the operator items
the ceremony surfaced) → the task list (10 tracked; authoritative mirror
below). Journal new work as **SESSION-29 addendum 1** onward.

## WHAT HAPPENED TODAY (SESSION-28 — R1 built END TO END, one session)

1. **THE WHOLE R1 ARC IS ON MAIN** — B4 → B3 → B2 → R1 core, each through
   the full ceremony (worktree + failing-first + dual adversarial review +
   independent verifier + FF-merge), all branches pushed:
   - **B4** (mid-fill convention): measured before/after on both trees
     (memos/B4_BEFORE_AFTER_MEASUREMENT_2026-08-13.md + committed
     harness/JSONs); two fantasy-pricing classes ended (zero-ask legs
     priced as free money; crossed-bid fills); the ceremony caught the
     condor skip-taxonomy defect, the stale REALISM SPEC, a BLOCKING
     cross-tree cost-test failure, and the economics screen's now-false
     CROSSED-basis note (all fixed).
   - **B3** (per-event persistence): AUC/path-IC recomputable from the
     artifact alone; per-event tickers (memo per-ticker split is REAL);
     exit reasons; feature snapshot; CID UNIFICATION (one id across
     prereg/memo/artifact, set BEFORE the prereg write). Ceremony caught a
     latent merge-collision (a score column named net_pnl crashed
     campaigns), ±inf writing invalid JSON, and a false memo note.
   - **B2** (prereg completeness): the prereg now registers the FULL
     priced object (deltas/DTE full-line rendering, named sim-defaults,
     entry_timing), the WINDOWS + their derived/env-override source
     (fail-loud tie to the runner's constructed windows), and the EXIT
     POLICY VERBATIM + sha256 — un-HARKable exit parameters. Ceremony
     caught a shell-mangled commit message (amended pre-merge), vacuous
     assertions (mutation-proven), and a live-artifact replay regression
     (policy-universe seeds — fixed per the registration doctrine).
   - **R1 CORE** (the managed-exit capability):
     `src/optionsr/sleeves/_common/managed_exit.py` (P/T/S engine; signed
     profit targets; calendar Exit-at-DTE + the never-hold-to-expiration
     backstop; entry-day Wilder-ATR ladders; 8x21 cross-stop primary +
     2-closes sensitivity; integer-lot tranches at the 3-lot reference;
     fail-honest ladder: defer-counted / censor-bucketed; exits at B4
     mids + exit leg costs) + `config/exit_policies.yaml` (the add.18
     transcriptions, per-value citations) +
     `src/optionsr/agents/research/exit_policies.py` (fail-loud loader) +
     the runner's managed path (params `managed: true`; policy by system
     id; blocked_on_engine for anything unruled; declared-policy
     divergence raises; sensitivity priced report-only; the PRIMARY
     policy replaces the gate series on single AND GRID paths; managed
     artifact record with entry-cost decomposition; unmanaged artifacts
     byte-identical, golden-pinned). **THE CEREMONY'S BEST WORK: the dual
     review caught TWO BLOCKING defects** — the managed series never
     netted the sims' ENTRY costs, and the debit settlement sign error
     booked max-loss expiries as GAINS — plus wrong ATR anchor day
     (signal vs fill), the contradictory UNPRICED-MANAGEMENT block, zero
     grid coverage, and an unimplementable warmup promise. All fixed
     failing-first; the verifier confirmed both blockings closed TO 1e-9
     (never-firing managed == unmanaged sim exactly, both structures,
     both settlement signs) and every mutation now dies.
2. **Also landed on main:** the exit-tier walkthrough for the operator
   (memos/EXIT_TIER_WALKTHROUGH_2026-08-13.md — LOAD-BEARING: the closing
   order's `limit_price` is NEGATIVE, the debit sign convention);
   ROUTE_DAY_RUNBOOK amendment 7 (fill-day lessons); the pre-existing F3
   army-precheck TypeError fix (dead_signal_ids kwarg — both review
   rounds had flagged it; the two long-red dry-guard tests now green).
3. **Two cwd incidents, both caught and repaired with zero residue** (the
   handoff warning earned its keep twice): a commit briefly landed on main
   sweeping the untracked quarantine dir (never pushed; reset
   byte-identical) and one merge ran against the wrong repo from a stale
   worktree cwd ("Already up to date" — re-run with -C).

## IMMEDIATE FOR SESSION-29 (in order)

1. **B1+B5 + the MANAGED-DISPATCH FLAG** (task #10; the flag BLOCKS
   dispatch, B1/B5 block only verdict-READ). **AUDIT FINDING (this
   handoff's own audit, four-probe verified): NO production dispatcher
   can set params managed:true today** — the runner honors
   params[managed]/[exit_policy] and replication rebuilds them, but
   run_backlog_campaign, the loop, and spec_to_params carry zero managed
   wiring. SESSION-29 builds the small dispatcher seam FIRST (a --managed
   flag on run_backlog_campaign that sets params managed:true + the
   exit_policy dict from exit_policies.load_exit_policy_dict(system), so
   the prereg registers policy+hash BEFORE dispatch — the B2/R1
   registration chain end-to-end); full ceremony, small build. THEN
   B1+B5: B1 = memo population lines
   (triggered/priced/skipped/deferred/censored per phase per cell) + the
   MANAGED disclosure rendered into the memo (policy sha, censored/
   deferred counts, PRICED-AT-EOD-MARKS; the artifact side is complete —
   the composer at memo/composer.py:243 region renders only the unpriced
   block today; the R1 review recorded this as the B1 gap). B5 = the
   LOCK-027 drift-aware null wired into grid `_binom_p` selection. Full
   ceremony each.
2. **Operator acts that unlock the re-runs:** flip `landed: true` for
   `managed-exit-pricing-r1` in config/capabilities.yaml (+ the
   CODEOWNERS line, .github is operator-only) and refuel CREDIT_HALT at
   your timing → task #4 dispatches: EDGE-13/15 managed re-runs, $0
   pattern (ANTHROPIC_API_KEY unset, tee'd, idempotent prereg), env
   windows RESEARCH_DISCOVERY_START=2022-01-01 _END=2024-04-27
   RESEARCH_OOS_START=2024-07-01 _END=2025-12-31, dispatcher params
   `managed: true` + the exit_policy dict from
   `exit_policies.load_exit_policy_dict(system)` (the prereg then
   registers policy + hash BEFORE dispatch). New trials n=27+;
   kill-criterion governs (5 managed full-power FAILs zero passes closes
   the line); post-R1 managed FAILs BURY.
3. **Operator: the exit-fill round trip** (task #9, THIS WEEK):
   walkthrough ready (memos/EXIT_TIER_WALKTHROUGH_2026-08-13.md);
   route-day discipline (main checkout, never the 2-min !-shell,
   python -u, timeout > 10x fill-wait); then flat-and-reconciled →
   Phase 3 cutover on your word (laptop bootout FIRST, state.db rides
   quiesced, MIGRATION_RUNBOOK_2026-08-07.md).
4. **E2** (~40 min, operator, ORATS intraday engine) before the FIRST
   managed verdict is READ.
5. **Operator residue** (non-blocking): CODEOWNERS line; system-8 sha
   (f6cb2a3737fa64d7694abc8463a2cd5697cac71bfe8683a0809c86409d15be01);
   EDGE-16/17/18 blanks; DDS re-mirror / IBIT identity split;
   EDGE_CHARTER_H2:19 / H3:22 still say "entry credit at crossed spread"
   (one-line amendments, charter surface); artifact-size call (B3 ~2x at
   EDGE-15 scale, git-committed — gzip/LFS decision); optional warmup
   pre-window margin (the floor = the policy's longest rule period; any
   larger margin is your number); the state-based EMA cross-stop reading
   (enter-into-broken-stack exits day one — amend if unwanted);
   deferral_days = CALENDAR days (redefine if you want marked-day
   counts); Claude Desktop OAuth re-login.

## STANDING RAILS THAT BIND SESSION-29

- Journal every act to the MAIN checkout's PROGRESS.md; operator-directed
  acts VERBATIM; stop-hook: `git -C .claude/worktrees/p0-fix-package
  fetch origin && git -C ... merge --ff-only origin/main`. Direct pushes
  to main under the operator's bypass are established.
- **WATCH YOUR CWD** (two incidents today): every git act with explicit
  `-C` or absolute paths; `git add -A` ONLY inside a worktree you
  verified with `git -C <wt> status` first (the quarantine dir
  `optionsr_logs/local_dup2_quarantine_2026-08-03/` must STAY untracked
  on main).
- **Commit messages FROM FILES** (`git commit -F <file>`): zsh backticks
  in `-m` strings get command-substituted (the B2 mangling; caught by
  review in the only repairable window).
- Every build: worktree + failing-first + dual adversarial review +
  independent verifier. THIS SESSION'S CATCHES (do not skim reviews —
  every single round found real defects): entry-cost basis, debit
  settlement sign, merge-collision, ±inf JSON, replay regression,
  vacuous assertions, toothless pins, shell-mangled provenance.
- D6.1 zero LLM-set numbers; add.18's rulings are the operative
  decisions — cite, never re-litigate. config/exit_policies.yaml is the
  ruled-value transcription (per-value citations).
- Dispatch posture: ONLY the EDGE-13/15 managed re-runs, and only after
  the operator's landed:true + refuel. CREDIT_HALT holds until then.
- Seam contracts learned today (save yourself the rediscovery): the
  runner's INJECTED chain_loader serves the sims' WIDE shape (the
  long->wide pivot lives only in the production default loader; the
  managed marks wrapper passes wide through); sims enter at t+1 (serve
  the entry chain on the FILL day in fixtures); the B4 both-sides
  validation means a fixture mid minus half-spread must stay POSITIVE;
  `_series` merges ONLY [ticker, trade_date, _edge]; hermetic runner
  tests must stub system_loader AND bars_loader or production paths hang.
- The `!`-shell has a 2-MINUTE timeout; iCloud is hostile;
  EXTERNAL_SURFACE_PROTOCOL for ORATS et al.

## KEY DOCS (optionsr_logs/, memos/ unless pathed)

PROGRESS.md SESSION-28 addenda 1–7 · B4_BEFORE_AFTER_MEASUREMENT +
b4_measurement/ · EXIT_TIER_WALKTHROUGH · ROUTE_DAY_RUNBOOK (am.7) ·
R1_MANAGED_EXIT_PRICING_DESIGN (as amended by add.18 — now BUILT) ·
config/exit_policies.yaml · SESSION-27_HANDOFF (the fill-day record) ·
MIGRATION_RUNBOOK_2026-08-07.

## THE TASK SEQUENCE (transitioned; audited 2026-08-13 ~23:55 ET)

The native tracker is session-scoped. RECOVERY: this section is the
authoritative mirror — recreate in the new session's tracker from THIS
list, statuses included.

| # | Status | Task |
|---|--------|------|
| 1 | DONE | Route day: first paper fill (D5 rung 3) — FILLED 2026-08-13 12:51:56 |
| 2 | DONE | Feedback seed (D5 rung 5) — TCA channel live, first artifact banked |
| 3 | pending | Portfolio layer BEFORE any second strategy (D5 rung 4) |
| 4 | pending (unlocks on OPERATOR flips + the task-10 dispatch flag) | Managed re-runs EDGE-13/15 — **R1 IS LANDED**; dispatch waits on operator landed:true + CREDIT_HALT refuel AND the managed-dispatch flag (task #10 — audit finding: no dispatcher can set managed:true yet); ruled windows (disc 2022-01-01..2024-04-27 / OOS 2024-07-01..2025-12-31), $0 pattern, params managed:true + registered exit_policy, new trials n=27+, kill-criterion governs, managed FAILs BURY |
| 5 | DONE | Operator decision batch — resolved at the add.18 sitting |
| 6 | parked | Repo reorg — after the machine question settles |
| 7 | DONE | Migration Phase 1 (drive complete + ejected) |
| 8 | DONE | **R1 build COMPLETE** — B4+B3+B2+core all merged (branches r1/b4-mid-fill-convention, r1/b3-persist-artifacts, r1/b2-prereg-completeness, r1/core-managed-exits — ALL PUSHED to origin, survive cutover) |
| 9 | pending (OPERATOR) | **Exit-fill round trip** — close SPY 9/11 722/717 via the exit tier THIS WEEK (walkthrough ready; limit_price NEGATIVE; not via the 2-min shell); then flat-and-reconciled → cutover on operator word |
| 10 | pending | **Managed-dispatch flag (BLOCKS dispatch; audit finding) + B1+B5 (before any managed verdict is READ)** — (a) run_backlog_campaign --managed seam setting params managed:true + registered exit_policy; (b) memo population lines + managed disclosure rendering (composer); (c) LOCK-027 drift-null into grid selection |

CRITICAL PATH: B1+B5 (session) ‖ exit fill → cutover (operator) →
operator flips landed:true + refuels → task #4 managed re-runs → E2
before the first verdict READ → the first possible ADVANCE in the
fund's history.

**Audit note (this handoff was itself audited; one MATERIAL correction):**
the original transition text implied the managed re-runs could dispatch on
the operator flips alone — the audit's four-probe found the
dispatcher-side managed wiring DOES NOT EXIST yet (see immediate item 1
and tasks #4/#10, amended). Everything else verified: all four R1 branches
verified pushed (`git ls-remote`); main == origin/main at the handoff
commit; addenda 1–7 verified present; the task table matches the live
tracker (10 rows); the quarantine dir verified untracked; both cwd
incidents verified zero-residue in `git log`/`git status`.
