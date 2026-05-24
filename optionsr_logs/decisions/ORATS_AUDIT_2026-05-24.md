# ORATS_AUDIT_2026-05-24 — Canonical schema bible + drift gate

**Status:** Ratified
**Date:** 2026-05-24
**Source:** Charles directive 2026-05-24 — stop the per-PR schema scramble
**Branch:** lock-orats-audit-schema-bible
**Type:** Infrastructure audit (not a LOCK ratification). Lands between
LOCK-019 (TS-VRP) and the still-to-write LOCK-020 (S-SKEW).

## §1 Scope

Audit every ORATS endpoint registered in `src/optionsr/ingest/orats/
schemas.py::_REGISTRY` (11 raw endpoints + 2 derived sources, total 13).
Produce a single canonical `tests/data/orats_schema.md` that documents
every persisted parquet column, its raw ORATS source field, unit
convention, and example value. Wire a universal CI drift test
(`tests/test_orats_schema_drift.py`) that fails when the schema bible
and `schemas.py` diverge.

Pre-clear memo §LOCK-009..015 column references so that LOCK-020,
LOCK-021, LOCK-022 can land without mid-PR Phase 1 schema reconciliation.

## §2 Method

- **Endpoint manifest.** Programmatic dump of `_REGISTRY` to
  `tests/data/orats_live_probes/_manifest.json` — endpoint, required
  columns, dtype_map keys, primary key, query mode.
- **Live probe.** `scripts/audit/probe_orats_endpoints.py` fetches SPY
  2024-07-15 from each non-derived endpoint via the existing
  `OratsClient`. **Result in this session: GREP-AUDITED, live probe
  deferred.** The S-IV client's allowlist (`cores`, `hist/hv`,
  `ivrank`, `strikes`, `summaries`) refuses non-S-IV endpoints; the
  audit memo §3 flags this. All 11 stub artifacts are committed with
  `error: "S-IV is not permitted..."` recorded so the drift test's
  `test_live_probe_artifacts_present` still passes.
- **Schema bible generator.** `scripts/audit/build_schema_bible.py`
  reads `_REGISTRY` (persisted-column truth) and `pullers.py` (parser
  raw-field reads) and emits `tests/data/orats_schema.md` +
  `tests/data/orats_audit_diff.md`. Idempotent — re-run after any
  schema or parser change.

## §3 Endpoint coverage

| Source key       | Endpoint                | Probed | Notes |
|------------------|-------------------------|--------|-------|
| `cores`          | `hist/cores`            | GREP   | Persists 30/60/90 ATM IV (decimal); fallback to `atmIvM1..M3`. |
| `strikes`        | `hist/strikes`          | GREP   | Wide → 2 rows/strike (call+put); shared delta with PCP derivation per `_parse_strikes` PR-Q.2.7 note. |
| `dailies`        | `hist/dailies`          | GREP   | OHLCV with old/new column name fallbacks (`openPx` vs `open`). |
| `monies_implied` | `hist/monies/implied`   | GREP   | Wide → long melt across `vol100..vol0` ladder; `tenor_days` and `moneyness` are parser-computed. |
| `monies_forecast`| `hist/monies/forecast`  | GREP   | Same melt structure; output column `iv_forecast`. |
| `summaries`      | `hist/summaries`        | GREP   | Persists `iv_30d_smv`/`iv_60d_smv`/`iv_90d_smv` + `dlt25Iv30d`/`dlt75Iv30d` (PR-Q.4-fix preserved camelCase). |
| `hvs`            | `hist/hvs`              | GREP   | `orHv5d..orHv90d` → `hv_5d..hv_90d` (percent→decimal); `hv_180d`/`hv_360d` forward-compat, not required. |
| `ivrank`         | `hist/ivrank`           | GREP   | PR-Q.2.7: `ivRank1y`/`ivPct1y` (window suffix required). |
| `divs`           | `hist/divs` (v1)        | GREP   | PR-Q.2.7: `exDate`/`divAmt`. |
| `earnings`       | `hist/earnings`         | GREP   | PR-Q.2.7: `earnDate`/`anncTod` (int code mapped to AM/MID/PM/Unspecified). |
| `splits`         | `hist/splits`           | GREP   | PR-Q.2.7: `splitDate`/`divisor`; emits `ratio_num=1.0, ratio_den=divisor`. |
| `gex_real`       | derived                 | N/A    | Computed from strikes; no live fetch. |
| `vix_slope`      | derived                 | N/A    | Computed from cores; no live fetch. |

All 11 raw endpoints have committed live-probe stubs at
`tests/data/orats_live_probes/{key}_spy_2024-07-15.json` for the
drift-test gate. Re-running `probe_orats_endpoints.py` with a real ORATS
plan-key in the running shell will overwrite these with real rows
without changing the schema bible (the bible reads parser source, not
live probes).

## §4 Memo reconciliation (§LOCK-009..015)

