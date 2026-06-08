# Meta-Label Feature Catalog — the most granular sub-parts of every indicator family

**Status:** instrument catalog (no predictive claims). **Source of truth:** extracted
2026-06-07 by running every built indicator's `compute()` and dumping `metadata` keys —
this is the code's actual atomic inventory, not the docs' summary counts.
**Sanctioned use (binding, per the rotation-instruments scope guard + LOCK-017
framing):** these sub-parts are candidate **meta-label FEATURES** — context variables
that predict whether a FIXED entry stream's trades win — and display instruments. They
are NOT entry signals and may not enter any study grid without a fresh prereg.

**Why granular beats composite (audit-informed):** the 2026-06-07 validation audit
found 7–10 of the 21 study triggers emit a CONSTANT edge value at their fire bars —
the composite buy/sell trigger throws away every graded sub-signal inside the family.
The information lives one level down, in the columns below. Meta-labeling is the
sanctioned way to use it: entries stay frozen (KDE OPEN long — the one validated
setup), features explain conditional outcomes.

**Feature transforms (apply uniformly):**
- *Levels* (prices) → signed distance from close in ATR(14) units: `(close − level)/ATR`.
- *Ages/bars-since* → as-is, capped at 50.
- *Binary states/events* → as-is {0,1}; *latched directions* → {−1,+1}.
- *Counters/scores* → as-is (already bounded).
- Everything causal; computed on the entry bar only; no forward information.

---

## Group 1 — `tos` (ThinkOrSwim batch, 13 families, 212 sub-parts)

