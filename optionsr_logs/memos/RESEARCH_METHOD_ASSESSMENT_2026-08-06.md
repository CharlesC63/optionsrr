# Research Method Assessment — was the method correct, as designed, as executed, and as aimed?

**Date:** 2026-08-06
**Status:** ADVISORY SYNTHESIS. Binds nothing. Per LOCK-052 D4.5 every finding
below INFORMS the operator's under-review determination and resolves none of
its items — the four-metric conjunction, the confirmatory window, the
multiplicity aggregation mode, the gate's question, and the roster economics
all remain the operator's to decide, with evidence. Per LOCK-040 §D6.1 no
threshold, window, budget, or parameter value is proposed anywhere below;
every number is a measurement of the record with its population stated.
WHAT_OPTIONSRR_IS §4/§4a (`~/optionsrr_tranche2_bundles/WHAT_OPTIONSRR_IS.md`)
is treated as SETTLED and is cited, not re-litigated.
**Provenance:** synthesis of three parallel lens investigations run 2026-08-06
— Lens 1 (the method vs its own ratified standards) and Lens 2 (the method vs
the external canon of quant research practice), both delivered in-session with
citations re-verified here against the working tree; Lens 3 (the method vs its
empirical yield) persisted at
`optionsr_logs/memos/RESEARCH_YIELD_LENS3_2026-08-06.md`. Builds on, and does
not re-derive: `BACKTEST_WFV_AUDIT_2026-08-04.md`,
`RETEST_DISPATCH_PACKET_2026-08-06.md`, `QUANT_PERFORMANCE_AUDIT_2026-08-06.md`
(exists at write time — see §6), `ECON_SCREEN_DIGEST_2026-07-31.md` +
`optionsr_logs/reports/ECON_SCREEN_2026-07-31/SUMMARY.md`, and the LOCK-027
gate lineage in `src/optionsr/lib/afml/gates.py`.
**Write-time verification:** global trial counter n=23
(`optionsr_logs/trial_manifest.json:2`); generated-family raw 8 campaigns /
31 configurations, last ts 2026-08-06T19:40:44Z
(`optionsr_logs/generated_trial_manifest.json:71-72,76-77`); cemetery 19 rows,
retirement_reason read row-by-row, all 19 FAILs, rows 18-19 =
GEN-ivstress-pcs-01 2026-07-17 and 2026-08-06 (`data/cemetery.parquet`);
`_GRID_OPS = {">", ">="}` (`src/optionsr/agents/research/generated_hypothesis.py:102`);
permanent trigger occupation (`generated_hypothesis.py:591-615`); 12 admitted
generated edges, every one a single-column `>`/`>=` trigger
(`optionsr_logs/research/generated_edges.json`); ship-rule thresholds and the
false "true stop-level fill" description (`gates.py:19-27`) and the stale
"STAGED and UNRATIFIED" string (`gates.py:100`); retest gate-fail record
n_study=4 and IS/OOS sign disagreement
(`optionsr_logs/research/memos/CAMP-ef3488dad3a54804_gate_fail.md:43,94-102`);
commits a22854b, f33f097, 3c1712a, afa69af, ccc381f, a3e2966, 55c2842,
4c484ee, f7de4f0 all exist in git.

---

## 1. THE ANSWER

**AS DESIGNED — correct as a falsification instrument, incorrect as a
discovery engine.** The integrity machinery is real and at or above
professional canon: prereg-first git ordering, monotonic fail-closed trial
counters, append-only cemetery with operator-only lifts, family-level DSR
deflation, single-source gate constants under CI, look-ahead-free indicator
layers by CI. But the discovery half wired to that machinery sits below the
AFML canon the repo itself committed to: single-column, greater-than-only
threshold mining over ~42 heavily correlated vendor columns, half the ratified
hypothesis space inexpressible by schema, the fund's own feature-importance
tooling never imported on the generated line, and a production-grade
four-metric conjunction adjudicating at discovery stage where each false
negative permanently retires a trigger cell. Two pairs of ratified rules
contradict in practice — permanent trigger occupation versus the mandate to
generate, and D3.4's retest re-run doctrine versus a queue that is only a skip
set — and the design's own documents (WHAT_OPTIONSRR_IS §3/§4, the LOCK-052
D4.5 register) already concede the gate's question, window, and conjunction
may be the wrong instrument. The design is a method built never to lie about a
discovery, wrapped around a procedure unlikely to make one.

