# Strategy Sleeve Catalog — The 12 Canonical Sleeves

> Source: `OptionsRR_CLAUDE_MANUAL.md` §1. **RULE.** OptionsRR has exactly 12 strategy sleeves. You may not invent a thirteenth. You may not silently retire one. You may rename only via LOCK. The roster is locked from `OPTIONSR_PROJECT_ANCHOR.md` v1 (2026-05-10).
>
> All 12 **restart from scratch** in OptionsRR. Each sleeve is at status `RESEARCH-RESTART` until it produces a ship-rule-passing PR under the OptionsRR signal layer.

## The roster

| ID | Timeframe | What it trades | Instrument | One-line thesis |
|---|---|---|---|---|
| **A** | daily / swing | Trend continuation long via aligned EMA stack + squeeze release + B3 trend ensemble | long calls, debit verticals 30–90 DTE | EMA stack 8/13/21/34/55/89 fully ascending = trend persistence at multiple horizons |
| **A-195** | 195-min (2 bars/session) | Trend variant of A on AM/PM half-session bars | options | AM-bar momentum predicts PM-bar continuation; 195-min is canonical 2-bar/day frame |
| **A2** | daily / swing | Bearish trend continuation via descending EMA stack | puts, debit put verticals 30–90 DTE | Does the EMA-stack edge hold symmetrically in downtrends, or is put skew / VRP a structural headwind |
| **B1** | daily | Dip-buy in uptrend: A gate + RSI/BB pullback ensemble | ATM calls, tight debit verticals 21–45 DTE | Trend tailwind + mean-reversion bounce double edge; needs A as pre-condition |
| **B3** | daily | Capitulation long at extreme fear; B3-Ensemble bottom 5th pct + categorical filters | options | Behavioural panic + short-cover bounce after VIX spike + breadth thrust |
| **MR** | daily | Pure mean reversion; RSI + BB ensemble, regime-neutral via ADX<20 | ATM calls/puts 5–15 DTE; debit verticals if IV>50pct | RSI(2)<10 in flat regime; differentiator from B1 is no EMA-stack requirement |
| **QB** | daily / 1–5 day hold | Quick bearish mean reversion; fade bounce inside descending EMA stack | put debit verticals 7–21 DTE | Exhaustion of short-covering during downtrends |
| **I39** | 39-min (10 bars/session) | ORB + VWAP reversion + mid-session continuation | 0DTE / 1DTE SPX, QQQ, SPY ATM | First-bar opening-range breakout confirmed by 2nd-bar momentum |
| **I78** | 78-min (5 bars/session) | Gamma pin plays + EOD positioning trades | 0DTE / 1DTE ATM | GEX concentration > 2× pins price near Call/Put walls 68–78% of sessions |
| **0DTE** | intraday (5/15/30/60 min lookbacks) | Two variants: directional ATM long + premium-collection iron flies | SPX 0DTE options | 0DTE-Dir on negative-GEX momentum, 0DTE-PC on positive-GEX low-VIX VRP |
| **D** | daily / 30–45 DTE | Premium collection via VRP; iron condors on index ETFs | iron condors SPY/QQQ/IWM | VRP positive across multi-lookback realized vol vs IV; chop-filter regime gate |
| **M** | macro / index overlay | Regime-conditional macro overlay sleeve | options | Cross-sleeve regime gate + portfolio-level macro hedge |

## Sleeve directory layout

One directory per sleeve, all created on day 1 as empty stubs:

```
src/optionsr/sleeves/
  A/         A_195/     A2/        B1/        B3/        MR/
  QB/        I39/       I78/       _0DTE/     D/         M/
  _regime/   (Regime Agent — not a strategy sleeve)
```

Every sleeve directory contains the same skeleton:

```
sleeves/<ID>/
  __init__.py
  spec.yaml          # frozen sleeve identity + ship-rule targets
  features.py        # what features this sleeve consumes (signal-sleeve calls)
  primary_model.py   # rule-based side model
  meta_labeler.py    # XGBoost / LightGBM meta-labeler
  pipeline.py        # AFML pipeline orchestration for this sleeve
  bet_sizing.py      # Kelly-fractional sizing (Ch 10)
  tests/
```
