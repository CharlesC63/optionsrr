# D2 Methodology Audit — Synthesis (2026-08-07)

**Subject:** the TOS-engine methodology of LOCK-034 D2 — the operator's discretionary
systems encoded as deterministic composite trigger primaries (six of the seven
D2-named systems encoded; Layups not yet), with the TOS/TSP indicator sub-parts as
meta-labeler confirmation features — as it is about to become the fund's primary
research program.

**Method:** synthesis of three lens audits completed 2026-08-07 — Lens 1 (doctrine
provenance and internal coherence), Lens 2 (fitness against the external quant canon),
Lens 3 (pipeline readiness and the empirical record) — building on, not re-deriving,
`optionsr_logs/memos/RESEARCH_METHOD_ASSESSMENT_2026-08-06.md`,
`optionsr_logs/memos/BACKTEST_WFV_AUDIT_2026-08-04.md`, the quant performance audit,
and `optionsr_logs/memos/SYSTEM_PREREG_DRAFTS_2026-08-06.md`. Load-bearing citations
were re-verified against the repo today (see Appendix C); absence claims below were
four-probed by the lens passes.

**Boundaries honored:** LOCK-034 D2 is ratified operator doctrine — this memo informs
a possible operator revision and overturns nothing. LOCK-052 D4.5 items remain
operator-resolved and are not resolved here. WHAT_OPTIONSRR_IS §4/§4a are settled and
not re-litigated. Per LOCK-040 D6.1, every recommendation below is a mechanism; where
a quantity is required the text says OPERATOR-SETS. The repo was touched read-only
except this file.

---

## 1. The operator's question, answered plainly

**Is the systems+confirmation methodology sound?** Three answers, one per register.

### 1.1 In design — sound as a prior; unproven as a result