| Family | Sub-parts | Most granular informative unit (the atom) | Top meta-label candidates |
|---|---|---|---|
| **SqueezeUltra** (20) | bb_mid/stdev/upper, kc_upper_{high,mid,low}, bolkel_delta_{high,mid,low}, ema8/13/21, histogram, shift, sma_basis, squeeze_type, ideal_squeeze, is_bullish, is_ideal, is_sloping_up | `bolkel_delta_*` — the continuous BB-vs-Keltner compression depth at three Keltner widths (the squeeze dots are just its sign) | `bolkel_delta_mid` (compression depth), `histogram` (momentum thrust), `squeeze_type` {0–3}, `is_sloping_up` |
| **ReadyAimFire** (17) | k1v/k2v/k3v, savg/tavg/sc, savgstate, adx_hh, adx_hh_value, f3, matr, fire, major, major_buy/sell, overbought/oversold | `k1v/k2v/k3v` — the three raw stochastic streams the Ready/Aim/Fire stages discretize | `adx_hh_value` (trend energy), `k3v` (slow stream), `savgstate`, `overbought/oversold` |
| **QuantPivots** (15) | h1/h2/l1/l2, above_h1/h2, below_l1/l2, ave_up/ave_down, up_sd/down_sd, period_open, period_count, insufficient_data | `ave_up/ave_down` + `up_sd/down_sd` — the per-period expansion statistics that GENERATE the pivots | dist-to-`h1`/`l1` (ATR units), `above_h1`, `below_l1` |
| **MomentumContinuation** (14) | bb_upper/mid/lower, bb_std, percent_b, bb_upper_age/lower_age, macd_value/avg/diff, volume_avg, volume_surge, buy, sell | `percent_b` — continuous band position (the buy trigger is a banded crossing of it) + `macd_diff` | `percent_b`, `macd_diff`, `volume_surge`, `bb_upper_age` |
| **MomentumReversal** (13) | upper_band/midline/lower_band, sdev, holb, lohb, closed_above_holb, closed_below_lohb, prior_high_age/low_age, bull_reversal, bear_reversal, signal | `sdev` (band stretch) + the `prior_*_age` clocks — reversal quality is stretch × staleness | `sdev`, `prior_high_age`, `closed_below_lohb` |
| **TenXBars** (11) | adx, plus_di, minus_di, pdot, volume_avg, volume_pct, volume_strength, color, long, short, signal | `plus_di − minus_di` spread + `volume_pct` — the bar color is their double threshold | DI spread, `adx`, `volume_pct` |
| **HolbLohb** (14) | holb, lohb, channel_high/mid/low, highest_21/lowest_21, high_bar/low_bar, closed_above_holb/below_lohb, buy_signal, sell_signal, signal | `holb`/`lohb` levels + `high_bar`/`low_bar` ages — high-of-low-bar logic is level + recency | dist-to-`holb`/`lohb`, `channel_mid` distance |
| **SamCloud** (5) | fast_ma, slow_ma, cloud_diff, cloud_bull, signal | `cloud_diff` — continuous cloud thickness (bull/bear is its sign) | `cloud_diff` (in ATR), `cloud_bull` |
| **TrueMomentum** (30) | tm, tm_signal, spread, a1/a2/a3, atr_up/atr_down/atr_trail, trend_active, trend_direction, cross_up/down, higher_close, bull/bear_div, bull/bear_double, bull/bear_osc_only, bull/bear_trap, bullish/bearish_override, caution, divergence, extreme, trap, new_bull/bear_signal | `tm` vs `tm_signal` `spread` + the typed event taxonomy (div/double/trap/override) — richest event vocabulary in the suite | `spread`, `extreme`, `divergence` {−1,0,+1}, `trap`, `trend_direction` |
| **SwingLevels** (8) | swing_high/low, swing_high/low_confirmed, swing_high/low_pivot, bars_since_swing_high/low | confirmed pivot LEVELS + `bars_since_*` clocks | dist-to-`swing_high_pivot`/`swing_low_pivot`, `bars_since_swing_low` |
| **TrueMomentumScore** (37) | total_score, base_score, momo, score, trend, true_trend, tm_part/macd_part/ma_grid_part/atr_trail_part/ma_bull_part/ma_bear_part/hilo_thrust_part, ma_bull_count/bear_count, macd_line/signal/histogram, ma_ema10/20, ma_sma50/200, tm_a3/tm_ema/tm_TO_A/B/C, tm_true_momentum, hilo_slow_d (+cycle), hilo_any_buy/sell, hilo_HLP_A/B, hilo_thrust_state, atr_trail_stop, total_score_label | the SEVEN `*_part` components — the composite score is their sum; the parts are the granular votes | `total_score`, `ma_grid_part`, `hilo_thrust_part`, `macd_part` |
| **HiLoElite** (15) | slow_k, slow_d, slow_k_x, slow_d_x, ob_os_band, buy_count, sell_count, any_buy, any_sell, confirmed, strong, strong_direction, extreme, slingshot, thrust | `slow_d` + its cycle position; `buy_count/sell_count` graded agreement | `slow_d`, `thrust`, `slingshot`, `buy_count − sell_count` |
| **EmaFibStack** (13) | ema_8/13/21/34/55/89, state, bull/bear_aligned, bull/bear_onset, all_rising, all_falling | `state` (graded stack order) + per-EMA distances — alignment is the extreme of a continuum | `state`, dist-to-`ema_21` (ATR), `all_rising`, `bull_onset` |

## Group 2 — `tsp` (TrendSpider batch, 8 families, 110 sub-parts)

