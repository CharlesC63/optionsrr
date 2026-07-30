# LOCK-052 amendment 001 — EDGE-13 retest condition re-keyed to the datasets the campaign consumes

**Status:** RATIFIED (operator directive 2026-07-30, in-session "I agree with
your rec"; this file's move out of `_staging/`, its `lock_manifest.txt` pin,
the retest_queue.md section replacement, and the D2.1/D2.2 registry entries
all land in the same operator-directed commit per the LOCK-049 ceremony)
**Amends:** the EDGE-13 entry of `optionsr_logs/research/retest_queue.md`
(disposition machinery of LOCK-052 D1/D2 as applied to that entry), and the
retest queue's append-only discipline for exactly one section (D3 below).
LOCK-052 itself otherwise remains BINDING in full.
**Number provenance:** `lock_manifest.txt` carries no `LOCK-052_amendment_*`
entry at drafting; this is therefore amendment 001.
**Date staged:** 2026-07-30
**Why:** the EDGE-13 queue entry (queued 2026-06-12) keys its
`retest_condition` on `datasets: [monies_forecast, summaries]`. LOCK-052 D1
ruled those vendor datasets substitute-only with **no backfill path** (chartered
substitutes: iv_pctile_1y for ivrank, the underlying_features realized-vol
family for hvs, underlying_features.volume for dailies — SESSION-24 recon,
verified), so the registry gaps `orats-summaries-2025-05-06` and
`orats-iv-fcst-ratio-blind-tail` stay open forever and
`data_coverage.window_covered` can never evaluate the condition met. The entry
is orphaned: EDGE-13 is parked on a condition that is unmeetable by ruling —
and, worse, keyed to datasets its campaign never consumed.

## D1 — the re-keying

The EDGE-13 campaign's actual data substrates, verified in code:

- **Trigger:** `dataset="system:squeeze_ultra"`
  (`src/optionsr/agents/research/edge_backlog.py:309`) resolves through the
  system-score registry, whose scores are computed from the indicator layer on
  **Massive adjusted bars** (`src/optionsr/sleeves/registry.py:7`;
  `src/optionsr/sleeves/H3/squeeze_ultra/primary_model.py:35` loads via the
  lake-only `sleeves/_bars.py` seam). No ORATS summaries or monies_forecast
  read exists on this path.
- **Sim path:** `structure="debit_vertical"` (`edge_backlog.py:320`) prices
  **ORATS strikes chains** (`campaign_runner.py:1605-1610`,
  `orats_lake.load_chain`) with **raw-bars settlement spots**
  (`campaign_runner.py:1619-1627`, `massive_bars_lake.load_raw_bars`).
- **Coverage report:** the runner evaluates `windows_fully_covered` against the
  spec dataset name `system:squeeze_ultra` (`campaign_runner.py:501-516`) — a
  name the registry has never described, so the report resolves UNKNOWN →
  fail-safe covered. The substrates whose coverage actually governs the
  measurement are `strikes` and `bars`.

**D1.1** The EDGE-13 `retest_condition` is superseded: `datasets` becomes
`[strikes, bars]`; `universe` and `window` are retained unchanged
(`[SPY, QQQ, IWM, DIA]`, `["2024-07-01", "2025-06-30"]`). The replacement
section (Appendix) is the exact new content of the EDGE-13 entry.

## D2 — registration prerequisite (nothing re-arms by silence)

`window_covered` fails CLOSED on any dataset the registry has never described
(`src/optionsr/agents/research/data_coverage.py:293-296`); the registry today
describes only `summaries`, `monies_forecast`, `hvs`, `ivrank`, `iv_surface`.
Mirroring LOCK-052 D1.1 — registration is the prerequisite for re-arm — the
ratifying/harvest change set records in `config/data_coverage.yaml`:

- **D2.1** a `strikes` gap entry for the ORATS-subscription-pause tail
  `2025-05-01..2025-06-30` (the 41-session blind window that parked EDGE-13),
  plus any mirror holes measured overlapping `2024-07-01..2025-06-30`
  (per the coverage manifest at registration time), `status: open`, closing on
  the operator's SMV bulk top-up + re-mirror/transcode;
- **D2.2** a `bars` entry recording the Massive vendor floor
  (gap `2007-01-03..2016-07-04`, `status: open`) — truthful, and it does not
  overlap this window, so `bars` evaluates covered for it while the floor stays
  on the record (LOCK-051 §D5 vendor-floor doctrine).

Until D2.1/D2.2 land, the new condition simply stays parked — the fail-closed
default holds; no re-arm can occur early.

## D3 — in-place supersession authority (one section only)

`pending_retest_edge_ids` parks an edge when **any** of its entries' conditions
is unmet (`src/optionsr/agents/research/retest_queue.py:144-186` — the pending
set unions over every entry). An appended superseding entry therefore can never
re-arm EDGE-13 while the orphaned entry remains. The queue's append-only
discipline is amended for exactly this one section: the EDGE-13 section is
REPLACED in place with the Appendix block. No information is destroyed — the
heading, `verdict`, `stamped`, `queued_at`, `queued_by`, and the original
`gaps` block are retained byte-identical, and the superseded condition is
preserved verbatim inside the entry under `superseded_retest_condition:`.

## D4 — the verdict stands

The recorded gate verdict (`FAIL`, the #156 grid campaign
`CAMP-538f35fab7cb44d6`) and the stamp `FAIL-PROVISIONAL (data coverage)` are
retained unchanged; no verdict is overturned by opinion
(DATA_SUFFICIENCY_DISPOSITION rule 1; LOCK-052 D2.1 language). EDGE-13 is NOT
cemeteried as of this record; no lift entry is needed unless a burial row
appears. The re-run happens through the queue under the SAME edge_id on
completed data (LOCK-052 D3.4 discipline); it resolves its universe by the
spec's `liquid_chain` policy at run time — the condition's recorded universe
stays the 2026-06-12 one. Authority for the re-keying: **LOCK-052 D1 + this
amendment**.

## Appendix — replacement `optionsr_logs/research/retest_queue.md` section

The exact replacement text is staged alongside this note (delivered with it in
the same decision packet) and is applied verbatim in the ratifying commit.

## Ratification record

Drafted under the operator's 2026-07-29 full-authority grant (LOCK-052
ratification record). Binds nothing until the operator executes the Status-line
steps; the same operator-directed commit should carry (a) this file's move out
of `_staging/`, (b) the `lock_manifest.txt` pin, and (c) the retest_queue.md
section replacement. The D2 registry entries may land in the same commit or in
the subsequent harvest PR — the condition stays fail-closed-parked until they
do.
---

## Appendix — the replacement retest_queue.md section (verbatim, applied on ratification)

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