The architecture is textbook López de Prado meta-labeling made constitution:
deterministic, operator-taught rule-based primaries decide side and timing; an ML
secondary decides take/skip and size; "never a black-box for the primary side"
(`optionsr_logs/decisions/LOCK-034_charter_v2.md:68-78`, ratified by operator
squash-merge of PR #146, 2026-06-10). The repo already owns every canonical primitive
the design needs — triple-barrier and meta-labels (`src/optionsr/lib/afml/labels.py`),
PurgedCPCV (`src/optionsr/lib/afml/cpcv.py`), MDA/MDI/SFI
(`src/optionsr/lib/afml/importance.py`), sample-uniqueness weights
(`src/optionsr/lib/afml/weights.py`), DSR/PBO/minBTL. Nothing needs inventing, only
wiring.

The honest caveat: the trigger/confirm split was ratified from **canon plus operator
design intuition, not from evidence**. The recorded analytical basis is the 2026-06-09
import audit (`optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md`,
recommendation at :69-91, explicitly operator-delegated), which argues from AFML §5.7
and from the design judgment that the 225-sub-parts-to-one-meta-labeler decomposition
"discards the deck-level composition rules." No experiment on this repo's data has ever
compared system-composite triggers against sub-part triggers, and the confirmation half
of the doctrine — the meta-labeler — **has never been built** (BACKTEST_WFV_AUDIT
scorecard: "Meta-labeling for LOCK-034 D2 system sleeves: NO"; RESEARCH_METHOD R3: "the
doctrine's division of labor has never been exercised end-to-end"). The doctrine's
central empirical claim — that system-level composition preserves signal that
decomposition destroys — is untested. The two data points the fund does have (the 0DTE
KDE hit-rate 0.733 and Sleeve-A's U0 underlying Sharpe ≈0.98, both "real underlying
signal destroyed by the chosen option expression", RESEARCH_METHOD §4.3b) are about
*expression*, not *composition*.

### 1.2 In current implementation — half-built, and the built half is genuinely well-made

The trigger half is real: the `system:<id>` dataset seam is implemented end-to-end
(`src/optionsr/sleeves/registry.py:160-170` explicit literal SYSTEM_SCORES dict, all
six ids; routing at `src/optionsr/agents/research/campaign_runner.py:1237-1241`), has
run live three times on the real lake, and the four-metric gate behaved honestly under
fire each time (§2, S3). Provenance discipline — deck SHA-256 pins, verbatim operator
rulings, drift gate 161/161 — is genuinely strong.

But: (a) three incompatible composite conventions coexist, and the June trio's
LLM-drafted weights are exactly what the repo's own August D6.1 practice refused to
invent (C5); (b) "sub-parts never trigger" is mechanism-enforced only at the
SystemSpec layer — on the EdgeSpec/runner path it is convention, the trigger column is
free text, and the column-roles registry fails OPEN for system frames (C6); (c) the
confirmation half is absent — no H-book sleeve has a `meta_labeler.py`, no persisted
model exists anywhere, the gate has no confirmation-score input, and the leakage
prerequisite (t1-aware purging, WFV G5) is an open TODO
(`src/optionsr/pipeline/walk_forward.py:205`).

### 1.3 In what next week's campaigns will actually test — the wrong thing, and currently nothing

**Nothing dispatches as-is.** The sanctioned dispatcher's fail-closed coverage
preflight refuses every `system:<id>` dataset, because the gap registry has never
described one (`scripts/research/run_backlog_campaign.py:236-262` calls
`window_covered([spec.dataset], ...)`; `src/optionsr/agents/research/data_coverage.py:292-296`
returns False for any dataset absent from the registry;
`config/data_coverage.yaml:401-566` contains only
cores/dailies/summaries/monies_forecast/hvs/ivrank/iv_surface/strikes/bars — no
`system:*` row; Lens 3 additionally verified by execution). The auto-derived OOS
window (1095 days, `config/research_windows.yaml:37`; resolves to 2023-04-22..2026-04-20)
overlaps the open strikes gap 2025-05-01..2025-06-30, so the sim's strikes leg refuses
even after the keying fix. Three of the five drafted systems have no backlog entry at
all (`resolve_edge_spec` accepts only GEN-* ids or curated EDGE-NN rows,
`run_backlog_campaign.py:201-226`). And two failure modes are silent-wrong-spec, not
refusal: the EDGE-15 code seed still carries the superseded 0.15/0.30 @ 10-DTE config
the 2026-08-02 ruling replaced (`src/optionsr/agents/research/edge_backlog.py:472-477`),
and the long_call sim branch never forwards the spec's DTE — the runner's own comment
says the `target_dte*` fields reach only the debit-vertical and put-credit-vertical
branches (`campaign_runner.py:1463-1477`; `src/optionsr/sleeves/A/long_call_sim.py:58-60`
typed defaults 25-45/35) — so true_momentum and tenx would price ~35 DTE regardless of
what their preregs declare.

**And when the blockers clear, the campaigns will not test the taught systems.** They
will test "raw composite score, t+1 entry (`campaign_runner.py:92,124` — the exemption
set is empty, so monster_momo's ruled same-close fill is silently remapped), frozen
structure, unmanaged hold to self-determined settlement at intrinsic." No wired sim
prices a stop; `spec.stops` prose is display-only; the gate's confirmatory series is
misnamed "true stop-level fill" (`src/optionsr/lib/afml/gates.py:26-27`, disclosed by
`src/optionsr/agents/research/unpriced_management.py`). Five of six decks teach exits
as load-bearing, and for tenx the exit IS the system (first color change, "priceless
for knowing when to exit", with a taught 2-day time stop vs a ~35-day default hold —
roughly a 17× longer hold than the system trades;
`feature_registry/strategy_charter_v2/H2/tenx.yaml:249-268`). Under current defaults a
FAIL permanently occupies the trigger cell (bury-on-fail, monotonic counters,
cemetery) — for the fund's only human-vouched priors, on the untaught variant.

### 1.4 Bottom line

The methodology deserves to be the primary program: it is the canon's own design,
encoded with unusual provenance honesty, on the highest-prior triggers the fund has.
But it is half-built in exactly the half the canon says carries the edge
(confirmation, sizing, expression), and the first campaigns, as staged, would spend
permanent statistical budget adjudicating a well-labeled strawman — and cannot
currently run at all. Fix the dispatch blockers, pre-commit the FAIL-interpretation
rule, and settle the universe/width question before the first dispatch; sequence
managed-exit pricing and the report-only confirmation-lift measurement close behind.
Expect raw-trigger FAILs as the modal, low-information outcome (§5).

---

## 2. What is genuinely strong

**S1 — Provenance and correction machinery work under load.** Every etching carries
deck SHA-256, slide citations, the operative-ThinkScript-outranks-prose hierarchy, and
verbatim operator ruling text (`feature_registry/strategy_charter_v2/H2/tenx.yaml:10-55`;
`H1/monster_momo.yaml:11-29`; `H3/true_momentum.yaml:10-26`). Etchings are pinned
(SHA-256 in lock_manifest + `tests/test_strategy_charter_drift.py`, 161/161 green
after the 08-06 re-pins). The correction cycle has actually fired: the weekly_wires
"deck intent" 0.30/0.15 @ 7-14 attribution was proved FALSE by re-extraction,
corrected by operator ruling through the LOCK-023 amendment channel (PROGRESS.md
2026-08-02 addendum; ruled Δ50/Δ30 @ 21 [15,30]), and re-pinned. raf_full's prereg is
correctly BLOCKED behind its pending deck audit with the 3-of-6 encoding-overturn base
rate honestly stated (SYSTEM_PREREG_DRAFTS:549-561).

**S2 — The architecture is the canon, and the toolchain is owned.** D2/D3 is AFML
meta-labeling verbatim (LOCK-034_charter_v2.md:68-78 and the D3 division of labor),
and the canonical stack (triple-barrier, PurgedCPCV, MDA/MDI/SFI, uniqueness weights,
DSR/PBO/minBTL) exists in-repo as MIT re-implementations. The gap is wiring, not
invention.

**S3 — The trigger seam is pilot-proven and the gate behaves honestly under fire.**
Three live system campaigns ran through the real seam: EDGE-13
(CAMP-538f7…, honest FAIL, DSR deflation visible — Sharpe 1.197 deflated to DSR 0.612
under n_study=5; PROGRESS.md:8244-8258), EDGE-14 (UNDERPOWERED at n=188 < minBTL
201.8 — honest no-answer, no cemetery row; PROGRESS.md:392-402), and EDGE-15
(PROGRESS.md:313-342), where every grid cell BH-passed the binomial leg because short
put spreads win ~80% through a bull tape, and the four-metric gate correctly refused
(AUC 0.494, path-IC −0.04, OOS net Sharpe −3.09). The gate demonstrably catches the
exact trap system campaigns set.

**S4 — Enforcement that exists is hard where it exists.** SystemSpec loading rejects
any trigger column other than `system_score` (`src/optionsr/sleeves/_spec.py:190-196`);
per-sleeve CI pins that confirmation features never move the score
(`tests/sleeves/H1/test_monster_momo_components.py:61`); SYSTEM_SCORES is an explicit
literal dict with no auto-discovery (`registry.py:160-170`); the production sampler
exposes ONLY `system_score` per system dataset to the generated-mining line
(`scripts/research/run_loop_cycle.py:929`); reachability fixtures are mandatory after
the squeeze_ultra unreachable-threshold incident.

**S5 — Honesty flags are systematic, not decorative.** Every etching's exit_policy
carries an explicit HONEST NOTE that management rules are documented-not-simulated
(`H2/weekly_wires.yaml:91-96`; `H2/tenx.yaml:262`); placeholder events bands are
labeled placeholders; the squeeze_ultra grid amendment discloses its own data peek
with mitigations (`H3/squeeze_ultra.yaml:32-56`); the deck-honesty flags concede the
who-loses/persistence economics are drafted inference; and the D6.1 boundary held in
the August encodings — tenx and monster_momo refused to invent composite weights where
the deck printed none (`src/optionsr/sleeves/H1/monster_momo/primary_model.py:19`:
a weighted composition "would be an invented formula (LOCK-040 D6.1)"). The
random-day matched-structure null is preregistered in every etching's falsification
clause — the correct null for a crowded signal, committed in advance.

**S6 — The meta-labeling thesis has one honest empirical demonstration.** Sleeve-A
(MASTER_LOG.md:962-965): 1,341 events, 94 sub-parts + 7 S-IV features, XGBoost under
PurgedCPCV — AUC 0.656 (0.625 post-split-adjust), taken-subset win rate 34.2%→53.4%,
genuine ranking skill, honestly FAILed post-cost (Sharpe −0.81). Its underlying
diagnostic then localized the FAIL to the option structure (U0 take-all delta-1
control ≈0.98 Sharpe; label-retrain read), report-only, with no component ever
promoted to a trigger. The confirmation layer works as a ranker, and the repo already
has a D2-compliant template for decomposing a composite FAIL.

---

## 3. Concerns, ranked by consequence

### C1 — The gate will adjudicate a strawman, and a FAIL permanently buries the cell

The five drafted preregs will be scored on entry + frozen structure under unmanaged
hold-to-settlement semantics, while five of six decks teach exits as the core of the
system. No wired sim implements a price-triggered stop; the only pre-expiry path
(debit-vertical `mtm_chain`) needs an `exit_date` column the runner never supplies
(`campaign_runner.py:174,1449,1527-1541`); `gates.py:26-27` mislabels the series
"true stop-level fill" (disclosed by `unpriced_management.py`, but the gate still
consumes the hold-to-settlement series). Severity ranking: **tenx** — the
first-color-change exit is the system's mechanic and the taught 2-day time stop vs a
~35-day hold is a ~17× divergence; **weekly_wires** — the sim holds through exactly
the expiry-week gamma/pin window the deck's never-hold-to-expiration rule exists to
remove, making the simmed strategy strictly riskier than the taught one in the
direction that penalizes the credit structure (`H2/weekly_wires.yaml:91-96`);
**monster_momo** — both taught entry timing (30M GBTS) and taught exit (reversal
arrow) are outside the sim; **squeeze_ultra / true_momentum / raf_full** — scale-out
and trail exits unsimulated, so the P&L distribution shape differs materially from
settlement P&L. The consequence multiplier is occupation permanence: a FAIL feeds
bury-on-fail cell semantics, monotonic counters, and cemetery moratoria — permanently
retiring (system, threshold) cells of the fund's only human-vouched priors after
testing the untaught variant (RESEARCH_METHOD §3.4). Today a sim-semantics FAIL
buries by default; no pre-committed interpretation rule exists. See Appendix A.

### C2 — Nothing can dispatch next week, and two failure modes are silent-wrong-spec

Blockers, in dispatch order: **(a)** coverage keying — `coverage_refusal` passes the
literal `system:<id>` string to the fail-closed `window_covered`
(`run_backlog_campaign.py:236-262`; `data_coverage.py:292-296`), and the gap registry
has no `system:*` rows (`config/data_coverage.yaml:401-566`): every system edge is
refused for any window. The EDGE-13 retest re-key to substrate datasets
`[strikes, bars]` (`optionsr_logs/research/retest_queue.md:64-75`) was never
propagated to this dispatcher. **(b)** windows — the derived OOS
(2023-04-22..2026-04-20) overlaps the open strikes gap 2025-05-01..2025-06-30, so the
strikes leg refuses even after (a); resolution is the operator's Path A strikes
re-download or an explicit override window ending ≤2025-04-30. Note the preflight
keys on the trigger dataset only — a gap-overlapping window that slipped through
would degrade the sim leg silently into missing-chain skips, not a refusal.
**(c)** true_momentum, monster_momo, and tenx have no backlog entries
(`run_backlog_campaign.py:201-226` fails closed on unknown ids). **(d)** hazards
that go LIVE the moment (a) is fixed: the EDGE-15 seed still carries the superseded
0.15/0.30 @ 10 [7,14] spec (`edge_backlog.py:472-477`) — dispatching it charges a
permanent trial on a falsified "deck intent" variant; the long_call branch forwards
deltas only, never DTE (`campaign_runner.py:1463-1477` — the comment says extending
the convention "is a follow-up PR"; `long_call_sim.py:58-60`), so TM/tenx price ~35
DTE regardless of prereg, and `_run_grid` grids `trigger_threshold` only
(`campaign_runner.py:554,593`), so the ruled TM [45,21] DTE axis has no engine;
monster_momo's ruled close-of-trigger-day fill is silently remapped to t+1
(`campaign_runner.py:92,124`), contradicting the "no silent t+1 remap" ruling.
**(e)** raf_full's audit-first sequencing is enforced only by operator discipline —
the dispatcher would not refuse EDGE-14 on that ground.

### C3 — The retail-deck prior, priced honestly

Against: the raw ingredients are among the most widely distributed retail indicators
in existence (TTM Squeeze ships natively in ThinkOrSwim; 10x is recolored Wilder
DMI/ADX; the rest are MACD/EMA-stack/Donchian/stochastic derivatives); scarcity value
of the raw triggers is ~zero, and publication-decay (McLean & Pontiff) applies with
extra force to signals actively sold to thousands of retail traders. The vouching is
real but **unaudited**: no discretionary P&L record exists anywhere the lenses could
find (the "proven-in-discretionary" phrasing is uncited), and WHAT_OPTIONSRR_IS §4a's
own pod-shop analysis says the upstream filter that substitutes for a statistical
gate is multi-year AUDITED P&L — this prior is not that. For: (i) these are still the
fund's highest-prior triggers relative to the alternative actually tried ($226 of
LLM-mined single-column thresholds, 0 admissions); (ii) crowding cuts both ways —
deck followers are predominantly premium buyers at the trigger, so structure choice
and the width pocket can put the fund on the other side of the crowd's flow;
(iii) the canon expects the edge of a meta-labeled system to live in the secondary
layer, sizing, and expression, not the raw trigger — exactly Sleeve-A's shape (raw
take-all 34.2% win, meta-selected 53.4%, FAIL localized to structure cost, not
signal). Net: raw-trigger FAILs are the modal expected outcome and are
low-information about the program; a raw-trigger PASS would be surprising and
deserves extra scrutiny, not celebration (crowded signals passing gates is how
overfit survives).

### C4 — The confirmation layer is currently untestable honestly (p ≫ n, leaky folds, no seam)

The candidate feature surface is ~340-360 sub-parts while the census is unpinned (C9),
against OOS legs of ~10² events (EDGE-13's best cell: 127 discovery / 93 OOS,
`retest_queue.md:71-72`; etched bands 15-120 events/yr, two systems
DEFER-TO-REALIZED). An unconstrained secondary model at p≈350, n≈10² is
guaranteed-overfit noise; Sleeve-A only got away with p=101 because n=1,341. The
canon-prescribed discipline already exists in-repo but is scoped to one study:
`docs/indicators/META_LABEL_FEATURE_CATALOG.md:77-83` mandates ≤8 preregistered
features, no swaps, MDA ranking, PurgedCPCV. Three wiring hazards: (i) `importance.py`'s
`mda()` is fit-once/permute/re-score in-sample — canonical MDA must run out-of-fold
inside the purged splitter or it launders in-sample importance as selection evidence;
(ii) purging is positional, not t1-aware (`walk_forward.py:205` TODO; WFV G5), and
system triggers cluster in regimes, so overlapping labels leak and inflate AUC
exactly when it looks best — G5 is a hard prerequisite (RESEARCH_METHOD R3), and
uniqueness weights (`weights.py`, unused in Sleeve-A) should ride with it;
(iii) there is NO consumption seam — four-probed: no H-book `meta_labeler.py` (H2
defers it explicitly), no persisted model artifact, and no confirmation-score input
in `evaluate_gate`/`stage_b_gate`/CampaignResult. Two further constraints: the
meta-label target must be the settled outcome of THAT sleeve's preregistered
structure (Sleeve-A's payoff-trained labeler scored AUC 0.458 on the direction label
— skill does not transport across expressions), and at ~10² OOS events the layer is
structurally underpowered for the four-metric conjunction — R3's report-only posture
is correct and should hold until the operator resolves the D4.5 bar.

### C5 — Three composite conventions coexist, and nothing localizes a composite FAIL

Three regimes: **(1)** the June trio (squeeze_ultra, raf_full, weekly_wires) —
weighted 0-100 composites whose weights and shaping constants (0.40/0.30/0.30;
45/25/30; 10-day release decay; 1.5-ATR zone; 0.25-ATR broken-level) are the
handoff's LLM-drafted formula, none deck-published. These are exactly what the
August encodings refused to invent under D6.1 (`monster_momo/primary_model.py:19`) —
the repo's later encodings implicitly indict its earlier ones as under-provenanced by
the fund's own current bar. Materially: grid cells 50-65 cross on partial credit and
admit entries the decks reject (e.g. non-ideal squeezes, against the squeeze deck's
"ONLY question"). **(2)** true_momentum — the study's own printed score with the
study's own band bounds as the grid [75,95]: the cleanest fit to D2's letter.
**(3)** tenx/monster_momo — signed/plain indicator functions in {-1,0,1}/{0,1},
threshold = the function's own value, n_study=1 — which deviates from D2's ratified
letter ("a continuous composite... gridded, BH-FDR-controlled") with D6.1 as the
justification; the tension between two ratified texts was resolved ad hoc per
system, never by amendment to D2. Separately: when a composite FAILs, nothing
localizes why. The repo has the template — Sleeve-A's diagnostic battery (U0 delta-1
take-all control, which found a 0.98-Sharpe underlying edge inside a −0.81 option
FAIL; instrument swap; label-retrain read) — but it is not sequenced for the system
line, and ablation output is a peek requiring the amendment-channel quarantine the
squeeze_ultra precedent established (`H3/squeeze_ultra.yaml:32-56`).

