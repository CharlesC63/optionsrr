# B2 economics screen — gross expectancy vs friction (report-only)

REPORT-ONLY, ZERO-TRIAL-CHARGE. No pass/fail appears anywhere in this report; the distribution is the deliverable. This is NOT a Stage-A screen and shares no mechanism with the cemetery's trial-charging "IC-screen" rows (see the module docstring of `src/optionsr/research_screens/economics_screen.py`).

- run_id: `ECONSCR-20260731T064238Z`
- generated (UTC): 2026-07-31T07:52:53+00:00
- POPULATION: 12252 tickers priced of 12252 mirror-enumerated chain-bearing tickers (full mirror universe); 80 monthly entry dates; unconditional entries.
- structures: long_call, long_put, debit_vertical, put_debit_vertical, call_credit_vertical, put_credit_vertical, iron_condor (frozen sim defaults; this screen surveys the structures as wired, it does not tune them).

## Window provenance (resolve_windows(..., env={}), embedded verbatim)

```json
{
  "binding_datasets": [
    "iv_surface",
    "strikes",
    "bars"
  ],
  "coverage_end": "2026-06-24",
  "coverage_start": "2016-07-05",
  "discovery_window": [
    "2016-07-05",
    "2023-02-15"
  ],
  "horizon_days": 65,
  "oos_window": [
    "2023-04-22",
    "2026-04-20"
  ],
  "source": "derived"
}
```

The screen reads ONLY the discovery window: entries AND settlements fall on or before discovery_end; priced events whose expiry crossed it were dropped and counted (`expiry_crosses_discovery_end` below).

## Coverage

```json
{
  "registry_report": {
    "blind_trading_days": {
      "discovery": 0,
      "oos": 43
    },
    "covered": false,
    "gaps": [
      {
        "dataset": "strikes",
        "gap_end": "2025-06-30",
        "gap_start": "2025-05-01",
        "id": "orats-strikes-pause-tail-2025-05-06",
        "overlap": {
          "oos": [
            "2025-05-01",
            "2025-06-30"
          ]
        },
        "source": "LOCK-052 amendment 001 D2.1; FABLE5_FULL_AUDIT_2026-06-09.md S3-V5"
      }
    ],
    "status": "gapped"
  },
  "truncated_day_disclosure": {
    "discovery_weekday_population": 1727,
    "n_truncated_days_in_discovery": 16,
    "source": "config/truncated_strike_days.txt",
    "truncated_days_in_discovery": [
      "2021-11-18",
      "2021-11-19",
      "2021-12-17",
      "2022-01-20",
      "2022-02-10",
      "2022-04-14",
      "2022-04-28",
      "2022-05-13",
      "2022-05-19",
      "2022-07-14",
      "2022-08-06",
      "2022-09-23",
      "2022-10-05",
      "2022-10-10",
      "2022-10-14",
      "2022-11-17"
    ]
  }
}
```

## Effective cross-section per entry date

- tickers with a local strikes partition at the entry month: min=4164, median=4378, max=5960 (population: the 12252-ticker priced set across 80 entry months). The EFFECTIVE denominator per date is this cross-section, never the 12252-ticker headline.

## Gross P&L distribution per structure

Population: priced events of this run (per structure), USD per 1-contract event, GROSS of all friction. Format follows the PR-VolSell pnl_dist memo; that memo's numbers are void and are not comparable.

| Structure | n | mean | std | min | p5 | p25 | median | p75 | p95 | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| call_credit_vertical | 70332 | -53.61 | +416.13 | -14,240.00 | -455.00 | -45.00 | +17.00 | +50.00 | +170.00 | +5,270.00 |
| debit_vertical | 145073 | -55.86 | +295.87 | -7,900.00 | -425.00 | -120.00 | -40.00 | +16.00 | +245.00 | +11,309.00 |
| iron_condor | 15914 | -52.89 | +480.18 | -11,900.00 | -610.00 | -145.75 | +7.00 | +98.00 | +340.00 | +7,980.00 |
| long_call | 137442 | -23.79 | +638.88 | -25,674.00 | -490.00 | -140.00 | -55.00 | -10.00 | +499.00 | +36,254.00 |
| long_put | 137433 | -78.50 | +1,251.31 | -11,415.00 | -500.00 | -185.00 | -80.00 | -25.00 | +288.00 | +210,506.00 |
| put_credit_vertical | 77906 | -22.04 | +400.58 | -18,190.00 | -410.00 | -8.00 | +25.00 | +60.00 | +210.00 | +6,195.00 |
| put_debit_vertical | 125099 | -82.99 | +346.62 | -7,110.00 | -480.00 | -145.00 | -65.00 | -23.00 | +224.00 | +16,870.00 |

## Friction overlays per structure (means over priced events)