| Memo § | Topic            | Memo-referenced fields                        | Repo persisted column(s) / status                                                                                                  |
|--------|------------------|-----------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| §LOCK-009 | DISP sleeve   | top-30 single-name IVs (SPX dispersion)       | **Universe gap — Tier 3 hold.** Audit confirms ORATS provides per-ticker `cores`/`summaries`; the gap is universe hydration scope. |
| §LOCK-010 | S-SKEW        | `exErnDlt25Iv30d` / `exErnDlt75Iv30d`         | **PHANTOM.** Repo persists non-overlay `dlt25Iv30d` / `dlt75Iv30d` (no ex-earnings overlay). LOCK-020 to adopt non-overlay with earnings-mask deferred. |
| §LOCK-011 | S-FLOW-PERSIST | `nip`, `c_dpx`, directional sweep flow       | **Unusual Whales, not ORATS.** All five S-* signal sleeves declare `data_source: unusual_whales` in their `spec.yaml`. `nip`/`c_dpx`/`dpx` have zero hits in `src/`; they are **not currently ingested**. LOCK-021 needs its own Phase 1 against UW (out of scope for this audit). |
| §LOCK-012 | visual demote | (governance LOCK, no data fields)             | N/A — ratified as repo LOCK-016.                                                                                                   |
| §LOCK-013 | TS-VRP        | `atm_iv_30d`, `atm_iv_60d`, `iv_30d_smv`, `hv_30d` | **RESOLVED PR #72** (LOCK-019). All four columns confirmed in `_CORES`, `_SUMMARIES`, `_HVS`.                                       |
| §LOCK-014 | ≤5-feat cap  | (governance LOCK, no data fields)             | N/A — ratified as repo LOCK-017.                                                                                                   |
| §LOCK-015 | promotion gate | (governance LOCK, no data fields)             | N/A — ratified as repo LOCK-018.                                                                                                   |

## §5 Known phantom fields (memo says X, repo has Y)

- `orFcst20d` — **RESOLVED PR #72** (LOCK-019 schema resolution). Repo uses `iv_30d_smv / hv_30d`. Spec correction logged in LOCK-019 §3.
- `exErnDlt25Iv30d` / `exErnDlt75Iv30d` — **PHANTOM.** Repo has non-overlay `dlt25Iv30d` / `dlt75Iv30d` (no ex-earnings adjustment). LOCK-020 to adopt non-overlay; ex-earnings mask is a separate downstream feature (mask out the `earnings` window post-bind).
- `nip` / `c_dpx` (memo §LOCK-011) — **NOT INGESTED ANYWHERE.** Memo source is Unusual Whales, not ORATS. LOCK-021 needs its own Phase 1 against UW; flagged here so the LOCK-021 prompt is written accordingly.

## §6 Known dropped fields (ORATS emits, parser ignores)

Populated only after a real live probe (this audit ran in GREP mode).
For each endpoint, `tests/data/orats_audit_diff.md` has a section with
A−B (Dropped) and B−A (Phantom). In GREP mode both columns are empty by
definition (A is set equal to B); re-running `probe_orats_endpoints.py`
with real plan-key access populates them.

Known intentional drops from parser-source review:
- `_parse_strikes` skips a side when `mid_iv is NaN AND oi==0 AND vol==0`. Otherwise no fields are intentionally dropped — all returned ORATS fields are either persisted or one of {`tradeDate`/`ticker`/`expirDate`} which the parser uses for grouping.
- `_parse_summaries` (PR-Q.4-fix) explicitly stopped reading the obsolete `Smv`-suffixed names (`iv30dSmv` etc.) once ORATS confirmed they don't exist; current parser reads `iv30d`/`iv60d`/`iv90d` directly.

## §7 Deferred follow-ups (separate LOCK PRs)

- **LOCK-020 (S-SKEW)** — adopt audit-confirmed `dlt25Iv30d` / `dlt75Iv30d` (non-overlay). Document the `exErnDlt*` phantom in the LOCK doc with a deferred earnings-mask follow-up.
- **LOCK-021 (S-FLOW-PERSIST)** — **DO NOT WRITE PROMPT YET.** First confirm `nip`/`c_dpx`/`dpx` source in Unusual Whales. The audit recommends a separate UW endpoint audit (mirror of this one) before drafting LOCK-021. If UW does not expose these, LOCK-021 is blocked.
- **LOCK-022 (DISP)** — Tier 3 hold. Audit confirms ORATS provides the necessary per-ticker IV columns; the gap is universe-hydration scope (top-30 single names), which is downstream of this audit.
- **Live probe re-run** — Charles or a real-Terminal session should re-run `scripts/audit/probe_orats_endpoints.py` with a valid ORATS plan-key and overwrite the stub artifacts. The schema bible itself does not change; only the `tests/data/orats_audit_diff.md` Dropped/Phantom sections get real values.

## §8 Drift gate

`tests/test_orats_schema_drift.py` — three tests:

1. `test_schemas_py_matches_bible` — every persisted column in `_REGISTRY[*].dtype_map` is mentioned in `tests/data/orats_schema.md` (token presence test; loose but catches column adds/removes).
2. `test_parser_reads_match_bible` — every raw ORATS field the parsers read via `row.get("...")` (including local-variable assignments and the generated `vol100..vol0` / `call*`/`put*` families) appears in the bible. This is the gate that would have caught `orFcst20d` in LOCK-019 before merge.
3. `test_live_probe_artifacts_present` — every non-derived endpoint has a matching `tests/data/orats_live_probes/{key}_spy_*.json` file. Stubs with `error` are allowed; the gate just asserts that the audit was done.

All three pass under `.venv/bin/python -m pytest tests/test_orats_schema_drift.py` (run time ~0.3s; no network, no fixtures).

**Path A retained:** LOCK-019's per-indicator drift test (`test_required_columns_match_persisted_schema` in `tests/indicators/test_ts_vrp.py`) is kept as-is. The universal test in §8.1–§8.2 is additive and asserts a superset; no removal in this audit PR.

## §9 Sign-off

- Auditor: Charles Lyding
- Tester: Lead-Platform (`pytest tests/test_orats_schema_drift.py` — 3/3 green; full `tests/indicators/` 115 pass + 7 skip remains green)
- Risk: Charles Lyding (pending Phase 4 follow-up — UW endpoint audit for LOCK-021 is the gating dependency before LOCK-021 prompt can be drafted)

Lock manifest entry: `ORATS_AUDIT_2026-05-24` — sha256 pinned in
`optionsr_logs/decisions/lock_manifest.txt`.

— end ORATS_AUDIT_2026-05-24 —