**AS EXECUTED — yes, with structural gaps that are doctrine-vs-mechanism
failures, not integrity breaches.** Compliance with the ratified text has been
high and improving, and every audited invariant held under the strictest live
stress the method has ever had: the 2026-08-06 GEN-ivstress retest ran
prereg-first (a22854b), incremented the counters exactly as predicted before
the run (raw 27→31, global n=23, effective n_study 27−27+4=4), appended
cemetery row 19 without editing anything, consumed and then date-expired the
sanctioned lift, and returned an honest terminal FAIL at $0 LLM on completed
data. The execution failures are structural: LOCK-052 D3.4 had no implementing
dispatcher for its entire life until an operator-run driver cured it on 08-06;
the dry guard is designed fail-open, converting a deterministic halt cause
into ~$15.7/tick re-mining until vendor credit death; the fence/schema
deadlock made $45.25 of funded generation structurally incapable of admitting
anything (74 attempts, 0 admissions); and the pricing layer silently drops
what the record layer preregisters (stops never priced, target_dte honored by
2 of 7 sims, stale provenance strings). Where execution diverged from text,
the divergence was discovered honestly, documented, and fed back into operator
decision packets — the record itself was never corrupted.

**AS AIMED — no.** The method pointed its funded search at the lowest-prior
axis the fund owns — single-column vol-threshold mining in the most-published
anomaly family, the space the settled brief itself classes near Harvey and
Liu's ~0.1% true-anomaly regime — while the two highest-prior, measured axes
sat unmined: the width-quintile execution-economics pocket the econ screen
proved decisive (the fund's only "worth building" verdict, produced by one $0
run consuming well under a twentieth of total effort), and the six encoded
operator systems plus the LOCK-034 D2 meta-labeling doctrine that constitute
the fund's only human-vouched priors (1 of 6 systems ever campaigned; the
meta-labeler with demonstrated ranking skill never wired to its doctrinal
role). Roughly $226 of metered LLM spend bought 12 low-prior single-column
variants — 27 of 31 trial charges later vacated as read on unready data — and
a moratorium fence that now occupies essentially the whole reachable feature
surface. LOCK-052 D5 has already ratified the inversion of this ordering; the
yield record validates that re-aim empirically.

---

## 2. What is SOUND and proven — and today's retest is the machinery's showcase

**2.1 The showcase.** The 2026-08-06 GEN-ivstress-pcs-01 retest is the single
most complete exercise the falsification machinery has ever had, and it passed
every audited invariant while producing a genuinely informative terminal
answer at $0 LLM and roughly ten to forty minutes of wall clock
(PROGRESS.md SESSION-26 addendum 35; `RETEST_DISPATCH_PACKET_2026-08-06.md`
§1):

- **Prereg-first held** — the retest prereg was committed FIRST (a22854b),
  and the hypothesis was rebuilt VERBATIM from the committed 2026-07-17
  prereg blob (`git show f7de4f0:.../PREREG-CAMP-6b6a0dc05fcd4eca.md`), with
  windows via the sanctioned env-override seam (`windows.py`, R10 inequalities
  pass). The git-order discipline (`loop.py:738-756`) did its job.
- **Counters held** — generated raw counter 27→31 (f33f097), global trial
  n=23 (3c1712a), LOCK-036 monotonic guard untouched; the LOCK-052 D3.1
  vacation subtraction executed at gate-read only, effective n_study =
  27−27+4 = 4 (`CAMP-ef3488dad3a54804_gate_fail.md:43`) — **exactly the value
  the dispatch packet computed before the run** by executing
  `family_count_including` (packet §1 item 3). The machinery's behavior was
  itself successfully preregistered.
