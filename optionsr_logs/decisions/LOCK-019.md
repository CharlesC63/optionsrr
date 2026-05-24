# LOCK-019 · TS-VRP Indicator

Date: 2026-05-24
Status: RATIFIED
Source: OptionsRR Strategy Research Memo v2.0, Part 5 §LOCK-013 (memo-internal numbering)
Methodology basis: Simon & Campasano (2014) — VIX Futures Basis term-structure construction; AFML Ch. 18 (volatility-derived features)
Branch: lock-019-ts-vrp-indicator

> Numbering note: memo §LOCK-013 lands at repo LOCK-019. Repo's existing
> LOCK-013 already covers the `fit_per_ticker_d.py` sole-writer rule
> (orthogonal topic — model-fitting hygiene vs term-structure indicator).
> Per the Board-approved renumber table
> (`optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2, D1):
> §LOCK-013 → repo LOCK-019; §LOCK-010 → LOCK-020 (S-SKEW);
> §LOCK-011 → LOCK-021 (S-FLOW-PERSIST); §LOCK-009 → LOCK-022 (DISP).
> Pattern continues from PR #68 (LOCK-016), #69 (LOCK-017), #70 (LOCK-018).

## §1 Scope

Ratify two term-structure VRP indicator outputs:

| Output | Definition | Source columns |
|---|---|---|
| `ts_vrp_ratio` | `atmIv30d / atmIv60d` | cores |
| `vrp_adj_zscore` | rolling z-score of `iv30d / orFcst20d` over `zscore_window` bars | summaries |

Both are reserved entries in `config/feature_slots.yml` (LOCK-017) under
the "memo §LOCK-013 (pending repo)" flag — now ratified by this LOCK.

## §2 Renumber note

See block at the top of this file.

## §3 Phase 1 schema gate — RESOLVED via repo grep (2026-05-24)

**Status:** RESOLVED. Previously INCONCLUSIVE at LOCK-019 ship (PR #71,
2026-05-24) because the agent shell lacked AWS credentials for a direct
S3 probe. Resolved in this PR by primary-source grep of the ingest
parser — the parser writes the parquet, so its source code IS the
schema-of-truth. Evidence artifact: `tests/data/orats_cores_schema.txt`.

### Q1 — `orFcst20d` ingest path?

**Verdict: Case C-spec. The field does not exist in this repo's ORATS
pipeline, and the memo's denominator is a typo. Spec correction applied.**

Evidence:
- Zero hits for `orFcst` across `src/`, `scripts/`, `config/` outside the
  pre-resolution `ts_vrp.py` itself.
- `src/optionsr/ingest/orats/schemas.py:_SUMMARIES` lists
  `iv_30d_smv, iv_60d_smv, iv_90d_smv, dlt25Iv30d, dlt75Iv30d` — no
  forecast fields of any tenor.
- `_parse_summaries` (`src/optionsr/ingest/orats/pullers.py:~385`) emits
  the same set.
- The only forecast-shaped endpoint, `/hist/monies/forecast` (parsed by
  `_parse_monies_forecast`), emits `iv_forecast` (wide → long melt) —
  different field, different shape, not a drop-in for `orFcst20d`.
- `/hist/hvs` emits the `orHv*` family (REALIZED HV, not forecast):
  `orHv5d, orHv10d, orHv20d, orHv30d, orHv60d, orHv90d` (percent units
  upstream, normalized to decimal as `hv_5d..hv_90d`).

**Memo §LOCK-013 spec correction (medium-risk, logged here):** the
memo's VRP-adjusted z-score denominator `orFcst20d` appears to be a
typo or misread. The canonical VRP construction in this repo
(`src/optionsr/signals/S_IV/f5c.py`, ratified under §12 row f5c with
Appendix E citation) pairs forward implied with REALIZED HV:
`iv30d - orHv30d` (Bollerslev / AFML §18). LOCK-019 adopts the ratio
form `iv_30d_smv / hv_30d` consistent with the memo's z-score intent.
Sign convention preserved (positive ratio = vol-seller's regime).

### Q2 — `atmIv60d` explicit vs `atmIvM1..M4` interpolation?

**Verdict: Case A under a different column name. Indicator contract updated.**

Evidence:
- `src/optionsr/ingest/orats/schemas.py:_CORES` lists
  `trade_date, ticker, atm_iv_30d, atm_iv_60d, atm_iv_90d, iv_pctile_1y,
  skew_30d` as the persisted columns. The 30/60/90 columns are explicit.
- Parser mapping (cores): raw `iv30d`/`iv60d`/`iv90d` (percent) →
  persisted `atm_iv_30d`/`atm_iv_60d`/`atm_iv_90d` (decimal,
  snake_case). The M1..M4 monthly-bucket path exists as a fallback
  inside the parser; either upstream representation lands at the same
  persisted name.

So `atmIv60d` (memo nomenclature) is in fact persisted under the name
`atm_iv_60d`. No interpolation work required at indicator-bind time;
the parser already normalized to constant-maturity 30/60/90.

### Resolution: indicator contract aligned to persisted snake_case

The indicator's `REQUIRED_COLUMNS` now binds against the real
persisted-parquet schema:

| Memo nomenclature (§LOCK-013) | Persisted column | Source schema |
|---|---|---|
| `atmIv30d` | `atm_iv_30d` | `_CORES` |
| `atmIv60d` | `atm_iv_60d` | `_CORES` |
| `iv30d`    | `iv_30d_smv` | `_SUMMARIES` |
| `orFcst20d` (does not exist) | `hv_30d` (spec correction; realized HV per f5c.py) | `_HVS` |

No adapter layer required at the strategy boundary. Math identical to
the LOCK-019 ship; only column-name contract changed. All 15 tests
renamed; 1 new drift test (`test_required_columns_match_persisted_schema`)
asserts every `REQUIRED_COLUMNS` entry is mentioned in
`tests/data/orats_cores_schema.txt`, catching future renames cheaply.

This LOCK file is re-pinned in `lock_manifest.txt` in place (sha256
updated, no new entry).

## §4 Indicator contract

- **Module:** `src/optionsr/indicators/ts_vrp.py`
- **Class:** `TSVRPIndicator(Indicator)` (extends the `_base.Indicator`
  ABC; same pattern as `ema_fib_stack`, `squeeze_ultra`, `b3_ensemble`).
- **Output:** `IndicatorResult(name="ts_vrp", values=<ts_vrp_ratio
  Series>, metadata={"ts_vrp_ratio": Series, "vrp_adj_zscore": Series},
  params={"zscore_window": int, "min_periods": int})`. Both ratios are
  exposed in `metadata` for parity with other multi-output indicators
  (e.g. `hi_lo_pro.py` which puts auxiliary series in `metadata`).
- **Required inputs (persisted snake_case, post-resolution):**
  `atm_iv_30d`, `atm_iv_60d` (cores), `iv_30d_smv` (summaries), `hv_30d`
  (hvs). Exposed as `TSVRPIndicator.REQUIRED_COLUMNS` (frozenset). Missing
  column → `KeyError` with the missing name in the message. See §3 for
  the memo-vs-persisted column-name mapping and the `orFcst20d` spec
  correction.
- **Divide-by-zero / non-positive denom:** masked to NaN via
  `.where(>0)`; never raises.
- **Z-score:** `(ratio - rolling.mean()) / rolling.std(ddof=0)` — ddof=0
  matches sklearn StandardScaler convention. Window default 60d,
  `min_periods` default 20.
- **Input mutation:** none — indicator does not write to the input
  DataFrame (verified by `test_input_dataframe_not_mutated`).

## §5 Strategy dependencies unblocked (code-ahead-of-data)

| Strategy | Rank | Capacity | Feature consumed |
|---|---|---|---|
| Strategy 005 (VRP-IC-Index) | #2 | $4.0M | `vrp_adj_zscore` (L2) |
| Strategy 012 (TS-VRP-Calendar) | #7 | $1.5M | `ts_vrp_ratio` (L2) |

**Combined: $5.5M.** Open questions Q1/Q2 RESOLVED in this PR (§3); both
strategies can bind directly against the persisted column names with no
adapter layer.

## §6 Citation

Simon & Campasano (2014), "The VIX Futures Basis: Evidence and Trading
Strategies," *Journal of Derivatives* — for term-structure VRP
construction and front/back IV ratio interpretation. AFML Ch. 18 covers
volatility-derived features more broadly; Ch. 7 (CPCV) governs the
downstream evaluation of indicators of this type.

## §7 Tests

`tests/indicators/test_ts_vrp.py` — 15 cases covering:

1. Smoke: returns `IndicatorResult` with both series in metadata.
2. `ts_vrp_ratio` hand-computed correctness.
3. `vrp_adj_zscore` hand-computed correctness (window=5, min_periods=3).
4. Zero in `atmIv60d` → NaN at that row.
5. Negative in `atmIv60d` → NaN at that row.
6. Zero in `orFcst20d` → NaN at that row.
7. NaN input propagates to output.
8. Missing required column raises `KeyError` with column name.
9. Empty DataFrame returns empty series, no exception.
10. `min_periods` unsatisfied → leading NaNs in z-score.
11. Custom `zscore_window` is respected (short vs long produce different
    series).
12. Output series names are `ts_vrp_ratio` and `vrp_adj_zscore` (matches
    `feature_slots.yml`).
13. Constant ratio over window → NaN or 0 z-score (std=0 path).
14. `name` attribute is `"ts_vrp"` (class + instance).
15. Input DataFrame is not mutated.

All 15 pass under `.venv/bin/python -m pytest tests/indicators/
test_ts_vrp.py` locally. Full `tests/indicators/` suite remains green.

## §8 Cross-LOCK references

- **LOCK-013** (repo) — `fit_per_ticker_d.py` sole-writer rule (different
  topic; only the numbering shares the slot semantics).
- **LOCK-017** — primary-model ≤5-feature cap; `vrp_adj_zscore` and
  `ts_vrp_ratio` count as one slot each in `feature_slots.yml`.
- **LOCK-016** — visual-only demotion ban; TS-VRP outputs are quantitative
  and pass the linter trivially.
- **LOCK-018** — promotion gate that Strategies 005 / 012 must clear once
  their pipelines run on these indicators.

## §9 Manifest

Appended to `optionsr_logs/decisions/lock_manifest.txt` with this file's
sha256.

## §10 Sign-off

- Auditor: Charles Lyding
- Tester:  Lead-Platform (`pytest tests/indicators/test_ts_vrp.py` — 15/15)
- Risk:    Charles Lyding (pending resolution of §3 Q1/Q2 before
  Strategy 005 / 012 wiring)

— end LOCK-019 —
