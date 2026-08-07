# EDGE_BACKLOG — the options EDGE-DESIGN framework (PR-Autonomous-Team-Wiring)

**Operator directive (2026-06-08):** "switch the loop ON — Claude quant/dev/Board
agents research options EDGES over the backtest lake → validate → report → paper
(NO live)." This backlog is the seed the autonomous Hypothesis agent draws from
and refines. It is the human-readable mirror of
`src/optionsr/agents/research/edge_backlog.py` (the machine-readable `EdgeSpec`
table the deterministic engine consumes); keep the two in sync.

## What an edge is

An **edge = a recurring options mispricing that pays after costs.** The quant
agent proposes edge hypotheses across three mispricing sources. TOS indicators
are ONE *confirmation-signal* family within this — not the whole substrate.

1. **Vol-pricing edges (ORATS lake):** IV/Fcst mean-reversion (>1.15 short
   premium / <0.85 long premium); `iv_pctile_1y` extremes (>95 short-vol);
   term-structure inversion → calendars (iv30 > iv60); skew/slope steepening vs
   positioning.
2. **Dealer-flow edges (Unusual Whales GEX/flow):** call-wall break (gamma
   squeeze) & put-wall hold; net-γ regime flip → vol expansion; charm-imbalance
   direction; repeated-hits-at-wall + GEX confluence.
3. **Behavioral / multi-signal confluence:** triple-cheap (long-premium) &
   triple-rich (short-premium) stacks; post-event vol-carry.

**Boundaries:** exclude `src/optionsr/indicators/tsp/` (TrendSpider) entirely.
**0DTE / intraday-charm / time-of-day edges are the deferred "next frontier"
(0DTE paused)** — research EOD/swing edges for now. Data = the ORATS backtest
lake + Massive underlying bars + (when captured) the UW GEX/flow history. An edge
whose trigger data is NOT in the historical store is logged to
`optionsr_logs/discovery_inbox.md` (blocked-on-capture) rather than half-tested.
The **cemetery guard stays** (never re-test a buried edge). **Every edge gets a
written report, pass or fail.**

## The operationalize template (each `Hypothesis` carries this)

A `Hypothesis` is a fully-specified edge, not a vibe:

- **mechanism** — one sentence: WHY the mispricing exists (vol mistake / dealer
  mechanic / behavioral). REQUIRED — no mechanism ⇒ no campaign (enforced by
  `Hypothesis.__post_init__`).
- **trigger** — exact ORATS/UW query + threshold (`dataset`, `trigger_column`,
  `trigger_op`, `trigger_threshold`).
- **confirmation** — which other signal family must agree (a TOS indicator or a
  GEX state slots in HERE).
- **structure** — exact options trade (`iron_condor` | `debit_vertical` |
  `calendar`; DTE, short/long deltas, width).
- **stops/targets** — precise (e.g. STOP −50% debit, SCALE +55%, force-close 5 DTE).
- **sample_target** — instances before claiming an edge (≥25). The forward
  25+-instance calibration is the **paper-trading phase** that begins only after
  promotion to `current_paper`; the historical gate is necessary, not sufficient.

## Readiness legend

- **runnable** — trigger data is in the ORATS backtest lake AND a simulator
  (iron-condor / debit-vertical) is wired → a full historical gate run.
- **blocked-on-data** — UW dealer-flow / GEX history / event calendar not in the
  historical store → logged to `discovery_inbox`, never cemeteried.
- **blocked-on-engine** — the raw data exists but the engine cannot build the
  trigger or structure: no simulator is wired for the structure (calendars, e.g.
  EDGE-03), or the trigger needs an enrichment the runner does not yet compute →
  logged to `discovery_inbox` until the engine lands. (EDGE-01's derived
  `iv_fcst_ratio` was unblocked this way by PR-EDGE-01-derived-columns.)

---

## EDGE-01-ivfcst-revert-short — IV/Forecast mean-reversion (short premium)

- **family:** vol-pricing · **readiness:** runnable
- **mechanism:** implied IV well above the ORATS forecast → stretched vol risk
  premium; hedgers overpay for convexity and mean reversion pays the seller.
- **trigger:** `monies_forecast.iv_fcst_ratio > 1.15` (ORATS-canonical rich level;
  PR-EDGE-01-threshold-tune) — `iv_fcst_ratio` is a **read-time derived column**
  (PR-EDGE-01-derived-columns): `summaries.iv_30d_smv ÷ iv_forecast` at the ATM
  (`moneyness==50`) point, interpolated to 20 DTE. Not stored in the lake; attached
  by `load_iv`.
- **confirmation:** `iv_pctile_1y` elevated agrees with the rich read.
- **structure:** iron_condor (30Δ short / 16Δ wing, 25–45 DTE)
- **stops:** STOP −200% credit; SCALE +50% credit; force-close 5 DTE · **sample_target:** 25

## EDGE-13-squeeze-ultra-system — Squeeze-Ultra system primary (H3)

- **family:** system-primary · **readiness:** runnable (registry-resolved:
  `squeeze_ultra` ∈ `SYSTEM_SCORES`) · *queued here, ahead of the generic seeds:
  the first LOCK-034 D2 system campaign (PR-SYS-SQUEEZE-043, 2026-06-10).*
- **mechanism:** volatility compression (Bollinger inside Keltner) marks
  positioning withdrawal; the release resolves directionally on auto-correlated
  re-leveraging flows; the 8/13/21 pullback entry buys that flow. Full prereg:
  `sleeves/H3/squeeze_ultra/spec.yaml` (etched + hash-pinned, LOCK-034 D5).
- **trigger:** `system:squeeze_ultra.system_score > 70` (pre-registered single
  threshold, v1 policy — release alone + full trend = exactly 70, no cross).
- **confirmation:** the score already composes release + alignment + entry zone;
  options-data conditioning (S-IV) is the meta-label phase, not this trigger.
- **structure:** debit_vertical (deck: ~Δ40/Δ20 ~30 DTE — LIVE since
  PR-SIM-DV-FIX: the seed entry carries `long_delta=0.40 / short_delta=0.20 /
  target_dte=30 [25, 35]` and the runner passes them through to the sim; the
  etched spec.yaml's "future engine PR" honest note predates this fix and its
  amendment is an operator decision) · menu alternates: long_call,
  put_credit_vertical
- **stops:** deck ATR ladder (1/3 @ +1.5×ATR, 1/3 @ +2.5×ATR, conditions-stop) —
  documented only; the v1 campaign uses the sim's own hold/exit semantics ·
  **sample_target:** 25 · **universe:** the 22-ETF chain universe

## EDGE-14-raf-full-system — RAF-full exhaustion system primary (H2)

- **family:** system-primary · **readiness:** runnable (registry-resolved:
  `raf_full` ∈ `SYSTEM_SCORES`) · *queued directly after EDGE-13, ahead of the
  generic seeds: the H2 system campaign (PR-SYS-RAF-047).*
- **mechanism:** sequential exhaustion at oscillator extremes marks forced-flow
  depletion (capitulating longs + margin-driven sellers finish transacting);
  with no squeeze present (volatility already expanded) the marginal seller is
  exhausted rather than coiling; the buy arrow times the Fisher turn and the
  reversion target is the 21 EMA re-accumulation zone. Full prereg:
  `sleeves/H2/raf_full/spec.yaml` (etched + hash-pinned, LOCK-034 D5).
- **trigger:** `system:raf_full.system_score > grid[50, 55, 60, 65, 70]`
  (pre-registered grid from day one — the #155/#156 lessons; n_study = 5,
  BH-FDR across the family; the textbook deck setup scores 95, reachability
  pinned by the mandatory reachability test).
- **confirmation:** the score already composes the deck's checklist (Ready/Aim
  escalation 0.50 + oscillator depth 0.30 + no-squeeze 0.20); options-data
  conditioning (S-IV) is the meta-label phase, not this trigger.
