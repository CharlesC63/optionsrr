# SPX 0DTE discretionary playbook — KDE-support OPEN scalp

**Status: a manual decision aid, not a signal service. Nothing here advances anything.**
Advancement of any sleeve/expression remains a separate operator decision, gated on the
binding paper protocol below — not on this document.

---

## 0. Honest labelling (read this first — do not blur the two)

This playbook is built on the **one** durable finding of the 2026-06-04 pre-registered SPX
0DTE signal study (`optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`):

- ✅ **VALIDATED — the underlying directional edge.** A KDE-support touch, LONG, in the
  **OPEN** window (09:30–10:15 ET) on **I:SPX** had a genuine *underlying* edge over 2 years:
  path-IC **0.0455**, hit-rate **0.733**, binomial **p≈1.5e-10** at the 60-min hold (n=180);
  and path-IC **0.0422**, hit-rate **0.567**, **p=0.043** at the 5-min hold (n=180). This is a
  real, small, directional edge **in the index itself**.

- ❌ **FAILED — the 0DTE option-structure expression of it.** Both pre-registered structures
  (debit vertical, credit vertical) on those exact events **failed the four-metric advancement
  gate net of costs**: net Sharpe **−4 to −18**, DSR ≈ 0, at the honest trial count N=844. A
  ~0.15-pt ATM half-spread × 4 crossings (~0.6 pts round-trip) plus 0DTE theta overwhelmed a
  sub-point edge. "Right signal, wrong instrument."

**So discretionary trading here differs from the failed backtest in exactly one thing:
structure and fill control.** The edge is in the *direction of the underlying*; whether you
keep it depends entirely on **not paying the spread that sank the backtest**. If you express
this by crossing wide 0DTE spreads, you re-create the −4…−18 Sharpe. This playbook exists to
trade the validated *direction* with instruments/fills that preserve it — and to **measure
forward, honestly**, before anyone concludes anything.

No new predictive claims are made below. The flow/GEX overlays are Tier-F (forward-only,
**unvalidated for our edge**) per the pre-registration and the dashboard honesty banner.

---

## 1. The setup — the validated cell, verbatim

