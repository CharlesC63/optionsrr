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