- **structure:** debit_vertical (deck: OTM call debit spread ~Δ30/Δ10, DTE
  10–20 band, ≥3:1 reward profile noted as documentation — the seed entry
  carries `long_delta=0.30 / short_delta=0.10 / target_dte=15 [10, 20]` via
  the PR-SIM-DV-FIX configurable params) · menu alternate: long_call
- **stops:** deck: half off at mean-reversion to the 21 EMA; remainder toward
  +1 to +2 ATR — documented only; the v1 campaign uses the sim's own hold/exit
  semantics · **sample_target:** 25 · **universe:** the 22-ETF chain universe

## EDGE-15-weekly-wires-system — Weekly-Wires-L1L2 system primary (H2)

- **family:** system-primary · **readiness:** runnable (registry-resolved:
  `weekly_wires` ∈ `SYSTEM_SCORES`) · *queued directly after EDGE-14: the
  third LOCK-034 D2 system campaign (PR-SYS-WIRES-046, 2026-06-12).*
- **mechanism:** completed-period statistical levels (L1/L2) are focal points —
  dip-buyers, rebalancers, and market-maker inventory mean-reversion supply
  bounce demand at first tests while hedgers bid short-dated put premium for
  protection exactly there; selling the put spread at the first test monetizes
  that fear premium with defined risk. Full prereg:
  `sleeves/H2/weekly_wires/spec.yaml` (etched + hash-pinned, LOCK-034 D5).
- **trigger:** `system:weekly_wires.system_score > grid[50, 55, 60, 65, 70]`
  (pre-registered grid from day one, PR-GATE-GRID-045 policy; n_study = 5;
  reachability pinned — a textbook deck setup scores ≥ 86.5 > every cell, and
  a perfect level test without the weekly-trend leg sums to exactly 70, no
  cross).
- **confirmation:** the score already composes weekly-trend qualification +
  level-test proximity + first-touch ordinal; options-data conditioning (S-IV)
  is the meta-label phase, not this trigger.
- **structure:** put_credit_vertical (deck s71 template: "Sell a Delta 50
  put, buy a Delta 30 put" at the level test; ATM credit spreads, 15–30 DTE,
  s124/s127. AMENDED 2026-08-02 by operator directive after the 2026-08-01
  deck audit found the prior "deck: Δ30/Δ15 @ 7–14" attribution false —
  the seed entry now carries `short_delta=0.50 / long_delta=0.30 /
  target_dte=21 [15, 30]` (target 21 operator-confirmed 2026-08-02 — the
  session's proposed band-center pairing with the deck's
  Wednesday-of-expiry-week exit; the etching delegates the point target to
  the operator, exercised here); the sim joins the None-defaulting
  expiry-policy convention and the runner forwards the overrides through.
  Operator note, same ruling: the deck variant is "not aggressive enough"
  — start here; a more aggressive variant is a flagged future amendment
  candidate) · menu alternate: long_call
- **stops:** deck GTC buyback at 80% max profit, out by Wednesday of expiry
  week, never hold to expiration — documented only; the v1 campaign uses the
  sim's own hold-to-expiry intrinsic settlement ·
  **sample_target:** 25 · **universe:** the 22-ETF chain universe

## EDGE-16-true-momentum-system — True-Momentum (TMS Pro) system primary (H3)

- **family:** system-primary · **readiness:** BLOCKED_OPERATOR (hard static
  block — OPERATOR-SETS blanks named below; registry presence does NOT
  unblock it) · *queued directly after EDGE-15: the P0 fix package (D2 audit
  C2c, 2026-08-07) landed the seed so the edge is dispatchable the moment
  the operator sets the blanks.*
- **mechanism:** multi-factor trend/momentum alignment (MA-grid structure,
  leak-free weekly higher-TF momentum, thrust state, ATR side, MACD sign)
  marks names where systematic trend-following and re-leveraging flows are
  already engaged; the entry zone times the fill to a pullback into the
  10/20 EMA price mean rather than chasing extension. Full prereg:
  `sleeves/H3/true_momentum/spec.yaml` (etched, re-pinned 22441f93 at the
  2026-08-06 sitting).
- **trigger:** `system:true_momentum.system_score >= grid[75, 95]` — the
  study's OWN two band bounds (the cleanest fit to the D2 letter); n_study = 2.
- **confirmation:** the score already composes the deck's multi-factor
  alignment; options-data conditioning (S-IV) is the meta-label phase.
- **structure:** long_call at the deck-pinned D70 (slide 123). The ruled
  [45, 21] DTE grid (BOTH deck-printed DTEs, addendum 29 round 3) awaits the
  operator's grid MECHANISM decision (separate preregistered cells vs an
  engine DTE axis — D2 audit P0-5); no DTE seed numbers until then.
- **stops:** deck setup-invalidation primary exit, ATR trailing stop, swing/
  fib targets — documented only; the v1 campaign uses the sim's own hold/exit
  semantics · **sample_target:** 25 (convention — OPERATOR-SETS) ·
  **universe:** liquid_chain policy proposed (etching :95) — width/universe
  policy is an open operator decision (P0-7)
- **OPERATOR-SETS blanks:** DTE mechanism + numeric DTE seed; sample_target;
  universe/width policy; campaign windows. Unblock by ordinary PR.

## EDGE-17-monster-momo-system — Monster-MOMO BuyScan system primary (H1)

- **family:** system-primary · **readiness:** BLOCKED_OPERATOR (hard static
  block — OPERATOR-SETS blanks named below).
- **mechanism:** volume-confirmed range-expansion continuation — the daily
  scan fires only when price pierced the 20-day/2σ band within the last 5
  sessions AND volume runs above its 50-day average AND the MACD histogram
  confirms direction; scarcity concentrates the sample in genuine expansion
  regimes. Full prereg: `sleeves/H1/monster_momo/spec.yaml` (etched,
  re-pinned 8df95b03 at the 2026-08-06 sitting).
- **trigger:** `system:monster_momo.system_score >= 1` — RULED (addendum 29
  round 2): PRIMARY = SCAN BOOLEAN ALONE, the indicator function's own
  value, n_study = 1 (ema8_above_rising stays D2 confirmation; the
  conjunction is a future chartered variant).
- **confirmation:** ema8_above_rising + FibPocket/reversal surface are D2
  confirmation features (meta-label phase), never this trigger.
- **structure:** debit_vertical (swing lane). **entry:** CLOSE-OF-TRIGGER-DAY
  — RULED (addendum 29 round 2), declared on the seed via
  `entry_timing="same_close"` with the ruling citation; the engine honors it
  explicitly (P0 fix (d), no silent t+1 remap). The R9-doctrine
  reconciliation (exemption with a written look-ahead argument vs an amended
  ruling) remains an operator item (P0-5).
- **stops:** deck reversal arrow = exit, 21-EMA trail, pause-vs-exit logic —
  documented only; the v1 campaign uses the sim's own hold/exit semantics ·
  **sample_target:** 25 (convention — OPERATOR-SETS) · **universe:**
  liquid_chain policy proposed (etching :135) — NOTE the ruled 2-10
  trading-day band sits OUTSIDE the econ screen's viable Q1 × 21-35 DTE
  pocket (D2 audit C7 collision, surfaced not resolved)
- **OPERATOR-SETS blanks:** long_delta/short_delta (deck never prints them —
  ruled deferred to the prereg grid); numeric DTE seed (the ruled deck band
  is a HOLD band in trading days); sample_target; universe/width policy;
  campaign windows; R9 same-close reconciliation. Unblock by ordinary PR.

## EDGE-18-tenx-system — 10x third-bar streak system primary (book PENDING)

- **family:** system-primary · **readiness:** BLOCKED_OPERATOR (hard static
  block — OPERATOR-SETS blanks named below; book H2-vs-H3 + roster row
  pending are governance blanks, not coverage gaps).