| Element | Rule (from the study's pre-registration) |
|---|---|
| **Window** | **OPEN only: 09:30–10:15 ET.** The edge was measured in this window. Other windows did not pass Stage-A for this trigger. |
| **Direction** | **LONG only.** (The short mirror was not a Stage-A passer.) |
| **Trigger** | Price **touches a KDE support** level — `dist_to_nearest_support ≤ 0.05% of spot` with `s1_strength ≥ 0.5` (the study's trigger). The morning's KDE levels are the GREEN `S1..S4` lines from the generated study (§4). |
| **Entry** | **Touch-and-hold:** enter after the bar touches support **and holds** (does not close decisively below). Do not pre-position; do not chase a level that has already broken. |
| **Invalidation (hard stop)** | **Entry-bar low breach** — exit if price trades below the entry bar's low (`low < entry_bar_low`). This is the study's exact level-invalidation rule; no trailing, no second target, no averaging down. |
| **Hold / time-stop** | The two **validated** holds are **5 min and 60 min** (both reported, both significant; 60-min was strongest). For an OPEN-window 0DTE scalp, treat **5–10 min** as the primary tier and the **60-min** as the "let-it-work" tier; **hard time-stop at the tier** regardless. No overnight — it is 0DTE. |

Levels are **estimates**, recomputed pre-open each day. A level that has not been touched is
not a trade. Two clean setups a morning is normal; zero is normal.

---

## 2. Flow confirmation — gate every setup on the dashboard card

Before taking the §1 setup, consult the dashboard's **playbook card** + flow engine
(`docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md` §5). These overlays are **Tier-F and
unvalidated for our edge** — they are a *veto*, not a reason to enter.

**Flow state** (price slope vs signed delta-notional flow slope over the window) is one of:
`CONFIRMING` / `DIVERGING` / `FLAT`. **Regime badge** is `DAMPENING` / `AMPLIFYING` /
`TRANSITION`.

- ✅ **Take the long only when flow is `CONFIRMING` or `FLAT`.**
- 🚫 **Never take it against `AMPLIFYING`-regime **divergent** tape** — `AMPLIFYING` + flow
  `DIVERGING` is the "0DTE-flow-vs-price divergence ⇒ VWAP-revert" trap; stand aside.
- ⚠️ `TRANSITION` (OI-GEX vs volume-GEX disagree, or spot sitting on the flip): **no new
  position** until it resolves.
- A KDE support that **coincides with the put wall / a dark-pool cluster / max pain** (a
  confluence level) is the higher-quality version of the setup.

**Session windows (per the dashboard spec):**
- **09:30–10:15 OPEN** — the validated window; this is where the §1 setup lives.
- **10:15–14:00 / 14:00–15:30** — the trigger was **not** validated here; if you trade, it is
  pure discretion off the same levels, logged but flagged as out-of-window.
- **≥15:30 POWER-HOUR** — gamma is maximal, moves are violent both ways: trade **with** the
  flow state only when `CONFIRMING` (never fade an `AMPLIFYING` move late); take pin-gravity
  fades toward the charm-meet / max-pain zone **only when flow is `FLAT`**; **half size, hard
  time-stop ≤ 10 min, limit orders only** (spreads widen). The study pre-registered 15:30–16:00
  as its own window so this is adjudicated with data, not asserted.

---

## 3. Structure guidance (honest) — how to keep the edge you measured

The study proved the **debit/credit verticals LOST net of spread-crossing at these holds**
(net Sharpe −4…−18). Therefore, in order of edge-preservation:

**(a) Delta-1 expression — preserves the raw edge (preferred).**
SPY shares (or MES/MNQ micro futures, or `/ES`) track the underlying directly, with a
~1-tick spread instead of a 4-leg option spread. The validated edge is a *directional
underlying* edge, so a delta-1 instrument is the **honest, minimal-friction** way to express
it. Size for the SPX-point move you expect over a 5–60-min hold.

**(b) 0DTE options — ONLY with patient limit fills well inside the spread.**
If you must use 0DTE options, **the whole game is the fill.** Use limit orders placed
**inside** the bid/ask and wait; **crossing the wide 0DTE spread re-creates the backtest
failure** (the −0.6-pt round-trip that sank a sub-point edge). A single long call (lower
leg count than a vertical) crossed patiently is closer to delta-1 than a 4-leg structure.
Never market-order a 0DTE spread on this setup.

**(c) Skip when the spread is too wide — the calibrated reference.**
The study's cost model used a **calibrated ATM half-spread of ~$0.15 SPX points** with a
**1-tick ($0.05) per-leg-per-side floor** (`src/optionsr/sims/zero_dte_costs.py`, LOCK-005
`config/costs.yaml`). **If the current ATM half-spread materially exceeds ~$0.15** (illiquid
strike, fast tape, post-event), **skip the option trade** — the friction is then a large
fraction of the edge. Either take it delta-1 or pass.

> The arithmetic to remember: edge ≈ sub-point per scalp; a 4-leg crossed vertical ≈ 0.6 pts
> round-trip. If your fills give back more than a fraction of the expected move, you are the
> backtest. Delta-1, or patient limits, or no trade.

---

## 4. The 60-second morning routine

Pre-open (or on demand), regenerate today's levels and paste them into thinkorswim:

```bash
PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_tos_levels.py   # --as-of YYYY-MM-DD optional
```

This computes the KDE S/R via the exact `KdeSupportResistance` indicator on I:SPX 5m and the
gamma flip / call & put walls / max pain from the latest capture-store GEX + chain partitions
(it **fails loud** if the capture store has no fresh data — it never fabricates levels). It
writes:

- `data/tos/SPX_levels_YYYY-MM-DD.csv` — the level list (level, kind, strength);
- `data/tos/OptionsRR_SPX_Levels_YYYY-MM-DD.ts` — a **generated ThinkScript study**.

Then, once each morning: thinkorswim → **Studies → Edit studies… → Create →** paste the
contents of the `.ts` file → **OK**, on a `$SPX` chart. The GREEN `S1..S4` lines are the KDE
supports (the §1 trigger); RED `R*` are resistances; YELLOW = gamma flip; CYAN/MAGENTA =
call/put walls; GRAY = max pain. Touch `Alert()`s fire when price comes within the tolerance
band. **Re-paste daily** — the levels are dated and the study header carries the honest label.

---

## 5. Paper protocol (PRE-DECLARED and BINDING)

This is declared **before** logging any trades, so the judgement cannot be moved after seeing
results. It mirrors the study's pre-registration discipline.

- **Minimum sample: log to N = 100; judge one-shot at N = 50 and N = 100.** No conclusions, no
  sizing-up, no "it's working" before the checkpoint. Every §1 setup that triggers is logged —
  winners, losers, and skips (with reason) — to avoid cherry-picking.
- **Kill criteria — LOCK-027 (supersedes the 2026-06-06 "hit-rate < 55% OR cum net < 0 at
  N ≥ 30" rule per LOCK-027).** Evaluated **one-shot** at **N = 50** and **N = 100** (NOT
  continuously — continuous monitoring inflated the old rule's false-kill to ~51%):
  1. **Wilson 80%-upper-bound of hit-rate < 0.55** ⇒ kill, **OR**
  2. **cumulative net P&L < 0 at N = 100** ⇒ kill.
  The old N ≥ 30 rule had a **28.6%** one-shot false-kill on a TRUE 60% edge (Audit
  2026-06-07, Finding 5); the Wilson rule cuts that to **~5.7%** at modest cost. Computed by
  `optionsr.lib.afml.gates.paper_protocol_kill(hits, n, cum_net)`. Hitting either ⇒ the
  discretionary expression is **dead** for this data; stop and record it — a FAIL is an
  acceptable, reportable outcome.
- **Log every trade** to `data/paper/trades.csv` (committed header template), one row per setup:

  | column | meaning |
  |---|---|
  | `date` | session date (YYYY-MM-DD) |
  | `entry_ts` | entry timestamp (ET) |
  | `level` | the KDE support price touched |
  | `fill` | actual entry fill |
  | `exit_ts` | exit timestamp (ET) |
  | `exit_reason` | `time_stop` / `invalidation` / `manual` |
  | `structure` | `delta1_spy` / `delta1_mes` / `0dte_call` / `0dte_vertical` / `skip` |
  | `gross` | gross P&L (instrument units) |
  | `fees` | commissions + the realised half-spread paid |
  | `net` | net P&L after `fees` |
  | `flow_state` | `CONFIRMING` / `FLAT` / `DIVERGING` (+ regime) at entry |
  | `notes` | confluence, spread width vs $0.15, window, anything flagged |

  A `skip` row (with `notes`) records a setup you declined (e.g. spread too wide) — these
  matter for an honest hit-rate denominator.
- **Weekly review:** append the harness's **Tier-F daily forward scorecards**
  (`optionsr.sims.zero_dte_study.tier_f`) alongside the week's `trades.csv` rows, and re-tally
  hit-rate + cumulative net vs the kill criteria. Do not re-tally mid-week to a decision.
- **Advancement of ANYTHING remains a separate operator decision** — gated on this protocol
  clearing **and** on a freshly pre-registered trial for any new instrument/expression (e.g. a
  delta-1 or longer-DTE expression is its **own** pre-registered study, not an extension of
  this one). This document advances nothing on its own.

---

## 6. Always-on risk strip

- **Spread check first:** ATM half-spread vs the ~$0.15 reference (§3c) — skip or go delta-1 if wide.
- **Hard time-stop** at the hold tier {5, 10, 60 min}; **hard invalidation** at the entry-bar low.
- **Power-hour:** half size, ≤10-min stop, limit orders only.
- **Daily stop:** pre-set a max daily loss; honour it. 0DTE gamma punishes "one more try".
- **Honesty:** the underlying edge is validated; the option expression is not. Every trade is a
  forward data point in a protocol, not a proven setup.

---

## 7. The OptionsRR visual-trading package (companion deliverables)

The discretionary workflow is supported by the visual-trading bundle (descriptive decision
aids — one decision per layer; the #112 confluence study, 0/320, showed stacking
simultaneous votes adds nothing):

- **`INDICATOR_SCOREBOARD.md`** — which of the 21 canonical indicators reach the operator's
  +10-SPX-pt target, ranked **per vol/trend regime** (hit-rate x reach10). DESCRIPTIVE
  rankings on 2024-06->2026-06 data, **NOT validated edges** — the #113 OOS trial showed
  in-window rankings can vanish out-of-sample (61.6%->50.4%). KDE-support-OPEN (§1) is the
  one validated entry; everything else on the board is a paper-protocol candidate only.
- **`EXIT_PLAYBOOK.md`** — the "is +10 realistic / when do I exit" answer, **one page per vol
  regime** (MarketState tells you which page applies today): profit target, the entry-bar-low
  stop (§6), the time-stop ladder, the 60-min hard max, and the per-structure exit translation
  (long options capture ~5.5 of a +10 move; debit/credit verticals need patient fills — the §3
  lesson, quantified on the 39 cached smiles).
- **`CHART_LOADOUT.md`** + **`DAILY_DRIVER.md`** — the three-layer TOS setup (Market / Trade /
  Positioning) and the morning-to-close routine, with the `OptionsRR_MarketState` (Layer 1) and
  `OptionsRR_TradeAssistant` (Layer 2) studies and where the gamma dashboard (§2) sits.

**The N>=30 paper protocol (§5, `data/paper/trades.csv`) is the ONLY validator of any
scoreboard cell or exit heuristic.** A high scoreboard rank is a hypothesis to paper-test, not
a green light. *(The swing-levels-generator handoff is PARKED by the 2026-06-04 visual pivot —
not executed here.)*
