# PRE-REGISTRATION — SPX 0DTE scalp signal study (2026-06-04)

**THIS FILE IS THE AUDIT ANCHOR. It is committed BEFORE any backtest code or
result exists — the git timestamp separation is the pre-registration proof.**
Once committed, the design below is frozen: no grid widening, no trigger search,
no post-hoc threshold changes. **At most ONE pre-result spec correction** is
permitted, documented inline, before any Stage-B run. **A FAIL verdict is an
acceptable, reportable outcome.**

- **Type:** THESIS / predictive work — the first of the 0DTE track. Full AFML
  rigor (manual §5): honest N, bounded grid, purged CPCV, DSR at the true trial
  count, path-level inference.
- **Mutates nothing:** no charter/LOCK/registry/`lock_manifest.txt`. Survivors do
  NOT auto-advance — advancement is a separate operator decision gated on the
  forward paper protocol.
- **Origin:** operator scalp requirements + "both structures" + POWER-window
  amendment + "options always ORATS" final ruling (2026-06-04); data foundation
  #106/#108/#109; evidence grades from `FLOW_SERVICES_RESEARCH_2026-06-04.md`.

## 1. Data tiers (do not blur)

- **Tier-H (historical — claims allowed):** the 21 bar-indicator families on
  **2 years of I:SPX minute bars** (`load_intraday("I:SPX", res, source="auto")`,
  2024-06-03 → 2026-06-03, 194,239 1m / 38,852 5m RTH bars, dups=0) + ORATS EOD
  smiles. This is the backtest. The SPY×10 proxy is PROHIBITED here.
- **Tier-F (forward — NO historical claims):** flow / GEX / charm / dark-pool
  features (§7). The capture store started 2026-06-04 — there is **no history**.
  These are REGISTERED now (definitions frozen) and evaluated ONLY on accruing
  capture + the paper protocol. No Tier-F backtest number is reported.

## 2. Underlying, bars, frequency

- Underlying: **I:SPX** (the real index; SPXW PM-settled 0DTE is the traded
  instrument). Sleeve-native frequency per manual §5.1 = **5-min time bars**.
