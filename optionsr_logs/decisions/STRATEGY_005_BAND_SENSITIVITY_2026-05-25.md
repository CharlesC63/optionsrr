# STRATEGY 005 — Joint-Band Sensitivity (2026-05-25)

**Status:** Diagnostic complete · Decision pending
**Depends on:** PR #85 (`6ce8d74`) — LOCK-023 amendment 003 (vrp_adj 1.10 → 1.05)
**Panel window:** 2021-12-01 → 2026-05-25
**Training universe:** SPY, QQQ, IWM
**Methodology:** PR #84 was single-knob (vrp_adj only); this PR is conjunction-aware (all 3 real bands under the full AND).

## Filter contribution attribution

(at current card band values: V=1.05, I in [0.30, 0.80], T in [0.95, 1.10])

| Tier                              | Count | % of panel |
|-----------------------------------|------:|-----------:|
| Pass all 3 bands (= live triggers) |     5 | 0.15% |
| Pass 2/3, fail vrp_adj only        |   937 | 27.82% |
| Pass 2/3, fail ivRank1y only       |     7 | 0.21% |
| Pass 2/3, fail ts_vrp_ratio only   |     8 | 0.24% |
| Pass ≤ 1/3                         |  2411 | 71.59% |
| **Total panel rows**               | ** 3368** | 100.00% |

Per-band kill counts (rows where THIS band's predicate is False, regardless of others):

| Band         | Kills | Kill rate |
|--------------|------:|----------:|
| vrp_adj      |  3245 | 96.35% |
| ivRank1y     |  1924 | 57.13% |
| ts_vrp_ratio |  1518 | 45.07% |

## A. OBAT marginal sweeps (hold other 4 bands at card)

### OBAT marginal — vrp_adj (V)

| value | triggers | Δ vs card | is_card |
|------:|---------:|----------:|:-------:|
| 1.000 |   450 |   +445 |   |
| 1.020 |   136 |   +131 |   |
| 1.050 |     5 |     +0 | ✓ |
| 1.070 |     0 |     -5 |   |
| 1.100 |     0 |     -5 |   |

### OBAT marginal — ivRank1y_lo (I_lo)

| value | triggers | Δ vs card | is_card |
|------:|---------:|----------:|:-------:|
| 0.200 |     5 |     +0 |   |
| 0.250 |     5 |     +0 |   |
| 0.300 |     5 |     +0 | ✓ |
| 0.350 |     5 |     +0 |   |

### OBAT marginal — ivRank1y_hi (I_hi)

| value | triggers | Δ vs card | is_card |
|------:|---------:|----------:|:-------:|
| 0.700 |     5 |     +0 |   |
| 0.750 |     5 |     +0 |   |
| 0.800 |     5 |     +0 | ✓ |
| 0.850 |     6 |     +1 |   |
| 0.900 |     6 |     +1 |   |

### OBAT marginal — ts_vrp_ratio_lo (T_lo)

| value | triggers | Δ vs card | is_card |
|------:|---------:|----------:|:-------:|
| 0.900 |     6 |     +1 |   |
| 0.930 |     5 |     +0 |   |
| 0.950 |     5 |     +0 | ✓ |
| 0.970 |     5 |     +0 |   |

### OBAT marginal — ts_vrp_ratio_hi (T_hi)

| value | triggers | Δ vs card | is_card |
|------:|---------:|----------:|:-------:|
| 1.050 |     1 |     -4 |   |
| 1.080 |     4 |     -1 |   |
| 1.100 |     5 |     +0 | ✓ |
| 1.120 |     5 |     +0 |   |
| 1.150 |     6 |     +1 |   |

## B. Pairwise heatmaps (hold 3rd band at card)

### Pairwise heatmap — vrp_adj × ivRank1y_lo (T held at card [0.95, 1.10])

| V \ I_lo             | 0.200 | 0.250 | 0.300 | 0.350 |
|----------------------|---:|---:|---:|---:|
| 1.000                |   524 |   481 |   450 |   424 |
| 1.020                |   152 |   144 |   136 |   129 |
| 1.050                |     5 |     5 |     5 |     5 |
| 1.070                |     0 |     0 |     0 |     0 |
| 1.100                |     0 |     0 |     0 |     0 |

### Pairwise heatmap — vrp_adj × ts_vrp_ratio_lo (I held at card [0.30, 0.80])

| V \ T_lo             | 0.900 | 0.930 | 0.950 | 0.970 |
|----------------------|---:|---:|---:|---:|
| 1.000                |   467 |   457 |   450 |   430 |
| 1.020                |   139 |   138 |   136 |   133 |
| 1.050                |     6 |     5 |     5 |     5 |
| 1.070                |     0 |     0 |     0 |     0 |
| 1.100                |     0 |     0 |     0 |     0 |

### Pairwise heatmap — ivRank1y_lo × ts_vrp_ratio_lo (V held at card 1.05)

| I_lo \ T_lo          | 0.900 | 0.930 | 0.950 | 0.970 |
|----------------------|---:|---:|---:|---:|
| 0.200                |     6 |     5 |     5 |     5 |
| 0.250                |     6 |     5 |     5 |     5 |
| 0.300                |     6 |     5 |     5 |     5 |
| 0.350                |     6 |     5 |     5 |     5 |

## Verdict

**Classification:** `B1_vrp_dominant`

At card bands, vrp_adj alone kills 937 otherwise-2-of-3-passing rows (vs ivRank 7, ts_vrp 8). The vrp_adj 1.05 cutoff remains the primary bottleneck even post-PR #85; further loosening (e.g., 1.02) is the next amendment candidate.

## Candidate band tuple (proposal for follow-up amendment)

| Band               | Card value | Candidate | Direction |
|--------------------|-----------:|----------:|:---------:|
| vrp_adj            | 1.050 | 1.000 | looser |
| ivRank1y_lo        | 0.300 | 0.200 | looser |
| ivRank1y_hi        | 0.800 | 0.900 | looser |
| ts_vrp_ratio_lo    | 0.950 | 0.900 | looser |
| ts_vrp_ratio_hi    | 1.100 | 1.150 | looser |
| **JOINT TOTAL**    | — | **775** triggers | (DSR floor: 30) |

Selection criteria:
- **Joint trigger count >= 30** (CPCV k=5 sample-size floor; ~6 positives/fold)
- **Each band's loosening is defensible** vs strategy memo's economic intent
- **Greedy round-robin** loosening (no single band carries the full burden)

## Implications (no action taken in this PR)

- **If `B1_vrp_dominant`:** Recalibrate vrp_adj further (within the empirical evidence base).
- **If `B2_ivRank_dominant`:** LOCK-023 amendment 004 for the ivRank1y band only.
- **If `B3_ts_vrp_dominant`:** LOCK-023 amendment 004 for the ts_vrp_ratio band only.
- **If `B4_joint_binding`:** LOCK-023 amendment 004 with small loosening across all 3 bands (multi-knob).
- **If `B5_no_safe_calibration`:** Expand training universe (e.g., add sector ETFs) OR pivot strategy.

**This PR makes no code or charter changes.** It produces evidence; the operator decides the next move.

## Appendix: raw JSON

See `optionsr_logs/diagnostics/strategy_005_band_sensitivity_2026-05-25.json` for the full sweep matrices + per-tier attribution.
