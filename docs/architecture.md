# OptionsRR — Architecture (Phase-7 reality)

**Status:** ACTIVE, updated 2026-05-18 after PR #14 (S-FLOW + per-ticker writer) merged at `993c51c`.
**Scope:** end-to-end picture of the live signal-generation pipeline.

This document supersedes the older `optionsrr_architecture.png` / `.svg` shared
in earlier sessions (those diagrams still reference retired ThetaData /
Polygon / Massive data feeds — see "Retired data sources" below).

---

## High-level dataflow

```mermaid
flowchart LR
    subgraph DATA["Data providers"]
        ORATS["ORATS<br/>Advanced Live Intraday API<br/>(IV surface, contracts, Greeks)"]
        UW["Unusual Whales API<br/>(flow, dark pool, GEX, congress)"]
        IBKR["IBKR Market Data<br/>(live trading only - Phase 9+)"]
    end

    subgraph CLIENTS["Sleeve clients (src/optionsr/signals/&lt;sleeve&gt;/client.py)"]
        SIV["S_IV client<br/>ORATS"]
        SGEX["S_GEX client<br/>UW spot-exposures"]
        SFLOW["S_FLOW client<br/>UW flow-alerts + spot-exposures"]
        SNETP["S_NETP client<br/>UW net-prem-ticks"]
        SDP["S_DP client<br/>UW darkpool"]
        SSM["S_SM client<br/>UW congress trades"]
    end

    subgraph FEATURES["13 features (f1 - f13)"]
        F15["f1 - f5<br/>IV-surface features"]
        F67["f6 gex_sign<br/>f7 gex_distance"]
        F89["f8 alert_imbalance<br/>f9 kyles_lambda"]
        F1011["f10 net_prem_zscore<br/>f11 net_prem_slope"]
        F12["f12 dp_imbalance"]
        F13["f13 congress_leader_signal"]
    end

    subgraph WRITER["Per-ticker Parquet writer<br/>(src/optionsr/io/per_ticker_writer.py)"]
        LAYOUT["{root}/{sleeve}/{feature}/<br/>ticker={TICKER}/<br/>asof_date={YYYY-MM-DD}/<br/>part-{HHMMSS}.parquet<br/><br/>atomic .tmp + os.replace<br/>UTC, naive-datetime guard"]
    end

    subgraph PHASE8["Phase 8 (NOT YET BUILT)"]
        BACKFILL["Backfill harness"]
        LABELS["Label generator<br/>(fwd returns, IV-RV spread)"]
        WF["Walk-forward backtester<br/>(Lopez de Prado purged k-fold + embargo)"]
        SHIPGATE["Ship-rule CI gate<br/>(AUC >= 0.55, path-IC >= 0.04,<br/>DSR > 0.95, Sharpe > 1.0)"]
    end

    ORATS --> SIV
    UW --> SGEX
    UW --> SFLOW
    UW --> SNETP
    UW --> SDP
    UW --> SSM

    SIV --> F15
    SGEX --> F67
    SFLOW --> F89
    SNETP --> F1011
    SDP --> F12
    SSM --> F13

    F15 --> WRITER
    F67 --> WRITER
    F89 --> WRITER
    F1011 --> WRITER
    F12 --> WRITER
    F13 --> WRITER

    WRITER --> LAYOUT
    LAYOUT --> BACKFILL
    BACKFILL --> LABELS
    LABELS --> WF
    WF --> SHIPGATE
    SHIPGATE -.->|production_strategies| IBKR
```

---

## Sleeves and PR provenance

| Sleeve   | Features          | Provider | Endpoint(s)                                            | Merged PR | Spec                                         |
|----------|-------------------|----------|--------------------------------------------------------|-----------|----------------------------------------------|
| S_IV     | f1, f2, f3, f4, f5 | ORATS    | Advanced Live Intraday                                 | #9        | `src/optionsr/signals/S_IV/spec.yaml`        |
| S_GEX    | f6, f7            | UW       | `/api/stock/{ticker}/spot-exposures`                   | #12       | `src/optionsr/signals/S_GEX/spec.yaml`       |
| S_FLOW   | f8, f9            | UW       | `/api/option-trades/flow-alerts`, `/api/stock/{ticker}/spot-exposures` | #14 | `src/optionsr/signals/S_FLOW/spec.yaml` |
| S_NETP   | f10, f11          | UW       | `/api/stock/{ticker}/net-prem-ticks`                   | #10       | `src/optionsr/signals/S_NETP/spec.yaml`      |
| S_DP     | f12               | UW       | `/api/darkpool/{ticker}`                               | #11       | `src/optionsr/signals/S_DP/spec.yaml`        |
| S_SM     | f13               | UW       | `/api/congress/recent-trades`                          | #13       | `src/optionsr/signals/S_SM/spec.yaml`        |