- **mechanism:** directional-control regime change, held for three bars,
  confirmed by swing-structure failure — DI+/DI- dominance flip while
  ADX > 20 starts the streak; the trigger demands control HOLD for three
  consecutive bars (third-bar amendment 2026-08-04 — two bars of persistence
  filter one-bar head-fakes) with the most recent HOLB/LOHB break already
  pointing the same way. Full prereg: `sleeves/H2/tenx/spec.yaml` (third-bar
  re-encode pinned 2aa8ecc3; conventions 11/12 CONFIRMED 2026-08-06).
- **trigger:** `system:tenx.system_score >= 1` — signed indicator function's
  own value; LONG side only in v1 (the short side `<= -1` is its own
  operator prereg, and a descending grid needs its own pre-declared
  selection rule).
- **confirmation:** conviction dots / yellow-state / adx /
  bars_since_holb_arrow are D2 confirmation features (meta-label phase).
- **structure:** long_call. The deck pins DTE by the expected-move rule, not
  a number (worked examples 27/42 DTE are reference prints); delta "near 70"
  is the etching's PROPOSAL — both OPERATOR-SETS.
- **stops:** deck first color change = exit, 14-ATR initial stop, 89/55 EMA
  ladder, 2-day time stop, no earnings holds — documented only; the v1
  campaign uses the sim's own hold/exit semantics (the ~17× taught-vs-simmed
  hold divergence is the D2 audit's C1 severity leader) ·
  **sample_target:** 25 (convention — OPERATOR-SETS) · **universe:**
  liquid_chain policy proposed (etching :213)
- **OPERATOR-SETS blanks:** book H2-vs-H3 (etching item 6); roster
  formalization (LOCK-034 decision record, operator-only); long_delta; DTE;
  events band; sample_target; universe/width policy; campaign windows.
  Unblock by ordinary PR.

## EDGE-02-ivpctile-extreme-short — iv_pctile_1y > 95 short-vol

- **family:** vol-pricing · **readiness:** runnable
- **mechanism:** at a 1-year IV-percentile extreme, realized rarely keeps pace
  with the priced level; crash-protection demand overprices options.
- **trigger:** `cores.iv_pctile_1y > 95`
- **confirmation:** term structure not inverted (no imminent event spike).
- **structure:** iron_condor (30Δ short / 16Δ wing, 25–45 DTE)
- **stops:** STOP −200% credit; SCALE +50% credit; force-close 5 DTE · **sample_target:** 25

## EDGE-03-termstructure-calendar — term-structure inversion → calendar

- **family:** vol-pricing · **readiness:** blocked-on-engine (no calendar simulator)
- **mechanism:** front-month IV above back-month IV signals event/stress demand
  that decays; a calendar is long the cheap back, short the rich front.
- **trigger:** `summaries.iv_30d_smv` vs `iv_60d_smv` (ratio > 1)
- **structure:** calendar — **engine not yet wired**; logged to discovery_inbox.

## EDGE-04-skew-credit-spread — skew steepening vs positioning

- **family:** vol-pricing · **readiness:** runnable
- **mechanism:** steep 30-day skew → downside puts bid by mandate-constrained
  hedgers; selling the rich wing harvests the skew premium.
- **trigger:** `cores.skew_30d > 1.10`
- **confirmation:** `iv_pctile_1y` mid-to-high (not a crash already underway).
- **structure:** iron_condor (30Δ short / 16Δ wing, 25–45 DTE)
- **stops:** STOP −200% credit; SCALE +50% credit; force-close 5 DTE · **sample_target:** 25

## EDGE-05-netgamma-flip — net-γ regime flip → vol expansion

- **family:** dealer-flow · **readiness:** blocked-on-data (UW GEX history not in store)
- **mechanism:** dealer net gamma flips negative → hedging amplifies moves → vol expansion.
- **trigger:** `uw_gex.gex_sign < 0`
- **structure:** debit_vertical (long convexity) — blocked until GEX history captured.

## EDGE-06-putwall-hold — put-wall hold (sell into support)

- **family:** dealer-flow · **readiness:** blocked-on-data
- **mechanism:** a large put-wall is a dealer long-gamma shelf; price holds above it.
- **trigger:** `uw_gex.net_gex > 0` at the wall
- **structure:** iron_condor — blocked until GEX history captured.

## EDGE-07-callwall-break — call-wall break (gamma squeeze)

- **family:** dealer-flow · **readiness:** blocked-on-data
- **mechanism:** through a large call-wall, dealers chase delta and amplify the move.
- **trigger:** `uw_gex.net_gex < 0` through the wall
- **structure:** debit_vertical — blocked until GEX history captured.

## EDGE-08-charm-direction — charm-imbalance direction

- **family:** dealer-flow · **readiness:** blocked-on-data
- **mechanism:** into expiry, charm forces directional dealer hedging with a
  sign predictable from positioning.
- **trigger:** `uw_gex.net_gex > 0` in OPEX week
- **structure:** debit_vertical — blocked until GEX history captured.

## EDGE-09-triple-cheap-long — triple-cheap long premium (vol at a floor)

- **family:** confluence · **readiness:** runnable
- **mechanism:** IV at a 1-year floor → optionality underpriced vs the realized
  distribution; a debit vertical is cheap convexity into a likely expansion.
- **trigger:** `cores.iv_pctile_1y < 10`
- **confirmation:** forecast IV above implied (cheap vs ORATS forecast).
- **structure:** debit_vertical (50Δ long / 30Δ short, ~23 DTE)
- **stops:** STOP −50% debit; SCALE +55% debit; force-close 5 DTE · **sample_target:** 25

## EDGE-10-triple-rich-ic — triple-rich iron condor (vol stacked rich)

- **family:** confluence · **readiness:** runnable
- **mechanism:** IV percentile, VRP, and skew all read rich together → premium
  stacked against the buyer; an iron condor harvests it with defined risk.
- **trigger:** `cores.iv_pctile_1y > 90`
- **confirmation:** `skew_30d` steep AND iv30 > forecast.
- **structure:** iron_condor (30Δ short / 16Δ wing, 25–45 DTE)
- **stops:** STOP −200% credit; SCALE +50% credit; force-close 5 DTE · **sample_target:** 25

## EDGE-11-postevent-shortvol — post-event short-vol carry

- **family:** confluence · **readiness:** blocked-on-data (event calendar not in store)
- **mechanism:** after a scheduled event, implied stays elevated while realized
  collapses; selling the post-event premium harvests the crush.
- **trigger:** `event_calendar.days_since_event < 2` with `iv_pctile_1y` elevated
- **structure:** iron_condor — blocked until an earnings/event calendar is captured.

## EDGE-12-repeated-hits-gex — repeated-hits-at-wall + GEX confluence

- **family:** dealer-flow · **readiness:** blocked-on-data
- **mechanism:** repeated tests of a GEX wall without a break mark a dealer
  shelf; fading the test into the wall harvests the hold.
- **trigger:** `uw_gex.net_gex > 0` with ≥3 hits in the lookback
- **structure:** iron_condor — blocked until GEX history captured.

---

*The agent picks the next un-cemeteried edge, sharpens its mechanism/trigger per
`docs/zero_dte/EDGE_RESEARCH_CHARTER.md` (mechanism-first rule), and proposes one
per cycle. FAIL is a first-class, publishable report. Live capital is never
reachable from this loop — survivors self-promote to `current_paper` only.*

## Generated edges (autonomous discovery — PR-HYP-GEN-049)

### GEN-h3-elevated-iv-downdrift-pdv — Elevated 30d ATM IV as a distress flag: put debit verticals into 2-8 week downside drift

