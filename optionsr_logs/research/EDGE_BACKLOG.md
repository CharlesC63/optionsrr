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
- **structure:** put_credit_vertical (deck: short ~|Δ|30 / long ~|Δ|15 in a
  7–14 DTE band — LIVE in this PR: the seed entry carries `short_delta=0.30 /
  long_delta=0.15 / target_dte=10 [7, 14]`, the sim joins the None-defaulting
  expiry-policy convention, and the runner forwards them through) · menu
  alternate: long_call
- **stops:** deck GTC buyback at 80% max profit, out by Wednesday of expiry
  week, never hold to expiration — documented only; the v1 campaign uses the
  sim's own hold-to-expiry intrinsic settlement ·
  **sample_target:** 25 · **universe:** the 22-ETF chain universe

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
