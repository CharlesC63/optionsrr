# Economics screen — operator digest (B2 / LOCK-052 D5 priority 1)

Run: `ECONSCR-20260731T064238Z` (disclosed, activity ledger). Full outputs:
`optionsr_logs/reports/ECON_SCREEN_2026-07-31/` (events.parquet 709,199 rows,
cells.parquet 223 cells, SUMMARY.md, run_meta.json; parquets mirror-only per
gitignore). REPORT-ONLY, zero trial charges (structural rail), zero network,
discovery window only (2016-07-05 → 2023-02-15, code-derived, embedded).

POPULATION for every number below: 709,199 priced events — all 12,252
mirror-enumerated chain-bearing tickers × 80 unconditional monthly entries ×
7 structures at frozen sim defaults, discovery window, 1-contract, entry-only
friction (intrinsic-settlement convention; managed exits ≈ double friction).
UNCONDITIONAL entries carry no signal, so gross MEANS are negative by
construction; the deliverable is the MAGNITUDE structure: how much gross a
signal must extract vs what friction eats.

## 1. Structure level (friction share = mean cost / mean |gross|)

| structure | n | mean gross | mean \|gross\| | LOCK-005 | fs | empirical | fs |
|---|---:|---:|---:|---:|---:|---:|---:|
| long_call | 137,442 | −23.79 | 221.44 | 5.83 | .026 | 36.45 | .165 |
| long_put | 137,433 | −78.50 | 237.06 | 5.87 | .025 | 40.10 | .169 |
| debit_vertical | 145,073 | −55.86 | 148.13 | 11.48 | .077 | 64.96 | **.439** |
| put_debit_vertical | 125,099 | −82.99 | 170.35 | 11.49 | .067 | 76.94 | **.452** |
| call_credit_vertical | 70,332 | −53.61 | 145.57 | 11.54 | .079 | 33.57 | .231 |
| put_credit_vertical | 77,906 | −22.04 | 138.11 | 11.64 | .084 | 36.70 | .266 |
| iron_condor | 15,914 | −52.89 | 221.15 | 22.88 | .103 | 41.87 | .189 |

ORATS-published-schedule basis runs slightly above empirical (0.75/0.56 of
width; 2-leg bracketed [0.56, 0.75], never interpolated). Credit structures
show the expected positive-median / negative-mean short-premium skew.

## 2. THE finding: the width gradient decides everything

Friction share by empirical width quintile (per-structure quintiles of summed
relative quoted spread at the traded legs; Q1 = tightest):

| structure | Q1 | Q2 | Q3 | Q4 | Q5 |
|---|---:|---:|---:|---:|---:|
| put_credit_vertical | **.082** | .172 | .282 | .485 | .761 |
| iron_condor | **.072** | .145 | .204 | .268 | .390 |
| debit_vertical | **.097** | .237 | .464 | .723 | **1.069** |

In the widest quintile, debit-vertical friction EXCEEDS mean gross magnitude
— uninvestable regardless of signal quality. In the tightest quintile every
roster structure runs 7–10%.

Sharpest pocket (descriptive, no threshold): tightest quintile × realized DTE
21–35 — condor fs **.069** at mean |gross| $346 (n=2,770), put credit
vertical **.071** (n=6,286), call credit vertical **.072** (n=5,873). The
36–50 bucket runs .086–.100. Q1 ticker counts: 445 (condor-eligible) to
~1,560–1,584 (credit verticals), ~2,950 (singles).

## 3. What this says (and does not say)

- TA §7 asked whether any structure/tier/DTE has gross large enough that
  chartered friction stays small against it. Measured answer: **yes, in the
  tight-liquidity pocket (≈7% of gross magnitude at Q1 × 21–35 DTE), and
  emphatically no in the wide tail (39–107%)**. Universe selection is
  load-bearing economics, not hygiene.
- The config-tier axis is degenerate as predicted (698,967 of 709,199 events
  price at the mid_cap default): LOCK-005's flat charge (~.067–.103 fs) is
  roughly calibrated to the TIGHT HALF of the universe and understates the
  wide tail — consistent with the LOCK-005 am-001 conservatism note that the
  width overlay is the empirically-grounded path for the 12k population.
- This screen proves nothing about edges. It bounds what any future edge must
  clear, per cell, in measured dollars.
- Caveats: EOD quoted widths are biased wide (conservative direction);
  entry-only friction convention; unconditional-entry population.

## 4. Decisions this enables (operator's, none taken here)

1. Roster economics (D4.5 packet §6 / TA §7): the roster survives in the
   tight-width pocket; wide-tail names need exclusion by measured width, not
   by cap-tier label.
2. Tier model: the width data can replace the XSP planning estimate and
   inform any future tier/default revision (evidence now exists in
   events.parquet: per-ticker measured widths).
3. Universe policy for the TOS engine line: the Q1 pocket (~450–3,000 names
   depending on structure) is the natural campaign universe candidate.
