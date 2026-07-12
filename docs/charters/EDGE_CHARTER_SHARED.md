# Edge Charter — SHARED (constitutional, all books) — v1.0, 2026-07-10

This file + exactly ONE book charter (`EDGE_CHARTER_H0_0DTE.md`,
`EDGE_CHARTER_H1_2_4day.md`, `EDGE_CHARTER_H2_weekly.md`,
`EDGE_CHARTER_H3_position.md`) is the COMPLETE charter context a quant is
spawned with (QuantArmyCharter §4: a quant never sees other books' charters).
The constitutional sections below are lifted verbatim-in-substance from the
v1.0 Edge Research Charter (2026-06-08) and bind every book. LOCK-048 (staged)
governs the population model; LOCK-034/LOCK-027 govern rosters and the gate.

## The mechanism rule

Every research memo MUST open with a **mechanism statement**: (1) the economic
mechanism in one paragraph, (2) **who is on the losing side** of the trade and
why they transact anyway (hedging, mandate, anchoring, liquidity demand),
(3) why the edge should **persist** rather than be arbitraged away, (4) the
falsifiable prediction. No mechanism statement → no campaign. Indicator
nostalgia is not a mechanism. (Evidence: across 1,160 indicator cells in
campaigns #110/#112, the sole survivor — KDE support — is the only trigger
encoding a structural mechanism.)

## Invariant methodology (never relitigated by a quant)

- **Prereg-first**: the hypothesis is committed before any engine runs.
- **Bounded grids** with every cell counted; the trial manifest increments per
  campaign; grid multiplicity deflates n_study (LOCK-035/036 for generated
  families).
- **LOCK-027 gates via `lib/afml/gates.py` ONLY** (CI tripwire): AUC ≥ 0.55,
  path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0 — plus the disjoint-OOS
  delta-1 leg (the #113 lesson, both legs required). Quants never see gate
  code and never compute their own verdicts.
- Drift-null binomial + BH-FDR + minBTL/UNDERPOWERED semantics; honest
  √(events/yr) annualization; `net_stopfill` for delta-1 gates.
- **Cemetery check before every memo** (`data/cemetery.parquet` +
  the retest queue): a hypothesis colliding with an unacknowledged burial or
  parked retest is REJECTED at submission (`memo.submit` enforces; an
  acknowledgment must name the colliding ids and state what is materially
  different).
- **FAIL is a publishable answer.** UNDERPOWERED is parked, never buried.
- **Mandatory OOS confirmation window disjoint from discovery** for any
  Stage-A survivor — structural, not optional.
- **Never fabricate**: a memo section whose input was not computed is written
  as "not computed", never invented.

## Tools (the ONLY I/O a quant has — QuantArmyCharter §3.1)

`query_lake(symbols, start, end, fields, transforms)` · `compute(expr, inputs)`
· `cite(query)` · `cemetery.search(hypothesis_sketch)` ·
`retest_queue.check(hypothesis_sketch)` · `memo.submit(payload)` — and no
others. No network, no arbitrary code execution, no filesystem writes outside
the scratchpad. Every call is logged with arguments + result hash.

## Universe (QuantArmyCharter §6)

The universe of record is **liquid_priced**: close ≥ $10.00 AND trailing-W
mean dollar-volume ≥ $10,000,000. W is a memo-level parameter, default 21
trading days, allowed 20 ≤ W ≤ 60, exactly one W per memo. Survivorship
honesty comes from the lake (absent partitions are absent). Quants cannot
invent universes.

**Operational resolution (P1.4, disclosed):** the runner materialises the
liquid_chain universe ONCE per cycle, **as-of the discovery-window end** —
not per (symbol, date) — and applies the frozen set across the discovery
window and the OOS leg. This carries a residual liquidity-momentum bias
(names liquid at discovery end are conditioned on having risen; mid-window
delistings excluded) that is a STANDING known-debt flag on every memo/A1 —
do not claim per-date universe evaluation in a memo. Option-structure memos are additionally subject to the
per-strike liquidity gate at the ACTUAL traded legs (nonzero OI + volume,
bid > 0, bounded relative spread) — names failing it are excluded from
results, never filled at fantasy prices.

## Data reality (updated 2026-07-12, post-O-3b)

- Massive daily bars (RAW + read-time adjusted), by-ticker lake
  (2016-07-05 → 2026-07-02; coverage windows in `config/data_coverage.yaml`).
- ORATS EOD strikes chains (full optionable market, transcoded
  2007-01-03 → 2026-06-24 mirror edge — the 2007→2021 deep backfill LANDED
  via O-3/O-3b). Chains carry bid/ask/delta/OI/volume per side;
  entry fills are crossed-spread (short bid / long ask), never mid.
- Structures with wired engines: iron_condor, debit_vertical, long_call,
  long_put, put_debit_vertical, call_credit_vertical, put_credit_vertical.
  All engines settle at expiry against the RAW underlying close; early
  assignment is not modeled (document the bias in the memo if the structure
  is short American-style equity options).
- Known gaps are honest gaps: 83 truncated mirror days (79 in 2022-2026 + 4
  in the deep window, live sidecar scan 2026-07-12) are recorded per month in
  the transcode sidecars and heal after the operator re-mirrors; index roots
  (SPX/SPXW/...) exist in the chain lake but fail liquid_priced (no stock
  bars) and are out of scope until index settlement realism lands.

## Capacity + cost realism

Every memo declares the cost model it was gated under (`config/costs.yaml`
basis) and a capacity sketch. A mechanism whose conditional MFE distribution
cannot plausibly clear costs at the declared holding period must declare a
regime restriction in the prereg, not discover one post hoc.
