# Strategy Catalog v2 — The Four Holding-Period Books

> **Canonical reference. RULE.** Re-chartered by **LOCK-034** (2026-06-10), superseding the
> v1 chart-timeframe roster. OptionsRR has exactly **four holding-period books**, each with
> a **fixed system roster**. You may not silently add a book or a system. Roster changes
> only via a decision record citing LOCK-034.
>
> Books are keyed to **expected trade duration** — the variable that actually determines
> structure choice, DTE, exit policy, and the gate's √(events/yr) annualization basis
> (LOCK-027 §3). The old sleeves were keyed to chart-bar timeframes from the operator's
> discretionary period; that taxonomy is retired (see the alias table at the bottom).
>
> All systems start at **RESEARCH** status. Nothing carries promotion status from v1.

## The four books

| Book | Expected hold | Typical structures | expected_events_per_year (declared per spec) |
|---|---|---|---|
| **H0 — 0DTE** | intraday | SPX 0DTE directional, iron flies, premium collection | high (per-session) |
| **H1 — 2–4 day** | 1–4 days | short-dated verticals, long options 7–21 DTE | mid |
| **H2 — weekly** | ~1–2 weeks | weekly credit spreads, 10–20 DTE debit spreads | mid |
| **H3 — position** | 2–8 weeks | 30–45(–60) DTE condors, debit verticals, ITM calls | low |

## System rosters (v2.0, fixed — LOCK-034 D1)

Each system is a **deterministic rule-based primary side model** (LOCK-034 D2): a composite
`system_score` column derived from the operator's verified discretionary systems (lesson
decks + clean-room TOS/TSP indicator layer), thresholded as a gridded, BH-FDR-controlled
campaign parameter. The 225+112 indicator sub-parts are meta-labeler confirmation features
only. Options data conditions every trigger (IF) and chooses the structure (HOW) per the
division-of-labor table in `docs/signals/catalog.md`.

### H0 — 0DTE *(data-blocked until intraday options data lands)*

| System | One-line thesis | Source system | Status |
|---|---|---|---|
| `0DTE-Dir` | directional ATM on negative-GEX momentum | v1 0DTE charter work | blocked-on-data |
| `0DTE-PC` | premium-collection iron flies on positive-GEX low-VIX VRP | v1 0DTE charter work | blocked-on-data |
| `MOMO-intraday` | volume-momentum continuation, 30/60m persistence | Monster MOMO deck | source received 2026-07-30 (continuation + reversal studies); system encoding pending trade-management spec; blocked-on-data |
| `TM-expert` | True Momentum on sub-15m frames ("expert mode") | TM Pro deck | blocked-on-data |

### H1 — 2–4 day

| System | One-line thesis | Source system | Status |
|---|---|---|---|
| `Layups` | mean-reversion inside 21d/252d channel bounds, squeeze-timed | layupSAT deck | RESEARCH (needs channel-% indicator) |
| `Monster-MOMO` | volume-driven momentum continuation above rising EMA8 | Monster MOMO deck | **ENCODED 2026-08-02** (`sleeves/H1/monster_momo/` — daily-degraded swing lane: primary = daily `MomentumContinuation` BuyScan indicator function, threshold 1; grey/GBTS + FibPocket 50–61.8% + squeeze + EMA8/21 as D2 confirmation features; `MomentumReversal` wired as BOTH exit signal and reversal-entry surface per deck s70; 30M GBTS timing + 0DTE SPX index lane NOT encoded — lake honesty; etching hash-pin + seed-table numbers operator-pending) |
| `RAF-fast` | exhaustion reversal (Ready+Aim+osc±1.2+arrow, no squeeze), short-hold variant | RAF Pro deck | RESEARCH |
| `Mean-Reversion` | RSI/BB ensemble fade in flat regime | v1 MR charter work | RESEARCH |

### H2 — weekly

