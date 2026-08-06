# Lens 3 — The method vs its empirical yield: the complete track record

**Date:** 2026-08-06
**Status:** ADVISORY. Binds nothing. Per LOCK-052 D4.5 nothing here resolves the
ship rule, the confirmatory window, the multiplicity mode, or the gate's
question — findings INFORM the operator's determination only. Per LOCK-040
§D6.1 no threshold or parameter value is proposed; every number below is a
measurement of the record with its population stated. WHAT_OPTIONSRR_IS §4/§4a
are treated as settled and are cited, not re-litigated.
**Method:** counters, cemetery, ledgers, and memos read directly; every
absence claim four-probed; builds on BACKTEST_WFV_AUDIT_2026-08-04.md,
RETEST_DISPATCH_PACKET_2026-08-06.md, ECON_SCREEN_DIGEST_2026-07-31.md, and the
LOCK-027 gate lineage rather than re-deriving them.

---

## 1. The full trial census

**Counters (authoritative):**
- Global trial counter **n = 23 campaigns** (`optionsr_logs/trial_manifest.json:2`,
  last increment 2026-08-06T19:40:38Z — the retest).
- Generated-family raw counter **8 campaigns / 31 configurations**
  (`optionsr_logs/generated_trial_manifest.json:76-77`). **27 configurations /
  7 campaigns vacated** by LOCK-052 D3.2 (data-readiness; aggregation-time
  subtraction, counter untouched); the 2026-08-06 retest added 4, so the
  effective family count at the retest gate was **n_study = 4**
  (`CAMP-ef3488dad3a54804_gate_fail.md:43`; RETEST_DISPATCH_PACKET §1).
- Cemetery: **19 rows, all 19 are FAILs** (`data/cemetery.parquet`; reasons
  verified row-by-row: 4 × 0DTE Stage-B FAIL, 2 × MomCont OOS FAIL, 10 ×
  near-miss OOS FAIL, EDGE-01 gate FAIL, GEN-ivstress-pcs-01 gate FAIL ×2).

**The GEN-ivstress lineage (complete):** admitted 2026-07-17 → gate FAIL same
day → re-dispositioned FAIL-PROVISIONAL (data coverage) by LOCK-052 D2 →
retest re-armed 2026-08-06 when gap `orats-iv-surface-v2-underived` closed →
operator-dispatched at $0 LLM the same day (`scripts/research/run_retest_campaign.py`,
PROGRESS addendum 35) → **FINAL FAIL** (CAMP-ef3488dad3a54804: all four grid
thresholds 0; discovery events 1,227→1,584 on completed data, verdict
unchanged; IS/OOS sign disagreement, `_gate_fail.md:94-102`). The LOCK-052 D2
suspicion is resolved for this edge: complete data, same answer.

**Edge-level census:**

