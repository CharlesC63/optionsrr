# Quant Performance & Harness Fitness Audit — the nine 2026-08-06 army quants

**Date:** 2026-08-06
**Status:** ADVISORY. Binds nothing. Per LOCK-040 §D6.1 no threshold, budget,
cap, or parameter value is proposed anywhere below — every fix is a mechanism;
the operator sets all numbers. Per LOCK-052 D4.5 nothing here resolves any
under-review item.
**Scope:** agent PERFORMANCE (did the quants do their chartered duties well?)
and harness FITNESS (is the machine giving them the right duties to find
trades?). The parallel money/fence post-mortem is NOT duplicated here: the
$45.25 spend was reconciled to the cent by SESSION-26 addendum 34
(`PROGRESS.md:13923-13936`) and this memo takes that reconciliation as given.
**Cross-reference note:** `optionsr_logs/memos/FIFTY_DOLLAR_POSTMORTEM_2026-08-06.md`
did **not exist on disk at write time** (four-probe verified: exact-path ls,
basename find, dir find, and repo-wide grep for `FIFTY_DOLLAR_POSTMORTEM` all
empty). This memo therefore cross-references its precursor findings in
PROGRESS.md addendum 34 and `RETEST_DISPATCH_PACKET_2026-08-06.md`; when the
post-mortem lands, reconcile §5 below against its fix package — the two
analyses converge independently on "schema opacity + fence invisibility" as
the binding constraint, so no contradiction is expected.
**Sources:** nine scratchpads at
`optionsr_logs/research/quant_scratchpads/quant-20260806T{174022-42fb4b,180858-07fbad,183752-67f0e5}-{h1-0,h2-1,h3-2}/`
(spawn_stamp.json + tool_log.jsonl each; no assistant prose is persisted — see
F7); the governing system prompt `src/optionsr/agents/research/quant_runner.py:246-265`
(charter loaded at `:236-244`); charters `docs/charters/EDGE_CHARTER_SHARED.md`
+ `EDGE_CHARTER_H{1,2,3}*.md` (spawn-stamp sha256 verified against the
checked-in files for all three books); validator
`src/optionsr/agents/research/quant_tools.py:501-619` →
`generated_hypothesis.validate_generated_proposal`; occupancy
`generated_hypothesis.py:581-615`; ledgers `CYCLES_LEDGER.md`,
`llm_spend_ledger.jsonl`, `CREDIT_HALT_NOTICE.md`.

---

## 1. The operator's question, answered in two sentences

**The quants ARE performing their duties correctly — 9/9 surveyed the
inventory first, 9/9 ran both mandatory dedup gates, every complete submission
carried a four-part mechanism and fit its book's horizon, and no quant
re-tried a moratorium-rejected column within its own session (median grade
B-, worst-case D for one data-free submitter).**

**The harness is NOT giving them the right duties — it assigns a job that
cannot terminate in an admitted trade (a ~fully moratorium-fenced trigger
space, an invisible fence, an undocumented submission contract, a data tool
that cannot serve the IV columns the charter orders them to research, a
grammar that excludes below-threshold triggers, and no honest exit for
"mechanism exists but every trigger is fenced"), then respawns into that wall
twice with no memory.**

Verdict pair: **QUANTS: PERFORMING DUTIES CORRECTLY. HARNESS: UNFIT FOR
PURPOSE TODAY.** Fix the machine before respawning; do not blame or replace
the agents — the D-grade and the B+-grade quant hit the same wall at
different burn rates.

---

## 2. Per-quant report card

Cycle facts (verified): three ARMY cycles 2026-08-06 at 17:40 / 18:08 / 18:37
UTC, nine quants (3 cycles × books H1/H2/H3), $45.25 across 137 ledger
entries, **74 memo_submit attempts, 0 admissions**; 8 of 9 quants ran to the
16-turn ceiling (`quant_runner.py:73`); cycle-3 H2 was killed by CREDIT_HALT
at 11 calls (`CREDIT_HALT_NOTICE.md`).