### C6 — "Sub-parts never trigger" is convention, not mechanism, on the EdgeSpec path

The hard enforcement lives at the SystemSpec layer only (`_spec.py:190-196`). On the
EdgeSpec/runner path: `campaign_runner.py:1268` checks only that the trigger column
exists in the frame; score frames deliberately carry "...named sub-components"
(`registry.py:44`) including confirmation features; `EdgeSpec.trigger_column` is free
text (`edge_backlog.py:121`). A hand-written or future-generated EdgeSpec with
dataset `system:monster_momo` and trigger_column `ema8_above_rising` would build
triggers from a confirmation feature and run — no code refuses it. And the
column-roles registry fails OPEN for system datasets: COLUMN_ROLES has no `system:*`
rows and `role_for()` defaults unregistered pairs to alpha_candidate
(`column_roles.py:135-143`) — the precise failure direction the registry's own
docstring says it exists to prevent. Today this is latent (the sampler exposes only
`system_score`, `run_loop_cycle.py:929`; all current system seeds use
`system_score`), but the doctrine's hard rule is convention-protected at the exact
seam where generated mining meets system frames. Definitional note for any D2
revision: sub-parts DO originate triggers today *inside* ratified compositions
(wires thresholds QuantPivots + weekly-EMA sub-parts; raf_full uses
`squeeze_type==0`; squeeze_ultra uses the EMA stack) — the operative boundary is
"never OUTSIDE a ratified composition," and for the June trio the composition's
weights are not deck-taught, which thins that boundary.

