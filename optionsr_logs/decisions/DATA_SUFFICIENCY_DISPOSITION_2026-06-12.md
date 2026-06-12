# Data-sufficiency dispositions — coverage-aware FAIL routing + sanctioned moratorium lifts (2026-06-12)

**Date:** 2026-06-12
**Type:** DISPOSITION POLICY — operator decision, ratified by merge of PR-DATA-TRUST-048.
**Advances nothing, mutates no gate constant, no charter, no registry slot, no LOCK file; N unchanged.**
**Authority:** operator decision 2026-06-12 — "it's too early to bury some because I don't
have enough clean data" — recorded in `optionsr_logs/handoffs/PR-DATA-TRUST-048_Lead_prompt.md`.
**Spirit cited:** LOCK-027's no-FAIL-without-power rule (an UNDERPOWERED cell is reported,
never buried — the instrument may not render FAIL beyond what the data can support) and
LOCK-030 D4's halt-on-anomaly posture (when the evidence substrate is suspect, the system
parks and surfaces rather than commits an irreversible disposition).

---

## The policy (mechanical, never discretionary)

A deterministic gate **FAIL** measured on campaign windows that overlap **known data
gaps** is an artifact of partial coverage, not a falsification of the hypothesis. It is
therefore routed to the **RETEST QUEUE** (`optionsr_logs/research/retest_queue.md`,
stamped `FAIL-PROVISIONAL (data coverage)`, ledger event
`research.fail_provisional_data`) instead of `data/cemetery.parquet`. Binding rules:

1. **The gate stays binding and untouched.** `lib/afml/gates.py`, its constants, and the
   four-metric ship rule are not modified. The coverage predicate
   (`src/optionsr/agents/research/data_coverage.py`) changes only WHERE a FAIL routes —
   never whether it fails, and no verdict is ever overturned by opinion.
2. **The predicate is deterministic**, composed from (a) the 039 lake tripwire attrs
   (`*_coverage_end`) surfaced through the campaign runner and (b) the versioned
   known-gap registry `config/data_coverage.yaml` (maintained by harvest PRs).
3. **Fail-safe = bury.** Coverage status UNKNOWN (dataset in neither source) is treated
   as covered, preserving pre-048 burial behaviour exactly (regression-pinned).
4. **Provisional is not free-to-re-propose.** Retest-queue edges are folded into the
   Hypothesis agent's skip set (the cemetery-skip mechanism) until their recorded gaps
   close in the registry; then they re-arm automatically on the next cycle and the FULL
   campaign re-runs on completed data. The re-arm/lift direction fails CLOSED: a
   condition dataset the registry has never described (e.g. an edge parked solely on a
   runtime-tripwire gap, or a missing/malformed registry) is NOT covered — nothing
   re-arms by silence; the registry entry is the re-arm instrument.
5. **The loop may NEVER lift a moratorium.** Lifts exist only in the operator-merged
   `data/cemetery_lifts.yaml` (this record is the ratifying instrument for its first
   entry). A lift takes effect only when (a) the entry exists, (b) its retest condition
   evaluates covered against the current registry, (c) the signal has a retest-queue
   entry — through the queue, never straight to runnable — and (d) the burial predates
   the entry's `burials_on_or_before` bound, so a future burial on completed data
   stands. The loop has no write path to the lifts file or the registry (hermetically
   asserted).
6. **Append-only discipline holds.** No existing cemetery row is edited. This PR appends
   one row: the EDGE-01 burial produced by the loop on 2026-06-09, previously only in
   the operator's working tree — committed verbatim (trace_id
   `b8d36478-ff4f-4019-9772-1f92130c80cb`) so the lift below references a durable row.