- **Admitted:** 2026-07-10 (cid QNT-430f797fa397); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: a name whose 30-day ATM implied vol sits in the upper tail of the panel distribution (cores atm_iv_30d, observed inventory stats p50=0.126, p95=0.198) is a name the option market itself flags as undergoing a distress or information event (guidance cut, leverage stress, litigation/regulatory overhang) and/or subject to lottery demand. Two documented forces align at the 25-45 day horizon: (a) post-event underreaction — institutions unwind losing positions slowly to control impact and analyst revisions lag, so the initial bad news keeps propagating into price for weeks; (b) the idiosyncratic-vol/lottery-demand effect — high-IV names are systematically overpriced by lottery-seeking buyers and subsequently underperform at the monthly horizon. We express long the downside drift with a 25-45 DTE put debit vertical (long ~0.45-delta / short ~0.25-delta): the short skew-rich lower-strike put finances part of the debit and caps vega, so we are NOT net buyers of the very premium richness that the trigger selects — the position monetizes direction, not vol level. (2) Who loses and why they transact anyway: lottery-demand buyers of the stock and of upside optionality who overpay for volatile names (preference for skewness, not information); dip-buyers anchored to pre-event prices supplying liquidity into institutional unwinds; and put overwriters selling downside premium into these names for income mandates — all transact for reasons orthogonal to the event's information content. (3) Persistence: shorting distressed high-IV names in delta-1 requires scarce borrow and carries squeeze risk, so the drift is structurally under-arbitraged; lottery preference and anchoring are stable behavioral regularities; institutional unwind pacing is deliberate by design; and the defined-risk spread expression is less crowded than short-stock or naked-put expressions. (4) Falsifiable prediction: conditional on cores atm_iv_30d >= threshold (grid below) for a universe name on day t (liquid_priced predicate, W=21 default), a put debit vertical opened t+1 at crossed spread (35 DTE target, 25-45 window, per-strike liquidity gate at both legs, engine skips = honest sample loss) has positive post-cost expectancy and passes LOCK-027; if conditional 25-45 day forward returns are flat/positive or the structure fails the gate including the disjoint-OOS delta-1 leg, the hypothesis FAILS. Distinction from EDGE-01 (moratorium): EDGE-01 SOLD IV-forecast reversion premium (short-vol carry); this memo takes no net short-vol carry — it is a directional, defined-risk, capped-vega debit structure whose P&L comes from underlying drift, not vol reversion. Distinction from EDGE-13 (parked): that is pre-breakout LOW-vol compression; this triggers on the opposite tail (elevated IV, post-event). Bias note: the short American lower-strike put can be assigned early if the underlying collapses through it; engine settles at expiry only — bounded, documented bias on a max-loss-capped position. Discovery 2022-01-03..2024-12-31; disjoint OOS 2025-01-02..2026-07-01. Events-per-year band is a prereg estimate from the inventory tail frequencies (p75→deep-tail thresholds across a 25-name roster), not computed engine counts; not computed: per-cell engine event counts.
- **Trigger:** cores.atm_iv_30d >= grid[0.15, 0.18, 0.22, 0.3]
- **Structure:** put_debit_vertical
- **Universe:** AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AMD, NFLX, JPM, BAC, XOM, CVX, UNH, LLY, CAT, BA, COST, WMT, DIS, CRM, ORCL, INTC, QCOM, GE
- **Sample target:** 240; expected events/yr ~10-300

### GEN-ivstress-pcs-01 — Front-IV stress percentile → short-dated put credit verticals (stress-premium supply, 2-4 day resolution)

- **Admitted:** 2026-07-17 (cid QNT-487b5080d8b6); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: When a liquid name's 30d ATM IV sits in the upper tail of its own 1-year distribution (iv_pctile_1y ≥ 70–95), the front of the vol surface is priced off acute, near-dated hedging demand during drawdowns/stress — the variance risk premium at short tenors is widest precisely in these states because protection buyers demand immediacy. Realized volatility over the following 2–4 sessions systematically undershoots what the stressed front IV implies, and spot tends to stabilize or rebound as forced hedging flow abates. Selling defined-risk OTM put spreads at 3–7 DTE monetizes both the elevated conditional credit and the stabilization. (2) Who loses and why they transact anyway: mandate-constrained institutional hedgers — VaR-limit desks, drawdown-covenant funds, structured-product delta hedgers — who MUST buy near-dated puts into stress regardless of price; they knowingly overpay for immediacy because breaching risk limits is costlier to them than the insurance premium. (3) Persistence: this hedging demand is inelastic and recurrent; the counter-position requires selling downside into visible stress, which carries genuine left-tail risk and margin-spiral exposure, so arbitrage capital supplying it is structurally limited — the edge is compensation for insurance provision at stress points, not a pricing error competition removes. (4) Falsifiable prediction: conditional on EOD iv_pctile_1y ≥ threshold, 3–7 DTE put credit verticals (short ~25Δ / long ~10Δ) held to expiry show positive post-cost expectancy clearing LOCK-027 gates (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 plus disjoint-OOS delta-1 leg); the mechanism is falsified if conditional realized downside over the hold matches or exceeds the credit-implied breakeven rate — i.e., if high front-IV percentile does NOT predict implied-over-realized richness at short tenor. Known biases documented ex ante, not discovered post hoc: (a) high-IV-percentile states coinciding with scheduled earnings are a contamination channel — earnings-aware features are banned (LOCK-045 OD-A) so no earnings filter is applied; universe includes three index ETFs (SPY/QQQ/IWM) with no earnings channel, and earnings contamination can only hurt, not flatter, the hypothesis; (b) short American-style equity puts carry unmodeled early-assignment risk (engine settles at expiry) — bias documented per SHARED charter; (c) frozen-universe liquidity-momentum bias per P1.4 standing flag. Cost realism: entries at crossed spread with the per-strike liquidity gate at both legs; the conditional credit at upper-tail front IV is the explicit margin intended to clear costs at a 2–4 day/expiry hold; no regime restriction beyond the trigger itself.
- **Trigger:** iv_surface.iv_pctile_1y >= grid[70, 80, 90, 95]
- **Structure:** put_credit_vertical
- **Universe:** SPY, QQQ, IWM, AAPL, MSFT, NVDA, AMD, AMZN, META, GOOGL, TSLA, JPM, XOM, BAC, GS, CAT, BA, NFLX, AVGO, CRM
- **Sample target:** 800; expected events/yr ~250-1500

### GEN-skewrich-putcredit-h2-01 — Weekly put-credit-vertical premium capture when put skew is stress-rich (panic hedging premium)

- **Admitted:** 2026-07-17 (cid QNT-bc3090b13362); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) ECONOMIC MECHANISM: iv_surface.skew_30d measures the richness of the 30d put wing over ATM. Its normal state is modestly positive (inventory: p50 = 0.0263); when it pushes into its upper tail (p95 = 0.0619, max = 0.0710) the market is in acute stress: hedgers are bidding short-dated downside protection so hard that OTM put IV embeds a panic premium above subsequently realized downside — the same episodes in which the IV term structure inverts (term_slope_30_90 p5 = −0.0397 vs p50 = +0.0035). Skew richness mean-reverts within days-to-weeks as forced hedging flow abates. Selling a defined-risk ~25Δ/~10Δ put credit vertical at 7-17 DTE sells the exact overpriced wing and harvests (a) elevated short-dated put IV, (b) the skew premium between the 25Δ short and 10Δ long strikes, and (c) theta/vol-crush of normalization — a horizon matching the weekly cycle with expiry exits in the 5-10 trading-day band. Trigger is expressed as skew_30d ≥ threshold per the conservative largest-survivor rule. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Institutional hedgers, vol-targeting funds, and margin/VaR-constrained desks who MUST buy short-dated OTM puts during drawdowns — mandate rules, risk limits, and redemption exposure force them to pay the skew premium; the career/mandate cost of being unhedged in a further crash exceeds the known premium bleed, so they overpay knowingly and repeatedly. (3) WHY IT PERSISTS: The natural arbitrageurs (vol sellers) face the same balance-sheet and drawdown constraints and withdraw precisely when skew is richest; the premium is compensation for bearing left-tail risk when risk capital is scarce, so unconstrained capital to compete it away does not exist in stress. The long ~10Δ wing makes the exposure survivable for a bounded book where naked sellers cannot stay. (4) FALSIFIABLE PREDICTION: Conditional on skew_30d ≥ threshold at EOD, selling ~25Δ/10Δ put credit verticals at 7-17 DTE at crossed-spread fills, held to expiry, yields positive post-cost expectancy surviving 2× the base cost model; the edge FAILS if conditional put-wing IV does not exceed subsequently realized downside vol in the trigger set, or if the per-event P&L distribution shows the worst 5% of events (gap losses) erasing cumulative profits — memo empirics MUST publish the per-event distribution and max drawdown per the H2 anti-pattern rule. HONESTY NOTES: exploratory research seam materialized only daily-bar columns for my handles; conditional stats beyond inventory-level column distributions were NOT COMPUTED at prereg — grid placement is grounded solely in inventory quantiles of iv_surface.skew_30d (p50 0.0263, p95 0.0619, max 0.0710), spanning roughly the top 40% down to the top ~5% of the distribution. Structure is short American-style equity puts: early assignment is not modeled by the engine — bias disclosed. Frozen-universe liquidity-momentum bias (P1.4) acknowledged as standing debt. Regime note declared up-front: events cluster in stress episodes; counts are clustered, not i.i.d., and annualization must use honest √(events/yr).
- **Trigger:** iv_surface.skew_30d >= grid[0.03, 0.04, 0.05, 0.06]
- **Structure:** put_credit_vertical
- **Universe:** SPY, QQQ, IWM, DIA, AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AMD, JPM, BAC, XOM, CVX, UNH, LLY, AVGO, NFLX, CRM, COST, WMT, DIS, INTC
- **Sample target:** 600; expected events/yr ~80-600

