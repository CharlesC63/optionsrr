# CONSOLIDATED PLAN — 2026-07-16 (SESSION-10)

> **⚠️ SUPERSEDED (2026-07-18, SESSION-13).** Folded into the single living master plan
> **`optionsr_logs/INSTITUTIONAL_GRADE_PROJECT_COMPLETION_MASTER_PLAN.md`** (repo-state-audited + expert-verified). Read the master plan for
> current state and the forward plan; this document is retained for history/traceability only.

**Status:** Proposed for operator adoption. Consolidates: the RESEARCH_COMPLETE
directive's remaining surface (P3.1→GATE 5), the two external methodology
audits' triage (8-probe code verification), the full-codebase audit (36/36
groups, 954 files, 214 findings), the institutional-grade audit (76 cited
criteria: EXCEEDS 9 / MEETS 19 / PARTIAL 41 / GAP 7), and the two external
data-edge tracks reconciled into LOCK-048 am-002 DRAFT v2.

**Standing constraints (unchanged):** bucket-only data (R8); rails R1–R11;
gate constants only in `lib/afml/gates.py` (LOCK-027); promotion operator-only
(LOCK-030 am-001); commits `git -c commit.gpgSign=false`, no AI trailers;
`decisions/**` operator-only except via `_staging/`; NO arming without the
literal `proceed GATE 4 daily`.

**Evidence anchors:** `optionsr_logs/audits/CODEBASE_AUDIT_2026-07-16/`,
`optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-16/`,
`optionsr_logs/DATA_EDGE_DECISION_claude_consensus_2026-07-16.md`,
`optionsr_logs/Data-Sufficiency Audit  Systematic EOD Options Platform.md`,
`optionsr_logs/decisions/_staging/LOCK-048_amendment_002_DRAFT_*.md` (v2).

---

## PHASE 0 — Operator rulings (minutes; gates everything downstream)

- **0.1** Hand-commit `LOCK-048_amendment_002` DRAFT v2 from `_staging/`
  (manifest hash appended, am-001 precedent). → unlocks Phase B.
- **0.2** Rule **harden-first vs arm-now**. Bundled statistical calls:
  - **P-4** DSR trial-count semantics: (a) accept LOCK-035 as-is + document
    in A1/data contract, or (b) extend the cumulative floor to curated
    re-runs/retests (small code + LOCK-035 amendment).
  - **P-5** Stage-A FDR: (a) switch BH→Benjamini-Yekutieli (one-line +
    staged LOCK-027 amendment), or (b) keep BH with the written PRDS
    rationale (nested one-sided threshold grids are arguably positively
    dependent).
- **0.3** `regime_v0_1_0` registry ruling: exempting LOCK note (infrastructure
  classifier, LOCK-006 validation path) or demotion to RESEARCH.
- **0.4** Standing operator items: re-mirror the 83 truncated strike-day zips
  (re-stamp `config/truncated_strike_days.txt` same PR); future strikes/bars
  mirror top-ups (re-open ticks + P3.4 lifts automatically); DO NOT run
  `scripts/new_quant.sh` smoketest until R7 lands.

## PHASE A — Pre-arming hardening (~3–5 days of PRs; operator merges each)

**A-Day-1 (the only work that MUST precede the first armed tick):**
- **P-1** Persist per-trial evidence: per-event net-PnL + event-time arrays
  into campaign artifacts + unrounded per-trial SR (unrecoverable
  retroactively; enables effective-N/Var[SR]/σ_trial forever). (~0.5d)
- **R5** Repo-anchor `board.py` audits_dir (launchd cwd hazard for the
  autoroute watcher) + fix loop.py's stale self-promote narrative + assert
  production promote_fn is the held-record writer. (~1–2h)
- **R1** Fix `lint_quant_write_scope.py` FORBIDDEN_PATTERNS path typo
  (`lib/afml/gates.py` → `src/optionsr/lib/afml/gates.py`), same typo in
  `lint_quant_charter.py:52`; unify charter.yaml-vs-charter.md lint targets
  (incl. `.claude/hooks/quant-charter-check.sh`). (~2–3h)
- **R6** `campaign_runner._restore_signal_dates`: DROP entries with no
  recorded signal (currently kept with edge fillna(0.0) + wrong date). (~2h)
- **R-8** Verify delisting-mid-hold sim behavior (institutional-audit GAP:
  what happens when the exit-date chain/bars vanish mid-hold) — fix or
  document the convention. (~2–4h)
