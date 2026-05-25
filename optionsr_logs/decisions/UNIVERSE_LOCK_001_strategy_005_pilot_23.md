# UNIVERSE_LOCK 001 — Strategy 005 pilot 23-ETF universe

**Date:** 2026-05-25
**Scope:** Strategy 005 (VRP-IC-Index / Vol-Sell) `--live` LOCK-018 gate runs
**Authority:** sourced verbatim from `config/universe_v2.yaml`, locked under LOCK-009-v2
**Cross-reference:** PR-VolSell-ORATS-Load handoff (Vol-Sell PR-3 of N)

---

## 1. Purpose

The Strategy 005 ORATS panel loader needs an explicit pilot universe so cross-sectional
features (rank / percentile) have a consistent cohort across runs. The handoff
prompt calls this the "23-ticker tier 1+2+3 ETF universe" and requires it to be
sourced from a `UNIVERSE_LOCK_*.md` decision record. This document is that
record.

The pilot universe was not invented for this PR — it is the union of
`config/universe_v2.yaml`'s `tier_1_broad_etfs` (4) + `tier_2_spdr_sectors` (11) +
`tier_3_industry_etfs` (8) = **23 tickers**. `universe_v2.yaml` is itself
hash-pinned under LOCK-009-v2.

The Strategy 005 *training* universe stays at `[SPY, QQQ, IWM]` (per the card's
`universe:` field). This pilot universe is for data loading and cross-sectional
context only.

## 2. Tickers (23)

### Tier 1 — Broad-market ETFs (4)
- SPY  — S&P 500
- QQQ  — Nasdaq 100
- IWM  — Russell 2000
- DIA  — Dow Jones Industrial

### Tier 2 — SPDR sectors (11)
- XLK  — Technology
- XLF  — Financials
- XLE  — Energy
- XLV  — Healthcare
- XLI  — Industrials
- XLC  — Communication Services
- XLU  — Utilities
- XLY  — Consumer Discretionary
- XLP  — Consumer Staples
- XLRE — Real Estate
- XLB  — Materials

### Tier 3 — Industry / thematic ETFs (8)
- SMH  — Semiconductors
- XBI  — Biotech
- KRE  — Regional Banks
- ITB  — Homebuilders
- IYR  — REITs
- XOP  — Oil & Gas Exploration
- GDX  — Gold Miners
- ARKK — Growth / Innovation

## 3. Code consumption

The pilot universe is exposed to Python via
`src/optionsr/strategies/strategy_005_vrp_ic_index/universe.py`:

```python
PILOT_UNIVERSE_23:    tuple[str, ...] = (...)   # the 23 tickers above
TRAINING_UNIVERSE_3:  tuple[str, ...] = ("SPY", "QQQ", "IWM")
```

`universe.py` MUST import from `config/universe_v2.yaml` at module load (no
hard-coded duplication) so any tier-1/2/3 mutation in `universe_v2.yaml`
propagates without a code change. The module asserts the loaded list has
length 23 and the expected member set on import; a mismatch raises
`UniverseLockMismatch` immediately so a silent drift is impossible.

## 4. Mutation procedure

The pilot universe is mutated only by mutating `config/universe_v2.yaml`'s
tier_1/2/3 buckets — which already goes through LOCK-009-v2's mutation
procedure (PR + lock_manifest re-pin). When that happens:

1. Update this record's "Tickers" section to mirror `universe_v2.yaml`.
2. Re-pin this record's hash in `optionsr_logs/decisions/lock_manifest.txt`.
3. Re-run the Strategy 005 `--live` LOCK-018 gate; attach a fresh
   `STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE.md` record reflecting the new
   universe.

## 5. Cross-references

- `config/universe_v2.yaml` — source of truth for the tier buckets.
- LOCK-009-v2 — `universe.yaml` immutability lock.
- LOCK-018 — advancement gate (DSR + path-IC + AUC + post-cost Sharpe).
- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_2026-05-25.md` —
  prior synthetic verdict (FAIL).
- `optionsr_logs/decisions/STRATEGY_005_LOCK_018_GATE_<DATE>_LIVE.md` —
  first real-ORATS verdict (written by this PR's `--live` run).
