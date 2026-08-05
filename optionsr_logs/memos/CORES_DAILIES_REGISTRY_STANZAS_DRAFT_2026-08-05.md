# DRAFT — `cores` / `dailies` registry stanzas (OPERATOR APPLIES)

**Status: DRAFT ONLY. `config/data_coverage.yaml` is untouched by this memo's
PR — registry edits are operator acts (LOCK-048 fail-closed doctrine; the
registry's own header: "a runtime-tripwire-detected gap must be RECORDED here
before it can re-arm").**

Date: 2026-08-05. Author: audit-remediation batch (Fable 5 session).

## Why

`cores` and `dailies` are the two REGISTRY-INVISIBLE datasets (PROGRESS.md
addendum 22/23): they have never had a `datasets:` stanza or a `gaps:` entry,
so `window_covered` fails closed on them — correct behaviour, but with no
truthful record of what actually exists. Addendum 23 established: the S3 lake
has ZERO cores/dailies objects; the Desktop ORATS bulk archive is strikes-only;
cores/dailies come from separate ORATS API endpoints. What exists is a legacy
LOCAL mirror only.

## Evidence (read-only listings, re-verified 2026-08-05; nothing under the
iv_surface staging paths was touched)

- `data/cache/orats_lake/historical/SPY/cores/` — exactly
  `yyyy=2023/mm=01` → `yyyy=2024/mm=06`, 18 MonthPartitions
  (`SPY_cores_2023-01.parquet` … `SPY_cores_2024-06.parquet`).
- `data/cache/orats_lake/historical/SPY/dailies/` — same 18-month span.
- SPY is the ONLY ticker with a `cores/` directory
  (`ls -d historical/*/cores` → SPY only); same for `dailies`.
- All partition mtimes 2026-06-17 07:38 — a single June-17 mirror write
  (static; not fleet-written).
- Coverage endpoints below are MONTH-granular (partition names). Day-level
  tails would require parquet reads, which this batch does not perform —
  hence the first/last-day stamps are the month boundaries, flagged in the
  note.

## Paste-ready stanzas — `datasets:` block

Format mirrors the existing `bars` entry (`config/data_coverage.yaml:107-123`).
`data_coverage.py` consumes only `gaps:`; the `datasets:` block is additive
documentation, and `coverage_start`/`coverage_end` are read by P2.5
`resolve_windows` for BINDING datasets only (cores/dailies are not binding
window datasets, so these stamps bind nothing).

```yaml
  cores:
    # NOT IN THE S3 LAKE (PROGRESS.md addendum 23: zero cores objects in the
    # lake; the Desktop ORATS bulk archive is strikes-only — cores is a
    # separate ORATS API endpoint). What exists is a legacy LOCAL mirror only,
    # single ticker, written pre-LOCK-048 ingress doctrine.
    provenance: >-
      legacy local-mirror ORATS API pulls (data/cache/orats_lake/historical/
      SPY/cores/ MonthPartitions), single ticker (SPY), NOT in the S3 lake;
      pre-LOCK-048 ingress (vendor-API path retired by am-001)
    coverage_start: "2023-01-01"   # OPERATOR-CONFIRM (month-partition boundary)
    coverage_end: "2024-06-30"     # OPERATOR-CONFIRM (month-partition boundary)
    source: >-
      local-mirror listing 2026-08-05 (18 MonthPartitions yyyy=2023/mm=01 ->
      yyyy=2024/mm=06, SPY only, mtimes 2026-06-17); PROGRESS.md addendum 23
      (S3 lake has zero cores/dailies objects; bulk archive is strikes-only)
    note: >-
      MONTH-granular stamps (partition names, no parquet reads) — true first/
      last trade dates may sit inside the boundary months. SPY only; the broad
      universe has no cores at all. atm_iv_{30,60,90}d fold to iv_surface
      twins via column_aliases (iv_surface canonical, LOCK-048 am-001 A2 —
      cores frozen at its surviving footprint). Extends only via an
      operator-run ORATS bulk mirror (LOCK-048 am-001: no vendor API on any
      research path).

  dailies:
    # NOT IN THE S3 LAKE (same addendum-23 finding as cores; separate ORATS
    # endpoint). Legacy LOCAL mirror only, single ticker, pre-LOCK-048.
    provenance: >-
      legacy local-mirror ORATS API pulls (data/cache/orats_lake/historical/
      SPY/dailies/ MonthPartitions), single ticker (SPY), NOT in the S3 lake;
      pre-LOCK-048 ingress (vendor-API path retired by am-001)
    coverage_start: "2023-01-01"   # OPERATOR-CONFIRM (month-partition boundary)
    coverage_end: "2024-06-30"     # OPERATOR-CONFIRM (month-partition boundary)
    source: >-
      local-mirror listing 2026-08-05 (18 MonthPartitions yyyy=2023/mm=01 ->
      yyyy=2024/mm=06, SPY only, mtimes 2026-06-17); PROGRESS.md addendum 23
    note: >-
      MONTH-granular stamps (partition names, no parquet reads). SPY only.
      dailies.volume folds to underlying_features.volume via column_aliases
      (DF-3(b) am-004 A5 — the materialized Massive-volume twin is what the
      loop triggers on), so the alias-canonical surface is covered 2016-07-05+
      regardless of this stanza. Extends only via an operator-run ORATS bulk
      mirror.
```