### C7 — Width economics are load-bearing and absent from every prereg

The econ screen's verdict (ECON_SCREEN_DIGEST_2026-07-31.md §2): friction share
0.07-0.10 in the tightest width quintile vs 0.39-1.07 in the wide tail;
debit-vertical Q5 friction exceeds mean gross; the sharpest pocket is Q1 × 21-35
DTE; "universe selection is load-bearing economics, not hygiene"; §4.3 names the Q1
pocket the natural TOS-engine campaign universe. Yet all five drafts default to
liquid_chain with Q1-pocket adoption an unresolved operator decision
(SYSTEM_PREREG_DRAFTS:74-79); no draft carries width/measured-spread conditioning;
EdgeSpec/SystemSpec have no width field. Sharpest collision: monster_momo's ruled
2-10-trading-day band (~8-DTE debit verticals) sits OUTSIDE the viable pocket — a
conflict the extraction memo itself flagged. Compounding: 5 of 7 sims lack even
zero-bid/no-arb quote hygiene (WFV G3), so the campaigns cannot measure width
friction correctly for most structures.

### C8 — Power realism and verdict asymmetry are unpriced

The headline power@SR1.5 = 0.83 was calibrated at N=1, 3-year OOS, ~250 events/yr —
roughly 750 OOS events (LOCK-027_amendment_002:246,255-262). The realized system
record: EDGE-13's best cell had 93 OOS events, decaying to 0-10 at deck-faithful
upper thresholds; EDGE-14 was UNDERPOWERED at n=188 < minBTL 201.8 (n_study=5).
Deck-faithful thresholds are chronically underpowered at pilot (4-ETF) scale, and
liquid_chain-scale event yield and wall-clock have never been measured. Coherence
nits that compound it: every etched falsifiable prediction requires ≥30 triggered
events while the backlog seed convention is sample_target=25 (SYSTEM_PREREG_DRAFTS:
68-72) — a seed below the etched falsification population — and each dispatch
charges +1 to the monotonic trial record and a 5-config family while the aggregation
mode governing the lifetime minBTL ceiling is an open D4.5/D3.4 operator question.
Rare triggers + hold semantics + a four-metric conjunction + permanent occupation
compounds into a high false-burial risk for the fund's only human-vouched priors.

