# OptionsRR — The Complete Discretionary 0DTE Playbook

**Version 1.0 — 2026-06-05.** This is the single consolidated operator manual. It pulls
together everything built and tested across PRs #105–#114 into one document: the system,
the one validated setup, the regime pages, the exit rules, the structure math, the daily
routine, and the rules that keep it honest. The module docs it consolidates
(`DISCRETIONARY_PLAYBOOK.md`, `EXIT_PLAYBOOK.md`, `INDICATOR_SCOREBOARD.md`,
`CHART_LOADOUT.md`, `DAILY_DRIVER.md`) remain the living source files; when they update,
they win.

---

## 0. The honesty contract (read first, re-read monthly)

Everything in this playbook sits in exactly one of three buckets. Never blur them.

| Bucket | What qualifies | What's in it |
|---|---|---|
| **VALIDATED** | Passed a pre-registered study at honest trial count | **One thing:** the KDE-support touch, LONG, OPEN window (#110: hit 73%, path-IC 0.045, p ≈ 1e-10 on 2 years; independently reproduced by the #114 scoreboard at 76% / 75% reach-10) |
| **DESCRIPTIVE** | Measured on 2024-06→2026-06 data, honestly, but never validated | Everything else: the scoreboard rankings, the exit ladders, the excursion tables, the structure math, the regime conditioning |
| **DEAD** | Tested and killed; recorded in the cemetery — never re-litigate | Confluence/vote stacking (0/320, #112) · the 0DTE option-structure expression of KDE at crossed spreads (#110 Stage-B, net Sharpe −4…−18) · MomentumContinuation delta-1 (#113 OOS: 61.6% → 50.4%, Sharpe +2.11 → −0.64) · the daily trend-direction family (closed earlier) |

The standing warning is **#113**: a cell that looked like 61.6% hit / +2.11 Sharpe on the
window it was discovered in became a coin flip on 7.4 years it had never seen.
**Descriptive numbers are hypotheses. The N≥30 paper log is the only validator.**

---

## 1. Profile and instrument

- **Instrument:** SPX 0DTE (SPXW, PM-settled), traded discretionarily on thinkorswim.
- **Charts:** 3 / 5 / 15-minute candles. **The 5-minute is primary** — it is where the
  validated cell and the strongest scoreboard ranks live.
- **Holds:** 5–10 min typical, **60-minute hard maximum** (0DTE theta + pin risk).
  Caveat from the data: the best setup is really a **30–60 minute trade** (§4).
- **Target:** ≥ +10 SPX points favorable — **regime-scaled** (§5): +7 in LOW vol, +10 in
  MID, +15–20 in HIGH.
- **Structures:** long calls/puts (default), call/put debit spreads (patient fills only),
  put/call credit spreads (slow, theta-paced — different kind of trade). §6 has the math.

---

## 2. The system: one decision per layer

The #112 confluence study proved that stacking simultaneous indicator votes adds
**nothing** (0/320). The architecture that replaces the 15-study chart:

```
LAYER 1 — MARKET     "Should I play today? Fade or follow? Full or half size?"
  └─ OptionsRR_MarketState header on the $SPX daily + 30m chart
LAYER 2 — POSITIONING  "Does the dealer/flow picture allow this trade?"  (the GATE)
  └─ The gamma dashboard (combo GEX regime, flip, walls, whale flow, charm)
LAYER 3 — TRADE      "Is the trigger firing, and how do I exit?"
  └─ The 5m execution chart: levels study + KDE + today's ONE confirm + trade-assistant
```

Each layer produces **one call**. If you cannot state a chart's read in one sentence, it
has too many studies on it. **If two studies would make you take the same trade, one of
them is noise — remove it.**

### Layer 1 — Market (the `OptionsRR_MarketState` header)

One generated header line on the daily/30m $SPX chart:

- **TREND:** UP / DOWN / FLAT — daily SMA20/50 stack + the ATR-latch direction.
- **VOL:** LOW / MID / HIGH — trailing-5-day realized-vol tercile. Cuts (as-of
  2026-06-03, baked into the study): **LOW ≤ 0.077 < MID ≤ 0.123 < HIGH**. Plus VIX
  level and 5-day change.
- **SQUEEZE:** multi-timeframe squeeze states in one row (loaded squeeze = expansion
  risk → favors momentum over fading).
- **RVOL:** participation vs the same minute on prior days. Thin tape → smaller size or
  stand aside.
- **THE ACTIVE REGIME BIN** (e.g. `MID-vol / UP`) — this **selects today's exit-playbook
  page (§5) and the scoreboard ranking that applies**, and sets the full/half-size bias.
  Regime switches the page; indicator parameters never change.

### Layer 2 — Positioning (the gamma dashboard = the gate)

The dashboard reads the **whole S&P complex** (SPX + SPY + XSP dealer books combined):

- **GEX regime:** `DAMPENING` (dealers suppress moves → range day, fading works) /
  `AMPLIFYING` (dealers accelerate moves → trend day, never fade) / `TRANSITION` (mixed
  or sitting on the flip → stand aside).
- **Reference levels:** gamma flip (per-strike sign transition nearest spot), call wall
  (resistance/magnet), put wall (support), max pain (settlement gravity), charm-meet
  zone (the late-day pin; matters after 14:00 ET).
- **Flow state:** `CONFIRMING` (tape supports the move — trust it) / `DIVERGING` (price
  moving without flow — reversal risk, don't chase) / `FLAT` (no pressure). Built from
  the day's top SPX+SPY+XSP prints (signed delta-notional).
- **The KDE paste box:** each morning paste the generator's KDE numbers — the playbook
  card can then literally name the validated setup when it fires.

**The veto rules (binding):** take the long only when flow is `CONFIRMING` or `FLAT`.
**Never** fight an `AMPLIFYING` regime with `DIVERGING` tape. `TRANSITION` = no trade.
This layer says **go** or **veto** — that's all it does.

**The bonus tell:** a KDE support that coincides with the put wall, a dark-pool cluster,
or max pain (the dashboard's ★ confluence) is the higher-quality version of the setup.

### Layer 3 — Trade (the execution chart)

**5m $SPX primary.** Load ONLY:

1. **`OptionsRR_SPX_Levels_<date>.ts`** — the daily generated study (paste each
   morning): GREEN S1..S4 = KDE supports (the trigger lines), RED = resistances,
   YELLOW = gamma flip, CYAN = call wall, MAGENTA = put wall, GRAY = max pain — with
   touch alerts.
2. **KDE Support & Resistance** (native, live) — the moving confirmation of the pasted
   levels. **The anchor of the chart.**
3. **Today's ONE confirm** — the single scoreboard-ranked study for the active regime
   bin (one momentum read OR one squeeze read — never the family).
4. **`OptionsRR_TradeAssistant`** — on entry, input price + direction; it draws the
   target line, the stop line, minute-in-trade counters with the 10/60-min marks, and
   alerts on touches.

**Removed by design** (they re-draw what the levels triplet already gives, or duplicate
each other): Swing Levels, Gann Swing, Quant Pivots, HOLB/LOHB, Harmonic Patterns,
Chande Donchian, Turtle, ProfitZones, TrendSpark, and all but one of the
momentum/squeeze/trend-stack families. Full keep/remove lists: `CHART_LOADOUT.md`.

---

## 3. The morning routine (≈ 5 minutes, in order)

1. **Pre-open — Market call.** Glance at the MarketState header → write down the regime
   bin (e.g. `MID / UP`) and size bias. That picks tonight's §5 page.
2. **Open the gamma dashboard.** Note: GEX regime badge, flip, walls, max pain, and
   whether spot is near any of them. If `TRANSITION` — expect to sit out until it
   resolves.
3. **Generate + paste the day's levels:**
   ```
   PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py
   ```
   Paste the dated `.ts` into TOS; paste the KDE numbers into the dashboard's KDE box.
4. **Execution chart up** (5m), today's one confirm loaded, everything else off.
5. **Wait for the trigger.** A level that has not been touched-and-held is not a trade.
6. **On entry:** trade-assistant gets `entry_price` + direction. Manage by §5's page.
7. **Log it** — every trade AND every deliberate skip — to `data/paper/trades.csv`.

(The capture scheduler runs itself — launchd, every RTH half-hour + 16:05 EOD. If the
dashboard ever shows stale data, check `~/Library/Logs/optionsrr/capture.log`.)

---

## 4. THE validated setup — KDE-Support Open Long

**This is the A+ trade. It is the only entry in this playbook with statistical
validation behind it.**

| Element | Rule | Evidence |
|---|---|---|
| **Window** | 09:30–10:15 ET (OPEN) only | The edge exists in this window; it was not found elsewhere |
| **Trigger** | Price touches a KDE support (GREEN S-line) and **holds** — does not close decisively below | #110: hit 73%, path-IC 0.045, p ≈ 1e-10, n = 180 (2y) |
| **Direction** | LONG only | The short side never validated |
| **Frame** | 5-minute chart | #114 scoreboard: 76% direction-right, 75% reached +10, MFE median +20.4 pts (n = 177) |
| **Gate** | Flow `CONFIRMING` or `FLAT`; regime not `TRANSITION`; never against `AMPLIFYING`+`DIVERGING` | Dashboard veto rules (§2) |
| **Stop** | **Entry-bar low breach** — the validated invalidation. No trailing, no averaging down | The studies' exit convention |
| **Hold** | **This is a 30–60 minute trade.** P(reach +10): only 27% by 10 min, **73% by 60 min** | #114 excursion curves |
| **Target** | +10 SPX pts, regime-scaled (§5) | Excursion tables |
| **Quality bonus** | KDE support coinciding with put wall / dark-pool cluster / max pain (★) | Confluence display, descriptive |

What this setup is mechanically: a level-reversion trade at the open — the market tests
a statistically dense support from recent price history and bounces. It is **not** a
momentum trade. Give it time; the data says the 10-minute exit leaves most of it behind.

### Secondary setups (DESCRIPTIVE — paper-test candidates only)

From the scoreboard's top ranks (ALL regimes). These cluster at OPEN/long/60-min — they
are likely the *same morning phenomenon* as KDE wearing different costumes, not
independent edges:

- **DailyPivots long @ OPEN** — 5m: 133 sig, 63% / 71% reach-10. 15m: 108 sig, 64% / 69%.
- **ReadyAimFire long @ OPEN, 5m** — 51 sig, 67% / 67% (thin sample).
- **TenXBars long @ OPEN, 15m** — 113 sig, 65% / 58%.

Treat a secondary setup as: *log it on paper at the same rules; do not size it like the
A+ trade.* The #113 lesson applies to every one of these rows.

### Session windows beyond the open

- **MIDDAY:** thin and noisy; the dashboard's playbook card defaults to "wait for a
  ranked level or a flow impulse."
- **CHARM window (14:00+):** pin gravity toward the charm-meet zone strengthens; fades
  toward the pin in a DAMPENING book are the playbook card's pattern.
- **POWER HOUR (15:30–16:00):** tradeable, confirm-only, half size, hard ≤10-min time
  stop, limit orders only (spreads are widest; gamma is maximal both ways). Momentum
  with CONFIRMING flow toward the charm/max-pain zone, or pin-fades when FLAT.

---

## 5. The regime pages (targets, time-stops — selected by MarketState)

**Is +10 points realistic?** `P(reach ≥ +10 favorably within H min)`, OPEN window:

| vol regime | 5 min | 10 min | 15 min | 30 min | 60 min | median reach @10 / @30 |
|---|---:|---:|---:|---:|---:|---|
| **LOW** | 11% | 26% | 38% | 61% | 77% | 6.8 / 11.6 pts |
| **MID** | 18% | 35% | 47% | 69% | 86% | 7.8 / 13.6 pts |
| **HIGH** | 33% | 58% | 72% | 88% | 97% | 11.2 / 19.7 pts |

+10 in 5–10 minutes is a **HIGH-vol move**. In LOW vol it's a tail event at 10 minutes
and a 30–60 minute trade in reality.

**Universal on every page:** stop = entry-bar low/high breach; **60-min hard max**; one
decision per layer; log everything.

### LOW-vol page (RV ≤ ~0.077)
- **Target:** +7 pts for a quick scalp (the ~10-min median); hold for +10 only if you
  can give it 30 min (61%). Take +10 when offered.
- **Time-stops:** not +5 by 10 min → tighten. **Not +10 by 30 min → scratch** (after
  that, P(ever reaching +10) drops to ~47%, and ~20% after 45 min).
- **Structure:** long options only — slow tape pays nothing through a crossed vertical.

### MID-vol page (~0.077 < RV ≤ ~0.123)
- **Target:** take +10 (reachable in 10–15 min ~35–47%); if +10 comes inside 10 min,
  trail toward the ~14-pt 30-min median.
- **Time-stops:** not +7 by 15 min → scratch toward the stop; not +10 by 30 min → close.
- **Structure:** long options for the fast take; debit vertical only at patient mid
  fills with a ≥15–30 min hold.

### HIGH-vol page (RV > ~0.123)
- **Target:** raise to **+15–20** (the 10–30 min median is 11–20 pts), or take +10 fast
  and re-enter. Expect the entry-bar stop to trigger more often (wider bars).
- **Time-stops:** secondary here — HIGH-vol tape mean-reverts fast; honor the price stop.
- **Size: HALF.** Structure: long options (verticals cap exactly what HIGH vol pays).

### Trend overlay
`UP` stack → longs at supports are with the tide. `DOWN` → the long-side setups are
counter-trend: demand the ★ confluence and the flow gate, or skip. `FLAT` → range rules,
respect both walls. Cross-check the dashboard: DAMPENING favors fading edges,
AMPLIFYING favors momentum — when Layer 1 and Layer 2 disagree, **size down or sit out.**

---

## 6. Structure selection (what +10 points is actually worth)

Median across 39 real prior-EOD smiles, priced at the open, ATM/first-OTM (frozen-smile
estimates, ±6–7.5 pt band — directional guidance, not fillable quotes):

| structure | +10 move @10min (crossed) | (patient mid) | theta cost @60min flat | breakeven move (crossed) |
|---|---:|---:|---:|---:|
| **long call / put** | **+5.5** | +5.8 | −0.7 | **~1 pt** |
| call debit vertical | +0.3 | +0.9 | −0.07 | 7.0 pts |
| put debit vertical | +0.1 | +0.9 | −0.05 | 9.5 pts |
| put credit spread | +0.1 | +0.9 | **+0.18** | 9.5 pts |
| call credit spread | +0.4 | +1.0 | **+0.23** | 5.0 pts |

**The rules this buys you:**

1. **Long calls/puts are the default 0DTE scalp structure.** They capture ~5.5 of a
   10-pt move, break even on ~1 pt, and 10 minutes of theta costs ~0.12.
2. **Debit verticals: patient mid fills or don't.** Crossed, the 2–4 leg spread eats
   the entire move (breakeven 7–9.5 pts). This is precisely how the validated KDE edge
   died in #110 Stage-B — never re-create that failure live.
3. **Credit spreads are a different trade** — theta-paced, near-zero on a fast +10.
   They fit a 30–60 min "level holds" thesis in a DAMPENING regime (e.g., put credit
   spread under a put-wall-confluent KDE support), not a 5–10 min directional scalp.
4. **Fill discipline:** ATM half-spread reference ≈ $0.15. If the spread is materially
   wider, patient limit inside the spread or **skip** — the backtest already showed what
   crossing costs.

---

## 7. Risk rules

- **Daily stop:** pre-set a max daily loss; honor it. 0DTE gamma punishes "one more try."
- **Half size** in HIGH vol, in POWER hour, and whenever Layer 1 and Layer 2 disagree.
- **No trade** in `TRANSITION`, against `AMPLIFYING`+`DIVERGING`, or past the gate.
- **No averaging down, no trailing the stop wider, no holding past 60 minutes.**
- **One position at a time** while in the paper protocol — every trade must be a clean
  data point.

---

## 8. The trade lifecycle (checklist form)

```
BEFORE     □ Regime bin noted (MarketState)         □ Page selected (§5)
           □ Dashboard gate: regime + flow OK        □ Levels pasted (chart + KDE box)
ENTRY      □ KDE support touched AND held (5m)       □ Flow CONFIRMING/FLAT
           □ Structure per §6 + spread ≤ ~$0.15 ref  □ Trade-assistant loaded
MANAGE     □ Stop = entry-bar low (no exceptions)    □ Time-stop ladder per page
           □ +target → take / trail per page         □ 60-min hard max
AFTER      □ Log to trades.csv (incl. regime page, flow state, structure, spread note)
           □ Skips logged too                        □ No conclusions before N≥30
```

---

## 9. The paper protocol (BINDING — the only validator)

- **Minimum N = 30 logged setups before any judgment** on any setup, exit rule, or
  structure choice.
- **Kill criteria:** hit-rate < 55% at N≥30, OR cumulative net P&L < 0 at N≥30 → the
  setup/rule is dead; record it and stop.
- **Log schema** (`data/paper/trades.csv`):
  `date, entry_ts, level, fill, exit_ts, exit_reason, structure, gross, fees, net,
  flow_state, notes` — `exit_reason` ∈ time_stop/invalidation/manual; `structure` ∈
  delta1_spy/delta1_mes/0dte_call/0dte_vertical/skip; `notes` carries the regime page,
  spread vs the $0.15 reference, and any ★ confluence.
- **Weekly review:** tally by setup × regime page; append the dashboard's forward
  scorecards. The dealer-gamma regime (DAMPENING/AMPLIFYING) accrues as a forward
  overlay — in a few months it becomes a third regime axis with real history.
- **Advancement of anything — sizing up, automating, trusting a scoreboard row — is a
  separate, explicit decision made only after the protocol speaks.**

---

## 10. Tools reference

| Tool | What it does | How |
|---|---|---|
| Levels generator | Daily KDE S/R + flip/walls/max-pain → dated `.ts` + CSV | `PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py` |
| `OptionsRR_MarketState` | Layer-1 regime header (regenerate when cuts/date change) | `scripts/zero_dte/generate_marketstate.py` |
| `OptionsRR_TradeAssistant` | Entry → target/stop lines + minute counters + alerts | `scripts/zero_dte/generate_trade_assistant.py` |
| Gamma dashboard | Layer-2 gate: combo GEX regime, flip, walls, whale flow, charm, playbook card, KDE box | Cowork artifact — reopen to refresh |
| Indicator scoreboard | Per-regime descriptive rankings (29,450 cells) | `docs/zero_dte/INDICATOR_SCOREBOARD.md` + CSV |
| Exit playbook | The §5 pages in full detail | `docs/zero_dte/EXIT_PLAYBOOK.md` |
| Chart loadout | Exact keep/remove lists per chart | `docs/zero_dte/CHART_LOADOUT.md` |
| Daily driver | The one-page routine | `docs/zero_dte/DAILY_DRIVER.md` |
| Capture scheduler | Auto-collects GEX/chain/flow/dark-pool/candles all day | launchd; logs at `~/Library/Logs/optionsrr/capture.log` |
| Paper log | The validator | `data/paper/trades.csv` |

---

## 11. The graveyard (why we don't re-argue these)

- **Indicator-vote stacking** — #112, 0 of 320 cells. More simultaneous votes did not
  improve decisions. This is why every chart carries one read per question.
- **0DTE option-structure expression at crossed spreads** — #110 Stage-B: the validated
  underlying edge went net Sharpe −4…−18 once theta + crossed legs were paid. This is
  why §6's fill rules exist.
- **MomentumContinuation delta-1** — #113: discovery Sharpe +2.11 → −0.64 out-of-sample;
  61.6% hit → coin flip. This is why every descriptive number in this document carries
  the paper-protocol caveat.
- **Daily trend-direction family** — closed in the earlier program. Not revisited.

Three pre-registered FAILs and one validated edge is the honest shape of this search.
The edge survives because everything else was allowed to die.

---

## 12. Glossary (one-liners)

**KDE S/R** — support/resistance from a kernel-density estimate over confirmed swing
pivots; statistically dense price zones. · **GEX** — dealer gamma exposure by strike;
sign sets whether hedging dampens or amplifies moves. · **Gamma flip** — strike where
per-strike net GEX changes sign nearest spot; dealer behavior pivots there. ·
**Call/put wall** — max |GEX| strikes; magnets/fences. · **Max pain** — strike
minimizing option-holder payoff; settlement gravity. · **Charm** — delta decay over
time; drives the late-day pin drift. · **Flow state** — cumulative signed
delta-notional of the day's big prints vs price (CONFIRMING/DIVERGING/FLAT). ·
**RVOL** — today's cumulative volume vs the same minute on prior days. · **MFE/MAE** —
max favorable/adverse excursion during the hold. · **reach10** — share of signals whose
MFE hit +10 SPX pts within the hold. · **Regime bin** — vol tercile × trend stack; the
page selector. · **N≥30** — the minimum sample before any rule is believed.

---

*Honest close: one validated entry, a measured map of everything around it, and a
binding protocol for what gets believed next. Descriptive numbers here are from
2024-06→2026-06 and can vanish out-of-sample (#113 proved it). Trade the system, log
the trades, let the record decide.*