- **Cemetery discipline held** — row 19 appended with full metric string, no
  row edited; the lift was consumed read-only from `data/cemetery_lifts.yaml`;
  final-burial date semantics closed the lift exactly as written
  (retirement_date 2026-08-06 > burials_on_or_before 2026-07-17); the
  retest-queue entry retired "by the re-run campaign's own report" per the
  queue's own header (`retest_queue.md:9`), leaving EDGE-01 and EDGE-13
  pending, both legitimately parked on vendor top-ups.
- **Verdict integrity held** — LOCK-052 D2.1 changed DISPOSITION only, never
  the measured verdict; the retest on completed dv3 data (discovery events
  1,227→1,584, +29%) returned the SAME 0/4 gate answer with IS/OOS sign
  disagreement (`_gate_fail.md:94-102`). The July FAIL was not a data-gap
  artifact; the LOCK-052 D2 data-readiness suspicion is resolved for this
  edge; the front-IV-stress put-credit-vertical mechanism is falsified per its
  own prereg terms. **This is the falsification arm working as designed:
  cheap, honest, terminal.**
- **Honest degradation held** — Board degrades to board_blocked on no-key
  (never a fabricated PASS), the literature call degrades to weak_empty_note,
  and the run was $0 with ANTHROPIC_API_KEY unset; the driver's three
  construction failures were pre-record and the statistical machinery was
  entered exactly once (addendum 35).

**2.2 The standing integrity properties, verified under stress:**

- **Prereg-first as a regime, not a habit** — LOCK-027's "every parameter is
  pre-registered here before any future run uses it" was honored on the
  instrument side too: the three gate repairs went through RATIFIED amendments
  (am-001 daily-HAC a3e2966, am-002 window 55c2842, am-003 DSR-HAC 4c484ee)
  with measured before/afters (pure-noise pass 41.5%→6.5%, power@SR1.5
  0.42→0.83; D45 packet).
- **Single-source policing is CI-enforced** —
  `tests/afml/test_ship_rule_single_source.py` pins both gate stacks'
  thresholds and the DSR boundary to canonical `lib/afml` values (WFV audit
  G9 reframing).
- **The trial record is honest** — counters monotonic high-water
  (LOCK-011/035-am-001/036), vacations only via ratified config at
  aggregation time (LOCK-052 D3.1/D3.5), cemetery append-only, re-arm
  fail-closed on unregistered gaps (DATA_SUFFICIENCY_DISPOSITION).
- **The loud-failure doctrine improved measurably over history** — the
  c922467 CREDIT_HALT guard fired loudly with one ledger row per tick
  (packet header), against the baseline of 415 silent credit-crashes in
  WHAT_OPTIONSRR_IS §2.
- **The agents complied with their charters** —
  `QUANT_PERFORMANCE_AUDIT_2026-08-06.md` §1/§3: 9/9 quants surveyed
  inventory first, 9/9 ran both mandatory dedup gates, every complete
  submission carried a four-part mechanism and fit its book's horizon, and
  within-session fence learning was perfect (zero repeats of a rejected
  column). The compliance failures of 08-06 belong to the harness, not the
  agents.

---

## 3. What the evidence challenges — mapped item-by-item onto the LOCK-052 D4.5 register

**These findings INFORM the review; the operator resolves it. Nothing in this
section is a resolution, and no replacement value is proposed.**