All UW sleeve clients are thin wrappers around `UwClient` and ship an
`ENDPOINTS` allow-list to make any future hallucinated path a static-test
failure.

---

## CI gates (required checks on every PR to main)

The list of required checks is not maintained in this file. The in-repo record is
the machine-readable export
[`docs/architecture/rulesets/main-protection.json`](architecture/rulesets/main-protection.json),
whose invariants are pinned by `tests/scripts/test_ruleset_drift.py` and which
`scripts/ci/check_ruleset_drift.py` diffs against the live ruleset;
[`docs/architecture/promotion_flow.md`](architecture/promotion_flow.md) narrates
it. Do not maintain a competing count here — the table below is a reader's aid to
the six oldest gates, not a count of the current set.

| Check             | Purpose                                                                 | Workflow                                    |
|-------------------|-------------------------------------------------------------------------|---------------------------------------------|
| `lock_integrity`  | Every `LOCK-*.md` matches its sha256 in `lock_manifest.txt`             | `.github/workflows/lock_integrity.yml`      |
| `contract-compat` | Public function/class signatures match their YAML contract specs        | `.github/workflows/contract-compat.yml`     |
| `import_linter`   | Layered architecture: signals cannot import from io, etc.               | `.github/workflows/import_linter.yml`       |
| `registry_guard`  | `models/registry.yaml` only mutated by `scripts/promote.py` (LOCK-002)  | `.github/workflows/registry_guard.yml`      |
| `ship-rule`       | Promoted models must clear AUC / path-IC / DSR / Sharpe gates           | `.github/workflows/ship-rule.yml`           |
| `per_ticker_guard`| Per-ticker Parquet emissions conform to the locked layout               | `.github/workflows/per_ticker_guard.yml`    |

`universe_lock` (LOCK-009) was the 7th, added by the same PR that added this
document — it pins `config/universe.yaml` to a sha256 recorded in `LOCK-009.md`.
The set has grown since. `promotion_flow.md` carries the full enumeration, and
`tests/scripts/test_ruleset_drift.py` carries a per-check account of what the
required set does and does not actually gate.

---

## Retired data sources

The following providers were considered or partially scaffolded in earlier
iterations but are NOT used by any code on `main` as of 2026-05-18:

- **ThetaData** — retired in favor of ORATS for the IV surface.
- **Polygon.io / Massive.com** — same vendor; not used. ORATS covers the
  options-data axis and UW covers the flow / GEX / dark-pool axis.

If you see these in older diagrams (`optionsrr_architecture.png`,
`optionsrr_architecture.svg`), treat those diagrams as superseded.

---

## Per-ticker Parquet layout (locked contract)

```
{root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet
```

- All datetime columns are tz-aware UTC; a guard rejects naive datetimes at
  write time.
- Writes are atomic: data is first written to a `.tmp` sibling, then
  `os.replace`-d into place.
- Re-writes for the same `(ticker, asof_date, HHMMSS)` are idempotent
  overwrites.
- The `per_ticker_guard` CI check verifies this layout for every PR that
  touches the writer or any feature emission.

---

## What's NOT in this picture yet (Phase 8 backlog)

- Backfill harness reading from `s3://optionsrr-703-research-569016464204/historical/` (canonical bucket per LOCK-045 am-003; LOCK-012's `optionsrr-orats-569016464204` deleted 2026-07-04, itself migrated from `optionsr-research-raw-2026` on 2026-05-21).
- Label generator (forward returns, vol-of-vol, IV-RV spreads).
- Walk-forward backtester with purged k-fold + embargo (Lopez de Prado AFML).
- Ship-rule CI gate wired to actually fail PRs that don't clear the bar.

See `docs/design/phase8.md` (to be written before any Phase-8 code lands).
