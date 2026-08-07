# SYSTEM PREREG DRAFTS — TOS engine line (2026-08-06)

**Status:** DRAFT-PROPOSALS. These five packages bind NOTHING. Per the
git-order discipline the template itself carries ("Committed FIRST, before
the campaign runs" — `git show f7de4f0:optionsr_logs/research/prereg/
PREREG-CAMP-6b6a0dc05fcd4eca.md`), the REAL prereg for each campaign is
committed by the dispatcher/army path at campaign time, after the operator
ratifies the blanks below. Committing a prereg and queuing a campaign are
operator acts (operator context 2026-08-06; tenx etching header items 8-9,
`feature_registry/strategy_charter_v2/H2/tenx.yaml:160-169`).

**Cross-check:** independently verified 2026-08-06 (late) by a read-only
verifier — every non-OPERATOR-SETS number in all five Params dicts traced
to its pinned etching / sitting ruling (PROGRESS SESSION-26 add. 10/11/29)
/ backlog seed; the `system:<id>` dataset convention confirmed against
`sleeves/registry.py` + `campaign_runner.py` routing + the EDGE-13 re-key
text; all five ids confirmed live in `SYSTEM_SCORES`; RUNNABLE/BLOCKED
verdicts confirmed. Four stale line-cites corrected in place, marked
[VERIFIER]; no number required demotion to OPERATOR-SETS.

**Template:** the committed GEN prereg format (PREREG-CAMP-6b6a0dc05fcd4eca,
commit f7de4f0) — header block, Mechanism (4-part), Params dict. Each package
adds the Readiness+Data, Blockers, and Ceremony sections this memo was
tasked to state per system.

**Scope:** the five never-or-barely-campaigned TOS engine systems —
weekly_wires, true_momentum, monster_momo, tenx, raf_full. `squeeze_ultra`
is EXCLUDED: it rides the EDGE-13 retest path
(`optionsr_logs/research/retest_queue.md` EDGE-13 entry as re-keyed by
`optionsr_logs/decisions/LOCK-052_amendment_001_edge13_retest_rekey.md`),
parked on the open strikes gap `orats-strikes-pause-tail-2025-05-06`
(`config/data_coverage.yaml:546-559`).

**Dataset convention (all five):** system scores surface to campaigns as a
first-class dataset — `EdgeSpec.dataset = "system:<system_id>"` routes the
runner's trigger build through the system-score registry instead of the
ORATS lake (`src/optionsr/sleeves/registry.py:10-12,41`); scores are
"computed from the indicator layer on Massive bars"
(`src/optionsr/sleeves/registry.py:7`). Precedent: the EDGE-13 re-key —
"the campaign's trigger consumes system:squeeze_ultra scores computed from
Massive adjusted bars" (`optionsr_logs/research/retest_queue.md:74`;
LOCK-052 amendment 001 D1). All five ids are registered in `SYSTEM_SCORES`
(`src/optionsr/sleeves/registry.py:162-169`), so `system:<id>` resolves for
each. The sim leg prices ORATS strikes chains with raw-bars settlement
spots (the same D1-verified substrate pair: `strikes` + `bars`).

**Shared coverage picture** (`config/data_coverage.yaml`, verified this
memo):

- `bars`: 2016-07-05 → 2026-07-02 (`:116-117` [VERIFIER: was :117-118]); only open gap is the
  PERMANENT pre-2016-07-05 vendor floor `massive-bars-vendor-floor`
  (`:565-576`) — bars-consuming windows must start on/after 2016-07-05.
- `strikes`: 2007-01-03 → 2026-06-24 (`:132-133` [VERIFIER: was :133-134]); open gap
  `orats-strikes-pause-tail-2025-05-06` (2025-05-01..2025-06-30, all
  tickers, plus 21 truncated-zip days inside 2024-07-01..2025-06-30 per
  `config/truncated_strike_days.txt`) (`:546-559`). Operator ruling
  2026-08-06 (Path A): the operator re-downloads the truncated strike zips
  themselves; the gap closes on that re-mirror + transcode.
- Consequence for ALL five drafts: RUNNABLE for any campaign window that
  avoids 2025-05-01..2025-06-30 (window selection is itself an OPERATOR
  choice at prereg time); a window overlapping the open strikes gap
  fail-closes honestly (`window_covered` is fail-closed —
  `src/optionsr/agents/research/data_coverage.py:293-296` per LOCK-052
  am-001 D2).

**Shared OPERATOR-SETS blanks (every draft):**

- `sample_target` — OPERATOR-SETS. References only: the GEN precedent used
  800 (PREREG-CAMP-6b6a0dc05fcd4eca Params `'sample_target': 800`); the
  system backlog seeds carry the ≥25 floor convention (`EdgeSpec.sample_target
  = 25` default, `src/optionsr/agents/research/edge_backlog.py:127`;
  EDGE-14/15 entries print 25 in `optionsr_logs/research/EDGE_BACKLOG.md`).
- `universe` — OPERATOR-SETS. Proposed default where the etching states one:
  ALL FIVE etchings rule `universe_policy: liquid_chain`
  (SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10) — the constitutional
  research universe, chain-bearing per the strikes coverage manifest AND
  liquid_priced, resolved by the campaign runner at discovery-window end.
  No explicit ticker list survives in any of the five etchings (the deck
  scan filters are superseded by policy doctrine).
- Campaign discovery/OOS windows — OPERATOR-SETS (constrained by the
  coverage picture above; the 1-year confirmatory window is itself UNDER
  REVIEW, LOCK-052 D4.5 — no draft here resolves it).
- `config/costs.yaml` sha256 — stamped by the dispatcher at real-prereg
  commit time (LOCK-005 line of the template), not here.

**Adjudication caveat (all five):** LOCK-052 D4.5 keeps the four-metric
ship rule and the gate's question UNDER REVIEW; addendum 18 inserted an
operator checkpoint before any new campaign adjudication. These drafts
propose measurement, not the bar.

**Ordering below = readiness, cleanest first:**
1. weekly_wires (fully ruled seed, pinned, RUNNABLE)
2. true_momentum (sitting-ruled seed grid, re-pinned, RUNNABLE)
3. monster_momo (sitting-ruled DTE bands; DELTAS still OPERATOR-SETS)
4. tenx (encoded + pinned; book H2-vs-H3 pending + seed numbers pending)
5. raf_full (BLOCKED-BY the pending RAF Pro deck audit)

---

## 1. PREREG DRAFT — weekly_wires (Weekly-Wires-L1L2, H2)

**Draft status:** DRAFT-PROPOSAL (binds nothing)
**Hypothesis / Sleeve / Edge:** EDGE-15-weekly-wires-system (existing
backlog id, `optionsr_logs/research/EDGE_BACKLOG.md:130`)
**Etching:** `feature_registry/strategy_charter_v2/H2/weekly_wires.yaml`
(amended 53417b6, re-pinned bc90704 — LOCK-023/am-004)
**Book:** H2 (etching `:19`; registry `src/optionsr/sleeves/registry.py:165`)

### Mechanism (4-part draft)

(1) *Economic mechanism:* completed-period statistical levels (weekly/
monthly Quant-Pivot L1/L2) are focal points — dip-buyers, systematic
rebalancers, and market-maker inventory mean-reversion supply bounce demand
at FIRST tests, while short-dated put premium is bid by hedgers paying up
for protection exactly there; selling the deck's ATM put credit spread at
the first test above the weekly 21 EMA monetizes that fear premium with
defined risk (etching mechanism block `:99-110`; deck s71 delta template,
ATM + DTE pins s124/s127/s132/s135).
(2) *Who loses and why they transact anyway:* protection buyers under
drawdown pressure and late capitulating sellers — both transacting for
constraint, not expectancy (etching `:104-106`).
(3) *Persistence:* level-test fear recurs every completed period, and
bearing the residual gap risk below the level requires capital and stomach
(etching `:106-108`).
(4) *Falsifiable prediction:* across ≥ 30 first-test events, post-cost mean
P&L ≤ 0, or returns indistinguishable from random-day same-structure
entries, falsifies it (etching `:108-110`).

**Deck-honesty flag:** the JC Weekly Wires deck (March 2022) teaches the
level test, the delta template, and the exits — it does NOT itself narrate
parts (2)-(3); the who-loses/persistence text is drafted inference etched
2026-06-12, not deck-taught economics.

### Params (proposed; OPERATOR-SETS marked)

```python
{'edge_id': 'EDGE-15-weekly-wires-system',
 'family': 'system_primary',
 'readiness': 'runnable',
 'dataset': 'system:weekly_wires',            # registry.py:165
 'trigger_column': 'system_score',
 'trigger_op': '>',
 'trigger_threshold': None,
 'trigger_threshold_grid': [50, 55, 60, 65, 70],   # etched grid, n_study=5 (etching :57)
 'trigger': 'system:weekly_wires.system_score > grid[50,55,60,65,70]',
 'structure': 'put_credit_vertical',          # primary (etching :86-88)
 'short_delta': 0.50,                         # RULED 2026-08-02 (add.10, deck s71: SELL D50)
 'long_delta': 0.30,                          # RULED 2026-08-02 (add.10, deck s71: BUY D30)
 'target_dte': 21,                            # RULED 2026-08-02 (add.11 RULING 1: "Ill confirm your proposal")
 'target_dte_low': 15, 'target_dte_high': 30, # deck band s127 (amendment 53417b6)
 'expected_events_per_year': [30, 120],       # etched declared band (etching :23)
 'sample_target': None,                       # OPERATOR-SETS (GEN precedent 800; backlog seed 25)
 'universe': None,                            # OPERATOR-SETS; proposed default: liquid_chain policy (etching :42)
 'book': 'H2',
 'stops': 'Deck: GTC buyback at 80% max profit, out by Wednesday of expiry '
          'week, never hold to expiration — DOCUMENTED ONLY; the v1 campaign '
          'prices the wired sim hold-to-expiry intrinsic settlement '
          '(etching exit_policy :90-96).'}
```

### Readiness + Data

Consumes: `system:weekly_wires` scores (Massive bars via `sleeves/_bars.py`)
for the trigger; ORATS `strikes` chains + raw `bars` settlement spots for
the put_credit_vertical sim. Coverage: RUNNABLE on windows inside
bars 2016-07-05..2026-07-02 ∩ strikes ..2026-06-24 that avoid the open
strikes gap 2025-05-01..2025-06-30 (+ truncated-zip days). **RUNNABLE.**

### Blockers

Clean, with one execution note: commit 53417b6 realigned the etching,
`sleeves/H2/weekly_wires/spec.yaml`, and the EDGE_BACKLOG.md entry, but the
in-code EDGE-15 EdgeSpec seed (`src/optionsr/agents/research/
edge_backlog.py:472-476`) still carries the SUPERSEDED
`long_delta=0.15 / short_delta=0.30 / target_dte=10 [7,14]`. The real
prereg/dispatch must carry the RULED values above — the code seed needs
realignment (ordinary PR) before any dispatch that reads it.

### Ceremony

Operator: (a) sets `sample_target`, universe confirmation, and the campaign
windows; (b) directs the code-seed realignment PR; (c) then the dispatcher
(the `run_retest_campaign.py`-style driver / army path — addendum 35
precedent: prereg committed FIRST, a22854b) commits the real prereg and
runs the campaign. This draft binds nothing.

---

## 2. PREREG DRAFT — true_momentum (TMS Pro, H3)

**Draft status:** DRAFT-PROPOSAL (binds nothing)
**Hypothesis / Sleeve / Edge:** no backlog entry exists (etching header
item 4, `feature_registry/strategy_charter_v2/H3/true_momentum.yaml:67-68`)
— edge_id assigned at dispatch (OPERATOR act).
**Etching:** `H3/true_momentum.yaml`, amended + re-pinned 22441f93… at the
2026-08-06 ratification sitting round 3 (PROGRESS SESSION-26 addendum 29).
**Book:** H3 (etching `:76`; registry `registry.py:166`)

### Mechanism (4-part draft)

(1) *Economic mechanism:* multi-factor trend/momentum alignment (MA-grid
structure, leak-free weekly higher-TF momentum, thrust state, ATR side,
MACD sign — the deck's own composite) marks names where systematic
trend-following and re-leveraging flows are already engaged; the entry zone
times the fill to a pullback into the 10/20 EMA "price mean" (deck slides
12, 26), the band where those flows re-accumulate, rather than chasing
extension (etching `:154-160`).
(2) *Who loses:* mean-reversion sellers fading a confirmed multi-factor
trend and late breakout-chasers paying up outside the zone — mandate/
behavioral transactions (etching `:160-163`).
(3) *Persistence:* pullback fear inside uptrends recurs every cycle; buying
the mean of a trending name is psychologically hard exactly when the
composite is strongest (etching `:163-165`).
(4) *Falsifiable prediction:* across ≥ 30 triggered events, post-cost mean
P&L of the pre-registered structure ≤ 0, or indistinguishable from
unconditioned same-structure entries, falsifies the edge (etching
`:166-168`).

**Deck-honesty flag:** the TMS Pro deck (2026-05-16) teaches the composite,
the zones, and the exits; parts (2)-(3) are drafted inference — the deck
gives no counterparty or persistence economics.

### Params (proposed; OPERATOR-SETS marked)

```python
{'edge_id': None,                             # OPERATOR-SETS at dispatch (no backlog entry yet)
 'family': 'system_primary',
 'readiness': 'runnable',
 'dataset': 'system:true_momentum',           # registry.py:166
 'trigger_column': 'system_score',
 'trigger_op': '>=',
 'trigger_threshold': None,
 'trigger_threshold_grid': [75, 95],          # the study's OWN two band bounds, n_study=2 (etching :100-115)
 'trigger': 'system:true_momentum.system_score >= grid[75, 95]',
 'structure': 'long_call',                    # primary (etching :131-134; deck slides 121/123)
 'long_delta': 0.70,                          # deck-pinned D70 (slide 123; etching :119-120)
 'target_dte_grid': [45, 21],                 # RULED 2026-08-06 sitting round 3: BOTH deck-printed
                                              # DTEs seed the prereg grid as grid points (etching :46-48)
 'expected_events_per_year': 'DEFER-TO-REALIZED',  # RULED 2026-08-06 round 3 (etching :43-46):
                                              # band set from the first post-lift campaign's realized events/yr
 'sample_target': None,                       # OPERATOR-SETS (GEN precedent 800; backlog convention 25)
 'universe': None,                            # OPERATOR-SETS; proposed default: liquid_chain policy (etching :95)
 'book': 'H3',
 'stops': 'Deck: setup-invalidation primary exit, ATR trailing stop '
          '(modified/10/3.1 EXP), swing/fib targets — DOCUMENTED ONLY; the '
          'v1 campaign uses the wired sim hold/exit semantics (etching '
          'exit_policy :136-150).'}
```

Multiplicity note: the DTE grid ruling adds a second grid axis (2 thresholds
× 2 DTE points). How the campaign counts n_study across the combined family
(4 cells vs 2 with paired DTE) follows the campaign runner's BH-FDR family
convention — dispatcher states it explicitly in the real prereg; the
aggregation mode is a D4.5 under-review surface, not resolvable here.

### Readiness + Data

Consumes `system:true_momentum` scores (Massive bars) + strikes chains +
raw-bars settlement for the long_call sim. Same shared coverage picture:
**RUNNABLE** on windows avoiding the open strikes gap.

### Blockers

Clean. Etching amended + re-pinned at the 2026-08-06 sitting (drift gate
161/161 green, addendum 29); events band ruled DEFER-TO-REALIZED; both DTE
grid points ruled. Remaining blanks are ordinary prereg-time operator
numbers (sample_target, universe, windows, edge_id).

### Ceremony

Operator: assign edge_id + set sample_target/universe/windows → dispatcher
commits the real prereg FIRST, then runs. Bear-side mirror stays a future
variant (etching `:40`); not drafted here.

---

## 3. PREREG DRAFT — monster_momo (Monster MOMO, H1)

**Draft status:** DRAFT-PROPOSAL (binds nothing)
**Hypothesis / Sleeve / Edge:** no backlog entry (etching header item 8,
`feature_registry/strategy_charter_v2/H1/monster_momo.yaml:110-111`) —
edge_id assigned at dispatch.
**Etching:** `H1/monster_momo.yaml`, amended + re-pinned 8df95b03… at the
2026-08-06 sitting round 2 (addendum 29).
**Book:** H1 (etching `:114`; registry `registry.py:167`)

### Mechanism (4-part draft)

(1) *Economic mechanism:* volume-confirmed range-expansion continuation —
the daily scan fires only when price pierced the 20-day/2-sigma band within
the last 5 sessions AND volume runs above its 50-day average AND the MACD
histogram confirms direction (operative ThinkScript §4:361): a name where
directional flow is strong enough to expand the daily distribution on
participation, not drift; scarcity ("rare — pay attention", slides 20/23)
concentrates the sample in genuine expansion regimes (etching `:185-194`).
(2) *Who loses:* mean-reversion sellers fading volume-confirmed expansion
and late chasers paying up outside the pullback zone (etching `:195-198`).
(3) *Persistence:* fading fresh expansion is the psychologically comfortable
trade exactly when continuation odds are best (etching `:198-200`).
(4) *Falsifiable prediction:* across ≥ 30 triggered events, post-cost mean
P&L of the pre-registered structure ≤ 0, or indistinguishable from
unconditioned same-structure entries, falsifies the edge (etching
`:200-202`).

**Deck-honesty flag:** the Monster MOMO deck (2025-06-07) supplies the scan
mechanics and the "rare" scarcity claim; parts (2)-(3) are drafted
inference — the deck gives no who-loses/persistence economics.

### Params (proposed; OPERATOR-SETS marked)

```python
{'edge_id': None,                             # OPERATOR-SETS at dispatch
 'family': 'system_primary',
 'readiness': 'runnable',
 'dataset': 'system:monster_momo',            # registry.py:167
 'trigger_column': 'system_score',
 'trigger_op': '>=',
 'trigger_threshold': 1,                      # indicator function's own value, n_study=1 (etching :140-150)
 'trigger': 'system:monster_momo.system_score >= 1 (daily BuyScan indicator; '
            'RULED 2026-08-06 round 2: PRIMARY = SCAN BOOLEAN ALONE — '
            'ema8_above_rising stays D2 confirmation)',
 'structure': 'debit_vertical',               # primary, swing lane (etching :163-165)
 'target_dte_band_swing': '2-10 trading days',   # RULED 2026-08-06 round 2: deck bands adopted
                                                 # verbatim (etching :84-86; slides 61/63-64)
 'target_dte_reversal': '~8 DTE',                # ruled with it (unchartered reversal lane — reference only)
 'long_delta': None, 'short_delta': None,     # OPERATOR-SETS at this prereg — deltas are never printed
                                              # in the deck; RULED deferred "to the campaign prereg grid"
                                              # (etching :85-86)
 'entry_price_convention': 'close-of-trigger-day',  # RULED 2026-08-06 round 2 (add.29): the campaign sim
                                              # must honor same-close fill explicitly, no silent t+1 remap
 'expected_events_per_year': 'DEFER-TO-REALIZED',   # RULED 2026-08-06 round 2 (add.29)
 'sample_target': None,                       # OPERATOR-SETS (GEN precedent 800; backlog convention 25)
 'universe': None,                            # OPERATOR-SETS; proposed default: liquid_chain policy (etching :135)
 'book': 'H1',
 'stops': 'Deck: reversal arrow = exit, 21-EMA trail, pause-vs-exit logic — '
          'DOCUMENTED ONLY; v1 campaign uses the wired sim hold/exit '
          'semantics (etching exit_policy :167-181).'}
```

### Readiness + Data

Consumes `system:monster_momo` scores (Massive bars) + strikes + raw bars
for the debit_vertical sim. Same shared picture: **RUNNABLE** on windows
avoiding the open strikes gap — CONDITIONAL on the operator's delta numbers
landing at prereg time (the sim needs concrete seed deltas to price).

### Blockers

No hard blocker. Open prereg-time items: (a) DELTAS = OPERATOR-SETS (the
one seed number the sitting deliberately deferred to the prereg grid);
(b) etching items 4-5 remain pending for prereg time (FibPocket anchor
parameterization; slide-68 reversal-window cutoff) — both are confirmation-
surface knobs, not trigger blockers; (c) the close-of-trigger-day fill
convention must be explicitly honored by the campaign sim (ruled, add.29) —
dispatcher verifies the sim's fill timing before running.

### Ceremony

Operator: assign edge_id; set the delta grid, sample_target, universe,
windows → dispatcher commits the real prereg FIRST (with the ruled
close-of-trigger-day convention stated), then runs. The reversal-entry lane
and SellScan mirror stay unchartered families (etching LANES `:49-56`).

---

## 4. PREREG DRAFT — tenx (10x Trade Formula, H2*)

**Draft status:** DRAFT-PROPOSAL (binds nothing). *Book flagged AMBIGUOUS —
see Blockers.
**Hypothesis / Sleeve / Edge:** no backlog entry (etching item 9,
`feature_registry/strategy_charter_v2/H2/tenx.yaml:167-169`); prereg was
blocked until the third-bar re-encode was ratified — the re-pin + the 11/12
confirmations landed at the 2026-08-06 sitting round 1 (addendum 29:
"tenx third-bar etching RE-PINNED (2aa8ecc3…) + conventions 11/12
CONFIRMED"), so drafting is now in order; dispatch remains operator-gated.
**Etching:** `H2/tenx.yaml` (third-bar re-encode 2026-08-04, pinned).
**Book:** H2 per etching `:192` and registry `registry.py:168` — pending
operator confirmation (item 6).

### Mechanism (4-part draft)

(1) *Economic mechanism:* directional-control regime change, held for three
bars, confirmed by swing-structure failure — the streak starts when
directional control changes hands with trend strength present (DI+/DI-
dominance flip while ADX > 20, §6:421-422; "whoever is on top is in
control", s.34); the trigger demands control HOLD for three consecutive
bars (the operator's 2026-08-04 third-bar amendment — two bars of
persistence filter one-bar head-fakes), and the most recent HOLB/LOHB
swing-extreme break must already point the same way at the trigger bar
(etching `:271-286`). The deck's own evidence claim: breakouts on yellow
bars "will generally fail" while red/green bars push through S/R
(s.40-41; etching `:286-288`).
(2) *Who loses:* chop-faders shorting fresh directional control exactly
when it has persisted past the head-fake window, and late chasers buying
standing green bars instead of young streaks (etching `:288-292`).
(3) *Persistence:* acting on bar #3 — buying a name that three days ago was
yellow/red — is psychologically hard while the turn remains unconfirmed by
price distance (etching `:292-294`).
(4) *Falsifiable prediction:* across ≥ 30 triggered events, post-cost mean
P&L of the pre-registered structure ≤ 0, or indistinguishable from
unconditioned same-structure entries, falsifies the edge (etching
`:294-297`).

**Deck-honesty flag:** the 10x deck (2017-08-26) supplies the control
narrative and the yellow-bar failure claim — closer to an economic story
than the momentum decks — but parts (2)-(3) remain drafted inference; the
deck names no counterparty and no persistence argument.

### Params (proposed; OPERATOR-SETS marked)

```python
{'edge_id': None,                             # OPERATOR-SETS at dispatch
 'family': 'system_primary',
 'readiness': 'runnable-conditional',         # see Blockers (book pending)
 'dataset': 'system:tenx',                    # registry.py:168
 'trigger_column': 'system_score',
 'trigger_op': '>=',
 'trigger_threshold': 1,                      # signed indicator function's own value, n_study=1
                                              # (etching :218-232); LONG side only in v1 —
                                              # short-side ('<=' -1) is its own operator prereg (item 4)
 'trigger': 'system:tenx.system_score >= 1 (3rd consecutive green bar, '
            'transition = bar #1, one-shot per streak, most-recent HOLB/LOHB '
            'arrow = BUY at the trigger bar; conventions 11/12 CONFIRMED '
            '2026-08-06 sitting round 1)',
 'structure': 'long_call',                    # primary (etching :245-247)
 'long_delta': 0.70,                          # PROPOSED from the etching seed section (item 5,
                                              # :134-143): deck Setup-#1 = stock or ITM call
                                              # "near delta 70" (s.55/63) — OPERATOR-SETS confirms
 'target_dte': None,                          # OPERATOR-SETS — the deck pins DTE by the
                                              # expected-move rule, not a number (s.57-62); worked
                                              # examples 27 DTE (AMZN s.62), 42 DTE (APO s.124) are
                                              # reference prints, not a ruled band (etching :136-143)
 'expected_events_per_year': None,            # OPERATOR-SETS — etched [20,80] is an explicit
                                              # PLACEHOLDER, further overstated post-third-bar
                                              # (etching :94-105,194-201)
 'sample_target': None,                       # OPERATOR-SETS (GEN precedent 800; backlog convention 25)
 'universe': None,                            # OPERATOR-SETS; proposed default: liquid_chain policy (etching :213)
 'book': 'H2 (PENDING operator confirmation vs H3 — etching item 6)',
 'stops': 'Deck: first color change = exit, 14-ATR initial stop, 89/55 EMA '
          'ladder, 2-day time stop, no earnings holds — DOCUMENTED ONLY; v1 '
          'campaign uses the wired sim hold/exit semantics (etching '
          'exit_policy :249-268).'}
```

### Readiness + Data

Consumes `system:tenx` scores (TenXBars + HolbLohb twins on Massive daily
bars) + strikes + raw bars for the long_call sim. Data coverage itself is
the shared picture — **no data gap blocks tenx**; the conditionality is
governance (below), not coverage.

### Blockers

1. **Book H2-vs-H3 ambiguity PENDING** (etching item 6, `:144-153`): the
   weekly-EM horizon reading supports H2; the EM-matched 27/42-DTE reading
   supports H3. The 2026-08-06 sitting confirmed conventions 11 (streak
   break: any non-matching bar resets) and 12 (one-shot at exactly bar #3,
   symmetric mirror) — it did NOT rule the book. Operator confirms the book
   at ratification; the book choice moves the annualization frame and the
   DTE seed logic.
2. Seed numbers (delta confirm, DTE, events band) are OPERATOR-SETS — the
   deck's EM rule generates no single number (item 5).
3. Roster formalization (item 7): tenx appears in no book roster —
   `docs/sleeves/catalog.md:67-68` [VERIFIER: was :68-69] still carries the superseded
   "shared filter (not a sleeve)" doctrine; the roster addition is a
   decision record citing LOCK-034 (operator-only).
4. Arrow-recency window (item 2): optional operator cutoff on
   `bars_since_holb_arrow`; fires without it (parameterless carry-forward
   encoded).

### Ceremony

Operator: confirm the book, add the roster row (LOCK-034 decision record),
set delta/DTE/events/sample_target/universe/windows, assign edge_id →
dispatcher commits the real prereg FIRST, then runs. Short-side campaign is
a separate operator prereg (item 4).

---

## 5. PREREG DRAFT — raf_full (RAF Pro exhaustion, H2) — BLOCKED

**Draft status:** DRAFT-PROPOSAL, **BLOCKED-BY the pending RAF Pro deck
audit** — do not dispatch until the audit disposes.
**Hypothesis / Sleeve / Edge:** EDGE-14-raf-full-system (existing backlog
id, `optionsr_logs/research/EDGE_BACKLOG.md` EDGE-14 section;
`src/optionsr/agents/research/edge_backlog.py:371`).
**Etching:** `feature_registry/strategy_charter_v2/H2/raf_full.yaml`
(PR-SYS-RAF-047, pinned).
**Book:** H2 (etching `:25`; registry `registry.py:164`)

### Mechanism (4-part draft — SUBJECT TO AUDIT)

(1) *Economic mechanism:* sequential exhaustion patterns at oscillator
extremes mark forced-flow depletion — capitulating longs and margin-driven
sellers finish transacting, and with no squeeze present (volatility already
expanded) the marginal seller is exhausted rather than coiling; the
Ready/Aim escalation counts oversold thrusts, the buy arrow times the
Fisher turn, and the reversion target is the 21 EMA re-accumulation zone
(etching `:84-91`; deck: "extreme exhaustion comes with extreme volatility —
there will be no squeeze", etching header `:19-20`).
(2) *Who loses:* capitulators selling lows under constraint (margin,
mandate, stop-outs) and late momentum shorts chasing an already-extended
move (etching `:91-94`).
(3) *Persistence:* forced selling recurs every cycle; catching it requires
acting exactly when it is most uncomfortable (etching `:94-95`).
(4) *Falsifiable prediction:* across ≥ 30 triggered events, post-cost mean
P&L of the pre-registered structure ≤ 0, or indistinguishable from
random-day same-structure entries, falsifies the edge (etching `:96-98`).

**Deck-honesty flag:** the RAF Pro deck's no-squeeze/exhaustion logic is
the closest of the five to a taught economic story (forced-flow depletion),
but the who-loses framing is still drafted inference — AND the entire
mechanism text is provisional until the deck audit verifies the encoding
against source.

### Params (proposed; OPERATOR-SETS marked; ALL numbers audit-provisional)

```python
{'edge_id': 'EDGE-14-raf-full-system',
 'family': 'system_primary',
 'readiness': 'BLOCKED (deck audit pending)',
 'dataset': 'system:raf_full',                # registry.py:164
 'trigger_column': 'system_score',
 'trigger_op': '>',
 'trigger_threshold': None,
 'trigger_threshold_grid': [50, 55, 60, 65, 70],   # etched grid, n_study=5 (etching :58)
 'trigger': 'system:raf_full.system_score > grid[50,55,60,65,70]',
 'structure': 'debit_vertical',               # primary (etching :70-72)
 'long_delta': 0.30,                          # etched deck-intent seed (etching :62-68;
 'short_delta': 0.10,                         #  EDGE-14 seed edge_backlog.py:415-419)
 'target_dte': 15,                            # band midpoint convention
 'target_dte_low': 10, 'target_dte_high': 20,
 'expected_events_per_year': [15, 60],        # etched declared band (etching :29)
 'sample_target': None,                       # OPERATOR-SETS (GEN precedent 800; backlog seed 25)
 'universe': None,                            # OPERATOR-SETS; proposed default: liquid_chain policy (etching :48)
 'book': 'H2',
 'stops': 'Deck: half off at 21-EMA reversion; remainder toward +1 to +2 '
          'ATR — DOCUMENTED ONLY; v1 campaign uses the wired sim hold/exit '
          'semantics (etching exit_policy :74-81).'}
```

### Readiness + Data

Data-wise identical to the others (system scores from Massive bars; strikes
+ raw bars for the debit_vertical sim) — coverage would be RUNNABLE. But:

### Blockers

**BLOCKED-BY the pending RAF Pro deck audit.** The raf_full encoding
(2026-06-12 era) is UNAUDITED against its source deck — RAF Pro is the one
TOS system whose deck was not re-extracted in the 2026-08-01 audit wave;
the audit was ruled BUNDLED with the KILL-lift credit refuel (addendum 17
item 7: "one credit decision covers both") and explicitly SEQUENCED BEFORE
the raf_full prereg (addendum 18: "RAF deck audit sequenced BEFORE raf_full
prereg (3-of-6 audits overturned encodings)" — PROGRESS.md:13407-13408).
Base rate: 3 of the 6 audited encodings were overturned by their audits
(weekly_wires' delta/DTE "deck intent" attribution proven FALSE is the
canonical example, memo TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md
weekly_wires conflict #1) — a coin-flip prior that this encoding's grid
weights, seed deltas/DTE, or checklist semantics change under audit. Every
number in the Params dict above is therefore provisional.

### Ceremony

Operator: (a) green-light + run the RAF Pro deck audit (credit decision);
(b) if the audit overturns anything, the etching amends through the
LOCK-023 channel + re-pin (the weekly_wires 53417b6/bc90704 precedent) and
this draft is redrafted (K46 discipline: a revised verdict invalidates what
was drafted on the original); (c) only then set the blanks and let the
dispatcher commit the real prereg. Position in queue: LAST of the five.

---

## Consolidated OPERATOR-SETS ledger (ratification checklist)

| # | Blank | Systems | Reference (not a value) |
|---|---|---|---|
| 1 | sample_target | all 5 | GEN precedent 800; backlog seed convention 25 |
| 2 | universe confirmation | all 5 | proposed default: etched liquid_chain policy |
| 3 | discovery/OOS windows | all 5 | must avoid open strikes gap 2025-05-01..2025-06-30 until Path A re-download lands |
| 4 | edge_id assignment | true_momentum, monster_momo, tenx | EDGE-14/15 exist for raf_full/weekly_wires |
| 5 | delta grid | monster_momo | deck prints none; ruled deferred to prereg grid |
| 6 | book H2-vs-H3 | tenx | etching item 6 |
| 7 | delta confirm + DTE + events band | tenx | deck EM rule; prints 27/42 DTE examples, D~70 ITM |
| 8 | roster row (LOCK-034 decision record) | tenx | catalog.md:67-68 [VERIFIER] still pre-ruling doctrine |
| 9 | RAF Pro deck audit green-light | raf_full | bundled with refuel (add.17 item 7); 3-of-6 overturn base rate |
| 10 | EDGE-15 code-seed realignment PR | weekly_wires | edge_backlog.py still carries superseded 0.30/0.15@10 seed |
| 11 | adjudication-bar checkpoint | all 5 | D4.5 under review; add.18 operator checkpoint before new campaign adjudication |

**Dispatch mechanics reminder:** the in-loop army path cannot run these
(addendum 34: no in-loop dispatcher exists; fence/occupation issues) — the
sanctioned route is the operator-run driver generalized from
`scripts/research/run_retest_campaign.py` (addendum 35: prereg committed
FIRST at a22854b, $0 LLM spend, every invariant kept). These five drafts
are inputs to that ceremony, nothing more.