| Family | Sub-parts | The atom | Top meta-label candidates |
|---|---|---|---|
| **Maec** (20) | efficiency_ratio, efficient_up/down, efficiency_breakout, absorption_strength, supply/demand_absorption, absorption_breakdown, exhaustion, consolidation, market_state_code, volume_divergence, purple_extreme/reversal/sequence/warning, support_level_1/2, resistance_level_1/2 | `efficiency_ratio` (Kaufman-style, continuous) + `absorption_strength` | `efficiency_ratio`, `absorption_strength`, `market_state_code`, dist-to-`support_level_1` |
| **Turtle** (15) | chan20_hi/lo, chan55_hi, chan10_lo, atr_n, stop_line, units, in_trade, system1/2_entry/exit_signal, long_breakout_signal, pyramid_add_signal, atr_stop_exit_signal | channel-edge distances in `atr_n` units — breakouts are zero-crossings of them | dist-to-`chan20_hi`/`chan10_lo` (N units), `in_trade` |
| **KdeSupportResistance** (27) | s1–s4 / r1–r4 × {price, strength, zone_half_width}, dist_to_nearest_support/resistance, kde_updated | per-level `{price, strength, half_width}` triples — the zone is a graded object, not a line | `dist_to_nearest_support`, `s1_strength`, `s1_zone_half_width`, `dist_to_nearest_resistance` (the validated entry already uses the distance; strength/width are the unexploited atoms) |
| **GannSwing** (7) | swing_direction, swing_line, swing_high/low_level, swing_turn_up/down, bars_since_turn | `bars_since_turn` + dist-to-`swing_line` | `swing_direction`, `bars_since_turn` |
| **HarmonicPatterns** (12) | pattern_code, pattern_dir, ad_xa_ratio, prz_high/low, entry, sl, t1–t4, rr | `ad_xa_ratio` (continuous completion ratio) + PRZ distances | `pattern_code`≠0, `ad_xa_ratio`, dist-to-`prz_low` |
| **ChandeAdaptiveDonchian** (8) | channel_length, vol_rank, upper/mid/lower_channel, offset, chad_up/down | `vol_rank` (the adaptation driver) + `channel_length` (the adapted state) | `vol_rank`, `channel_length`, dist-to-`mid_channel` |
| **MaLines** (13) | ema_10/21/50/200, sma_32/64/128/200, stack_state, above_macro, atr_stop_line, long_trigger, exit_trigger | `stack_state` (graded MA order) + dist-to-`sma_200` | `stack_state`, `above_macro`, dist-to-`ema_50` |
| **DailyPivots** (10) | pivot_p, r1–r3, s1–s3, prior_high/low/close | distances to `pivot_p`/`r1`/`s1` — classic mean-reversion frame | dist-to-`pivot_p`, dist-to-`r1`, `close>pivot_p` |

## Group 3 — `st` (Simpler Trading batch, 7 families — QUEUED, not yet built)

Per `PR-Rotation-Instruments_Lead_prompt.md` (sub-parts as specified there):
**SqueezeRotation** — atom: per-frame `hist_f{1,2,3,4,5,10}` (the 4 counters sum them);
**TrendRotation** — atom: per-frame `osc_f{F}` (ema3−ema10); **TrendSpark** — atom:
`retrace` vs `band` (the latch `dir` discards magnitude); **ProfitZones** — atom:
per-EMA `stretch` vs `ave_stretch` (current vs historical excursion); **LayupChannels**
— atom: the 3 position-in-range percentiles; **HtfKeltner** — atom: `band_pos` (signed,
±1 at rails); **RvolByTime** — atom: `pct_of_ave` (participation vs prior sessions at
the same minute — the strongest candidate FEATURE of the entire universe: it is the
only orthogonal-to-price column in all three groups).

---

## The LOCK-017 meta-label study shape (when pre-registered — NOT authorized by this doc)

- **Entry stream (frozen):** KDE-support OPEN long, 5m — the one validated setup
  (study 1 + #114: 76% dir, 75% reach-10 by 60min). Meta-label = did the trade reach
  +10 SPX pts before the exit ladder closed it?
- **Declared feature set:** ≤ 8 features chosen from the "Top candidates" columns
  above, declared in the prereg, no swaps. Recommended shortlist: `RvolByTime.pct_of_ave`,
  `SqueezeUltra.bolkel_delta_mid`, `TrueMomentumScore.total_score`,
  `KDE.s1_strength`, `KDE.s1_zone_half_width`, `EmaFibStack.state`,
  `Maec.efficiency_ratio`, MarketState vol-tercile (regime page).
- **Method (locked AFML):** triple-barrier labels on the entry stream, PurgedCPCV(6,2,
  0.01), MDA feature ranking, LOCK-027 gates with minBTL/UNDERPOWERED semantics.
  Entry stream n≈177 over 2y ⇒ expect UNDERPOWERED for advancement; the honest goal is
  feature RANKING + paper-protocol enrichment, not a live gate pass.
- Cemetery check first (`data/cemetery.parquet`) — MTF-vote counters as ENTRIES are
  dead (#112); as features on a fixed entry they are a different hypothesis.

*Counts: tos 212 + tsp 110 = 322 built sub-parts across 21 families; st adds ~45 when
built. Sub-part names above are the exact `metadata` keys; treat this file as the
canonical feature namespace for any meta-label prereg.*
