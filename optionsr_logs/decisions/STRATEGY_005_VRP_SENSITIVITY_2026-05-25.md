# STRATEGY 005 — vrp_adj Threshold Sensitivity (2026-05-25)

**Status:** Diagnostic complete · Decision pending
**Panel window:** 2021-12-01 → 2026-05-25
**Training universe:** SPY, QQQ, IWM
**Triggers counted on:** live ORATS panel via `build_live_feature_panel()`

## Sensitivity matrix (trigger counts)

|              | 1.05 | 1.07 | 1.10 | 1.12 | 1.15 | days | mean vrp | p75 vrp |
|--------------|------|------|------|------|------|------|----------|---------|
| **IWM 2021** |    4 |    1 |    0 |    0 |    0 |   22 | 1.0146 | 1.0360 |
| **IWM 2022** |    5 |    1 |    0 |    0 |    0 |  251 | 1.0046 | 1.0221 |
| **IWM 2023** |    1 |    0 |    0 |    0 |    0 |  250 | 1.0053 | 1.0138 |
| **IWM 2024** |   25 |    8 |    2 |    0 |    0 |  252 | 1.0104 | 1.0290 |
| **IWM 2025** |   16 |    8 |    2 |    0 |    0 |  250 | 1.0058 | 1.0163 |
| **IWM 2026** |    2 |    0 |    0 |    0 |    0 |   98 | 1.0061 | 1.0221 |
| **QQQ 2021** |    0 |    0 |    0 |    0 |    0 |   22 | 0.9695 | 0.9956 |
| **QQQ 2022** |    9 |    1 |    0 |    0 |    0 |  251 | 1.0057 | 1.0227 |
| **QQQ 2023** |    0 |    0 |    0 |    0 |    0 |  250 | 0.9919 | 1.0075 |
| **QQQ 2024** |   12 |    2 |    0 |    0 |    0 |  252 | 0.9980 | 1.0185 |
| **QQQ 2025** |   15 |    7 |    3 |    0 |    0 |  250 | 0.9961 | 1.0150 |
| **QQQ 2026** |    1 |    0 |    0 |    0 |    0 |   98 | 1.0058 | 1.0159 |
| **SPY 2021** |    0 |    0 |    0 |    0 |    0 |   22 | 0.9667 | 0.9898 |
| **SPY 2022** |    6 |    0 |    0 |    0 |    0 |  251 | 0.9974 | 1.0159 |
| **SPY 2023** |    2 |    1 |    1 |    1 |    0 |  250 | 0.9891 | 1.0088 |
| **SPY 2024** |    7 |    2 |    0 |    0 |    0 |  252 | 0.9968 | 1.0219 |
| **SPY 2025** |   17 |   10 |    3 |    2 |    0 |  249 | 0.9950 | 1.0145 |
| **SPY 2026** |    1 |    0 |    0 |    0 |    0 |   98 | 0.9987 | 1.0202 |
| **TOTAL**    |  123 |   41 |   11 |    3 |    0 | 3368 | 0.9997 | 1.0169 |

## Verdict

**Hypothesis:** `H2_calibration`

At the 1.10 threshold, the strongest (ticker, year) cell saw only 3 firings across the entire panel; at the 1.05 threshold the max jumps to 25. The 1.10 threshold is empirically too tight for liquid index ETFs in any of the observed regimes. A follow-up LOCK-023 amendment should propose a calibrated threshold (candidate: 1.05, justified by the matrix below).

- Strongest single (ticker, year) cell at threshold 1.10: year 2025 with 3 firings.
- Strongest ticker (sum across all years) at threshold 1.10: IWM with 4 firings.

## Implications (no action taken in this PR)

- If `H1_regime`: card threshold stays at 1.10; expect dormant periods in low-VRP regimes; consider documenting expected duty cycle (% of days strategy is 'armed').
- If `H2_calibration`: candidate looser threshold = 1.05 (justified by the matrix above); follow-up PR amends the card via LOCK-023 amendment.
- If `H3_universe`: candidate expanded training universe = SPY/QQQ/IWM + sector ETFs (XLE, XLF, XLK); follow-up PR amends the charter universe field.

**This PR makes no code or charter changes.** It produces evidence; the operator decides the next move.

## Appendix: raw JSON

See `optionsr_logs/diagnostics/strategy_005_vrp_sensitivity_2026-05-25.json` for the full matrix + per-row trigger detail.
