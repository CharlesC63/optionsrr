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
amended_at: "2026-07-30"
amended_by: >-
  LOCK-052 D1 + LOCK-052 amendment 001 (EDGE-13 retest re-keying; staged at
  optionsr_logs/decisions/_staging/LOCK-052_amendment_001_edge13_retest_rekey.md
  until ratified)
gaps:
- id: orats-summaries-2025-05-06
  dataset: summaries
  source: FABLE5_FULL_AUDIT_2026-06-09.md S3-V5; RESTRUCTURE_PLAN_2026-06-09.md
  gap_start: "2025-05-01"
  gap_end: "2025-06-30"
  overlap:
    oos: ["2025-05-01", "2025-06-30"]
retest_condition:
  datasets: [strikes, bars]
  universe: [SPY, QQQ, IWM, DIA]
  window: ["2024-07-01", "2025-06-30"]
  human: >-
    strikes+bars coverage positively recorded for 2024-07-01..2025-06-30 ->
    re-run the FULL campaign on completed data. The #156 grid FAIL (no BH
    survivor; best-sampled cell thr=50: 127 discovery / 93 OOS events) STANDS
    as reported — this entry changes its DISPOSITION only. Re-keyed 2026-07-30
    (LOCK-052 D1 + LOCK-052 amendment 001): the campaign's trigger consumes
    system:squeeze_ultra scores computed from Massive adjusted bars
    (sleeves/registry.py via sleeves/_bars.py), and its debit-vertical sim
    prices ORATS strikes chains (orats_lake.load_chain) with raw-bars
    settlement spots (massive_bars_lake.load_raw_bars) — it never read
    monies_forecast or summaries, and LOCK-052 D1 ruled those datasets
    substitute-only with no backfill path, so the original condition could
    never evaluate met. window_covered is fail-closed, so this condition arms
    only after a harvest/operator PR records strikes and bars gap entries in
    config/data_coverage.yaml (the strikes 2025-05-01..2025-06-30 ORATS-pause
    tail — the blind window that parked this edge — plus any measured mirror
    holes overlapping the window; the bars pre-2016-07-05 vendor floor does
    not overlap) and the open strikes entries close on the operator's SMV
    top-up re-mirror+transcode. It is NOT cemeteried as of this record; no
    lift entry is needed unless a burial row appears. The re-run resolves its
    universe by the spec's liquid_chain policy at run time.
superseded_retest_condition:
  superseded: >-
    2026-07-30 by LOCK-052 amendment 001 — kept verbatim for the record.
    LOCK-052 D1 ruled monies_forecast/summaries substitute-only (no backfill),
    so this condition could never evaluate met, and the campaign never
    consumed either dataset.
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
