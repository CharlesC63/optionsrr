# PR-0DTE-Visual-Trading-Package — the OptionsRR personal bundle: indicator scoreboard + exit playbook + three-layer TOS suite (Market / Trade / Positioning)

**Branch:** `feat/0dte-visual-trading-package`
**Run AFTER PR #113 merges** (verify). If `PR-Rotation-Instruments` (the `st` package)
has ALSO landed, include its 7 components in the scoreboard; otherwise mark them
"pending st PR" and proceed — do not block on it.

## OPERATOR PIVOT (2026-06-04, recorded — reframes the near-term goal)

> "I want to create visual indicators I can use on thinkorswim to trade 0dte. I want
> to know which indicators work best and if we need to change the settings. 3/5/15
> min candles; enter and hold ~5–10 min, max 60 min; at least 10 SPX points per
> trade. I don't know when to exit or take profit. It's discretionary, based on
> visual charts."

Second operator message (2026-06-04, with TOS screenshots showing ~15 stacked studies):
> "I have a group of indicators… it's hard to make a good decision sometimes. I want
> to develop a complete suite of indicators I would use each day for regime / macro /
> vol (Market) and what I would trade. Complemented by the gamma dashboard. I'm just
> not sure how well these indicators work and I want my own bundle."

**Bundle design philosophy (BINDING): one decision per layer.** The confluence study
(#112, 0/320) showed stacking simultaneous votes adds nothing — the suite's job is to
REDUCE what's on screen to one clear read per layer:
- **Layer 1 — MARKET** (regime/macro/vol): one consolidated chart-header study →
  "trade today or not, fade or follow, full or half size."
- **Layer 2 — TRADE** (3/5/15m execution chart): scoreboard survivors ONLY + levels
  study + trade-assistant → the entry trigger and the exit.
- **Layer 3 — POSITIONING:** the existing gamma dashboard (combo GEX regime, flip,
  walls, whale flow) — already built; the suite documents where it sits in the
  routine, it is NOT rebuilt here.

The near-term product is the **discretionary visual workflow**, not the autonomous
track. Everything in this PR is a **decision aid + descriptive statistics**. **This is
NOT a thesis study:** no pre-registration, no advancement claims, no manifest bump —
and therefore **NO predictive claims anywhere**. Every report carries this honest
header verbatim: *"Descriptive rankings on 2024-06→2026-06 data. NOT validated edges —
the #113 OOS trial showed in-window rankings can vanish out-of-sample (61.6%→50.4%).
The one validated entry remains KDE-support-touch at the OPEN (#110). The N≥30 paper
protocol is the only validator."*

**Binding operator parameters for all analyses:** frames {3m, 5m, 15m}; holds
{5, 10, 15, 30, 60} min (5–10 typical, 60 hard max); favorable-excursion target
**+10 SPX points** (also report it as % of spot); all excursions measured in **I:SPX
points** (label-aligned resample, the study-2 engine's convention), signals computed
on SPY frames (real volume). **Structures the operator actually trades (recorded
2026-06-04): long calls/puts, call/put debit spreads, put/call credit spreads — all
directional.** Task 2.4 translates the +10-pt underlying target into each structure.

## Task 1 — Indicator scoreboard ("which indicators work best, in MY terms")

Reuse the study-2 engine verbatim (`confluence.py` resampler + `triggers` +
event builder; crossing-entry convention). For EVERY canonical indicator (13 `tos` +
8 `tsp`, + 7 `st` if landed) × frame × window (OPEN/MIDDAY/CHARM/POWER) × hold:

- `n_events`, directional hit rate (both directions),
- **median and p75 MFE and MAE in SPX points** within the hold,
- **`reach10_pct` — share of events reaching ≥ +10 SPX pts favorable before the hold
  expires** (the operator's own success criterion),
- net-of-1-tick delta-1 mean/Sharpe (informational column, same conventions as #112).

**Regime conditioning (operator directive 2026-06-04: "each setting or indicator
suite most likely needs to be dynamic based on regime"):** every scoreboard cell is
ADDITIONALLY split by PRE-DECLARED regime bins computed from on-disk data only —
(a) **vol regime:** realized-vol tercile (LOW/MID/HIGH) from trailing 5-day I:SPX
realized vol percentile vs the 2y sample; (b) **trend regime:** daily SPX above/below
the SMA20-50 stack (UP/DOWN/FLAT). Primary split = vol tercile; secondary = trend.
**Min n≥30 per (cell × bin) or the bin is reported as INSUFFICIENT — never
interpolated.** Binding rule: **dynamic = regime-conditional SELECTION of indicators
and regime-SCALED exits, NOT per-regime parameter re-fitting** — canonical settings
stay fixed (the #113 lesson: searched parameters die out-of-sample). Dealer-gamma
regime (the dashboard's DAMPENING/AMPLIFYING) CANNOT condition the historical
scoreboard (capture began 2026-06-04) — record it as a forward-only overlay the
paper log will accumulate.

Outputs: full per-cell CSV (every cell × regime bin reported) +
`docs/zero_dte/INDICATOR_SCOREBOARD.md` — ranked tables PER REGIME (rank by
`hit_rate × reach10_pct`, minimum n≥50 overall / n≥30 per bin), grouped by frame, in
plain language ("LOW-vol uptrend, 5-min chart: X at the open — 61 signals, 58%
direction-right, 19% reached +10 SPX pts within 10 min"). Honest header mandatory.

**Settings dimension (bounded, enumerated — NOT a search):** the frame itself
(3/5/15m) is the main "setting" and is fully covered. Beyond that, probe ONLY the
vendor-documented alternates already in the originals: `SqueezeUltraParams.intraday()`
(length 13) vs daily (21). Nothing else — no grids, no threshold sweeps (that road is
the #113 graveyard). If the scoreboard suggests other settings matter, RECORD the
hypothesis for a future pre-registered study; do not test it here.

## Task 2 — Excursion & exit analysis ("when do I exit / is 10 points realistic")

1. **Baseline reality check:** unconditional distribution of I:SPX absolute excursion
   over 5/10/15/30/60-min windows by session window, 2024-06→2026-06 — so the operator
   knows whether +10 pts in 5–10 min is a normal move or a tail move, per time of day
   — **split by vol-regime tercile** (the same bins as Task 1). Also express the
   target in vol units: report the ATR-multiple equivalent of +10 pts per regime and
   recommend a **vol-scaled target** alongside the fixed one (e.g., "LOW vol: +10 pts
   is a p9X move at 10 min — the realistic target is +N; HIGH vol: +10 pts is median —
   raise the target / widen the stop"). Numbers from the data, not assumed.
2. **Conditional excursion curves** on (a) the validated KDE OPEN long events and
   (b) the top-5 scoreboard cells (post-hoc selection is fine here — these are
   descriptions, not claims): minute-by-minute median/p25/p75 MFE and MAE out to 60
   min; `P(reach +10 by minute m)`; `P(reach +10 eventually | not reached by minute m)`
   — the time-decay table that tells the operator when a trade has gone stale;
   stop interaction: same curves conditional on entry-bar-low NOT breached.
3. **Structure translation table (Task 2.4)** — map the +10-SPX-pt underlying move
   into the operator's actual structures, using ONLY the existing study-1 machinery
   (frozen prior-EOD ORATS smiles ALREADY CACHED from #110 — zero new options pulls —
   + the calibrated spread-crossing cost model). For each cached smile date, price at
   the open and reprice after {+10 pts @ 10 min, +10 pts @ 60 min, 0 pts @ 10/30/60
   min}: (a) ATM long call/put, (b) first-OTM debit vertical (study-1 strike rule),
   (c) ~25Δ credit spread (study-1 rule). Report per structure: median net P&L per
   +10-pt move, breakeven underlying move, and the theta cost of sitting still —
   net of crossed half-spreads AND at patient mid fills (both columns; the #110
   lesson: crossing wide 4-leg spreads is what killed the expression). Plain-language
   conclusion per structure: what a 10-pt move in 5–10 min is worth, and which
   structure fits which setup/hold.
4. **Deliverable: `docs/zero_dte/EXIT_PLAYBOOK.md`** — concrete rules in operator
   language, **organized as one page per regime bin** (the MarketState study tells the
   operator which page applies today), each rule tied to the table that produced it:
   - profit target rule (e.g., "take +10 pts; if +X by minute M, trail" — whatever the
     curves actually support),
   - stop rule (entry-bar-low breach — the studies' validated invalidation),
   - time-stop ladder ("if not +Y by minute M, scratch — historical odds of reaching
     +10 after that drop to Z%"),
   - the 60-min hard max restated,
   - **per-structure exit translation** (from Task 2.4): what the target/stop/time
     rules mean in option P&L terms for long options vs debit verticals vs credit
     spreads, incl. the patient-limit-fills-only rule and when a credit spread (slow,
     theta-paced) does NOT fit a 5–10-min hold.
   - Honest close: these are descriptive exit heuristics; the paper log validates them.

## Task 3 — thinkorswim deliverables (the OptionsRR bundle, personal-use)

1. **`docs/zero_dte/CHART_LOADOUT.md`** — the exact TOS setup PER LAYER: the Market
   workspace (daily/30m SPX chart + the new MarketState study) and the 3/5/15m
   execution charts: which of the operator's ORIGINAL studies to load (his
   ThinkScripts run natively in TOS — reference them by original names from the three
   ORIGINALS files), with which settings (incl. squeeze length 13 intraday), and
   **which to REMOVE** (scoreboard noise — say so plainly; the screenshot-style
   15-study stack is the anti-pattern this bundle replaces), plus the daily generated
   levels study (`OptionsRR_SPX_Levels_*.ts`) and where the gamma dashboard sits.
2. **`OptionsRR_MarketState` ThinkScript (NEW — Layer 1, the regime/macro/vol read):**
   one consolidated chart-header study, static/golden-rendered like the levels
   generator. AddLabel rows (canonical formulas, personal-use, honest header
   "UNVALIDATED context — not signals"):
   - **Trend regime:** daily close vs SMA20/50/200 stack + the TrendSpark ATR-latch
     direction (daily) → one label (e.g., `TREND: UP (3/3 stack, latch +1)`).
   - **Vol regime:** `close("VIX")` level + 5-day change, VIX9D/VIX ratio if the
     symbol is served (probe in TOS; degrade gracefully and document), daily ATR(14)
     percentile vs 1y → one label (e.g., `VOL: LOW & FALLING — fade-friendly`).
   - **Squeeze states multi-TF:** the squeeze on/off state across {D, 4H, 60m, 30m}
     secondary aggregations in ONE label row (consolidates the operator's bottom
     squeeze strip). NOTE the TOS constraint: secondary aggregations must be ≥ the
     chart aggregation — pin the host chart in CHART_LOADOUT and document.
   - **Participation:** the RVOL-by-time label (the §7 staged formula). RVOL needs an
     intraday chart — if it cannot live on the Market chart, place it on the
     execution charts and say so.
   - **One summary bias line** combining the above (honest: a checklist readout, not
     a prediction).
   - **The regime readout doubles as the playbook-page selector:** MarketState must
     display the ACTIVE Task-1 regime bin (vol tercile + trend state, same definitions
     — the vol tercile cutoffs from the 2y sample are hardcoded into the generated
     study with their as-of date) so the operator knows which scoreboard ranking and
     which EXIT_PLAYBOOK page apply today. This is what makes the suite "dynamic by
     regime": the regime switches the page; the indicator parameters never change.
3. **Trade-assistant ThinkScript** (NEW — Layer 2 companion): operator inputs
   `entry_price` (and direction); plots the **+10-pt target line**, the **stop line**
   (configurable invalidation offset; entry-bar-low is manual — document), `AddLabel`
   minute-in-trade counters with the 10-min and 60-min marks + `Alert()` on
   target/stop touch. Golden-tested rendered string (mirror the levels-generator test
   pattern).
4. **`docs/zero_dte/DAILY_DRIVER.md`** — the one-page morning-to-close routine tying
   the three layers together: MarketState labels → gamma dashboard (regime/flip/walls
   + flow confirm) → paste the day's levels .ts → trade only the scoreboard-survivor
   setups on the execution chart → trade-assistant on entry → log to
   `data/paper/trades.csv`. One decision per layer; cite the #112 lesson (more
   simultaneous votes ≠ better decisions).
5. Do NOT modify the morning generator beyond what Task 3.1 requires (no scope creep).

## Task 4 — playbook + paper-log integration
Update `DISCRETIONARY_PLAYBOOK.md`: cross-reference the scoreboard, exit playbook, and
chart loadout; restate that the N≥30 paper protocol (`data/paper/trades.csv`) is the
only validator of any scoreboard cell. The swing-levels generator handoff is PARKED by
this pivot (do not execute it as part of this PR).

## Hard constraints
No predictive claims; no parameter searches beyond the two enumerated probes;
**regime-dynamics rule: regime bins are PRE-DECLARED (vol terciles + trend state),
selection and exits may vary by bin, indicator parameters may NOT be re-fit per bin;
bins with n<30 reported INSUFFICIENT, never filled**; honest header on every report;
no charter/LOCK/registry/`lock_manifest.txt` mutation; trial manifest NOT bumped
(nothing here is a thesis trial); no options pricing beyond Task 2.4's cached smiles
(excursions in underlying SPX points); `ib_async` only; no Claude trailers;
"advancement gate" terminology; hermetic tests (no network) for all new code
(scoreboard builder, regime binner, excursion engine, .ts render goldens); 9/9 CI
green.

## Done means
Scoreboard CSV + INDICATOR_SCOREBOARD.md on disk; EXIT_PLAYBOOK.md with the 10-pt
feasibility verdict + concrete target/stop/time-stop rules (per structure);
CHART_LOADOUT.md (per layer, with explicit removals); **OptionsRR_MarketState** +
**trade-assistant** ThinkScripts golden-tested; DAILY_DRIVER.md; playbook cross-refs;
logs (PROGRESS/MASTER_LOG); PR vs `main` 9/9 green; awaiting operator merge.

---
*Origin: operator pivot 2026-06-04 — "I think we are working in the wrong direction…
visual indicators… which work best… settings… 3/5/15 min… hold 5–10 max 60… at least
10 SPX points… I don't know when to exit." Built on the #110/#112/#113 data and
engine; honesty discipline carried over unchanged.*
