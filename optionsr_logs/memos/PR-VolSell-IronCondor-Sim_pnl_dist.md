# PR-VolSell-IronCondor-Sim — PnL distribution memo

Per-event PnL from the iron-condor sim run on **775** Strategy 005 primary-rule
triggers (window 2021-12-01 → 2026-05-26; training universe SPY/QQQ/IWM;
16Δ-wing / 30Δ-short, ~30 DTE, hold to expiry; 5 bps round-trip cost).

## Headline

- **744 events priced (96.0%)**, 31 skipped (4.0% — well under the 15%
  stop-and-flag threshold).
- **Win rate 55.9%** (count of events with `net_pnl > 0`). The handoff
  expected 70-85% for iron-condors on rich-VRP days; the observed
  55.9% is **markedly below expectation**, the first quantitative sign
  that the primary-rule's "rich-VRP" identification may not actually be
  isolating high-edge sell-vol days.
- **Mean PnL per event: -$7.90** (slightly negative); **median: +$146.73**
  (positive). High-win-rate / fat-loss-tail profile — classic short-vol
  distribution, but the negative mean confirms losers overwhelm winners.
- **Standard deviation: $521**; **range: -$2,085 → +$898**. The loss
  tail extends to ~2× the credit collected — consistent with both wings
  blowing through on a tail move.
- **Per-contract Sharpe (per-event): -1.75** post-cost (annualized,
  matches the LOCK-018 verdict line).

## Distribution stats

| Statistic | Value (USD per 1-contract event) |
|---|---:|
| count | 744 |
| mean | **-7.90** |
| std | 521.28 |
| min | -2,085.36 |
| 5% | -1,005.95 |
| 25% | -365.39 |
| 50% (median) | **+146.73** |
| 75% | +372.06 |
| 95% | +650.07 |
| max | +897.55 |

## Per-ticker breakdown

| Ticker | n | Mean | Median | Std | Min | Max |
|---|---:|---:|---:|---:|---:|---:|
| IWM | 321 | +10.01 | +177.83 | 311.20 | -810.20 | +398.80 |
| QQQ | 231 | -4.88 | +209.76 | 668.94 | -2,085.36 | +897.55 |
| SPY | 192 | -41.46 | +90.30 | 595.19 | -1,878.36 | +836.58 |

All three tickers show the same asymmetric profile (positive median,
near-zero or negative mean). SPY is the worst performer despite
nominally being the lowest-vol underlying — a sign that the
VRP-IC-Index regime selection may be most miscalibrated on
deep-liquidity benchmarks.

## Skip reasons

| reason | count |
|---|---:|
| missing_underlying_close | 31 |

All 31 skips are from missing Massive OHLCV at the **expiry date**
(typically late-month expiries past the 2026-05-26 end-of-window). No
skips from chain coverage gaps, crossed strikes, missing quotes, or
zero/negative credit — the chain coverage is clean.

## Histogram

![PnL distribution](PR-VolSell-IronCondor-Sim_pnl_hist.png)

Distribution is bimodal-shifted: a dense positive lobe centered near
the entry credit (full-credit-collection events when settlement stays
between the short legs), and a longer negative tail from breached-wing
events. The breakeven line (red) bisects the dense win cluster from
the loss-tail mass.

## Why this matters

The PR #89 verdict's DSR=1.0 / Sharpe=12.6 was a flat-path-injection
artifact: 30% of events forced to zero return inflated both metrics
past their LOCK-018 thresholds. With real iron-condor PnL replacing
the proxy, both metrics collapse to truthful values:

- DSR = 0.0063 (≪ 0.95 threshold)
- Post-cost Sharpe = -1.75 (well below the +1.0 threshold)

These are the **first real DSR/Sharpe numbers on disk** for Strategy
005 and they say the base strategy itself is unprofitable as
parameterized. AUC = 0.4917 says the L1 meta-labeler cannot find
discriminating signal within an unprofitable base.

The next-PR direction is documented in
`PR-VolSell-IronCondor-Sim_diff.md`.
