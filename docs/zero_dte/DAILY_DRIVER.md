# OptionsRR — 0DTE Daily Driver (the one-page routine)

> Descriptive rankings on 2024-06->2026-06 data. NOT validated edges -- the #113 OOS
> trial showed in-window rankings can vanish out-of-sample (61.6%->50.4%). The one
> validated entry remains KDE-support-touch at the OPEN (#110). The N>=30 paper
> protocol is the only validator.

This is the morning-to-close routine for the personal-use 0DTE visual-trading bundle. It
is a **decision aid, not a signal service** — nothing here advances any sleeve. It ties the
**three layers** together and enforces the discipline that earned the #112 lesson:
**one decision per layer.** More simultaneous votes did NOT make decisions better — the
scoreboard is a deep bench, you field one player per layer per setup. Trade descriptively,
log honestly, let the paper record (`data/paper/trades.csv`, N>=30) be the only judge.

---

## ┌─ ONE DECISION PER LAYER (the whole discipline) ─────────────────┐
> **Market layer** → ONE call: *trade today or stand aside; fade or follow; full or half size.*
> Read it off the `OptionsRR_MarketState` summary line + the ACTIVE regime bin. Done.
>
> **Positioning layer** → ONE call: *take the setup, or veto it.* The gamma dashboard card
> is a **gate**, not a generator. It can only say "no" or "fine" — it never invents a trade.
>
> **Trade layer** → ONE call: *this scoreboard-survivor entry, for today's regime page, fires
> or it doesn't.* One trigger. Not a chord of 15 studies all blinking at once.
>
> Three layers, three single yes/no calls. That is the #112 lesson made operational: stacking
> more confirmations did not raise the hit-rate — it just manufactured permission to overtrade.
> └──────────────────────────────────────────────────────────────────┘

---

## Morning checklist (do these in order, top to bottom)

1. **Pre-open — open the daily + 30m `$SPX` chart with the `OptionsRR_MarketState` study.**
   Read the labels: TREND (up/down/flat stack + ATR-latch), VOL (VIX level + 5d change; ATR
   percentile → LOW/MID/HIGH tercile), multi-TF squeeze, participation (RVOL).
2. **Make the Market call (LAYER 1).** The MarketState **summary line** + the **ACTIVE regime
   bin** tell you four things at once: trade-or-stand-aside; fade-or-follow; full-or-half size;
   and **which `EXIT_PLAYBOOK.md` page governs today** (LOW / MID / HIGH-vol). Write the page
   down — it drives your target and time-stop all day.
3. **Open the gamma dashboard (LAYER 2 gate).** Note the GEX regime
   (DAMPENING / AMPLIFYING / TRANSITION), gamma flip, call/put walls, max pain, and any
   whale-flow confirm. This is Tier-F (forward-only, unvalidated) — the honesty banner applies:
   it can **veto**, it cannot give you a reason to enter.
4. **Generate + paste today's levels.** Run the level generator (below), then paste the dated
   `OptionsRR_SPX_Levels_<date>.ts` onto the `$SPX` execution chart **once** for the session.
5. **Switch to the execution chart (3 / 5 / 15m).** Load only the scoreboard-survivor study
   for **today's regime page** from `INDICATOR_SCOREBOARD.md`. Favor the one validated entry:
   **KDE-support-touch, LONG, at the OPEN (#110).**
6. **Wait for the trigger (LAYER 3).** A level that has not been **touched-and-held** is not a
   trade. Two clean setups a morning is normal; zero is normal. Check the dashboard gate (step 3)
   before you click — `AMPLIFYING` + divergent tape = stand aside.
7. **On entry — load the trade-assistant study.** Input `entry_price` + `direction`. It plots
   the **+10-pt target line** and the **stop line** (entry-bar-low breach — the validated
   invalidation), runs the minute-in-trade counters with the **10-min** and **60-min** marks,
   and alerts on target/stop touch. Apply the EXIT_PLAYBOOK rules for today's page.
8. **Log the trade** to `data/paper/trades.csv` — every setup, including skips. The N>=30 paper
   log is **the only validator** of any scoreboard cell. No conclusions before 30.

---

## Layer 1 — Market state (read it, make one call)

Open the daily/30m `$SPX` chart, `OptionsRR_MarketState` study on. You are reading four dials
and collapsing them into one sentence:

- **TREND** — up / down / flat moving-average stack, plus the ATR-latch (is the trend "armed"
  or chopping). → tells you **fade or follow**.
- **VOL** — VIX level and its 5-day change, plus the ATR-percentile tercile → **LOW / MID /
  HIGH**. → tells you **size** (full vs half) and **which EXIT page** you are on today.
- **SQUEEZE** — multi-timeframe squeeze state. A loaded multi-TF squeeze warns of an expansion;
  a fired squeeze warns the move may already be spent.
- **PARTICIPATION (RVOL)** — thin tape = wider spreads, more noise, smaller size or stand aside.

**The one call:** the MarketState **summary line** + the **ACTIVE regime bin** is the answer.
If it says stand aside, you are done for the morning — close the laptop. If it says trade,
note *follow-vs-fade*, *full-vs-half size*, and the **vol page** (LOW/MID/HIGH) that picks your
`EXIT_PLAYBOOK.md` target + time-stop ladder. One sentence. Move on.

---

## Layer 2 — Positioning (gamma dashboard = the gate)

Consult the gamma dashboard's **playbook card** + flow engine. Per `DISCRETIONARY_PLAYBOOK.md`
§2, this layer **gates** every setup; it never originates one. Flow/GEX are **Tier-F
(forward-only, unvalidated for our edge)** — the dashboard honesty banner applies.

- **GEX regime:** `DAMPENING` (mean-reverting, pins hold) / `AMPLIFYING` (moves extend,
  fade-at-your-peril) / `TRANSITION` (OI-GEX vs volume-GEX disagree, or spot on the flip →
  **no new position** until it resolves).
- **Reference levels:** gamma flip (the pivot of dealer behavior), **call wall** (resistance /
  upside pin), **put wall** (support / downside pin), **max pain** (close-magnet).
- **Whale-flow confirm:** a same-direction flow print near your level is a plus, not a trigger.
- **The veto rules (from §2):** take the long only when flow is `CONFIRMING` or `FLAT`. **Never**
  fade `AMPLIFYING` + `DIVERGING` tape (the VWAP-revert trap). `TRANSITION` → stand aside.
- **The bonus:** a KDE support that **coincides with the put wall / a dark-pool cluster / max
  pain** is the higher-quality version of the setup (confluence).

**The one call:** gate says **go** or gate says **veto**. That is all this layer does.

---

## Paste the day's levels

```bash
PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
```

Writes `data/tos/SPX_levels_<date>.csv` and the generated ThinkScript study
`data/tos/OptionsRR_SPX_Levels_<date>.ts`. It **fails loud** if the capture store has no fresh
GEX/chain partition — it never fabricates levels. In thinkorswim: **Studies → Edit studies… →
Create →** paste the `.ts` contents → **OK**, on a `$SPX` chart. Line colors:

- **GREEN `S1..S4`** = KDE supports (the #110 trigger lines). **RED `R*`** = resistances.
- **YELLOW** = gamma flip. **CYAN** = call wall. **MAGENTA** = put wall. **GRAY** = max pain.

**Re-paste daily.** The levels are dated; the study header carries the honest "estimates — not
a signal" label.

---

## Layer 3 — Trade (one survivor, today's page)

Trade **only** the scoreboard-survivor setup for **today's regime page** (from
`INDICATOR_SCOREBOARD.md` — find the LOW/MID/HIGH-vol section the MarketState call put you on).
The **one validated entry is KDE-support-touch, LONG, at the OPEN (#110)** — favor it; the rest
of the scoreboard is descriptive, in-window, and could vanish OOS (#113).

- **Trigger:** price **touches a KDE support and holds** (does not close decisively below).
  Do not pre-position; do not chase a level that already broke.
- **Target:** **+10 SPX points** favorable (vol-scaled per the EXIT page — +7 in LOW, +10 MID,
  +15-20 in HIGH).
- **Hold:** **5-10 min typical**, **60-min HARD max** (it is 0DTE — theta + pin risk into close).
- **Stop:** entry-bar low breach (the validated invalidation). No trailing, no averaging down.

**On entry, load the trade-assistant study.** Input `entry_price` + `direction`; it draws the
+10-pt target line and the entry-bar-low stop line, runs the minute-in-trade counters with the
10-min and 60-min marks, and alerts on target/stop touch. Then apply the `EXIT_PLAYBOOK.md`
rules for today's page: profit target, time-stop ladder, and **per-structure exit** — **long
options for a fast +10**, NOT credit spreads (those are theta-paced; they do not pay a 5-10 min
directional move).

---

## What NOT to do

- **Don't stack 15 studies.** The chart carries MarketState (context chart) + today's ONE
  survivor study + the levels + the trade-assistant. That's it. A blinking wall of confirmations
  is the #112 anti-pattern — it manufactures permission to overtrade, it does not raise hit-rate.
- **Don't chase +10 in 5-10 min in LOW vol.** Per `EXIT_PLAYBOOK.md`, +10 by 10 min is a
  **26% tail move** in LOW vol — it is a 30-60 min trade there. Use the +7 scaled target or wait
  for a HIGH-vol page.
- **Don't cross wide 4-leg spreads for the scalp.** A crossed debit/credit vertical nets ~+0.07
  to +0.42 on a +10 move and needs a 7-9.5-pt breakeven — the spread eats the edge (#110 Stage-B
  FAIL). **Long calls/puts** capture ~5.5 of the 10 pts with a **1-pt breakeven**. Delta-1, or a
  single long option on a patient limit inside the spread — never market a 0DTE spread.
- **Don't trade past the gate.** `AMPLIFYING` + divergent tape, or `TRANSITION`, = stand aside,
  no matter how clean the level looks.
- **Don't conclude anything before N>=30.** Every setup is a forward data point, not a proven
  edge.

---

## Log the trade (the only validator)

Append one row per setup — winners, losers, and **skips (with reason)** — to
`data/paper/trades.csv`:

```
date,entry_ts,level,fill,exit_ts,exit_reason,structure,gross,fees,net,flow_state,notes
```

- `exit_reason`: `time_stop` / `invalidation` / `manual`
- `structure`: `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip`
- `flow_state`: `CONFIRMING` / `FLAT` / `DIVERGING` (+ regime badge) at entry
- `notes`: confluence, spread width vs ~$0.15 ref, regime page, window flags

**The N>=30 paper log is THE ONLY validator of any scoreboard cell.** No sizing-up, no "it's
working," no conclusions before 30 completed setups. The descriptive rankings in
`INDICATOR_SCOREBOARD.md` and the heuristics in `EXIT_PLAYBOOK.md` are hypotheses; this CSV is
the only thing that confirms or kills them.

---

## Cross-references

- `CHART_LOADOUT.md` — exact studies to load on the context chart vs the execution chart.
- `INDICATOR_SCOREBOARD.md` — the per-regime-page survivor table (today's tradeable cells).
- `EXIT_PLAYBOOK.md` — the LOW / MID / HIGH-vol pages: target, time-stop ladder, per-structure exit.
- `DISCRETIONARY_PLAYBOOK.md` — the #110 validated cell, the dashboard gate (§2), structure
  guidance (§3), and the binding N>=30 paper protocol (§5).
