# PR-IND-GAPS-040 — Indicator prerequisites for the first-wave system sleeves

**Branch:** `pr/ind-gaps-040` off `main` (≥ #150). Open as PR vs `main`. Do not self-merge.
**Why:** Charter v2 (LOCK-034 D2/D9) encodes the operator's discretionary systems as
rule-based primaries. The first wave (Weekly-Wires H2, Squeeze-Ultra H3, RAF H1/H2) needs
three instrument gaps closed first. Quants-guild scope; lake-only; no live data.
**References:** import audit
`optionsr_logs/audits/TOS_INDICATOR_IMPORT_AUDIT_AND_RESTRUCTURE_PROPOSAL_2026-06-09.md`
Part 1 gaps 1/2/4; lesson decks on file; `docs/indicators/catalog.md`.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Quants allow-list paths only: `src/optionsr/indicators/**`, `tests/indicators/**`,
  `feature_registry/**`, `docs/indicators/**`, plus one decision-record file in
  `optionsr_logs/decisions/` (NOT a LOCK — the TrendSpider-addition precedent:
  `TRENDSPIDER_INDICATORS_2026-06-04.md`).
- **No formula changes to existing indicator math.** Parameterization and additive presets
  only. Every change passes the existing truncation-invariance suites.
- No backtest/thesis work here — instruments only (the catalog's standing rule).
- Per-file ruff; no new dependencies.

## Scope (3 items + docs)

### 1. `QuantPivots` aggregation parameter — WEEK | MONTH | QUARTER
The Weekly Wires system trades monthly and quarterly L1/L2 levels ("monthly levels → weekly
chart + weekly 21 EMA; quarterly → monthly chart"). Generalize the causal weekly grouping
to a `analysis_period` param (`WEEK` default — DAILY branch behavior byte-identical to
today, pinned by a regression test against current outputs). MONTH and QUARTER use the
same completed-prior-periods leak-free statistics (calendar-month / calendar-quarter
grouping). Truncation-invariance tests for all three periods; hand-computed golden test
for one MONTH case.

### 2. New indicator: `PriceChannels` (the layupSAT instrument)
`src/optionsr/indicators/price_channels.py`, plainly-named (NOT a TOS port — no source
exists; spec from the layupSAT deck): rolling N-day high/low channels for N ∈ {21, 252}
(parameterized), channel mid, and **channel-%** (position of close within the channel,
0–100) per N. Causal trailing windows only. Conforms to the repo `Indicator` ABC; every
sub-part a named numeric series; 19-test pattern + truncation invariance; feature-registry
cards per sub-part; catalog section added (marked "canonical spec from operator deck,
plainly-named equivalent"). Decision record:
`optionsr_logs/decisions/PRICE_CHANNELS_INDICATOR_2026-06-10.md` (operator-authorized
addition under LOCK-034 D9; ≤5/week LOCK-008 budget: this is 1).

### 3. `EmaFibStack` presets (operator decision 2026-06-09)
Parameterize the ribbon; ship named presets `zone_8_13_21` (Squeeze Ultra entry-zone
ribbon: EMA 8/13/21 + alignment/slope/onset states over those three) and `fib_full`
(current 8/13/21/34/55/89 — DEFAULT, byte-identical regression-pinned). Record
`raf_8_21_34_55_89` as a defined-but-inactive third preset constant with a comment citing
the RAF deck. Catalog updated; the "awaiting operator confirmation" flag on EmaFibStack is
replaced by a pointer to the recorded operator decision.

### 4. Docs
Catalog entries for all three changes; feature-registry cards; PROGRESS.md dated section.

## Acceptance criteria
1. All CI green; full `tests/indicators/**` suite green (existing 448 + new); regression
   tests prove WEEK QuantPivots and `fib_full` EmaFibStack outputs are byte-identical to
   pre-PR behavior.
2. `PYTHONPATH=src python -c "from optionsr.indicators.price_channels import PriceChannels"`
   works; sub-part count stated in the PR body and catalog.
3. PR body: maps each item to the import-audit gap it closes and names the first-wave
   system it unblocks (Weekly-Wires ← item 1; Layups ← item 2; Squeeze-Ultra entry zone ←
   item 3).

**Out of scope:** Monster MOMO (blocked on operator ThinkScript upload — do NOT spec a
substitute here), any system/sleeve code, any score column, mining, dashboard.

**End of PR-IND-GAPS-040 handoff.**
