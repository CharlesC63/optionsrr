# OptionsRR — 0DTE Exit Playbook (descriptive)

> Descriptive rankings on 2024-06->2026-06 data. NOT validated edges -- the #113 OOS
> trial showed in-window rankings can vanish out-of-sample (61.6%->50.4%). The one
> validated entry remains KDE-support-touch at the OPEN (#110). The N>=30 paper
> protocol is the only validator.

These are **descriptive exit heuristics** read off the excursion tables
(`excursion_baseline.csv`, `excursion_curves_*.csv`, `structure_translation_summary.csv`),
all in **I:SPX points** on signals timed on SPY. The MarketState study tells you which
**vol-regime page** applies today (LOW / MID / HIGH tercile of trailing-5d realized vol).
The stop and the 60-min hard max are the same on every page; the **target and the
time-stop ladder scale with the regime**.

## Is +10 SPX points realistic? (the headline)

`P(price travels >= +10 pts favorably within H minutes)`, OPEN window, by vol regime
(from `excursion_baseline.csv`):

| vol regime | 5 min | 10 min | 15 min | 30 min | 60 min | median reach @10 / @30 min |
|---|---:|---:|---:|---:|---:|---|
| **LOW**  | 11% | 26% | 38% | 61% | 77% | 6.8 / 11.6 pts |
| **MID**  | 18% | 35% | 47% | 69% | 86% | 7.8 / 13.6 pts |
| **HIGH** | 33% | 58% | 72% | 88% | 97% | 11.2 / 19.7 pts |

**Read:** +10 pts in **5-10 min is a HIGH-vol move** (33-58% there). In **LOW vol it is a
tail move at 10 min (26%)** and really a **30-60 min trade** (61-77%). The operator's
"+10 in 5-10 min" is only a normal expectation when realized vol is in the top tercile.

---

## Page: LOW-vol regime (realized vol <= ~0.077)

- **Profit target:** the fixed **+10 pts is a stretch in 5-10 min (26% @10 min)**. Use a
  **vol-scaled target of +7 pts** (the ~10-min median reach) for a quick scalp; hold for
  the **+10 only if you can give it 30 min** (61%). Take +10 when offered.
- **Stop (every regime):** exit on a breach of the **entry SPY bar's low** (long) / high
  (short) — the studies' validated invalidation. Manual on the chart; the trade-assistant
  plots a configurable stop line.
- **Time-stop ladder:** if **not +5 pts by 10 min**, the move is slow for LOW vol —
  tighten. If **not +10 by 30 min, scratch**: historically the odds of *ever* reaching +10
  after that drop sharply (KDE-OPEN example: `P(reach+10 | not by 30 min) = 47%`, and only
  **20% after 45 min**).
- **60-min hard max:** flat by 60 min regardless (0DTE — theta + pin risk into the close).
- **Structure:** in slow tape, **long options** are the only structure that pays a small
  move (below). Avoid verticals/credit spreads unless you will hold 30-60 min at patient
  mid fills.

## Page: MID-vol regime (~0.077 < realized vol <= ~0.123)

- **Profit target:** **+10 pts is reachable in 10-15 min ~35-47%** of the time. Take **+10**;
  if **+10 by 10 min, trail** for the ~14-pt 30-min median.
- **Time-stop ladder:** if **not +7 by 15 min, scratch toward the stop**; if **not +10 by
  30 min**, close (you are below the 69%-by-30-min cohort and theta is accruing).
- **Stop / 60-min max:** as above.
- **Structure:** long options for the fast take; a **call/put debit vertical** is viable
  only at **patient mid fills** and a >=15-30 min hold (crossing kills it -- below).

## Page: HIGH-vol regime (realized vol > ~0.123)

- **Profit target:** **+10 pts is a normal 5-10 min move (33-58%)**. **Raise the target to
  +15-20 pts** (the 10-30 min median reach is 11-20 pts) OR take +10 fast and re-enter.
  Widen the mental stop to match the wider range.
- **Time-stop ladder:** if **not +10 by 10 min**, you are in the minority cohort -- but
  HIGH-vol tape mean-reverts fast, so honor the entry-bar stop rather than time alone.
- **Stop / 60-min max:** as above; in HIGH vol the entry-bar-low stop triggers more often
  (wider bars) -- size **half** per the MarketState bias line.
- **Structure:** long options capture the most of a large fast move; debit verticals cap
  your upside exactly when HIGH vol would pay -- prefer **long calls/puts** here.

---

## Per-structure exit translation (what +10 pts is worth)

Median across the 39 cached prior-EOD ORATS smile dates (#110), priced at the OPEN, ATM
/ first-OTM (study-1 strike rules). Two fill columns: **crossed** = net of the calibrated
crossed half-spread; **patient** = mid fills. P&L in SPX option points per a **+10-pt
favorable underlying move**. Caveat: frozen-prior-EOD-smile mids, error band **+/-5.98
pts (+/-7.57 ATM)** -- directional guidance, not fillable quotes.

| structure | +10 @10min (crossed) | +10 @10min (patient) | +10 @60min (crossed) | theta @60min (0 move) | breakeven move (crossed) |
|---|---:|---:|---:|---:|---:|
| **long call** | **+5.47** | +5.83 | +4.88 | -0.75 | **1.0 pt** |
| **long put** | **+5.46** | +5.76 | +4.89 | -0.72 | **1.0 pt** |
| call debit vertical | +0.32 | +0.92 | +0.33 | -0.07 | 7.0 pts |
| put debit vertical | +0.07 | +0.87 | +0.10 | -0.05 | 9.5 pts |
| put credit spread | +0.08 | +0.87 | +0.20 | +0.18 | 9.5 pts |
| call credit spread | +0.42 | +1.02 | +0.59 | +0.23 | 5.0 pts |

**The structure rules (the #110 lesson made concrete):**
- **Long calls/puts are the only structure that pays a 5-10 min +10 move** — they capture
  **~5.5 of the 10 pts** (ATM delta ~0.55), breakeven is just **1 pt**, and a 10-min hold
  costs almost no theta (-0.12). This is the default 0DTE scalp structure.
- **Debit verticals barely net anything after crossing** (+0.07 to +0.32 on a +10 move):
  the 2-leg crossed spread eats it and breakeven needs **7-9.5 pts**. Use them ONLY at
  **patient limit/mid fills** (+0.87 to +0.92) and a >=15-30 min hold; never cross a wide
  4-leg spread to chase a fast move (study-1's Stage-B FAIL).
- **Credit spreads are theta-paced** — near-zero P&L on a fast +10 (+0.08-0.42), with the
  edge coming from **time** (positive theta +0.18-0.23 over 60 min). A credit spread does
  **NOT** fit a 5-10 min directional hold; it is a slow, hold-to-decay structure.

## Honest close

These are descriptive heuristics from one 2024-06->2026-06 window. The #113 OOS trial is
the standing warning that in-window numbers can vanish out-of-sample. **The N>=30 paper
log (`data/paper/trades.csv`) is the only validator** — log every trade with its regime
page, target/stop, and structure, and let the paper record confirm or kill each rule.