- **A6** σ_trial baseline: compute cross-trial Sharpe dispersion from the
  existing activity-ledger metrics (n=16 trials); publish in evidence.
  (~1h — the "single number that decides viability".)

**A-Day-2:**
- **R3** Single-source ship-rule constants: `pipeline/ship_metrics.py`,
  `promotion/gate.py`, `config/ship_rule.yaml`, `.claude/hooks/
  ship-rule-check.sh` all import/derive from `gates.py` SHIP_*; fix the
  `<=` vs `<` DSR-0.95 boundary; **P-7** stage the missing ship_rule.yaml
  manifest pin (operator hand-commit). (~0.5d)
- **R4** `_regime/train.py`: auto-promote on gate PASS → explicit operator
  flag (default off). (~1h)

**A-Day-3:**
- **P-2** Wire `compute_pbo` (CSCV) as a REPORTED diagnostic: per-grid-config
  OOS slices → PBO in campaign result + A1 (manual §0/§5.8 already mandate
  it for promotion; report-only = no gate-constant change). (~1d)
- **P-3** Prereg/A1 pin completion: costs.yaml sha256, HEAD commit, sim
  structure defaults; ADD A1 known-debt flags: early-assignment (short
  legs), LLM parametric look-ahead + post-model-cutoff subsample row. (~2–4h)

**A-per-ruling:** P-4(b) and/or P-5(a) code + staged amendments. (~0.5–1d)
**A-optional:** P-6 one-off leakage probes (shuffled-trigger + one-bar shift,
gate-clean null expected, ~0.5d); doc-drift batch (contracts.py IBKR/12-sleeve
descriptions, stale bucket docstrings, smoke-script narratives, ~2–3h).

## PHASE B — Data expansion build (parallel with A; needs 0.1; ~3–4 days)

- **B1** `iv_surface` v2 derivation PR + job: the am-002 v2 column set with
  binding ROLES (alpha / control_filter / conditioner / experimental) —
  rr25, smile_curv (absorbs butterfly; concave-event gate), iv_rv_gap
  (2016+ two-track certification), vol_of_vol, vol_spread (control),
  net_gamma_oi (conditioner), d_oi_net (experimental, capped 1 family),
  implied_event_move + event_kink_days (magnitude only), borrow_30d from
  the VENDOR fields in raw SMV zips (iRate/divRate/residualRateData,
  2007→2026; parity calc as cross-check; role = exclusion filter). Versioned
  manifest bump; never rewrites transcoded strikes partitions. (~1.5–2d)
- **B2** `underlying_features` dataset PR + job (bars, 2016-07+):
  idio_vol_21d (ANCHOR family), correl_spy_252d, ret_21d +
  dollar_vol_pctile (turnover-momentum inputs; true turnover after B3
  shares-outstanding). (~0.5–1d)
- **B3** Free mirrors PR + operator-run ingest: SEC 8-K Item 2.02 earnings
  index (realized event dates 2004+ — the $0 historical-calendar solve);
  EDGAR security master (SIC sectors + shares outstanding); FRED; CBOE
  vol indices; FINRA short interest/Reg SHO/ATS; Form 4 + 13F — ALL under
  the R9′ publication-time rail (event_date vs published_at,
  reader-enforced). (~1d)
- **B4** Pre-declared validation runs → evidence files; NaN/coverage stamps
  into `config/data_coverage.yaml`; alias/dedup registration (LOCK-035
  binds from trial one). Coverage advance auto re-opens armed ticks +
  fires P3.4 retest lifts.

## PHASE C — Arming (GATE 4)

- **C1** Build P3.1 per SESSION-9 amendment 2: launchd plist ONLY (cron
  forbidden) wrapped in `caffeinate -i`; ENABLED flag + KILL honored
  per LLM turn; cycle flock (R11); windows/embargo from the coverage
  registry (P2.5, fail-LOUD); guard = SKIP only when (a) coverage
  unchanged since last recorded cycle as-of AND (b) 3 consecutive
  completed cycles admitted zero novel hypotheses → log `SKIPPED_DRY`;
  every tick appends a CYCLES_LEDGER row. (~0.5–1d)
- **C2** Operator: literal **`proceed GATE 4 daily`**.
- **C3** First tick RUNS the full window (coverage has advanced since the
  2026-07-10 as-of); promotion held (R6′); budget rails bind.

## PHASE D — Standing operation → DONE-LINE 5

- **D1** ≥3 consecutive unattended daily ticks; ledger rows; ZERO registry
  diffs; spend ledger reconciling to console within 10% → embed machine
  proof in RESEARCH_COMPLETE_EVIDENCE.md (DONE-LINE 5).
