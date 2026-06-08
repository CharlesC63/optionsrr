# PR-Charter-Pipeline-Migration — Lead-Platform handoff

**Branch:** `feat/charter-pipeline-migration`
**Depends on:** PR #81 (Charter campaign closeout) merged on `main` — all 30 strategies etched in `feature_registry/strategy_charter/`
**Campaign:** Charter Etching follow-up (closeout task #3 from `LOCK-023_closeout_all_30_strategies_etched.md`)
**Output:** Build pipeline reads strategy specs from the canonical charter (`feature_registry/strategy_charter/`) instead of the operational copies (`feature_registry/feature_cards/`)

---

## Objective

The Charter Etching campaign established `feature_registry/strategy_charter/` as the **canonical source of truth** for all 30 strategy specs under LOCK-023. However, the build pipeline (training, backtesting, gate runners) still reads from `feature_registry/feature_cards/` — the **operational copy layer**. Per the Strategy 005 card↔charter reconciliation amendment, the only known numeric divergence is `capacity_usd` (card 4M, charter 5M), but the **schema differs significantly**: cards carry `path_ic_config` + memo §4 patch trails; charters carry `bucket/tier/data_signature/entry_filters`.

This PR migrates the build pipeline to read from the charter as primary, while keeping the cards readable for path-IC config and patch-history audit trails. The charter becomes the **specification of record**; the card becomes a **runtime configuration overlay**.

This is a **pipeline-only PR** — no AFML gate runs, no new verdicts, no card edits. Pure refactor + new loader + new validator + comprehensive tests.

---

## Deliverables

### 1. Charter-aware spec loader

`src/optionsr/strategies/spec_loader.py`

```python
@dataclass(frozen=True)
class StrategySpec:
    """Unified runtime view: charter (canonical) + card (operational overlay)."""
    # From charter (canonical):
    strategy_id: str
    name: str
    version: str
    bucket: str
    tier: int
    sleeve: str
    universe: tuple[str, ...]
    status: Literal["paper", "current_paper", "current_live"]
    maximum_promotion: Literal["paper", "current_paper", "current_live"]
    benchmark_only: bool
    path_ic_exempt: bool
    data_signature: dict
    entry_filters: dict
    primary_features: tuple[str, ...]
    meta_label_features: tuple[str, ...]
    position_sizing: dict
    regime_overrides: dict

    # From card (operational overlay, optional):
    path_ic_config: dict | None
    lock_dependencies: tuple[str, ...] | None
    patch_history: tuple[dict, ...] | None  # memo §4 patches


def load_strategy_spec(
    strategy_id: str,
    *,
    charter_dir: Path = Path("feature_registry/strategy_charter"),
    cards_dir: Path | None = Path("feature_registry/feature_cards"),
    verify_hash: bool = True,
) -> StrategySpec:
    """
    Loads the canonical charter YAML for `strategy_id`. If `cards_dir` is
    provided AND a matching card exists, overlays the operational fields
    (path_ic_config, lock_dependencies, patch_history).

    If `verify_hash=True`, calls `verify_charter_hash()` (from
    `src/optionsr/strategies/validator.py`, shipped in PR #78) to confirm
    the charter file's SHA-256 matches lock_manifest.txt. Raises
    `CharterDriftError` on mismatch.

    Numeric divergence resolution: charter values WIN. If card has a
    different `capacity_usd` (e.g., Strategy 005: card 4M vs charter 5M),
    emit a warning logging the divergence; use the charter value.
    """


def load_all_strategy_specs(...) -> dict[str, StrategySpec]:
    """Loads all 30 specs at once. Validates each charter hash."""
```

### 2. Refactor existing call sites

`grep -rn "feature_cards/strategy_" src/ scripts/ tests/` to find every reader. Migrate each to `load_strategy_spec(strategy_id)` instead of directly loading the card YAML.

**Known call sites** (verify; there may be more):
- `src/optionsr/strategies/strategy_005_vrp_ic_index/feature_panel.py` (post-PR-3 wiring)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/meta_labeler.py` (reads `meta_label_features`)
- `src/optionsr/strategies/strategy_005_vrp_ic_index/training_matrix.py` (reads primary features)
- `scripts/strategy_005/run_lock_018_gate.py`
- Any sleeve config readers under `src/optionsr/sleeves/`

**Migration rule:** replace `yaml.safe_load(open("feature_cards/strategy_NNN_*.yaml"))` with `load_strategy_spec("strategy_NNN_*")`. Field access changes from `card["primary_features"]` to `spec.primary_features`.

### 3. Backward-compat shim

`src/optionsr/strategies/_card_compat.py`

```python
def card_dict(strategy_id: str) -> dict:
    """
    Returns a dict view that satisfies legacy code expecting the raw
    card YAML structure. Internally calls load_strategy_spec() and
    builds a dict with charter fields. Emits a DeprecationWarning.
    """
```

Wire this only for call sites that need it; prefer direct `load_strategy_spec` refactor.

### 4. Tests

`tests/strategies/test_spec_loader.py` (12 tests):
- Load Strategy 001 (Bucket A). Confirm all charter fields populate from charter.
- Load Strategy 005 (Bucket B T1). Confirm card overlay adds `path_ic_config` + `patch_history`.
- Load Strategy 022 (Bucket C, Tier 3). Confirm `maximum_promotion` reflects charter.
- Load Strategy 025 (Bucket D, benchmark_only). Confirm `benchmark_only=True`.
- Load Strategy 030 (Bucket E, path_ic_exempt). Confirm `path_ic_exempt=True`.
- `load_strategy_spec("strategy_005_*")` with `verify_hash=True`: passes on `main`.
- Tamper the charter file (in a tmp_path copy). `verify_hash=True` raises `CharterDriftError`.
- `verify_hash=False`: still loads (escape hatch for dev workflows).
- Numeric divergence on `capacity_usd` (Strategy 005): warning emitted; charter wins (5M).
- Load all 30 specs via `load_all_strategy_specs()`. Confirm 30 keys.
- No card present for a charter (synthetic test fixture): spec loads with card-overlay fields `None`.
- DeprecationWarning emitted when `_card_compat.card_dict` is called.

`tests/strategies/test_spec_loader_integration.py` (3 tests):
- End-to-end: `run_lock_018_gate.py --synthetic` runs to completion using the new spec loader (no regressions vs PR #82 behavior).
- `meta_labeler.py` reads `spec.meta_label_features` and the feature list matches the charter for Strategy 005.
- `training_matrix.py` reads `spec.primary_features` and the feature list matches the charter.

### 5. PROGRESS.md update + closeout amendment

Add entry: `## 2026-MM-DD · Lead-Platform · PR-Charter-Pipeline-Migration — build pipeline reads from canonical charter — OPEN`. Document:
- All call sites migrated (list them)
- Backward-compat shim available but unused at merge time
- Numeric divergences logged (currently only Strategy 005 capacity_usd)
- Test coverage: 15 new tests, all green

Optionally append a small amendment record `optionsr_logs/decisions/LOCK-023_amendment_002_pipeline_migration.md` noting the migration completion and the resolution of the closeout next-step #3. Hash-pin if added.

---

## Path adaptations (none needed)

This PR is entirely repo-internal — no sandbox-to-local path translation required.

---

## Acceptance criteria

1. `spec_loader.py` + `StrategySpec` dataclass shipped.
2. All Strategy 005 call sites migrated; no remaining `yaml.safe_load(.../feature_cards/strategy_005_*.yaml)` in `src/` or `scripts/`.
3. Other strategies' call sites unaffected (or migrated if found).
4. 15 new tests, all green.
5. Full `pytest tests/` green (same 5 pre-existing failures unchanged).
6. **`pytest tests/test_strategy_charter_drift.py` still 36 passed** — the drift gate is not regressed.
7. **`pytest tests/strategies/test_strategy_005_*` still green** — Strategy 005 still works end-to-end on the new loader.
8. If amendment record added, hash-pinned in `lock_manifest.txt`.
9. `PROGRESS.md` updated.
10. **No charter YAML edits.** This PR reads charters, doesn't modify them. (If you find a real bug in a charter, halt and ask — that's a separate LOCK-023 amendment PR.)
11. **No card YAML edits.** Cards remain as-is for path_ic_config + patch_history overlay.
12. **No Claude trailers.**
13. Draft PR; STOP for operator approval before merge.