### C9 — Record drift and governance debt

(i) Every etching recites the superseded sqrt(events/yr) annualization basis
(LOCK-027 §3) that am-001 replaced with daily-HAC on the calendar-aggregated series
(`gates.py:24-41` — the old basis let 45.5% of pure-noise draws report an annualized
Sharpe above the ship minimum); LOCK-034 D1's rationale that the book keys the
annualization basis is likewise stale, which quietly deflates the stated stakes of
the tenx H2-vs-H3 book decision (under daily-HAC it mostly moves DTE seeds).
(ii) tenx exists in code and etching (registry.py:168; commit 56d610b, re-pinned at
the 08-06 sitting) ahead of the instrument LOCK-034 D1 says roster changes require —
the ratified D2 text still reads "10x ships as a shared breakout-quality filter
feature, not a sleeve" (LOCK-034_charter_v2.md:78), and the decision record + roster
row remain pending (`H2/tenx.yaml:154-159`). Disclosed, and prereg dispatch is
correctly held behind it, but the roster invariant is currently ahead of its record.
(iii) The sub-part census is unreconciled: D2/CLAUDE.md say 225+112 (=337); the
catalog today reads 15 indicators / 246 TOS sub-parts (`docs/indicators/catalog.md:1`,
=358 with TSP); the meta-label catalog counted 322 extracted and its per-indicator
table is stale at 212+110; the tasking's "363" matches none of these. Since the
sub-part surface is the meta-labeler's entire feature inventory, the unpinned census
is a real prerequisite for the doctrine's unbuilt half. (iv) `H3/true_momentum.yaml:125-126`
still cites the condor 37-220× cost defect as un-fixed although the WFV audit records
the fix landed — a stale cross-reference inside a pinned etching.

