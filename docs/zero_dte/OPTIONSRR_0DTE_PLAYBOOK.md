# The OptionsRR Discretionary 0DTE Playbook — Complete Edition

**Operator:** Charles · **As of:** 2026-06-04 (data through 2026-06-03) · **Version 1.0**

> **The honest header (read first, every time):** Descriptive rankings come from
> 2024-06 → 2026-06 data and are NOT validated edges — the #113 out-of-sample trial
> showed an in-window 61.6% hit rate collapse to a 50.4% coin flip on unseen data.
> **The one statistically validated entry is the KDE-support touch at the OPEN
> (#110).** Everything else in this book is context, structure, and exit discipline.
> **The N≥30 paper log is the only validator of anything.**

This is the master document. It consolidates the component docs — `DISCRETIONARY_PLAYBOOK.md`
(binding protocol), `INDICATOR_SCOREBOARD.md`, `EXIT_PLAYBOOK.md`, `CHART_LOADOUT.md`,
`DAILY_DRIVER.md` — into one complete read. Where they conflict, the component docs are
canonical for detail; this book is canonical for the workflow.

---

## 1. The system in one paragraph

Three layers, **one decision per layer** (the #112 confluence study proved that stacking
simultaneous indicator votes adds nothing — 0 of 320 combinations carried edge):

| Layer | Tool | The single decision it makes |
|---|---|---|
| **1 — Market** | `OptionsRR_MarketState` study + gamma dashboard | *Trade today? Fade or follow? Full or half size? Which playbook page applies?* |
| **2 — Trade** | 5m execution chart (3m/15m secondary) + daily levels study + `OptionsRR_TradeAssistant` | *Is a defined setup at a defined level firing — and where is the exit?* |
| **3 — Positioning** | The gamma-flow dashboard (combo GEX, flip, walls, whale flow) | *Does dealer positioning and live flow confirm or veto the trade?* |

The regime read on Layer 1 selects the page; the page tells you the target, the stop,
and the time ladder; the structure table tells you what to buy. Nothing else on the
screen gets a vote.

---

## 2. The evidence base (what four campaigns established)

| Campaign | Question | Verdict |
|---|---|---|
| **#110** (840 cells, pre-registered) | Do the 21 indicators carry standalone 0DTE edge? | **One does**: KDE-support touch, long, OPEN window — hit 73%, path-IC 0.045, p≈1e-10. Its *option-structure* expression FAILED net of spread costs (Sharpe −4 to −18). |
| **#112** (320 cells, pre-registered) | Does combining indicators (confluence votes, multi-timeframe) help? | **No.** 0/320. More simultaneous votes ≠ better decisions. |
| **#113** (out-of-sample trial) | Does the best-looking near-miss survive on unseen data? | **No.** Discovery Sharpe +2.11 → −0.64; hit 61.6% → 50.4%. In-window rankings are regime-conditional. |
| **#114** (descriptive package) | Which indicators reach +10 pts in *my* holds, when do I exit, which structure fits? | The scoreboard, exit ladders, and structure table below. Descriptive, not validated. |

**What this means in practice:** one validated entry; a small set of descriptive
B-grade setups worth paper-testing; indicators re-assigned from "trigger" duty to
"context" duty; exits and structure selection quantified. Killed families (never
re-litigate without new out-of-family evidence): option-structure expression of the KDE
edge at 5–60 min holds, confluence entry votes, MomentumContinuation delta-1, daily
trend direction. They live in `data/cemetery.parquet`.

---

## 3. Pre-market routine (~10 minutes, from `DAILY_DRIVER.md`)

1. **Scheduler health** — capture manifest should show fresh runs (healthy full day
   ≈ 17–18). If stale, run the capture manually before anything else.
2. **Generate today's levels** —
   `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py`
   → paste `data/tos/OptionsRR_SPX_Levels_<date>.ts` into TOS, and paste the two KDE
   numbers into the dashboard's KDE box.
3. **MarketState read (Layer 1)** — note the header labels: trend stack, vol-tercile
   bin, squeeze states, RVOL. **Write down the active regime bin** (e.g., `MID-vol /
   trend UP`) — that is today's scoreboard ranking and exit-playbook page.
4. **Dashboard read (Layer 3)** — regime badge (DAMPENING / AMPLIFYING / TRANSITION),
   combo flip and walls vs. spot, whale-flow direction. Note the box you're trading
   inside (put wall ↔ call wall) and the magnet (max pain).
5. **Plan the one A+ trade** — where is the nearest KDE support relative to spot? If
   it's within reach of the open, that's the trade you're waiting for.

---

## 4. Layer 1 — the market read

**Vol regime** (trailing 5-day realized vol, terciles fixed as-of 2026-06-03):
`LOW ≤ 0.077 < MID ≤ 0.123 < HIGH`. The MarketState study shows the live bin.

- **LOW vol** → moves are small; +10 pts in 10 min is a tail event (26%). Scale the
  target down or commit to the longer hold. Fade-friendly tape.
- **MID vol** → +10 pts reachable in 10–15 min (~35–47%). The standard pages apply.
- **HIGH vol** → +10 pts is a *median* 5–10 min move (33–58%). Raise targets, respect
  stops — this tape mean-reverts violently.

**Trend regime** — daily SMA20/50 stack: UP / DOWN / FLAT. Trade with the stack at the
open unless dealer positioning says otherwise.

**Dealer-gamma regime** (dashboard, Layer 3): DAMPENING (net long gamma — range day,
fading edges works, magnets matter) / AMPLIFYING (net short gamma — trend day, never
fade) / TRANSITION (stand aside until it resolves). This is a *forward* overlay — no
2-year history exists for it yet; your paper log is accumulating it.

**Participation** — RVOL label: a setup firing into dead volume is a weaker setup.

**Sizing by layer-1 read:** full size only when vol regime, trend stack, and dealer
regime agree with the trade; half size when one disagrees; no trade when two disagree
or the badge is TRANSITION.

---

## 5. Layer 2 — the trade

### 5.1 Chart setup (from `CHART_LOADOUT.md`)

Primary execution chart: **5-minute** (the frame that ranks best). Secondary: 15m for
structure, 3m only for fill timing. On the execution chart keep ONLY: the pasted daily
levels study (KDE + walls + flip + max pain), **one** momentum read, **one** squeeze
read (SqueezeUltra length 13 intraday), **one** trend-stack read, and the
TradeAssistant. Everything else comes off. **The test: if two studies would make you
take the same trade, one of them is noise — remove it.**

### 5.2 THE A+ SETUP (the validated one)

**KDE-support touch at the open — long.**

- **When:** 09:30–10:15 ET only (the OPEN window).
- **Where:** price touches a KDE support from the morning generator (the dashboard
  shows it with confluence stars if walls/dark-pool agree).
- **Entry:** touch-and-hold — the bar touches the level and holds (no close through it).
- **Invalidation:** a breach of the **entry bar's low**. That is the stop. Set it
  before entering; the TradeAssistant draws it.
- **Hold:** this is a **30–60 minute trade**, not a 5–10 minute scalp. The data:
  reaches +10 pts only 27% of the time by minute 10, but **73% by minute 60**
  (median MFE +20.4 pts). Entering and bailing at minute 8 throws away the edge.
- **Confirmation (Layer 3):** take it only when dashboard flow is CONFIRMING or FLAT.
  Never against an AMPLIFYING badge with diverging flow.
- **Track record:** 76% direction-right, 75% reached +10, n=177 (5m chart, 2y) —
  consistent with the pre-registered #110 result (73%, p≈1e-10).

### 5.3 B-grade setups (descriptive — paper-test candidates ONLY)

These ranked next on the scoreboard. They are **unvalidated** (#113 warning applies in
full). Trade them, if at all, at half size, and log every one:

- **DailyPivots long @ OPEN** — 5m: 63% / 71% reach-10 (n=133); 15m: 64% / 69% (n=108).
- **ReadyAimFire long @ OPEN, 5m** — 67% / 67%, but thin (n=51).
- **TenXBars long @ OPEN, 15m** — 65% / 58% (n=113).

Note the cluster: OPEN window, long side, 60-min holds. These are probably the *same
morning phenomenon* the KDE entry captures best — not independent edges. Do not stack
them; pick the day's best-ranked one for your regime bin, at most.

### 5.4 Power hour (15:30–16:00)

Tradeable, with confirm-only discipline (operator rule, 2026-06-04): half size, hard
≤10-minute time stop, **limit orders only** (spreads are widest), direction only with
CONFIRMING flow toward the charm-meet / max-pain zone. Gamma is at maximum — moves are
violent both ways. Never on hope.

### 5.5 What is NOT a trade

An indicator firing alone. A level with diverging flow. Anything in the MIDDAY chop
without a level *and* flow agreement. A TRANSITION badge. Revenge after a stop. The
fifteenth study on the chart agreeing with the fourteenth.

---

## 6. Exits (from `EXIT_PLAYBOOK.md` — the page your regime bin selects)

**Universal, every regime:** stop = entry-bar low (long) / high (short). Hard maximum
hold = **60 minutes**, flat regardless. Flat into the close — no 0DTE babysitting.

| Regime | Profit target | Time-stop ladder |
|---|---|---|
| **LOW vol** | +10 is a stretch (26% @10min). Quick scalp: take **+7** (the ~10-min median reach). Otherwise commit to the 30–60 min hold for +10. | Not **+5 by minute 10** → scratch toward the stop. |
| **MID vol** | Take **+10**. | Not **+7 by minute 15** → scratch; not +10 by ~30 → manage to the stop. |
| **HIGH vol** | Raise to **+15** (a +10 move is median here). | Not **+10 by minute 10** you're in the minority cohort — honor the entry-bar stop; this tape reverses fast. |

The KDE trade is the exception to quick time-stops: its excursion curve *earns* the
30–60 minute hold. Use the regime page for everything else.

---

## 7. Structure selection (priced on 39 real ORATS smiles, net of measured spreads)

| Structure | +10-pt move, 10 min (crossed) | Breakeven move (crossed) | Theta cost, 30 min flat | Verdict for 5–60 min directional trades |
|---|---|---|---|---|
| **Long call / put (ATM)** | **≈ +5.5 pts** | ~1 pt | ≈ −0.36 | **The tool.** Captures most of the move; theta is small inside an hour. |
| Call/put **debit vertical** | +0.07 to +0.32 | **7–9.5 pts** | ≈ −0.03 | Only with **patient mid fills** (then BE ≈ 0). Crossing the spread eats the entire trade — this is exactly how the #110 backtest died. |
| **Credit spreads** | +0.08 to +0.42 | n/a (theta-paced) | *+0.09 (earns)* | Wrong tool for a fast directional move. Fits only the 30–60 min "level holds" thesis, patient fills, defined risk. |

**Fill discipline (non-negotiable):** patient limit orders inside the spread. If the
ATM half-spread is materially above the ~$0.15 reference, skip the trade — the cost
model says you're donating the edge.

---

## 8. Risk rules

- **One trade at a time.** The next setup can't be taken while the last one is open.
- **Daily stop:** pre-set a max daily loss; honor it mechanically. 0DTE gamma punishes
  "one more try."
- **Half size** when any Layer-1 input disagrees; **no trade** on TRANSITION.
- **Power hour:** half size, always.
- **No structure improvisation mid-trade.** The exit plan from entry is the exit plan.

---

## 9. The paper protocol (BINDING — this is the actual experiment now)

Log **every** trade (paper or real) to `data/paper/trades.csv`:
`date, entry_ts, level, fill, exit_ts, exit_reason, structure, gross, fees, net,
flow_state, notes`.

- **Minimum N = 30 per setup before any judgement.** No exceptions, no peeking
  conclusions at N=12.
- **Kill criteria (pre-declared):** hit-rate < 55% at N≥30, OR cumulative net < 0 at
  N≥30 → the setup is dead. Cemetery it mentally and move on.
- **Weekly review:** append the dashboard's daily scorecards; check whether the
  dealer-gamma regime (the forward overlay) is separating winners from losers — in a
  few months it becomes a real third regime axis.
- **What the log is really testing:** not the indicators — *you*. The studies tested
  mechanical rules; your discretionary synthesis with clean charts and real exit rules
  is the one strategy that has never been backtested. N≥30 answers it honestly.

---

## 10. Quick reference card

```
PRE-MARKET   levels generated & pasted · KDE → dashboard · regime bin written down
             dashboard: badge / flip / walls / magnet noted · plan the KDE trade
09:30–10:15  THE WINDOW. KDE support touch + hold, flow CONFIRMING/FLAT → LONG
             (long option, patient limit) · stop = entry-bar low · hold 30–60 min
             target: LOW +7/+10 · MID +10 · HIGH +15
MIDDAY       trade only level + flow agreement; otherwise hands off
14:00+       charm clock matters; pin gravity toward charm-meet / max pain
15:30–16:00  power hour: confirm-only, half size, ≤10 min, limit orders
ALWAYS       60-min hard max · one trade at a time · daily stop · LOG THE TRADE
```

---

## 11. Provenance

Component docs: `DISCRETIONARY_PLAYBOOK.md` (binding protocol, §7 cross-refs),
`INDICATOR_SCOREBOARD.md` + `indicator_scoreboard.csv` (per-regime rankings),
`EXIT_PLAYBOOK.md` (full regime pages), `CHART_LOADOUT.md` (per-chart keep/remove),
`DAILY_DRIVER.md` (routine), `FLOW_SERVICES_RESEARCH_2026-06-04.md` (dashboard spec).
Evidence: `ZERO_DTE_SIGNAL_STUDY_{PREREG,RESULTS}_2026-06-04.md` (#110),
`ZERO_DTE_CONFLUENCE_STUDY_*_2026-06-05.md` (#112),
`ZERO_DTE_DELTA1_MOMCONT_TRIAL_*_2026-06-05.md` (#113), PR #114 (visual package).
Regime cuts and all statistics are as-of 2026-06-03 data; regenerate after material
regime change or quarterly. Nothing in this book advances anything — advancement
remains a separate operator decision gated on the paper protocol.