### GEN-h3-ivfcst-cheapvol-long-01 — Underpriced-vol long premium: buy 25-60 DTE ~40Δ calls when the IV-forecast/market-IV ratio is in its top 1-year percentile band (options cheap vs forecast)

- **Admitted:** 2026-07-17 (cid QNT-8995b76db192); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: when the forecast-to-market IV ratio sits in the TOP of its 1-year percentile range (iv_fcst_ratio_pctile_1y high), the market is quoting implied vol materially BELOW the statistically forecast vol for the tenor — i.e., options are cheap relative to expected realized movement. This state occurs late in quiet regimes, when seller flow and dealer quotes anchor to compressed trailing realized vol and underquote regime-transition risk. A 25-60 DTE ~40-delta long call bought at the crossed spread (ask) then carries positively expectant convexity: if realized/implied vol normalizes toward the forecast over the 2-8 week horizon, the position gains via vega and gamma; in single names the resolution of compressed regimes skews to upside continuation (equity drift plus unwind of overwriting supply), which the call's delta captures. Prereg surface specification: trigger row is the ATM (moneyness=50), ~30-day tenor slice of monies_forecast — one row per name per day, committed here, not selected post hoc. (2) Losing side: systematic premium sellers — covered-call/overwriting funds, income ETFs, short-vol yield programs — who sell exactly when IV is depressed relative to forecast because their mandate is continuous yield harvest regardless of vol-cycle state; and market makers anchoring quotes to trailing realized vol. They transact from mandate flow and inventory recycling, not a vol view. (3) Persistence: overwriting/income AUM is structural and cannot time the vol cycle; realized-vol anchoring is systematic model behavior; the sellers' loss profile (steady small gains, infrequent episodic givebacks) is exactly what their mandates tolerate, so the underpricing at the compressed tail is not competed away. (4) Falsifiable prediction: conditional on iv_fcst_ratio_pctile_1y >= threshold, 25-60 DTE ~40Δ long calls filled at ask and settled at expiry on the RAW close earn positive post-cost expectancy AND beat both the drift-null and the unconditional long-call baseline (explicit non-beta test: if PnL is explained by unconditional equity drift, FAIL; also FAIL if post-trigger realized vol does not exceed what entry IV priced). DISCLOSURES (not computed / bias): per-symbol distribution of iv_fcst_ratio_pctile_1y was NOT computed this cycle (lake joins returned only dailies columns per-symbol; vol-dataset fields did not materialize), so the grid is anchored to inventory stats (p50=48.0, p95=94.9, n=125,832) and expected_events_per_year is an estimate band (percentile construction: threshold t implies ~(100-t)% of days unconditionally, thinned ~4-5x by episode clustering/de-overlap across 40 names) — flagged not computed, to be replaced by engine counts. monies_forecast carries open_gap=true — gap days are honest sample loss. Long premium only: no early-assignment exposure. Standing P1.4 frozen-universe liquidity-momentum bias acknowledged. Per-strike liquidity gate applies at the traded leg.
- **Trigger:** monies_forecast.iv_fcst_ratio_pctile_1y >= grid[80, 85, 90, 95]
- **Structure:** long_call
- **Universe:** AAPL, MSFT, NVDA, AMZN, META, GOOGL, AMD, JPM, GS, BAC, XOM, CVX, CAT, DE, HON, UNH, LLY, JNJ, PG, KO, COST, WMT, HD, NKE, CRM, ORCL, ADBE, QCOM, AVGO, INTC, MU, FDX, UPS, LMT, BA, DIS, NFLX, GE, MRK, TXN
- **Sample target:** 240; expected events/yr ~60-300

### GEN-ivrank-elevated-condor-h3 — State-elevated monthly VRP: 25–45 DTE delta-neutral iron condors conditioned on high own-history IV rank

- **Admitted:** 2026-07-18 (cid QNT-e909db2414cc); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: when a name's 30d implied vol sits high in its own trailing 1-year range (ivrank.iv_rank), the option market is pricing continuation of a stress episode. At the monthly horizon realized vol mean-reverts toward its baseline faster than the implied level decays (vol clustering dissipates over 4–6 weeks), so the volatility risk premium is state-elevated exactly when iv_rank is high. A delta-neutral iron condor (30Δ shorts, 16Δ wings, closest-to-30 DTE in 25–45) sold at crossed-spread credit collects that conditional premium with defined risk on both tails. The trigger is a trailing own-history percentile of the OBSERVED implied level — no forecast model, no model residual, no cross-strike skew measure, no term-structure state. (2) Who is on the losing side and why they transact anyway: hedgers buying protection mid-stress — drawdown-triggered hedging programs, vol-target and risk-parity deleveragers forced to cut exposure or buy optionality when trailing vol is already high, structured-product desks covering short-vol inventory — pay elevated implieds because mandates, VaR limits and career risk force them to transact at the worst point of the vol cycle. They buy insurance, not expectancy. (3) Why it persists: supplying vol when iv_rank is high requires margin and risk capacity precisely when both are scarce; short-vol blowup risk deters entry and arbitrage capital withdraws in stress (limits to arbitrage), while the hedging demand is mandate-driven and inelastic. The conditional premium is compensation for warehousing tail risk in stress states and is not competed away. (4) Falsifiable prediction: conditional on iv_rank ≥ threshold at EOD, 25–45 DTE 30Δ/16Δ iron condors (crossed-spread entry credit, per-leg liquidity gate at all four traded legs, settled at expiry on RAW close) earn positive post-cost expectancy and clear the LOCK-027 gate versus the unconditional condor baseline on the same universe/window; if high-iv_rank events show no premium uplift (post-cost Sharpe ≤ 1.0 or AUC < 0.55), the hypothesis FAILS and FAIL is published. Documented biases: early assignment on short American single-name legs is not modeled (settle-at-expiry engine) — real on dividend-heavy names in this universe; P1.4 frozen-universe liquidity-momentum bias is a standing flag; high-iv_rank events cluster in stress episodes so effective independent event count is below raw count — drift-null and honest √(events/yr) annualization apply; per-ticker attribution will be reported to show the result is not a handful of high-vol names or disguised short-market beta.
- **Trigger:** ivrank.iv_rank >= grid[40, 60, 80]
- **Structure:** iron_condor
- **Universe:** SPY, QQQ, IWM, AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, JPM, BAC, GS, XOM, CVX, CAT, BA, UNH, LLY, PFE, WMT, COST, KO, DIS, NFLX
- **Sample target:** 500; expected events/yr ~60-600