---

## 4. Recommendations — mechanisms only; the operator sets every number

Sequencing is stated against the standing plan (LOCK-052 D5). Note that P0-7 is
compliance with priority 1 (the economics screen already produced the width verdict),
not new scope; none of the five drafted campaigns is a condor, so priority 2 is not
in this critical path.

### 4.1 Before the first system campaign dispatches (P0)

- **P0-1 (operator act — answers C1).** Pre-commit the FAIL-interpretation rule.
  Each prereg's falsification clause states the tested hypothesis verbatim ("raw
  composite score, t+1 entry, frozen structure, unmanaged hold-to-settlement, this
  universe/window") and the disposition of a FAIL under sim semantics: cemetery row
  scoped to that expression, and either bury or route to the retest queue conditioned
  on the managed-exit series capability (R1) landing — operator chooses which.
  Today it buries by default; that default should be a decision, not an accident.
- **P0-2 (ordinary PR — answers C2a).** Fix dispatcher coverage keying: map
  `system:<id>` to its substrate datasets in `coverage_refusal` (trigger leg: bars;
  sim leg: strikes + bars), mirroring the EDGE-13 retest re-key
  (`retest_queue.md:64-75`); extend the preflight to the sim's substrate so a
  gap-overlapping window refuses instead of silently thinning the priced sample.
- **P0-3 (operator act — answers C2b).** Resolve the window: Path A strikes
  re-download, or an explicit override window ending ≤2025-04-30 (OPERATOR-SETS the
  window; this is simultaneously the pre-registered power-basis decision).
- **P0-4 (ordinary PRs — answers C2c/d).** Land the EDGE-15 seed realignment to the
  ruled Δ50/Δ30 @ 21 [15,30] before any dispatch that reads `edge_backlog.py`; land
  backlog seeds for true_momentum/monster_momo/tenx (which need their operator
  blanks anyway); keep raf_full BLOCKED behind its deck audit and, if desired, add a
  dispatcher-level block flag so the sequencing is mechanism, not discipline.
- **P0-5 (engine PRs + operator rulings — answers C2d).** Before dispatching the
  affected systems: forward `target_dte*` on all sim branches (the runner comment
  already names this "a follow-up PR", `campaign_runner.py:1463-1470`); decide the
  mechanism for TM's ruled [45,21] DTE axis (separate preregistered cells vs an
  engine DTE grid — OPERATOR-SETS); reconcile monster_momo's ruled close-of-trigger-day
  fill with the R9 t+1 doctrine (an exemption with a written look-ahead argument, or
  an amended ruling) — the prereg's own "dispatcher verifies fill timing" check
  currently fails.
- **P0-6 (cheap ordinary PR — answers C6).** Convert the sub-part boundary from
  convention to mechanism on the EdgeSpec path: register `system:*` columns (all but
  `system_score`) as conditioner/never-standalone in COLUMN_ROLES, or a
  dataset-prefix rule to the same effect, plus a runner-level assertion that
  SYSTEM_DATASET_PREFIX datasets carry `trigger_column == "system_score"`.
- **P0-7 (operator decision + hygiene PR — answers C7).** Decide the campaign
  universe against the econ screen's pocket finding (adopt the Q1 × 21-35-DTE pocket,
  or record liquid_chain with rationale — OPERATOR-SETS); surface, without resolving
  here, monster_momo's ruled DTE band sitting outside the viable pocket; land the G3
  zero-bid/no-arb hygiene for the 5 of 7 sims lacking it so width friction is even
  measurable.

