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

## §3 Schema-confirmation gate (Phase 1) — INCONCLUSIVE / DOWNSTREAM-DEFERRED

Phase 1 of the handoff (`PR-LOCK-019_Lead_prompt.md` §1.1–1.2) called for
a `pyarrow.parquet.read_schema` probe against SPY cores + summaries
parquets to classify the outcome as Case A (explicit columns), Case B
(M1..M4 interpolation), or Case C (STOP).

Outcome recorded in `tests/data/orats_cores_schema.txt`:
- **Summaries (local probe, SPY 2024-07):** present columns are
  `trade_date, ticker, iv_30d_smv, iv_60d_smv, iv_90d_smv, dlt25Iv30d,
  dlt75Iv30d` plus partition columns. The memo-named columns `iv30d` and
  `orFcst20d` are NOT in the local normalized cache. (The smv-suffixed
  columns are ORATS' constant-maturity smoothed-market-value series.)
- **Cores (S3):** unprobeable in this session — no AWS credentials in the
  agent shell, and no local `~/.optionsrr/cache/historical/SPY/cores/`
  directory.
- **Indirect evidence:** `src/optionsr/data/historical/orats_cores.py`
  documents `iv30d` and `iv90d` as explicit cores columns (decimal after
  /100), but does NOT mention `iv60d`. `src/optionsr/data/historical/
  vix_slope.py:103-104` lists `atmIvM1`/`atmIvM2` as candidate column
  names — i.e. ORATS upstream uses M1..M4 monthly buckets.

Therefore the LOCK-019 indicator ships against the **handoff-prescribed
contract column names** (`atmIv30d`, `atmIv60d`, `iv30d`, `orFcst20d`).
Resolving those names from upstream ORATS columns is delegated to the
**adapter layer** (Strategy 005 / 012 wiring). The adapter must:

1. Resolve `atmIv30d` and `atmIv60d` either from explicit cores columns
   (if ORATS exposes them) or via linear-time interpolation across
   `atmIvM1..M4` per Simon-Campasano (2014). The current best-evidence
   case (Case B) is the M1..M4 path.
2. Resolve `iv30d` from /hist/cores (already present per
   `orats_cores.py`).
3. Resolve `orFcst20d` from whichever ORATS endpoint exposes it — this is
   an open question (Q1 in the schema artifact) because no currently
   cached parquet contains the column.

Open questions to be resolved BEFORE Strategy 005 wires this indicator in:
- **Q1.** Is `orFcst20d` exposed by any ORATS endpoint we currently
  ingest? If not, a new ingest path is required.
- **Q2.** Is `atmIv60d` an explicit cores column, or must it be
  interpolated from atmIvM1..M4?

These do NOT block LOCK-019 ratification of the indicator code — they
block downstream wiring. They are surfaced in the PR body so reviewers
can decide whether to merge LOCK-019 as a "code-ahead-of-data"
ratification (common pattern with §LOCK-013-style memo-driven inputs).

## §4 Indicator contract

- **Module:** `src/optionsr/indicators/ts_vrp.py`
- **Class:** `TSVRPIndicator(Indicator)` (extends the `_base.Indicator`
  ABC; same pattern as `ema_fib_stack`, `squeeze_ultra`, `b3_ensemble`).
- **Output:** `IndicatorResult(name="ts_vrp", values=<ts_vrp_ratio
  Series>, metadata={"ts_vrp_ratio": Series, "vrp_adj_zscore": Series},
  params={"zscore_window": int, "min_periods": int})`. Both ratios are
  exposed in `metadata` for parity with other multi-output indicators
  (e.g. `hi_lo_pro.py` which puts auxiliary series in `metadata`).
- **Required inputs:** `atmIv30d`, `atmIv60d` (cores or interpolated),
  `iv30d`, `orFcst20d` (summaries). Missing column → `KeyError` with the
  missing name in the message.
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

**Combined: $5.5M.** Wiring is gated on the §3 open questions (Q1/Q2)
being resolved.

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