| Structure | n | gross mean | LOCK-005 cost | empirical half-spread | ORATS width lo | ORATS width hi |
|---|---:|---:|---:|---:|---:|---:|
| call_credit_vertical | 70332 | -53.61 | +11.54 | +33.57 | +37.60 | +50.36 |
| debit_vertical | 145073 | -55.86 | +11.48 | +64.96 | +72.75 | +97.44 |
| iron_condor | 15914 | -52.89 | +22.88 | +41.87 | +46.90 | +46.90 |
| long_call | 137442 | -23.79 | +5.83 | +36.45 | +54.67 | +54.67 |
| long_put | 137433 | -78.50 | +5.87 | +40.10 | +60.16 | +60.16 |
| put_credit_vertical | 77906 | -22.04 | +11.64 | +36.70 | +41.10 | +55.05 |
| put_debit_vertical | 125099 | -82.99 | +11.49 | +76.94 | +86.17 | +115.41 |

ORATS schedule: 75% of quoted width (1-leg), 56% (4-leg); 2-leg structures carry the [56%, 75%] bracket endpoints — no published 2-leg figure exists and none was invented (module docstring; the unsourced "53%" failed provenance verification and is not used).
The iron-condor LOCK-005 column inherits the condor sim's cost path, which carries a registered understatement defect (CLAUDE.md, priority-2 fix); read it against the two quote-derived overlays.
BASIS: the sims fill at CROSSED quotes (buy at ask / sell at bid), so gross already embeds the quoted-spread concession vs mid; the three overlays are PARALLEL bases for that friction — compare side by side, never stack (only gross - lock005_cost reproduces the sims' net_pnl).

## Skip reasons (population: all attempted (ticker, entry_date, structure) events)

| Structure | reason | count |
|---|---|---:|
| call_credit_vertical | expiry_crosses_discovery_end | 2920 |
| call_credit_vertical | missing_chain | 4825 |
| call_credit_vertical | missing_settlement_underlying | 1198 |
| call_credit_vertical | no_eligible_expiry | 217480 |
| call_credit_vertical | no_local_partition | 606529 |
| call_credit_vertical | no_strike_in_range | 5208 |
| call_credit_vertical | non_positive_credit | 71668 |
| debit_vertical | expiry_crosses_discovery_end | 616 |
| debit_vertical | missing_chain | 4825 |
| debit_vertical | missing_expiry_underlying | 2276 |
| debit_vertical | no_eligible_expiry | 220152 |
| debit_vertical | no_local_partition | 606529 |
| debit_vertical | no_short_above_long | 630 |
| debit_vertical | non_positive_debit | 59 |
| iron_condor | expiry_crosses_discovery_end | 350 |
| iron_condor | leg_liquidity | 116165 |
| iron_condor | missing_chain | 4825 |
| iron_condor | missing_underlying_close | 223 |
| iron_condor | no_eligible_expiry | 217480 |
| iron_condor | no_local_partition | 606529 |
| iron_condor | no_long_call_above_short | 4290 |
| iron_condor | no_long_put_below_short | 14379 |
| iron_condor | non_positive_credit | 5 |
| long_call | expiry_crosses_discovery_end | 10910 |
| long_call | missing_chain | 4825 |
| long_call | missing_settlement_underlying | 2959 |
| long_call | no_eligible_expiry | 217480 |
| long_call | no_local_partition | 606529 |
| long_call | non_positive_debit | 15 |
| long_put | expiry_crosses_discovery_end | 10912 |
| long_put | missing_chain | 4825 |
| long_put | missing_settlement_underlying | 2957 |
| long_put | no_eligible_expiry | 217480 |
| long_put | no_local_partition | 606529 |
| long_put | non_positive_debit | 24 |
| put_credit_vertical | expiry_crosses_discovery_end | 3385 |
| put_credit_vertical | missing_chain | 4825 |
| put_credit_vertical | missing_settlement_underlying | 1358 |
| put_credit_vertical | no_eligible_expiry | 217480 |
| put_credit_vertical | no_local_partition | 606529 |
| put_credit_vertical | no_strike_in_range | 14424 |
| put_credit_vertical | non_positive_credit | 54253 |
| put_debit_vertical | expiry_crosses_discovery_end | 9162 |
| put_debit_vertical | missing_chain | 4825 |
| put_debit_vertical | missing_settlement_underlying | 2618 |
| put_debit_vertical | no_eligible_expiry | 217480 |
| put_debit_vertical | no_local_partition | 606529 |
| put_debit_vertical | no_strike_in_range | 14424 |
| put_debit_vertical | non_positive_debit | 23 |

## Cell axes

`cells.parquet` carries structure x tier x dte_bucket aggregates on TWO tier axes: `config_tier` (CostModel.tier_for; NEARLY DEGENERATE — the ~12k undeclared names are uniformly mid_cap by the ratified default) and `width_quintile` (per-structure quintiles of summed relative quoted spread; descriptive bucketing of a report, not a threshold). dte buckets <=10/11-20/21-35/36-50/>50 are realized-DTE report buckets, likewise descriptive. Skip rows ride the same file with `row_kind="skip"` and `dte_bucket="unpriced"`.

- wall clock: 4215.4s; chain partition reads: 373631 (local mirror only; zero network).