### 4.2 Sequenced behind the first campaigns, with explicit trigger points (R)

- **R1 (before any system FAIL is adjudicated as a burial — pairs with P0-1).** The
  managed-exit settlement series (WFV G2(b), the `mtm_chain` seam generalized):
  publish the stop-path/managed series beside the unmanaged one. Which series the
  gate consumes is a D4.5-adjacent operator call; this memo only sequences the
  capability.
- **R2 (on the first composite FAIL).** Generalize the Sleeve-A diagnostic battery
  as a report-only post-FAIL protocol: U0 delta-1 take-all read of the composite;
  the already-preregistered random-day matched-structure null; component ablation ON
  the composite score as MDA-style attribution (decomposition of one trigger, never
  standalone triggers); exit-gap ablation once R1 lands. Quarantine rule: diagnostics
  reach new preregs only through operator amendment with the peek disclosed, per the
  squeeze_ultra precedent.
- **R3 (before the first sleeve meta-label prereg).** In order: pin the sub-part
  census (one reconciled count — C9.iii); land G5 (t1-aware purging +
  CSCV embargo) and uniqueness weighting; generalize the Sleeve-A harness to system
  trigger frames; adopt the catalog's declared-features discipline per sleeve
  (OPERATOR-SETS the cap; the catalog's existing figure is ≤8); run MDA only
  out-of-fold inside the purged splitter; labels are the settled outcome of that
  sleeve's preregistered structure, with no cross-structure transport of lift claims;
  regime enters as FEATURES to the labeler, never as separate gated sub-cells (a
  tercile split of ~93 OOS events is un-adjudicable); first wiring is report-only
  lift measurement — no binding take/pass threshold exists until the operator sets
  one under D6.1, and no gate consumption seam is built before the D4.5 bar is
  resolved.
- **R4 (record hygiene, ordinary PRs / amendment channel).** Correct the stale
  sqrt(events/yr) recitals across the pinned etchings and the LOCK-034 D1 note;
  complete the tenx decision record + roster row; fix `catalog.md`'s superseded
  doctrine text and `true_momentum.yaml`'s stale condor reference; finish the
  `oos_net_stopfill` naming honesty (the alias exists — carry the rename through or
  keep the alias, a mechanism choice).
- **R5 (before committing the full five-family budget).** Measure liquid_chain-scale
  event yield and wall-clock on ONE system campaign first — all pilots were 4-ETF,
  and both the statistical and operational cost of the full program are unmeasured;
  note each dispatch spends monotonic trial budget while the aggregation mode is an
  open D4.5 question, so dispatch order is itself an operator resource decision.

---

## 5. Honest expectations — what verdicts will and will not mean

**A FAIL will mean:** this composite entry signal, entered t+1, expressed in this
frozen structure, held unmanaged to settlement, on this universe and window, did not
beat the drift null and the four-metric bar after costs. It will NOT mean the deck's
system fails (its exits were never priced — for tenx the tested hold is ~17× the
taught one), NOT mean the operator's discretionary record was false (that record was
never audited or simulated), and NOT mean the confirmation thesis is dead (it has
never been built or tested). Given the EDGE-15 pilot (−3.09 OOS Sharpe on the
superseded spec) and the crowded-trigger prior, raw-trigger FAILs are the modal
expected outcome and are low-information about the program. The informative readings
ride alongside: the preregistered random-day matched-structure control, the
report-only meta-label lift (R3), and the structure/width economics.

**A SURVIVE will mean:** unconditional post-cost edge in the unmanaged expression —
genuinely surprising for a mass-marketed trigger, and it should raise scrutiny
(leakage via clustered labels while G5 is unbuilt, window/regime luck, data defects)
before it raises confidence. It also validates neither the taught exits nor the
confirmation layer, and the four-metric bar it cleared is itself under D4.5 review.

**Either way, neither verdict tests LOCK-034 D2's central claim** — that system-level
composition preserves signal decomposition destroys, and that confirmation adds lift.
That claim becomes testable only when the managed-exit series (R1) and the
report-only meta-label lift measurement (R3) exist. Per the canon the fund's
plausible edge lives exactly in the layers next week's campaigns do not touch —
confirmation/sizing, structure choice, and the measured width pocket. The permanent
statistical record should be spent with that asymmetry in view.

---

## Appendix A — What next week's gate would actually test, per system