**3.1 The four-metric ship rule as a production conjunction.**
*For it:* the retest is the conjunction's best self-defense — on completed
data, +29% discovery events, all four grid thresholds scored 0: a clean, $0,
terminal falsification per the edge's own prereg. *Against it:* the composed
architecture's false-positive and power rates at fund geometry have never been
measured (WFV G7); the headline calibration evidence is amendment prose, not
re-runnable code (G4); DSR deflates by raw cumulative family count with no
effective-N under trial correlation, and the empirical-Var seam is
structurally unreachable (G6, `dsr.py:40`); and the conjunction interacts with
permanent trigger occupation so that each false negative irreversibly retires
a (dataset, column, op) cell from an already-tiny space. The record now shows
0 survivors across every adjudicated trial — consistent BOTH with "no edge in
this hypothesis class" (settled §8, Harvey & Liu) AND with an over-conservative
conjunction; the evidence cannot distinguish these until G4/G7-class
measurement exists. The D4.5 candidate (ranking function for a fixed-slot
tournament + deterministic survivability hard bar) is canon-aligned at
discovery stage; one mechanism caution as input: a tournament raises selection
intensity into paper, which canon controls at the portfolio level, so the
LOCK-035 family machinery would need re-aiming from per-trial deflation toward
slot-level multiplicity control — mechanism only, mode and values the
operator's.

**3.2 The 1-year confirmatory window.** Partially superseded in config
(am-002 flipped oos_span_days to 1095, ratified 55c2842) yet the header still
reads "PROPOSED" (G11) and the item stays under review. The retest — correctly,
per retest fidelity — replayed the RECORDED 1y OOS windows from the lift, and
the read illustrates the settled §4 asymmetry exactly: discovery events grew
1,227→1,584 while OOS n fell 92→85. The confirmatory leg remains the thin leg
(t≈1.00 vs t≈2.93 per settled §4), and any window choice is now entangled with
G1: no sub-window or chronological stability read exists anywhere on the
campaign line — the only harness that ever caught a sign-flip (Outcome-D,
"Every Sharpe number flipped sign") is archaeologized.

**3.3 The multiplicity aggregation mode.** The vacation/aggregation machinery
had its first live end-to-end exercise on 08-06 and was exact (27−27+4=4,
predicted then observed). But the burn evidence shows the OPERATIVE
multiplicity control in this fund is not the DSR deflation — it is the
permanent fence, which controls trials by preventing research entirely:
$45.25, 74 submissions, 0 admissions, "essentially the whole reachable feature
surface" occupied (packet §3), and a production recomputation finding roughly
4 plausible free signal columns of 42 (quant audit §4, 5-ticker-probe caveat
stated there). A mode review that ignores fence semantics reviews the wrong
control. G6's effective-N diagnostics are the measurement input this item
lacks.

**3.4 The gate's question itself (survivability candidate).** The fence
deadlock and the $45.25 burn are settled-§3-error-5 in miniature:
truth-certifying machinery consumed spend while bounding nothing, and the only
effective controls were an operational marker (CREDIT_HALT) plus vendor credit
death — not any fund control. Meanwhile the survivability-shaped staging
already exists in embryo and is the fund's only genuinely forward-looking
evidence stream: the canary-spy-vertical-01 shadow line (6/10 clean days,
routed:false, risk limits SET — PROGRESS addendum 36). One structural
observation as input: permanent trigger occupation is itself a consequence of
the "is it real?" framing — one measured answer per trigger, forever. Under a
survivability framing, occupation-permanence would need its own
re-justification.

**3.5 The roster's per-structure economics.** The econ screen
(ECONSCR-20260731T064238Z; population: 709,199 priced events, 12,252
mirror-enumerated tickers × 80 UNCONDITIONAL monthly entries × 7 structures,
frozen sim defaults, discovery window only, entry-only friction) measured all
7 structures with negative mean gross P&L unconditionally (−$22.04 to −$82.99)
and the width gradient as THE decisive axis: tightest-quintile friction share
.07–.10 versus .39–1.07 in the wide tail, with debit-vertical Q5 friction
EXCEEDING mean gross magnitude (DIGEST §1–2). This describes unconditional
entries, not triggered strategies — it falsifies no edge; it quantifies the
friction bar any trigger must clear, and it says universe selection is
load-bearing economics. Caveat for the review: the screen's cross-structure
ranking inherits a fill-realism bias until the per-leg liquidity gate covers
more than 1 of 7 sims (WFV G3, Tranche A).

---

## 4. The zero-survivors record, interpreted honestly