Day counts below are stated both ways: holiday-naive weekdays (the cemetery moratorium
convention, what the predicate computes) and measured NYSE sessions (the audit's count).

## Review 1 — EDGE-01-ivfcst-revert-short (retroactive coverage check: BLIND)

- **Adjudication under review:** buried 2026-06-09 by the research loop
  (loop cycle `CAMP-1787a8f15e3d40d7`, campaign artifact `CAMPAIGN-CAMP-8c8e3317c8814544.json`;
  n_events 21 discovery / 86 OOS; OOS DSR 0.8307 < 0.95), moratorium to **2027-05-27**.
- **Windows:** discovery 2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30,
  universe SPY/QQQ/IWM/DIA, trigger `monies_forecast.iv_fcst_ratio > 1.15`.
- **Documented gaps vs windows:** the summaries implied leg ends **2025-04-30** for all
  four tickers (FABLE5_FULL_AUDIT_2026-06-09.md S3-V5; PR-Q.4.1 backfill ran
  2015-01..2025-04), while the forecast leg is cached through **2025-06-30** — so the
  derived `iv_fcst_ratio` is entirely NaN for 2025-05-01..2025-06-30 and `NaN > 1.15`
  can never fire. The 039 tripwire (`orats_lake.iv_fcst_ratio.coverage_truncated`) is
  the runtime proof of exactly this mechanism.
- **Blind trading days (predicate output, this PR):** discovery **0**; OOS **43
  weekdays** = **41 NYSE sessions** of a ~252-session declared OOS window — the final
  ~2 months. Last observed OOS trigger: 2025-04-04 (audit S4-V12).
- **Disposition:** BLIND → the FAIL is reclassified **FAIL-PROVISIONAL (data
  coverage)**. The burial is sanctioned for lift via `data/cemetery_lifts.yaml`
  (condition: `monies_forecast` + `summaries` fully covered over 2024-07-01..2025-06-30
  for SPY/QQQ/IWM/DIA → re-run the full campaign on completed data) and queued in
  `optionsr_logs/research/retest_queue.md`. The measured numbers stand as recorded.

## Review 2 — EDGE-13-squeeze-ultra-system / Squeeze-Ultra (#156 FAIL: shares the blind tail)

- **Adjudication under review:** PR #156 grid campaign
  (`CAMPAIGN-CAMP-538f35fab7cb44d6.json`, pilot universe SPY/QQQ/IWM/DIA, pre-registered
  grid 50/55/60/65/70): **no BH survivor**; best-sampled cell thr=50 with 127 discovery
  / 93 OOS events; Board-reproduced FAIL (tester: AUC 0.5267, DSR 0.6117, OOS DSR
  0.8461). **Not yet loop-buried** — no cemetery row exists for it.
- **Windows:** identical to EDGE-01 (discovery 2023-01-01..2024-06-30, OOS
  2024-07-01..2025-06-30) — the declared OOS window therefore carries the SAME blind
  tail: the ORATS lake is incomplete 2025-05-01..2025-06-30 (**43 weekdays / 41 NYSE
  sessions**; `summaries` absent, the harvest pause boundary), so the campaign's options
  legs could not see the final ~2 months it claims to cover.
- **Disposition:** the #156 statistical finding **STANDS as reported** — this review
  changes its DISPOSITION, not its numbers. The edge is queued in the retest queue with
  the same condition as EDGE-01; **any loop burial of this edge before the condition is
  met is superseded by the retest routing** (had 048 not landed first, the next loop
  cycle would have buried it on blind-tailed windows — RESTRUCTURE_PLAN_2026-06-09).
  No lift entry is needed unless a burial row appears; if one does, the operator adds
  the lift via a decision record amendment.
- **Mechanism note (honest scope):** the predicate resolves `system:*` trigger datasets
  UNKNOWN (no registry entry, no lake tripwire attr), so EDGE-13's protection is this
  record's **seeded queue entry**, not a predicate output — the queue skip is the
  mechanical instrument here. A future registry entry describing the system's ORATS
  pricing legs would make the routing predicate-driven for system edges too.

## Re-arm path (the ORATS-resume checklist, amended in this PR)

Top-up harvest (`monies_forecast` + `summaries` through present) → the harvest PR flips
the two registry gaps to `status: closed` → both retest conditions evaluate met → the
queued edges leave the skip set and the loop re-runs both FULL campaigns on completed
data on its next cycles → the gate disposes fresh (a repeat FAIL on covered data buries
permanently; the lift's `burials_on_or_before: 2026-06-09` bound — the exact burial
date it sanctions — guarantees the new burial stands).

## Enforcement (hermetic, in this PR)

`tests/agents/research/test_data_coverage.py` (predicate truth table incl.
unknown→covered), `test_loop_coverage_routing.py` (FAIL routes both ways; covered-FAIL
burial regression-pinned), `test_retest_queue.py` (append/parse/pending + re-arm),
`test_cemetery_lifts.py` (lift requires the file entry + queue entry + date bound;
loop has no write path to the lifts file).