### GEN-termslope-calm-condor-01 — Steep 30-90d IV contango as calm-regime certifier: 3-7 DTE iron condor premium harvest over 2-4 day horizon

- **Admitted:** 2026-07-18 (cid QNT-7ecddcd8f007); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: a steeply upward-sloping single-name IV term structure (iv_surface.term_slope_30_90 >= a fixed positive threshold; 90d IV well above 30d IV) is the surface's own certification of a calm near-term regime: event premium sits in the back months, and the front-end embeds no imminent-catalyst pricing (inverted or flat slopes — the event/stress states — are excluded by construction, so the trigger is a REGIME CLASSIFIER, not a richness measure). Volatility clusters: calm regimes persist over the next 2-4 trading days with high base rate. Yet short-dated single-name options retain a positive volatility risk premium even in calm states, because convexity demand (retail weekly lottery preference, mandate-driven rolling of near-dated protection) is inelastic to regime. A 3-7 DTE iron condor (short ~0.20-delta call and put, ~0.10-delta wings) harvests the gap between the implied breakeven move and the realized 2-4 day move exactly where regime persistence is strongest; the 2-4 day horizon is justified because a 3-7 DTE weekly condor realizes the bulk of its theta and its settlement within the book's hold window. A helpful composition property, disclosed not engineered: pre-earnings names carry elevated front IV (flat/inverted slope) and therefore rarely pass a steep-contango trigger, so the trigger structurally underweights earnings weeks WITHOUT using any earnings-aware feature (LOCK-045 OD-A compliant). (2) Who loses and why they transact anyway: buyers of short-dated single-name options — retail weekly buyers with lottery/convexity preference and hedgers rolling near-dated protection under mandates — pay the short-dated premium for preference and mandate reasons regardless of its expected value; they are not making a realized-vol forecast. (3) Persistence: lottery-preference demand for weeklies and rolling hedge mandates are structural; supplying short-dated gamma requires warehousing pin/tail risk under margin precisely the exposure most sellers are capacity-limited in, so the premium is not competed away; the trigger's calm-regime restriction is the declared regime restriction, made ex ante in this prereg, under which the conditional realized-move distribution must clear costs. (4) Falsifiable prediction: conditional on term_slope_30_90 >= threshold, the realized 2-4 trading-day absolute move is small relative to condor breakevens sufficiently often for AUC >= 0.55 and path-IC >= 0.04, and the 3-7 DTE iron condor at crossed-spread fills clears costs to post-cost Sharpe > 1.0 and DSR > 0.95 on the disjoint OOS leg, with steeper slope thresholds monotonically improving the conditional signal. If short strikes are breached at base rates, or steeper contango does not improve conditional outcomes, or crossed-spread costs consume the credit, the hypothesis is FALSE and publishable as FAIL. Disclosed biases and non-computed items: the engine settles at expiry and does not model early assignment — the condor is short American-style equity options, so assignment risk near ex-dividend/deep-ITM breach is a documented unmodeled bias (it can only worsen results, not manufacture a pass). Frozen-universe liquidity-momentum bias per P1.4 standing flag applies. Per-symbol term_slope_30_90 distributions were NOT computed this cycle (iv_surface columns did not join per-symbol via query_lake; only dailies attached — handles q1-q3); grid endpoints are set strictly inside the runnable inventory's observed range (p50 = 0.0035, p95 = 0.0228, max = 0.0333), so every cell is reachable (respecting the EDGE-01/EDGE-13 unreachable-threshold lesson by construction); thresholds are inventory-anchored, not claimed as computed universe-wide quantiles.
- **Trigger:** iv_surface.term_slope_30_90 >= grid[0.01, 0.015, 0.02, 0.025]
- **Structure:** iron_condor
- **Universe:** AAPL, MSFT, NVDA, AMZN, META, GOOGL, TSLA, JPM, XOM, AMD, BA, GS, CAT, NFLX, LLY, UNH, COST, AVGO, CRM, WMT
- **Sample target:** 2000; expected events/yr ~100-1000

### GEN-rv10spike-dipbuy-cdv-01 — 10d realized-vol-spike dip-buy: call debit verticals on index ETFs / low-vol mega-caps into vol-target deleveraging (weekly hold)

- **Admitted:** 2026-07-18 (cid QNT-0a8a268233f8); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: vol-target, risk-parity, and margin-based deleveraging rules are keyed to trailing SHORT-WINDOW REALIZED volatility, most commonly ~10-21 trading-day windows. When 10-day realized vol (hvs.hv_10d) on broad index ETFs and low-volatility mega-caps spikes to >=15-21% annualized — a genuine tail state for THIS low-beta universe (inventory p95 ~0.19) — these mandates mechanically cut equity exposure regardless of price, and margin calls force additional liquidation. hv_10d is not a proxy for the forced flow; it is the input variable of the deleveraging rule itself. The forced selling pushes spot below fair value; as the spike days roll out of the trailing window and mandated selling exhausts, spot mean-reverts over the following 1-2 weeks. A 7-21 DTE call debit vertical (~55-delta long / ~30-delta short, same expiry) monetizes the reversal with defined risk; the long/short legs largely offset the elevated front-month vega, so we are not paying the panic IV the way a naked long call would, and the post-spike IV crush helps the spread converge to intrinsic. (2) Who loses and why they transact anyway: the losing side is the forced sellers of index exposure and the late buyers of near-dated protection — vol-targeters and risk-parity funds whose leverage rule is contractually keyed to trailing realized vol, margin-called leveraged holders, redemption-driven funds, and hedgers whose risk committees demand puts after drawdowns. They transact at these prices because their constraints are mandated, not valuation-driven; the market-maker selling us the call spread is hedged and passes the stress-state risk premium through. (3) Persistence: the deleveraging rules are structural and public, vol-target AUM has grown rather than shrunk, margin/redemption mechanics do not adapt to the anomaly, the flow recurs every vol spike, and arbitrage capital is scarcest precisely in the trigger state (drawdown + spiking realized vol), so the post-capitulation reversal premium is not competed away. (4) Falsifiable prediction: conditional on hv_10d >= threshold (grid 0.15/0.18/0.21 annualized) in this low-vol universe, the 7-21 DTE call debit vertical held to expiry produces positive post-cost expectancy with exit-time distribution centered in the 5-10 trading-day band and survives 2x base costs; flat/negative conditional drift, or an edge existing only below the cost floor, falsifies it. MATERIAL DIFFERENCES from acknowledged burials: GEN-ivstress-pcs-01 was a SHORT-VOL put credit spread on an IMPLIED-vol percentile trigger — different dataset/column (implied percentile vs realized hv_10d), opposite exposure (short-vol premium capture with short-put tail vs directional long-delta defined-risk debit). GEN-termslope-calm-condor-01 was a CALM-regime positive-term-slope iron condor — different dataset/column, opposite regime, short-vol structure. Neither buried edge used realized vol nor a directional debit structure. Cost/tail note: defined-risk debit; per-event max loss = entry debit; per-event distribution and drawdown to be reported from the engine, not asserted ("not computed" until run). Known-debt: frozen as-of-discovery-end universe bias disclosed per P1.4 (residual liquidity-momentum bias); early assignment not applicable (short call covered by same-expiry deeper long call). Absolute hv threshold is intentionally paired with a low-beta ETF/mega-cap universe so the grid encodes genuine systemic stress, not high-beta always-on noise; disclosed, not hidden. Event clustering across correlated index products is acknowledged — the memo's drift-null and per-event distribution must treat clustered trigger days honestly.
- **Trigger:** hvs.hv_10d >= grid[0.15, 0.18, 0.21]
- **Structure:** debit_vertical
- **Universe:** SPY, QQQ, IWM, DIA, XLF, XLK, XLE, XLI, XLV, XLY, XLP, XLU, EEM, EFA, AAPL, MSFT, JPM, JNJ, PG, KO
- **Sample target:** 1500; expected events/yr ~120-500

