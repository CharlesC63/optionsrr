# Retest queue — FAIL-PROVISIONAL (data coverage)

Edges whose gate FAIL was measured on windows overlapping KNOWN data gaps
(PR-DATA-TRUST-048; `DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md`). NOT
cemeteried; NOT re-proposable until each entry's retest condition is met
against `config/data_coverage.yaml` (harvest PRs close the gaps; the loop
re-arms queued edges automatically on the next cycle). The gate verdicts
recorded here STAND as measured — this queue changes their DISPOSITION only.
Append-only; entries are retired by the re-run campaign's own report.

## EDGE-01-ivfcst-revert-short — CAMP-8c8e3317c8814544 — queued 2026-06-12

```yaml
edge_id: EDGE-01-ivfcst-revert-short
sleeve_id: EDGE-01-ivfcst-revert-short
correlation_id: CAMP-8c8e3317c8814544
verdict: FAIL
stamped: FAIL-PROVISIONAL (data coverage)
queued_at: "2026-06-12"
queued_by: DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md
gaps:
- id: orats-iv-fcst-ratio-blind-tail
  dataset: monies_forecast
  source: PR-LOOP-HARDEN-039 coverage tripwire; FABLE5_FULL_AUDIT_2026-06-09.md S3-V5/S4-V12
  gap_start: "2025-05-01"
  gap_end: "2025-06-30"
  overlap:
    oos: ["2025-05-01", "2025-06-30"]
retest_condition:
  datasets: [monies_forecast, summaries]
  universe: [SPY, QQQ, IWM, DIA]
  window: ["2024-07-01", "2025-06-30"]
  human: >-
    forecast+summaries coverage >= 2025-06-30 -> re-run the FULL campaign
    (discovery 2023-01-01..2024-06-30, OOS 2024-07-01..2025-06-30) on
    completed data. Blind tail measured: 41 NYSE sessions (43 weekdays) of
    the declared OOS window; discovery window 0. Buried 2026-06-09; the
    burial is lifted via data/cemetery_lifts.yaml when this condition is met.
```

## EDGE-13-squeeze-ultra-system — CAMP-538f35fab7cb44d6 — queued 2026-06-12

```yaml
edge_id: EDGE-13-squeeze-ultra-system
sleeve_id: EDGE-13-squeeze-ultra-system
correlation_id: CAMP-538f35fab7cb44d6
verdict: FAIL
stamped: FAIL-PROVISIONAL (data coverage)
queued_at: "2026-06-12"
queued_by: DATA_SUFFICIENCY_DISPOSITION_2026-06-12.md
gaps:
- id: orats-summaries-2025-05-06
  dataset: summaries
  source: FABLE5_FULL_AUDIT_2026-06-09.md S3-V5; RESTRUCTURE_PLAN_2026-06-09.md
  gap_start: "2025-05-01"
  gap_end: "2025-06-30"
  overlap:
    oos: ["2025-05-01", "2025-06-30"]
retest_condition:
  datasets: [monies_forecast, summaries]
  universe: [SPY, QQQ, IWM, DIA]
  window: ["2024-07-01", "2025-06-30"]
  human: >-
    forecast+summaries coverage >= 2025-06-30 -> re-run the FULL campaign on
    completed data. The #156 grid FAIL (no BH survivor; best-sampled cell
    thr=50: 127 discovery / 93 OOS events) STANDS as reported — this entry
    changes its DISPOSITION only: its declared OOS window shares EDGE-01's
    blind tail (the ORATS lake is incomplete 2025-05-01..2025-06-30, 41 NYSE
    sessions / 43 weekdays), so any pre-harvest loop burial of this edge is
    superseded by this retest routing (it is NOT cemeteried as of this
    record; no lift entry is needed unless a burial row appears).
```

## GEN-ivstress-pcs-01 — CAMP-fbf485b4d7cb49db — queued 2026-07-29

```yaml
edge_id: GEN-ivstress-pcs-01
sleeve_id: GEN-ivstress-pcs-01
correlation_id: CAMP-fbf485b4d7cb49db
verdict: FAIL
stamped: FAIL-PROVISIONAL (data coverage)
queued_at: "2026-07-29"
queued_by: LOCK-052
gaps:
- id: orats-iv-surface-v2-underived
  dataset: iv_surface
  source: "LOCK-052 D1; optionsr_logs/research/KILL (2026-07-22)"
  gap_start: "2007-01-03"
  gap_end: "2026-06-24"
  overlap:
    discovery: ["2016-07-05", "2025-02-14"]
    oos: ["2025-04-21", "2026-04-20"]
retest_condition:
  datasets: [iv_surface]
  universe: [SPY, QQQ, IWM, AAPL, MSFT, NVDA, AMD, AMZN, META, GOOGL, TSLA, JPM, XOM, BAC, GS, CAT, BA, NFLX, AVGO, CRM]
  window: ["2016-07-05", "2026-04-20"]
  human: >-
    Buried 2026-07-17 on a gate FAIL measured five days after the iv_surface
    v1 derivation landed and before the SCHEMA-v2 feature columns existed —
    the operator ruled the July 2026 generated batch ran before the data was
    ready (LOCK-052 D2). When the v2 derivation closes the
    orats-iv-surface-v2-underived gap, re-run the FULL campaign (discovery
    2016-07-05..2025-02-14, OOS 2025-04-21..2026-04-20) on completed data.
    The burial lifts via data/cemetery_lifts.yaml when this condition is met;
    the recorded gate verdict STANDS as measured until the re-run reports.
```