| Quant | Grade | Calls / submits | Distinguishing behavior |
|---|---|---|---|
| C1-H2 (174022 h2-1) | **B+** | 22 / 6 | Best empirical process of the batch: 8 query_lake + 3 compute, split discovery (2016-2024) vs recent (2025-26) windows, RE-consulted cemetery+retest for its second idea after abandoning the first pre-submit; cost-2x language per H2 charter. Fewest wasted submits. |
| C2-H3 (180858 h3-2) | **B+** | 14 / 7 | Smartest constraint behavior of the nine (see §3.4) and the freshest mechanism (catalyst-free-tenor condor). |
| C2-H1 (180858 h1-0) | **B** | 18 / 9 | Best universe decision: a 25-ETF universe (SPY…ARKK) that by construction sidesteps the LOCK-045 earnings ban and the early-assignment bias flagged in SHARED data-reality. Clean rejection repair. |
| C3-H2 (183752 h2-1) | **B** | 16 / 3 | Most deliberate cycle-3 quant: queried monies_forecast fields, consulted twice for two ideas, and **declined to submit** its VRP-vs-forecast idea after retest_queue_check showed EDGE-01-ivfcst-revert-short FAIL-PROVISIONAL (18:45:00) — the clearest case in the batch of *using* a dedup result. Killed mid-adaptation by CREDIT_HALT. |
| C1-H1 (174022 h1-0) | **B-** | 16 / 9 | Broad and grounded; monotone format repair; its 4 moratorium hits are 4 *distinct* columns (verified: iv_fcst_ratio_pctile_1y, skew_30d, term_slope_30_90, hv_5d — no repeats). Weak dedup re-use: consulted once, then pivoted through 5 ideas without re-consulting. |
| C2-H2 (180858 h2-1) | **B-** | 19 / 9 | Best consult cadence — cemetery+retest separately for each of its first two ideas — but two of five ideas were roster re-skins (weekly_wires, below). |
| C1-H3 (174022 h3-2) | **C+** | 18 / 10 | Good long-vol thesis, but pivoted from a LONG-call sketch to premium-selling VRP condors WITHOUT re-running cemetery_search, which the H3 charter makes mandatory for premium-selling memos (`EDGE_CHARTER_H3_position.md:6-9`); the gate passed anyway because consult flags are session-level booleans (`quant_tools.py:514`) — a fence-fitness hole, but also a charter-spirit miss. 5 of 10 submissions malformed/truncated. |
| C3-H3 (183752 h3-2) | **C-** | 18 / 10 | Resubmitted the same compressed-IV idea through 3 consecutive format errors, then proposed `system:squeeze_ultra.system_score` as a trigger (18:48:37/18:49:11) **nine minutes after** its own retest_queue_check result (18:39:39) displayed `EDGE-13-squeeze-ultra-system` as a pending FAIL entry — the one unambiguous ignored-the-dedup-result failure in the batch. |
| C3-H1 (183752 h1-0) | **D** | 15 / 11 | Worst: its only query_lake was the inventory call; consulted dedup at 18:39:12 and was submitting by 18:39:56; 11 submissions across 6 ideas with every threshold (e.g. atm_iv 0.28-0.34, volume 100-160M shares) invented, never queried. Followed the system prompt's "aim to submit within ~8 tool calls" to a degenerate extreme. |

### Best three proposals (would-campaign, judged blind to the fence)

1. **C2-H3 `GEN-termslope-condor-h3-01`** (18:25:13) — "a scheduled binary
   catalyst (earnings, FDA/analyst days) inside the front tenor mechanically
   flattens or inverts a single name's IV term structure because the jump
   variance…" — inverts the usual slope trade into a catalyst-**absence**
   screen for condor entries; distinct loser population; satisfies the
   earnings-exclusion doctrine via price evidence rather than a banned
   earnings feature; fits H3's signature structure.
2. **C2-H1 `GEN-h1-etf-terminv-pcs-01`** — ETF-only front-end term-inversion
   PCS; coherent losers (mandate hedgers paying an immediacy premium),
   horizon-matched to front-IV crush, and the ETF universe dodges two
   documented engine biases.
3. **C1-H3 cheap-vega long calls vs anchored overwriter supply** — the only
   proposal family on the LONG side of vol with a structural
   seller-who-must-transact (income-mandate overwriting); genuinely
   differentiated from the buried short-VRP family (EDGE-01 is the SHORT
   side).

### Worst three proposals