---

## Workflow

1. Check out `main`. Pull. Confirm PR #81 (Charter campaign closeout) is merged.
2. Branch `feat/charter-pipeline-migration`.
3. Implement `spec_loader.py`. Commit:
   - `LOCK-023 charter-aware StrategySpec loader`
4. Find all card readers: `grep -rn "feature_cards/strategy_" src/ scripts/ tests/`. Migrate each. Commit:
   - `LOCK-023 migrate Strategy 005 call sites to charter-canonical loader`
5. Add `_card_compat.py` shim (only if any call site genuinely needs it). Commit if used:
   - `LOCK-023 backward-compat card_dict shim (deprecated)`
6. Write the 15 tests. Commit:
   - `LOCK-023 spec_loader tests + integration coverage`
7. Run full pytest. Inspect drift-gate test count (must still be 36). Run Strategy 005 synthetic gate. Commit any final fixups:
   - `LOCK-023 spec_loader: address review-found edge cases` (if any)
8. (Optional) Write amendment record + hash-pin. Commit:
   - `LOCK-023 amendment 002 — pipeline migration complete (closeout #3)`
9. Update `PROGRESS.md`. Commit:
   - `LOCK-023 PROGRESS.md — pipeline migration`
10. Trailer check + push.
11. `gh pr create --draft --title "PR-Charter-Pipeline-Migration: build pipeline reads from canonical charter (LOCK-023 closeout #3)"`.
12. Monitor CI. All 9 green required.
13. Report PR URL + migration scope summary. **STOP for operator approval.**

---

## Hygiene

- `.venv/bin/python` (3.12.12)
- No existing LOCK contract body modified (amendment record is new, not edit)
- No charter YAML or card YAML edited
- No existing test or `config/ship_rule.yaml` modified
- Pre-existing ~50-file formatter drift left alone
- ORATS exclusively
- All amendment commits (if any) carry the `LOCK-023 charter amendment per decision record` tagline (charter-immutable hook requirement); other commits use `LOCK-023` prefix
- `Co-Authored-By: Claude` and `🤖 Generated with Claude Code` forbidden

---

## Notes

- The charter-immutable hook (`.claude/hooks/charter-immutable.sh`) blocks commits touching `feature_registry/strategy_charter/` without the LOCK-023 tagline. Since this PR doesn't touch charters, the hook won't fire on most commits. The amendment-record commit (if added) is in `optionsr_logs/decisions/`, not the charter dir — but it's still a LOCK-023 record, so include the tagline to be safe.
- The drift gate test count (36) is a useful invariant — if it changes, you accidentally touched a charter file. Halt and revert.
- This PR sets up Strategy 005 cleanly for future work; the same pattern applies to all 29 other strategies as their build PRs land. **Don't migrate other strategies in this PR** — they'll get migrated by their respective build PRs.
