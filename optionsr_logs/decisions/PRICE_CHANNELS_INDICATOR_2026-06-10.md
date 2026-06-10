# Price Channels indicator — plainly-named layupSAT channel toolkit (2026-06-10)

**Date:** 2026-06-10
**Type:** INSTRUMENT BUILD — operator-authorized roster ADDITION (documented, not silent).
**Advances nothing, mutates no charter/registry, writes no LOCK, N unchanged.**
**Shipped by:** PR-IND-GAPS-040 (indicator prerequisites for the first-wave system sleeves).

## Why this is an authorized addition, not a silent one

- **LOCK-034 D9** explicitly charters this gap-closure work: *"a 21d/252d channel-%
  indicator (Layups)"*.
- The **2026-06-09 import audit** (Part 1, Gap 4) found that the layupSAT system's
  channel toolkit was never imported: *"The layup system runs on 21-day and 252-day
  price channels + channel-% (where price sits in the channel). `HolbLohb` carries a
  21-bar channel; nothing carries the 252-day channel or channel-%."*
- **LOCK-008 weekly intake budget:** 1 of 5 for ISO week 2026-W24. The LOCK-008
  immediate disqualifiers, checked honestly at sub-part granularity: no future-bar
  references (trailing windows only), no survivorship bias, pure pandas/numpy,
  computed from lake-available daily OHLCV. On the identity disqualifier: the
  **motivating sub-parts are novel** — `pct_21`/`pct_252` (channel-%) exist nowhere
  else in the registry, `mid_N` is the arithmetic channel midpoint (verified ≠
  `HolbLohb.channel_mid`, which is `EMA(close, 21)`), and no existing sub-part carries
  any 252-bar channel — but the **bound sub-parts `upper_21`/`lower_21` numerically
  coincide** with the legacy `reversal_signals__extreme_high_21`/`extreme_low_21`
  (exactly, incl. warm-up NaNs) and with the active `HolbLohb`
  `highest_21`/`lowest_21` from bar 21 onward (HolbLohb uses `min_periods=1`, so only
  warm-up differs). This duplication is disclosed rather than hidden: the registry
  already cards exact cross-namespace duplicates (`squeeze_ultra` EMA 8/13/21 ≡
  `ema_fib_stack` `ema_8/13/21`), and shipping the bounds alongside mid/channel-%
  keeps the channel toolkit self-contained and the legacy layer importable-by-nothing.
  The indicator-level intake verdict rests on the novel sub-parts, not the bounds.

## Honest classification (the TrendSpider Group-B discipline)

**NOT a TOS port — no source exists.** The layupSAT deck specifies the toolkit's rules
but no script was uploaded with it. `PriceChannels` is a **plainly-named equivalent
built from the deck's stated rules** (canonical spec from the operator deck), documented
as such everywhere it appears and never claimed as a clone. If the operator ever uploads
an actual layupSAT script, rebuild from source and re-verify against it.

## What was built

`src/optionsr/indicators/price_channels.py` — `PriceChannels` /
`PriceChannelsParams(windows=(21, 252))`, conforming to the repo `Indicator` ABC.
Per window `N` (parameterized; defaults are the deck's 21d and 252d):

| Sub-part | Definition |
|---|---|
| `upper_N` | rolling `N`-bar max of `high` |
| `lower_N` | rolling `N`-bar min of `low` |
| `mid_N` | `(upper_N + lower_N) / 2` |
| `pct_N` | channel-%: `100 · (close − lower_N) / (upper_N − lower_N)`, bounded 0–100; flat channel → 50.0 |

**9 sub-parts on defaults** (8 metadata + primary `values` = `pct_21`, the Layups
short-channel trigger surface). Warm-up bars (< `N` bars of history) are NaN.

This module lives at the indicators root as a plainly-named instrument. It is **NOT**
added to `optionsr.indicators.tos.ALL_INDICATORS` (13/225 unchanged) or
`optionsr.indicators.tsp.ALL_TSP_INDICATORS` (8/112 unchanged) — those rosters are RULE
and stay fixed; this record is the documented authorization for the separate module.

## Causality (the BLOCKING, permanent gate)

Trailing windows only; every sub-part passes the same truncation-invariance probe the
`tos`/`tsp` layers use, in `tests/indicators/test_price_channels.py` (25 tests: shape /
contract, exact hand-computed goldens, structural invariants, warm-up / degenerate
cases, input validation, truncation invariance with non-vacuity guard).

## Feature registry

8 cards seeded (`feature_registry/cards/price_channels__*.yaml`), one per metadata
sub-part: `trial_count: 0`, `production_strategies: []`, stationarity `non_stationary`
(price-level bounds/mid) and `bounded` (channel-%). `scripts/feature_card_lint.py`
green (100 cards).

## Constraints honoured

- No LOCK / charter / `models/registry.yaml` / `lock_manifest.txt` mutation (decision
  records are not manifest-pinned — the TRENDSPIDER_INDICATORS_2026-06-04 precedent).
- Quants allow-list paths only; instruments only — **no backtest / thesis / sleeve work**
  (feature production for any system is decided later, freshly pre-registered, under the
  four-metric ship rule).
- Unblocks: **Layups (H1)** — `docs/sleeves/catalog.md` status "needs channel-% indicator".