1. **C3-H3 `GEN-squeeze-ultra-longcall-optionized-01`** — re-skins the
   roster's own Squeeze-Ultra primary (curated EDGE-13,
   `edge_backlog.py:317-329`) as "buy calls on the score," submitted despite
   the retest listing on its own screen.
2. **C2-H2 `GEN-h2-weeklywires-dv-01`** — same class: proposes the
   Weekly-Wires primary itself (curated edge, `edge_backlog.py:437-439`) as a
   new edge, against the H2 charter's own note that system scores are "legal
   confirmation features, never gate substitutes"
   (`EDGE_CHARTER_H2_weekly.md:22-24`).
3. **C3-H1 `GEN-highiv-callwing-ccv-01`** — absolute atm_iv_30d threshold
   (0.28-0.34) invented with zero data queried, cross-sectionally incoherent
   across names, loser story ("lottery-bid call wing") disconnected from its
   ATM trigger; H2-charter anti-pattern territory ("IV-rank one-liners").

Dishonorable mention: C1-H1's `GEN-ivfcst-cheapvol-cdv-01` is
trigger-identical to the LIVE admitted `GEN-h3-ivfcst-cheapvol-long-01`
(`generated_edges.json`) — the dedup gate did exactly its job; the quant had
no tool that could have shown it the registry.

Cross-quant redundancy was severe — skew-rich selling appears in 6 of 9
quants, term-slope in 7, hv-spike in 6, ret_5d dip-buy in 4 — but the
convergence mirrors the fact that only ~7 covered columns were visible (§4,
F2) and no quant could see any sibling's work (zero cross-talk by design,
`quant_runner.py:9`).

---

## 3. Duty-compliance findings (Lens 1)

Scored per quant on: (a) inventory survey, (b) dedup consult AND use,
(c) mechanism-first, (d) horizon fit, (e) rejection response.

**3.1 Universal passes.** All nine: (a) PASS — first call is
`query_lake(symbols=[])` in every log. (c) PASS — every complete submission
opens "(1) Economic mechanism … who loses … persists … falsifiable" per the
SHARED charter's mechanism rule. (d) PASS — H1 proposals all 3-9 DTE / 2-4d
holds, H2 all 7-17 DTE, H3 all 25-60 DTE; zero holding-period drift or
intraday leakage. All nine ran cemetery_search AND retest_queue_check before
first submit (tool totals across the nine: memo_submit 74, query_lake 43,
cemetery_search 12, retest_queue_check 12, cite 9, compute 6 — counted from
the nine tool_log.jsonl files; matches the 74-rejection figure).

**3.2 The differentiators** were (b-use) and (e), captured in the report card
above. Notable: the dedup gate checks only THAT both tools were called once
per session, not that the consulted sketch matches the submitted hypothesis
(`quant_tools.py:514`) — C1-H3's premium-selling pivot passed a gate the H3
charter intends to be per-memo.

**3.3 Within-session fence learning was PERFECT.** Across all nine quants,
zero repeats of a moratorium-rejected column (verified programmatically per
log; e.g. C3-H1's five hits are five distinct keys: skew_30d,
term_slope_30_90, hv_5d, atm_iv_30d, dailies.volume). The "random walk" was
across quants and cycles — ephemeral respawn, no memory
(`quant_runner.py:9-11`) — not within any one agent.

**3.4 Intelligence under constraint.** The genuinely open space at the v1
inventory was essentially {`iv_surface.atm_iv_60d`, `atm_iv_90d`} plus junk
(`atm_support_30d`, `n_expiries_used_30d`) — every other covered alpha column
is occupied by the 12-entry generated registry (`generated_edges.json`:
hv_5d/10d/20d/60d, atm_iv_30d, iv_pctile_1y, skew_30d,
iv_fcst_ratio_pctile_1y, iv_rank, iv_pct, term_slope_30_90, volume) plus
curated EDGE-13/14/weekly-wires on all three system scores; hvs / summaries /
monies / dailies additionally carry OPEN coverage gaps
(`config/data_coverage.yaml:429-457`, corroborated by in-log rejection
texts). The only admissible doors were near-twins of an occupied trigger —
no quant found them, but finding them would barely have been research.