| System | One-line thesis | Source system | Status |
|---|---|---|---|
| `Weekly-Wires-L1L2` | above weekly 21 EMA → sell put credit spreads at first test of weekly/monthly Quant-Pivot L1/L2; 80%-max-profit exit, out by Wed of expiry week | JC Weekly Wires deck | RESEARCH |
| `RAF-full` | exhaustion reversal, OTM debit spread Δ30/Δ10 10–30 DTE, ≥3:1 RR, 21-EMA reversion target | RAF Pro deck | RESEARCH |
| `Dip-Buy` | pullback into the EMA entry zone inside an uptrend | v1 B1 charter work + Squeeze Ultra entry mechanics | RESEARCH |

**Testimony-sourced, NOT YET ROSTERED (LOCK-034 D1: the roster addition is an
operator-only decision record; row shipped flagged, pending ratification):**

| System | One-line thesis | Source system | Status |
|---|---|---|---|
| `Squeeze-Anticipation` | anticipation entry INSIDE compression: squeeze dots on (not fired), histogram still adverse (the discount), 8>13>21 stack regime read (HTF regime legs operator-pending), RAF ready+buy or HiLo Elite arrow already present; bearish mirror; exit on signal fade (predicate operator-pending) | operator testimony, system #8 (PROGRESS SESSION-26 add. 40/40a, 2026-08-07 — no deck) | **ENCODED 2026-08-07** (`sleeves/H2/squeeze_anticipation/` — book H2 PROPOSED, OPERATOR-CONFIRM vs H3; etching hash-pin, events band, and all conventions per the spec header's 17-item OPERATOR-PENDING/CONFIRM list; roster addition operator-pending) |

### H3 — position

| System | One-line thesis | Source system | Status |
|---|---|---|---|
| `Squeeze-Ultra` | multi-TF squeeze compression → pullback entries into 8/13/21 EMA zone; exits 1.5/2.5 ATR | Squeeze Ultra deck (source-verified import) | RESEARCH |
| `True-Momentum` | TotalScore ≥95/.33ATR@10EMA, 75–94/.45ATR@20EMA trend entries, one-TF-down confirmation | TM Pro deck | RESEARCH |
| `VRP-Condors` | short VRP via iron condors when implied rich vs forecast (e.g. `iv_fcst_ratio`) | v1 D / EDGE-01 line | RESEARCH (EDGE-01 under cemetery moratorium until 2027-05-27) |
| `Trend-Continuation` + `Macro-Overlay` | EMA-stack trend persistence; regime-conditional macro overlay | v1 A/A2/M charter work | RESEARCH |

**Shared filter (not a sleeve):** `10x` breakout-quality state (green/red/yellow bars,
DMI/ADX>20 + volume) ships as a feature available to every system's meta-labeler.

## Directory layout

```
src/optionsr/sleeves/
  H0/   0dte_dir/  0dte_pc/  momo_intraday/  tm_expert/
  H1/   layups/    monster_momo/  raf_fast/   mean_reversion/
  H2/   weekly_wires/  raf_full/  dip_buy/
  H3/   squeeze_ultra/ true_momentum/ vrp_condors/ trend_continuation/
  _regime/   (Regime Agent — not a strategy system)
```

Every system directory keeps the v1 skeleton: `spec.yaml` (book, expected_events_per_year
band, structure menu, exit policy), `features.py`, `primary_model.py` (the system score),
`meta_labeler.py`, `pipeline.py`, `bet_sizing.py`, `tests/`.

## Retired v1 roster (provenance alias table — LOCK-034 D1; no semantic mapping)

| v1 sleeve | Disposition |
|---|---|
| A, A-195, A2, B1, B3, MR, QB, I39, I78, 0DTE, D, M | `RETIRED-BY-LOCK-034` |

Cemetery moratoria attach to edge/signal ids and remain enforced regardless of taxonomy.
The 30 LOCK-023 v1 strategy charters are closed as historical (LOCK-034 D5); v2 etchings
live in `feature_registry/strategy_charter_v2/{H0,H1,H2,H3}/`.
