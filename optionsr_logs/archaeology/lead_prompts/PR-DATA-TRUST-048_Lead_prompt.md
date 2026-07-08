# PR-DATA-TRUST-048 — Coverage-aware dispositions: no burial on blind data

**Branch:** `pr/data-trust-048` off `main` (≥ #156). Open as PR vs `main`. Do not
self-merge. **Devs-Runtime scope** (loop dispositions) + one governance decision record.
**Why (operator decision 2026-06-12):** "it's too early to bury some because I don't have
enough clean data." The evidence is concrete: EDGE-01 was buried (moratorium to
2027-05-27) on a campaign whose OOS window ran to 2025-06-30 — exactly where the 039
tripwire later proved the forecast leg goes blind — and EDGE-13's #156 windows share the
same blind tail. A FAIL measured on partially-covered data is an artifact, not a
falsification. The fix is MECHANICAL (a coverage rule), never discretionary (the gate
stays binding; no verdict is overturned by opinion).

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- The four-metric gate, its constants, and `lib/afml/gates.py` are UNTOUCHED. This PR
  changes only WHERE a FAIL routes, under a deterministic data-coverage predicate.
- The loop may NEVER lift a moratorium. Lifts happen only via an operator-merged decision
  record + the explicit lift mechanism below. Fail-safe: when coverage status is UNKNOWN,
  treat as covered (bury) — the conservative default that preserves current behavior.
- No edit to existing cemetery ROWS (append-only discipline). No LOCK file edits.

## Scope

### 1. Coverage predicate
`src/optionsr/agents/research/data_coverage.py`: `windows_fully_covered(spec_dataset,
universe, discovery_window, oos_window) -> CoverageReport` — composed from (a) the 039
tripwire attrs (`iv_fcst_ratio_coverage_end` etc.) surfaced through the campaign runner,
and (b) a small, versioned `config/data_coverage.yaml` registry of KNOWN gaps (seeded:
forecast leg ends 2025-06-30; the summaries 2025-05..06 gap; maintained by harvest PRs).
Deterministic, documented, unit-tested. The CoverageReport (covered: bool, gaps: list,
blind_trading_days per window) is attached to the campaign artifact and the edge report.

### 2. Disposition routing change (the one behavioral change)
In `run_cycle`'s FAIL branch: if the CoverageReport says the campaign's windows overlap
known gaps → route to **RETEST QUEUE** instead of `write_failed_cells`:
`optionsr_logs/research/retest_queue.md` entry (edge id, cid, verdict, the gaps, the
condition that re-arms it: "coverage_end ≥ oos_end") + ledger event
`research.fail_provisional_data` + the edge report stamped
`FAIL-PROVISIONAL (data coverage)`. The Hypothesis agent must SKIP retest-queue edges
(same mechanism as cemetery skip) until their data condition is met — provisional ≠ free
to re-propose on the same blind data. Covered campaigns bury exactly as today
(regression-pinned). UNDERPOWERED/ADVANCE branches unchanged.

### 3. Sanctioned moratorium-lift mechanism
`optionsr_logs/decisions/` decision record template + implementation:
`data/cemetery_lifts.yaml` (operator-merged file; the loop only READS it) listing
`{signal_id, lifted_by: <decision-record>, reason, retest_condition}`.
`cemetery.dead_signal_ids` excludes lifted ids whose retest condition is met — but a
lifted edge goes to the RETEST QUEUE, never straight to runnable. Hermetic tests: lift
requires the file entry; loop cannot write that file (assert no write path).

### 4. The two reviews (in this PR, as a decision record the operator ratifies by merge)
`optionsr_logs/decisions/DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md`: records the policy
(citing LOCK-027's no-FAIL-without-power spirit and LOCK-030's halt-on-anomaly posture),
AND applies the coverage check retroactively to the two existing adjudications:
- **EDGE-01** (buried 2026-06-09): OOS window vs documented gaps → if blind (it is, per
  the tripwire finding), add its lift entry with retest condition "forecast+summaries
  coverage ≥ 2025-06-30 → re-run full campaign on completed data".
- **EDGE-13 / Squeeze-Ultra** (#156 FAIL, not yet loop-buried): record that any loop
  burial is superseded by the retest routing; queue it with the same condition. The #156
  statistical finding stands as reported — this changes its DISPOSITION, not its numbers.

### 5. Tests + docs
Hermetic: predicate truth table (covered/gapped/unknown→covered); FAIL routing both ways;
retest-queue skip in `next_candidate_edge`; lift mechanics + no-write-path assert;
regression pin on covered-FAIL burial. Update the arming runbook: the retest queue is
part of the ORATS-resume checklist (top-up harvest → conditions met → queued edges re-arm
automatically next cycle). PROGRESS.md section.

## Acceptance criteria
All CI green; the decision record present with both reviews; regression proves
covered-data burials unchanged; PR body shows the EDGE-01/EDGE-13 coverage analysis
verbatim (windows vs gaps, blind trading-day counts).

**Out of scope:** gate math, new data harvests, generative hypothesis mode (049), mining.

**End of PR-DATA-TRUST-048 handoff.**