| System | Structure → engine | Taught exit (deck) | Priced by any sim? | What the gate actually adjudicates |
|---|---|---|---|---|
| weekly_wires | put_credit_vertical (deltas+DTE forwarded) | 80%-max-profit GTC buyback; out by Wednesday of expiry week; never hold to expiration | NO — hold-to-expiry intrinsic | An UNMANAGED short put spread held through exactly the expiry-week window the deck forbids; and the current code seed is the superseded 0.15/0.30 @ 10 spec |
| true_momentum | long_call (deltas only — DTE NOT forwarded) | setup-invalidation exit; ATR trail; swing/fib targets | NO | Unmanaged Δ70 long call at ~35 DTE typed default — not the ruled [45,21] grid (no engine support) |
| monster_momo | debit_vertical (deltas+DTE forwarded) | reversal-arrow exit; 21-EMA trail; pause-vs-exit | NO | Unmanaged debit vertical held to expiry; entry silently t+1 despite the ruled same-close fill; deltas await operator blanks |
| tenx | long_call (deltas only — DTE NOT forwarded) | FIRST COLOR CHANGE (the system's core); ATR stop; 2-day time stop; no earnings holds | NO | Unmanaged long call held ~35 DTE — vs a taught 2-day time stop, the widest exit divergence of the five |
| raf_full | debit_vertical (deltas+DTE forwarded) | half off at 21-EMA; remainder to +1..+2 ATR | NO | BLOCKED behind the pending deck audit regardless (3-of-6 overturn base rate) |
| squeeze_ultra | debit_vertical | 1.5/2.5-ATR scale-out; 2-bar histogram flip; conditions-stop | NO | Parked on the EDGE-13 retest path (strikes gap); re-arms via the registered-gap condition when strikes closes |

## Appendix B — Dispatch blocker checklist, per system

All systems share blockers (a) coverage keying (P0-2) and (b) window (P0-3). Then:

- **weekly_wires (EDGE-15):** seed realignment PR (superseded deltas,
  `edge_backlog.py:472-477`); otherwise engine-runnable (deltas+DTE forwarded).
- **raf_full (EDGE-14):** operator-sequenced deck audit FIRST; dispatcher does not
  enforce it (P0-4 optional block flag).
- **true_momentum:** no backlog entry; long_call DTE non-forwarding; no DTE-grid
  engine for the ruled [45,21] — needs an engine PR plus an operator mechanism
  decision, not just blanks.
- **monster_momo:** no backlog entry; R9 t+1 shift vs ruled same-close fill (operator
  reconciliation); operator delta blanks.
- **tenx:** no backlog entry; governance record pending (LOCK-034-required decision
  record + roster row — ratified D2 text still says filter-not-a-sleeve); long_call
  DTE non-forwarding; book/delta/DTE/events blanks operator-pending.
- **squeeze_ultra:** parked on the EDGE-13 retest condition (strikes+bars coverage
  over 2024-07-01..2025-06-30); re-arms only through the registered-gap channel.

## Appendix C — Evidence base and verification note

Inputs synthesized: Lens 1 (doctrine provenance/coherence), Lens 2 (external canon
fitness), Lens 3 (pipeline readiness/empirical record), all completed 2026-08-07,
building on `RESEARCH_METHOD_ASSESSMENT_2026-08-06.md`,
`BACKTEST_WFV_AUDIT_2026-08-04.md`, `SYSTEM_PREREG_DRAFTS_2026-08-06.md`, and
`ECON_SCREEN_DIGEST_2026-07-31.md` (all present in `optionsr_logs/memos/`).

Re-verified against the repo by this synthesis pass on 2026-08-07 (paths corrected
from the lens drafts where noted): LOCK-034_charter_v2.md:68-78 (D2 text; seven
systems named incl. Layups); `run_backlog_campaign.py:201-226,236-262`;
`data_coverage.py:292-296`; `config/data_coverage.yaml:401-566` (no system rows);
`config/research_windows.yaml:37`; `retest_queue.md:64-75`;
`sleeves/registry.py:44,160-170`; `sleeves/_spec.py:190-196`;
`campaign_runner.py:92,124,554,593,1237-1241,1268,1440-1477` (real path:
`src/optionsr/agents/research/campaign_runner.py`, not `pipeline/`);
`sleeves/A/long_call_sim.py:58-60`; `pipeline/walk_forward.py:205`;
`lib/afml/gates.py:24-41`; `agents/research/unpriced_management.py`;
`agents/research/edge_backlog.py:116-124,472-477`;
`agents/research/column_roles.py:135-143` (no `system:*` rows);
`scripts/research/run_loop_cycle.py:929`; etchings at repo-root
`feature_registry/strategy_charter_v2/` (tenx.yaml:148-159,249-268;
weekly_wires.yaml:91-96; squeeze_ultra.yaml:32-56; true_momentum.yaml:125-126);
`H1/monster_momo/primary_model.py:19`;
`tests/sleeves/H1/test_monster_momo_components.py:61`; `docs/indicators/catalog.md:1`
(15/246 today); PROGRESS.md:13147 (RULING 2 verbatim), :13352 (third-bar).
Remaining line-numbered citations (SYSTEM_PREREG_DRAFTS internals, MASTER_LOG:962-965,
PROGRESS pilot ranges :313-342/:392-402/:8244-8258, LOCK-027_amendment_002:246-262,
import audit :69-91) are lens-verified 2026-08-07. Absence claims (no H-book
meta_labeler, no persisted model artifact, no gate confirmation input, no system:*
registry/roles rows) were four-probed by the lens passes; the registry/roles absences
were re-confirmed today by direct grep.

Per LOCK-052 D5, the fastest honest path from this memo to a paper fill runs through
P0-1..P0-7 and one well-chosen first campaign — not through more governance than
those items require.
