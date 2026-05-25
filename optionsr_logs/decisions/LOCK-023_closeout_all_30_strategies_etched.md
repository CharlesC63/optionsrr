# LOCK-023 Closeout — All 30 strategies etched

**Date:** 2026-05-25
**Campaign:** Strategy Charter etching (PR-Charter-1 through 4)

## What

All 30 OptionsRR strategies are now etched under LOCK-023 in
`feature_registry/strategy_charter/` and hash-pinned in `lock_manifest.txt`.

## Roster (final)

### Bucket A — Four-Stack (4 strategies, Tier 1)
- 001 B3-CapRev-4Stack
- 002 SM-Congress-4Stack
- 003 OPEX-Pin-4Stack
- 004 DISP-ShortCorr-4Stack

### Bucket B Tier-1 — Triple-Stack (9 strategies, Tier 1)
- 005 VRP-IC-Index (Vol-Sell)
- 006 A-CallSpread-Fire
- 007 A2-PutSpread-Fire
- 008 B1-DipBuy-DP
- 009 0DTE-GexDir-FIRE
- 010 0DTE-PC-GexPos
- 011 I39-ORB-GEX
- 012 TS-VRP-Calendar
- 013 I78-GammPin-IFly

### Bucket B Tier-2 — Triple-Stack (2 strategies, Tier 2)
- 014 A-FlowPersist-5D
- 015 ERN-Calendar-Crush

### Bucket C — Double-Stack (9 strategies, Tier 2 or 3)
- 016 QB-OBExtreme-Fade
- 017 MR-SkewRevert (UW-blocked)
- 018 DP-Block-B1 (UW-blocked)
- 019 A195-Sweep-Dir
- 020 Post-Earnings-Drift
- 021 FOMC-PreDrift
- 022 Vanna-Squeeze (Tier 3, UW-blocked, research only)
- 023 Sector-Breadth-Div
- 024 Index-Rebalance (Tier 3, research only)

### Bucket D — Single-Layer Benchmarks (3 strategies, never-live)
- 025 Pure-L1
- 026 Pure-L2
- 027 Pure-L3

### Bucket E — Macro Overlays (3 strategies, path-IC exempt)
- 028 Tail-Hedge
- 029 VRP-Pause
- 030 Congress-Meta-Overlay

## Counts

| Bucket | Count | Confluence | LOCK-018 standard? |
|--------|-------|------------|--------------------|
| A | 4 | Four-stack | yes |
| B T1 | 9 | Triple-stack | yes |
| B T2 | 2 | Triple-stack | yes |
| C | 9 | Double-stack | yes |
| D | 3 | Single-layer | lightweight ablation gate (separate) |
| E | 3 | Overlay | path-IC exempt, sleeve-level only |
| **Total** | **30** | | |

## Next steps post-etch

The charter is now the canonical specification. Future work:
1. **PR: Vol-Sell AFML Run** — first real LOCK-018 verdict against Strategy 005.
2. Per-strategy build PRs (analogous to PR: Vol-Sell Extractors / AFML Run) for the remaining 29.
3. Build-pipeline migration — switch from `feature_cards/` to `feature_registry/strategy_charter/` as the data source.

## Amendment procedure (cumulative)

See LOCK-023 root document at
`optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md`.
