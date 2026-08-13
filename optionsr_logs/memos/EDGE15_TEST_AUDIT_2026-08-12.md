# EDGE-15 TEST AUDIT — how the weekly_wires campaign was tested (2026-08-12)

**Operator directive (verbatim):** "can you audit how edge 15 weekly wires was
tested just now? to make sure we are on the right path"

**Method:** four independent adversarial audit agents (workflow
`wf_ca7cde61-b1d`, ~445k tokens, 207 executed tool probes), each with one
lens — prereg/ruling fidelity, population honesty, encoding/look-ahead, gate
arithmetic — read-only against the committed records of
`CAMP-87174b86b8ec48f2`. Every finding carries executed evidence or a
file:line citation. Raw agent returns preserved verbatim beside this memo
(`EDGE15_TEST_AUDIT_2026-08-12_raw_findings.jsonl`). This memo synthesizes;
severities are the auditors'. The DDS coverage claim was additionally
re-verified by an independent session S3 probe before registration.

## Bottom line

**The FAIL verdict survives the audit.** Every material finding was checked
against the verdict's direction and none rescues it: the priced slice is the
MOST liquid/tradable subset and still lost decisively (all 5 cells negative,
IS and OOS sign-coherent); the reproducible gate legs (Sharpe/DSR) fail on
their own; the conservative-direction defects (cost double-count, censoring)
only overstate losses the verdict did not need. What ran also matched what
was ruled: executed spot-checks confirmed the priced verticals used the
add.46 deck template (short D50 / long D30 @ 21 DTE [15,30]), the ruled
windows bound exactly (embargo = 65d, equality passes), the grid thresholds
trace to the hash-pinned etching (sha256 == lock_manifest pin), and the
universe resolved as-of discovery end per the amendment.

**But the audit surfaced one structural discovery that outranks tonight's
verdicts, plus a set of record-honesty gaps.**

## THE HEADLINE (operator decision input — D4.5 territory, session resolves nothing)

**ADVANCE is structurally unreachable under the ruled windows.** The delta-1
power bar reduces algebraically to a pure OOS-SPAN requirement: minBTL =
1.42228 years × events/year at n_study=5, SR*=1.0 — the event count cancels,
so delta-1 is powered iff the OOS window spans ≥ 1.4223 years. The ruled OOS
(2024-07-01..2025-06-30) spans 0.997 years, so EVERY 5-cell campaign on
these windows returns delta-1 UNDERPOWERED regardless of sample size, and
since ADVANCE requires delta-1 SURVIVE, **no system campaign can ever
advance under the current window + n_study combination.** Tonight's FAILs
are unaffected (stage-B failed at full power and vetoes independently), but
before any campaign whose PASS the fund would want to act on, the operator
must resolve one of: a longer OOS ruling (≥ ~1.43y), a different n_study,
or the D4.5 gate redesign this exactly feeds (the 1-year confirmatory
window is already on the under-review register).

## Material findings (all four lenses)

1. **Population understatement in the operator-facing layers.** The gate
   cell priced 21,889 of 62,734 discovery triggers (34.9%) and 9,756 of
   32,796 OOS (29.7%); skips are SYSTEMATIC (R5 per-leg liquidity gate
   33.7%/41.6%, no-eligible-expiry calendar censoring ~25% — monthly-only
   tickers price only when a monthly sits 15–30 DTE out — missing chains
   ~4–5%), stable across all cells. The artifact records every count
   honestly; the memos and PROGRESS add.9 did NOT state them. OOS is more
   liquidity-censored than discovery, so IS/OOS coherence compares two
   differently-censored populations. Every verdict statistic describes the
   liquidity-surviving ~35%/30% slice — the most tradable slice, which is
   why the verdict stands, but the record must say so. (Add.11 corrects the
   journal; memo-layer population lines are build item B1.)
2. **Entry spread cost is double-counted** (fills cross the full spread at
   bid/ask AND CostModel adds half-spread per leg again — ~$10/event
   overcharge, uniform across wired sims). Conservative direction; FAIL
   survives at zero cost (median +$8.27 vs mean −$63.93 is tail-driven).
   Matters for future marginal systems. Build B4 (output-identity bar).
3. **AUC/path-IC are not recomputable from the artifact** — the per-event
   edges/score series was never persisted despite the P-1 comment claiming
   it. Two of four ship-rule legs rest on in-memory data. Verdict doesn't
   hinge on them tonight. Build B3.
4. **BH selection statistic is near-vacuous for credit structures** —
   hit-rate vs fixed 0.5 (short premium wins >50% by construction; all 5
   cells "survive" trivially, p ≤ 9.3e-13); the LOCK-027 drift-aware null
   is admitted-unwired in the docstring. Selection degenerated to the
   pre-declared largest-threshold rule (harmless tonight). Build B5.
