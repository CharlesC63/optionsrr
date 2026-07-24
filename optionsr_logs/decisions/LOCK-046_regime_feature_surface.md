# LOCK-046 — EOD Regime Feature Surface: Contracts & Two-Role Reconciliation

**Status:** ACTIVE — ratified by the operator 2026-06-26 at `8eecc31` (PR-REGIME-001, #177); recorded ACTIVE in the master-plan §6.3 data-substrate ledger (the LOCK-046 row), and load-bearing in `src/optionsr/contracts.py` (`RegimeAxis`, `RegimeFeatures`, `RegimeCalendar`, `RegimeSnapshot`, each `@stable_contract(version="1.0.0", lock="LOCK-046")`). The DRAFT header was a ratification-ceremony omission; corrected 2026-07-23 under LOCK-050 D2 (Fable-5 audit G6 / R7). Manifest hash re-pinned in the same commit. No other byte of this record changed.
**Date:** 2026-06-26 (EDT)
**Author:** Computer (PR-REGIME-001 R2; fugu R2-clean verdict and operator Q1–Q5 ratifications baked)
**Supersedes / amends:** none (additive — preserves LOCK-003 `RegimeState`, LOCK-006 `regime_v0_1_0`, LOCK-015 `MarketState` v1.2.0 byte-for-byte)
**Companion artifacts:**
- `PR-REGIME-001_Lead_prompt.md` (execution spec; sha256 `282eff87…f0b1`)
- `PR-REGIME-001_fugu_opinion_v2.md` (R2-clean verdict, 2026-06-26 15:52 ET)
- `OptionsRR_BuildCampaign_RESCOPE_v2.md` (M1.3 milestone)
- `LOCK-045_research_lake_substrate_and_facade.md` (§6.2 facade for regime inputs)

**Authority:** Operator-write-only on `optionsr_logs/decisions/**` and `LOCK-*.md` (D40). This DRAFT was authored by Computer at operator request and is committed to the PR branch by the operator.

---

## §1. Purpose

LOCK-046 inscribes the **four new cross-group contracts** that define the EOD
Regime Feature Surface (Role 2), and ratifies the **two-role + one-snapshot
reconciliation** of the three regime-coded artifacts that previously coexisted
in the repository. It is the LOCK reference that authorises the `contracts.py`
change shipped by PR-REGIME-001 (required by `.github/workflows/contract-compat.yml`).

LOCK-046 is **additive**. It does not modify, deprecate, wrap, or re-version any
existing contract. The LOCK-006 HMM+LightGBM classifier remains the sole
authority for the discrete regime label.

---

## §2. Decision Provenance (operator Q1–Q5, from fugu R2 §G)

| # | Question | Ratified decision |
|---|----------|-------------------|
| Q1 | `state.json` composition | **Composite** — one artifact: classifier-label block + 4-axis feature block + calendar block. |
| Q2 | `skew` axis v1 source | **`^SKEW` index proxy with provenance** (`source="cboe_skew_index"`); upgrades to ORATS-strikes-derived skew at M1.5 with no contract change. |
| Q3 | Runtime artifact path | **`optionsr_logs/runtime/regime-state.json`** (gitignored; directory created by this PR). |
| Q4 | Axis-math layer | **`indicators/regime_axes.py`** (RESCOPE-v2 forward-compat #1; precedent `indicators/b3_ensemble.py`). |
| Q5 | Contract governance | **New locked `RegimeAxis`/`RegimeFeatures`/`RegimeCalendar`/`RegimeSnapshot`** in `contracts.py` with golden schema fixtures; `MarketState`/`RegimeState` untouched. |

Full reasoning → `PR-REGIME-001_fugu_opinion_v2.md`.

---

## §3. Two-Role Reconciliation (definitive)

| Role | Source | Output | Lock | Status |
|------|--------|--------|------|--------|
| **Role 1 — Classifier (preserved)** | `agents/regime.py` HMM+LightGBM `regime_v0_1_0` | `RegimeState` 5-label + distribution | LOCK-003, LOCK-006 | Untouched; sole authority for the M2.3 Risk veto label. |
| **Role 2 — EOD Regime Feature Surface (new)** | `indicators/regime_axes.py` (math) + `agents/regime_features.py` (orchestration + writer) | `RegimeFeatures` + `RegimeSnapshot`, serialized to `optionsr_logs/runtime/regime-state.json` | **LOCK-046** | Ships v1 in PR-REGIME-001. |
| **Card (rewrite-renamed)** | `feature_registry/cards/regime_state.yaml` → `regime_features.yaml` | n/a | n/a | Renamed to remove confusability with the locked `RegimeState`. |

Role 2 runs **parallel** to Role 1, never downstream of it. The optional
read-through of the classifier label into `RegimeSnapshot` is a one-read
convenience copy; authority is unchanged.

---

## §4. Contracts Authorized (version 1.0.0, lock="LOCK-046")

The following are added to `src/optionsr/contracts.py` `__all__` and decorated
`@stable_contract(version="1.0.0", lock="LOCK-046")`:

1. **`RegimeAxis`** — one axis reading: `value: float | None`, `available: bool`,
   `source: str` (provenance tag).
2. **`RegimeFeatures`** — the 4-axis surface: `trend`, `vol`, `skew`, `gamma`
   (each a `RegimeAxis`).
3. **`RegimeCalendar`** — deterministic EOD calendar fields: `as_of`,
   `next_opex`, `next_quarterly_opex`, `days_to_next_opex`, `is_opex_week`.
4. **`RegimeSnapshot`** — composite artifact: `as_of` (UTC), `features`,
   `calendar`, optional read-through `classifier_label` / `classifier_distribution`,
   `schema_version="1.0.0"`.

Golden JSON-schema fixtures committed at `tests/contracts/golden/{RegimeAxis,
RegimeFeatures,RegimeCalendar,RegimeSnapshot}.json`. Any future signature change
requires a new LOCK + version bump in the same PR (LOCK-003 rule, CI-enforced).

---

## §5. Preservation Guarantees (byte-frozen — bright lines)

LOCK-046 does **not** touch any of the following. Each remains exactly as on
`main@4a5cfd8`:

- `MarketState` (LOCK-015, v1.2.0) — no fields added, no defaults changed.
- `RegimeState` (LOCK-003, v1.0.0) — 5-label set and distribution unchanged.
- `agents/regime.py` (LOCK-006, `regime_v0_1_0`) — sole authority for the
  discrete label; not deprecated, merged, or wrapped.
- `data/market_state_producer.py` (parked) — not imported, modified, or extended.

---

## §6. Layer Placement & Forward-Compatibility (LOCK-007)

Import chain `agents → sleeves → signals → indicators → validation → data → lib`
is respected (no inversion):

- `indicators/regime_axes.py` → reads `data/massive_indices_lake`, returns `RegimeAxis`.
- `agents/regime_features.py` → orchestrates `indicators/regime_axes`,
  `data/regime_calendar`, `data/massive_indices_lake`; writes the snapshot.
- `data/regime_calendar.py` → pure calendar helpers (`lib/`-only deps).

Forward-compat (no contract change at any of these upgrades):
- **skew:** `^SKEW` proxy → ORATS-strikes-derived at M1.5 (`regime_axes.skew()` swaps).
- **gamma:** v1 stub (`available=False`) → lake-backed GEX post-M1.5 (`regime_axes.gamma()` swaps; flag flips True).
- **calendar:** `data/regime_calendar.py` subsumed by the M1.5 expiry-calendar service (implementation swap only).

---

## §7. Runtime Artifact

`optionsr_logs/runtime/regime-state.json` is the EOD `RegimeSnapshot`
serialization (Q1=composite). It is **gitignored** (runtime output, not source);
the directory is tracked via `.gitkeep`. L6 monitors freshness; M2/M3 consumers
read this single file.

---

## §8. Acceptance Criteria

LOCK-046 is **active** when ALL of the following hold:

1. Operator commits this file at `optionsr_logs/decisions/LOCK-046_regime_feature_surface.md`
   and appends its sha256 to `optionsr_logs/decisions/lock_manifest.txt`.
2. PR-REGIME-001 merges with `contract-compat`, `lock_integrity`, `pytest`,
   `import_linter`, and feature-card lint all green.
3. The 4 golden schema fixtures are committed and round-trip in `tests/contracts/`.
4. `MarketState` / `RegimeState` golden fixtures are unchanged (proven by the
   golden suite remaining green).

---

## §9. Authority & Write Scope

**Owner:** Operator (Charles Lyding)
**Write scope:** `optionsr_logs/decisions/LOCK-046_*.md` — operator-only.
**Edit policy:** Amendments via numbered amendment files
(`LOCK-046_amendment_NNN_*.md`), never in-place except typo fixes.
**Retraction policy:** A future LOCK-N (N > 46) MAY supersede; until then,
LOCK-046 is the authoritative contract doctrine for the EOD regime feature surface.

---

**END LOCK-046 DRAFT.**