## Paste-ready entries — `gaps:` block

Mirrors the `orats-hvs-stale-and-sparse` / `orats-ivrank-stale-and-sparse`
wildcard pattern (`config/data_coverage.yaml:386-414`) so `window_covered`
fail-closed semantics get a truthful record instead of a never-described
dataset. Gap windows span the full strikes-era record outside the local
mirror's 18 months.

```yaml
  # DRAFT (operator applies): the ORATS cores vendor dataset exists ONLY as a
  # legacy SPY local mirror 2023-01..2024-06 — absent from the S3 lake
  # entirely (PROGRESS.md addendum 23). Registered so the fail-closed
  # window_covered verdict rests on a recorded fact rather than registry
  # invisibility.
  - id: orats-cores-local-mirror-only
    dataset: cores
    tickers: "*"
    gap_start: "2007-01-03"        # OPERATOR-CONFIRM window
    gap_end: "2026-06-24"          # OPERATOR-CONFIRM window
    status: open
    source: "local-mirror listing 2026-08-05; PROGRESS.md addendum 23 (zero S3 cores objects)"
    note: >-
      cores is not in the S3 lake for ANY ticker; the only material is the
      legacy SPY local mirror 2023-01..2024-06 (month-granular). The
      atm_iv_* columns fold to iv_surface (covered) via column_aliases.
      Closes only on an operator ORATS bulk top-up that lands cores in the
      lake — or stays open permanently if cores remains retired at its
      surviving footprint (LOCK-048 am-001 A2).

  - id: orats-dailies-local-mirror-only
    dataset: dailies
    tickers: "*"
    gap_start: "2007-01-03"        # OPERATOR-CONFIRM window
    gap_end: "2026-06-24"          # OPERATOR-CONFIRM window
    status: open
    source: "local-mirror listing 2026-08-05; PROGRESS.md addendum 23 (zero S3 dailies objects)"
    note: >-
      dailies is not in the S3 lake for ANY ticker; the only material is the
      legacy SPY local mirror 2023-01..2024-06 (month-granular).
      dailies.volume folds to underlying_features.volume (covered 2016-07-05+)
      via column_aliases (DF-3(b)). Closes only on an operator ORATS bulk
      top-up.
```

## OPERATOR-CONFIRM items

1. The `coverage_start`/`coverage_end` stamps (month-partition boundaries;
   day-level truth needs a parquet read the operator may commission).
2. The gap windows (drafted to span the strikes-era record 2007-01-03 →
   2026-06-24, matching the hvs/ivrank wildcard pattern).
3. Whether cores/dailies should instead be registered as gaps-only (no
   `datasets:` stanza) since they are non-binding, alias-folded datasets —
   both variants are drafted above; apply either or both.
4. `last_updated` bump in the registry header on apply.