**4.1 Census (write-time verified; full census in
`RESEARCH_YIELD_LENS3_2026-08-06.md` §1).** Conceived/admitted at edge level:
15 seed + 12 generated = 27, plus 840 0DTE Stage-A cells, the MomCont and
near-miss sets, and 3 Sleeve-A reads; conceived-but-rejected is unknowable
from disk (the rejection ledger holds 1 row while the 08-06 armies alone made
74 rejected attempts — an undercount caveat on any funnel ratio). Campaigns
charged: 23 global; generated 8 campaigns / 31 configurations raw, of which
27 configurations / 7 campaigns vacated (LOCK-052 D3.2). **Gate-survived:
ZERO across the fund's entire history** — verified five independent ways
(all 19 cemetery rows FAIL; no advance/PROMOTED ledger row; no
NEEDS-REVIEW/board_blocked artifact anywhere, four-probed; allowlist
`paper: [] live: []` with the canary entry marked plumbing-evidence-only;
promotions dir holds no research-derived strategy). Promoted: 0. Orders ever
placed, paper or live: 0.

**4.2 The noise-calibration binomial (populations stated).** At the
post-repair pure-noise pass rate of ~6.5% (population: 400 synthetic SR=0
draws through the real delta-1 SURVIVE verdict; D45 packet), 31 independent
noise configurations give E[survivors] ≈ 2.0 and **P(0 survivors) = 0.935³¹ ≈
0.124** — mildly surprising, not damning. Three corrections make the zero
statistically unremarkable: (i) the 31 are correlated grid cells within 8
campaigns of the same edges — at the campaign level **P(0 | 8) = 0.935⁸ ≈
0.58**; (ii) several campaigns terminated UNDERPOWERED or blocked and never
reached a confirmatory read; (iii) the 6.5% calibration postdates nearly every
read — only the 08-06 retest ran on the repaired instrument, and the operator
vacated 27 of 31 charges as read on unready data. The PRE-repair instrument
was miscalibrated in both directions at once: a confirmatory leg that passed
pure noise 41.5% of the time (D45) conjoined with a DSR leg demanding
annualized Sharpe 3.3–5.8 at inflated trial counts ("a calibrated rejection
machine," LOCK-027 §2) — a zero under that instrument is dominated by the
hostile leg and carries little information about the market. The composed
architecture's exact FPR remains unmeasured (G7), so every binomial here is a
bound, not an exact rate.

**4.3 The three-hypothesis weighting.** (a) *No edge in the searched space*
(method working): supported by exactly one full-power calibrated read — the
08-06 FINAL FAIL, an honest rejection on completed data — plus the textbook
correct rejections (MomCont OOS sign flip, Sleeve-A BETA verdict, 0DTE
Stage-B economics kills), and by the settled §4 context that this class of
bar is one the literature itself fails (Heston et al. 2023). (b) *The search
space is wrong*: the strongest-weighted hypothesis — 11 of 12 generated edges
are single-column ≥-threshold vol-family variants; the dealer-flow third of
the seed space was never searchable; below-threshold ops are inexpressible;
the fence occupies the reachable surface invisibly; the width variable the
screen proved decisive was never a conditioning variable in any campaign; and
twice the fund found real underlying signal destroyed by the chosen option
expression (0DTE KDE hit-rate 0.733; Sleeve-A U0 ≈ 0.98). (c) *The bar is
miscalibrated for discovery*: documented, partially repaired, still open —
41.5% noise-permeable confirmatory leg concurrent with a Sharpe-3.3–5.8 DSR
demand pre-repair; power 0.42→0.83 across the amendments; the operator's own
D3 vacation is a ruling that 27 reads carried no statistical meaning; G1/G6/G7
residuals stand. **Weighting: (b) ≈ (c) > (a).** The historical zero is first
a statement about the instrument and the searched space, and only last about
the market. Discriminating evidence requires calibrated reads of higher-prior
hypotheses — which is exactly what §5 orders. EDGE-01 and EDGE-13 remain
open FAIL-PROVISIONAL lineages whose eventual verdicts could shift this
weighting.

---

## 5. RECOMMENDED REDIRECTION — mechanisms only; every value OPERATOR-SETS; sequenced under the standing D5 ladder

The LOCK-052 D5 ladder is not reordered here: (1) economics screen, (2) condor
cost model — the cost-path fix itself landed (ccc381f, verified by the WFV
audit §1) with G3 liquidity-gating the remaining condor-line caveat, (3) one
strategy end-to-end to a paper fill, (4) portfolio layer, (5) feedback. **The
fill remains rung 3 and is an operational test of the plumbing, not a
scientific claim.** Within the research track that serves rungs 1–3, the yield
evidence — not preference — orders the next research dollar/hour as follows.
The ordering criterion is measured information per dollar: the fund's two
highest-yield acts to date were $0 deterministic dispatches (the econ screen:
one 4,215 s run producing the only "worth building" verdict; the retest: ~8–40
min producing a clean terminal answer), while funded generation produced
measurably zero admissions per dollar under the current harness.

**R1 — The TOS engine line: preregs for the six encoded systems, then $0
campaign dispatches.** Grounding: these are the fund's only human-vouched
priors (settled §4a — the upstream filter pod shops rely on), and 1 of 6 has
ever been campaigned; EDGE-14/15 have carried "runnable" since June; the
retest driver (`scripts/research/run_retest_campaign.py`, afa69af) proves a
full-invariant campaign is an operator dispatch of roughly ten minutes to an
hour at $0 LLM once a prereg exists; SESSION-24 handoff item 5 already names
this line. Mechanism: one prereg per system under the existing LOCK-027 rails
(grids/DTE bands from the etched v2 charters, values operator-ratified),
operator-dispatched via the driver pattern; each verdict — survive or honest
FAIL — is the discriminating evidence §4.3 says the record lacks, and the
first survivor-or-parked-ADVANCE becomes the natural candidate source for the
D5-rung-3 fill slot.

**R2 — Width-axis integration (inside D5 rung 1).** Grounding: the width
gradient is the only axis the fund has MEASURED as deciding viability, and it
is currently invisible to the generation schema, to universe policy, and to
6 of 7 sims' fill realism. Mechanism: land the G3 liquidity-gate hoist
(values carried verbatim, relocation to config a separate operator act) before
trusting any cross-structure ranking; expose measured width/liquidity as
research-surface columns; adopt-or-reject the Q1-pocket universe candidate
(DIGEST §4.3) as the campaign universe for R1 — an operator policy decision,
not a number this memo sets.

**R3 — Meta-labeling wired to the D2 system sleeves (the unbuilt half of
LOCK-034 D2).** Grounding: the doctrine's division of labor (system primaries
trigger; sub-parts confirm) has never been exercised end-to-end; the one
trained meta-labeler showed genuine ranking skill (Sleeve-A AUC 0.656, win
34%→53% on the taken subset) and was never wired to its doctrinal role.
Mechanism: build the sleeve meta-labeler as report-only lift measurement on
R1's campaigns; G5 (t1-aware purging, CSCV embargo) is the stated prerequisite
so it is not evaluated on leaked folds; bindingness is the operator's.