### GEN-hvregime-longput-etf-01 — Persistent-vol regimes vs anchored put-writers: long index-ETF puts 25-60 DTE when 60d realized vol is elevated

- **Admitted:** 2026-07-21 (cid QNT-17b3e382c214); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: volatility regimes are persistent at the quarterly scale — when 60-day realized vol (hvs.hv_60d) on broad index ETFs is elevated, the conditional distribution over the next 2-8 weeks carries both higher vol and fatter left tails (vol clustering + the leverage/feedback effect). The dominant option-supply flows on index products — put-write indices (PUT/WPUT-style), covered-call income ETFs, and short-vol yield overlays — sell premium continuously at prices anchored to long-run average premia and to distribution targets, so monthly-tenor index puts systematically underprice regime persistence once realized vol has shifted up. Buying ~40-delta, 25-60 DTE ETF puts in the elevated-regime state purchases vega and crash convexity below regime-fair value. The universe is deliberately ETF-only so the absolute HV threshold is a coherent cross-sectional regime filter (index-scale vol, matching the observed 0.10-0.23 hv_60d range). (2) Who loses and why they transact anyway: systematic index put-sellers and derivative-income mandates are the counterparties — their charter is continuous premium harvesting on exactly these ETFs, so they keep writing puts through the elevated regime at anchored prices rather than stepping aside; dip-buyers supply the delta on the other side out of anchoring to recent higher prices. Both transact for mandate/behavioral reasons, not because the price is fair for the regime in force. (3) Persistence: the flows are structural — put-write and income products cannot pause selling without abandoning their product; exploiting the underpricing requires holding negative-carry long-vega positions through noisy multi-week windows with lumpy payoffs, which fast capital declines; vol clustering itself is a physical market property that cannot be arbitraged away. (4) Falsifiable prediction: long puts (~40-delta), 25-60 DTE (closest to 45), entered at crossed-spread ask on index/sector ETFs when hvs.hv_60d > threshold (bounded, reachable grid 0.14/0.16/0.18/0.20 within the observed 0.0975-0.2321 range, p95=0.194), settled at expiry on RAW close, beat the drift-null (matched unconditional long-put entries) post-cost and clear LOCK-027 (AUC>=0.55, path-IC>=0.04, DSR>0.95, post-cost Sharpe>1.0, plus disjoint-OOS delta-1 leg). If monthly index IV already fully prices regime persistence (conditional entries do not beat unconditional post-cost), the mechanism is falsified. HONESTY NOTES: conditional event frequencies and the IV-response lag were NOT computed this cycle (vol columns did not materialize on my lake handles; grid and expected-events band derive from inventory percentile stats only); long puts fight positive index drift — the drift-null comparison is exactly the falsification test; long-premium structure has no early-assignment exposure; standing P1.4 frozen-universe liquidity-momentum bias applies; W=21 default liquid_priced universe; ETF-only universe declared in prereg, not discovered post hoc.
- **Trigger:** hvs.hv_60d > grid[0.14, 0.16, 0.18, 0.2]
- **Structure:** long_put
- **Universe:** SPY, QQQ, IWM, DIA, MDY, EEM, EFA, FXI, EWZ, XLE, XLF, XLK, XLI, XLV, XLY, XLP, XLU, XLB, SMH, XBI, KRE, XRT, GDX, TLT, HYG
- **Sample target:** 240; expected events/yr ~20-120

### GEN-etf-volflush-pcs-01 — ETF capitulation-volume reversion: 3-7 DTE put credit vertical after a forced-flow volume spike

- **Admitted:** 2026-07-22 (cid QNT-fe5cb7f74b5d); autonomous generation, validated, generated=True
- **Family:** dealer_flow
- **Mechanism:** (1) Economic mechanism: extreme share volume in broad index/sector ETFs marks forced-flow days — vol-target and risk-parity deleveraging, margin and stop liquidations, and hedging cascades that transact through the ETF wrapper because it is the fastest liquidity venue. Elevated ETF volume is empirically concentrated on down/stress days (the volume-volatility-negative-return nexus), and dealers who absorb this one-sided flow mark down spot and mark up short-dated put premium to get paid for inventory risk. The forced flow is finite: once mandates are rebalanced and margin calls are met, the pressure exhausts over the next 2-4 trading days, spot partially reverts, and the dealer risk premium embedded in 3-7 DTE downside options decays. A defined-risk put credit vertical (short ~30-delta, long ~15-delta) entered at the close of the volume-spike day monetizes both the reversion and the premium decay at exactly the book's horizon. The ETF-only universe makes the trigger structurally non-earnings-adjacent (ETFs have no earnings), complying with LOCK-045 OD-A without any earnings feature. (2) Who loses and why they transact anyway: vol-target/risk-parity funds whose mandates force selling into volume spikes; margin-called and stopped-out leveraged holders; asset owners whose IPS forces post-drawdown protection buying — all price-insensitive at the moment of trade because mandate, margin, or career risk binds harder than price. (3) Persistence: the losing flow is constraint-driven and renews every stress episode; monetizing it requires selling downside premium into visible panic, when risk capital is scarcest and tail risk most salient — a compensated risk premium, not an arbitrage, so it is not competed away. (4) Falsifiable prediction: conditional on daily ETF volume >= threshold in this universe, a 3-7 DTE put credit vertical entered at crossed-spread fills and held to expiry produces positive post-cost expectancy with win rate above the credit-implied breakeven; if the conditional expiry P&L fails the gate (post-cost Sharpe <= 1.0 or DSR <= 0.95, or the disjoint-OOS leg fails), the hypothesis is false. Biases disclosed: absolute share-volume thresholds are scale-heterogeneous across ETFs — the universe is deliberately restricted to the highest-volume ETF wrappers so each grid cell selects genuine flow extremes, and share-count regime drift (volume trends over the decade) is a known confound the discovery/OOS split must survive, stated ex ante, not tuned post hoc; frozen liquid_priced universe as-of discovery end (P1.4 standing flag); early assignment of short American-style ETF puts not modeled (small at 3-7 DTE, defined risk); conditional event counts by threshold not computed from the lake this cycle (compute exposes no threshold-count op) — expected_events_per_year is an ex-ante band from the inventory volume quantiles (p50~76M, p95~116M on the sample symbol) and is flagged as estimate; all four grid cells counted in the trial manifest; capacity: SPY/QQQ/IWM-class chains at 3-7 DTE are the deepest listed option markets, not binding at book size; cost model per config/costs.yaml, crossed-spread entries; per-strike liquidity gate applies at actual traded legs.
- **Trigger:** dailies.volume >= grid[9e+07, 1.1e+08, 1.3e+08, 1.5e+08]
- **Structure:** put_credit_vertical
- **Universe:** SPY, QQQ, IWM, EEM, XLF, XLE, FXI, EWZ, HYG, KRE, GDX, XBI
- **Sample target:** 300; expected events/yr ~30-250

### GEN-defvol-regime-pdv-01 — Defensive-Name Vol-Regime Continuation: buy 25–45 DTE put debit verticals when trailing-month realized vol in low-beta mega caps is at regime highs