- Triggers, windows, holds, path-IC are all computed on the 5-min series.
- All indicator signals are causal (truncation-invariant, enforced by the #105/
  #107 suites): the signal at bar `t` uses only bars `≤ t`; forward returns use
  `t → t+H` (the future), so IC measures genuine predictive power.

## 3. Time-of-day windows (ET, pre-registered — 4 windows)

| Window | ET range |
|---|---|
| OPEN | 09:30–10:15 |
| MIDDAY | 10:15–14:00 |
| CHARM | 14:00–15:30 |
| POWER | 15:30–16:00 (operator amendment — late session tradeable, adjudicated as its own window) |

A trigger event is assigned to the window containing its bar's ET timestamp.

## 4. Hold grid (pre-registered — 5 tiers)

`{5, 10, 15, 30, 60}` minutes = `{1, 2, 3, 6, 12}` 5-min bars. The hold is the
time-stop. Forward return for a long event at bar `t`, hold `H` bars:
`r = (close[t+H] − close[t]) / close[t]`; for a short event, `r = −(…)` (so a
correct directional call ⇒ positive `r`). Events whose `t+H` exceeds the session
close (16:00 ET) are truncated at the close print (no overnight carry; 0DTE).

## 5. Trigger table (21 indicators × long/short — FROZEN, no trigger search)

One canonical long trigger + its mirror short per indicator, derived from each
indicator's primary documented signal. **Parameters: canonical defaults +
documented intraday presets ONLY** (`SqueezeUltraParams.intraday()` is the only
intraday preset that exists; all others use canonical defaults applied per-bar on
the 5-min series, per #107 catalog). `edge` = the signed continuous ranking
variable used for path-IC; where a primary is purely ternary, `edge` is the
signed event indicator and path-IC is flagged event-conditional.

### tos layer (13)

| # | Indicator | edge (IC rank var) | LONG fire | SHORT fire (mirror) |
|---|---|---|---|---|
| 1 | SqueezeUltra `.intraday()` | `histogram` | `histogram` crosses >0 & `is_bullish` & `squeeze_type≥1` | `histogram` crosses <0 & !`is_bullish` & `squeeze_type≥1` |
| 2 | ReadyAimFire | `fire` | `fire==+3` | `fire==−3` |
| 3 | QuantPivots | `position` | `position` crosses up to ≥+1 | crosses down to ≤−1 |
| 4 | MomentumContinuation | `signal` | `signal==+1` | `signal==−1` |
| 5 | MomentumReversal | `momentum_reversal` | `==+1` | `==−1` |
| 6 | TenXBars | `color`×`adx` | `color==+1` (DI+>DI−, ADX>20) | `color==−1` |
| 7 | HolbLohb | `signal` | `buy_signal==1` | `sell_signal==1` |
| 8 | SamCloud | `cloud_diff` | `values` crosses to +1 | crosses to −1 |
| 9 | TrueMomentum | `tm − tm_signal` | `trend_dir` crosses to +1 | crosses to −1 |
| 10 | SwingLevels † | `swing_low_confirmed − swing_high_confirmed` | `swing_low_confirmed==1` | `swing_high_confirmed==1` |
| 11 | TrueMomentumScore | `totalScore` | `totalScore` crosses >0 | crosses <0 |
| 12 | HiLoElite † | `thrust` | `thrust` crosses to +1 | crosses to −1 |
| 13 | EmaFibStack | `state` | `bull_onset==1` | `bear_onset==1` |

### tsp layer (8)

| # | Indicator | edge (IC rank var) | LONG fire | SHORT fire (mirror) |
|---|---|---|---|---|
| 14 | Maec † | `efficient_up − efficient_down` | `market_state_code==1` (DEMAND) ∨ `efficient_up` | `==2` (SUPPLY) ∨ `efficient_down` |
| 15 | Turtle | `close − chan_mid` (chan_mid=(chan20_hi+chan20_lo)/2) | `system1/2_entry_signal==1` | mirror low-breakout: `low < prior chan20_lo` |
| 16 | KdeSupportResistance † | signed dist to nearest level (support +, resistance −) | `dist_to_nearest_support ≤ 0.05% of spot` & `s1_strength≥0.5` | `dist_to_nearest_resistance ≤ 0.05%` & `r1_strength≥0.5` |
| 17 | GannSwing | `swing_direction` | `swing_turn_up==1` | `swing_turn_down==1` |
| 18 | HarmonicPatterns † | `pattern_dir` | `pattern_dir==+1` on a new `pattern_code` fire | `pattern_dir==−1` on a fire |
| 19 | ChandeAdaptiveDonchian | `(close − mid_channel)/(upper−lower)` | `chad_up==1` | `chad_down==1` |
| 20 | MaLines (flagged-canonical) | `stack_state` | `long_trigger==1` | `exit_trigger==1` |
| 21 | DailyPivots (flagged-canonical) | `close − pivot_p` | `close` crosses above `s1` | `close` crosses below `r1` |

† path-IC for these is **event-conditional** (ternary edge); the binding Stage-A
gate for them is the directional hit-rate significance + event count (below), with
path-IC reported but flagged.

## 6. Structures + strike rules (Stage-B — FIXED, no strike search)

Both families, on each Stage-A passer:

- **Directional (debit vertical):** buy the **first OTM** strike in the trade
  direction, sell the **second OTM** strike (width = 1 strike interval = the SPX
  5-pt grid → 5 pts). Long-call vertical for longs; long-put vertical for shorts.
- **Premium-selling (credit vertical / iron fly):** sell the **nearest-25Δ**
  short strike (from the frozen prior-EOD smile), buy protection **10 pts** wider
  (fixed). Credit put-spread for a bullish lean, credit call-spread for bearish;
  the symmetric two-sided sale is the **iron fly** centred on the ATM strike.

All strikes snapped to the SPX 5-pt grid. Widths are FIXED above — no width or
delta search.

## 7. Exits (FIXED — exactly two policies)

(a) **Time-stop** at the hold tier (§4); (b) **one level-invalidation stop** —
exit if price breaches the **entry bar's opposite extreme** (long: `low <
entry_bar_low`; short: `high > entry_bar_high`). No trailing, no second target.

## 8. Cost model (mandatory — all Stage-B results NET)

Per-trade cost = **crossed half-spread**, measured from the captured ORATS/UW
chain snapshots (`data/capture/zero_dte/chain`, recent days) bucketed by
**moneyness × time-of-day window**, applied per option leg at entry AND exit, plus
a **slippage floor** (min 1 tick = $0.05 per leg per side). The frozen-smile
pricer's documented error bands (day-1 calibration: abs mean ≈ 5.98 / ATM ≈ 7.57
SPX pts) are propagated to **PnL confidence intervals** — pricer marks are never
presented as measured fills. Capture history is thin (started 2026-06-04); the
bucketed half-spreads are calibrated on what is captured + the floor, and this
thinness is reported.

## 9. Stage-A pass rule (underlying screen — pre-registered)

For each cell `(indicator, direction, window, hold)`:
- Compute `n_events`, directional `hit_rate` (mean `r>0`), `mean_ret`, and
  **path-IC** = Spearman(`edge` at in-window bars, forward return) over the
  concatenated OOS path (rule-based side ⇒ full in-window series is OOS; purged
  CPCV `PurgedCPCV(6,2,0.01)` is run for fold-stability reporting, not refitting).
- **PASS iff ALL of:** `path-IC ≥ 0.04` AND `n_events ≥ 30` AND one-sided binomial
  `hit_rate > 0.50` at `p < 0.05`. (For † event-conditional rows, substitute the
  event-conditional IC; the hit-rate + count gates are binding.)
- **Every Stage-A cell is reported** (pass or fail) and **counts toward N_study.**

## 10. Stage-B advancement gate (four-metric ship rule — passers only)

Per `(passer × structure × hold × window)`, on NET option PnL:
- **AUC ≥ 0.55** (where a classification framing applies — directional win/loss),
- **path-IC ≥ 0.04** (signed edge vs net PnL),
- **DSR > 0.95**, `deflated_sharpe(net_pnl, trial_count = N_study, "pearson")` —
  **deflated at the FULL final N_study**,
- **net Sharpe > 1.0** (annualised by events/year).
A cell ADVANCES (study-internal "survivor") only if ALL four hold. Every cell is
reported with CIs incorporating the pricer error bands. No cherry-picking.

## 11. N_study (the honest trial count)

- **Stage-A:** 21 indicators × 2 directions × 4 windows × 5 holds = **840 cells.**
- **Stage-B:** 2 structures × P passers (P unknown until Stage-A runs).
- **N_study (final) = 840 + 2·P.** Every Stage-B DSR is `deflated_sharpe(net_pnl,
  trial_count = N_study, "pearson")` — the **study-internal N_study is the binding
  deflation count**, computed in code and recorded in the results.
- The global `optionsr_logs/trial_manifest.json` is incremented **once** at study
  close to register the campaign (`log_trial.py`'s sole-legal-writer granularity
  is +1 per completed backtest campaign; the script is not modified). The binding
  N_study=840+2·P is documented in this pre-registration and the results record —
  the +1 manifest bump registers the campaign, while N_study is what deflates the
  DSR. The manifest commit carries the `X-Trial-Logged-By: log_trial.py` trailer.

## 12. Kill criteria (pre-registered)

- If **0 Stage-A passers** → study FAILS at Stage-A; no Stage-B; report and stop.
- If Stage-A passers exist but **0 clear the four-metric gate at N_study** → study
  FAILS at Stage-B (the expected outcome under honest multiple-testing of a broad
  indicator sweep). Reported, cemetery updated.
- Any cell that fails is appended to `data/cemetery.parquet` with its config.

## 13. Tier-F registered features (forward only — NO historical claim)

Frozen definitions, evaluated on accruing capture + paper protocol:
- **PRIMARY (Tier-A mechanism): signed delta-notional flow (HIRO-equivalent)** —
  per minute `Σ side_sign × delta × size × 100 × spot` (mid/no-side = 0), rolling
  5/10/30-min windows; lines total / 0DTE-only / call / put; **divergence vs
  price** (price slope vs flow slope over the window → CONFIRMING/DIVERGING/FLAT).
  Source: UW `/stock/SPX/greek-flow` (+ `/greek-flow/{expiry}` for 0DTE);
  fallback interval-flow / market-tide.
- **CONDITIONING (Tier-B): dealer gamma regime** — sign + 30-day percentile of
  front-expiry net GEX; distance of spot to flip; **OI-GEX vs
  directionalized-volume-GEX divergence** → DAMPENING/AMPLIFYING/TRANSITION.
- **CHARM (Tier-B−):** net 0DTE charm sign × time-of-day (14:30+); pin-drift
  toward the charm-meet/max-pain zone.
- **EXPLORATORY (Tier-C, labelled):** gamma-flip cross as directional trigger,
  max-pain drift, straddle-center anchor, dark-pool level interactions.
The harness outputs **daily forward scorecards** the paper protocol consumes; no
backtest metric is computed or claimed for any Tier-F feature.

## 14. Spec-correction budget

At most ONE pre-result spec correction, documented inline here with a timestamp,
before any Stage-B run. Beyond that, the design is immutable for this study.