**R4 — Instrument measurement feeding D4.5 (report-only).** Grounding: §3.1
and §4.2 show the central open question — conjunction too strict, space too
poor, or truly no edge — is undecidable with today's instrumentation.
Mechanism: check in the noise-calibration generator as permanent code with
golden-row pins (G4); measure the composed selection+gate conjunction's FPR
and power at measured fund geometry (G7); report effective-N / empirical
Var[SR] diagnostics beside the raw-N DSR (G6); run the chronological
fold-replay satellite on any survivor (G1). None of this changes a verdict
input; all of it is the evidence the D4.5 determination currently lacks.

**R5 — Generated mining LAST, and only under a fixed harness.** Grounding:
under the current harness the discovery arm's expected information per funded
dollar is approximately zero (74/0 at $45.25, ~$29.6 of it re-purchasing
cycle-1's fence map), and the QUANT_PERFORMANCE_AUDIT's verdict pair stands —
quants performing, harness unfit. Mechanism (the packet §4(b)/(c) + quant-audit
§5 package, all operator decisions): a $0 deterministic reachability precheck
that gates spawning; the submission contract disclosed up front; a
FREE/OCCUPIED/GAP-annotated inventory (this requires an explicit operator
ruling distinguishing ex-ante fence maps from the GENERATIVE_HYPOTHESIS D2
anti-evasion boundary on post-rejection feedback); a ruling on expressibility
of below-threshold ops; query_lake extended to the datasets the memos target,
with loud errors; cross-cycle memory or persisted handoff on halt; a dry-guard
stalled-attempt/cool-down mechanism BEFORE any refuel; and the flagged §4a
decision on whether D3.4 ever becomes executable in-loop. Feature-importance-
guided candidate ranking (the owned `lib/afml/importance.py`, currently
unused on this line) is the canon-aligned upgrade to the search basis itself.

---

## 6. Cross-references and alignment

- **`QUANT_PERFORMANCE_AUDIT_2026-08-06.md` — EXISTS at write time** (landed
  17:21 ET today, after all three lens passes had four-probed it absent; their
  absence claims were correct when made). ALIGNED, no contradiction: its
  verdict pair (quants performing duties correctly; harness unfit for purpose
  today), its recomputed ~4 plausible free columns of 42 (probe caveat
  stated), its F1–F7 unfitness mechanisms, and its §5 leverage package are
  incorporated wholesale into §3.3 and R5; its §6 division-of-labor note (in
  this architecture quants produce preregistrations, not trades — judging them
  on "finding trades" is a category error) is adopted here and is consistent
  with this memo's placement of the failure at aim and harness, not agents.
- **`FIFTY_DOLLAR_POSTMORTEM_2026-08-06.md` — DOES NOT EXIST at write time.**
  Four-probe re-run this session: exact-path ls, repo-wide basename find,
  parent-dir find, and symbol grep across src/tests/scripts/docs/optionsr_logs
  all empty except the quant audit's own note recording the same absence. The
  $45.25/$50-burn post-mortem content lives in
  `RETEST_DISPATCH_PACKET_2026-08-06.md` §2–3 and PROGRESS.md SESSION-26
  addendum 34, which are used here instead; per the quant audit's standing
  note, reconcile both memos against it if and when it lands.
- **`BACKTEST_WFV_AUDIT_2026-08-04.md`** — built on, not re-derived: Q1
  YES-with-caveats / Q2 NO stand; G1–G11 are cited throughout §3–§5 by its
  numbering. Nothing here contradicts it.
- **`RETEST_DISPATCH_PACKET_2026-08-06.md`** — taken as given; its §1
  predictions (route, $0, n_study=4, record set) were validated to the letter
  by the addendum-35 execution, which is itself Section 2's showcase evidence.
- **`RESEARCH_YIELD_LENS3_2026-08-06.md`** — the census, binomials,
  opportunity-cost ledger, and counterfactual pricing in §4–§5 are its
  findings, spot-re-verified here (counters, cemetery, arithmetic).
- **`ECON_SCREEN_DIGEST_2026-07-31.md` + `ECON_SCREEN_2026-07-31/SUMMARY.md`**
  — populations honored verbatim; the screen proves nothing about edges and is
  used only as the friction bound and universe-policy input it declares itself
  to be.
- **LOCK-027 lineage (`gates.py`, amendments a3e2966/55c2842/4c484ee)** — the
  gate's repairs are treated as ratified fact; its residual stale strings are
  G11 hygiene, not integrity findings.

**Boundary compliance:** no D4.5 item is resolved here; WHAT_OPTIONSRR_IS
§4/§4a is cited as settled, never re-litigated; no numeric value is proposed
anywhere — every number above is a measurement with its population stated;
this file is the session's single write, and no LOCK, config, counter, or
record was touched.

*End of memo.*