- **D2** **Payoff-transport validation campaign** (both external tracks' top
  unaddressed risk): pre-registered — reproduce Cao–Han delta-hedged
  idio-vol, re-run as a vertical; Board-visible either way. Early slot.
- **D3** σ_trial re-estimation as trials accumulate (from P-1 data);
  published each cycle-batch; ~0.23 → viable at ~100–150 clustered trials
  on the 19y panel; ~0.5 → escalate to operator (programme redesign).
- **D4** Panel-length primacy: window policy treats the 19-year panel as the
  scarce resource; ~18/19 years needed at N≈100 trials.

## PHASE E — Post-arming backlog (ordered; none invalidates early cycles)

1. Effective-N/ONC clustering + empirical Var[SR] (`trial_sharpes=`) into
   DSR once P-1 data accumulates — LOCK amendment (changes verdict inputs).
2. **R2** Un-park the 26 conftest-ignored test files (doctrine guards first:
   import-boundary, dispatch-table, lake-audit, sleeve specs).
3. Incremental-contribution gate (Lucky-Factors class): new signals tested
   for orthogonal contribution vs the accepted survivor set — LOCK addition
   once first survivors exist.
4. Independent replication-from-artifacts + nonstandard-error check in the
   promotion path (institutional GAPs 4/7): a validator re-runs the
   survivor from prereg + versioned code/data before Board PASS.
5. Spread-stress harness (75/50% of quoted); costs.yaml broker refresh
   (IBKR → tastytrade/Alpaca schedules; LOCK-005 amendment);
   early-assignment modeling for short legs.
6. A1 additions: benchmark attribution vs passive premia (short-VRP,
   term-carry), regime/structural-break stress section, per-regime tables,
   post-model-cutoff subsample (if not fully landed in P-3).
7. **ML-activation checklist (BINDING before any meta-labeler verdict):**
   t1-label-span purging in PurgedCPCV + horizon-scaled embargo;
   probability calibration; clustered feature importance; AUPRC companion;
   hyperparameter/seed sweeps count as trials.
8. Governance hygiene batch: two-way guild-allowlist parity test;
   chaos-replay.yml missing-script fix; import-linter retired-sleeve
   cleanup (execute FUGU retirement phases); registry_guard trailer-note;
   R7 new_quant.sh smoketest fixes; feature_registry hygiene
   (ALL_40_UNIVERSE scopes, 121 empty per_ticker stubs, strategy_005 card
   desync); PYTHONHASHSEED test fixture; charter-validator tmp_path.
9. Backport the planted-look-ahead harness (weekly_wires version) to
   squeeze_ultra/raf_full discrete legs.
10. Capped fundamentals family (≤3 characteristics, EDGAR XBRL) — future
    amendment; the two external tracks conflict (recorded in am-002 A3.5).
11. Forward earnings calendar purchase — deferred to the paper/live phase.

## PHASE F — Exit (GATE 5)

- First survivor → bridge opens promo PR (complete A1 memo packet) →
  operator squash-merge via GitHub web UI (web-flow signature) → operator
  runs `promote.py --from-merged-manifest` → registry PR merges →
  `current_paper` updated. **Research side is DONE at that merge.**
- Next directive (out of scope here): paper execution (Alpaca runtime
  L1–L6), then paper→live behind reserved LOCK-029.

---

## Critical path

0.1 + 0.2 (operator, minutes) → A-Day-1 (~1 day) → [arm-now branch: C1→C2,
everything else parallel] or [harden-first branch: A-Days-2/3 → C1→C2].
Phase B runs parallel to A/C/D throughout and feeds armed ticks new coverage.

## Effort totals

Phase A ≈ 3–5 build-days · Phase B ≈ 3–4 build-days (parallel) ·
Phase C ≈ 0.5–1 day · D/E ride the daily cadence. Operator time: minutes
per ruling + one merge per PR + the two gate acks.

## Open decisions ledger (all operator-owned)

| # | Decision | Options | Default if silent |
|---|---|---|---|
| 0.2a | Harden-first vs arm-now | A-Day-1 then arm / full A then arm | none — blocking |
| P-4 | DSR-N semantics | accept LOCK-035 / extend floor | accept + document |
| P-5 | Stage-A FDR | BH→BY amend / keep BH + PRDS note | keep + document |
| 0.3 | regime_v0_1_0 | exempt note / demote | exempt note |
| E10 | Fundamentals family | ≤3-char capped / skip | defer |
| ΔOI | Experimental family | keep capped (staged) / drop | keep capped |