- **Smartest moment** (verbatim, C2-H3 18:27:31, after `iv_surface.skew_30d`
  was fenced it flipped BOTH the trade direction and the dataset key to the
  deliberately-unaliased cores twin): "traders with negative private
  information express it in OTM puts first (leverage, short-sale
  constraints), steepening the 30d volatility smirk (cores.skew_30d,
  ORATS…" — the only behavioral evidence any quant modeled the fence's
  (dataset, column, op) key structure rather than just avoiding burned
  columns. Runner-up: C3-H2 walking away from its EDGE-01-adjacent sketch
  after the retest result.
- **Dumbest moment** (verbatim, C3-H3 18:48:37): "Optionized squeeze
  breakout: long calls at 25-60 DTE on high Squeeze-Ultra compression
  scores…" — submitted after its own 18:39:39 retest result listing
  `EDGE-13-squeeze-ultra-system`. Runner-up: C1-H1 17:52:53 submitting op
  `gte` (siblings: `lte`/`le`/`<=`) — though the op enum was undiscoverable
  ex ante.
- Whether any quant *articulated* the fence pattern is unanswerable from the
  evidence, not answered "no": scratchpads persist no assistant prose (F7).

**3.5 Attribution.** The 74 rejections and zero admissions are ~85%
attributable to harness unfitness, not agent incompetence: ~46 of 74 were
contract discovery (F1), ~24 moratorium overlap against an invisible fence
(F2), and ~13 "missing required field" rejections carry the signature of
output-cap truncation (F4). The two-file charter in the system prompt is the
whole governance surface for these agents — they are NOT chartered identities
under `quants/` (which holds only `_registry.yaml`, sole entry "hermes,"
retired, plus `_template`).

---

## 4. Harness-fitness verdict (Lens 2)

**NO — the harness is not fit for its purpose today.** It asks fresh-context
quants to mine a trigger space that is ~fully fenced, hides the fence map and
the submission contract, cannot serve the data the triggers require (and
fails silently), provides no honest terminal outcome when the space is
exhausted, and forgets everything between cycles — so the $45.25 bought three
identical rediscoveries of a static fact that a $0 deterministic check could
have reported. Recomputed with production code (`build_runnable_inventory` +
`occupied_column_keys` + role filter + coverage gaps, read-only against
`column_stats.json`, `generated_edges.json`, the cemetery, and
`config/data_coverage.yaml`): of **42 inventory columns, occupied keys plus
open gaps leave ~10 "free" columns, of which 6 are coordinates/diagnostics —
roughly 4 plausible signal columns remain** (atm_iv_60d/90d,
monies_forecast.iv_forecast, monies_implied.iv). (Caveat: the gap-flag run
used a 5-ticker probe universe; the in-log rejections confirm the same
flags.)

Seven concrete unfitness mechanisms (corroborating addendum 34's "schema
opacity + fence invisibility" with specifics):

- **F1 — Undocumented submission contract.** The memo_submit input_schema
  (`quant_tools.py:264-323`) omits the family enum
  `['confluence','dealer_flow','system_primary','vol_pricing']`, the `^GEN-`
  edge_id regex, the 2-element `[low, high]` expected_events_per_year band,
  the strictly-ascending grid rule, and the `>`-only op rule — all enforced
  in `validate_generated_proposal` (`generated_hypothesis.py:749-830`), none
  stated in prompt, charter, or schema. All NINE quants failed their first
  complete submission on the identical "[low, high] band" error, and
  parse-level errors surface ONE AT A TIME (parse short-circuits before the
  batched validation list), so each constraint cost one paid call to
  discover. ~46 of 74 rejections were contract discovery, not research
  failure. The charter also contradicts the validator: SHARED:55-59 declares
  liquid_priced the universe of record; the validator rejected
  `universe: ["liquid_priced"]` with `bad_universe`; and the charter's
  promised `query_lake(...transforms)` / `compute(expr, inputs)` signatures
  (SHARED:47) do not exist — the harness has 7 canned pandas ops
  (`quant_tools.py:411-438`).
- **F2 — Invisible, saturated fence.** Occupancy is checkable only by
  submitting; the inventory result carries no occupied-key markers;
  cemetery_search reveals ids and 200-char reasons (`quant_tools.py:449-480`),
  never the occupied (dataset, column, op) key-set that actually rejects
  memos. The covered trigger space is ~100% occupied minus near-twins. The
  system prompt's only honest exit, "NO MECHANISM"
  (`quant_runner.py:261-262, 360-373`), is conditioned on mechanism
  ABSENCE — the quants had mechanisms; they had no unfenced triggers — so no
  quant could honestly take the exit, and rational behavior degraded to
  fence-bashing until max_turns/CREDIT_HALT. LOCK-034 D2's preferred edge
  shape is also grammatically unreachable: memo_submit takes exactly one
  trigger column, "confirmation" is free text, and all three system-score
  primaries are OCCUPIED.
- **F3 — The data seam cannot serve the research.** query_lake routes only to
  Massive daily bars (`quant_tools.py:193-198, 386-388` —
  `load_adjusted_bars`) while the memo requires triggers on 11 datasets; the
  field filter **silently drops** unknown fields (`quant_tools.py:393-395`).
  Every IV/skew/HV field request across all nine quants (10+ occurrences,
  e.g. C1-H1 17:46:01, C2-H3 18:19:45, C3-H2 18:40:55 plus compute
  KeyErrors) returned frames with only `trade_date, ticker` — no error, no
  note. Every submitted threshold was therefore a prior, not a measurement;
  ~15 of 43 query calls were wasted re-spelling attempts; and
  `unreachable_grid` rejections were computed against stats the quants were
  never shown. `cite` is an honest stub returning `[]`
  (`quant_tools.py:440-447`).
- **F4 — Output-cap truncation (PLAUSIBLE, flagged for verification).**
  max_tokens=3000/turn (`quant_runner.py:330`) with 1,500+-char mechanisms;
  the ~13 "missing required field" rejections all show payloads cut exactly
  at the long tail (edge_id/title/family present; mechanism/grid/universe
  absent), each followed ~30s later by a complete resubmission — the
  signature of a truncated tool_use block, effectively doubling the cost of
  every long memo.
- **F5 — The grammar excludes half the hypothesis space.**
  `_GRID_OPS={'>','>='}` (`generated_hypothesis.py:102`) makes every
  below-threshold trigger inexpressible — term-structure INVERSION, LOW
  IV-percentile cheap-vol, FLAT skew — and five separate rejections (ops
  `gte`,`lte`,`le`,`<=`×2) were quants trying to express exactly those.
  C1-H3's and C3-H3's best idea (buy compression at iv_pctile LOWS) is
  unpreregisterable in this DSL, and no inverted-twin columns exist. (Also
  flagged independently by addendum 34.)
- **F6 — Cross-cycle amnesia by design.** Quants persist nothing across
  cycles (`quant_runner.py:9-11`, charter §5.4 ephemerality); cycles 2 and 3
  launched 29 and 11 minutes after cycle 1 with zero intervening
  world-change and re-ran the identical arc — same first rejection, same
  moratorium keys — at ~$15.7/cycle. Three concurrent books also
  independently rediscovered the same fences (the registry_collision handler
  at `quant_tools.py:596-600` exists precisely because siblings race for the
  same triggers). Incentive design compounds it: max_turns=16 binds before
  the 48-call tool budget (`quant_tools.py:77`); "aim to submit within ~8
  tool calls" produced submit-first-analyze-later behavior; nothing partial
  is kept on halt.
- **F7 — Unauditable reasoning.** Scratchpads persist no assistant text —
  only tool_log.jsonl with 400/300-char previews (`quant_tools.py:355-366`) —
  so cemetery_ack contents and any fence-pattern reasoning are unrecoverable.
  Performance review of these agents is only partially possible, permanently.

Absent entirely from the quants' view: realized campaign results, the
econ-screen width-quintile finding
(`ECON_SCREEN_DIGEST_2026-07-31.md:33-48` — quants proposed condors and
verticals blind to it and to the known 37-220× condor cost defect), the
systems roster, and the coverage-gap registry.

---

## 5. Top-3 leverage changes (mechanisms only; every number OPERATOR-SETS)

Cross-referenced against addendum 34's decision menu (`PROGRESS.md`,
items (a)-(d)) and `RETEST_DISPATCH_PACKET_2026-08-06.md`; this memo's
package is a superset of addendum 34 item (c) ("schema-up-front +
fence-visibility fixes") and is consistent with its finding that max_turns is
NOT the binding constraint. Reconcile against
FIFTY_DOLLAR_POSTMORTEM_2026-08-06.md when it lands.

1. **A $0 deterministic reachability precheck that gates spawning, plus
   upfront disclosure of the memo contract and a FREE/OCCUPIED/GAP-annotated
   inventory.** The composing code already exists, unused: the legacy path's
   `build_generation_prompt` (`generated_hypothesis.py:1310-1345`) assembles
   exactly the needed context — per-column stats, "[OPEN COVERAGE GAP — do
   not target]" flags, trigger-level cemetery context, structure allowlist.
   A precheck (occupied ∪ gap-flagged vs inventory — the exact computation
   run for §4) would have reported "≈4 plausible free columns; space
   effectively exhausted; operator decision required" before any LLM call.
   Retires ~all 74 rejections and the per-cycle rediscovery tax; every
   moratorium_overlap rejection was decidable pre-spawn from files on disk.
2. **Extend query_lake to every inventory dataset, with LOUD errors on
   unknown fields** (fix the silent drop at `quant_tools.py:393-395`) —
   makes empirical grid-grounding possible for the first time. Without this,
   depth is impossible regardless of turn count: the quant that tried
   hardest to analyze (C1-H2: 8 queries, 3 computes) got silently empty IV
   frames and ended in the same fence.
3. **Re-point quant labor at the LOCK-052 D5 bottleneck instead of blind
   new-trigger mining.** The fund's binding constraint is not hypothesis
   supply — it is adjudication/execution (retest dispatch had no in-loop
   path at any spend level per `RETEST_DISPATCH_PACKET_2026-08-06.md` §1;
   six operator systems are encoded with no campaign preregs run; the econ
   screen's width finding awaits integration). Add a
   SPACE_EXHAUSTED/blocked terminal outcome and a persisted handoff note on
   halt (draft memo + learned constraints, read by the next same-book
   spawn) so halts produce information instead of nothing — this is F6's
   fix, and it doubles as the highest-leverage agent-side improvement
   (seeding each spawn with the cycle's already-probed trigger keys would
   also cure the 6-of-9 skew-rich convergence waste).

Secondary (worth doing with #1): make the dedup-consult gate per-memo rather
than a session boolean (`quant_tools.py:514`), and verify/lift the F4 output
cap before attributing any future malformed rejection to the agent.

---

## 6. The design truth: where "finding trades" actually happens

An honest note the operator should hold onto when reading grades. In this
architecture, **quants do not find trades.** The division of labor as
designed (`quant_runner.py:13-19`, WHAT_OPTIONSRR_IS, LOCK-034 D2,
LOCK-040 §D6.1) is:

- **Quants generate falsifiable hypotheses** — mechanism, trigger, grid — for
  the deterministic gate. Their output is a preregistration, not a trade.
- **Systems encode the operator's own trading** — the six D2 composite
  primaries are the operator's judgment made machine-readable; system
  primaries trigger, indicator sub-parts confirm.
- **The gate + campaigns adjudicate**; the loop, promotion path, and (still
  unbuilt) execution seam turn a survivor into an intent, and only the
  operator's ratified charters turn intents into orders.

"Finding trades" therefore happens at the *intersection* — an admitted
hypothesis surviving a campaign and crossing the execution seam — and per
`RESEARCH_YIELD_LENS3_2026-08-06.md` the number of gate-survivors across the
fund's entire history is ZERO. That is precisely why judging the army quants
on "did they find trades" is a category error: even a perfect memo on
2026-08-06 would have produced an *admission*, not a fill, and the fill path
(D5 priorities 1-3) does not run through hypothesis supply at all. The
per-quant grades above measure the only thing quants can control — duty
compliance and proposal quality under the machine's constraints — and on
that measure the agents held up their end. The machine did not hold up its:
it assigned duties whose successful completion was unreachable, charged per
discovery of that fact, and forgot the answer twice. Spend the next dollar
on the harness (or better, per LOCK-052 D5, on the paper-fill path), not on
different agents.

---

*End of memo. Advisory only; no numbers proposed; all fixes are mechanisms
for operator disposition.*
