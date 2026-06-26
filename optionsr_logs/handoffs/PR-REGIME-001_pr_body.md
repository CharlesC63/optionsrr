# PR-REGIME-001 — M1.3 EOD Regime Feature Surface

Additive PR introducing the **EOD deterministic regime feature surface** (Role 2)
that the M2–M3 stack consumes — **without** touching the validated
`agents/regime.py` HMM+LightGBM classifier or the locked `MarketState` /
`RegimeState` contracts.

- **Base:** `main@4a5cfd8` (PR #176, M1.2 Massive indices sole-writer).
- **Milestone:** `OptionsRR_BuildCampaign_RESCOPE_v2.md` M1.3.
- **Design source:** `PR-REGIME-001_fugu_opinion_v2.md` — verdict **R2-clean (high
  confidence)**, reconciling three competing regime surfaces into **two roles +
  one snapshot**. Operator ratified Q1–Q5 of fugu §G.
- **LOCK:** `LOCK-046` (operator-inscribed on this branch) authorizes the four new
  `@stable_contract` types.

## Dependencies

- Requires LOCK-046 inscription commit `2e551d6` to be on `main` before merge
  (the `contract-compat` gate matches the `lock="LOCK-046"` token in the
  `contracts.py` diff against that newly-added `optionsr_logs/decisions/LOCK-046_*.md`).

---

## Two-role reconciliation (definitive)

| Role | Source | Output | Lock | Status |
|---|---|---|---|---|
| **Role 1 — Classifier (preserved)** | `agents/regime.py` HMM+LightGBM `regime_v0_1_0` | `RegimeState` 5-label + distribution | LOCK-003/006 | Untouched; sole authority for the M2.3 Risk veto label |
| **Role 2 — EOD Feature Surface (new)** | `indicators/regime_axes.py` + `agents/regime_features.py` | `RegimeFeatures` + `RegimeSnapshot` → `optionsr_logs/runtime/regime-state.json` | **LOCK-046** | Ships v1 here |
| **Card (rewrite-renamed)** | `feature_registry/cards/regime_state.yaml` → `regime_features.yaml` | n/a | n/a | Renamed to remove confusability with the locked `RegimeState` |

Role 2 runs **parallel** to Role 1, never downstream. The optional read-through of
the classifier label into `RegimeSnapshot` is a one-read convenience copy;
authority is unchanged.

---

## Operator-ratified decisions (fugu R2 §G)

| # | Question | Decision | Where realized |
|---|---|---|---|
| Q1 | `state.json` composition | **Composite** (classifier block + 4-axis block + calendar block in one file) | `RegimeSnapshot`; `write_snapshot` |
| Q2 | `skew` axis v1 source | **`^SKEW` proxy with provenance** (`source="cboe_skew_index"`) | `regime_axes.skew` |
| Q3 | Runtime artifact path | **`optionsr_logs/runtime/regime-state.json`** (gitignored; dir created here) | `write_snapshot`; `.gitignore`; `.gitkeep` |
| Q4 | Axis-math layer | **`indicators/regime_axes.py`** | new module |
| Q5 | Contract governance | **New locked `RegimeAxis`/`RegimeFeatures`/`RegimeCalendar`/`RegimeSnapshot`** + golden fixtures; `MarketState`/`RegimeState` untouched | `contracts.py`; `tests/contracts/golden/` |

---

## Contracts (`src/optionsr/contracts.py`)

Four new `@stable_contract(version="1.0.0", lock="LOCK-046")` models, inserted
after `RegimeState` (§6b) and added to `__all__`:

- **`RegimeAxis`** — `value: float | None`, `available: bool`, `source: str`.
- **`RegimeFeatures`** — `trend` / `vol` / `skew` / `gamma` (each a `RegimeAxis`).
- **`RegimeCalendar`** — `as_of`, `next_opex`, `next_quarterly_opex`,
  `days_to_next_opex`, `is_opex_week`.
- **`RegimeSnapshot`** — `as_of` (UTC), `features`, `calendar`, optional
  read-through `classifier_label` / `classifier_distribution`,
  `schema_version="1.0.0"`.

Golden JSON-schema fixtures committed at
`tests/contracts/golden/{RegimeAxis,RegimeFeatures,RegimeCalendar,RegimeSnapshot}.json`
and registered in the existing golden-suite machinery (`test_contracts.py`
`CONTRACTS` list + a new `_LOCK_046_CONTRACTS` attribute test). `MarketState`
(LOCK-015) and `RegimeState` (LOCK-003) golden fixtures are unchanged — proven by
the golden suite staying green.

`mypy --strict src/optionsr/contracts.py` → clean (the `contract-compat` gate).

---

## Layer split (LOCK-007 verified — import-linter: 7 kept, 0 broken)

```
indicators/regime_axes.py    <- pure axis math (trend, vol, skew_proxy, gamma-stub); no I/O
agents/regime_features.py    <- orchestration + atomic state.json writer
data/regime_calendar.py      <- pure deterministic opex calendar helpers
data/massive_indices_lake.py <- already in main (PR #176); reader only, no edits
contracts.py                 <- + 4 contracts in __all__; golden JSON
```

Import chain `agents → … → indicators → … → data → lib` respected; no inversion.

### Axis math (`indicators/regime_axes.py`) — pure, returns `RegimeAxis`
- **`trend`** — mean of ^SPX/^NDX/^RUT 20-day log-return z-scores; available when
  all three have ≥30 obs; `source="massive_indices/^SPX+^NDX+^RUT_consensus_z20"`.
- **`vol`** — `0.5·VIX + 0.5·realized_vol_20d` (vol points), minus `0.25·term_slope`
  when (^VIX9D, ^VIX3M) available; needs ^VIX and ^SPX ≥30 obs; term inputs degrade
  gracefully; `source="massive_indices/vix_complex_composite"`.
- **`skew`** — trailing 1-year percentile (in [0,1]) of the current ^SKEW level;
  needs ≥252 obs; `source="cboe_skew_index"` (Q2).
- **`gamma`** — v1 stub: `value=None, available=False, source="not_yet_available"`.

### Orchestration (`agents/regime_features.py`)
- `build_snapshot(as_of, *, loader=load_indices_raw, classifier=None, lookback_days=420)`
  — reads the index panel, slices per symbol, computes the four axes, stamps the
  calendar, optionally read-through-copies the classifier label/distribution, and
  returns a `RegimeSnapshot`.
- `write_snapshot(snapshot, *, runtime_dir=Path("optionsr_logs/runtime"))` — atomic
  temp-file + `os.replace` write of `model_dump_json(indent=2)`; creates
  `runtime_dir` (`parents=True, exist_ok=True`); returns the path.

**Verification-protocol note (four-probe, prompt §13).** The prompt §7 signatures
named two symbols that do **not** exist in the repo (confirmed absent by all four
probes): `MassiveIndicesLake` (the real reader is the function `load_indices_raw`)
and `RegimeAgent` (the real classifier entry points are `RegimeNode` /
module-level `predict()` in `agents/regime.py`). Both were therefore replaced with
dependency injection — `loader` defaults to `load_indices_raw`; `classifier` is an
optional zero-arg callable returning `RegimeState | None`. This keeps the surface
unit-testable with no S3/network and decouples it from the heavy `agents/regime.py`
import surface, while preserving the composite (Q1) capability.

### Calendar (`data/regime_calendar.py`)
Pure helpers: `next_monthly_opex` / `next_quarterly_opex` / `days_to_next_opex` /
`is_opex_week` / `build_calendar`. Monthly opex = 3rd Friday; quarterly = 3rd
Friday of Mar/Jun/Sep/Dec. "Next" = earliest 3rd Friday `f ≥ as_of`; `is_opex_week`
= `as_of` shares an ISO week with `next_opex`. The M1.5 expiry-calendar service will
subsume this with no contract change.

---

## Card rewrite-rename + field-mapping rationale

`git rm feature_registry/cards/regime_state.yaml`; `git add … regime_features.yaml`.

The prompt §9 card body was **illustrative**; the authoritative schema is
`scripts/feature_card_lint.py`'s `FeatureCard` (`extra="forbid"`). The §9 body
would have failed it (missing required `indicator`/`ticker_scope`/`stationarity`;
`lineage` given as a list where a `str` is required). Mapping applied to pass the
real schema (operator-confirmed):

| Field | Value | Rationale |
|---|---|---|
| `feature_id` | `regime_features` | matches filename stem (lint rule) |
| `indicator` | `regime_features` | required non-empty; mirrors the prior card's `indicator: regime_state` |
| `sub_part` | `vol_gamma_trend_skew` | from prompt §9 |
| `lineage` | single string of the Massive index symbols + ^SKEW v1 proxy note | schema requires `str`, not a list |
| `ticker_scope` | `["^SPX","^NDX","^RUT","^VIX","^VVIX","^SKEW"]` | required non-empty list of the consumed index symbols |
| `stationarity` | `non_stationary` | regime readings are non-stationary; mirrors the prior card |
| `timeframe` | `1d` | EOD (prompt §9) |
| `trial_count` | `0` | seed; `production_strategies: []` keeps the seed-time paranoia check satisfied |

`python scripts/feature_card_lint.py` → clean.

---

## Runtime artifact

`optionsr_logs/runtime/.gitkeep` tracks the directory; `.gitignore` adds
`optionsr_logs/runtime/regime-state.json` (a runtime output, regenerated each EOD).

---

## Tests

- `tests/indicators/test_regime_axes.py` — available/unavailable branches, term-
  structure adjustment, percentile bounds, gamma stub, `None`/empty-series safety.
- `tests/agents/test_regime_features.py` — end-to-end on a synthetic injected panel;
  classifier read-through on/off; degraded (empty) lake; atomic-write round-trip
  through `RegimeSnapshot.model_validate_json`; no temp files left behind.
- `tests/data/test_regime_calendar.py` — hand-checked opex table across 2023–2027
  (opex Friday, day-after, opex-week Monday, ISO-week boundary, month/year rollovers).
- `tests/contracts/` — golden round-trips for the four new contracts.

---

## Preserved (byte-frozen — bright lines)

- `MarketState` (LOCK-015, v1.2.0) — untouched.
- `RegimeState` (LOCK-003, v1.0.0) — untouched.
- `agents/regime.py` (LOCK-006, `regime_v0_1_0`) — untouched; sole label authority.
- `data/market_state_producer.py` (parked) — not imported, modified, or extended.
- No `Polygon` / `ThetaData` / `ib_async` imports.

Independent of PR-CLEAN-002 (does not import `market_state_producer.py`).

---

## Out of scope (deferred)

- Real ORATS-strikes-derived skew → M1.5; only `regime_axes.skew()` changes.
- Lake-backed GEX source → post-M1.5; only `regime_axes.gamma()` changes and
  `gamma.available` flips True.
- Wiring `RegimeSnapshot` into L1/L2/M2.3 → M2.x. This PR ships the producer only.

---

## CI / gate results (local)

- `ruff check` (new files) — clean.
- `mypy --strict src/optionsr/contracts.py` — clean; the four target modules carry
  no mypy errors (transitive pre-existing baseline only).
- `pytest tests/contracts/ tests/indicators/test_regime_axes.py
  tests/agents/test_regime_features.py tests/data/test_regime_calendar.py` — green.
- `python scripts/feature_card_lint.py` — clean.
- `.claude/hooks/ship-rule-check.sh` — clean.
- `lint-imports` — 7 contracts kept, 0 broken.
- `contract-compat` satisfied by the LOCK-046 file + manifest line committed on this
  branch and the `lock="LOCK-046"` token in the `contracts.py` diff.
