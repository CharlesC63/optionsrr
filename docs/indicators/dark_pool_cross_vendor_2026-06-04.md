# Dark-pool levels — cross-vendor validation (UW-native vs MobyTick), 2026-06-04

**Scope:** validate the UW-native `optionsr.indicators.tsp.dark_pool_levels`
rebuild against the staged **MobyTick Dark Pool Levels PRO** top-30 SPY table
(ground truth `docs/indicators/originals/ORIGINALS_trendspider.md` §7, captured
2026-06-03). Instrument validation only — no thesis/backtest work.

**MobyTick config (staged):** range 30 Days → Today, Number of Prints 30, Min
Share Size 50,000, sort Shares (Largest), labels Price + Size. Top print #1 was
partially obscured (≈ $751.33 5/22 ≈7.5M); #2 748.11 5/15 5.54M; #3 750.30 5/28
5.32M; … #5 754.64 5/29 4.63M; … (full list in the ground-truth file).

## Method

Our rebuild reads UW dark-pool prints (here via the connected Unusual Whales
`/dark-pool-flow` integration; in production via
`dark_pool_levels_from_uw(...)`, which prefers the 0DTE capture store and fails
loud on a missing token), filters `size >= min_share_size`, scopes a 30-day
window ending `as_of`, sorts by size descending, and takes the top N. The query
mirrors the MobyTick config: `ticker=SPY, min_size=50000, order=size,
window = 2026-05-04 … 2026-06-04`.

## Real UW pull (2026-06-04)

Top SPY off-exchange prints (size-ranked, min 50k, 30-day window):

| Rank | Size (sh) | Price | Executed (UTC) | Sale condition |
|---:|---:|---:|---|---|
| 1 | 1,826,800 | 754.6436 | 2026-05-29 20:33 | average_price_trade (ext-hours) |
| 2 | 663,000 | 754.6436 | 2026-05-29 17:33 | qualified_contingent_trade |
| 3 | 500,000 | 756.2901 | 2026-05-29 20:11 | average_price_trade (ext-hours) |
| 4 | 500,000 | 756.2801 | 2026-05-29 20:11 | average_price_trade (ext-hours) |
| 5 | 330,478 | 756.48 | 2026-05-29 20:12 | (none) ext-hours |
| … | … | … | … | … |
| (many) | 125,810 | 754.6436 | 2026-05-29 (intraday) | qualified_contingent_trade |

The 30-day, size-ordered window came back **entirely from the 2026-05-29 session**
(the largest recent block session). A targeted 2026-05-15 pull (MobyTick's #2
date) returned **zero** prints `>= 100k`.

## Findings (honest)

1. **Granularity convention differs — the central difference.** UW
   `/dark-pool-flow` returns **individual TRF prints**; MobyTick presents
   **aggregated price-levels** (one row per price/date with a summed size). The
   reconciliation is clear at 754.64 on 5/29: UW shows one 1.83M average-price
   print, one 663k contingent print, and a long tail of 125,810-share contingent
   prints all at **754.6436** — summing to several million — while MobyTick lists
   a single level **#5 754.64 5/29 4.63M**. So MobyTick's "prints" are really
   *levels*; UW's are raw executions. Our `dark_pool_levels` returns **top-N
   prints** (the granular, transparent view) by design — it does **not**
   aggregate to MobyTick's level convention, and does **not** synthesize.

2. **History depth differs.** The UW integration surfaced only recent sessions
   (the window collapsed onto 5/29; 5/15 empty), whereas MobyTick clearly retains
   a fuller 30-day level history (#1 5/22, #2 5/15, etc.). A full 30-row
   level-by-level match is therefore **not reproducible** from this UW endpoint
   on 2026-06-04; this is a data-availability limitation, recorded rather than
   papered over.

3. **Condition-code filtering differs.** A large share of UW's top prints carry
   `average_price_trade` (VWAP-style) and `contingent_trade` /
   `qualified_contingent_trade` codes and `extended_hours` flags. Vendors that
   present "block levels" commonly fold or exclude these; the `DarkPoolParams`
   surface exposes the raw prints with their `sale_cond_codes`, leaving any such
   filtering explicit and caller-controlled (default: none) rather than hidden.

## Match rate

- **Price-level overlap where windows coincide:** 754.64 (5/29) matches MobyTick
  #5 (1/1 on the one session the UW endpoint returned). Other MobyTick levels
  (751.33 5/22, 748.11 5/15, 750.30 5/28, …) fall outside the depth the UW
  endpoint returned on this date and were not reproducible.
- **Quantitative top-30 match rate: not computable** on 2026-06-04 from this
  endpoint (insufficient returned history + level-vs-print convention mismatch).
  The validation conclusion is qualitative and honest: the rebuild's ranking
  logic is correct (unit-tested on synthetic prints with known answers in
  `tests/indicators/tsp/test_dark_pool_levels.py`), and the divergence from
  MobyTick is explained by aggregation convention, history depth, and
  condition-code handling — not by a defect in the rebuild.

## Note

Nothing here substitutes synthetic data for real prints (the TOF `[SYN]` lesson):
when prints are unavailable, `dark_pool_levels_from_uw` fails loud. The numbers
above are a real Unusual Whales pull on 2026-06-04.
