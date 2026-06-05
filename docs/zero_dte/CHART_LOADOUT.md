# OptionsRR — 0DTE Chart Loadout (visual-trading package)

> Descriptive rankings on 2024-06->2026-06 data. NOT validated edges -- the #113 OOS trial showed in-window rankings can vanish out-of-sample (61.6%->50.4%). The one validated entry remains KDE-support-touch at the OPEN (#110). The N>=30 paper protocol is the only validator.

This is a **personal-use discretionary loadout**, not a thesis study. It is a DESCRIPTIVE
decision-aid: it tells you which of your own thinkorswim studies to put on which chart and
which to take OFF. It makes **no predictive claim** about any study. Everything here points
back to the scoreboard's descriptive rankings and the one validated entry; it advances
nothing on its own.

---

## The one rule that governs the whole loadout: ONE DECISION PER LAYER

The confluence study (#112) stacked many simultaneous indicator votes and asked whether
agreement bought you anything. The answer was **0/320 — nothing**. Piling more studies onto
one chart did not raise hit-rate; it just raised the count of things you stare at. The #113
OOS trial then showed even the in-window winners can fold out-of-sample.

So the JOB of this loadout is **subtraction**. Each layer answers exactly **one question**,
with the **fewest** studies that answer it cleanly:

- **Layer 1 — MARKET:** "Do I trade today, fade or follow, full or half size?" -> ONE regime read.
- **Layer 2 — TRADE:** "Is a level being touched, and where are my target and stop?" -> ONE execution chart.
- **Layer 3 — POSITIONING:** "What is the dealer-gamma / flow context around price?" -> the existing dashboard.

**The anti-pattern this bundle replaces:** the screenshot-style chart with ~15 studies
stacked at once — every momentum oscillator, every squeeze, every EMA cloud, every channel,
all lit, all voting. That chart looks informed and decides nothing. #112 proved the stack
adds nothing. **If you cannot say the single read of a chart in one sentence, you have too
many studies on it.** Keep ONE momentum read, ONE squeeze read, ONE trend-stack read — never
all of them simultaneously.

---

## Layer 1 — MARKET (regime / macro / vol)

**Host chart:** a `$SPX` **daily** chart (regime/trend) and a `$SPX` **30-minute** chart
(intraday regime). This is the "should I even play" chart. You glance at it pre-open and at
each session boundary, not tick-by-tick.

**The header study — `OptionsRR_MarketState` (NEW, generated like the levels study).**
This is a generated chart-header study (same delivery as `OptionsRR_SPX_Levels_*.ts`: a
script regenerates it, you paste it once). It prints a single header line with:

- the **vol tercile** — `LOW` / `MID` / `HIGH` (trailing-5d annualised I:SPX realized vol,
  same cuts as the scoreboard: `LOW <= 0.077 < MID <= 0.123 < HIGH`);
- the **trend bin** — `UP` / `DOWN` / `FLAT` (daily SMA20/50 stack);
- the resulting **active regime bin** (e.g. `MID-vol / UP`), which **selects today's
  EXIT_PLAYBOOK page** (LOW / MID / HIGH) and the full/half-size bias line.

It answers "trade today or not, fade or follow, full or half size" in one read. The regime
bin it prints is the index into `EXIT_PLAYBOOK.md` and into the per-regime cells of
`INDICATOR_SCOREBOARD.md`.

**Your own regime studies to LOAD here (these are the regime/macro/vol family). Pick ONE per
question — do not load all of them:**

- **ONE trend-stack read** — `StackedEMAs` (8/13/21/34/55/89) **or** `Sam Cloud` (EMA20 vs
  SMA50 cloud). Not both; they say the same thing. (The scoreboard treats `SamCloud` as a
  regime/trend read.)
- **ONE multi-TF rotation read** — `ST_Trend_Rotation_Reg` (6-TF MACD trend vote) **or**
  `ST_Squeeze_Rotation` (6-TF squeeze vote). One of the two, not both.
- **ONE squeeze read** — `Squeeze Ultra` with **intraday squeeze length = 13** (NOT the
  daily-21 variant; the scoreboard's settings probe keeps `SqueezeUltra(13)` as the
  intraday reference and warns that daily-21 is a separate hypothesis, not an upgrade).
- **ONE HTF momentum read** — `True Momentum` / `True Momentum Score`.
- **Optional regime classifier** — `MAEC / Market Absorption & Efficiency Classifier` as a
  tie-breaker color, plus `10x Bar` (DMI/ADX) for trend strength coloring on the daily.
- Channels (`ST_HTF_KeltnerChannels`, `ST_LayupChannels`) are context backdrop only — at
  most one, and only if you actually read it.

**Where the daily levels study sits:** the generated `OptionsRR_SPX_Levels_*.ts` belongs on
**Layer 2** (it is an execution overlay), but you may mirror it on the 30m here to see how
price sits relative to KDE supports / walls at the macro scale. The **gamma dashboard does
NOT live here** — it is Layer 3.

---

## Layer 2 — TRADE (3 / 5 / 15-minute execution chart)

**Host chart:** the timeframe you actually trade — `$SPX` (or your delta-1 proxy) on **5m**
(primary, where KDE-OPEN ranks strongest), with **3m** and **15m** as alternates. This is the
only chart you watch live in the OPEN window.

**LOAD only these. The list is short on purpose — it is driven by what the scoreboard ranks
well AT THE OPEN, which is where the one validated cell lives:**

1. **`OptionsRR_SPX_Levels_*.ts`** — the daily generated KDE-S/R + walls + gamma-flip +
   max-pain study. **Paste each morning** (it is dated). The GREEN `S1..S4` are the KDE
   supports — the #110 trigger.
2. **`KDE Support & Resistance`** — your native study, run live, as the moving confirmation
   of the pasted static levels. **This is the ONE validated entry (#110)** — a KDE-support
   touch LONG in the OPEN window. It is the anchor of the whole chart.
3. **`Daily Pivots`** — the scoreboard's strongest non-KDE OPEN-long across 3m/5m/15m
   (e.g. 5m MID-vol: 76% dir-right, 82% reached +10). A clean, low-clutter level read.
4. **`10x Bar`** — DMI/ADX bar coloring; the scoreboard's top OPEN-long trend confirm on
   15m (and strong on 5m). Use it as the trend-direction tint, not a separate signal.
5. **The trade-assistant study (NEW)** — plots the **+10-pt target line** and the
   **entry-bar stop line**, a **minutes-in-trade counter**, and the time-stop-ladder alerts
   from `EXIT_PLAYBOOK.md` (e.g. "not +5 by 10 min" in LOW vol). It reads the regime bin
   from MarketState to pick the target (+7 / +10 / +15-20) and the ladder page.

**Add at most ONE scoreboard-surfaced confirm for today's regime**, read off
`INDICATOR_SCOREBOARD.md` for the **active bin** the MarketState header shows — e.g.:

- MID-vol OPEN: `MomentumContinuation long` or `Turtle long` rank well — pick one.
- HIGH-vol OPEN: `Sam Cloud short` / `Ready Aim Fire short` surface — pick one.
- LOW-vol OPEN: `Squeeze Ultra short(13)` surfaces — pick one.

That is it: **levels + KDE + one pivot + one trend tint + the trade-assistant + at most one
regime confirm.** Six things, and three of them are the same "where is price vs a level"
question.

### REMOVE these — scoreboard noise (the anti-pattern, stated plainly)

Loading all ~15+ execution studies at once **is the anti-pattern #112 killed.** On the
execution chart, **delete the redundant and the low-ranked.** Concretely:

- **Keep ONE momentum read, not five.** `Momentum Continuation`, `Momentum Reversal`,
  `Ready Aim Fire`, `True Momentum Score` all answer "is momentum with me?" — pick the one
  the scoreboard ranks for today's bin and **remove the other three.**
- **Keep ONE squeeze read, not several.** `Squeeze Ultra(13)` is enough; remove duplicate
  squeeze/rotation studies from the execution chart (they belong on Layer 1 if anywhere).
- **Keep ONE trend-stack read, not the whole family.** `StackedEMAs`, `Sam Cloud`,
  `MA Lines`, `EmaFibStack` overlap. One. The rest come off.
- **Remove the level studies that duplicate the pasted generator.** `Swing Levels`,
  `Gann Swing`, `Quant Pivots`, `HOLB LOHB V2`, `Harmonic Patterns`,
  `Chande Breakout Buddy Adaptive Donchian`, `Turtle`, `ST_DynamicProfitZones_Bullish`,
  `ST_TrendSpark` are all valid studies — but on the execution chart they re-draw lines the
  KDE/Daily-Pivots/Levels triplet already gives you. Keep them OFF unless one is the single
  scoreboard-confirm for the day, and then keep ONLY that one.
- **The test:** if two studies would make you take the same trade, one of them is noise.
  Remove it. The chart should let you say the read in one sentence.

---

## Layer 3 — POSITIONING (flow / dark-pool / gamma)

**This layer is ALREADY BUILT — this loadout only documents WHERE it sits, it is NOT
rebuilt.** It is the existing **gamma dashboard**: combo GEX regime
(`DAMPENING` / `AMPLIFYING` / `TRANSITION`), gamma flip, call/put walls, max pain, and whale
flow, plus its playbook card and flow-state badge (`CONFIRMING` / `DIVERGING` / `FLAT`),
per `DISCRETIONARY_PLAYBOOK.md` §2 and `FLOW_SERVICES_RESEARCH_2026-06-04.md`.

**The flow / dark-pool displays that belong to this layer:**

- **Flowbot — Unusual Options (7-14 DTE)** — positioning/whale flow context.
- **MobyTick Dark Pool Levels PRO** — dark-pool clusters; a KDE support that coincides with
  a dark-pool cluster / put wall / max pain is the higher-quality version of the setup.
- **The gamma dashboard itself** — the combo-GEX regime + walls + flip + max pain.

**Where it sits in the routine:** Layer 3 is a **veto and a confluence check, never a reason
to enter** (these overlays are Tier-F, unvalidated for our edge). You consult it AFTER Layer 1
says "trade today" and BEFORE you act on a Layer 2 touch: take the long only when flow is
`CONFIRMING` or `FLAT`; stand aside on `AMPLIFYING` + `DIVERGING`; no new position in
`TRANSITION`. It is its own window (dashboard/web), not a thinkorswim study on the price chart.

---

## thinkorswim aggregation constraint (read before you build MarketState)

thinkorswim's rule: a **secondary aggregation must be >= the chart's aggregation.** A study
that pulls a higher timeframe (e.g. the multi-TF squeeze inside `OptionsRR_MarketState`, or
`ST_Squeeze_Rotation`'s 6-TF vote) can only reference aggregations **at or above** the host
chart's. It cannot look *down* to a finer aggregation than the chart it sits on.

Consequences for this loadout:

- **Pin the MarketState HOST chart to the LOWEST aggregation it must display.** A study can
  read **up** (a 5m chart can pull 30m/daily inputs) but **never down** (a daily-hosted study
  cannot read a 30m or 5m bin). So the host chart's aggregation must be **<= the lowest TF the
  study votes on.** Practically: if the multi-TF squeeze vote bottoms out at 30m, **host
  MarketState on the 30m chart** (or finer); if it only needs daily/weekly/monthly, the
  **daily** is fine. Do NOT host it on a 5m chart and ask it for a sub-5m bin, and do NOT host
  it on the daily and ask it for a 30m bin — that is the constraint violation.
- **RVOL-by-time needs an INTRADAY chart.** A relative-volume-by-time-of-day read is an
  intraday computation; it cannot live on a pure daily Market chart. **Put RVOL-by-time on the
  Layer 2 execution charts (3/5/15m), not the daily Layer 1 chart** — note this explicitly so
  you don't go hunting for it on the daily.
- Document, on the MarketState study header, **which host aggregation it was built for**, so a
  re-paste onto the wrong chart fails visibly rather than silently mis-reading.

---

## Where the generated levels and the dashboard sit (summary)

| Artifact | Layer | Chart | Cadence |
|---|---|---|---|
| `OptionsRR_MarketState` (NEW, generated) | 1 | `$SPX` 30m / daily | paste / regenerate; reads regime bin |
| `OptionsRR_SPX_Levels_*.ts` (generated) | **2** (mirror on 1) | `$SPX` 5m exec (mirror 30m) | **paste every morning** (dated) |
| `KDE Support & Resistance` (validated #110) | 2 | exec 5m | live |
| Trade-assistant (NEW) | 2 | exec 5m | live; reads regime bin from MarketState |
| Gamma dashboard / Flowbot / MobyTick | **3** | dashboard / web | consult per session window |

---

## Cross-references

- **`INDICATOR_SCOREBOARD.md`** — which of your studies rank well **per regime bin** at the
  OPEN; the source for "the one scoreboard-confirm to add today." (Descriptive only.)
- **`EXIT_PLAYBOOK.md`** — the per-regime exit page (target / time-stop ladder) that the
  MarketState regime bin selects; the trade-assistant study reads these.
- **`DISCRETIONARY_PLAYBOOK.md`** — the one validated setup (#110 KDE-support OPEN), the flow
  veto, structure guidance, and the **N>=30 paper protocol** that is the only validator.
- **`DAILY_DRIVER.md`** — the morning routine that ties the three layers together in order
  (regenerate levels -> read MarketState bin -> set exec chart -> consult dashboard -> trade
  the KDE-OPEN touch -> log it). *(Companion routine doc.)*

**Honest close:** none of these studies is a validated edge — they are a descriptive, decluttered
read. The only validated entry is the KDE-support OPEN touch (#110), and the only thing that
turns any of this into a kept edge is the N>=30 forward paper log in `data/paper/trades.csv`.