- **Admitted:** 2026-07-22 (cid QNT-9011ea5b956a); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) Economic mechanism: volatility clusters at the monthly horizon — when the trailing-month realized vol (hv_20d) of a LOW-BETA defensive mega cap (staples/healthcare/utilities/megacap financials, names whose normal hv_20d runs ~10-15% annualized) rises into the 15-20%+ band, it marks a broad institutional de-risking regime, because defensive names only realize that vol when vol-target, risk-parity and drawdown-constrained portfolios are actively de-levering across the book. That de-levering is mechanically slow (committee governance, scheduled rebalance windows, margin schedules), so the state predicts both continued elevated realized vol and negative drift over the following 2-8 weeks. The option market's marginal seller in this state is the IV-rank-anchored income seller who reads post-rise IV as 'rich' against the name's unconditional 1-year distribution and sells puts into the regime; conditional on the regime, the volatility risk premium compresses or inverts (stress-state realized >= implied), so the put side is under-, not over-priced for the state. A 25-45 DTE 40-delta/20-delta put debit vertical monetizes the negative conditional drift with largely offsetting vega across the two legs (mitigating the 'buying expensive vol' objection) at defined risk. The universe is deliberately restricted to defensive/low-beta mega caps so the hv_20d 0.15-0.20 grid is a genuine regime extreme for every member (for high-beta names those levels are unconditionally normal and the trigger would be dishonest — that restriction is declared here in prereg, not discovered post hoc). (2) Who loses and why they transact anyway: IV-rank/percentile-mandated premium sellers (income overlays, covered-strangle and CSP programs whose rulebooks fire when rank is high) anchor on the unconditional vol distribution rather than the regime-conditional one; dip-buyers anchored to pre-stress prices in 'safe' blue chips supply the delta. Both transact by mandate/heuristic, not state-conditional valuation. (3) Persistence: IV-rank selling heuristics are commercialized, retail- and overlay-institutionalized, and sticky; deleveraging cascades take weeks by construction; taking the other side requires being short 'safe' blue chips into elevated vol — career- and mandate-expensive, so the state-conditional discount is not arbitraged away. (4) Falsifiable prediction: conditional on hv_20d >= threshold (grid {0.15, 0.17, 0.19, 0.20}, all within the observed column range, upper tail vs reference p50 ~0.117), 25-45 DTE 40/20-delta put debit verticals entered at crossed spread earn positive post-cost expectancy clearing LOCK-027 including the disjoint-OOS delta-1 leg (conditional forward drift negative beyond drift-null); if defensive-name vol spikes resolve as V-shaped recoveries with flat-to-positive drift, the verticals bleed their debit and the memo FAILs. Honest notes and declared biases: per-symbol hv_20d distributions NOT COMPUTED (field-level lake pulls returned only trade_date/ticker on the probe; grid rests on inventory reference stats and the declared defensive-universe restriction; if realized event counts run narrower than estimated, UNDERPOWERED parking is accepted). Events cluster in stress tapes — clustering deflates effective n; drift-null binomial + honest sqrt(events/yr) annualization apply. Long-only defined-risk debit structure: no early-assignment bias. Standing P1.4 universe-freeze liquidity-momentum bias acknowledged — it is conservative (anti-flattering) for a short-drift hypothesis. Per-strike liquidity gate applies at both traded legs; engine skips are honest sample loss and will be reported.
- **Trigger:** hvs.hv_20d >= grid[0.15, 0.17, 0.19, 0.2]
- **Structure:** put_debit_vertical
- **Universe:** KO, PEP, PG, JNJ, MRK, WMT, COST, MCD, T, VZ, SO, DUK, WM, ABT, MDT, MMC, CL, KMB, GIS, SYY, ED, AEP, XOM, CVX, JPM, BAC, CSCO, IBM, V, MA, HD, LOW, UNP, HON, GILD
- **Sample target:** 200; expected events/yr ~20-150

### GEN-ivrankhigh-condor-01 — Elevated-IV-rank premium harvest: 25-45 DTE iron condors when 1-year IV percentile is high

- **Admitted:** 2026-07-22 (cid QNT-49f89603867f); autonomous generation, validated, generated=True
- **Family:** vol_pricing
- **Mechanism:** (1) ECONOMIC MECHANISM: The single-name volatility risk premium is time-varying and widest when a name's implied vol sits high in its own 1-year distribution. When ivrank.iv_pct >= 70-95, protection demand has been bid procyclically — VaR- and drawdown-rule-driven hedging, recency-anchored insurance buying after realized shocks — while vol supply is procyclically withdrawn (dealer risk budgets contract as margins expand). Implied at the monthly tenor then systematically overshoots subsequently realized vol, and because iv_pct is each name's OWN percentile, the trigger is cross-sectionally normalized (no absolute-vol heterogeneity bias). A delta-neutral iron condor (30-delta shorts, 16-delta wings, 25-45 DTE, closest to 30) sells both overbid wings with strictly capped risk and settles into the reversion of implied toward realized over the 2-6 week horizon. (2) WHO LOSES AND WHY THEY TRANSACT ANYWAY: Reactive, constraint-bound hedgers: institutions whose risk mandates force protection purchases AFTER vol has already risen (breaching the mandate costs more than the premium), and recency-anchored discretionary buyers insuring the move that already happened. Their demand is compulsory and timing-inelastic, so they pay percentile-peak prices knowingly. (3) WHY IT PERSISTS: The losing flow regenerates structurally — procyclical risk rules are not repealed for being expensive — and the natural suppliers of vol are capital-constrained exactly when iv_pct is high (post-shock margin expansion, tighter risk budgets), a limits-to-arbitrage configuration that prevents the premium from being competed away when it is largest. Defined-risk wings cap the tail, which is what lets a systematic seller survive the shocks-that-continue that eliminate naked sellers and thereby preserve the premium. (4) FALSIFIABLE PREDICTION: Across the enumerated liquid single-name universe (liquid_priced filter, W=21), iron condors with 30-delta shorts / 16-delta wings, 25-45 DTE (closest to 30), entered at crossed-spread credit on days where iv_pct >= threshold (grid 70/80/90/95), settled at expiry on the RAW close, will show post-cost expectancy exceeding the unconditional same-structure condor baseline and clear the LOCK-027 gate including the disjoint-OOS delta-1 leg; if high-rank conditional condor P&L does not beat the unconditional baseline, or OOS vol continuation erases the conditional premium, the hypothesis is dead and the FAIL is published. HONESTY NOTES: (a) Early-assignment bias documented per SHARED charter: the condor is short American-style equity options; the engine settles at expiry and does not model early exercise — short calls near ex-dividend and deep-ITM short legs after adverse moves carry unmodeled assignment risk; dividend payers in the universe are flagged for attribution review. (b) Per-symbol materialization of vol columns was unavailable through my query handles this cycle (q1-q3 returned only trade_date/ticker/close); the event-rate band is estimated from inventory distribution stats (reference series iv_pct p50=14.29, p95=87.18, max=100) scaled to ~68 names x 252 days — estimates, not computed counts; if realized counts land below powered-sample guidance the verdict is UNDERPOWERED/parked, not forced. (c) Per-strike liquidity gate applies at ALL FOUR condor legs; engine skips (no eligible expiry, crossed wings, non-positive credit, missing quotes) are honest sample loss and will be reported — high-iv_pct entries have wide markets and the crossed-spread credit must clear the declared cost basis (config/costs.yaml) or the result is FAIL, not excused. (d) Standing P1.4 universe-freeze liquidity-momentum bias acknowledged. (e) The elevated-vol regime restriction IS the prereg trigger, not a post-hoc discovery.
- **Trigger:** ivrank.iv_pct >= grid[70, 80, 90, 95]
- **Structure:** iron_condor
- **Universe:** AAPL, MSFT, NVDA, AMZN, GOOGL, META, TSLA, AVGO, AMD, JPM, BAC, GS, MS, WFC, C, XOM, CVX, COP, SLB, EOG, CAT, DE, HON, GE, BA, LMT, RTX, UNH, LLY, JNJ, MRK, PFE, ABBV, TMO, AMGN, WMT, COST, PG, KO, PEP, MCD, HD, LOW, NKE, SBUX, DIS, NFLX, CRM, ORCL, ADBE, INTC, QCOM, TXN, MU, CSCO, IBM, V, MA, PYPL, UPS, UNP, FDX, LIN, FCX, NEM, T, VZ, TMUS
- **Sample target:** 1000; expected events/yr ~150-2000