5. **Curated-seed preregs omit the priced structure params and windows**
   (spec_to_params round-trips deltas/DTE only for generated=True; windows
   source env-vs-derived is dropped everywhere). The anti-HARKing
   instrument couldn't detect a delta/DTE/window drift — the exact class of
   the historical 53417b6/C2d incident. Values verified correct tonight via
   seed+artifact+sim spot-check. Build B2.
6. **Universe chain-membership look-ahead + P1.4 survivorship geometry, and
   the code-promised memo disclosure is absent.** Chain-bearing candidacy
   sums the FULL 2007→2026 manifest with no as-of filter (proof: IBIT is in
   the as-of-2024-04-27 universe though its chains begin 2024-11); the
   frozen set applies backward to 2022 and forward through OOS. Declared
   P1.4 debt, but universe.py promises a memo disclosure that neither memo
   renders. Build B1/B2 adjunct.
7. **DDS pricing-substrate cliff, previously unregistered.** DDS strikes
   end 2023-05 in the lake (manifest: 2007-01..2023-05, 197 months;
   INDEPENDENTLY re-verified by session S3 listing) while DDS remains
   optionable; 118 EDGE-15 trigger days died as missing_chain including the
   ENTIRE OOS window. Campaign coverage attestation reads the TRIGGER
   dataset only, so nothing blocked — correct mechanically, silent
   substantively. **REGISTERED tonight** as `orats-strikes-dds-post-2023-05`
   in config/data_coverage.yaml. Closes on operator re-mirror or exclusion
   ruling.
8. **IBIT ticker-identity reuse in the bars lake** — "IBIT" carries ghost
   daily bars from 2022-09 (a different security; the real iShares trust
   listed 2024-01) with 2–4 transactions/day. weekly_wires generated
   pre-listing triggers on ghost data; all died unpriced (no chains), so
   PnL is uncontaminated, but trigger counts are inflated and the bars-lake
   "survivorship-clean" claim is dented. Data-quality item for the
   operator/mirror side (B7).
9. **Per-ticker PnL concentration is unanswerable from the record** (no
   per-event ticker labels; memo discloses this honestly). Tail
   concentration is extreme: worst 1% of events = 40.6% of total loss
   (skew −3.09, kurtosis 68). Whether the FAIL is broad or name-driven
   cannot be audited — a real weakness for interpreting the deferred
   retest. Build B3 adjunct (persist ticker labels).

## Minor (hygiene) findings

Stale sim/runner comments still citing the falsified 0.30/0.15 @ 7–14 DTE
template · pre_gate memo template asserts "the campaign was blocked" for a
normal pre-gate snapshot · memo gate table labels the HAC daily-annualized
Sharpe with the pre-D1 "√(events/yr)" label its own fine print contradicts ·
artifact correlation id (CAMP-01fbe2…) is not cross-referenced by any other
record · costs.yaml iv_rank_adjustments are dead config (high-vol regime
widening unpriced — includes the 2022 tail) · holiday-naive t+1 drops
pre-holiday signals as missing_chain · per_trial exit_times all null ·
the $0 dispatch still fires one doomed Anthropic POST (400, no spend) ·
prereg push_failed transiently at dispatch (local commit held; since
pushed).

## Build queue proposed from this audit (operator prioritizes; ceremony per standing pattern)

- **B1** memo/report population lines: priced/skipped counts + rates per
  phase, per cell, with the censoring taxonomy; render the promised
  universe-debt disclosure.
- **B2** prereg completeness: round-trip deltas/DTE/windows (+ windows
  source env-vs-derived) for curated seeds; extend the B2-shape
  reconciliation to them.
- **B3** persist per-event edges/scores + ticker labels in the artifact
  (AUC/path-IC reproducibility; concentration auditability).
- **B4** cost model application fix (remove half-spread double-count at
  bid/ask fills) — gate-scored surface: output-identity review bar,
  before/after measured, operator visibility.
- **B5** wire the LOCK-027 drift-aware null into the grid `_binom_p`.
- **B6** hygiene batch: stale comments, pre_gate wording, memo Sharpe
  label, artifact cid cross-ref, $0 short-circuit.
- **B7** [OPERATOR/mirror-side] IBIT ghost-bars identity split; DDS
  re-mirror decision.

## What this says about "the right path"

The machinery held where it matters most: the ruled parameters were what
actually priced, the windows bound exactly as ruled, the verdict arithmetic
reproduces, the record self-committed its prereg and trial before any
outcome was known, and the FAIL routed under the hours-old pre-commitment
with zero cemetery writes. The audit's material findings are all of one
family — layers of the record describing a narrower population than they
measured, and instruments (prereg, artifact) persisting less than they
should — which is precisely the failure family this project's history
punishes, caught here by audit before it cost a retraction. The structural
delta-1 discovery means the gate as currently parameterized can refuse but
never accept; that is now an explicit operator decision rather than a
silent property.