| line | conceived/admitted | campaigned (charged) | gate-survived |
|---|---|---|---|
| Seed backlog EDGE-01..15 | 15 | 2 (EDGE-01 FAIL → FAIL-PROVISIONAL, parked; EDGE-13 squeeze_ultra grid FAIL #156 → FAIL-PROVISIONAL, parked — `retest_queue.md:11,41`) | 0 |
| — of which never campaignable | 7 (EDGE-05/06/07/08/11/12 blocked-on-data: no UW GEX/flow or event-calendar history; EDGE-03 blocked-on-engine) | — | — |
| — runnable, never campaigned | 6 (EDGE-02/04/09/10 seeds + **EDGE-14 raf_full + EDGE-15 weekly_wires**, "runnable" since 2026-06-10/12, `EDGE_BACKLOG.md:104-165`) | 0 | — |
| Generated (autonomous) | 12 admitted (June ivfcst-realized-undershoot + 11 in `EDGE_BACKLOG.md` generated section) | 7 edges / 8 campaigns; 5 edges admitted 07-10..07-22 never charged (07-22 cycles show `{blocked}` outcomes; KILL landed 07-22) | 0 |
| 0DTE study line | 840 Stage-A cells + near-miss set + MomCont cells | Stage-A → 2 passers → Stage-B 4 cells → **0 advancers**; MomCont OOS 2 cells → FAIL (discovery 2.11 → OOS −0.64); near-miss re-adjudication → 10 FAILs (`MASTER_LOG.md:970,973`) | 0 |
| Sleeve-A era (trend meta-label) | 3 pre-registered reads | H1/H2 FAIL post-cost; underlying diagnostic "right signal, wrong instrument" (U0 ≈0.98); beta-alpha verdict **BETA** → family CLOSED 2026-06-03 (`MASTER_LOG.md:962-964`) | 0 |
| Aug-6 army proposals | 74 memo_submit attempts | 0 admitted (all fenced/inexpressible; RETEST packet §3) | — |

**Gate-survived across the fund's entire history: ZERO — verified precisely.**
(i) all 19 cemetery rows are FAILs; (ii) no `advance` outcome and no `PROMOTED`
disposition exists in any `CYCLES_LEDGER.md` row (grep clean); (iii) no
NEEDS-REVIEW / board_blocked artifact exists anywhere under optionsr_logs
(a parked ADVANCE would have left one — four-probed); (iv)
`config/runtime/strategy_allowlist.yaml` reads `paper: []`, `live: []`, and the
single canary entry is "plumbing evidence only per am-002 D4", not a gate
product; (v) `optionsr_logs/promotions/` contains only claude-model config
promotions, `regime_v0_1_0` (a regime model), and the canary add; (vi) the D45
packet states it directly: the gate "pass[ed] nothing real"
(`D45_DETERMINATION_PACKET_2026-07-30.md:23`). Promoted strategies: 0.
Orders ever placed, paper or live: 0 (shadow `routed:false`).

---

## 2. Interpreting the zero — three live hypotheses

**(a) The market offers little edge in the searched space (method WORKING).**
The honest binomial: at the post-repair noise-pass ~6.5% (population: 400
synthetic SR=0 draws through the real verdict, `D45:130`), 31 independent
noise trials give E[survivors] = 2.0 and **P(0 survivors) = 0.935³¹ ≈ 0.124**
— mildly surprising, not damning. But three corrections make the zero
*unremarkable*: (i) the 31 are grid cells within 8 campaigns of the same
edges (3-4 correlated thresholds each); at the campaign level P(0 | 8, 0.065)
≈ **0.58**; (ii) several campaigns terminated UNDERPOWERED or blocked and
never received a confirmatory read (cycle outcomes, `CYCLES_LEDGER.md:7-10,205`);
(iii) the 6.5% calibration postdates nearly every read — only the 2026-08-06
retest ran on the repaired instrument. Genuine (a)-type evidence exists but is
thin: the one clean calibrated read (the retest) is an honest rejection on
completed data, and the MomCont OOS refutation and beta-alpha BETA verdict are
textbook correct rejections. Settled context (§4, not re-litigated): a
significance bar of this kind is one the literature itself fails (Heston et
al. 2023 — 15 years of SPX VRP not significant), so zero survivors is also
what a *correct* bar plus a *true but small* edge would produce at this data
budget.

**(b) The search space is wrong (tiny / correlated / partly unreachable).**
Strongest-weighted hypothesis on the record. All 12 generated edges are
single-column ≥-threshold triggers on ~6 lake columns (IV percentile ×3
variants, skew, term slope, hv ×3 windows, share volume), 11 of 12 in one
family (`vol_pricing`); the dealer-flow third of the design space (6 of 15
seed edges) was never searchable (no UW history in the lake). The moratorium
fence now permanently occupies "essentially the whole reachable feature
surface," below-threshold ops (`<`, `<=`) are inexpressible in the submit
schema (5 of 9 quants hit it), and the fence is invisible at proposal time —
the Aug-6 armies spent $45.25 on 74 proposals and admitted zero (RETEST packet
§3). Meanwhile the one axis the econ screen proved decisive — measured quoted
width (friction 7-10% of gross in Q1 vs 39-107% in Q5, `ECON_SCREEN_DIGEST
§2`) — was never a conditioning variable in any campaign. And twice the fund
found real underlying signal destroyed by the chosen option expression (0DTE
KDE 0.733 hit-rate; Sleeve-A U0 ≈0.98 pre-adjudication) — the searched
expressions sat exactly in the friction band the screen later measured.

**(c) The bar is miscalibrated for discovery (D4.5's own suspicion).**
Documented, partially repaired, still open. Pre-amendment the instrument was
simultaneously noise-permeable and edge-hostile: the confirmatory leg passed
pure noise **41.5%** of the time (`D45:23`) while DSR>0.95 at inflated trial
counts demanded ann. Sharpe 3.3-5.8 ("a calibrated rejection machine,"
LOCK-027 §2) and the all-bars path-IC arm alone killed 12 of 13
Bonferroni-significant Stage-A cells (LOCK-027 §1). Power@SR1.5 was 0.42
pre-repair, 0.83 post (`D45:24`). Every trial before 2026-08-06 was read by
the unrepaired or partially repaired instrument, and the operator's own D3
vacation of 27 trials is a ruling that those reads carry no statistical
meaning. Residual instrument gaps stand per the WFV audit (no chronological
walk-forward on survivors, composite gate unmeasured at fund geometry — G1/G7).

**Weighting:** the historical zero is over-determined and cannot yet
discriminate. It is **first** a statement about the instrument and the space
— (b) and (c), roughly co-equal, with (c) narrowing as repairs land — and
only **last** a statement about the market, because exactly one full-power
calibrated read of one edge exists. Under pure (a) the record to date is
~12% likely at the config level and ~58% likely at the campaign level; nothing
about the zero forces (a).

---

## 3. Opportunity-cost ledger — what the ~10 weeks and dollars did NOT buy

- **Metered LLM research spend:** $180.46 (July, pre-excision ledger sum) +
  $45.25 (Aug) ≈ **$226**; June work ran through unmetered operator sessions.
  Of the August $45.25, ~$29.6 re-purchased cycle 1's rejection lessons
  (byte-identical resubmits; RETEST packet §3). Yield of all metered spend:
  12 admitted edges, 0 survivors, 0 admissions in the final three cycles.
- **The six encoded systems** — the operator's own proven-in-discretionary
  strategies (`feature_registry/strategy_charter_v2/`: monster_momo H1;
  raf_full, tenx, weekly_wires H2; squeeze_ultra, true_momentum H3): **1 of 6
  ever campaigned** (squeeze_ultra, parked FAIL-PROVISIONAL on a coverage
  gap). EDGE-14/15 have carried "readiness: runnable" since 2026-06-10/12 and
  were never run. The TOS engine line still "needs preregs at the sitting"
  (PROGRESS addendum 35). The fund's highest-prior hypotheses are its least
  tested.
- **The meta-labeling layer:** built and demonstrated to have genuine ranking
  skill (Sleeve-A AUC 0.656/0.625, win 34%→53% on taken subset,
  `MASTER_LOG.md:962`) — then the family closed and the layer was never wired
  to the D2 system sleeves whose doctrine names it as the confirmation phase
  (WFV audit scorecard: "Meta-labeling for LOCK-034 D2 system sleeves: NO";
  `sleeves/H2/weekly_wires/__init__.py:22-23` defers it).
- **The width-selection finding:** produced by ONE report-only run
  (ECONSCR-20260731T064238Z, $0 LLM, 4,215 s wall) — the fund's only "worth
  building" verdict (roster survives in the Q1 tight-width pocket, fs ≈ 7%)
  and the standing universe-policy candidate. **Fraction of total research
  effort spent on that axis: on the order of one session in ten weeks and $0
  of the ~$226 metered LLM — well under a twentieth.** The axis that decided
  the most consumed the least.

---

## 4. The counterfactual — the cost of ordering, not blame

The machinery to campaign the six systems under the gate existed early: EDGE-13
ran a full pre-registered grid campaign on 2026-06-12, and the 2026-08-06
retest driver proves a complete campaign (prereg-first, deterministic gate,
manifest, cemetery, memos) is an operator dispatch of roughly ten minutes to
an hour at **$0 LLM** once a prereg exists. Six system preregs plus six
dispatches was always within one sitting's reach on the 22-ETF universe —
a universe that sits inside the econ screen's Q1 pocket.

Had the same resources been ordered systems-first, the fund would now know,
per system: (i) a calibrated gate verdict (survive or honest FAIL) for each of
the operator's six proven-in-discretionary strategies — twelve weeks of
forward OOS accruing since; (ii) which structures and DTE bands each system's
gross survives against measured width-conditioned friction; (iii) whether the
already-built meta-label layer adds lift where LOCK-034 D2 doctrine says to
apply it; and (iv) the D5-priority-3 paper-fill slot would be selected from
the highest-prior family instead of standing empty. What the actual ordering
bought instead: 12 low-prior single-column vol variants (zero survivors, 27 of
31 trial charges vacated as premature), a moratorium fence that now occupies
the reachable feature surface against future proposals, and the six systems
still awaiting preregs. LOCK-052 D5 already inverts this ordering going
forward; this section prices what the first ordering cost, it does not
re-adjudicate it.

---

*End of memo. Advisory only; no LOCK, config, counter, or record touched.*
