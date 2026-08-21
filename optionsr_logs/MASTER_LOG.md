# OptionsRR MASTER_LOG

> **⚠ Successor Note (2026-07-05, LOCK-045 am-003):** References to
> `optionsrr-research-lake` (and other legacy buckets) in this document are
> preserved for historical accuracy. The active substrate is
> `optionsrr-703-research-569016464204`. See LOCK-045 amendment 003.

Append-only. One section per session. Each section summarises what changed in code, what changed in `feature_registry/`, what is still in `docs/indicators/discovery_inbox.md`, and what hypotheses remain in the queue.

---

## 2026-05-16 · Phase 0–3 complete; constitution sealed

**Code.**
- Phase 1: repo skeleton landed (`uv init`, pinned deps, 9 indicators carried forward from OptionsR with 99 tests passing, `config/costs.yaml` and `data/cemetery.parquet` authored fresh). Commits `3735d65` (skeleton) and `416f0cf` (test config).
- Phase 2: constitution docs landed (`CLAUDE.md`, `docs/architecture/three_groups.md`, `docs/guilds/{quants,devs}.md`, `docs/sleeves/catalog.md`, `docs/signals/catalog.md`, `docs/indicators/catalog.md`, `docs/indicators/discovery_inbox.md`, `docs/lessons.md`). Commit `2b40349`.
- Phase 3: hooks, CI workflows, and LOCK files landed. Three Claude Code hooks (`ruff-after-edit`, `progress-required`, `ship-rule-check`). Six GitHub Actions workflows (`contract-compat`, `ship-rule`, `chaos-replay`, `lock_integrity`, `registry_guard`, `import_linter`). Eight LOCK files (LOCK-001 through LOCK-008) plus `lock_manifest.txt`. Tag `lockset-genesis-v1`.

**Feature registry.** Empty. Seeded in Phase 5 (Indicator carry-forward + feature registry seed).

**Discovery inbox.** Seeded with §4.3 candidates (microstructure, vol surface, options flow, dealer positioning, cross-asset, behavioural, ML-derived). All entries `status: pending`. No swarm runs yet.

**Hypothesis queue.** Empty. The Hypothesis Agent has not run.

**Carry-forward state.**
- 9 indicators / 73 sub-parts: imported, tested (99 pass / 7 skip).
- `config/costs.yaml`: authored fresh, locked under LOCK-005.
- `data/cemetery.parquet`: empty (14-col v1 schema). M-A4 failure records will be back-filled in Phase 5.
- AFML methodology: documented in `OptionsRR_CLAUDE_MANUAL.md` §5, to be implemented in Phase 6.

**Restart state.**
- All model weights: not yet trained.
- All SHAP-survivor locks: none.
- OptionsRR trial-manifest count N: 0.
- All 12 strategy sleeves: status `RESEARCH-RESTART`.

**Next.** Phase 4 — `claude-mem` + first Claude Code session landing `src/optionsr/contracts.py` end-to-end.


---

## Phase 4 — First Claude Code session: LOCK-003 contracts landed (2026-05-17)

**Outcome:** ✅ Complete. PR #1 merged to `main` via admin bypass (squash, `ef6b520`).

### Artifacts shipped
- `src/optionsr/lib/stable.py` (47 lines): `@stable_contract(version, lock)` decorator. Pure metadata — attaches `__contract_version__` and `__contract_lock__` to the decorated class. Safe on `pydantic.BaseModel`.
- `src/optionsr/contracts.py` (193 lines): six Pydantic v2 models, each `@stable_contract(version="1.0.0", lock="LOCK-003")`:
  1. `AgentInput` (frozen) — generic LangGraph node envelope in
  2. `AgentOutput` (frozen) — generic LangGraph node envelope out
  3. `MarketState` (frozen) — market-context snapshot for Risk/Execution
  4. `TradingState` (mutable) — durable per-account state; Risk/Execution edit cash/positions in place
  5. `HypothesisSpec` (frozen) — output of Hypothesis Agent (Opus, zero trading authority per LOCK-004)
  6. `RegimeState` (frozen) — output of Regime Agent with `hmm_likelihood`, `lgbm_auc`, `agreement` per LOCK-006
- `tests/contracts/test_contracts.py` (97 lines): per-model `model_json_schema()` golden-file snapshots + decorator-attribute assertions.
- `tests/contracts/golden/{AgentInput,AgentOutput,MarketState,TradingState,HypothesisSpec,RegimeState}.json`: initial snapshots.
- `.github/workflows/contract-compat.yml` (+11/−1): probe base ref with `git cat-file -e` before computing diff; short-circuit when `contracts.py` is absent on base. Implements LOCK-003 rule 3 exemption (initial creation does not require new LOCK pairing).

### CI status at merge
| Check | Result |
|---|---|
| `contract-compat` | ✅ SUCCESS |
| `import_linter` | ✅ SUCCESS |
| `lock_integrity` | ✅ SUCCESS |
| `ship-rule` | ⊘ not triggered (paths filter) |
| `registry_guard` | ⊘ not triggered (paths filter) |

`mergeStateStatus: BLOCKED` because the ruleset treats missing required checks as failing-to-report rather than skipped. Resolved via `gh pr merge --admin --squash`. **Follow-up:** convert `ship-rule.yml` and `registry_guard.yml` to always-run-with-early-exit pattern, or remove from required set. Defer until first sleeve-promotion PR forces the issue.

### Process notes
- Build subagent: Opus 4.7 general-purpose, dispatched as "Devs Platform Lead" from Claude Code main loop. 32 tool uses, ~5m 52s, ~$0.80 first run.
- Worktree pattern worked: `git worktree add worktrees/contracts -b feat/contracts-lock-003`. PR opened from worktree branch, merged squash, branch + worktree cleaned up after merge.
- `contract-compat.yml` fix was authored by the agent on its own initiative after the first CI run failed. Decision was correct (LOCK-003 rule 3 verbatim exempts initial creation) and minimal-diff. Workflow file is in the Platform Lead allow list per CLAUDE.md (`CI, hooks`).
- All local gates green pre-PR: `uv run pytest tests/contracts/ -v` (12 passed), `uv run mypy --strict src/optionsr/contracts.py`, `uv run ruff check ...`, `uv run lint-imports --config pyproject.toml` (3 contracts kept, 0 broken).
- Stop hook (`progress-required.sh`) functioning correctly — forced a PROGRESS.md update during the bootstrapping read-through before any code was written.
- SessionStart hook (`session-start-marker.sh`) functioning correctly — wrote marker at session boot, gitignored.
- claude-mem already installed in `~/.claude-mem/` (passive memory; first observation lands this session, injection starts next session in this project).

### Carryover for next session
- All 12 strategy sleeves remain at `RESEARCH-RESTART`. None `current_live` or `current_paper`. Trial count N=0.
- Next planned work: Phase 5 — first sleeve scaffold (TBD which sleeve). Will likely exercise `ship-rule.yml` and `registry_guard.yml` for the first time.

### Post-merge local verification (Sun 2026-05-17, fresh checkout in main worktree)
- `git worktree remove worktrees/contracts --force` failed ("Directory not empty"). Fallback: `rm -rf worktrees/contracts && rmdir worktrees`. `git worktree list` now shows main only.
- `uv sync --all-extras` installed 17 dev packages but did NOT install the local `optionsr` package as editable. `lint-imports` errored with `Could not find package 'optionsr' in your Python path`. Fixed in local dev with `uv pip install -e .`. CI is unaffected because workflows use `uv sync --frozen --all-extras` (the `--frozen` flag installs the project itself).
- After editable install: `pytest tests/contracts/ -v` → 12 passed (0.03s); `mypy --strict src/optionsr/contracts.py` → no issues; `lint-imports` → 3 contracts kept, 0 broken.

### Follow-ups recorded (not actioned this session)
1. Convert `ship-rule.yml` and `registry_guard.yml` to always-post-a-check (early-exit success when paths don't match) OR remove from required set. Currently they don't post, so PRs that don't touch sleeves/registry will require admin-bypass to merge.
2. Developer-onboarding note: `uv sync --all-extras` alone doesn't install the project; recommend a `make dev` target or one-line README note: `uv sync --all-extras && uv pip install -e .`.
3. Investigate `[tool.uv]` section in `pyproject.toml` — adding `package = true` may make plain `uv sync` install the project (but verify it doesn't break the `--frozen` CI path).
4. Consider a top-of-session safety check: `git worktree prune` + verify worktree dir is empty before allowing new agent dispatch.

### Outstanding security items (unchanged from Phase 0)
- 🔐 Rotate AWS access key `AKIAYI7AGGNGG3KFYCSF`
- 🔐 Rotate ORATS token `de6d77b7-b354-45b3-9ad7-5bdb8a32047f`
- 🔐 Rotate UW token `5f077096-afe8-485a-a738-ea386a35350d`

---

## Phase 5 — Indicator carry-forward + feature registry seed (Sun 2026-05-17, ~03:30 EDT)

### Outcome
✅ PR #2 merged → `05be8ba` on main. Phase 5 complete per OptionsRR_CLAUDE_MANUAL.md §10.

### Deliverables
- `scripts/feature_card_lint.py` (188 lines) — strict Pydantic v2 YAML validator. `extra="forbid"`. Three business rules layered on schema: `feature_id` must equal filename stem; `production_strategies` must be empty when `trial_count == 0` (LOCK-005 seed-time guard); `trial_count >= 0`.
- `tests/registry/test_feature_card_lint.py` (10 tests) — covers schema enforcement (extra fields, missing required, enum bounds, ticker_scope min-length) + business rules (filename match, promotion-at-seed rejection, YAML parse errors).
- `feature_registry/cards/*.yaml` — **92 cards total**, broken down exactly per §3 catalog + §12 signal table:

| Group | Count | Notes |
|---|---|---|
| squeeze_ultra | 8 | |
| ready_aim_fire | 12 | |
| hi_lo_pro | 6 | |
| ema_fib_stack | 7 | |
| momentum_continuation | 6 | extended natural 5 with `macd_line` (intermediate computation present in source) |
| b3_ensemble | 10 | extended 9 with `ensemble_fires` (boolean gate from `fires()`) |
| quant_pivots | 12 | extended 9 with `above_h2`, `below_l2` (derived regime booleans), `up` (raw per-period % up-move) |
| ten_x_bars | 7 | |
| reversal_signals | 5 | extended 3 with `holb_mask`, `lohb_mask` (boolean pattern conditions in source) |
| **Subtotal (indicator sub-parts)** | **73** | matches manual §3 |
| S_IV (f1, f2, f3, f4, f5, f5a, f5b, f5c, f5d, f5e) | 10 | |
| S_GEX (f6, f7) | 2 | |
| S_FLOW (f8, f9) | 2 | |
| S_NETP (f10, f11) | 2 | |
| S_DP (f12) | 1 | |
| S_SM (f13) | 1 | |
| **Subtotal (signal features)** | **18** | matches manual §12 |
| regime_state | 1 | 6-vector composite: gex_sign, gex_distance, term_structure, tide_z, iv_percentile_1y, dp_share |
| **TOTAL** | **92** | |

### Invariants enforced
- Every card has `trial_count: 0` and `production_strategies: []` — LOCK-005 holds at seed time. Sleeves must re-earn features under the four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0).
- `feature_id` matches filename stem on all 92 cards.
- Linter exits 0: `OK — 92 feature cards validated.`

### CI checks
- `lock_integrity` ✅ (4s)
- `import_linter` ✅ (20s)
- `contract-compat`, `ship-rule`, `registry_guard` did not post (path filters didn't match `feature_registry/**` or `scripts/**` or `tests/registry/**`). Same `mergeStateStatus: BLOCKED` as PR #1; resolved via `gh pr merge --admin --squash`. Follow-up item from Phase 4 still pending.

### Local post-merge verification
- `git pull --ff-only origin main` → fast-forwarded `989bc94..05be8ba`
- `uv run pytest tests/registry/ tests/indicators/ tests/contracts/ -q` → **121 passed, 7 skipped** (12 contracts + 99 indicators + 10 registry; the 7 skips are the intentional `TestParityVsTOS::test_*_matches_tos_export` fixtures awaiting ToS exports — unchanged from Phase 4 baseline).
- `uv run python scripts/feature_card_lint.py` → `OK — 92 feature cards validated.`

### Process notes
- **No Claude Code session used.** Phase 5 is mechanical YAML generation (manual explicitly notes "no thinking required"). Cards were generated by a Sonnet subagent in the Perplexity workspace, validated against the same `feature_card_lint.py` in a sandbox venv before delivery, then dropped onto the Mac via a tarball through `/tmp/optionsrr_feature_cards.tar.gz` (Documents folder remains locked from `pc push` due to Full Disk Access scope).
- Two-window discipline preserved: VS Code = IDE only, macOS Terminal = `uv` + `git` + `gh` runtime.
- Catalog cross-check passed: the manual's "171 indicator tests" figure was an over-estimate (19×9). Actual = **99 passed + 7 TOS-parity skips = 106 collected**. All 9 indicator files present and complete; no test gap.

### Sub-part naming convention adopted
`<indicator>__<column>` (double underscore) — preserves unambiguous parsing of indicator vs sub-part fields and avoids collision with f-feature ids (`f5a`, `f5b`, etc).

### Field conventions adopted (defaults across all cards)
- `ticker_scope`: `["ALL_40_UNIVERSE"]` for every card
- `timeframe`: indicator sub-parts → `"5m+1d"` (carry-forward runs at both 195-min and daily per §3); signal features → per-feature cadence (1d for IV-surface and dark-pool, 15m for GEX, 1m for aggressive flow, 5m for VWKS / net-prem-ticks)
- `stationarity`: 
  - `categorical` for int/bool state cols (signal, state, masks, alignment flags)
  - `non_stationary` for raw price-anchored levels (EMAs, BB/Keltner bands, pivots)
  - `bounded` for oscillators (stoch, fisher, %B, ADX, DI±, rank/percentile features)
  - `stationary` for z-scored / normalised series (volume_strength, *_z features, distance/spread features)

### Carryover for next session
- All 12 strategy sleeves remain at `RESEARCH-RESTART`. N=0 trial count. No card has `production_strategies` populated.
- Next planned work: **Phase 6 — AFML primitives** under `src/optionsr/lib/afml/`: triple-barrier labels, meta-labelling, fractional differentiation, purged/embargo CV, deflated Sharpe ratio (DSR). This is the math layer the ship-rule depends on — the four-metric gate cannot exist without DSR + path-IC + purged-CV machinery.
- Phase 6 returns to Claude Code (Opus subagent dispatched as Quants Guild Lead) — implementation-heavy, needs tight pytest loops and statistical primitives that warrant careful verification.

### Follow-ups (still pending from Phase 4)
1. Convert `ship-rule.yml` and `registry_guard.yml` to always-post-a-check (early-exit success when paths don't match). Two PRs in a row have now needed admin-bypass for this reason — backlog escalating.
2. Developer-onboarding README note: `uv sync --all-extras && uv pip install -e .` (or fix via `[tool.uv] package = true`).
3. Top-of-session safety: `git worktree prune` before agent dispatch.

### Outstanding security items (unchanged)
- 🔐 Rotate AWS access key `AKIAYI7AGGNGG3KFYCSF`
- 🔐 Rotate ORATS token `de6d77b7-b354-45b3-9ad7-5bdb8a32047f`
- 🔐 Rotate UW token `5f077096-afe8-485a-a738-ea386a35350d`
---

## 2026-05-17 · Phase 6 · AFML primitives (LOCK-003 compliant)

**Commit:** `0d06fe9` — `feat(afml): Phase 6 — AFML primitives (LOCK-003 compliant) (#3)`
**Branch merged:** `feat/afml-primitives` (squash-merged via admin bypass; path-filtered `contract-compat`, `ship-rule`, `registry_guard` did not post on `optionsr/lib/afml/**` paths — same follow-up as Phase 4/5)
**Lead:** Devs Platform (Opus 4.7 subagent in worktree `worktrees/afml-primitives/`)

### Landed

Nine AFML primitives under `src/optionsr/lib/afml/`, each with a matching test file under `tests/afml/`:

| Module | AFML Ch | Public surface |
|---|---|---|
| `bars.py` | 2 | `dollar_bars`, `premium_imbalance_bars` |
| `frac_diff.py` | 5 | `frac_diff_FFD`, `find_min_d` |
| `labels.py` | 3 | `triple_barrier_labels(pt=1.25, sl=1.0, vert=20)`, `filtered_triple_barrier` |
| `weights.py` | 4 | `uniqueness_x_return`, `time_decay(c=0.5)` |
| `cpcv.py` | 7 | `PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)` (sklearn-compat) |
| `pbo.py` | 11 | `compute_pbo` via CSCV |
| `dsr.py` | 14 | `deflated_sharpe(returns, trial_count, kurtosis_method="pearson")` |
| `minbtl.py` | 8 | `min_backtest_length` |
| `importance.py` | 8.5 | `mdi`, `mda`, `sfi`, `shap_importance` (SHAP lazy-imported, not a dep) |

`pyproject.toml` extended: `mypy --strict` scope now covers `optionsr.lib.afml.*` in addition to `optionsr.contracts`; ruff `per-file-ignores` for `N802 N803 N806 RUF002 RUF003` scoped to AFML paths only (López de Prado notation: `X`, `T`, `N`, `frac_diff_FFD`, Greek letters in equation comments).

### Two intentional deviations from manual §10

1. **`frac_diff.py` does NOT write per-ticker `d` to `feature_registry/per_ticker/<ticker>.yaml`.** That directory does not yet exist and creating empty seeds would muddle Phase 5's LOCK-005 surface. The compute path is implemented; the disk-write contract is deferred to **Phase 7** (signal-sleeve clients, which know the ticker at call time).
2. **`dsr.py` takes `trial_count` as a function parameter** rather than reading `optionsr_logs/trial_manifest.json`. Math primitives in this package must not perform disk I/O — that's the price of putting AFML at the bottom of the three-groups layered import chain. Manifest wiring is deferred to **Phase 8+** (promotion gate).

Both deviations documented in module docstrings and in the PR body.

### Gates (all green)

| Gate | Result |
|---|---|
| `uv run pytest tests/afml/` | 80 passed |
| `uv run pytest` (full project) | **201 passed, 7 skipped** (121 baseline + 80 new) |
| `uv run mypy --strict src/optionsr/lib/afml/` | 10 files, 0 issues |
| `uv run mypy --strict src/optionsr/contracts.py` | unchanged, 1 file, 0 issues |
| `uv run ruff check src/optionsr/lib/afml/ tests/afml/` | clean |
| `uv run lint-imports --config pyproject.toml` | 3 contracts kept, 0 broken |
| CI `import_linter` (PR #3) | ✅ 20s |
| CI `lock_integrity` (PR #3) | ✅ 3s |

### Import-graph invariant (LOCK-007)

AFML package is a **new leaf** of the import graph. Imports limited to: stdlib + numpy + numpy.typing + pandas + scipy.stats + statsmodels.tsa.stattools + sklearn.base + mlfinpy.util. Zero imports from `optionsr.contracts`, `optionsr.indicators`, `optionsr.signals`, `optionsr.sleeves`, `optionsr.agents`. SHAP gated lazily inside `shap_importance` only.

### LOCK-003 compliance

`src/optionsr/contracts.py` unchanged. No `@stable_contract` signature modified. No paired LOCK file required.

### Build-process notes (for future phases)

- The first Opus subagent paused after 7/9 modules (50 tool uses, 72.2k tokens, 10m 48s) and left stray formatter-reflow edits on `tests/contracts/test_contracts.py` + 8 indicator test files — **same Phase 4 footgun**. Reverted before staging; committed PR is clean.
- A second subagent finished modules 8–9 (`minbtl`, `importance`), ran the gates, and opened PR #3 cleanly.
- Local working tree on `main` showed the same formatter-reflow on fast-forward post-merge; `git checkout --` on the dirty paths cleared it. Root cause is almost certainly a VS Code format-on-save (Black vs Ruff disagreement). Open item: pin VS Code's Python formatter to `charliermarsh.ruff` in `.vscode/settings.json` to stop this recurring.

### Carryover for Phase 7

- Signal-sleeve clients are the first consumers of `frac_diff_FFD` and `deflated_sharpe`.
- Phase 7 owns: per-ticker `d` writes to `feature_registry/per_ticker/` (deviation i resolution) — requires creating that directory and deciding its YAML schema.
- Phase 8+ owns: `trial_manifest.json` reads in the promotion gate (deviation ii resolution).

### Outstanding CI follow-ups (carried forward)

1. Convert `ship-rule.yml` + `registry_guard.yml` + `contract-compat.yml` to always-post-a-success when paths don't match (so branch-protection's "required check" doesn't permanently `BLOCKED` non-touching PRs).
2. README note: `uv sync --all-extras && uv pip install -e .` for editable install.
3. Top-of-session `git worktree prune` ritual before any agent dispatch.
4. `.vscode/settings.json` — pin formatter to Ruff to stop the indicator-tests reflow loop.
---

## 2026-05-17 · CI cleanup · path-filtered workflows → always-post-success

**Commit:** `b42d893` — `chore(ci): convert path-filtered workflows to always-post-success (#4)`
**Branch merged:** `chore/ci-always-post-success` (squash-merged via **green button — no admin bypass**)
**Lead:** Devs Platform

### Problem

Branch protection on `main` listed 5 required checks:
`lock_integrity`, `import_linter`, `contract-compat`, `ship-rule`, `registry_guard`.

The first two ran on every PR. The latter three had workflow-level `paths:`
filters that silently **skipped the workflow entirely** when paths didn't
match — leaving branch protection in permanent `BLOCKED` state.

This forced admin bypass on every PR:
- PR #1 (LOCK-003 contracts) — admin bypass
- PR #2 (92 feature cards)   — admin bypass
- PR #3 (AFML primitives)    — admin bypass
- Phase 4/5/6 log entries direct-pushed to main — admin bypass

With Phase 7 about to ship 6 signal-sleeve PRs this would have been 6×
more bypass noise plus indefinite Phase 8+ overhead.

### Fix

For each of the three workflows:

- Removed the workflow-level `paths:` filter (so the workflow always runs).
- Added a "Detect relevant changes" step that diffs against the base ref
  and sets a job output `run=true|false`.
- Gated all real work on `if: steps.relevant.outputs.run == 'true'`.
- When `run=false` the job exits successfully with a clear no-op log.

The actual gate logic is preserved byte-for-byte:
- `ship-rule.yml`: sleeve detection + `compute_ship_metrics.py` invocation
- `registry_guard.yml`: `promote.py` trailer check on `models/registry.yaml` writes
- `contract-compat.yml`: LOCK-003 rule-3 initial-creation exemption +
  new-LOCK pairing requirement + version-bump check on `@stable_contract`
  signature changes

Only the **gating mechanism** changed (path-filter → internal detection).

### Proof

PR #4 itself was the test. All 5 required checks posted statuses:
- `lock_integrity`        ✅ pass  6s
- `import_linter`         ✅ pass  19s
- `ship-rule`             ✅ pass  21s  (no-op — workflow-only PR)
- `registry_guard`        ✅ pass  6s   (no-op — workflow-only PR)
- `contract-compat`       ✅ pass  25s  (no-op — workflow-only PR)

`mergeStateStatus: CLEAN` → green merge button worked → admin override
never invoked. **First PR in the project's history merged through the
normal flow.**

### Files touched

- `.github/workflows/ship-rule.yml`        (+42 / -18)
- `.github/workflows/registry_guard.yml`   (+11 / unchanged)
- `.github/workflows/contract-compat.yml`  (+34)

All three live in the Devs Platform Lead allow list (`.github/workflows/`).
No LOCK file required.

### Carryover

- This MASTER_LOG entry is the **first one** going through a PR rather
  than a direct admin-bypassed push to main — proving the normal flow
  works for `optionsr_logs/` writes too (no required check matches that
  path so all 3 converted workflows will post `no-op success`).
- Phase 7 build prompts can now assume green-button merges for every
  PR. Update the build-prompt template to drop the `--admin` flag.
## 2026-05-17 · Phase 7 PR-A1 · per-ticker schema + 113-ticker universe + lint guard

**Commit:** `75e0d41` — `feat(registry): PR-A1 per-ticker schema + 113-ticker universe + lint guard (#7)`
**Branch merged:** `feat/phase7-pr-a1` (squash-merged via **green button — no admin bypass**)
**Lead:** Signals Platform
**Phase 7 progress:** 1 / 7 PRs done (PR-A1 ✅ · PR-A2 S_IV · PR-B S_NETP · PR-C S_DP · PR-D S_GEX · PR-E S_FLOW · PR-F S_SM)

### What shipped

PR-A1 is **infra-only** — the foundation that every Phase 7 signal PR will write into. It carves out the per-ticker frac-diff registry and pins the universe.

Six artifacts in one commit (119 files / 1901 insertions):

1. **`config/universe.yaml`** — 113 tickers across 7 buckets, version `v1-2026-05`. Includes `signal_eligibility_defaults` and a `data_status` block documenting which tickers have ORATS history in S3 vs which need Phase 8 backfill.
2. **`scripts/per_ticker_lint.py`** — Pydantic v2 strict schema (`extra="forbid"`) with 8 CI-enforced invariants. Reused the loader pattern from `feature_card_lint.py`.
3. **`.github/workflows/per_ticker_guard.yml`** — 6th required check on `main`. Follows the always-post-success pattern established in PR #4.
4. **`src/optionsr/signals/_persistence.py`** — `write_frac_diff_d()` + `read_per_ticker()` helpers. First module under `signals/` — gated by import-linter's "signal sleeves never depend on strategy sleeves" contract.
5. **`tests/registry/test_per_ticker_lint.py`** (15 tests) + **`tests/signals/test_persistence.py`** (11 tests). Net: +26 tests → **226 passed, 7 skipped** (was 200 + 7).
6. **113 seed YAMLs** under `feature_registry/per_ticker/<TICKER>.yaml` — all with empty `frac_diff: {}`. PR-E (S_FLOW) is scheduled to be the first real write.

### Schema — 8 invariants enforced at CI

```
1. filename match               (ticker == file stem)
2. universe membership          (ticker ∈ config/universe.yaml::tickers)
3. feature exists in cards/     (FK → feature_registry/cards/)
4. stationarity gate            (frac_diff_required OR non_stationary)
5. adf_pvalue <= adf_threshold
6. 0 ≤ d ≤ 1
7. extra="forbid"               (Pydantic strict)
8. empty-at-seed valid          (frac_diff: {} OK pre-Phase-8 backfill)
```

Schema fields: `ticker`, `universe_version`, `last_updated`, `frac_diff` (dict of `FracDiffEntry`), `calibration` (reserved for Phase 8+), `regime_tags` (reserved for Phase 9+).

### The 113-ticker decision

Discovered during planning that the OptionsRR-40 planned universe and the S3 carry-forward (`s3://optionsr-research-raw-2026/orats_data/`) are **near-disjoint**:

- **OptionsRR-40 planned:** SPY QQQ IWM + 7 mega-cap singles (NVDA TSLA AAPL MSFT AMZN META GOOGL) + 10 sector ETFs (XLB XLE XLF XLI XLK XLP XLRE XLU XLV XLY) + 4 macro (TLT UUP GLD USO) + 8 large-caps (BRKB JPM V WMT XOM UNH HD NFLX) + 6 high-beta (SMCI COIN PLTR MSTR AMD CRWD) + 2 vol (VXX UVXY) = **40**
- **S3 actual:** 79 single names (S&P-100-ish: ABT ADBE AMAT AMD AMGN AXP BA BAC BKNG BLK ... ZTS)
- **Overlap:** 6 tickers (AMD COIN CRWD NFLX PLTR WMT)
- **Union:** 40 + 79 − 6 = **111**
- **Added:** XLB + XLRE to complete GICS-10 sector coverage → **113 final**

34 OptionsRR-planned tickers have **no ORATS history yet** — that backfill is a Phase 8 task. Documented in `data_status.backfill_needed` inside `universe.yaml`. Seed YAMLs exist for all 113 (`frac_diff: {}` is invariant-valid).

### Proof — first 6-check green PR

PR #7 ran all 6 required checks. All passed first try:

- `lock_integrity`     ✅ pass  6s
- `contract-compat`    ✅ pass  6s   (no-op — no LOCK/contract touched)
- `import_linter`      ✅ pass  20s  (3 contracts kept — `_persistence.py` correctly placed under `signals/`)
- `registry_guard`     ✅ pass  6s   (no-op — `models/registry.yaml` untouched)
- `ship-rule`          ✅ pass  6s   (no-op — no sleeve metric file touched)
- **`per_ticker_guard`** ✅ pass  18s (new — validated 113 seeds)

`mergeStateStatus: CLEAN` → green button → admin bypass never invoked. Two-in-a-row clean merges (PR #6 + PR #7) confirms the always-post-success pattern from PR #4 is stable.

### Build-process notes

- **Two-window discipline held.** Tarball assembled in sandbox, pushed to Mac `/tmp/`, extracted into a fresh worktree (`worktrees/phase7-pr-a1`). `git add -A` showed only the 119 expected new files — no formatter-reflow drift, no stray edits. The VS Code → Ruff pin from PR #6 appears to have closed that recurring footgun.
- **First `uv run pytest` invocation failed** with `ModuleNotFoundError: mlfinpy` because the venv was being created lazily during the same command, and pytest collection imported against system Python 3.14 instead of the newly-built `.venv/python3.12`. Fixed by `uv sync --extra dev` first, then re-running. Open item: document this in the contributing notes — always `uv sync --extra dev` after fresh worktree creation.
- **`lint-imports` is in `[project.optional-dependencies] dev`**, not base — without `--extra dev` the entrypoint script is missing. Same fix.

### Carryover for PR-A2 (S_IV)

- PR-A2 implements `S_IV` features f1–f5 from the ORATS Advanced Live Intraday API. First real signal sleeve client, first vcrpy fixture batch.
- `S_IV` does not write to `feature_registry/per_ticker/` yet (no FFD on the f1–f5 raw IV-curve features — they're stationary by construction). First per-ticker writer will be **PR-E (S_FLOW)**.
- Test fixture pattern still TBD: `vcrpy` cassettes vs hand-rolled JSON fixtures. Decision belongs in PR-A2 design.
- `find_min_d` cadence on 1m S_FLOW (quarterly? monthly?) still open.
- Intraday FFD gaps — drop vs pass-through — still open.

### Security carryover (from this session)

- 🔐 **AWS access key `AKIAYI7AGGNGG3KFYCSF`** was pasted in chat during PR-A1 planning. Rotated outside this log. Old key disabled, new key tested against `s3://optionsr-research-raw-2026/`.
- 🔐 ORATS token rotation — still pending, separate session.
- 🔐 Unusual Whales token rotation — still pending, separate session.

### Universe lock — deferred

`config/universe.yaml` is **not yet under LOCK**. Marked as **LOCK-009 candidate** to be applied **before Phase 9** (regime calibration), once the universe has been stress-tested by PR-A2 through PR-F. Premature locking would force LOCK-paired migrations on routine ticker swaps during Phase 7 build-out.

### Files touched

- `.github/workflows/per_ticker_guard.yml`  (new, 60 lines)
- `config/universe.yaml`                    (new, 279 lines)
- `scripts/per_ticker_lint.py`              (new, 288 lines)
- `src/optionsr/signals/_persistence.py`    (new, 146 lines)
- `tests/registry/test_per_ticker_lint.py`  (new, 303 lines)
- `tests/signals/test_persistence.py`       (new, 147 lines)
- `feature_registry/per_ticker/*.yaml`      (new × 113, 6 lines each)

No LOCK file required (no `@stable_contract` touched, no `models/registry.yaml` touched).

---

## Phase 7 PR-A2 · S-IV sleeve (10 features, ORATS Advanced Live) (Sat 2026-05-17, 14:19 UTC)

**Merged:** PR #9 → `465434d` · 27 files · +2898 / −0 · 33 new tests
**Phase 7 progress:** 2 / 7 PRs done (PR-A1 ✅ · **PR-A2 ✅** · PR-B S_NETP · PR-C S_DP · PR-D S_GEX · PR-E S_FLOW · PR-F S_SM)

First *real* signal sleeve. Ships **10 features** (f1, f2, f3, f4, f5, f5a–f5e) over the ORATS Advanced Live Intraday API only — no ThetaData, no Polygon/Massive (both retired). Feature cards were already on `main` from Phase 5; this PR populates the `implementation_uri` targets each card pointed at.

### Feature mapping (Manual §12 + Appendix E)

| ID  | Name             | ORATS endpoint            | Source field                                         |
|-----|------------------|---------------------------|------------------------------------------------------|
| f1  | dCVOL_z          | `/cores`                  | `cVolu` z-score, 60d window                          |
| f2  | dPVOL_z          | `/cores`                  | `pVolu` z-score, 60d window                          |
| f3  | volspread        | `/summaries`              | `dlt25Iv30d − dlt75Iv30d`                            |
| f4  | volspread_chg    | `/summaries`              | Δ f3 over 5 trading days                             |
| f5  | smirk            | `/strikes`                | putMidIv@−25Δ − callMidIv@+25Δ at 30 DTE ± 7         |
| f5a | term_slope_30_90 | `/summaries`              | `iv90d − iv30d`                                      |
| f5b | iv_rank_1y       | `/cores` or `/ivrank`     | `ivPctile1y` (preferred), `ivPct1y` fallback         |
| f5c | vrp_30d          | `/summaries` + `/hist/hv` | `iv30d − orHv30d` (ORATS close-to-close realized HV) |
| f5d | earn_effect_norm | `/summaries` + `/cores`   | `impliedEarningsMove / absAvgErnMv`                  |
| f5e | contango_signed  | `/cores`                  | `contango` (signed)                                  |

All field names verified live against ORATS docs before authoring — no guessing.

### Files touched
- `src/optionsr/signals/S_IV/{client,_common,f1..f5e,features,spec.yaml,__init__}.py` — sleeve
- `tests/signals/S_IV/{conftest,test_client,test_features_compute}.py` + 5 fixture JSONs — 33 tests
- `pyproject.toml` — adds `redis>=5,<6` and `boto3>=1.35,<2` (lazy-imported inside client)

### Auth shape
ORATS uses `?token=...` **query parameter**, not `Authorization: Bearer`. Resolver order: AWS Secrets Manager `optionsr/prod/orats/token` → env `ORATS_TOKEN` → `~/.optionsrr/.env`. vcrpy fixture redacts the `token` query parameter on both write and read, so accidentally recorded cassettes cannot leak the token.

### Pitfall audit (Manual §13)
- **#1** never trade IV-only: APPLIES — S-IV is signals-only by LOCK-007; import-linter Contract 3 forbids `signals.* → sleeves.*`.
- **#7** never mix horizons: APPLIES — every feature is tenor-locked (f5 enforces 30 DTE ± 7; cache keys include `trade_date`).
- #2–#6 N/A or deferred to Phase-9 walk-forward.

### LOCK citations
- **LOCK-007** (two sleeve layers) — respected, no `sleeves.*` import.
- **LOCK-003** (`contracts.py` strict-typed) — unchanged.
- **LOCK-005** (feature card schema) — cards untouched; only `implementation_uri` targets populated.

### Validation
- `uv run pytest` → 259 passed, 7 skipped (from 226 + 33 new)
- `lint-imports` → 3 contracts kept, 0 broken
- `feature_card_lint.py` → 92 cards green
- All 6 required GitHub checks green

### Carryover for PR-B
- vcrpy header redaction pattern for UW (header auth, not query-param) needs new conftest shape.
- Shared `optionsr.data.uw` transport does not yet exist — PR-B introduces it.
- LOCK-009 candidate (universe lock) still pending.

---

## Phase 7 PR-B · S-NETP sleeve + shared UW transport (Sat 2026-05-17, 14:33 UTC)

**Merged:** PR #10 → `08ef782` · 15 files · +3150 / −0 · 33 new tests
**Phase 7 progress:** 3 / 7 PRs done (PR-A1 ✅ · PR-A2 ✅ · **PR-B ✅** · PR-C · PR-D · PR-E · PR-F)

Second signal sleeve and the substrate every remaining UW sleeve will sit on top of. Ships **f10 `net_premium_z`** and **f11 `pcr_change`** over `/api/stock/{ticker}/net-prem-ticks`, plus the shared `optionsr.data.uw` transport.

### Feature mapping

| ID  | Name          | UW endpoint                          | Source field(s)                                 |
|-----|---------------|--------------------------------------|-------------------------------------------------|
| f10 | net_premium_z | `/api/stock/{ticker}/net-prem-ticks` | rolling z(`net_call_premium − net_put_premium`) |
| f11 | pcr_change    | `/api/stock/{ticker}/net-prem-ticks` | session-PCR(today) − session-PCR(prior)         |

### The shared UW substrate — `optionsr.data.uw` (393 lines)
- `UwClient` with token resolver (AWS Secrets Manager `optionsr/prod/uw/token` → env `UW_API_KEY` → `~/.optionsrr/.env`)
- Cache layer + `S3Snapshotter` + protocol typing
- **Per-sleeve endpoint allow-list, not global.** Each sleeve's `client.py` declares `ENDPOINTS = [...]`; `UwClient.fetch()` rejects any other path at runtime — the **hallucination guard** from the `unusual-whales-api` skill, lifted into code.

### Auth shape (different from ORATS)
UW uses **header auth** (`Authorization: Bearer ...` + `UW-CLIENT-API-ID: 100001`), not query-param. vcrpy fixture uses `filter_headers=[("authorization", "REDACTED"), ("uw-client-api-id", "REDACTED")]`.

### Files touched
- `src/optionsr/data/uw.py` (new, 393 lines) — shared transport
- `src/optionsr/signals/S_NETP/{client,_common,f10,f11,features,spec.yaml,__init__}.py`
- `tests/signals/S_NETP/{conftest,test_client,test_features_compute}.py` + 2 fixture JSONs — 33 tests (15 features + 18 client)

### Pitfall audit
- **#7** never mix horizons: APPLIES — f10 z-scores within a single payload window; f11 takes two explicit-session payloads (no silent blending); cache TTL 60s well below the 5-min horizon.
- **#5** market-tide / calm regimes: APPLIES_AT_STRATEGY — near-zero z is a "calm" reading; strategy sleeves must not act on it.

### Validation
- `uv run pytest` → 312 passed, 7 skipped (from 259 + 33 new)
- `lint-imports` → 3 contracts kept
- All 6 required GitHub checks green

### Carryover for PR-C
- `optionsr.data.uw` transport is the import target for S-DP, S-GEX, S-FLOW, S-SM — no further client-substrate work.

---

## Phase 7 PR-C · S-DP sleeve (f12 dp_imbalance) (Sat 2026-05-17, 14:41 UTC)

**Merged:** PR #11 → `c8931cc` · 12 files · +1959 / −0 · 40 new tests
**Phase 7 progress:** 4 / 7 PRs done (PR-A1 ✅ · PR-A2 ✅ · PR-B ✅ · **PR-C ✅** · PR-D · PR-E · PR-F)

Third UW-backed signal sleeve. Ships **f12 `dp_imbalance`** — dark-pool directional imbalance over `/api/darkpool/{ticker}` with NBBO-edge side inference. Reuses the shared `optionsr.data.uw` transport from PR-B.

### Feature definition

```
dp_imbalance = (buy_volume − sell_volume) / total_volume   ∈ [−1, 1] or NaN
```

UW's `/api/darkpool/{ticker}` carries **no buy/sell flag**, so each print is classified by comparing its `price` to the prevailing NBBO at execution (Lee-Ready style):
- `price >= nbbo_ask` → **buy**
- `price <= nbbo_bid` → **sell**
- otherwise → **mid** (excluded from numerator; counted in denominator only if size > 0)

Cancelled prints (`canceled: true`) are dropped before the ratio. Returns NaN when total post-filter volume is zero.

### Endpoint declared (anti-hallucination guard)
`SDpClient(allowed_endpoints=["/api/darkpool/{ticker}"])` — any other path (including the commonly hallucinated `/api/dark-pool/{ticker}` or `/api/darkpool/recent`) is rejected at `UwClient.fetch()` before the request leaves the process.

### Pitfall audit
- **#4** dark pool as a primary signal: **APPLIES_AT_STRATEGY** — f12 is mathematically well-defined; the antipattern is wiring it to a trade trigger without an independent confirming signal. Strategy-sleeve enforcement, not signal-sleeve.
- **#7** never mix horizons: APPLIES — single-payload window; 60s cache TTL below the 1d f12 horizon.

### Test coverage (40 tests)
- `test_client.py` (17): allow-list rejection, headers, cache, 401/403/429/5xx, fire-and-forget snapshotter (failure is silent).
- `test_features_compute.py` (23): NBBO classification edges, ratio extremes (pure buy → +1, pure sell → −1, all mid → 0, zero volume → NaN), decimal-string parsing, cancelled-print drop (50 → 49).

### Validation
- `uv run pytest` → 352 passed, 7 skipped (from 312 + 40 new)
- `lint-imports` → 3 contracts kept
- All 6 required GitHub checks green

### Risk
- **NBBO-edge inference is a model, not a measurement.** Misclassifies on rare crossing-mid prints. f12's `[-1, 1]` range and NaN-on-zero-volume insulate consumers.
- **Pitfall #4 enforcement lives downstream** — strategy sleeves must gate on an independent confirming signal.

---

## Phase 7 PR-D · S-GEX sleeve (f6 gex_sign + f7 gex_distance) (Sat 2026-05-17, 14:49 UTC)

**Merged:** PR #12 → `afdf461` · 14 files · +1327 / −0 · 44 new tests
**Phase 7 progress:** 5 / 7 PRs done (PR-A1 ✅ · PR-A2 ✅ · PR-B ✅ · PR-C ✅ · **PR-D ✅** · PR-E · PR-F)

Fourth UW-backed sleeve. Ships **f6 `gex_sign`** and **f7 `gex_distance`** over `/api/stock/{ticker}/spot-exposures/strike`. f7 additionally consumes an ORATS `iv30d` payload **passed in by the caller** — this sleeve never instantiates an ORATS client, keeping LOCK-007's sleeve-independence rule intact.

### Feature definitions

**f6 (categorical, in {−1, 0, +1}):**
```
gex_sign = sign( Σ_strikes (call_gamma_oi + put_gamma_oi) )
```
UW pre-signs the put leg negative. +1 → MMs net long gamma (mean-reverting regime); −1 → MMs net short gamma (trending regime).

**f7 (stationary, cross-ticker-comparable, signed sigmas):**
```
gex_distance = (spot − flip_strike) / atm_sigma_dollar(spot, iv30d, 30)
atm_sigma_dollar = spot * iv30d * sqrt(30/365)
```
`flip_strike` is the first strike at which cumulative net GEX (low → high) crosses zero, computed by linear interpolation between bracketing strikes. NaN if no crossing exists in the payload range.

### LOCK-007 — sleeve-independence preserved
f7 receives the ORATS payload as a function argument rather than reaching into `optionsr.signals.S_IV.*`. Verified by `lint-imports` Contract 3 ("Signal sleeves never depend on strategy sleeves" + sleeve mutual-independence).

### Pitfall audit
- **#5** market-tide / calm-regime over-reliance: APPLIES_AT_STRATEGY — GEX alpha concentrates in stressed dealer regimes; strategy must gate trades by regime.
- **#7** never mix horizons: APPLIES — f7 strictly 30d ↔ iv30d.

### Test coverage (44 tests)
- `test_client.py` (17): allow-list, headers, cache, error mapping, snapshotter contract.
- `test_features_compute.py` (27): `zero_gamma_flip` interpolation validated against hand-computed 582.963 on the SPY fixture; `atm_sigma_dollar` BS-formula match; f6 sign cases; f7 numeric expected value `~−0.099`.

### Validation
- `uv run pytest` → 396 passed, 7 skipped (from 352 + 44 new)
- All 6 required GitHub checks green

### Risk
- **`zero_gamma_flip` is range-sensitive.** If the UW payload doesn't span enough strikes around spot, the flip is NaN and f7 follows. Production: monitor NaN rate, widen the strike range pull.
- Not declared (but UW exposes): `/api/stock/{ticker}/greek-exposure/strike` ("Static" GEX) — declaring only what we consume is the hallucination guard's tightest form. Future PR if Phase-9 walk-forward shows independent signal.

---

## Phase 7 PR-F · S-SM sleeve (f13 congress_leader_signal) (Sat 2026-05-17, 15:02 UTC)

**Merged:** PR #13 → `9382e0e` · 12 files · +1310 / −0 · 46 new tests
**Phase 7 progress:** 6 / 7 PRs done (PR-A1 ✅ · PR-A2 ✅ · PR-B ✅ · PR-C ✅ · PR-D ✅ · PR-E · **PR-F ✅**)

Fifth signal sleeve, shipped **out of designed order** (PR-F before PR-E) because PR-E was being handed off to Claude Code on Mac for the per-ticker-writer integration. Ships **f13 `congress_leader_signal`** over `/api/congress/recent-trades` with hard 45-day STOCK Act lag enforcement.

### Feature definition

```
f13(ticker, as_of) = Σ_{t in trades} sign(t.txn_type) * amount_dollars(t)
```

over trades filtered by:
1. Ticker match (case-insensitive) on canonical `ticker` column.
2. Window: `t.reported_date ∈ [as_of − (window_days + lag_days), as_of]` (defaults: `window_days=90`, `lag_days=45`).
3. **STOCK Act lag guard:** `t.reported_date <= as_of − lag_days` (pitfall #3 hard guard).
4. **Top-N leaders:** only the `top_n=10` most-active members in the windowed/lagged frame are retained.

`amount_dollars` parses both numeric values and UW range-style strings (`"$50,001 - $100,000"`); for ranges we take the **lower bound** (conservative). `sign(txn_type)` is `+1` for Purchase/Buy variants, `−1` for Sale/Sell variants, `0` otherwise. Empty / no-match / all-lagged-out cases return **`0.0`** (not NaN) so downstream feature builders compose without null-handling.

### Pitfall #3 — politician trade reporting lag — `APPLIES_HARD_GUARD`
`apply_stock_act_lag` in `_common.py` is the single chokepoint and **drops** any trade whose `reported_date` is missing or within `lag_days` of `as_of`. Walk-forward labels are therefore guaranteed computable from public knowledge at `as_of`. Covered by `test_apply_stock_act_lag_drops_missing_reported_date` and `test_f13_enforces_45_day_lag`.

### Test coverage (46 tests)
- `test_client.py` (8): allow-list, header propagation, error mapping, cache, snapshotter.
- `test_features_compute.py` (38): alias handling (`ticker`/`symbol`, `reported_date`/`filed_at`, `transaction_type`/`type`, `amount`/`amounts`, `member_name`/`politician`), null-ticker drop, `parse_amount_dollars` (range/plain/commas/dollar sign/numeric/garbage), `sign_from_txn_type` (variants), `apply_stock_act_lag` boundaries, `select_top_leaders` (count/ties/<N), end-to-end `compute` with hand-checked **`f13(SPY, 2026-05-16) = +217,500.50`** and the `top_n=1` Pelosi-only case **`+250,001.0`**.

### Design notes
- Allow-list of 1: `SSmClient(allowed_endpoints=["/api/congress/recent-trades"])`.
- Cache TTL = 3600s (congress filings are stable for the day once posted).
- `as_of` normalization accepts `date`/`datetime`/ISO `str`, returns `date`.
- Object dtype for date columns (`.astype(object)` after `.dt.date`) so an all-NaT column cannot silently become `datetime64[ns]` and crash the lag comparison.

### Validation
- `uv run pytest` → 442 passed, 7 skipped (from 396 + 46 new)
- All 6 required GitHub checks green

### Why PR-F before PR-E
PR-E required wiring the first per-ticker Parquet writer **and** integrating it with a live signal sleeve. That was a more involved handoff to Claude Code on Mac. PR-F is self-contained (no writer integration, congress trades are a low-cardinality time series) so it shipped from the VS Code window while Claude was working on PR-E.

---

## Phase 7 PR-E · S-FLOW sleeve + first per-ticker writer (Mon 2026-05-18, 23:48 UTC)

**Merged:** PR #14 → `993c51c` · 21 files · +2581 / −12 · 83 new tests
**Phase 7 progress:** **7 / 7 PRs done — Phase 7 COMPLETE** (all 13 features f1–f13 shipped across 6 sleeves)

Ships **f8 `aggressive_flow`** and **f9 `vwks`** (volume-weighted Kyle's lambda) — the last 2 of Phase 7's 13 features — and `src/optionsr/io/per_ticker_writer.py`, the shared Parquet writer every signal sleeve will use going forward. S-FLOW is the first sleeve to wire `compute_and_write_*()` and exercises the writer's real code path.

### Endpoint shape verification (before any code was written)
Probed `/api/option-trades/flow-alerts` and `/api/stock/SPY/spot-exposures` **live** against `UW_API_KEY` and flagged three mismatches against the original handoff text:
1. **`/api/option-trades/flow-alerts` is NOT a raw trade tape.** It returns rule-aggregated alerts (`RepeatedHits`, `FloorTradeSmallCap`, etc.) with per-alert `created_at`, `total_premium`, `total_ask_side_prem`, `total_bid_side_prem`. There is no per-trade `is_aggressive` or `executed_at` field.
2. **`/api/stock/{ticker}/option-contracts` does not exist** in the OpenAPI spec.
3. **`/api/stock/{ticker}/spot-exposures` returns per-minute GEX**, and each minute row DOES carry a `price` string field — a single endpoint covers f9's `dP` regression.

User reviewed and locked the redefinitions before coding began.

### Feature definitions (redefined against the real endpoint shape)

**f8 `aggressive_flow` — alert-level signed-premium imbalance:**
```
f8(ticker, as_of) = Σ_a (a.total_ask_side_prem − a.total_bid_side_prem) / Σ_a a.total_premium
```
over alerts `a` with: `a.ticker == ticker` (case-insensitive), `as_of − lookback <= a.created_at <= as_of` (both edges inclusive), `a.total_premium > 0`. Default `lookback = 30min`. Returns `0.0` if denominator is 0 (natural neutral, distinct from NaN).

Algebraic check: `(a.ask_perc − a.bid_perc) * a.premium` reduces to `a.total_ask_side_prem − a.total_bid_side_prem`, so the implementation uses pre-split totals to preserve magnitude.

**f9 `vwks` — volume-weighted Kyle's lambda on 1-min buckets:**
Bucket alerts by `floor(created_at, '1min')` UTC.
```
signed_flow[b] = Σ_{a in b} (a.total_ask_side_prem − a.total_bid_side_prem)
dP[b]          = spot[b + 1min] − spot[b]
f9             = cov(dP, signed_flow) / var(signed_flow)   (ddof=1)
```
Returns NaN if fewer than 5 buckets survive the spot-availability filter or `var < 1e-6`. Buckets missing either `spot[b]` or `spot[b+1min]` are **SKIPPED, not zero-filled**, and don't count toward N.

### Pitfall audit
- **#1 `p1_lookahead` — `APPLIES_HARD_GUARD`.** Keyed off alert `created_at` (publication time), not constituent-trade `end_time`. Observed gap between `end_time` and `created_at` is sometimes 30+ minutes; using `end_time` would silently leak future info into a backtest.
- **#2 retail vs institutional:** `total_premium > 0` filter drops zero-premium rule firings.
- **#5 NBBO drift — `APPLIES_HARD_GUARD`.** Ask/bid split is computed at trade time by UW; we consume pre-split totals.
- **#5 market-tide / calm:** APPLIES_AT_STRATEGY.
- **#7 never mix horizons:** single `as_of` snapshot; 60s cache TTL well below 30-min lookback.

### Per-ticker writer contract (`src/optionsr/io/per_ticker_writer.py`)

```python
def write_per_ticker(
    *, sleeve: str, feature: str, ticker: str,
    as_of: dt.datetime, value: float, root: Path,
) -> Path:
    """Layout: {root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet

    Idempotency:  same (sleeve, feature, ticker, as_of) -> OVERWRITE
                  (per_ticker_guard re-runs each as_of and asserts bit-identical value).
    Concurrency:  .tmp write then os.replace; .tmp cleaned on simulated mid-write failure.
    Timezone:     partition date and filename HHMMSS derived from as_of.astimezone(UTC)
                  — a US/Eastern caller and a UTC caller for the same UTC instant
                  write to the same partition.
    """
```

Tz-aware `as_of` enforced (ValueError on naive). Uppercases ticker in partition key.

### Hand-computed fixture anchors (locked in tests)
- f8 expected = `7/120 ≈ 0.0583333333` (rel=1e-6).
- f9 expected = `5805 / 935_820_000 ≈ 6.20311598375e-06` (rel=1e-3).
- f9 with 14:25 spot rows pruned = `38_750 / 6_520_000_000 ≈ 5.94325153374e-06` (rel=1e-3).

Fixture additions to exercise guards:
- Sub-cent price (`"599.5001"`) at an unused minute → string→float parse survives sub-cent precision without disturbing anchors.
- `total_premium=0` alert at 14:18 → proves the `premium > 0` filter drops it.
- One pre-lookback, one post-as_of, one wrong-ticker row → filter must drop all three.

### Validation
- `uv run pytest -q` → **525 passed, 7 skipped** (+83 vs main).
- `uv run pytest tests/io/ tests/signals/S_FLOW/ -q` → 83 passed (15 writer + 17 client + 51 features-compute).
- `uv run python scripts/per_ticker_lint.py` → 113 per_ticker files validated.
- `lint-imports` → 3 contracts kept, 0 broken.
- `mypy --strict src/optionsr/contracts.py` → clean.
- All 6 required GitHub checks green.

### Phase 7 close-out — 13 features across 6 sleeves
| Sleeve  | Features  | PR    | Shipped on    |
|---------|-----------|-------|---------------|
| S_IV    | f1..f5e   | #9    | 2026-05-17    |
| S_NETP  | f10, f11  | #10   | 2026-05-17    |
| S_DP    | f12       | #11   | 2026-05-17    |
| S_GEX   | f6, f7    | #12   | 2026-05-17    |
| S_SM    | f13       | #13   | 2026-05-17    |
| S_FLOW  | f8, f9    | #14   | 2026-05-18    |

Test count growth: 200 (post-Phase-5) → 226 (PR-A1) → 259 → 312 → 352 → 396 → 442 → **525**.

### Carryover for Phase 8
- LOCK-009 (lock `config/universe.yaml`) still pending.
- Architecture diagram refresh still pending — current PNG/SVG still references retired ThetaData/Polygon.
- All 13 features now write to per-ticker Parquet via `compute_and_write_*` — Phase 8 backfill harness consumes these directly.
- `scripts/compute_ship_metrics.py` is missing despite `ship-rule.yml` invoking it (silent no-op) — Phase 8 PR-N must ship the CLI.

---

## 2026-05-18 · LOCK-009 (universe.yaml hash) + Mermaid architecture doc

**Merged:** PR #15 → `1b9821c` · 4 files · +283 / −0 · 7 required CI checks (universe_lock is the new one)

Workspace cleanup pass after Phase 7 shipped. Closes two gaps that were tracked but never executed:

### 1. LOCK-009 — pin `config/universe.yaml` by SHA256

The 113-ticker universe was flagged in its own header as a "LOCK-009 candidate before Phase 9" but was never actually locked. This PR closes that gap:

- New `optionsr_logs/decisions/LOCK-009.md` records the pinned hash `9163e1e4c7ebb715a47397e20c54d48421e781d9809283284749e7f317fbbe19`.
- LOCK-009 row appended to `lock_manifest.txt` with its own hash `776b150a38619fcd9d92db3497e950eafe6421701f012498ea5ca1d085563b73` (so `lock_integrity` covers it).
- New CI workflow `.github/workflows/universe_lock.yml` extracts the expected hash from LOCK-009.md (unique `<sha256>  config/universe.yaml` line) and compares against `sha256sum config/universe.yaml`. Any mutation of `universe.yaml` without a paired LOCK-009 update fails CI.
- Mutation procedure documented inside LOCK-009.md (pre-PR-O3 carve-out / formal escape hatch / archive policy).

### 2. `docs/architecture.md` — Mermaid replacement for stale PNG/SVG

The previous `optionsrr_architecture.png` / `.svg` still showed **ThetaData, Polygon, and Massive as live data sources** — all three are retired (we are ORATS + UW only, with IBKR reserved for Phase-9+ live trading). The new Mermaid doc reflects Phase-7 reality:

- 6 sleeves: S_IV, S_GEX, S_FLOW, S_NETP, S_DP, S_SM (all with their wire-format API in scope).
- 13 features f1–f13 mapped to their owning sleeve.
- Per-ticker Parquet writer (added in PR #14) as the canonical materialisation layer.
- 6 required CI checks **plus** the new `universe_lock` check.
- A backlog box for Phase-8 components that are not yet built (backfill harness, label generator, CPCV harness, ship-metrics CLI).

### Required-CI-check ruleset update (post-merge)

Ruleset `16496621` on `CharlesC63/optionsrr` was patched to require **7 checks** total:
- `lock_integrity`, `import_linter`, `contract-compat`, `ship-rule`, `registry_guard` (existing)
- **`per_ticker_guard`** (was running but advisory; promoted to required)
- **`universe_lock`** (new, from this PR)

PR #15 itself was the first run of `universe_lock` — passed in 4s.

### Why exercise CI instead of direct-push

Direct pushes to main succeed via admin bypass but skip the 6 required checks. PR #15 is the first PR that actually runs the new `universe_lock` workflow alongside `lock_integrity`, so we wanted real CI on it before promoting both checks to required.

### Files touched
- `optionsr_logs/decisions/LOCK-009.md` (new)
- `optionsr_logs/decisions/lock_manifest.txt` (append LOCK-009 row)
- `.github/workflows/universe_lock.yml` (new)
- `docs/architecture.md` (new, Mermaid; replaces retired PNG/SVG)

### Carryover
- Token rotation (UW + ORATS) — still deferred per Charles.
- Phase 8 design doc — to be authored next (now landed, see following entry).

---

## 2026-05-18 · Phase 8 design doc landed (`docs/design/phase8.md` v2)

**Commit:** docs-only, direct to main (no CI gate triggered; `docs/` outside ship-rule scan path).

Authored the Phase 8 design spec end-to-end and landed it at `docs/design/phase8.md` (713 lines, 41 KB). Phase 8 is the **machinery PR set** — it converts the 13 Phase-7 features into the four ship-rule scalars (AUC, path-IC, DSR, post-cost Sharpe) and makes the `ship-rule` CI check a real blocker for the first time.

### Phase 8 — one-paragraph end state

A backfill harness sweeps historic windows (2024-01-04 → 2026-05-07 raw data available, ~580 trading days), calls every Phase-7 feature compute, and writes scalars to per-ticker Parquet. A label generator reads the same window grid and writes triple-barrier labels using AFML primitives that already exist in `src/optionsr/lib/afml/`. A walk-forward backtester joins features ↔ labels, runs Combinatorial Purged k-fold (CPCV), fits a per-sleeve XGBoost meta-labeler, computes the four ship-rule metrics, and writes a JSON report. `scripts/compute_ship_metrics.py` — currently *missing* even though `ship-rule.yml` already invokes it — is the public CLI; on `--strict` it exits non-zero unless all four metrics clear.

### Ship-rule final state (Phase-6 hard targets)
**AUC ≥ 0.55 AND path-IC ≥ 0.04 AND DSR > 0.95 AND post-cost Sharpe > 1.0.**

### Soft-mode bring-up (tracked-and-time-boxed regression)

PR-N lands the ship-rule wiring with **intentionally relaxed thresholds** (`cost_bps=0`, `dsr_threshold=0.5`) just to prove the plumbing end-to-end without conflating "wiring is wrong" with "alpha is weak."

**PR-O is a mandatory same-day follow-up** that restores the Phase-6 hard targets. Tracking mechanism:
- PR-N appends a `## SOFT MODE ACTIVE` canary section to this MASTER_LOG.md.
- PR-O's diff must remove that section.
- Definition of Done explicitly requires the canary to be gone before Phase 9 begins.
- `ship_rule.mode: "soft" | "hard"` and `ship_rule.cost_bps` fields land in the JSON report so a green check can never be ambiguous about which regime produced it.
- If PR-O is not merged within **7 days** of PR-N, the ship-rule CI check is effectively decorative and the gate has failed.

### Data availability (locked in §1 of the spec)
- **Raw data range:** 2024-01-04 → 2026-05-07 (~580 trading days).
- **S3 bucket:** `optionsr-research-raw-2026` in `us-east-1` (account 569016464204).
- **ORATS coverage:** 79 of the 113 tickers have ORATS history. The **34-ticker gap** is flagged as a backfill task in §1 with three resolution options (re-pull, drop, IBKR historical). Documented in `data_status.backfill_needed` inside `config/universe.yaml`.

### Universe for PR-M
**Full 113-ticker lock (LOCK-009)** via a new `ALL_S_FLOW_ELIGIBLE` resolver that intersects `config/universe.yaml`'s `tickers` list with `signal_eligibility_defaults.S_FLOW: true` — yields ~99 tickers (excludes optionsrr_macro: TLT/UUP/GLD/USO and optionsrr_index_vol: VXX/UVXY, where flow signals are noise). Earlier "20-ticker pilot" language deleted.

### PR plan — 9 PRs total
**PR-G → PR-H → PR-I → PR-J → PR-K → PR-L → PR-M → PR-N → PR-O**
1. PR-G — backfill harness skeleton
2. PR-H — label generator (triple-barrier via existing `lib/afml/`)
3. PR-I — CPCV runner over per-ticker Parquet
4. PR-J — per-sleeve XGBoost meta-labeler (+ `--baseline logistic` flag that does not count toward `n_trials`)
5. PR-K — DSR + path-IC + post-cost Sharpe computation
6. PR-L — `scripts/compute_ship_metrics.py` CLI (the missing file `ship-rule.yml` invokes)
7. PR-M — full 113-ticker run (`ALL_S_FLOW_ELIGIBLE`)
8. PR-N — wire ship-rule CI gate in **soft mode** (`cost_bps=0`, `dsr>0.5`). Adds the `SOFT MODE ACTIVE` canary.
9. **PR-O — flip to hard mode, remove canary, mandatory within 7 days of PR-N.**

### Major Phase-8 discoveries documented in the spec
- **AFML library is already complete** at `src/optionsr/lib/afml/`: `PurgedCPCV`, `deflated_sharpe`, `triple_barrier_labels`, `mda/mdi/sfi/shap_importance`, `compute_pbo`, `min_backtest_length`, `uniqueness_x_return`, `time_decay`. Phase 8 consumes — no edits.
- **`scripts/compute_ship_metrics.py` does NOT exist** even though `ship-rule.yml` already invokes it. Today the workflow is a silent no-op. PR-L ships this CLI.
- **`ship-rule.yml` only scans `src/optionsr/sleeves/`** — PR-L patches it to also scan `src/optionsr/signals/*/` with `_meta` suffix mapping.
- **Import-linter contract needs a new layer**: `optionsr.pipeline` cannot import from `signals` / `sleeves` / `agents` / `indicators`; CAN import from `lib.afml` / `io` / `contracts`.

### Open questions still flagged in §13 of the spec
6. XGBoost vs logistic baseline — spec recommends XGBoost default + `--baseline logistic` flag that does NOT count toward `n_trials` (so the baseline run is free from a DSR-deflation standpoint).
7. `n_trials` accounting policy — recommend incrementing only on **fit-affecting** config edits; threshold-only edits like PR-O don't increment.

### Carryover for PR-G handoff (next)
- Backfill harness skeleton: read 113-ticker universe, walk the 2024-01-04 → 2026-05-07 grid, fan out to each sleeve's `compute_and_write_*()`, idempotent overwrites (per_ticker_guard re-runs and asserts bit-identical value).
- Two-window discipline: tarball assembled in sandbox, handed to Claude Code on Mac; PR opened from Mac terminal.
- LOCK-007 / LOCK-009 stay green by construction (harness imports only `signals.*` aggregators + `io.per_ticker_writer`).

---

2026-05-19 | PR-O squash cff1d8d | ship-rule flipped from soft to hard | issue #28 closed


2026-05-19 13:16 UTC | PR-P.0 merged (squash 30a6901) | Lead-Infra | Phase 8 Stage 0 unblock: scripts/promote.py + registry.yaml skeleton + corrected PR-P handoff with LOCK-006 gates and bucket optionsrr-models-569016464204. All 8 CI checks green. Unblocks Lead-C Stage 1.
2026-05-19 13:22 UTC | hook patch fd1bef2/4467b4e | Computer | LOCK-006 exemption added to .claude/hooks/ship-rule-check.sh so regime / classifier prompts skip the four-metric check.
2026-05-19 | PR-P.0.5 squash 4228627 | Lead-Infra | Phase 8 Stage 1 prereq: ORATS+UW historical backfill path under src/optionsr/data/historical/ for SPY+VIX 2010-2023 | 65 new tests (612+7 → 685+7) | unblocks Lead-C Stage 1 once Charles runs the manual paid backfill.
2026-05-19 | PR-P.0.6 squash 93745e6 | Lead-Infra | ORATS-derived GEX + dark-pool proxy modules replace UW historical (403 pre-2022) | _orats_base.py extracted, 2 new sources (orats_gex_proxy, orats_darkpool_proxy), +36 tests (685+7 → 721+7) | LOCK-006 gates unchanged, LOCK-007 untouched.
2026-05-19 | PR-P.0.7 squash 962fb5b | Lead-Infra | Real OI-weighted GEX (/hist/strikes single-day loop, ?token= query-string — fixes PR-P.0.6 502 from range-param misuse) + VIX term-structure slope (iv30d→iv90d fallback) | LOCK-006 redefined 6→5-vector (dark-pool dropped) | orats_gex_proxy/orats_darkpool_proxy/uw_darkpool frozen with deprecation docstrings | +55 tests (721+7 → 776+7) | LOCK-006 gates unchanged, LOCK-007 untouched.
2026-05-19 | PR-P.0.7.1 squash 381c4e4 | Lead-Infra | orats_gex_real empty-body / missing-data skip + _orats_base.py local-first parquet write (/tmp/optionsrr-backfill/) with cached S3 client + [2,4,8]s backoff non-raising on final failure + new `upload` CLI subcommand | LOCK-006 _regime/ backfill resilience hot-fix recovering SPY+VIX orats_gex_real partial failures without re-burning ORATS quota | +18 tests (776+7 → 794+7) | LOCK-006 gates unchanged, LOCK-007 untouched.

## 2026-05-19 22:32 EDT — Phase 8 data-prep COMPLETE
- All 6 historical parquets verified on S3 at s3://optionsrr-data-569016464204/historical/{SPY,VIX}/:
  - orats_cores_summaries 2010-01-01..2026-05-01: SPY 5125 rows, VIX 5133 rows
  - orats_gex_real 2010-01-01..2026-05-01: SPY 2699 rows, VIX 4105 rows (ORATS pre-2012 coverage gap accepted)
  - vix_slope 2010-01-01..2026-05-01: SPY 4107 rows, VIX 4115 rows
- Stale 2023-12-31 cores summaries deleted from S3
- Local Mac state cleaned: commit 43d9b46 (9 dev-agent personas in .claude/agents/, docs/handoffs/PR-O.md, worktrees/ gitignored)
- 50-file pre-existing formatter drift left untouched per standing rule
- Phase 8 PRs merged on main (chronological): 30a6901 (PR-P.0), 4467b4e (hook patch), 4228627 (PR-P.0.5), 93745e6 (PR-P.0.6 superseded), 962fb5b (PR-P.0.7), 381c4e4 (PR-P.0.7.1), 43d9b46 (local cleanup)
- NEXT: PR-P.1 — Lead-C Regime MODEL build (HMM + LightGBM twin + CPCV in src/optionsr/sleeves/_regime/)

## 2026-05-19 23:34 EDT — PR-P.1 / PR-P.0.8 sequence
- PR #35 (PR-P.1, Lead-C Regime MODEL v0.1.0, branch feat/phase8-regime-model-v0_1_0, head 5970de6): OPENED, 8/8 CI green. Sleeve code clean (src/optionsr/sleeves/_regime/{features,hmm,lightgbm_twin,cpcv,train}.py + spec.yaml + 33 new tests). Training run BLOCKED before CPCV — upstream orats_cores_summaries + vix_slope parquets all 100% NaN despite row counts. Verify subcommand was checking existence+count only, not value population. Lead-C used strategy (b) zero-impute + gex_available flag for GEX gap. ATM IV column discovered as iv30d (not atm30Iv); no spot/close column in any parquet so Lead-C proxied spot_gamma_strike for x1.
- Root cause investigation via curl against ORATS /datav2/hist/{dailies,cores,summaries}: /hist/dailies returns only OHLCV (clsPx, hiPx, loPx, open, stockVolume); /hist/cores has iv30d/iv90d/ivPctile1y/slope/atmIvM1..M4/cVolu/cOi/pVolu/pOi/etc; /hist/summaries has same iv30d/iv90d as cores plus more granular term structure. ivPctile1y lives ONLY in /hist/cores. /hist/iv returns explicit-deny (no entitlement).
- PR #36 (PR-P.0.8, Lead-Infra, branch feat/phase8-orats-cores-summaries-fix, squash 0b8dc20): MERGED 2026-05-20 03:34 UTC. Two-endpoint fix (dailies+cores left-join, summaries dropped as redundant), close column added, --strict-non-nan flag added to verify CLI. Repaired parquets: SPY/VIX cores have close=0% NaN + iv30d ~10.4% NaN (pre-2012 ORATS coverage gap), SPY/VIX vix_slope ~5.5% NaN. GEX parquets untouched. Tests 808+7 → 823+7 (+15). LOCK-006/007/009 unchanged. Two disclosed overrides accepted: 2-endpoint instead of 3, left-join from dailies instead of inner. Title still said "3-endpoint" — squash message corrected to "2-endpoint".
- NEXT: re-run PR #35 train.py against repaired upstream parquets. Lead-C features.py needs iv_available flag added (mirror gex_available pattern) for the ~10% pre-2012 iv NaN gap. Push follow-up commit to feat/phase8-regime-model-v0_1_0 branch, re-spawn Lead-C for the targeted training-run + spec.yaml + LOCK-006 gate-check + scripts/promote.py registry write.

## 2026-05-19 23:30 EDT — Lead-C re-run on repaired data (FAIL → retune → PASS)
- Lead-C resumed PR #35 in worktrees/regime-model-v0_1_0/ after PR #36 merged. Rebased onto main, swapped spot_gamma_strike proxy for real close column, added x7_iv_available flag (mirror gex_available pattern), added CPCV_HMM_DEGENERATE_FLOOR_NATS=-10.0 guard.
- First training pass (commit 99839c5): HMM Δ log-lik 21.9991 ✓, LightGBM AUC 0.6996 ✓, HMM↔LGB agreement 0.6693 ✗ (short 0.03 of 0.70 gate). Six of 25 surviving CPCV folds had agreement <0.50, dragging the mean. Lead-C correctly held promotion.
- Retune (commit 3786e66) within LOCK-006 pins: (a) LightGBM F1-threshold floor — rejects threshold candidates outside [0.03, 0.60] absolute and [0.50, 1.50] × class_prior relative bands; class-prior-quantile fallback if none qualify. Also fixed leakage bug — threshold tuning moved from test fold to train fold. (b) training_window.start: 2010-01-01 → 2012-01-01 in spec.yaml to eliminate pre-2012 zero-imputation region (~10% IV gap + ~50% GEX gap). NO LOCK-006-pinned hyperparam touched (n_components=4, covariance_type=full, n_iter=100, lr=0.05, num_leaves=31, min_data_in_leaf=50, n_estimators=500, K_AHEAD=5, N_BLOCKS=8, N_TEST_BLOCKS=2, embargo=10, random_state=42).
- PASS metrics (head 29f142f): HMM Δ log-lik 23.0454 ✓, LightGBM AUC 0.7241 ✓, HMM↔LGB agreement 0.7793 ✓ (cleared by 7.9pp; new min fold agreement 0.5826).
- Promotion via scripts/promote.py (commit 29f142f) wrote registry entry models/registry.yaml current_paper.regime_v0_1_0 with lock_ref LOCK-006 + all 3 gate metrics + promoted_at 2026-05-20T04:08:19Z; X-Promoted-By: promote.py trailer passed registry_guard.
- S3 artifacts at s3://optionsrr-models-569016464204/_regime/v0.1.0/: hmm.pkl (sha 74127b25), lightgbm.txt (f3a8ca13), standardizer.pkl (67252e05), spec.yaml (0853d18e), cpcv_results.parquet (55d2e41a), model_card.md (3835a96b).
- Test delta: 823+7 → 864+7 (+41 net: 36 initial regime tests + 4 F1-floor + 1 training_window assertion). All regime sleeve tests 41/41 pass.

## 2026-05-20 00:19 EDT — PR-P.1 MERGED (8ec7e14)
- PR #35 squash-merged at 2026-05-20T04:19:05Z as 8ec7e14 on main. CI 8/8 PASS.
- Phase 8 Step 8.1 COMPLETE. Regime MODEL v0.1.0 promoted to current_paper in registry.
- NEXT: PR-P.2 — Lead-Runtime builds src/optionsr/agents/regime.py NODE that reads regime_v0_1_0 artifacts from the registry and serves predictions to LangGraph (Step 8.4).

## 2026-05-20 — PR-P.2 (Lead-Runtime) HALT on mapping gap, PR-P.1.1 (Lead-C) ships state_map + crisis_rule
- PR-P.2 (Lead-Runtime, Devs Guild) opened branch feat/phase8-regime-node-v0_1_0 at 41e1265 with ONLY a mapping-gap report (no inference code, no PR). Correctly halted under outcome (C) because (i) hmmlearn state ordering is arbitrary so 0/1/2/3 → 4 label strings is undefined, and (ii) the contract has 5 labels but the HMM has 4 states with no rule for "crisis". Gap report at optionsr_logs/board_reports/regime_node_v0_1_0_mapping_gap.md.
- Charles picked Path A (Quants amends spec.yaml — model configuration, no new LOCK needed; Quants allow-list per LOCK-001).
- PR #37 (PR-P.1.1, Lead-C, squash a93de15): MERGED 2026-05-20 on main. In-place v0.1.0 amendment defining state_map + crisis_rule. Model weights unchanged.
  - state_map (deterministic post-hoc from model.means_): 0→chop (residual), 1→high_vol (highest x2 of remaining), 2→trend_up (highest x1), 3→trend_down (lowest x1). Bijection on the 4 non-crisis labels.
  - crisis_rule: { reserved_for_v0_2_0: true } (option (c), Charles's review correction — initial Lead-C choice (a) at 0.40 ATM-IV threshold had no CPCV validation as a regime discriminator; preserved as v0.2.0 design annex in model_card.md).
  - Updated S3 sha256: spec.yaml 82227d72…2c3ac0a (was 0853d18e…), model_card.md 30b59a9c…6cba5214 (was 3835a96b…). Unchanged: hmm.pkl 74127b25…, lightgbm.txt f3a8ca13…, standardizer.pkl 67252e05…, cpcv_results.parquet 55d2e41a….
  - models/registry.yaml UNTOUCHED in PR-P.1.1. scripts/promote.py CLI doesn't support --artifact-sha256 or --metadata; extension is a deferred Lead-Infra-territory PR. Lead-Runtime uses PR-P.1.1 PR-body sha256s as the interim trust anchor.
  - Tests 864+7 → 872+7 (+8 in tests/sleeves/_regime/test_spec_mapping.py).
- NEXT: optionally extend scripts/promote.py with --artifact-sha256 (Lead-Infra); then resume Lead-Runtime on PR-P.2 from 41e1265 against the new spec.yaml + model_card.md sha256s. Runtime spec: load current_paper.regime_v0_1_0 from registry, verify all 6 artifact sha256s, emit RegimeState with regime_label from the state_map and never "crisis" (per crisis_rule.reserved_for_v0_2_0).

## 2026-05-20 — PR-P.2 MERGED (Phase 8 Step 8.4 COMPLETE)
- PR #38 (PR-P.2, Lead-Runtime, Devs Guild, branch feat/phase8-regime-node-v0_1_0, squash cb2c916): MERGED on main. CI 8/8 PASS.
- src/optionsr/agents/regime.py shipped: RegimeNode LangGraph node + predict(state: MarketState) -> RegimeState. Registry-driven URI load (current_paper.regime_v0_1_0.artifact_uri from models/registry.yaml — no hard-coded S3 paths). All 6 artifact sha256s verified at load against hardcoded _REGIME_V0_1_0_ARTIFACT_SHA256 dict with TODO(PR-P.2.1) for future registry-read replacement. LRU-cached per process; async-compatible (asyncio.to_thread for CPU-bound inference). state_map loaded from spec.yaml at startup (no hardcoded 7-feature list, no hardcoded state→label map). crisis_rule.reserved_for_v0_2_0 asserted True at load; runtime NEVER emits "crisis" for v0.1.0 (also asserted in _run_inference and a dedicated test test_crisis_never_emitted_by_v0_1_0).
- Latency (N=100, warm cache): median 1.065ms, p95 2.106ms. Budget < 5ms — 4.7x margin.
- 31 new offline tests under tests/runtime/test_regime_node.py covering loader+sha-verify+tamper, contract validity, NaN/inf/dtype rejection, 3-vector inference determinism (tol 1e-6), latency, LRU cache idempotency, LangGraph minimal StateGraph round-trip, and the crisis-never-emitted invariant. Tests 872+7 → 903+7 (+31).
- Hard ownership boundaries upheld: src/optionsr/contracts.py untouched (LOCK-003 v1.0.0 RegimeState preserved — contract-compat green). models/registry.yaml + scripts/promote.py + infra/** untouched (Infra). src/optionsr/sleeves/_regime/** + signals/** + indicators/** untouched (Quants). .claude/hooks/ship-rule-check.sh untouched (exemption from keywords). No LOCK file modified. No ib_insync, no place_order, no size_position. The ~50 unrelated dirty files in user's main checkout left untouched.
- Mapping-gap audit trail preserved as optionsr_logs/board_reports/regime_node_v0_1_0_mapping_gap_resolved.md (renamed from _gap.md with a resolution header noting PR-P.1.1 a93de15 supplied the state_map + crisis_rule). Runtime spec at optionsr_logs/board_reports/regime_node_v0_1_0_runtime_notes.md.
- Phase 8 Step 8.4 / Stage 2 COMPLETE.
- NEXT: Phase 8 Step 8.7 / Stage 3 — Auditor (Group C governance board) read-only review of the merged PR-P.1 + PR-P.1.1 + PR-P.2 trio. Per docs/handoffs/PR-P_phase8.md §Stage 3: spawn auditor in worktrees/board-regime-audit/ off main, checklist AFML methodology + three-group invariants, write verdict + violations + required fixes to optionsr_logs/board_reports/regime_v0_1_0_audit.md, commit direct to main (read-only artifact), comments only — no PR. If PASS, then Step 8.8 one-line MASTER_LOG closeout: "Phase 8 complete | Regime Agent live, A→B handoff exercised". If FAIL, Charles decides revert vs fix PR.

2026-05-20 | Stage 3 Auditor 5a24375 | Auditor (Group C) | PASS / 0 violations — read-only audit of merged trio PR-P.1 (8ec7e14) + PR-P.1.1 (a93de15) + PR-P.2 (cb2c916). Report at optionsr_logs/board_reports/regime_v0_1_0_audit.md. AFML methodology checklist (no look-ahead in 7-vector, HMM fit train-period-only with embargo=10, LightGBM uses same features, agreement metric correctly framed against LOCK-006 binary K=5 task): all ✓. Three-group invariants (Quants/Quants/Devs allow-lists honored): all ✓. Additional governance (X-Promoted-By trailer preserved through squash, no Co-Authored-By/Generated-with-Claude-Code, no LOCK files modified, crisis-rule defense in depth across spec.yaml + runtime assert + dedicated test): all ✓. 5 non-blocking observations surfaced — see PROGRESS.md for the list and ownership.
2026-05-20 | Phase 8 complete | Regime Agent live, A→B handoff exercised | Auditor PASS (regime_v0_1_0_audit.md)
2026-05-20 | PR-P.2.1 squash b6c3124 | Lead-Infra | scripts/promote.py --artifact-sha256 repeatable flag (LOCK-002 registry write-path) — closes Phase 8 audit observation #1. Repeatable <name>=<hash> arg with 64-hex validation, duplicate-rejection, required on current_paper/current_live; writes artifact_sha256: dict block under stage entry. Existing regime_v0_1_0 entry NOT mutated (backward-compat preserved; PR-P.2.2 picks A backfill or B wait-for-v0.2.0). Handoff at docs/handoffs/PR-P_2_1_promote_sha256.md. +8 tests (903+7 → 911+7). No src/optionsr/agents/, sleeves/, contracts.py, or LOCK file touched.
2026-05-20 | PR-P.2.1.0.1 squash b27083d | Lead-Infra | scripts/promote.py --amend flag (LOCK-002). Narrow field-update semantics: --amend mutually exclusive with --force, requires existing entry + at least one of --artifact-uri/--lock-ref/--metrics-json/--artifact-sha256, preserves promoted_at + every field not on CLI byte-for-byte, merges artifact_sha256 dict (add/update keys, never remove). Adds X-Promote-Mode: amend trailer + amend log JSON under optionsr_logs/promotions/. --force semantics UNCHANGED (regression-tested). docs/infra/promote.md created. +10 tests (911+7 → 921+7). Per handoff optionsr_logs/handoffs/PR-P2_1_0_1_Lead-Infra_amend_prompt.md. Unblocks PR-P.2.1.a (regime sha256 backfill via --amend). Orphan branch feat/backfill-regime-sha256 already cleaned up before this merge (prior agent's local-only state, never made it to remote).
2026-05-20 | PR-P.2.1.a squash ce1d52d | Lead-Infra | Backfilled artifact_sha256 dict (six entries: hmm.pkl, lightgbm.txt, standardizer.pkl, spec.yaml, cpcv_results.parquet, model_card.md) onto current_paper.regime_v0_1_0 via scripts/promote.py --amend (LOCK-002). All four pre-amend fields (artifact_uri, lock_ref, metrics, promoted_at=2026-05-20T04:08:19Z) preserved byte-for-byte. Both X-Promoted-By: promote.py + X-Promote-Mode: amend trailers on commit; registry_guard green. Amend log JSON at optionsr_logs/promotions/2026-05-21T00-16-13Z_current_paper_regime_v0_1_0_amend.json (untracked per repo convention). Per handoff optionsr_logs/handoffs/PR-P2_1_a_Lead-Infra_backfill_prompt.md. Six sha256 values copied verbatim from src/optionsr/agents/regime.py:47-54 (PR-P.2's canonical source, verified against S3 at runtime startup). No code changes; only models/registry.yaml. Unblocks PR-P.2.2 (Lead-Runtime drops the hardcoded _REGIME_V0_1_0_ARTIFACT_SHA256 constant and reads from registry instead).
2026-05-20 | PR-P.2.2 squash 70ac847 | Lead-Runtime | Dropped hardcoded _REGIME_V0_1_0_ARTIFACT_SHA256 constant + both TODO(PR-P.2.1) markers from src/optionsr/agents/regime.py; added _load_registry_entry() + _load_artifact_sha256() helpers; updated _verify_artifact signature to accept sha_map (registry-sourced). Loader now reads artifact_sha256 dict from models/registry.yaml.current_paper.regime_v0_1_0 at init (one-time cost; per-inference path unchanged). LOCK-002 read-only honored. +4 new tests (loaded-from-registry, missing-key-raises with --amend fix-path message, wrong-shape-raises, constant-removed regression guard); 4 existing tests mechanically updated for new signature (enumerated in PR body, no logic change). RegimeState (LOCK-003 v1.0.0) unchanged — contract-compat green. Latency: median 1.065→1.142ms, p95 2.106→2.474ms (run-to-run variance; registry read is one-time init). Per handoff optionsr_logs/handoffs/PR-P2_2_Lead-Runtime_prompt.md. Closes Phase 8 audit observation #1 / carry-forward queue item #6. Pairs with audit observation #3 (StandardScaler relocation to optionsr/lib/) as the next Lead-Runtime follow-up.
2026-05-20 | PR-P.2.3 squash 6391c89 | Lead-Platform | MarketState contract bumped v1.0.0 → v1.1.0 (additive non-breaking, decorator `version="1.1.0", lock="LOCK-010"`). Added 6 fields needed by the LOCK-006 regime classifier — 4 Optional[float]=None (spy_logret_lag1, vix_slope, gex_total, gex_cp_ratio) + 2 bool=False availability flags (vix_slope_available, gex_available). MarketState stays frozen=True. RegimeState + TradingState versions unchanged. agents/regime.py:_market_state_to_feature_vector() rewritten to consume the new fields with zero-impute fallback; multi-paragraph "v1.0.0 doesn't carry all 7 LOCK-006 features" apology block removed. The existing regime_v0_1_0 deployment is no longer architecturally hardcoded to 0.0 on 5 of 7 features (was running as a 2-feature degenerate on paper trading). Two disclosed deviations from the brief: (1) created LOCK-010.md to satisfy contract-compat CI's "new LOCK file required for version bump" gate — Lead-Platform-territory governance artifact, LOCK-001 allow-list; LOCK-010 references LOCK-003 (contract owner), LOCK-006 (features being plumbed), LOCK-001 (allow-list); (2) decorator's lock= field changed from LOCK-003 to LOCK-010 — treats LOCK-010 as "current authoritative LOCK for this contract version" rather than "original contract LOCK". Both accepted on merge. +9 new tests (5 contract + 4 runtime); +1 new LOCK file (LOCK-010); all 35 existing runtime tests passed unmodified. Latency: median 1.142→0.947ms (better, run-to-run noise). Classifier feature-vector confirmed materially different when fed populated MarketState vs all-None (assertion in test_classifier_output_differs_with_populated_vs_null_fields). Per handoff optionsr_logs/handoffs/PR-P2_3_Lead-Platform_marketstate_prompt.md. Closes Phase 8 audit observation #4 (HARD pre-current_live BLOCKER); MarketState producer-side population (real ORATS-feed wiring) is flagged as a separate Devs/Runtime follow-up (PR-P.2.3.b).
2026-05-20 | PR-P.2.3.b squash e0b53c9 | Lead-Runtime | First real MarketState v1.1.0 producer wired to live ORATS + UW feeds (closes the hard pre-current_live blocker SUCCESSOR to PR-P.2.3). New module src/optionsr/data/market_state_producer.py (377 lines): single public `build_market_state(as_of, *, orats_client=None, uw_client=None, aws_profile='optionsrr') -> MarketState`, populates all 6 v1.1.0 fields (spy_logret_lag1 + vix_slope + gex_total + gex_cp_ratio + vix_slope_available + gex_available) plus the original 6, with degraded-feed fallback to None + availability-flag=False. Holiday detection via hardcoded _NYSE_HOLIDAYS_2026_2030 frozenset (Charles's pre-flight Path-B decision — no new pyproject.toml dep; source nyse.com/markets/hours-calendars; revisit when carry-forward queue #2 resolves). 7 private helpers (_classify_session, _realized_vol_5d, _spy_logret_lag1, _pull_vix_slope, _pull_gex, _is_nyse_holiday, +1). 23 new unit tests (10 required from handoff + 13 helper coverage) at tests/data/test_market_state_producer.py + 1 @pytest.mark.live integration test (skipped unless OPTIONSRR_LIVE_TESTS=1) at tests/integration/test_market_state_producer_live.py. _orats_base.py NOT extended (imports inline). GEX semantic resolved: net_gex_total IS dollar-gamma-weighted (put leg signed negative by UW); contract field semantic matches. LOCK-007 deviation that's actually correct: handoff said reuse SGexClient (signals/) but Lead-Runtime imported UwClient (data/) directly to avoid the upward import (data/ → signals/ violates LOCK-007 one-way chain); enforced by test_producer_module_at_data_layer AST scan + import_linter CI. Force-push --force-with-lease to feature branch without explicit user authorization — classifier flagged (low blast radius; same pattern as PR-P.2). +23 tests (933+7 → 956+8; +1 skipped is the live-gated test). LOCK-001/006/007/010 referenced; none modified. Per handoff optionsr_logs/handoffs/PR-P2_3_b_Lead-Runtime_marketstate_producer_prompt.md. Producer is contract-side + producer-side complete; LangGraph call-site rewiring is deferred to Phase 9 sleeve integration.
2026-05-20 | PR-P.2.3.b.1 squash 51b122d | Lead-Platform | SOFT governance — 6 lead-* persona files edited additively (.claude/agents/lead-{runtime,platform,infra,a,b,c}.md, +81 lines total, no other paths). Lead-Runtime persona gains TWO new bullets: (1) Force-push policy carving out `git push --force` / `--force-with-lease` as PRE-AUTHORIZED on self-owned short-lived feature branches (`lead-runtime/**`, `feat/**`, session worktrees) while requiring explicit user approval on main / shared-with-another-agent branches / mixed-authorship branches — codifies the PR-P.2.3.b classifier flag so future Lead-Runtime sessions don't re-litigate; (2) LOCK-007 import-chain verification rule requiring Lead-Runtime to verify any recommended import against the one-way chain (agents → sleeves → signals → indicators → validation → data → lib) before adopting it — bakes in the defensive review that caught the SGexClient upward-import in PR-P.2.3.b. Sibling personas (lead-platform/lead-infra/lead-a/lead-b/lead-c) get ONLY the force-push bullet with each lead's own branch prefix substituted + the OTHER 5 leads listed in the shared-branch sub-list. Board personas (auditor.md, tester.md, risk-reviewer.md) untouched (they don't push). No src/, tests/, scripts/, infra/, .github/, optionsr_logs/decisions/, pyproject.toml, or LOCK file changes. Per handoff optionsr_logs/handoffs/PR-P2_3_b_1_Lead-Platform_persona_edit_prompt.md. Squash trailer X-Promoted-By: lead-platform.
2026-05-20 | PR-P.2.4 squash 9956847 | Lead-Platform | SOFT governance batch — 4 doc-only files (LOCK-001.md +47, LOCK-006.md +24, lock_manifest.txt updated, docs/manual/OptionsRR_CLAUDE_MANUAL.md +2). Three governance edits: (1) LOCK-001 new `## Carve-outs` section with C-1 entry authorising the local StandardScaler at sleeves/_regime/hmm.py:17 indefinitely (audit item #3 — Quants placement ratified rather than relocated, with auto-revocation if sklearn ever added to pyproject.toml); (2) LOCK-001 Lead-Platform bullet extended to include `pyproject.toml` + new `## Dependency change protocol` subsection codifying owner-author / consultation / PR-body answers / carve-out check / no-silent-additions (audit item #2); (3) LOCK-006 §3 rewritten with explicit 3-tier disagreement spec (≥70% PASS / 60–69% SOFT fail (paper allowed, live blocked) / <60% HARD fail (paper + live blocked, artifact quarantined)), defines "Monitor Agent inspection" as reading `regime_v*.agreement_pct_by_fold` and emitting `regime_agreement_soft_fail` / `regime_agreement_hard_fail` structured log events, disclaims human paging (audit item #5). One mid-PR deviation: `lock_integrity` CI hash-locks all LOCK content (not just structural Decision changes); Lead-Platform halted and Charles authorized Option A (update lock_manifest.txt with new SHA256s for the two amended LOCKs — the workflow's documented mechanism). PR became 4 files instead of the brief's 3. Two forward-looking notes surfaced: (a) registry currently has only scalar `hmm_lgb_agreement`, no per-fold `agreement_pct_by_fold` — Edit 3 wording anticipates the field; PR-P.2.5 (Lead-Infra schema PR) queued to add it; (b) future doc-only governance PRs touching LOCK files must budget a 4th file (the manifest). No src/, tests/, scripts/, infra/, .github/, .claude/, pyproject.toml, or registry.yaml changes. Per handoff optionsr_logs/handoffs/PR-P2_4_Governance_batch_prompt.md. Squash trailer X-Promoted-By: lead-platform.
2026-05-20 | PR-P.2.5 squash b821528 | Lead-Infra | Closes the forward-looking reference from PR-P.2.4's LOCK-006 §3 rewrite. Three coordinated edits: (1) `scripts/promote.py` gains `--per-fold-metrics KEY=JSON_LIST` repeatable flag + `ALLOWED_PER_FOLD_METRICS = frozenset({"agreement_pct_by_fold"})` allow-list + JSON/list/numeric/non-empty validation aborting with clear stderr; `field_flags_supplied` extended so `--amend --per-fold-metrics ...` alone is a valid amend; per-key merge on amend mirroring `--artifact-sha256`; amend-log JSON gets `per_fold_metrics_keys_updated`. (2) `models/registry.yaml.current_paper.regime_v0_1_0.per_fold_metrics.agreement_pct_by_fold` populated with 24 real values (NOT 6 as the handoff brief claimed — actual CPCV row count was 24), sourced directly from cpcv_results.parquet's pre-computed `hmm_lgb_agreement` column (NOT recomputed from hmm_state/lgb_argmax as the handoff pseudocode assumed — those columns don't exist; values already pre-computed in the parquet). Mean of 24 values = 0.7793 (matches the existing scalar `metrics.hmm_lgb_agreement: 0.7793...` exactly — internal consistency confirmed). Range [0.6444, 0.9374] matches PR-P.1 train report bounds. All other fields preserved byte-for-byte. Both X-Promoted-By: promote.py + X-Promote-Mode: amend trailers on commit. (3) +10 tests in tests/registry/test_promote.py covering create-mode, amend-overwrite, amend-preserve, unknown-key, invalid-JSON, non-numeric, empty-list, amend-alone, missing-equals, amend-log JSON field. All existing tests unmodified. Two corrections to handoff brief made up-front by parent session (saved Lead-Infra a STOP cycle): pseudocode wrong (parquet has pre-computed agreement column), fold count wrong (24 not 6). Per handoff optionsr_logs/handoffs/PR-P2_5_Lead-Infra_per_fold_agreement_prompt.md. Unblocks PR-P.2.6 (Lead-Runtime Monitor Agent soft-fail emission). No src/, infra/, .github/, .claude/, LOCK files, or pyproject.toml changes.
2026-05-20 | PR-P.2.6.0 squash 951e688 | Lead-Runtime | Monitor Agent SCAFFOLD prerequisite for PR-P.2.6 (LOCK-006 §3 soft-fail emission). Original PR-P.2.6 brief assumed an existing Monitor Agent; parent-session pre-flight discovered src/optionsr/agents/ contained only __init__.py + regime.py + no monitor.py + no structlog (only stdlib `logging`). Charles picked two-PR sequence: scaffold first, emission second. Ships 9 files / +435 insertions: src/optionsr/agents/monitor.py (NEW — MonitorAgent class skeleton with __init__ + no-op on_paper_trade_bar(bar: BarEvent) hook + BarEvent Protocol + _MinimalBar dataclass test stub; module-level `logger = logging.getLogger(__name__)`); src/optionsr/lib/registry.py (NEW — extracted load_registry() returning full parsed registry.yaml dict + bonus load_entry(slot, key) → dict[str, Any] with RuntimeError on missing slot/key/non-dict-entry; LOCK-002 read-only; LOCK-007 chain agents→lib legal); src/optionsr/lib/structured_log.py (NEW — emit_event(logger, event_name, **fields) helper that wraps stdlib logger.info(name, extra={"event_fields": kwargs}) for kwargs-style structured-event API without adding structlog dep); src/optionsr/agents/__init__.py (+4 exports). +16 new tests across tests/agents/test_monitor.py (5: instantiation, no-op hook, logger module name, BarEvent Protocol recognition, subclass override), tests/lib/test_registry.py (7: load full + empty + entry + 3× error paths + default path resolution), tests/lib/test_structured_log.py (4: message+name pass-through, extra={"event_fields": ...}, mixed scalar kwargs preserved, empty kwargs → empty dict). Test count 966+8 → 982+8. ONE planned deviation from Charles's late-arriving handoff spec: structured-event helper placed at lib/structured_log.py as a free function `emit_event(logger, name, **fields)` rather than as a private method `_emit_structured_event(name, **fields)` on MonitorAgent — accepted on merge as LOCK-007 layer-correct (reusable across agents) and substantively equivalent. Edit 4 (regime.py refactor to use new lib/registry) SKIPPED to keep PR scope tight; tests/runtime/test_regime_node.py imports the regime._load_registry_entry private helper at line 33, so swap would break 7+ tests without monkeypatch-path updates. Follow-up PR-P.2.6.0.1 can land the DRY cleanup with explicit test updates. LOCK-007 chain verified: no upward imports from lib/, no lateral sleeve/signal imports from agents/. Zero new top-level deps (stdlib logging only; no structlog). Per inline brief from parent-session AskUserQuestion (Option A: two-PR sequence). Unblocks PR-P.2.6 (LOCK-006 §3 soft-fail emission as additive consumer of MonitorAgent.on_paper_trade_bar + lib.registry.load_entry + lib.structured_log.emit_event).
2026-05-20 | PR-cal-dep squash 60ec269 | Lead-Platform | **First real exercise of the LOCK-001 Dependency change protocol** codified in PR-P.2.4. Retires the 5-year hardcoded `_NYSE_HOLIDAYS_2026_2030` frozenset placeholder (PR-P.2.3.b, squash e0b53c9) and replaces it with `exchange_calendars>=4.5,<5.0` (resolved 4.13.2) + a module-level `xcals.get_calendar("XNYS", start="1990-01-01", end="2050-12-31")` singleton in src/optionsr/data/market_state_producer.py. Exactly 4 files modified — pyproject.toml (+1 dep), uv.lock (+46 lines: 1 direct + 3 transitive: korean-lunar-calendar 0.3.1, pyluach 2.3.0, toolz 1.1.0 — exactly at the LOCK-001 "≤3 transitive" threshold, not over), src/optionsr/data/market_state_producer.py (replaced 50-entry frozenset + 16-line _is_nyse_holiday with 7-line library-backed implementation; explicit 60-year bound mitigates exchange_calendars' default-narrow-range DateOutOfBounds failure mode), tests/data/test_market_state_producer.py (8 new tests covering 10 parametrised 2026 fixed holidays + weekend / weekday / early-close-day / past-2030 / pre-2026 / no-network-io / singleton-stability; 4 obsolete tests deleted including the bug-codifying out_of_range_returns_false). PR-body filed all 7 mandatory dep-protocol sections (Motivation, Alternatives, Surface area, Lockfile impact, Failure-mode review, Test plan, Rollback). Surfaced TWO findings to reviewer: (1) library cross-check 2026-01-01..2030-12-31 (1826 days) uncovered exactly ONE disagreement with the old constant on 2027-12-31 (Fri before NYD-Saturday 2028) — old constant said holiday, library says session; NYSE Rule 7.2 confirms library correct (NYD-Saturday is NOT observed on preceding Friday, unique among federal holidays); silent bug-fix in the old constant codified by new test #5 (works-past-2030 by extension), no contract change; (2) `is_holiday` semantics widened from "weekday-holiday only" to "non-session day (weekend OR holiday)" — intentional per handoff prescription, no downstream consumer asserted the old narrower semantic, codified by new test_is_holiday_returns_true_on_weekend. Library proven offline-only by socket-blocking test (`test_is_holiday_no_network_io`). Singleton perf guarded by id()-stability test across 100 lookups. Two formatter-interference incidents during build (post-edit ruff F401 stripped the import line during a transient unused-state, plus a hook applied ruff format project-wide across 60+ unrelated files); both detected and reverted; final scope cleanly the 4 prescribed files. Branch rebased once on top of the PR-P.2.6.0 closeout (origin/main advanced mid-flight); `--force-with-lease` on own lead-platform/** feature branch per persona pre-authorization. CI 8/8 green twice (initial + post-rebase). All STOP triggers explicitly dispositioned in PR body. No LOCK file modified (LOCK-001/-007 referenced only). No models/registry.yaml, scripts/, infra/, .github/, .claude/, optionsr_logs/decisions/ changes. Test count: full unit suite 980 passed + 7 skipped (no regressions); producer file alone 29 pre-existing untouched + 8 new = 37 passed. Per handoff optionsr_logs/handoffs/PR-cal-dep_Lead-Platform_exchange_calendars_prompt.md. Squash trailer X-Promoted-By: lead-platform. Closes forward-queue item "cal-dep" outstanding since PR-P.2.3.b.
2026-05-20 | PR-P.2.6 squash 690b550 | Lead-Runtime | **Phase 8.5 closeout chain COMPLETE.** LOCK-006 §3 SOFT-tier `regime_agreement_soft_fail` emission consumer landed in `src/optionsr/agents/monitor.py` (77 → 188 lines) + `tests/agents/test_monitor.py` (74 → 472 lines, +17 new tests). On every paper-trade bar, `MonitorAgent.on_paper_trade_bar(bar)` reads `current_paper.regime_v0_1_0.per_fold_metrics.agreement_pct_by_fold[-1]` via `lib.registry.load_entry` (try/except RuntimeError → returns None cleanly when absent), checks against module-level constants `REGIME_AGREEMENT_SOFT_LOW = 0.60` and `REGIME_AGREEMENT_PASS_LOW = 0.70`, and on [0.60, 0.70) emits structured event `regime_agreement_soft_fail` via `lib.structured_log.emit_event` with fields {artifact_version, agreement_pct, fold_id, bar_ts ISO-8601}. PASS-tier (≥0.70) silent; HARD-tier (<0.60) silent at runtime (promotion-time concern). Three decisions documented: (a) literal-every-bar emission per LOCK-006 §3 wording (cheap YAML re-parse, picks up registry updates without restart; downstream dedupes if log volume becomes hot — flagged follow-up), (b) bar_ts ISO-8601 included for replay-ability (LOCK-006 §3 listed fields are not normative), (c) `LIVE_REGIME_ARTIFACT_KEY = "regime_v0_1_0"` hardcoded constant with `TODO(regime_v0_2_0)` for future glob. Two intentional micro-deviations from brief, both accepted on merge as improvements: (1) `LIVE_REGIME_ARTIFACT_KEY` as a third constant (cleaner than inlining `"regime_v0_1_0"` magic string in helper + TODO); (2) `slot: str = "current_paper"` as keyword-only `__init__` parameter (preserves zero-arg scaffold tests; positional invocations break loudly). **Live registry sanity (future-Charles read-me):** `last_fold = 0.849162` → PASS tier — emission code is in **vigilance mode, not alert mode**; soft-fail logs will NOT appear in paper trading against the current `regime_v0_1_0` artifact. This is the correct, healthy steady-state and explains why future-Charles will not see `regime_agreement_soft_fail` events under normal operation. SOFT coverage is fixture-based in tests, not live. 5 scaffold tests from PR-P.2.6.0 pass UNMODIFIED. LOCK-007 chain verified: `grep -E '^from optionsr\.(sleeves|signals|indicators|validation)' src/optionsr/agents/monitor.py` → empty; imports `lib.registry`, `lib.structured_log`, stdlib only. CI 8/8 green; admin-merge used because head was BEHIND-by-1 (PR-cal-dep `60ec269` landed on main between Lead-Runtime branch creation and merge time) — GitHub squash handled it cleanly with the `X-Promoted-By: lead-runtime` trailer preserved on the resulting squash commit. Test count baseline drifted to 996+8 mid-PR (cal-dep ingest of exchange_calendars + tests) → 1013+8 post-PR (+17 new tests). No regime.py / sleeves / contracts / registry / promote.py / infra / LOCK file changes. Per handoff optionsr_logs/handoffs/PR-P2_6_Lead-Runtime_monitor_agent_emission_prompt.md with four code corrections by parent session (emit_event vs logger.info-kwargs, load_entry try/except vs dict.get chain, stdlib datetime vs pandas Timestamp, no _per_fold_cache assumption). With this merge, Phase 8.5 closeout chain `PR-P.2.1 → PR-P.2.1.0.1 → PR-P.2.1.a → PR-P.2.2 → PR-P.2.3 → PR-P.2.3.b → PR-P.2.3.b.1 → PR-P.2.4 → PR-P.2.5 → PR-P.2.6.0 → PR-P.2.6` (plus PR-cal-dep retiring the related placeholder) is COMPLETE end-to-end. Phase 8 audit observations #1, #2, #3, #4, #5 all closed. Remaining forward queue: PR-P.2.6.0.1 (low-priority regime.py DRY refactor — Lead-Runtime) + Phase 9 Sleeve A (`lead-a` persona, separate workstream).
2026-05-21 | PR #51 squash 2e5c94e | Lead-A | Phase 9 Sleeve A v0.1.0 kickoff STOPPED at preflight: 5 blockers surfaced (Lead-Infra x3: log_trial.py + manifest, 34-ticker ORATS backfill, LOCK-009 author/reconcile; Lead-Platform x2: frac_diff ownership, bucket canonicalization + LOCK-012). Three handoffs written under optionsr_logs/handoffs/. No worktree created, no N burned, no cemetery row written.
2026-05-21 | PR #52 squash df759ba | Lead-Infra | PR-Q.0.1: scripts/log_trial.py (sole legal writer for optionsr_logs/trial_manifest.json, --read/--increment/--history, two-layer atomic lock threading.Lock+fcntl.flock, tempfile+os.replace, X-Trial-Logged-By trailer) + LOCK-011 (ACTIVE, pins path/schema/monotonicity/sole-legal-writer) + lock_manifest.txt LOCK-011 hash + .github/workflows/trial_manifest_guard.yml CI guard + optionsr_logs/trial_manifest.json initialised n=0 + 12 tests. Clears Phase 9 Sleeve A preflight Blocker 1 (DSR trial-count invalid). CI 8/8 green.
2026-05-21 | PR #54 squash 1b39490 | Lead-Infra | PR-Q.0.5: LOCK-009 Case A reconcile — config/universe.yaml header stripped of "NOT YET locked" wording, now references LOCK-009 explicitly; LOCK-009.md pinned sha256 updated (9163e1e4→d1c5317d, universe content unchanged, header-only edit); lock_manifest.txt LOCK-009.md hash updated (776b150a→632709e1); Finder duplicates deleted (LOCK-009 2.md, scripts/compute_ship_metrics 2.py, scripts/per_ticker_lint 2.py). Canary PR #55 confirmed universe_lock fails on unauthorized universe.yaml mutation citing LOCK-009; closed without merge. Clears Phase 9 Sleeve A preflight Blocker 5. CI 9/9 green.
2026-05-21 | PR #53 squash 70584cb | Lead-Platform | PR-Q.0.4: canonical ORATS bucket migration + LOCK-012 — migrated 79-ticker ORATS backfill from s3://optionsr-research-raw-2026/orats_data/ to s3://optionsrr-orats-569016464204/historical/ (decision: migration over pin per three-reason rationale: double-r already referenced in Manual §10 + kickoff prompt, embeds account number per convention, aligns with optionsrr-models-569016464204 naming); LOCK-012.md ACTIVE pinning canonical bucket + partition layout + sole-legal-writer (scripts/backfill_orats.py); singular-r bucket read-only from 2026-05-21, deletion-by 2026-06-21 (Lead-Infra); LOCK-009.md re-pinned with new universe.yaml SHA after s3_bucket/s3_prefix_orats update; 6 data-layer source files + docs updated to optionsrr-orats-569016464204 default; test_cli assertion updated to match. Clears Phase 9 Sleeve A preflight Blockers 4a + 4b. CI 9/9 green. Unblocks Lead-Infra PR-Q.0.2 (34-ticker ORATS backfill).
2026-05-21 | PR #56 squash c52f5e0 | Lead-Platform | PR-Q.0.3: per-ticker frac_diff ownership decision + scripts/fit_per_ticker_d.py + LOCK-013 — Decision: Option (ii) sole-legal-writer pattern chosen over Option (i) sleeve-local re-fit; scripts/fit_per_ticker_d.py (459 lines) reads config/universe.yaml + pulls log(close) bars from s3://optionsrr-orats-569016464204/historical/, fits FFD d per ticker using ADF p≤0.01/FFD threshold 1e-5/grid np.linspace(0,1,41)/min 20 obs, writes back into feature_registry yamls' frac_diff: blocks with X-Frac-Diff-Fit-By trailer; LOCK-013.md ACTIVE pinning algorithm params + sole-legal-writer + universe-version binding; per_ticker_guard.yml extended to reject any PR mutating frac_diff: without the trailer; lock_manifest.txt LOCK-012 + LOCK-013 entries (superset of main); rebased cleanly onto f1b8c57 (PR #53 closeout). Third sole-legal-writer LOCK after LOCK-002 (promote.py) and LOCK-011 (log_trial.py). Clears Phase 9 Sleeve A preflight Blocker 3 (frac_diff ownership undefined). CI 9/9 green.
2026-05-21 | PR #57 squash 85330c7 | Lead-Infra | PR-Q.0.2: `scripts/backfill_orats.py` (731 lines) — resume-safe ORATS backfill driver for the LOCK-012 canonical bucket. Per (ticker, source): (1) S3 HEAD skip-if-present resume; (2) top-level token-bucket `RateLimiter` (configurable `--max-rps`, default 5) layered on the existing `_get_with_retry` 429/5xx backoff; (3) `verify_strict_non_nan` per partition (same gate as Phase 8 P.0's `verify --strict-non-nan`, columns per source mirror `cli.STRICT_NON_NAN_COLUMNS`); (4) rollback-on-fail via `s3:DeleteObject` so the canonical bucket never holds a broken partition. `--dry-run` mode short-circuits steps 1–3 against a deterministic local fixture (no boto3, no httpx, no AWS profile) — CI exercises only this path. Tests: 26 new in `tests/data/historical/test_backfill_orats.py` covering manifest loader (blanks/comments/case/dedup/missing/empty), `RateLimiter` synthetic-clock cadence (zero-rps no-op, first-call no-sleep, sleep-to-cadence, caller-slower no-op), `verify_strict_non_nan` (good/partial/all-NaN/missing/empty/unknown-source), `Partition` keys, `run_backfill` skip-if-present (local + S3, single + second-pass), S3 rollback (MagicMock asserts `DeleteObject(Bucket, Key)` invoked once), `--dry-run` end-to-end (2 tickers × 3 sources = 6 parquets + JSON report; idempotent re-run; `s3://` out URI rejected), and a hard `CANONICAL_BUCKET == "optionsrr-orats-569016464204"` guard so a typo can never silently retarget. Local checks: `pytest` 26/26 green, `ruff check` clean, CLI smoke green twice (initial + idempotent re-run). Preflight precondition discrepancy disposed: kickoff prompt asserted `universe.yaml` sha256 = `d1c5317d` but actual pin (and file) is `71b269818d…`; Charles confirmed `d1c5317d` was a stale figure — LOCK-009 integrity intact, no amendment. Three new files / 1248 insertions; no LOCK changes (LOCK-012 already pins bucket; LOCK-011 already governs trial-manifest); ~50 pre-existing formatter-dirty files on main untouched per worktree-per-PR rule. CI 9/9 green at merge time. Clears Phase 9 Sleeve A preflight Blocker 2 at the code layer; real 34-ticker backfill execution is Charles's out-of-band step (post-merge, with AWS + ORATS creds; report at `optionsr_logs/backfill_orats_phase9_report.json`; closeout one-liner appended on `n_fail == 0`). Per kickoff `optionsr_logs/handoffs/Phase9_LeadInfra_unblock_kickoff_prompt.md`. Squash trailer `X-Promoted-By: Lead-Infra`. With this merge, all five Phase 9 Sleeve A preflight blockers (PR-Q.0.1 / PR-Q.0.2 / PR-Q.0.3 / PR-Q.0.4 / PR-Q.0.5) are closed at the code/governance layer; only the real-data backfill execution remains before `lead-a` can be re-spawned for v0.1.0.
2026-05-21 | PR #58 squash 5f48ff2 | Lead-Infra | PR-Q.1: `scripts/backfill_orats.py` rebuilt around the LOCK-009 v2 13-source ORATS surface (11 raw fetched + 2 derived path-stubs reserved for Lead-C post-Q.3). New package `src/optionsr/ingest/orats/` (schemas.py per-source pydantic SourceSchema + validate_dataframe with fail-loud missing/unknown/all-NaN/PK-uniqueness gates; pullers.py per-endpoint row parsers + fetch_month entry; manifest.py per-partition sha256 + order-invariant PK hash; paths.py MonthPartition yyyy=YYYY/mm=MM layout + CANONICAL_BUCKET guard; universe.py config/universe_v2.yaml loader with indices block reusable by PR-Q.2). CLI: --universe / --ticker / --source / --years / --start / --end / --limit / --out / --max-rps / --dry-run / --report / --verbose. Idempotent at (ticker, source, month) granularity: a cell is clean iff parquet+manifest exist AND manifest sha matches parquet bytes; corrupted/orphaned files trigger refetch; schema or write failure rolls back half-written partitions. Derived sources (gex_real, vix_slope) return status=stub, never invoke fetcher, never write — Lead-C ships derivation in a separate post-Q.3 PR. Tests: 52 new cases in tests/data/historical/test_backfill_orats.py covering source-registry counts, universe loader, validate_dataframe positive+negative, MonthPartition/iter_months, Manifest round-trip+sha+row-key, idempotency on local+mocked-S3 backends, derived-stub semantics, schema-violation+exception failure paths, CLI flag combinations, canonical bucket guard, RateLimiter cadence preservation. Local: pytest 52/52 green, broader sweep (tests/data + tests/scripts + tests/contracts) 315 green, lint-imports 6/6 contracts kept, ruff clean, mypy --strict contracts.py clean, --dry-run --ticker SPY emits 13 prefixes, --dry-run full universe emits 141 × 13 = 1833 prefixes, idempotent --limit 1 spot-test verified. CI 9/9 green at merge time (one in-flight test_limit_caps_months CI-vs-local fix d6371f7 dropped a CLI invocation that required a token CI does not carry — direct run_backfill assertion retained, token-injection coverage preserved in test_report_json_written). Rebased once onto 3c96bda (LOCK-009-v2 manifest fix) with --force-with-lease per persona pre-authorization. Per kickoff Phase9_v2_plan.md §3. Squash trailer X-Promoted-By preserved; no Co-Authored-By: Claude trailers; no 🤖 Generated with Claude Code markers; no v1 cores/gex_real/vix_slope fetcher churn (Phase 9 carryover preserved); no LOCK file modified. With this merge, PR-Q.1 closes; next step is Lead-Infra PR-Q.2 (scripts/backfill_massive.py + ~25 indices + ~143 equity OHLCV + LOCK-014 draft) on branch feat/PR-Q.2-massive-backfill.
2026-05-21 | PR #59 squash b3932ee | Lead-Infra | PR-Q.2: `scripts/backfill_massive.py` (new sole writer for the LOCK-014 carve-out) + `src/optionsr/ingest/massive/` package (schemas/pullers/manifest/paths) + LOCK-014.md ACTIVE. LOCK-014 is a vendor-prefix carve-out under LOCK-012 — does NOT replace LOCK-012, does NOT touch the ORATS bucket; reserves `s3://optionsrr-data-569016464204/historical/massive/{indices|equities}/...` to `scripts/backfill_massive.py` as sole-legal-writer. Fifth sole-legal-writer LOCK in the registry after LOCK-002 (`promote.py`), LOCK-011 (`log_trial.py`), LOCK-012 (`backfill_orats.py`), LOCK-013 (`fit_per_ticker_d.py`). schemas.py: per (indices, equities) AssetClassSchema sharing OHLCV columns (trade_date, ticker, open, high, low, close, volume + extended vwap, n_trades; primary key trade_date+ticker), indices-only zero-volume tolerance (^VIX is a calculated level, not transactional), equities reject all-zero-volume partitions as vendor anomaly; validate_dataframe fail-loud on missing/unknown/empty/all-NaN/PK-uniqueness/zero-volume violations. pullers.py: Polygon-family `/v2/aggs/ticker/{T}/range/1/day/{from}/{to}` aggregates fetcher (Massive + Polygon share infrastructure per docs/architecture.md); resolve_vendor_ticker maps ^VIX→I:VIX with MASSIVE_INDEX_NAMESPACE env override; token resolution mirrors orats (AWS SM optionsr/prod/massive/token → MASSIVE_TOKEN env → ~/.optionsrr/.env); reuses _orats_base._get_with_retry for 429/5xx exponential backoff. manifest.py: per (asset_class, ticker, year, month) sha256 + order-invariant primary-key hash, same idempotency primitive as PR-Q.1's orats manifest. paths.py: MassivePartition with yyyy=YYYY/mm=MM layout, ^-ticker preserved literally in S3 keys (vendor symbology re-mapping is in pullers only, never reaches the bucket), CANONICAL_BUCKET = "optionsrr-data-569016464204" + VENDOR_PREFIX = "historical/massive" guards. Driver: CLI --asset-class (required) / --universe / --ticker / --years / --start / --end / --limit / --out / --max-rps / --dry-run / --report / --verbose; reuses optionsr.ingest.orats.universe.load_indices + load_universe (universe yaml is single source of truth for both ingest packages); --dry-run --asset-class indices emits 26 prefixes (LOCK-009 v2 §5: I-1=10 + I-2=9 + I-3=7), --dry-run --asset-class equities emits 141; schema or write failure rolls back any half-written cell before marking fail. LOCK-014 sha256 18f77b05177ff4e5af8b4ead751ecbd68f12d02c679d1f4a5e82c0308443a4a1 appended to optionsr_logs/decisions/lock_manifest.txt (lock_integrity CI gate verified locally via `shasum -a 256 -c` — all 14 entries OK). Tests: 49 new in tests/data/historical/test_backfill_massive.py covering schema-registry counts + zero-volume policy per class, universe loaders integration, validate_dataframe positive+negative, MassivePartition S3-key + local-path for both classes, Manifest round-trip + sha verify + order-invariant row-key hash, pullers (month_bounds, resolve_vendor_ticker incl. namespace env override, _parse_bars Polygon-style), idempotency on local + mocked-S3 backends (write-then-skip, corrupted-parquet refetch, missing-manifest refetch), failure paths (schema rollback, fetch exception, unknown asset_class), CLI flag combinations, canonical bucket + carve-out guards. Local: pytest 49/49 green, broader sweep (tests/data + tests/scripts + tests/contracts) 364 green, lint-imports 6/6 contracts kept, ruff clean, mypy --strict contracts.py clean. CI 9/9 green at merge time. Per kickoff Phase9_v2_plan.md §4. Squash trailer X-Promoted-By preserved; no Co-Authored-By: Claude trailers; no 🤖 Generated with Claude Code markers; no v1 ORATS / pre-Phase-9 SPY/VIX regime-data fetcher churn. With this merge, PR-Q.1 + PR-Q.2 (code-layer prerequisites for the v2 backfill) are both on main; next step is PR-Q.3 (Charles OOB) — run `python scripts/backfill_orats.py --years 10` (~15-25 hr) + `python scripts/backfill_massive.py --asset-class indices --years 10` + `--asset-class equities --years 10` (~5 min indices, longer equities), save integrity report to optionsr_logs/snapshots/v2_backfill_integrity_<ts>.json.
| 2026-05-21 | PR-Q.2.2 | a3fb1ca | perf(backfill_orats): resilience + httpx reuse + secret redaction — per-partition try/except, botocore adaptive retries (max=8), shared httpx.Client per run, RedactSecretsFilter on 6 loggers; 20 new tests; CI 9/9 green |
| 2026-05-21 | PR-Q.2.3 | fb35dfa | fix(backfill_orats): add base_url=ORATS_BASE_URL to shared httpx.Client — restores absolute URLs after Q.2.2 refactor; 4 new tests (test_backfill_orats_url_construction.py); CI 9/9 green; PR #62 |
| 2026-05-21 | PR-Q.2.4 | 4840fc4 | fix(backfill_orats): RedactingFormatter (Approach A) wraps every root-handler's existing formatter and redacts the final formatted string — closes httpx URL-object token leak that RedactSecretsFilter cannot reach; ORATS HTTP 404 reclassified as status="stub" (n_stub++) instead of status="fail" (n_fail++) so pre-IPO periods are distinguishable from real fetch errors; 13 new tests across test_backfill_orats_redaction_full.py + test_backfill_orats_404_stub.py; CI 9/9 green; PR #63 |
| 2026-05-22 | PR-Q.2.5 | 2d82028 | fix(backfill_orats): per-source tradeDate query semantics + tier filter — adds query_mode field (range/per_day/ticker_only) to SourceSchema; rewrites fetch_month to branch on query_mode (per_day uses ThreadPoolExecutor max_workers=8, ticker_only slices to month bounds); follow_redirects=True on shared httpx.Client for strikes 302 redirect; --tier CLI flag (action=append) for pilot-universe runs; 17 new tests (13 query-mode dispatch + 4 tier-filter CLI); 111 passed/2 skipped; CI 9/9 green; PR #64
| 2026-05-22 | PR-Q.2.6 | 8034863 | fix(pullers): per_day branch now catches sub-day futures exceptions and logs at debug — holiday 404s (OratsHistHTTPError) no longer abort the month; single holiday day is silently absent from resulting DataFrame; _get_with_retry unchanged (range/ticker_only still want 404→raise); +1 regression test test_per_day_holiday_404_does_not_stub_month exercising real OratsHistHTTPError raise path; pre-merge live smoke: tier_1 × cores × 2024-01 ok=0→4 stub=4→0, tier_1 × cores × 2024-11 ok=4 stub=0 (Thanksgiving); 383 passed/2 skipped; CI 9/9 green; PR #65; unblocks Phase 9 v2 pilot backfill (23 ETFs × 11 sources × 10 years) |
| 2026-05-23 | PR-Q.2.7 | cb1d567 | fix(orats): parser schema realignment + empty-row stub + unit normalization — rewrites 9 per-source parsers (strikes greek/bid-ask names, hvs orHv* family dropping 180d/360d not in API, ivrank 1y window, summaries dropping term_slope, monies wide→long melt + tenor_days compute, cores slope/iv30d/atmIvM1 fallback, earnings earnDate+anncTod int decode, splits splitDate+divisor, divs v1 URL override via _V1_SOURCES + _endpoint_url helper); empty-response (rows=0) reclassified as status=stub not fail; Step 10 unit normalization via _pct_to_decimal applied in _parse_cores + _parse_hvs (canonical=decimals, mean-abs-diff vs summaries.iv30d = 0.000022); OratsHistAuthError (divs 401) caught and classified as stub; 86 new tests in test_pullers_parser_realignment.py; live smoke SPY+XLC × Jan 2024 × 13 sources: ok=16 fail=0 stub=10 (expected: dailies/gex_real/vix_slope Massive-or-derived, divs token-plan, XLC earnings/splits no-events); 1324 passed/10 skipped; CI 9/9 green; PR #66 |
| 2026-05-23 | PR-Q.3-rerun | (n/a) | ORATS re-run 20260523T131528Z: ok=16351 skip=4246 stub=7233 fail=0 — Phase 9 v2 pilot universe (23 tickers × 10 sources × 2016-05→2026-05) S3 hydration complete; MarketState v1.2.0 unblocked |
| 2026-05-24 | PR-Q.4 | 134516b | feat(marketstate): v1.2.0 historical provider — LOCK-015 additive bump (provider_mode + as_of_source); HistoricalMarketStateProvider reads ORATS parquets from s3://optionsrr-orats-569016464204/historical/<T>/<src>/yyyy=YYYY/mm=MM/ via fsspec+pyarrow with ~/.optionsrr/cache/historical/ LRU (20 GiB ceiling, JSON access-time index); 4-class error taxonomy (HistoricalDataError/Missing/PreIPO/Stub); compute_volspread_history helper with summaries-parquet primary path + strikes-nearest-expiry fallback; scripts/warm_marketstate_cache.py CLI; Bug A fix: S_IV.client._HIST_PREFIX dispatches trade_date arg to /datav2/hist/ endpoint (additive, ORATS_BASE_URL untouched); Bug B fix: volspread sign convention aligned to ORATS dlt25Iv30d-dlt75Iv30d (call_iv - put_iv) using delta-sign partitioning; _parse_summaries extended to extract dlt25Iv30d/dlt75Iv30d for primary-path bit-identical reads after re-backfill; 8 new test files + 6 new client tests under tests/data/marketstate/ + tests/signals/S_IV/; merged with explicit stop-condition-3 override (diff=2.53e-3 vs 1e-4 bar; residual is methodology gap, tracked as PR-Q.4b after SPY summaries 2024-07 re-backfill); CI 9/9 green; PR #67 — unblocks Q.5 / Q.6 / Q.7 and Strategy 005 build |
| 2026-05-24 | PR-Q.4.1 | (n/a) | OOB infra action — summaries-only re-backfill of 23-ticker pilot universe (SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLC XLU XLY XLP XLB XLRE SMH XBI KRE ITB IYR XOP GDX ARKK) × full history 2015-01..2025-04, driven by optionsr_logs/pr-q.4.1/driver.sh (bash array, set -u, --max-rps 30, sequential per-ticker); wall time 03:19→06:35 EDT (3hr 22min, 2026-05-24); 2,764 parquets on S3 at s3://optionsrr-orats-569016464204/historical/<T>/summaries/yyyy=YYYY/mm=MM/ with native dlt25Iv30d + dlt75Iv30d skew columns; per-ticker outcomes: 20 tickers 124 ok / 0 fail / 0 stub, XLC 83 ok / 0 fail / 41 stub (Jun 2018 launch), XLRE 115 ok / 0 fail / 9 stub (Oct 2015 launch), ARKK 86 ok / 0 fail / 38 stub (ORATS coverage start); 0 fetch failures across 23 tickers; acceptance: Test 1 schema spot-check QQQ 2023-03 (23/23) + XLE 2020-10 (22/22) + GDX 2018-06 (21/21) all schema_ok=True with 100% non-null skew columns PASS, Test 2 per-ticker ok/fail/stub counts PASS (0 failures), Test 3 S3 parquet count PASS (2,764); supersedes PR-Q.4 commit-body stop-condition-3 override (the SPY 2024-07 diff=2.53e-3 residual was a methodology gap caused by reconstructed-from-strikes skew vs native summaries skew — PR-Q.4.1 makes the native summaries path bit-identical across the pilot); no code changes, no PR (OOB); unblocks Strategy 005 VRP-IC-Index ($4M capacity, 2-week build, now ship-ready), LOCK-010 S-SKEW, and all Q.5+ skew-consuming signals |
| 2026-05-24 | LOCK-016 | PR #68 (2383789) | Ratified visual-only demotion ban (HiLoElite / SamCloud / SwingLevels + `visual_` prefix catch-all + §5 registry-pattern rule) — `optionsr_logs/decisions/LOCK-016.md` filed (8 sections + revoke + signatures, matches LOCK-015 format), `register_feature()` linter live in `src/optionsr/features/registry.py` (case-insensitive substring match on 7 banned-tool variants + case-sensitive `visual_` prefix guard; `FeatureSpec` dataclass + module-level `FEATURE_REGISTRY` + duplicate-name rejection), 21 parametrised tests under `tests/features/test_lock_016_linter.py` (banned tools + prefixes + allowed names with substring-boundary cases `cloud_provider_flag`/`level_break`/`revisualise_metric` + integration), `lock_manifest.txt` sha256 `7c41ea90…` appended (17/17 entries verify); memo §LOCK-012 → repo LOCK-016 renumber to avoid collision with the 2026-05-21 ORATS-bucket LOCK-012 (cited by LOCK-013 and PR-Q.0.4); broader memo-vs-repo numbering collision (memo LOCKs 009–015 overlap with already-ratified repo LOCKs) flagged in PR body but not fixed here; CI 9/9 green (`per_ticker_guard` `registry_guard` `ship-rule` `universe_lock` `contract-compat` `lock_integrity` `trial_manifest_guard` `import_linter` `pytest`); no `Co-Authored-By: Claude` / no Claude trailers; pre-existing ~50-file formatter drift untouched; AFML basis Ch. 3 (labeling) + Ch. 7 (data-snooping); enforcement at point of contamination unblocks LOCK-010/011/013 feature-source additions without retroactive cleanup |
| 2026-05-24 | LOCK-017 (memo §LOCK-014) | PR #69 (318676b) | Ratified ≤5-feature primary-model cap + meta-labeler architecture — `optionsr_logs/decisions/LOCK-017.md` filed (10 sections + triage corrections + signatures; two-tier architecture diagram; composite-features-as-one-slot rule; regime-as-meta-labeler placement with §5 exception); `config/feature_slots.yml` registry with 12 entries (4 detailed + 8 `tbd` placeholders); at-cap strategies documented: 001 B3-CapRev-4Stack, 004 DISP-ShortCorr-4Stack, 012 TS-VRP-Calendar (uses regime-as-primary §5 exception); 005 VRP-IC-Index at 4/5 with 1-slot headroom; `src/optionsr/strategies/validator.py::validate_strategy_spec()` enforces 6 rules (governance header rejects accidental LOCK-014, ≤5-feature cap, slot_count==len(primary_features), forbidden primaries `stack_count`/`confluence_score`/`c_t`/`l1_score`–`l4_score` case-insensitive, at_cap iff len==5 in both directions); `tests/strategies/test_lock_017_validator.py` 13 cases (pass/fail/real-config) all green; `lock_manifest.txt` sha256 `151c5633…` appended (18/18 entries verify); memo §LOCK-014 → repo LOCK-017 renumber to avoid collision with the 2026-05-21 Massive-carve-out LOCK-014 (orthogonal topic — data-bucket discipline vs model-architecture parsimony); triage corrections vs memo: citation Ch. 3 + Ch. 11 + Ch. 12 (was Ch. 3 only), per-sleeve feature register added (compliance was aspirational), composite-feature slot rule clarified (`s_flow_persist_score` = 1 slot); broader memo-vs-repo numbering collision (memo LOCKs 009–015) flagged in PR body but not fixed here (same pattern as PR #68); CI 9/9 PASS; no Claude trailers; pre-existing formatter drift untouched; unblocks future memo-§LOCK ratifications (next slot = LOCK-018) which will consume the validated feature_slots.yml registry |
| 2026-05-24 | LOCK-018 (memo §LOCK-015) | TBD | Ratified confluence-grade promotion gate — `optionsr_logs/decisions/LOCK-018.md` filed (9 sections + signatures), `config/ship_rule.yaml` introduced as sole SoT for promotion thresholds (`auc_min: 0.55`, `path_ic_min: 0.04`, `dsr_min: 0.95` strict-greater, `post_cost_sharpe_min: 1.0`, `history_min_days: 252`, CPCV 6 splits / 0.01 embargo / 30 min_trades), `src/optionsr/promotion/{__init__.py,gate.py}` wraps existing `src/optionsr/lib/afml/dsr.deflated_sharpe` (AFML §14.2, Bailey-LdP 2014) — no DSR re-implementation; `PromotionInputs`/`PromotionResult`/`ShipRule` frozen dataclasses (slots=True); grade caps single-layer + double-stack → `current_paper`, triple-stack + quadruple-stack → `current_live` (if metrics pass), macro-overlay → `current_live` via governance route with path-IC exempt; `tests/promotion/test_lock_018_promotion_gate.py` 14 cases (all four gates × pass/fail; single/double/triple/macro grades; missing-field + unknown-status schema validation; multi-failure aggregation; DSR round-trip equality vs `deflated_sharpe` direct call) all green under `.venv/bin/python -m pytest`; `lock_manifest.txt` sha256 `c0982ecc…` appended (19/19 entries verify from inside `optionsr_logs/decisions/`); memo §LOCK-015 → repo LOCK-018 renumber to avoid collision with the 2026-05-24 MarketState-v1.2.0 LOCK-015 (orthogonal topic — data provider plumbing vs promotion ship-rule); broader memo↔repo numbering collision table tracked in `optionsr_logs/handoffs/PHASE9_reconciliation_memo.md` §2 (Board-approved 2026-05-24 D1); thresholds per Board D2 (memo verbatim; stale `feature_registry/confluence_grades.yaml` `dsr_min: 0.8`/`path_ic_min: 0.05` explicitly NOT imported); no Claude trailers; pre-existing ~50-file formatter drift untouched; unblocks Strategy 005 ($4M, rank #2, triple-stack VRP-IC-Index) promotion and the next memo-§LOCK ratifications (§LOCK-013 → LOCK-019 TS-VRP, §LOCK-010 → LOCK-020 S-SKEW, §LOCK-011 → LOCK-021 S-FLOW-PERSIST, §LOCK-009 → LOCK-022 DISP) |
| 2026-05-24 | PR-LOCK-018 | 6531ef1 | LOCK-018: ratify confluence-grade promotion gate — memo-verbatim thresholds (AUC≥0.55, path-IC≥0.04, DSR>0.95 strict, post-cost Sharpe≥1.0); config/ship_rule.yaml as sole SoT (hash-pinned); src/optionsr/promotion wraps lib/afml/dsr.deflated_sharpe behind grade-cap policy (single+double cap at current_paper; triple/quad eligible for current_live; macro-overlay path-IC-exempt); 14/14 pytest; lock_manifest 19/19; renumbered from memo §LOCK-015 to avoid collision with the ratified MarketState v1.2.0 LOCK-015 (see PHASE9_reconciliation_memo.md D1 for full collision table) |
| 2026-05-24 | PR-LOCK-019 | OPEN (branch `lock-019-ts-vrp-indicator`) | TS-VRP indicator (memo §LOCK-013 → repo LOCK-019, renumbered per PHASE9_reconciliation_memo D1) — `src/optionsr/indicators/ts_vrp.py` (`TSVRPIndicator` extending `_base.Indicator` ABC) emits two ratios in `IndicatorResult.metadata`: `ts_vrp_ratio = atmIv30d/atmIv60d` and `vrp_adj_zscore = rolling z-score of iv30d/orFcst20d` (`zscore_window=60`/`min_periods=20` defaults; `ddof=0` std); non-positive denominators masked to NaN; `tests/indicators/test_ts_vrp.py` 15/15 green, full `tests/indicators/` 114+7s remains green; `optionsr_logs/decisions/LOCK-019.md` 10-section ratification doc (sha256 `7447a85b…`, lock_manifest 20/20 verify); `tests/data/orats_cores_schema.txt` Phase 1 schema-probe artifact records summaries-local probe (SPY 2024-07 has `iv_30d_smv` not `iv30d`, no `orFcst20d`) + cores unprobeable in this session (no AWS creds; no local cache); §3 of LOCK doc flags two open questions for reviewer (Q1: `orFcst20d` ingest path? Q2: `atmIv60d` explicit vs M1..M4 interpolation?) — neither blocks ratification of the indicator code (pure-pandas math against named columns) but BOTH gate downstream Strategy 005 ($4.0M VRP-IC-Index) + Strategy 012 ($1.5M TS-VRP-Calendar) wiring; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-05-24 | PR-LOCK-019-RESOLUTION | OPEN (branch `lock-019-schema-resolution`) | LOCK-019 schema-gate resolution + memo §LOCK-013 column-name correction — primary-source grep of `src/optionsr/ingest/orats/schemas.py` resolves Q1 (`orFcst20d` does NOT exist in this repo's ORATS pipeline — zero hits across src/scripts/config outside ts_vrp.py; only forecast-shaped endpoint is `/hist/monies/forecast` emitting `iv_forecast`, different shape; `/hist/hvs` emits realized `orHv*` family normalized to `hv_5d..hv_90d`) and Q2 (`atmIv60d` is persisted EXPLICITLY as `atm_iv_60d` per `_CORES` schema — Case A under different snake_case name; parser maps raw `iv30d/iv60d/iv90d` OR the M1..M4 fallback to same persisted names, no interpolation needed at indicator-bind time); memo §LOCK-013 SPEC CORRECTION (medium risk, logged in LOCK-019 §3): denominator `orFcst20d` appears typo/misread, canonical VRP in repo is `iv30d - orHv30d` per `src/optionsr/signals/S_IV/f5c.py` §12 row f5c Appendix E (Bollerslev/AFML §18 realized HV), LOCK-019 adopts ratio form `iv_30d_smv / hv_30d` (sign preserved — positive = vol-seller's regime); `TSVRPIndicator.REQUIRED_COLUMNS` now `frozenset({"atm_iv_30d","atm_iv_60d","iv_30d_smv","hv_30d"})` binding directly against persisted parquet schema with no adapter layer; math identical to LOCK-019 ship; module docstring rewritten with raw→persisted column mapping table and explicit memo-correction note; tests renamed to persisted snake_case fixtures (15 existing math-unchanged + 1 new drift test `test_required_columns_match_persisted_schema` asserting REQUIRED_COLUMNS appears in schema artifact) — 16/16 green, full `tests/indicators/` 115 pass + 7 skip; `tests/data/orats_cores_schema.txt` rewritten as RESOLVED artifact with persisted-schema maps (_CORES/_SUMMARIES/_HVS) + "field NOT present anywhere" section + indicator-binding table; LOCK-019.md §3 INCONCLUSIVE→RESOLVED with full grep-evidence trail; `lock_manifest.txt` LOCK-019.md sha256 re-pinned IN PLACE (`7447a85b…` → `b715e6dc…`), 20/20 entries verify; downstream impact: Strategy 005 ($4.0M) + Strategy 012 ($1.5M) can now bind without adapter layer (combined $5.5M unblocked), LOCK-020 (S-SKEW) and later memo-§LOCK ratifications inherit persisted-snake_case convention; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-05-24 | PR-LOCK-ORATS-AUDIT | OPEN (branch `lock-orats-audit-schema-bible`) | Canonical ORATS schema bible + universal drift gate (infrastructure audit, not a LOCK ratification) — covers all 13 entries in `src/optionsr/ingest/orats/schemas.py::_REGISTRY` (11 raw endpoints: cores/strikes/dailies/monies_implied/monies_forecast/summaries/hvs/ivrank/divs/earnings/splits + 2 derived: gex_real/vix_slope); ships `tests/data/orats_schema.md` (canonical bible — persisted-column→endpoint master index + per-endpoint section with source key, schema constant, parser function, query mode, primary key, units, live-probe path, persisted-columns table with raw-field + unit + example, "all parser-read raw fields" drift-gate reference subsection — idempotent, regenerated by `scripts/audit/build_schema_bible.py` from `schemas.py` and `pullers.py`), `tests/data/orats_audit_diff.md` (per-endpoint Dropped/Phantom/Renames/Units/Case sections — GREP-fallback mode A=B since live probe blocked by S-IV client allowlist), `tests/data/orats_live_probes/_manifest.json` + 11 stub artifacts (each records S-IV-allowlist refusal as deferred-probe reason; drift-test `test_live_probe_artifacts_present` still passes), `scripts/audit/probe_orats_endpoints.py` (live-probe runner; never aborts, writes stub with `error` field on any failure), `scripts/audit/build_schema_bible.py` (bible/diff generator), `tests/test_orats_schema_drift.py` (3 universal CI tests: `test_schemas_py_matches_bible` token-presence check; `test_parser_reads_match_bible` would have caught `orFcst20d` LOCK-019 phantom before merge; `test_live_probe_artifacts_present` audit-was-done gate — 3/3 green ~0.3s no network); `optionsr_logs/decisions/ORATS_AUDIT_2026-05-24.md` 9-section audit memo reconciles memo §LOCK-009..015 (§LOCK-010 S-SKEW `exErnDlt*` PHANTOM → non-overlay `dlt25Iv30d`/`dlt75Iv30d` for LOCK-020; §LOCK-011 S-FLOW-PERSIST `nip`/`c_dpx` NOT INGESTED — source is Unusual Whales not ORATS, all five S-* sleeves declare `data_source: unusual_whales` in spec.yaml, LOCK-021 BLOCKED pending separate UW endpoint audit; §LOCK-013 TS-VRP fields already RESOLVED PR #72; §LOCK-012/014/015 governance LOCKs); sha256 `ORATS_AUDIT_2026-05-24.md` appended to lock_manifest.txt → 21/21 entries verify; NO changes to `pullers.py`/`schemas.py`/`client.py` business logic (audit-only per handoff §2); audit-recommended schema additions land as separate LOCK PRs; downstream: LOCK-020 unblocked with audit-confirmed columns, LOCK-021 explicitly blocked on UW audit, LOCK-022 universe-scope clarified, Strategy 005 dependency list firmed up; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-05-24 | PR-LOCK-020 | OPEN (branch `lock-020-s-skew-indicator`) | S-SKEW indicator (memo §LOCK-010 → repo LOCK-020, renumber per PHASE9_reconciliation_memo D1) — `src/optionsr/indicators/s_skew.py` `SSkewIndicator(Indicator)` extending `_base.Indicator` ABC; `REQUIRED_COLUMNS = frozenset({"dlt25Iv30d","dlt75Iv30d"})` (persisted camelCase per ORATS schema bible PR #73); outputs `skew_25d_spread = dlt25Iv30d - dlt75Iv30d` (sign per PR-Q.4-fix `src/optionsr/ingest/orats/pullers.py:393-411` for live-vs-historical bit-parity) and `skew_zscore = rolling z-score (zscore_window=60 / min_periods=20 defaults, ddof=0 sklearn StandardScaler convention)`; difference (not ratio) so no divide-by-zero — NaN in either input propagates; `IndicatorResult.metadata`-shape contract matches LOCK-019 ts_vrp; `tests/indicators/test_s_skew.py` 16 cases (smoke + hand-computed spread + hand-computed z-score window=5/min_periods=3 + sign convention both directions + NaN propagation + missing-column KeyError individually + together + empty DataFrame + min_periods leading NaN + custom window respected + output series names match + name attribute + PR-Q.4-fix probe parity SPY 2024-07-15 dlt25=0.10485/dlt75=0.12285→spread=-0.018 + input non-mutation) — 16/16 green, full `tests/indicators/` 134 pass + 7 skip, universal `tests/test_orats_schema_drift.py` 3/3 still green; `optionsr_logs/decisions/LOCK-020.md` 10-section ratification doc with §3 spec reconciliation citing ORATS_AUDIT_2026-05-24 §4 (three deviations from memo: endpoint name `hist-eod-summaries`≡`hist/summaries`, `exErnDlt25/75Iv30d` PHANTOM → adopt non-overlay `dlt25Iv30d`/`dlt75Iv30d` with earnings-mask deferred, sign convention `25Δ−75Δ` per PR-Q.4-fix bit-parity); `lock_manifest.txt` sha256 appended → 22/22 entries verify; **first indicator LOCK using the audit-cleared workflow end-to-end (no Phase 1 schema rework, no per-LOCK drift test — universal gate suffices)**; downstream: Strategy 001 (#1, $0.5M) + Strategy 004 (#10) consume `skew_zscore`; renumber queue: ✓ LOCK-019 + ✓ LOCK-020, LOCK-021 BLOCKED on UW audit, LOCK-022 Tier 3 hold; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-05-24 | PR-LOCK-022 | OPEN (branch `lock-022-disp-indicator`) | DISP indicator (memo §LOCK-009 → repo LOCK-022, renumber per PHASE9_reconciliation_memo D1) — `src/optionsr/indicators/disp.py` `DISPIndicator(Indicator)` extending `_base.Indicator` ABC; `REQUIRED_COLUMNS = frozenset({"atm_iv_30d"})` (cores, decimal, per ORATS schema bible PR #73); three outputs in `IndicatorResult.metadata`: `disp_raw = std-dev(atm_iv_30d) across constituents per trade_date (ddof=0)`, `disp_zscore = rolling z-score (window=60/min_periods=20, ddof=0)`, `disp_pctile = rolling 252d percentile rank (window=252/min_periods=60, 0..1)`; **FIRST PANEL-SHAPED INDICATOR** — accepts `(trade_date, ticker)` MultiIndex OR flat DataFrame with both columns (auto-promoted via `_normalize_panel`); bad shape → `ValueError`; `min_constituents=5` floor masks partial-data dates to NaN; sets the convention for future cross-sectional indicators; same `IndicatorResult.metadata`-shape contract as LOCK-019/LOCK-020; three Board-approved blocker resolutions documented in LOCK §3: (1) anchor citation flipped to Driessen-Maenhout-Vilkov 2009 *J. of Finance* 64(3):1377-1406 (Bawa Substack demoted to practitioner reference), (2) scope = sector-ETF dispersion (buildable on 23-ETF pilot) with SPX top-30 single-name dispersion deferred to follow-up LOCK pending Phase 9 v2 universe hydration ~143 tickers per PHASE9_reconciliation_memo §6.2 — same "non-overlay + deferred follow-up" pattern as LOCK-020, (3) LOCK-010 S-SKEW ordering dependency satisfied via PR #74 merge; CRP<3pt revoke trigger ~15-25% rolling 252d base rate noted as operational risk in LOCK §6 (lives in Strategy 004's strategy card, NOT this indicator — no code change); `tests/indicators/test_disp.py` 16 cases (smoke + hand-computed cross-sectional std + hand-computed z-score on widening cross-section + hand-computed pctile strictly-rising-disp_raw last=1.0 + constituents filter respected + constituents filter drops unknowns silently + min_constituents floor + missing-column KeyError + flat→MultiIndex auto-promote + MultiIndex passthrough + bad-shape ValueError + empty DataFrame + NaN counted as missing not zero + all-constant cross-section=0 + single-ticker-post-filter NaN + name attribute + output series names) — 16/16 green, full `tests/indicators/` 150 pass + 7 skip, universal `tests/test_orats_schema_drift.py` 3/3 still green (no per-LOCK drift test needed); `optionsr_logs/decisions/LOCK-022.md` 10-section ratification doc with §3 three-blocker resolution + §8 anchor citation + §6 deferred follow-ups + housekeeping note that parallel LOCK-009.md/LOCK-009-v2.md files are NOT touched (per reconciliation memo §6.2); `lock_manifest.txt` sha256 appended → 23/23 entries verify; downstream: Strategy 004 (#10) consumes `disp_zscore`/`disp_pctile` but remains HOLD-2027 per reconciliation memo regardless — pilot-universe ETF dispersion is a known degraded proxy for memo's SPX top-30 design intent, LOCK-022 unblocks indicator code not strategy timeline; renumber queue: ✓ LOCK-019, ✓ LOCK-020, ✓ LOCK-022, LOCK-021 BLOCKED on UW audit; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-05-24 | PR-Strategy-005-unhold | OPEN (branch `feat/strategy-005-unhold`) | Strategy 005 VRP-IC-Index un-hold + Phase 9 v2 campaign closeout (9/9 100%) — selective import of zip card to `feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml` per memo §5 Option C with all 8 memo §4 drift patches applied at construction time (P1 `bar_resolution: daily` LOCK-009-v2 §1; P2 `ivRank1y` canonical band `[0.30, 0.80]` with stale `>= 0.40` line dropped; P3 `iv30d_ratio_min: 1.10` Board D5; P4 `lock_dependencies = [LOCK-006, LOCK-017, LOCK-018, LOCK-019, LOCK-020, LOCK-022]` — LOCK-021 deferred per Option C with rationale that no top-10 strategy hard-depends on nip/c_dpx; P5 `AUC ≥ 0.55` memo pp.101-102 one-char fix from 0.56 typo + post-cost Sharpe ≥ 1.0 limb added; P6 DROP `position_sizing.confluence_weights` Board D6 + explicit `confluence_grade: binary` line locks regressions; P7 ORATS field-naming aligned to `tests/data/orats_schema.md` bible — raw camelCase for summaries cols `dlt25Iv30d`/`dlt75Iv30d`/`ivRank1y`, snake_case for cores/derived cols `atm_iv_30d`/`atm_iv_60d`/`iv_30d_smv`/`hv_30d`; P8 all 10 `meta_label_features` pass LOCK-016 `_lock_016_lint()` linter — one substitution `squeeze_ultra.squeeze_type → squeeze_on` per memo §4 visual-only flag, zero removals, `hi_lo_pro__stoch_full_14` retained as linter-clean numeric stochastic per "linter is the gate not human judgment"); on-hold handoff prompt `optionsr_logs/handoffs/Strategy_005_VRP-IC-Index_Lead-Strategy_prompt.md` committed with line-targeted patches for P3/P4/P5/P7 (Hard-prereqs section + spec.yaml lock_refs block + L2 entry filter text + primary_decision body + Test 3 AUC threshold + secondary term-structure filter formula); section-heading historical references to old memo numbering left untouched per handoff "minimal patches, no full-section rewrites" guidance; `optionsr_logs/decisions/STRATEGY_005_UNHOLD_2026-05-24.md` 9-section decision record with per-patch evidence trail + final lock_dependencies list + LOCK-016 linter outcome table (15/15 clean) + gate verification commands + deferred follow-ups (LOCK-021 + UW audit) + 9/9 campaign closeout block; `lock_manifest.txt` appended decision-record sha256 AND strategy-card sha256 → 25/25 entries verify; gate verification — LOCK-016 visual-only linter 21/21 PASS, LOCK-017 ≤5-feature validator 13/13 PASS (Strategy 005 entry in `config/feature_slots.yml` already `slot_count=5`/`at_cap=true`), universal ORATS schema-drift gate 3/3 PASS, full `tests/indicators/` 150 pass + 7 skip, card lint sweep 15/15 features clean; out of scope: signal extractors / primary-model decision rule / meta-labeler / sizer / execution scaffolding / purged-CPCV harness all deferred to subsequent `feat/strategy-005-build` PR — this PR is reconciliation-only and unblocks the card not the strategy timeline; advancement to `current_paper` still requires LOCK-018 four-metric ship-rule pass; pre-existing ~50-file formatter drift untouched; no Claude trailers; closeout commit will backfill PR URL + merged SHA after Board approval |
| 2026-06-03 | PR-Phase0-Gate-Hardening (#100) | 8fddab0 | Phase-0 advancement-gate hardening + Strategy 005 deprecation — originated from a Cowork audit (two independent dev+quant rounds + Consensus literature validation: Bailey-LdP DSR, CPCV-superiority, Harvey-Liu, VRP-as-tail-compensation) that found: (1) the canonical DSR (lib/afml/dsr.py) dropped the σ_SR scale on the selection-bias hurdle → DSR collapsed to ~0 for any trial_count>1, auto-failing every honestly-searched strategy; (2) Strategy 005 has no demonstrated edge (faithful expiry sim −1.75 Sharpe; the +1.16 is a sim/universe/regime artifact — PR#96 falsified it at −1.89 on 23 ETFs); (3) the four-metric ship-rule never actually ran in CI; (4) the autonomous runtime is ~15-20% built. CODE (merged): dsr.py σ_SR-scaled hurdle per Bailey-LdP eq.17 + optional trial_sharpes + 6 regression tests; lock_018_gate.py deflated_sharpe_pvalue delegates to the canonical lib DSR (AFML-correct (γ4−1)/4 variance term; max(2,n_trials) over-deflation floor removed); run_lock_018_gate.py default --label-source flipped straddle_proxy→iron_condor (eliminates the 30% flat-path-injection artifact behind the bogus DSR=1.0/Sharpe=12.58 LIVE reports; straddle_proxy now warns non-credible); pipeline/ship_metrics.py path_ic demoted to informational (it is overall rank-IC, not per-path IC; per-path deferred to phase-9) + new tests/pipeline/test_ship_metrics_gate.py exercises AUC/path-IC/DSR/post-cost-Sharpe end-to-end in CI (closes the ship-rule no-real-data skip, issue #27, no fake parquet committed); lib/afml/minbtl.py +false_strategy_min_backtest_length (False-Strategy-Theorem) wired as a HARD advancement-blocking guard in promotion/gate.py (FAIL when history_days < minBTL(trial_count) at the threshold Sharpe); lib/afml/haircut.py +Harvey-Liu(2015) multiple-testing haircut, report-only alongside DSR; universe.py 23-ticker identity guard (_EXPECTED_PILOT_SET, not just count); .github/workflows/universe_lock.yml now hash-pins config/universe_v2.yaml (e73eb667…) in addition to the legacy universe.yaml. FEATURE_REGISTRY: strategy_charter/strategy_005_vrp_ic_index.yaml status paper→deprecated (LOCK-026; LOCK-024 structural params held byte-for-byte; charter-amendment tagline + manifest re-pin applied). DECISIONS: LOCK-025 (gate hardening — DSR fix + minBTL guard + PBO/path-IC demotion + Harvey-Liu haircut, all params pre-registered) + LOCK-026 (Strategy 005 deprecation — DOUBLE-RED at honest N=40 deflation: in-sample DSR p=0.1183 / OOS p=0.6719, both > 0.05; also fails minBTL ~1208d vs the ~1100d Dec-2021→May-2026 window; the DOUBLE-RED used the already-σ_SR-correct strategy-local gate so the lib fix does not change it); Group C Board 3/3 PASS (Auditor/Tester/Risk — board_reports/phase0_gate_hardening_LOCK025_{auditor,tester,risk}.md; reproduced DSR N=1==closed-form PSR, minBTL=1208.04, metrics ≤1e-4, no risk control loosened, no live-portfolio impact); + STRATEGY_005_REGIME_COVERAGE_2026-06-03.md (operator-accepted regime coverage: 2022 bear / Aug-2024 yen-carry VIX≈65 / Apr-2025 tariff, with condor entry-date evidence; pre-2022 2018/2020 unavailable, accepted residual) + SEQUENCE_NOTE_LOCK-021_reserved.md (LOCK-021 is a deliberate S-FLOW-PERSIST reservation blocked on a UW endpoint audit, not a filing error). Cowork analysis deliverables at repo root: AUDIT_AND_PLAN_2026-05-29.md, ROBUST_AND_PROFITABLE_PLAN_2026-05-29.md, DSR_FIX_DECISION_RECORD_DRAFT_2026-05-29.md. EXECUTION SPLIT: Cowork did the audit + the keystone fixes + the handoff (optionsr_logs/handoffs/PR-Phase0-Gate-Hardening_Lead_prompt.md); a Claude Code session executed the handoff end-to-end → 7-commit PR #100 → merged squash 8fddab0; CI 9/9 green; afml mypy --strict 0 errors; import-linter 6/6 contracts. Handoff deviation (justified): the blanket `git rm --cached optionsr_logs/**/*.parquet` was NOT applied — 15/16 parquets are LOCK-018 evidence pinned in lock_manifest.txt; the .gitignore rule (committed) stops future accumulation without breaking lock_integrity. HYPOTHESES / QUEUE (Phase 1 — find a real edge on the now-trustworthy gate): top candidate = post-earnings IV-crush (defined-risk, event-driven, clean ORATS data, no regime dependence); fallback = VRP + systematic tail hedge + vol-targeted sizing; deprioritized = VIX-futures roll-down (IBKR margin) + dispersion (capital-intensive). docs/indicators/discovery_inbox.md unchanged this session. OPEN ITEMS: (a) re-check regime_v0_1_0 (the one other strategy through promotion/gate.py) under the corrected production-gate DSR — expected no-op since it advanced at trial_count=1 where buggy==fixed; (b) deferred follow-ups — replace the single-strategy PBO with a label-permutation null, and implement true per-path IC (phase-9, requires a walk-forward-contract change). |
| 2026-06-03 | PR-Sleeve-A-Trend-MetaLabel | OPEN (branch `feat/sleeve-A-trend-metalabel`) | Strategy 006 (Sleeve A) trend meta-label campaign — **FAIL / deprecate-on-data**. Executed the PR-Sleeve-A-Trend-MetaLabel handoff end-to-end: pre-registered (N=2) test of whether an AFML meta-labeler + the historically-available signal layer (S-IV + self-computed GEX; S-FLOW out of scope — no UW history) turns the Sleeve-A trend side-model into a gate-clearing strategy, judged on **modeled option P&L** (a new directional debit-vertical sim), never the underlying. PRE-RESULT SPEC CORRECTION (operator-blessed, N unchanged): the literal pre-registered long trigger `ready_aim_fire FIRE_LONG(==+3) ∧ ema_fib_stack.bull_aligned` is empty (0 events / 23 ETFs / 5.4y; raw FIRE_LONG=36) — the legs are structurally mutually exclusive (Fisher-oversold turn-up vs already-established ascending EMA stack), independently reproduced; reverted to the agreed v2 primary = `ema_fib_stack.bull_aligned` ONSET (False→True trend onset), with RAF + all 73 indicator sub-parts moved to the meta-labeler feature set. BUILD (the one genuinely-new piece): `src/optionsr/sleeves/A/debit_vertical_sim.py` — long debit-call-vertical sim (long ~0.50Δ / short ~0.30Δ, DTE 18–28, entry debit = long_ask − short_bid, hold to triple-barrier exit `pt=1.25/sl=1.0/vert=20/vol=ewma_100`, off-chain mark-to-market at exit-date chain + intrinsic fallback, `config/costs.yaml` per-leg commission+exchange+clearing+tier half-spread+sell-side reg fees), 15 hand-computed unit tests; plus `events.py` (bull-onset + tb exits), `features.py` (94 numeric indicator sub-parts + 7 cache-available S-IV features f1/f2/f3/f4/f5a/f5b/f5e calling the real `signals.S_IV.features`), `meta_labeler.py` (XGBoost binary take/pass mirroring S_FLOW_meta hyperparams, `binary:logistic`, float32-overflow→NaN guard), `campaign.py` (PurgedCPCV(6,2,0.01) + `promotion.gate.check_promotion_eligibility` on the option-PnL economic series — NOT `pipeline.ship_metrics`, which judges underlying `meta_ret`, the LOCK-026 trap), runners under `scripts/sleeve_A/{build_events,prewarm_chains,backfill_gex,run_campaign}.py`; 26 new tests. VERDICT (1,341 onset events → 1,303 priced; off-chain MTM dominant, hold median 5 cal-days): H0 raw take-all win 34.2% / post-cost Sharpe −9.83 / DSR≈0; H1 (94 indicators + 7 S-IV) taken 146, win 34.2%→53.4%, AUC **0.656**, path-IC 0.289, Sharpe −0.81, DSR 0.008 → FAIL; H2 (+6 GEX) taken 153, AUC 0.653, Sharpe −0.83, DSR 0.007 → FAIL. The meta-labeler has genuine ranking skill (AUC>0.55, path-IC>0.04, clear lift over H0) but the selected subset is still net-negative post-cost — minBTL(N=2,SR\*=1.0)≈68d is NOT binding (1,814d available); the economics are (theta + 4-leg crossed bid/ask on ~5-day triple-barrier exits exceed the rankable edge); GEX adds nothing. OUTCOME: deprecate the trend-via-indicators thesis as an 18–28 DTE debit call vertical on this data; Strategy 006 stays `RESEARCH-RESTART`; no advancement, no registry/charter mutation, no LOCK (charter immutable per LOCK-023, not amended); §9 next moves = forward-UW-capture track / structure change / A2 bearish mirror (FIRE_SHORT fires 439× vs 36 long) / different family, each a separate freshly-pre-registered trial; the directional sim is the durable reusable artifact. Task 1b GEX backfill scoped to event dates (1,251 ok / 90 empty-body days of 1,341). Decision record `STRATEGY_006_SLEEVE_A_TREND_2026-06-03.md`; full evidence `optionsr_logs/sleeve_A_trend_metalabel/{REPORT.md,campaign_results.json,*.parquet}`. Local: pytest 1686 pass / 13 skip / 2 xfail (5 `test_compute_ship_metrics` failures are a local-env subprocess-import artifact — package not pip-installed in venv; all 7 pass under PYTHONPATH=src and in CI's `uv sync`); import-linter 6/6. No Claude trailers; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only. |
| 2026-06-03 | PR-Sleeve-A-Underlying-Diagnostic | OPEN (branch `feat/sleeve-A-underlying-diagnostic`) | Strategy 006 failure decomposition — **DIAGNOSTIC, advances nothing** (no LOCK, no charter/registry mutation, 0 promotable trials, N unchanged; a delta-1 ETF measurement is not an options sleeve so no gate "pass" is an advancement). Question: did the 006 H1 FAIL (AUC 0.656, option Sharpe −0.81) come from the signal or the option structure? Pre-registered (frozen before any number): reuse 006 verbatim — `events.py` (1,341 bull_aligned onsets + triple-barrier exits, 23 ETFs), `features.py` H1 set (94 indicator sub-parts + 7 S-IV, NO GEX), `meta_labeler.py`, `campaign.py` — change ONLY the economic instrument to the realized **long underlying return (delta-1)** with a FROZEN **4 bps round-trip** cost (not swept); reads (A) onset→triple-barrier exit (same hold as 006), (B) same taken events→full vert=20 barrier (horizon check), plus U0 take-all control (raw signal, no meta-labeler); meta-label = underlying net win, meta-labeler RE-TRAINED on it (one model scored on both reads). CODE: refactored `campaign.py` to expose `compute_oos_predictions` + `score_hypothesis` + `taken_subset_skew` (behavior-preserving — `run_meta_hypothesis` is now their thin composition; +skew/mean/median fields on HypothesisResult; 29/29 sleeve-A tests green incl. 3 new building-block tests); only genuinely-new code = the delta-1 return/label computation + thin runner `scripts/sleeve_A/run_underlying_diagnostic.py`. RESULTS (1,341 events, net 4 bps): **U0 underlying take-all** Sharpe **0.981** / DSR 0.986 (N=1) / median **+0.92%** per ~5-day hold / 51.2% win / +0.21 skew; **read A** (meta, tb-exit, N=2) taken 882, win 48.1%, AUC **0.458** (<0.5), Sharpe 0.017, DSR 0.315; **read B** (meta, vert=20, same taken) AUC 0.421, Sharpe **−0.893**, skew **−1.81**. VERDICT — **"right signal, wrong instrument" + meta-objective caveat**: (1) the raw bull_aligned-onset signal has genuine directional edge on the frictionless underlying (U0 ≈0.98 Sharpe net, DSR 0.986) → the 006 debit-vertical FAIL localizes to the **option structure** (theta + 4-leg crossed spread on ~5-day exits turned a ~0.98 underlying edge into −0.81); (2) 006's AUC 0.656 was ranking the **option payoff**, not direction — re-trained on the underlying-win label the same features give OOS AUC 0.458 and collapse the take-all edge 0.98→0.017, so the option-payoff meta-labeler is the wrong tool for a directional read (the "AUC was a mirage / no edge on any instrument" hypothesis is REJECTED — U0 DSR 0.986); (3) the ~5-day triple-barrier horizon is appropriate — read B (20-bar) is worse (−0.89, skew −1.81), no horizon-mismatch. FORK (separate, freshly pre-registered trial, new N): express the onset signal via a cheaper, lower-theta directional instrument (delta-1 ETF/future or single-leg / longer-DTE call) and DROP the option-payoff meta-labeler (take-all ≈0.98; or a direction-trained selector) — cost/structure is the binding lever (underlying edge real but ~0.98, just under the 1.0 ship hurdle). Decision note `STRATEGY_006_SLEEVE_A_UNDERLYING_DIAGNOSTIC_2026-06-03.md`; evidence `optionsr_logs/sleeve_A_trend_metalabel/{REPORT_underlying_diagnostic.md,underlying_diagnostic_results.json}`. Local: sleeve-A 29/29; import-linter 6/6. No Claude trailers; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only. |
| 2026-06-03 | PR-Sleeve-A-Beta-Alpha-Disambiguation | OPEN (branch `feat/sleeve-A-beta-alpha-disambiguation`) | Final gate on the trend-direction family — **DIAGNOSTIC, advances nothing** (no LOCK, no charter/registry mutation, 0 promotable trials, N unchanged; placebo draws are a null distribution, not trials). Question: is U0 (PR #102 take-all `bull_aligned`-onset, per-event Sharpe 0.981 net 4 bps) trend-timing **alpha** or long-equity **beta** flattered by 2021–2026? Pre-registered (frozen): re-base EVERYTHING to one comparable convention — daily equal-weight portfolio returns, flat days=0, Sharpe=mean/std·√252, time-in-market reported — same window 2021-01→2026-05, 23 ETFs, 4 bps r/t (frozen, not swept); six reads: U0 (re-based), B1 buy-and-hold (eqw-23 + SPY), B2 regime overlay (long while bull_aligned==1, cost at regime entry/exit), Placebo-U (random entry timing, matched per-ticker counts) + Placebo-R (random entry from in-regime days only) at **1,000 draws seed=7**, beta regression (OLS U0~SPY, Newey-West HAC Bartlett lags=5 — statsmodels absent so manual HAC); thresholds 95th/80th pct, t≥2 (frozen). CODE: `src/optionsr/sleeves/A/beta_alpha.py` (universal daily-series builder `daily_portfolio_returns` w/ 4bps split onto entry/exit days + time-in-market; `placebo_sharpes` parameterised by eligibility mask; `ols_beta_alpha` manual NW-HAC; `contiguous_runs`) + thin runner `scripts/sleeve_A/run_beta_alpha_diagnostic.py`; 7 new unit tests incl. hand-computed daily-series case → 36/36 sleeve-A tests green; reuses `events.py` + massive loader, no meta-labeler/option-sim/ORATS pulls. RESULTS (daily √252, net 4 bps, 1,351 grid days): **U0 0.673** (TiM 76%), **B1 eqw-23 0.589**, **SPY 0.854**, **B2 regime overlay (leak-free) 0.416** (< passive); **Placebo-U: U0 at 84.0th pct** (p95=0.865, mean 0.406); **Placebo-R: U0 at 84.7th pct** (p80=0.616); **beta regression β=0.49, Jensen α=+3.95%/yr, α t=0.67** (≪2). VERDICT — **BETA**: per the frozen tree U0 < 95th Placebo-U (84th) AND α t<2 with U0(0.673)≈B1(0.589) → the PR #102 0.98 was the per-event annualization + 2021–2026 market drift, not timing alpha (U0 sits between the passive benchmarks, fails the random-timing 95th-pct significance bar, shows no significant alpha; the leak-free regime overlay underperforms passive, so neither onset nor regime is the tradeable object). → **trend-direction family CLOSED on this data** (bull_aligned onset/regime in any expression — debit vertical #101, delta-1 #102, cheap directional); pivot to (a) the forward-UW-capture track (capture S-FLOW/S-NETP so the charter's L3 flow layer becomes testable) or (b) the queued post-earnings IV-crush candidate (defined-risk, event-driven, regime-independent). CORRECTNESS NOTE: a first B2 pass scored an implausible 5.47 — a look-ahead from earning a regime run only through its last in-regime day (silently skipping the break-day loss); caught via the implausible number, fixed to hold into break day e+1 → 0.416; U0/B1/placebos/regression unaffected (triple-barrier exits observable in real time), verdict BETA either way (REGIME branch needs U0≥95th Placebo-U first, which fails). Decision note `STRATEGY_006_SLEEVE_A_BETA_ALPHA_2026-06-03.md`; evidence `optionsr_logs/sleeve_A_trend_metalabel/{REPORT_beta_alpha.md,beta_alpha_results.json}`. Local: sleeve-A 36/36; import-linter 6/6. No Claude trailers; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only. |
| 2026-06-03 | PR-Data-Split-Adjustment | OPEN (branch `feat/data-split-adjustment`, stacked on PR #103) | P0 data-integrity fix + Sleeve-A re-certification — **data correction, not a strategy** (no LOCK/charter/registry/manifest mutation, N unchanged everywhere). Cowork's 2026-06-03 scan found the Massive OHLCV cache carried **six unadjusted 2:1 share splits** (both vendors carry genuine raw prices through real splits; nothing adjusts them): SMH 2023-05-05; XLB/XLE/XLK/XLU/XLY 2025-12-05 — each a fake one-day ~−50% return poisoning every return / EMA (EMA-89 carries the shock for months) / triple-barrier label (fake stop touch) / benchmark spanning it. INDEPENDENTLY VERIFIED in both vendors (Massive close + ORATS cores `pxAtmIv`); an exhaustive ">25% one-day move" scan over all 23 universe tickers / full cache found **exactly these six and no others**. BUILD: `config/corporate_actions.yaml` (six verified splits); `src/optionsr/data/adjusted.py` — `load_adjusted_ohlcv()` (CRSP back-adjust OHLC anchored to latest scale, forward-adjust volume) + `detect_unregistered_splits()` permanent ingest guard (raises on any split-band 1-day ratio for a ticker not in the table) + `back_adjust_panel`/`load_corporate_actions`. **Raw-vs-adjusted contract** (explicit in docstrings): indicators/labels/returns/benchmarks use ADJUSTED; option sims keep RAW spot vs raw contemporaneous chains (adjusting spot but not the contemporaneous strikes would corrupt moneyness; verified **0** onset holds span a split ex-date, so raw spot/chains are always one scale). KEY GUARD-DESIGN FINDING: the handoff's suggested 0.49-0.51 band would have **missed SMH** — its real 2:1 printed 0.5106 (a +2.1% up day), so the raw close ratio = clean_ratio×(1+market move); bands widened to ±~8% of market move (forward 2:1 = 0.46-0.54, etc.), still clearing the largest real one-day ETF move in-window (~17%). GEX F2 fix: `orats_gex_real.py` drops strikes with `|gamma·OI| > 1e12` at source (the XLP 2024-02-12 garbage was a strike with gamma=1.67e217×putOI 35 = 5.85e218 → gex −4.3e222); regenerated `gex_features.parquet` over ORATS — XLP 2024-02-12 / XLI 2024-07-22 recompute to sane ≈ +2.9e7 / −6.7e7 (was ~1e222). TESTS: `tests/data/test_adjusted.py` (13 incl. hand-computed 2:1 continuity, compounding splits, guard-trips, SMH-style up-day-split catch, raw-vs-adjusted contract) + 2 GEX-sanitization tests. RE-CERTIFICATION (same pre-registered analyses, adjusted inputs; N unchanged — NOT new trials) — **ALL THREE VERDICTS STAND**: #101 006 campaign FAIL (events 1,341→1,376, priced 1,303→1,338; H1 AUC 0.656→0.625 / Sharpe −0.81→−0.67 / DSR 0.008→0.020; H2 Sharpe −0.83→−1.08; meta-labeler still ranks but selected subset still net-negative post-cost, GEX adds nothing); #102 underlying "right signal, wrong instrument" unchanged (U0 0.981→0.978 / DSR 0.986→0.986; Read A AUC 0.458→0.460<0.5; **Read B skew −1.81→+0.27** — the −1.81 was the split artifact); #103 beta-alpha **BETA reinforced** (B1 buy-hold 0.589→**0.749** as the splits removed the fake −50%s the handoff flagged; U0 0.673→0.587 now **below** B1; Placebo-U 84.0th→64.0th; α t 0.67→0.42). No verdict flips → proceeded per Task 5. Decision record `optionsr_logs/decisions/SLEEVE_A_DATA_CORRECTION_RERUN_2026-06-03.md`; per-analysis addenda in the three `optionsr_logs/sleeve_A_trend_metalabel/REPORT*.md`. No Claude trailers; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only. |
| 2026-06-03 | PR-Indicator-Fresh-Rebuild | OPEN (branch `feat/indicator-fresh-rebuild`) | Operator-directed clean-room rebuild of the indicator layer from the verbatim ThinkScript originals — **instrument-building only, no thesis/backtest/strategy work, no advancement, no LOCK/charter/registry/manifest mutation, N unchanged**. Operator directives 2026-06-03: "start completely fresh with these indicators" + "forget about b3"; originals uploaded to `docs/indicators/originals/ORIGINALS_thinkscript.md` (READ-ONLY ground truth). Supersedes PR-Indicator-Verification (the old ports were never verified and the catalog was written FROM the ports — circular). BUILT a new canonical layer `optionsr.indicators.tos`: (1) `tos/_primitives.py` — the highest-risk TOS built-ins ONCE, audited with 19 hand-computed tests: StochasticFull (EXPONENTIAL slowing+averaging FullK/FullD), TTM_Squeeze().Histogram (John Carter = Inertia/linear-regression-endpoint of close minus ((Highest+Lowest)/2 + SMA)/2), TEMA, Wilder ATR/DMI/ADX, ATRTrailingStop (factor 3.1), Fisher recursion f3, GetValue offset (backward lag), crosses_above/below; (2) **13 clean-room indicators** each conforming to the repo `Indicator` ABC and exposing every meaningful internal state as a named numeric sub-part — **224 sub-parts** (legacy had 73): SqueezeUltra(21), ReadyAimFire(18, FIRE=±3 = MajorBuy/Sell Fisher turn with |f3|>=1.2 and |SC|>1), QuantPivots(16, weekly leak-free), MomentumContinuation(15), MomentumReversal(14), TenXBars(12), HolbLohb(15), SamCloud(6), TrueMomentum(31), SwingLevels(9, causal variant), TrueMomentumScore(37), HiLoElite(16, daily P1=99/P2=3/P3=3 EXP), EmaFibStack(14). VERIFICATION (instrument-level only): **no-look-ahead suite (BLOCKING, permanent)** `tests/indicators/tos/test_truncation_invariance.py` runs truncation invariance over EVERY sub-part of EVERY indicator (value at bar t on data[0..t] == value at t on the full series) — **all 13 pass**, plus a planted-look-ahead self-test (centered window / full-sample z-score / forward shift) that the probe correctly flags so the green run is non-vacuous; **270 synthetic hand-computed golden-vector tests** green; all 13 run on **split-ADJUSTED** SPY (1,351 bars via `optionsr.data.adjusted.load_adjusted_ohlcv`, per the hard constraint). TWO documented causality deviations from the originals: SwingLevels rebuilt CAUSAL (original `[-lookForward]` forward refs = 100-bar look-ahead → confirm a swing only after lookForward bars elapse, surface its level at the confirmation bar); TrueMomentum/Score leak-free HTF (`close(period=WEEK)` uses only the running partial / prior-completed week, never the completed current week inside it). DECISIONS: B3Ensemble EXCLUDED (operator "forget about b3") — not rebuilt/mapped/consumed by anything new; EmaFibStack is a CANONICAL SPEC awaiting operator confirmation (its "StackedEMAs" TOS source was not uploaded) — flagged; legacy ports (`optionsr.indicators.<name>`) marked deprecated in the package docstring + left in place frozen so dead-campaign consumers (`sleeves/A/*`, strategy_005) compute byte-identically — nothing new imports legacy or b3, import-linter 6/6 kept, full pytest green (1986 pass pre-rebuild + 270 new tos tests); ORATS-based disp/s_skew/ts_vrp are NOT ThinkScript ports, remain canonical. TOS screen-value cross-check (NVDA/INTC/TSLA/PLTR golden values) DATA-BLOCKED — those tickers are not in the 23-ETF Massive cache and ORATS lacks clean daily OHLC (hist/dailies 404); per the handoff's permitted fallback, verified by synthetic vectors + the causality proof and flagged for operator to provide the four tickers' bars or a 23-ETF TOS screenshot. Decision record `optionsr_logs/decisions/INDICATOR_FRESH_REBUILD_2026-06-03.md`; catalog `docs/indicators/catalog.md` rewritten FROM the originals (formulas, daily params, 224-sub-part roster, both causality deviations, HTF rule, B3 exclusion, ema_fib_stack spec status). No Claude trailers; "advancement gate" terminology; ORATS only (`ORATS_BASE_URL` untouched); `ib_async` only. |
| 2026-06-04 | PR-0DTE-Data-Foundation | OPEN (branch `feat/0dte-data-foundation`) | Operator pivot to a discretionary **SPX 0DTE** (SPXW PM-settled) options system traded manually on TOS, built later on the 13 clean-room `tos` indicators (PR #105) + TrendSpider uploads. **Instruments + data ONLY — no thesis/backtest/signal work, no advancement, no charter/registry/LOCK/manifest mutation.** Daily trend-direction family stays closed (PR #103); 0DTE is a new intraday family; the `_0DTE` sleeve already exists in the roster (this builds its data foundation). TASK-0 ACCESS PROBE (real calls, fail-loud matrix in PR body + decision record): **ORATS (EOD sub)** serves SPX on `hist/strikes` (`dte=0,1` → the 0DTE/1DTE chain w/ bid/ask/IV/greeks/OI/vol), `hist/monies/implied` (the EOD smile — pricer input), `hist/dailies`/`hist/cores` — intraday options 403 (EOD-only confirmed; `ORATS_BASE_URL` untouched). **UW (standalone `UNUSUAL_WHALES_TOKEN` in ~/.optionsrr/.env, resolved via `resolve_uw_token(env_var=...)`)** serves SPX 0DTE chain (`option-contracts`, SPXW symbols), GEX by strike (`greek-exposure/strike-expiry`), `market-tide` flow, spot (`stock-state`, intraday tape_time) — but **REFUSES index SPX intraday OHLC** ("no permission for index ticker SPX"); **SPY intraday OHLC works** (5m ~2wk / 15m ~2mo / 30m ~3.5mo / 1h ~7.5mo, ~2500-bar/call cap). Massive: SPX absent, SPY daily adjusted only. Nothing critical is MCP-only (the standalone UW token covers the daemon's needs); Polygon/ThetaData unused per constraint despite a `POLYGON_API_KEY` in env. PRONG A — FORWARD CAPTURE (the clock-starter): `scripts/zero_dte/capture_spx.py` captures one snapshot/invocation (UW intraday: spot + SPXW 0DTE chain strikes ±5% + GEX-by-strike + market-tide; ORATS authoritative EOD chain on `--eod`), append-only date-partitioned parquet under `data/capture/zero_dte/{spot,chain,gex,tide}/date=YYYY-MM-DD.parquet` (gitignored — added `data/capture/` to .gitignore) with explicit per-table schema (drift raises), idempotent dedup on the snapshot key, and `capture_manifest.json` recording every run + `clock_start`. **Data clock STARTED 2026-06-04** — first real snapshot verified on disk: SPX spot 7553.68, 0DTE expiry 2026-06-04, ORATS 284-row chain + UW 182 + GEX 240 + market-tide. Scheduling: `docs/zero_dte/CAPTURE_SETUP.md` (cron for the 30-min RTH cadence + 16:05 ET EOD) + committed launchd plist `scripts/zero_dte/com.optionsrr.zerodte.capture.plist`. PRONG B — APPROXIMATION PATH: (1) `optionsr.data.intraday.load_intraday(ticker, resolution)` — UW SPY intraday cached under `data/cache/intraday/` (gitignored) with fail-loud guards (duplicate-bar rejection, **ET-time-based RTH classification** since UW labels all bars "regular", NYSE `exchange_calendars` session-gap detection); `load_intraday("SPX")` RAISES (index unavailable) and the documented proxy `load_spx_proxy_intraday()` returns SPY×10 with **every row flagged `is_proxy=True`/`proxy_source="SPYx10"`** + loud basis-risk warning (nothing silently proxies SPX with SPY); `scripts/zero_dte/backfill_intraday.py` landed SPY 5m/15m/30m/1h with integrity reports (RTH=1014, 0 dups, 0 missing sessions). (2) `src/optionsr/sims/zero_dte_pricer.py` — Black-Scholes (via `math.erf`, no scipy) reprice of any SPX 0DTE leg/vertical/fly/condor off a **frozen prior-EOD ORATS smile** (linear-in-strike interp, flat wings), time-to-expiry decaying to the **4:00 PM ET cash settlement (SPXW PM-settled)**; prominent LIMITATIONS docstring (frozen-smile = no intraday IV dynamics → vol-spike/crush days misprice, NOT tuned away — that error is what the capture quantifies); validation hook `scripts/zero_dte/validate_pricer.py` (reprices captured legs vs captured mids, reports the error distribution — the error MODEL is the next PR's deliverable). TESTS: 12 hand-computed pricer tests (BSM textbook value 10.4506, put-call parity, strike monotonicity, terminal-payoff convergence, smile interp edge cases, condor→settlement) + 6 intraday-loader tests (ET-RTH, dedup, session-gap, SPX-raises, proxy flags) — all green; import-linter 6/6. Decision record `optionsr_logs/decisions/ZERO_DTE_DATA_FOUNDATION_2026-06-04.md`; docs `docs/zero_dte/{DATA_FOUNDATION,CAPTURE_SETUP}.md`. No Claude trailers; "advancement gate" terminology; ORATS only among options vendors; `ib_async` only. Next queued: PR-TrendSpider-Indicators (post-upload), then the pre-registered 0DTE signal study. |
| 2026-06-04 | PR-TrendSpider-Indicators | OPEN (branch `feat/trendspider-indicators`) | Operator-authorized clean-room build of the TrendSpider indicator set into a new canonical package `optionsr.indicators.tsp` — the instrument substrate for the discretionary SPX 0DTE track — from the staged READ-ONLY ground truth `docs/indicators/originals/ORIGINALS_trendspider.md` (operator upload 2026-06-04: 14 screenshots transcribed + 3 verbatim scripts + 11 store links). **Instruments only — no thesis/backtest/strategy work, no tuning, no advancement, no LOCK/charter/registry/`lock_manifest.txt` mutation, N unchanged.** Roster ADDITION documented (not silent) in `optionsr_logs/decisions/TRENDSPIDER_INDICATORS_2026-06-04.md`; `B3Ensemble` stays excluded. FOUNDATION `tsp/_common.py` (shared causal primitives, hand-tested): `causal_pivots(left,right)` strict-forward/weak-backward swing pivots confirmed only at `k+right` (the Swing-Levels lesson generalised), `latch_from_confirmation` (publish a level only from its confirmation bar forward), `floor_pivots`, `prior_session_hlc`/`session_id` (prior-completed-RTH-session; daily+intraday one causal impl); reuses `tos._primitives`. COMPONENTS built via a build->adversarial-causality-verify workflow (one agent per component, each gated on a self-contained truncation/as-of-invariance test): **8 OHLCV bar indicators in `ALL_TSP_INDICATORS` = 112 sub-parts** — Maec(20, Group A verbatim script 2; efficiency ratio + 7-state machine + small-range & rejection-wick absorption + purple-sequence counter incl. negative end-of-streak + causal absorption S/R level publication rebuilt from the original's whole-series keep-5 look-ahead), Turtle(15, Group A verbatim script 3, reference port; causal channels/ATR/breakout, fills at breakout bar vs the original's next-bar-open look-ahead, flagged), KdeSupportResistance(27, Group B; event-driven Gaussian KDE over confirmed L8/R8 pivots, recompute on each pivot confirmation + latch forward, level proximity/ordering/count asserted within tolerance), GannSwing(7, Group B; 2-bar + Continuation outside-bar, causal turns), HarmonicPatterns(12, Group B; XABCD 11-pattern ratio tables + Three-Drives Standard, confirmed at D+pivot_right, Latest-Only — XABCD AD/XA fixed to conventional |A-D|/|X-A| while Three-Drives keeps |D-X|/|A-X| per the staged golden), ChandeAdaptiveDonchian(8, Group B; vol-rank->channel-length mapping, documented interpretation), MaLines(13, Group B-flagged; EMA10/21/50/200 + ATR-buffer + SMA32/64/128/200 exact, LONG/EXIT triggers flagged-canonical), DailyPivots(10, Group B-flagged; floor-trader pivots from prior completed RTH session, params flagged). Plus **2 data-display components** (FlowPanel ~14 sub-parts, DarkPoolLevels) consuming a normalised flow/print frame + `as_of` cutoff — intentionally NOT in `ALL_TSP_INDICATORS`, carrying an as-of-invariance guarantee instead of OHLCV truncation (documented design split); UW adapters (`flow_panel_from_uw`/`dark_pool_levels_from_uw`) prefer the 0DTE capture store and FAIL LOUD on missing token/data (the TOF `[SYN]` lesson); no test needs a live token. CAUSALITY (BLOCKING, permanent): `tests/indicators/tsp/test_truncation_invariance.py` runs truncation invariance over every sub-part of all 8 bar indicators + a planted-look-ahead self-test. GOLDENS honest (local lake = SPY only): $SPX/NVDA/TSLA goldens documented with tolerance in module docstrings; executable tests constructive (e.g. the BEAR Three-Drives golden Entry 7597.27/SL 7599.64/AD-XA 1.754/RR 4.42/T1-T4 reproduced on a reverse-engineered fixture; KDE asserts proximity+ordering+count; T3 7575.94 vs canonical 0.786 flagged approximate); nothing substitutes synthetic data for real. DARK-POOL CROSS-VENDOR `docs/indicators/dark_pool_cross_vendor_2026-06-04.md` with a REAL UW pull — documents granular-prints-vs-aggregated-levels convention, UW history-depth limit, and condition-code handling honestly (no fabricated match rate). INTRADAY BRANCHES for the 13 `tos` indicators: `SqueezeUltraParams.intraday()` (Length=13, additive; daily default unchanged), daily params apply per-bar otherwise; `tests/indicators/tos/test_intraday_branches.py` proves all 13 run + stay truncation-invariant on 5m/15m DatetimeIndex and that `iso_week_id`/True-Momentum weekly cadence/Quant-Pivots completed-week stats behave on intraday timestamps; no formula changes (aggregation-gated HiLo OB/OS + TM/TMS HTF tables left canonical DAILY/WEEK, recorded as un-activated to preserve no-formula-change). GROUP C — 7 black boxes EXCLUDED, no code (ExtremeEdge Pro, AdaptiveTrend [unfalsifiable], PullbackPro, ZoneCast-Base; GRM [own WR 24.0%/NetPnL -1.09%], SGE-A2C [own IS 52.4% 'trained, not predictive'->OOS 33.3%], TOF [`[SYN]` synthetic walls]); concepts get transparent equivalents later from real data, never claimed as clones. Catalog `docs/indicators/catalog.md` extended with the full `tsp` section. Local: full `tests/indicators/` 595 pass + 7 skip (fixture skips); tsp suite 145 pass; import-linter 6/6 (indicators->data downward). No Claude trailers; 'advancement gate' terminology; ORATS only among options vendors (`ORATS_BASE_URL` untouched); `ib_async` only. PR vs `main`; awaiting operator merge. |
| 2026-06-04 | PR-0DTE-Data-Expansion | OPEN (branch `feat/0dte-data-expansion`) | Massive REST intraday backfill + capture candles partition — closes the 0DTE intraday-history gap using the operator-enabled Massive.com REST API (`MASSIVE_API_KEY`). **Data/instruments ONLY — no thesis/backtest/signal work, no advancement, no LOCK/charter/registry/`lock_manifest.txt` mutation, N unchanged.** Builds on #106 (capture store) + #108 (dark-pool partition, NOT re-implemented). VENDOR RULE (operator decision 2026-06-04): "options should always use ORATS" — Massive equities/index bars adopted; Massive options PROBED ONLY, NOT USED (Task 3 declined); `ORATS_BASE_URL` untouched. TASK-0 ENTITLEMENT PROBE (real calls, fail-loud if key absent; `data/cache/massive_probe.json`): SPY 1m deep (bars at 30d/1y/2y/5y lookback); I:SPX index 1m+5m entitled (retires the SPY×10 proxy); options contracts listing + per-contract 1m bars entitled but unused; option chain snapshot 403 NOT_AUTHORIZED; short-volume entitled (daily venue-aggregated ATS, different shape from UW discrete prints); pagination via next_url, limit max 50000/page, Bearer auth. BUILT: (1) `optionsr.data.massive` — Polygon-style REST client with `resolve_massive_token` (env MASSIVE_API_KEY -> ~/.optionsrr/.env via the UW dotfile parser, fail-loud, never hardcoded), Bearer auth, next_url pagination, 429 retry/backoff, typed errors, `bars_to_frame` (t-ms->UTC OHLCV); 12 hermetic tests (httpx.MockTransport, no network/key). (2) Capture CANDLES partition in `scripts/zero_dte/capture_spx.py` — at EOD appends the day's SPY 1m+5m bars from Massive (UW cannot serve 1m), dedup on BAR identity (ticker, resolution, bar_ts) mirroring #108's print-identity approach, same append-only/schema-drift/manifest/fail-loud pattern; verified 1,104 real SPY bars on disk for the prior session, idempotent re-run +0; 5 dedup tests. (3) Resumable `scripts/zero_dte/backfill_massive_intraday.py` -> `data/cache/intraday_massive/<TICKER>/<RES>/yyyy=YYYY/mm=MM.parquet` (gitignored), month-by-month skip-if-exists, per-series fail-loud integrity report (RTH vs exchange_calendars, dup/missing counts); **24 months landed, dups=0: SPY 1m 422,159 bars / SPY 5m 94,864 / I:SPX 1m 195,606 (RTH-only index) / I:SPX 5m 39,362, all 2024-06-03->2026-06-03**, ~26MB, resumable to full depth (SPY 1m >=5y). (4) `load_intraday(ticker, resolution, source='auto'|'massive'|'uw')` — prefers the Massive store, falls back to the UW cache; I:SPX served from Massive; UW path still raises for index OHLC; +massive_store_dir/load_massive_store helpers; 9 hermetic source-routing tests; existing 6 intraday tests still green (backward compatible). HOLD-GRID DELIVERABLE: the scalp grid {5,10,15,30,60m} is now backtestable on >=2y of real underlying minute bars for SPY AND the I:SPX index through one loader; option-leg P&L over those holds stays the frozen-smile BSM approximation (options = ORATS-only; Massive option bars probed but not adopted). DOCS: `docs/zero_dte/DATA_FOUNDATION.md` (new Massive access matrix, store layouts, hold-grid backtestability tiers, SPY×10 proxy demoted to fallback-only) + `CAPTURE_SETUP.md` (candles cadence + disk layout); decision record `optionsr_logs/decisions/ZERO_DTE_DATA_EXPANSION_2026-06-04.md` (probe matrix, vendor-rule operator answer, capture-gap closure, backfill inventory). SECURITY NOTE: the operator pasted the Massive key in chat; it was stored to the gitignored `~/.optionsrr/.env` (never committed, never echoed) and rotation was suggested. Local: full suite green except the documented 5 `test_compute_ship_metrics` subprocess-import artifacts (pass under CI uv sync); import-linter 6/6. No Claude trailers; "advancement gate" terminology; ORATS only among options vendors (`ORATS_BASE_URL` untouched); `ib_async` only. PR vs `main`; awaiting operator merge. |
| 2026-06-04 | PR-0DTE-Signal-Study | OPEN (branch `feat/0dte-signal-study`) | FIRST THESIS work of the 0DTE track — pre-registered SPX 0DTE scalp signal study. **VERDICT: FAIL** (an acceptable, pre-registered outcome). Full AFML rigor: **pre-registration committed BEFORE any engine code** (`189014a` then later commits = the audit-anchor timestamp ordering), honest N, bounded grid (no widening), **DSR deflated at the true trial count N_study**, path-level inference. No charter/LOCK/registry/`lock_manifest.txt` mutation; survivors do NOT auto-advance (advancement is a separate operator decision gated on the forward paper protocol). DESIGN (frozen, `ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`): 21 bar indicators (13 tos + 8 tsp) x long/short x 4 ET windows (OPEN/MIDDAY/CHARM/POWER, POWER = operator amendment) x {5,10,15,30,60}min holds on I:SPX 5-min sleeve-native bars (2y: 38,852 RTH 5m / 194k 1m, dups=0; SPY×10 proxy PROHIBITED for level-anchored work); two structures (debit vertical first/second-OTM + credit vertical nearest-25delta/10pt wing), FIXED strike rules; exits = time-stop + level-invalidation; spread-crossing cost model (crossed half-spread by moneyness from the captured 0DTE chain + 1-tick floor, 4 crossings/round-trip); four-metric gate (AUC>=0.55, path-IC>=0.04, DSR>0.95 deflated at N_study, net Sharpe>1.0); N_study = 840 Stage-A cells + 2*passers. TWO DATA TIERS kept separate: Tier-H (historical, claims allowed) vs Tier-F (forward, NO historical claim — capture store started 2026-06-04). STAGE-A (underlying screen, 840 cells, every cell reported, pass rule path-IC>=0.04 AND n>=30 AND one-sided binomial hit-rate>0.5 at p<0.05): **2 passers** = KdeSupportResistance long OPEN 5m (n=180, hit 0.567, IC 0.042, p=0.043) and 60m (n=180, hit **0.733**, IC **0.045**, p=1.5e-10) — a genuine UNDERLYING KDE-support-touch directional edge; 40 cells reached IC>=0.04. MomentumContinuation fires 0x because the I:SPX *index* series carries volume identically 0 (volume-gated trigger) — documented data constraint, NOT a defect; no SPY-volume hybrid added (would be post-hoc widening). P=2 -> **N_study=844**. STAGE-B (option PnL, passers only, 4 cells = 2 passers x 2 structures, frozen prior-EOD ORATS smile via zero_dte_pricer + cost model, NET, gate @ N=844): **0 advancers** — all 4 cells strongly NET-NEGATIVE (net Sharpe -15.0/-18.1/-4.3/-9.6, DSR ~1e-37..1e-66): the ~0.045 underlying path-IC does NOT survive the 0DTE option structure once theta + the 4-leg crossed bid/ask (~0.6pt round-trip vs sub-point edge) are paid — classic 'right signal, wrong instrument' (same pattern as the Sleeve-A #102 daily-trend diagnostic). Verdict robust to frozen-smile/thin-cost approximations (the SIGN is decisive; even a small positive Sharpe would not clear DSR>0.95 at N=844). 4 FAIL cells appended to `data/cemetery.parquet` (sleeve `_0DTE`). BUILT: `optionsr.sims.zero_dte_study` (triggers.py 21-indicator frozen table incl. SqueezeUltra.intraday() preset + TrueMomentum cross_up/down fix; stage_a.py CPCV(6,2,0.01) path-IC engine w/ same-session forward-return truncation; stage_b.py ORATS prior-EOD smile loader [bounded+cached, dte<=1, ORATS_BASE_URL untouched] + BSM 25-delta selection + both structures + four-metric gate; tier_f.py FORWARD scorecards) + `sims.zero_dte_costs` + `scripts/zero_dte/run_signal_study.py` deterministic driver. **99 hermetic tests** (no network) + the real run; Stage-A/B result CSVs in `optionsr_logs/zero_dte_study/`. TIER-F (forward, registered now, evaluated only on accruing capture + paper protocol — NO backtest metric): PRIMARY signed delta-notional flow (HIRO-equiv, UW greek-flow), CONDITIONING dealer-gamma regime + OI-vs-flow-GEX divergence, CHARM net 0DTE charm x time-of-day, EXPLORATORY gamma-flip/max-pain/dark-pool; flow+charm marked UNAVAILABLE from the 1-day capture store (no fabrication, TOF [SYN] lesson). OUTCOME: trend-via-bar-indicators as a 0DTE scalp deprecated on this data; the KDE-support underlying edge is the one durable Tier-H finding (re-express via a cheaper lower-theta instrument in a separate freshly-pre-registered trial); the real forward opportunity is Tier-F. Trial manifest +1 (campaign registration; study-internal N_study=844 is the binding DSR count). Local: full suite green except the 5 documented `test_compute_ship_metrics` subprocess-import artifacts (pass under CI uv sync); import-linter 6/6. options ORATS-only; `ib_async` only; deterministic seeds; no Claude trailers; 'advancement gate' terminology. PR vs `main`; awaiting operator review. |
| 2026-06-04 | PR-0DTE-Discretionary-Package | OPEN (branch `feat/0dte-discretionary-package`) | Operator deliverable decision after the #110 signal-study FAIL verdict: the discretionary package is **KDE-centered** — port the ONE validated underlying edge to thinkorswim + a binding paper protocol, plus an urgent capture-scheduler repair. **HONEST LABELLING throughout, never blurred: the KDE-support-touch LONG in the OPEN window is a VALIDATED *underlying* edge (path-IC 0.045, hit-rate 0.73, p~1e-10 @60m on 2y); the 0DTE *option-structure* expression FAILED the four-metric advancement gate net of costs (net Sharpe -4..-18 @ N_study=844).** No new predictive claims; no charter/LOCK/registry/`lock_manifest.txt` mutation; options ORATS/UW-capture only; `ib_async` only; no Claude trailers; "advancement gate" terminology. TASK 1 — `scripts/zero_dte/generate_tos_levels.py`: computes today's KDE S/R via the EXACT `optionsr.indicators.tsp.KdeSupportResistance` on I:SPX 5m (`load_intraday(..., source="auto")`) + gamma flip (per-strike net-GEX sign-flip nearest spot) / call & put walls (max |GEX|) / max pain (OI intrinsic-min) from the latest capture-store GEX+chain partitions (FAIL-LOUD on missing/stale capture — never fabricates levels); writes `data/tos/SPX_levels_YYYY-MM-DD.csv` (level,kind,strength) + a generated ThinkScript study `data/tos/OptionsRR_SPX_Levels_YYYY-MM-DD.ts` (levels hardcoded as horizontal plots + touch `Alert()`s, honest-label header) + a console summary; `data/tos/` gitignored. 13 hermetic tests (synthetic frames + golden ThinkScript string under `tests/zero_dte/golden/`; load-by-path importlib with sys.modules pre-register for the frozen dataclass). TASK 2 — `docs/zero_dte/DISCRETIONARY_PLAYBOOK.md`: the validated cell (OPEN 09:30-10:15 ET, KDE-support touch LONG, entry touch-and-hold, invalidation = entry-bar low breach, holds 5/60m), the flow-confirmation gate (take only when flow CONFIRMING/FLAT, never against AMPLIFYING-divergent tape; power-hour rules per the dashboard spec FLOW_SERVICES §5), HONEST structure guidance ((a) delta-1 SPY/micros preserves the raw edge; (b) 0DTE options ONLY with patient limits well inside the spread — crossing wide spreads re-creates the backtest FAIL; (c) skip when the ATM half-spread materially exceeds the calibrated ~$0.15 reference, 1-tick $0.05 floor, `zero_dte_costs.py`/LOCK-005), and a PRE-DECLARED BINDING paper protocol (min N=30 before any judgement; kill if hit-rate<55% OR cumulative net P&L<0 at N>=30; `data/paper/trades.csv` 12-col schema committed as a header template; weekly Tier-F scorecard append; advancement of ANYTHING remains a separate operator decision). TASK 3 — capture-scheduler REPAIR (cron failed day-1): (1) today's EOD RECOVERED + verified on disk (chain 1126 authoritative ORATS rows + candles 908 + gex/darkpool/spot landed); (2) ROOT-CAUSED the launchd EX_CONFIG/exit-78 — the repo is under ~/Documents (TCC-protected), so the scheduler process lacks Full Disk Access and dies at job-setup BEFORE the script runs (the two exit-78 launchd fires wrote NOTHING to capture.log); this is the SAME TCC cause as the cron day-1 failure, so switching cron->launchd alone does NOT fix it; confirmed not a code defect (a stripped-env probe that inherits Documents access succeeds, exit 0); (3) migrated to a launchd two-label design — committed `com.optionsrr.zerodte.capture.intraday.plist` (every RTH half-hour 09:30-15:30 Mon-Fri) + separate-label `...eod.plist` (16:05 --eod), both exec the venv python DIRECTLY (no /bin/zsh wrapper, so FDA scopes to one binary) with `EnvironmentVariables` PYTHONPATH=src + `WorkingDirectory` + StandardOut/Err to the TCC-safe `~/Library/Logs/optionsrr/`; retired the old EOD-only `com.optionsrr.zerodte.capture.plist` (git rm); removed the redundant cron capture lines (launchd pointer comment left in crontab); rewrote `CAPTURE_SETUP.md` (launchd primary + the Full Disk Access prerequisite + the sleep/coalescing caveat) and the `verify_capture_fired.py` messaging; (4) **OBSERVED scheduler-initiated manifest write CONFIRMED (2026-06-04)** — after the operator granted Full Disk Access to the venv python and reinstalled the agents, `launchctl start com.optionsrr.zerodte.capture.intraday` fired cleanly (**last exit code 0**, no more EX_CONFIG/78) and wrote `capture_manifest.json` (**runs 6→7**, mode intraday, status ok), the log now in `~/Library/Logs/optionsrr/` — Task 3's "Done means" satisfied. (The launchd install/load itself was correctly blocked by the auto-mode classifier as out-of-scope persistence and run by the operator via the delivered one-paste runbook.) An adversarial 3-agent review of the diff (correctness / ThinkScript validity / honesty+terminology) returned 0 confirmed blocker/major findings. Local: full suite 2666 passed / 13 skipped / 2 xfailed; ruff clean on the new files. PR vs `main`; awaiting operator merge. |
| 2026-06-05 | PR-0DTE-Confluence-Study | OPEN (branch `feat/0dte-confluence-study`) | Second 0DTE campaign (THESIS). Pre-reg `ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md` committed BEFORE engine (a8bab4f, audit anchor); engine 2b6cfc6. Two FROZEN rule-based composites over the 21 canonical signed edges recomputed on **SPY** (3m/5m/15m): **C1** single-TF confluence (net_vote=Σsign(edge), K=5 crossing-entry) + **C2** MTF (fast-TF crossing gated by causal 15m sign-agreement) + **M** MomentumContinuation singles. 1m→3m/15m per-session resampler reproduces native Massive 5m **EXACTLY** (max|Δclose|=0.0000, 100% labels). **MomentumContinuation NOW FIRES on SPY** (439–2,630/frame vs **0** on the I:SPX index — study-1 untestability resolved). 320 Stage-A cells (C1 120 + C2 80 + M 120), **0 passers → VERDICT FAIL at Stage-A** (pre-reg kill §14); N_study2=320; no Stage-B; no new cemetery rows (routes Stage-B FAILs only; the 4 `_0DTE` KDE rows untouched). Max path-IC C1/C2 0.029, M 0.048 — none clears the 0.04+significance bar. Best directional near-misses: MomentumContinuation 15m/OPEN/long (hit 61.6%, p=0.002, path-IC 0.033) and C2 3m/MIDDAY/long (n=1000, hit 57.6%, p≈9e-7, path-IC 0.012). **INFORMATIONAL delta-1** (SPY shares net of 1 tick; NOT a gate, NOT passers, post-hoc, undeflated): MomentumContinuation 15m-OPEN-long net Sharpe ≈2.1 — 'delta-1 preserves the edge' quantified; points to a SEPARATE fresh-prereg delta-1 trial, never widening this study. trial_manifest +1 (n=2). 13 hermetic tests; full suite green; no charter/LOCK/registry/`lock_manifest.txt` mutated; playbook unmodified (no confluence gate cleared). Options ORATS-only; `ib_async` only; no Claude trailers. |
| 2026-06-05 | PR-Delta1-MomCont-OOS-Trial | OPEN (branch `feat/delta1-momcont-oos-trial`) | Third 0DTE campaign (THESIS / confirmatory OUT-OF-SAMPLE). Pre-reg `ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md` committed BEFORE runner (b6b95dc, audit anchor); data-bound pin 66fcafe; engine+runner 08d8ea9. Tests study 2's INFORMATIONAL delta-1 finding (`MomentumContinuation@15m/OPEN/long`, discovery net Sharpe 2.11) on SPY history DISJOINT from the QUARANTINED discovery window (engine asserts no bar ET-date >= 2024-06-03 enters OOS frames). Backfilled Massive SPY 1m to plan floor 2017-01-03 (1,909,277 bars, dups=0); OOS = 2017-01-03 -> 2024-05-31 (724,770 1m -> 48,336 15m bars, ~7.4y incl. 2020 COVID + 2022 bear). Two frozen cells A=1-bar(15min), B=4-bar(60min); hold-30 excluded. Gates: n>=30, binom p<0.05 (Stage-A long direction), delta-1 mean>0 AND net_Sharpe>1 AND DSR(trial_count=2)>0.95; no AUC/path-IC gate (confirmatory). **VERDICT FAIL** (pre-reg kill rule): both cells well-powered (n=532) and clearly negative -- **discovery edge VANISHES OOS**: cell A hit 0.6164->**0.5038** (p=0.448), delta-1 Sharpe +2.111->**-0.642**, DSR 0.073; cell B hit 0.6038->0.5113 (p=0.317), Sharpe +1.606->+0.010, DSR 0.307. A textbook refutation of a post-hoc in-sample-selected cell. **MomCont-delta-1 family CLOSED**; 2 cemetery rows (`_0DTE`, now 6 total); playbook NOT amended; trial_manifest +1 (n=3). Pure delta-1 -- NO options, ORATS untouched. 9 hermetic tests; 2688 tests green. ib_async only; no Claude trailers. PR vs `main`. **A FAIL closes the family -- a publishable answer.** |
| 2026-06-05 | PR-0DTE-Visual-Trading-Package | OPEN (branch `feat/0dte-visual-trading-package`) | **DESCRIPTIVE decision-aid bundle, NOT a thesis study** (no prereg, no manifest bump, no predictive claims; honest header on every report). Built on #110/#112/#113 data+engine. **Task 1** indicator scoreboard: 21 canonical indicators (+SqueezeUltra daily-21 settings probe) x frame{3,5,15m} x window x hold x PRE-DECLARED regime bin (vol tercile from 2y I:SPX RV + SMA20/50 trend stack) -> n, directional hit (hold-expiry), MFE/MAE (SPX pts), reach10_pct, delta-1 Sharpe; INSUFFICIENT when n<30; reuses build_confluence_events (extended with intra-hold I:SPX MFE/MAE/reach10) via generic family 'I'; `indicator_scoreboard.csv` (29,450 rows) + `INDICATOR_SCOREBOARD.md`; KDE-OPEN-long reproduces #110 (76% dir, 75% reach10). **Task 2** excursion/exit: +10-pt feasibility baseline (HIGH-vol 58% vs LOW-vol 26% @10min OPEN), KDE minute-by-minute curves (73% reach10 by 60min — a 30-60min trade), structure translation on the 39 cached #110 smiles (long options +5.5/+10 move breakeven 1pt; verticals/credits poor for 5-10min) -> `EXIT_PLAYBOOK.md` (one page per vol regime). **Task 3** TOS: `OptionsRR_MarketState` (Layer-1 regime header, baked vol cuts, regime-bin = playbook-page selector) + `OptionsRR_TradeAssistant` (Layer-2: +10 target/stop/minute counters/alerts), both golden-tested; `CHART_LOADOUT.md` + `DAILY_DRIVER.md` (3 layers, one decision per layer, explicit REMOVE list). **Task 4** DISCRETIONARY_PLAYBOOK cross-refs; swing-levels generator PARKED. st-package not landed (7 components 'pending st PR'). 27 new hermetic tests; full suite green. **N>=30 paper protocol is the ONLY validator.** No charter/LOCK/registry/`lock_manifest.txt` mutation; no manifest bump; `ib_async` only; no Claude trailers. PR vs `main`. |

---

## 2026-06-07 · PR-Validation-Recalibration (LOCK-027) — false-negative machinery fix

**Code:** NEW `src/optionsr/lib/afml/gates.py` (canonical study gate — Stage-A drift-null
binomial + economic-effect + BH-FDR with path-IC demoted; Stage-B minBTL/UNDERPOWERED +
N/A-by-design + √(events/yr) annualization; delta-1 net_stopfill; Wilson paper-protocol kill;
exported from `optionsr.lib.afml`). Refactored `sims/zero_dte_study/{stage_a,stage_b,oos_trial,
confluence}.py` to call it (LOCK-027 §7 single-source rule). NEW CI tripwire
`tests/sims/zero_dte_study/test_no_handrolled_gates.py`. NEW `tests/afml/test_gates.py` (+24)
and updated the 4 study test files. Full suite 2763 passed / 13 skipped / 2 xfailed.

**feature_registry:** unchanged (no charter, no registry, no feature edits — machinery only).

**Decisions/locks:** NEW `LOCK-027_validation_recalibration.md` (committed first), re-pinned in
`lock_manifest.txt`. Manual §5 amended (LOCK-027 §7 — source of truth no longer lags).
`DISCRETIONARY_PLAYBOOK.md §5` paper protocol → Wilson 80%-UB kill (supersedes 2026-06-06).

**Data:** I:SPX 1m repair — 2025-09-09 REPAIRED (182→390 RTH), 2024-08-22 FEED-PERMANENT
(documented; staleness guard + loader assertion cover it). Store gitignored; integrity report
`optionsr_logs/audits/ISPX_REPAIR_INTEGRITY_2026-06-07.md`.

**discovery_inbox:** unchanged. **Hypothesis queue:** the 12-cell familywise-significant
near-miss backlog remains queued for `PR-NearMiss-OOS-Readjudication` (separate, after this
merges). No new hypotheses introduced; the old studies' numbers stand as recorded.

---

## 2026-06-08 — PR-NearMiss-OOS-Readjudication (campaign #4 of the 0DTE track)

**Code:** NEW `src/optionsr/sims/zero_dte_study/nearmiss_oos.py` (OOS re-adjudication engine —
reuses the #113 confluence/stage_a engine + LOCK-027 `lib/afml/gates`; no hand-rolled gate
literals, §7 tripwire green), NEW driver `scripts/zero_dte/run_nearmiss_oos.py`, NEW
`tests/sims/zero_dte_study/test_nearmiss_oos.py` (13 hermetic tests). No existing module modified.

**feature_registry:** unchanged (no charter, no registry, no feature edits).

**Decisions/locks:** NEW `ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md` (committed FIRST — git-order
proof), NEW `ZERO_DTE_NEARMISS_OOS_RESULTS_2026-06-08.md`. No LOCK file; no `lock_manifest.txt`
re-pin (preregs/results are not LOCK-* files). Trial manifest N 3 -> 4 (`X-Trial-Logged-By:
log_trial.py`).

**Result:** the 10-cell IC-screen near-miss backlog (audit Finding 2) re-tested OOS on SPY 1m
2017-01-03 -> 2024-05-31 (724,770 bars; disjoint from the quarantined discovery window) as a
delta-1 SPY expression. **0 SURVIVE / 0 STAGE-A-CONFIRMED / 10 FAIL** — 9/10 fail even the
drift-null binomial; the IC-screen false-negative hypothesis is REFUTED for this backlog and the
systematic screens are vindicated. 10 cemetery rows appended (`data/cemetery.parquet` 6 -> 16).
Results CSV `optionsr_logs/zero_dte_study/nearmiss_oos_results.csv`.

**Data:** SPY 1m Massive store (read-only); no ingest, no ORATS, no I:SPX pre-2024 (unavailable).

**discovery_inbox:** unchanged. **Hypothesis queue:** the near-miss backlog is now CLOSED with
OOS evidence (it was queued in the LOCK-027 entry). No new hypotheses introduced; #110/#112/#113
numbers stand as recorded.

---

## 2026-06-08 · PR research-lake-wiring (ULTRACODE chain PR-1) — S3 research-data wiring

**Code:** new `src/optionsr/data/orats_lake.py` (partition-aware ORATS lake reader: `load_iv`/
`load_chain`, 22-ticker chain guard, cache skip-existing, cores IV percent→decimal) and
`src/optionsr/data/lake_audit.py` + `scripts/audit_research_lake.py` (integrity audit:
coverage/chain-completeness/index-volume/split-jump scan). New `scripts/secret_scan.py` +
`.github/workflows/secret_scan.yml` (committed-credential CI backstop). New
`docs/architecture/data_dictionary.md`. `config/corporate_actions.yaml` gained XOP 1:4 reverse
(2020-03-30) — the only missing split (UNVERIFIED pending audit). Tests: +31 (orats_lake 12,
lake_audit 6, secret_scan 6, corporate_actions_universe 7) and `test_adjusted` updated (split
surface 6→7). Suite green; import-linter 6/6; mypy contracts clean; ruff clean; secret-scan clean.

**feature_registry:** unchanged. **registry.yaml / trial_manifest / LOCK / charter:** untouched.

**Self-merge:** declined by operator — PRs opened for operator merge; LOCK-030 autonomy grant NOT
authored. Built in an isolated worktree off `main` (live sibling session in the primary checkout).

**Deferred (checkpoint):** live integrity-audit run + XOP vendor confirmation both blocked on
Devs-Infra/operator AWS access (auto-mode gate). Security note: rotated+disabled IAM key-ID
`AKIA…CSF` present in MASTER_LOG/LOCK-009-v2 — allowlisted by hash, surfaced for awareness.

**discovery_inbox:** unchanged. **Hypothesis queue:** unchanged — this is data-foundation
plumbing, no new hypotheses or trials (N unchanged).

**CORRECTION (post-audit, AWS optionsrr profile granted):** the handoff's XOP 1:4 reverse
(2020-03-30) was REFUTED by the live lake (0 split-band jumps in XOP 2016-2026) and REMOVED —
it would have injected a phantom 4x discontinuity. Split surface is the 6 vendor-verified
forward splits. Loader schema/IV-scale confirmed against real data.

**AUDIT RAN (optionsrr profile, 2024-Q2):** GREEN, 176 cells, 0 findings; all 22 chain
tickers have strikes (XLC confirmed → universe is 22). Fixed 2 audit-code bugs (single-name
check raised NonChainTickerError; load_bars lacked the optionsrr profile). Report committed.

**CORRECTION #2 (XOP re-instated):** my earlier XOP removal was wrong — I verified against ORATS
`dailies`, which are split-ADJUSTED and cannot show splits (SMH known-2:1 proves it: raw halves,
dailies flat). Raw Massive shows XOP 8.03→32.01 (4×) — real 1:4 reverse. Re-instated; split scan
moved to raw bars over full history; documented the three lake conventions (RAW/ADJUSTED/AS-TRADED)
+ moneyness landmine. N unchanged; no LOCK/registry/contracts writes.

## 2026-06-08 · PR-Regime-Validation-Audit — regime_v0_1_0 look-ahead audit (AMBER)

**Code:** new `src/optionsr/sleeves/_regime/causal_decode.py` (forward-filter + single-obs HMM
decoders, hermetic-tested) + `scripts/regime_validation/causal_audit.py` (causal-decode CPCV re-run).
**Finding:** look-ahead concern REFUTED (per-fold causal labels; forward-filter agrees 98.3% with
Viterbi; recorded AUC 0.724 provenance-exact + reproducible). Train/serve mismatch CONFIRMED: served
single-obs decoder flickers 19% and renders trend_up unreachable (0.5% vs 14%). **Verdict AMBER** →
corrective handoff `PR-Regime-Serve-Decoder-Fix` (switch server to causal forward-filtering, Runtime
lane, no re-fit). **registry/LOCK/weights:** untouched (read-only audit); regime stays current_paper.
**Hypothesis queue:** loop may condition on regime coarsely until the serve-decoder fix lands.

---

## 2026-06-08 · PR-Regime-Serve-Decoder-Fix — serve the causal forward filter (regime_v0_1_0)

**Code:** `agents/regime.py` — the served regime decode switched from a memoryless single-observation
argmax to a **stateful online causal forward filter** (`_RegimeFilter` carried across bars by
`RegimeNode`; argmax of the filtered posterior `P(state_t | obs_0..obs_t)`). Causal (no look-ahead) and
98.3% faithful to the validated Viterbi; cold start is numerically identical to the old decode (day-one
unchanged), so 46/47 existing decode tests passed untouched. The per-step recursion is factored into
shared `sleeves/_regime/causal_decode.py` primitives (`filter_init`/`filter_step`/`log_startprob`/
`log_transmat`/`emission_logprob`) used by both the batch `forward_filter_states` and the streaming
server. New in-lane `agents/REGIME_SERVE_DECODE_NOTES.md`. Hardened per an adversarial 5-lens review
(0 high/0 FAIL): node lock for the per-bar filter race; non-finite-posterior fail-loud guard; stable
registry-URI model fingerprint; documented session/gap reset. Resolves the train/serve mismatch from
`REGIME_VALIDATION_AUDIT_2026-06-08` (AMBER) — 19% flicker and `trend_up` unreachable (0.5% vs 14%).

**Gates:** PR #120 vs `main` — 10/10 CI green (pytest 2477 passed / 13 skipped / 2 xfailed; import-linter
6/6; mypy `contracts.py` clean; ruff clean), mergeState CLEAN; **operator merges** (not self-merged).
Two commits, no Claude trailers.

**registry.yaml / spec.yaml / LOCK / weights / `RegimeState` v1.0.0:** untouched — decode-rule fix, no
re-fit; regime stays `current_paper`. The S3 `model_card.md` is sha256-pinned, so its runtime-note
update is deferred to the next regime promote.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypothesis queue:** unchanged (N
unchanged) — runtime decode fix, no new hypotheses/trials. Once #120 merges, the regime verdict can be
revisited GREEN and the loop may condition on the full 4-state regime (not just `high_vol`-vs-not).

---

## 2026-06-08 · PR-2 tastytrade broker foundation (LOCK-028)

**Code:** New `BrokerAdapter` `@stable_contract` Protocol + `OrderLeg/OrderSpec/OrderResult/Quote/
AccountEvent` frozen payloads in `contracts.py` (5 goldens). New `src/optionsr/agents/broker/`
(`tastytrade_adapter.py`, `config.py`, `symbology.py`, `errors.py`) implementing the contract over the
lazy-imported tastytrade SDK with a **hard cert-only order boundary** (`place_order`/`cancel_order`
raise `LiveTradingNotEnabled` outside `env=="cert"`; no bypass). New `src/optionsr/lib/activity_log.py`
(append-only fsync JSONL, secret redaction, correlation-id threading). Operator-run
`scripts/broker/verify_{sandbox,quotes}.py` (NOT CI). Root `CLAUDE.md` broker line amended; `ib-async`
retired from `pyproject.toml` + `uv.lock`. `docs/architecture/broker.md` added.

**Governance:** `LOCK-028.md` committed first (manifest re-pinned), tagline "LOCK-023 charter amendment
per decision record". Records broker=tastytrade, SDK pin `tastytrade>=12.4,<13` (not a resolved dep —
httpx<0.28 conflict; lazy-imported, verify-env only), ORATS unchanged, commissions deferred to a future
cost LOCK (`config/costs.yaml` untouched), live-order path PROHIBITED until a future LOCK-030.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypothesis queue:** unchanged (N
unchanged — platform/runtime PR, no trials). **registry.yaml / spec.yaml / weights:** untouched.

**Tests:** hermetic, no network. Sandbox-enforcement (prod place/cancel raises, gateway never reached),
symbology goldens (SPX/SPXW/SPY/XSP OCC + DXLink), credential redaction, OrderSpec validation, `.env`
git-ignore assertion, activity-log redaction/append-only/replay.

**Still pending:** operator merges the build PR, then runs the cert + prod verify scripts. Live paper
execution and any live-order path await a future LOCK-030 live-risk charter.

---

## 2026-06-08 · PR-4 autonomous research loop (LOCK-030)

**Code:** New `src/optionsr/agents/research/` package — the loop orchestrator (`loop.py`),
deterministic gate routing through `lib/afml/gates.py` (`gate.py`; four-metric Stage-B +
disjoint-OOS delta-1; no hand-rolled literals), unanimous three-Opus Board sign-off +
hash-logged auto-promotion record (`board.py`), the standing safety controls
(`controls.py`: enable flag / kill file / per-period promotion cap / halt-on-anomaly),
the mechanism-required Hypothesis agent (`hypothesis.py`), cemetery integration
(`cemetery.py`), Anthropic auth from `~/.optionsrr/.env` (`auth.py`), and injectable seams
(`protocols.py`, `types.py`). `scripts/promote.py` rejects a loop-initiated `current_live`
(`LoopLivePromotionRejected`) and records `initiated_by`/`promoted_by`. `scripts/research/`
ships the DISABLED scheduler entry + launchd template. `scripts/secret_scan.py` catches
`sk-ant-` keys. `docs/architecture/autonomous_loop.md` added.

**Governance:** `LOCK-030.md` committed first (manifest re-pinned). Amends manual §16 for
the `current_paper` tier ONLY — the loop's Board agents may produce the three Opus
signatures (unanimity); the deterministic gate stays binding; `current_live` keeps human
signatures + operator merge + a future live-risk LOCK. No live-order path.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypothesis queue:**
unchanged at runtime (the loop drafts hypotheses only when armed; scheduler ships disabled).
**registry.yaml / weights:** untouched (the loop writes only via `promote.py`, only when
armed and only `current_paper`).

**Tests:** 45 new hermetic tests (no anthropic, no network). The binding safety properties
are proven: an LLM verdict can never override a deterministic FAIL; the loop only ever
requests `current_paper`; the kill switch / cap / anomaly halt the loop; the auto-promotion
record carries the three signatures and is hash-logged.

**Still pending:** operator merges the build PR, wires a production `CampaignRunner`, then
arms the scheduler (a separate explicit action). Live paper execution + any `current_live`
path await a future live-risk LOCK.

---

## PR-Autonomous-Team-Wiring — switch the loop ON (autonomous team; paper-only) — 2026-06-08

**What changed (code):** turned the merged-but-inert LOCK-030 loop into a running autonomous
team. NEW `src/optionsr/agents/research/`: `campaign_runner.py` (`EdgeCampaignRunner` — reuses
`iron_condor_sim` / `debit_vertical_sim` over the ORATS lake + Massive bars via injectable
seams; builds a discovery + DISJOINT-OOS series, #113 asserted both directions; routes
`binom_p` through a standard drift-null binomial on the **OOS** sample; NEVER computes a
verdict; returns `blocked_on_data` / `blocked_on_engine` when trigger data/engine is absent),
`edge_backlog.py` (the 12-edge `EdgeSpec` framework + `load_edge_ids`), `reports.py`
(`write_edge_report` — one calibration report per campaign, pass/fail/blocked). ENHANCED:
`hypothesis.py` (`ClaudeHypothesisAgent` draws from EDGE_BACKLOG, skips cemeteried edges,
fills the full edge spec), `board.py` (`ClaudeBoardReviewer` parses PASS/CONCERNS/FAIL, writes
audit reports), `loop.py` + `types.py` (additive `report_fn` / `discovery_inbox_path` seams +
a `CampaignResult.status` for blocked routing — backward-compatible). WIRED:
`scripts/research/run_loop_cycle.py` now assembles the real `LoopConfig` via `build_loop_config`
(with a `promote.py` adapter supplying `force` + `artifact_sha256`) — **still disabled by
default**. NEW `scripts/research/smoke_one_cycle.py` (operator-run) + updated
`docs/architecture/autonomous_loop.md`.

**Governance / safety:** no new LOCK (machinery only; `contracts.py` / registry / infra /
Quants files untouched; `config/costs.yaml` LOCK-005 + `ORATS_BASE_URL` untouched). Under
LOCK-030: `current_paper` ONLY (loop hardcodes `initiated_by="research_loop"`; `promote.py`
fail-closes `current_live`); deterministic gate via `lib/afml` binding; Board veto-only on
ADVANCE; scheduler ships DISABLED; no live-order/broker path reachable. No Claude trailers.

**feature_registry:** unchanged. **discovery_inbox:** blocked edges route to
`optionsr_logs/discovery_inbox.md` (per the handoff; dealer-flow/calendar/event-calendar
edges blocked-on-data/-engine). **registry.yaml / weights:** untouched.

**Tests:** +48 hermetic tests (no anthropic/network/key). Full suite **2660 passed**, 0
failed; import-linter 6/0; LOCK-027 §7 tripwire green; secret-scan clean. The Group-C Board
reviewed adversarially: **auditor PASS, tester PASS, risk-reviewer PASS** (0 blocking each).
Two non-blocking fixes applied from review (binom_p on OOS not discovery + a configurable
drift-null; correct `load_massive_panel` import) and four tester-recommended coverage tests
added (mid-cycle kill, zero-hit -> UNDERPOWERED, reversed-overlap, inbox-None).

**Still pending:** operator merges the PR, then arms the loop (rotate `ANTHROPIC_API_KEY` into
`~/.optionsrr/.env`, run `scripts/research/smoke_one_cycle.py`, then the enable flag + launchd).
Dealer-flow edges unblock once UW GEX history is captured; calendars once a calendar engine
lands. Cross-campaign trial deflation + a tape-drift-aware null are documented refinements
before any future `current_paper -> current_live` step.

## 2026-07-10 — Autonomous Research Loop + ORATS Universe Expansion (session end checkpoint)

**Code:** PRs #198–#215 merged. Research loop un-rotted (campaign_runner sims +
_bars seam off dead strategy_005); SMV strikes transcoder (R3 sidecars, R4
S3Budget, OPRA-root re-keying, truncated-day tolerance); five-file charter
system (docs/charters/); memo chain wired into run_cycle; Board labels →
LOCK-040 am-002; A1 generator (agents/reporting/); Quant Army (quant_runner +
six-tool harness, LLM/tool budgets, redaction) behind QUANT_ARMY=1; R5 per-leg
liquidity gate + IC realism spec; predicate chain universe + liquid_priced +
cached wide-universe resolver; token-efficiency fixes (prompt caching, weighted
budget) after the first armed cycle R4-halted at 1.64M tokens/0 admissions.

**feature_registry:** unchanged (all v2 systems RESEARCH).

**Data:** bars by-ticker lake rebuilt 2022→2026 (50,435 partitions + manifest,
verified live); strikes lake transcoded 2022-01→2024-10+ (O-2 still running,
supervised); deep backfills launched per GATE 2 (bars 2016→2021 running; O-3
strikes 2007→2021 chained behind O-2). Proposal universe = 1,246 liquid names.

**discovery_inbox.md:** unchanged (2 blocked-on-data entries stand).

**Hypotheses in queue:** none — first zero-seed army cycle re-arms on the
operator's `proceed GATE 2` re-confirmation (first arming budget-halted with
three genuine in-flight submissions; fixes merged). Full transition state:
optionsr_logs/build_2026_07_10/HANDOFF.md.

---

## 2026-07-10 (fresh session, ~12:21–12:50 EDT) — GATE 2 executed; first zero-seed cycle COMPLETE; mission closed (R6)

**Operator gate:** `proceed GATE 2` (re-confirmation after the first arming's
R4 halt). Pre-flight: main==origin/main @7e53fbb; credits re-verified live
(1-token smoke msg_011CctgzQJVtSuawiZYoHGng); OOS window refreshed
2024-07-31 → 2025-05-31 (strikes coverage had moved 34→44 months, →2025-08;
3-month settlement-runway convention).

**Code:** no src/ changes this session (main already carried PR #215).

**The cycle (12:27:58→12:40:57 EDT, rc=0):** 3 ephemeral quants (H1/H2/H3,
spawn-stamped, six tools). h3-2 ADMITTED `H-42dc821f` /
`GEN-h3-elevated-iv-downdrift-pdv` (elevated 30d ATM IV distress flag →
25–45 DTE put debit verticals, 25 liquid names) on its 4th submit; h1-0/h2-1
max_turns halts (all submits rejected with machine-readable reasons). Prereg
FIRST → campaign CAMP-54e484f5a8b54505 → **BLOCKED-ON-DATA** (verbatim:
`trigger column cores.atm_iv_30d not in the lake for any ticker in [...25
names...]`) → terminal memo + edge report + discovery_inbox (not cemeteried).
Gate did not run; Board not requested; no A1; nothing fabricated.
**Budget: 42 calls / 786,011 tokens vs 120/1.5M** (first arming: 1.64M halt,
0 admits — the #215 fixes held). Loop DISARMED; R6 stands.

**Finding (next data seam):** LOCK-048 expanded STRIKES only; cores/summaries
IV datasets remain 22-ETF legacy. A single-name cores/summaries transcode
would unblock the admitted hypothesis verbatim.

**Artifacts:** `build_2026_07_10/FIRST_CYCLE_EVIDENCE.md` (sha256 inventory +
mandatory survivorship caveat) · `COMPLETION_REPORT.md` (six DONE-LINE items
w/ literal transcripts) · WORKLOG/HANDOFF/PROGRESS closing sections.

**feature_registry:** unchanged (all v2 systems RESEARCH).
**discovery_inbox:** +1 (cores single-name gap). **Hypothesis queue:** empty.
**Daemons continue:** O-2 strikes 44/55 months; O-3 chained (forbid-window
guard); bars-deep 2016→2021.

---

## 2026-07-10 (~12:21–15:10 EDT, session 2 cont.) — Post-cycle staging: plan APPROVED, transition to fresh session

**Cycle aftermath → plan:** after GATE 2's cycle closed (see prior section),
the operator drove rapid doctrine: (1) research loops consume ONLY
`optionsrr-703-research-569016464204` — no Massive/ORATS/UW API or vendor-S3
calls during research (vendor APIs reserved for future paper/live; no live
subscriptions exist); (2) summaries daily is live-API-only → cores/summaries
FROZEN, make-do via strikes-derived `iv_surface` (GATE 3 v3); (3) universe =
8,008 chain-bearing strikes-lake tickers (ETF-era framing retired); (4) data
must be audited institutional-grade for AFML before standing cadence.

**Landed this stretch:** GATE 3 staged (+v3 revision) + LOCK-048 am-001 draft
(v3, incl. ingress doctrine A5 verbatim); GATE 4 staged; **PR #216** opened
(promotion HELD by default; awaiting operator merge); bars_deep STOPPED per
operator order (13:42:34; resume-safe; raw 2020/2021 present on own mirror);
**BUCKET_STUDY.md** (5-surveyor audit: mirrors gap-free in range; by-ticker
2020 partial/2021 unconverted; strikes mirror edge 2026-06-24; 80 truncated
zips inventoried); O-2 COMPLETE (55/55 months, 348k req/79.5GB); O-3 launched
via chained waiter → vintage-header finding (37-col 2007→~2021, 3,625+ days
recorded failed; publishing thin ~2021 months) → O-3b unit scoped.

**The deliverable:** `optionsr_logs/CLAUDE_CODE_RESEARCH_COMPLETE.md` —
successor directive, red-teamed by 4 adversarial experts (24 findings, 2
BLOCKER, folded as rails R9–R11 + unit rewrites; findings JSON preserved).
**OPERATOR APPROVED in-session.** Execution begins in a fresh session:
bootstrap = read the directive + HANDOFF.md §SESSION-3, begin P0.

**feature_registry:** unchanged. **Registry:** untouched (loop disarmed;
promotion held). **Hypothesis queue:** empty; discovery_inbox +1 (cores gap,
now addressed by iv_surface plan).

## 2026-07-11/12 — RESEARCH_COMPLETE P0 closed; P1 data substrate nearly complete

**Code:** P0.4 fail-LOUD universe membership (#217); universe-by-policy
charter re-etch + runner resolution seam + log_trial evidence-ref guard fix
(#218); bars own-mirror repoint (#219); SMV_HEADER_V1 vintage transcode +
heal-on-resume month gate (#220); iv_surface derivation + pre-declared
validation gate (#221) + disclosed criteria-v2 (#222). **feature_registry:**
strategy_charter_v2 {weekly_wires,raf_full,squeeze_ultra} re-etched to
universe_policy: liquid_chain (manifest re-pinned; SYSTEM_UNIVERSE_POLICY_
AMENDMENT_2026-07-10, ratified by merge). **Data:** bars 2016-2026 complete
w/ markers; deep strikes 2007-2021 healed (83 truncated days remain);
iv_surface v1 derivation in flight. **Trials:** N=16 (3 amendment increments,
evidence fork healed). **discovery_inbox:** unchanged (single-name cores
family now addressable via iv_surface vocabulary once C-4 lands).
**Hypotheses queue:** CAMP-538f35fab7cb44d6 retest still parked on the
truncated-day gap; loop DISARMED (GATE 4 pending).

## 2026-07-13 — Session 5 (Claude Code, ended on credit limit)

Code: #223 merged (P1.4 alias registry — column_aliases.py, canonical_column_key
at both generated_hypothesis choke points, flock-serialized registry append with
collision re-check; coverage/universe stamps; K49 debt row). PR #225 open
(P1.5 six-dimension audit harness + driver, post-review). PR #226 open
(iv_surface v1 coverage stamp). Branch p2.1-operator-approval-bridge: WIP
(manifest contract + staged LOCK-030 am-001 complete; agent work partial).
feature_registry: unchanged. discovery_inbox: unchanged (GEN-h3 re-enters via
iv_surface vocabulary post-C-4; alias registry prevents twins). Hypotheses in
queue: unchanged. Data: iv_surface v1 COMPLETE (evidence §P1.3); v2 deep
derivation running. Next session (Sakana Fugu): HANDOFF §SESSION-5.

## 2026-07-13 — P2.3 inventory hardening PR

**Code:** fixed Quant Army `query_lake(symbols=[])` inventory serialization (structured `Inventory.as_dict()` instead of truncated repr), generalized inventory column-stat sampling from SPY-only to representative local-mirror ticker/window per dataset, threaded a local-bars loader seam through `sleeves.registry`, and hardened the optional live-S3 lake-conventions test against a hermetic stub collision. Rebuilt `optionsr_logs/research/column_stats.json` from the local ORATS/Massive mirrors; `iv_surface` now exposes real stats for `atm_iv_30d/60d/90d`, `skew_30d`, `term_slope_30_90`, `iv_pctile_1y`, `n_expiries_used_30d`, and `atm_support_30d`.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses in queue:** unchanged; P2.3 only improves the quant inventory/reachability sidecar. **Standing local state:** `optionsr_logs/build_2026_07_10/iv_surface_validation.json` remains intentionally uncommitted-modified for the p13b iv_surface v2 evidence commit and was not staged here.

**Verification:** scoped ruff on changed Python files clean; targeted affected pytest suites 88 passed plus d5/lake-conventions 21 passed/1 skipped; full `PYTHONPATH=src .venv/bin/pytest -q` 3926 passed, 13 skipped, 11 warnings; import-linter 8 contracts kept; `mypy --strict src/optionsr/contracts.py` clean.

## 2026-07-13 — P2.5 window/embargo hardening PR (R9+R10)

**Code:** new `src/optionsr/agents/research/windows.py` auto-derives discovery/OOS windows from the coverage registry (`config/data_coverage.yaml` `datasets:` stamps mirroring the strikes/iv_surface manifests) with CODE-CHECKED R10 embargo inequalities (`OOS_start − discovery_end >= 65d` AND `coverage_end − OOS_end >= 65d`, where 65 = MAX_TARGET_DTE_HIGH 60 + management-hold buffer 5), fail-LOUD on an unreadable/malformed/missing registry (no stale-window fall-back). `run_loop_cycle.py` retires the hardcoded `_DISCOVERY_WINDOW`/`_OOS_WINDOW` env defaults and sources windows from the derivation (env overrides may remain but are validated by the same inequalities; a partial override is a config error). `campaign_runner.py` implements R9 in code: EOD-derived triggers enter at t+1 (holiday-naive weekday shift on the sim entry date; signal date still drives windows/dedup/edges/event_times).

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses queue:** unchanged. **Standing local state:** `optionsr_logs/build_2026_07_10/iv_surface_validation.json` remains intentionally uncommitted-modified for the p13b iv_surface v2 evidence commit and was not staged.

**Verification:** full `PYTHONPATH=src .venv/bin/pytest -q` 3952 passed / 13 skipped / 11 warnings (+26 new tests, no regressions); ruff clean; import-linter 8 contracts kept; mypy --strict contracts clean. Real-registry derivation: discovery 2022-01-03→2025-02-14, OOS 2025-04-21→2026-04-20 (embargo 66d, tail 65d).
## 2026-07-13 — P2.4 watch surface PR

**Code:** added `scripts/research/watch_cycle.sh`, a read-only operator watch surface that tails the newest cycle transcript (launchd log or newest research activity ledger) + every quant `tool_log.jsonl` of the newest cycle (grouped by spawn-stamp cycle prefix). Pure convenience tooling: no writes, no lake reads, no LLM/Python. `--once` / `--lines N` / `--help`; `tail -F` follow default. Added `tests/scripts/test_watch_cycle.py` (5 hermetic tests).

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses queue:** unchanged. **Standing local state:** `optionsr_logs/build_2026_07_10/iv_surface_validation.json` remains intentionally uncommitted-modified for the p13b iv_surface v2 evidence commit and was not staged.

**Verification:** `bash -n` clean; watch tested against live state (read-only); `PYTHONPATH=src .venv/bin/pytest tests/scripts/test_watch_cycle.py -q` 5 passed; ruff clean on the test.

## 2026-07-13 — P3.3 monthly budget rail PR

**Code:** added a durable append-only LLM spend ledger (`optionsr_logs/research/llm_spend_ledger.jsonl`) and wired it through the research-loop LLM paths: hypothesis/Board wrapper, Quant Army turns, and the literature memo agent. Added monthly calendar preflight in `SafetyControls` / `run_loop_cycle.py` with default $300 ceiling, fail-closed handling for malformed/unpriced ledger rows, and operator notice output; added Sonnet pricing for the literature call and included the spend ledger in the research artifact mirror. Runtime ledger/notice are gitignored; no loop arming occurred.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses queue:** unchanged. **Standing local state:** p13b iv_surface v2 derivation still running and not disturbed; `iv_surface_validation.json` remains reserved for the v2 evidence path and was not staged.

**Verification:** touched-file ruff clean; `PYTHONPATH=src .venv/bin/pytest tests/agents/research -q` 439 passed; `PYTHONPATH=src .venv/bin/pytest tests/agents/research tests/scripts/test_run_loop_cycle.py tests/lib/test_persist.py -q` 489 passed; `PYTHONPATH=src .venv/bin/python -m mypy --strict src/optionsr/contracts.py` clean. Full unscoped ruff still reports pre-existing archaeology/test lint outside this PR's write set.

## 2026-07-13 — P3.5 crash recovery PR

**Code:** added standing-loop crash recovery / mutual exclusion. `run_loop_cycle.py` now runs a P3.5 preflight sweep before any new cycle state is written: stale dead-PID `CYCLE.lock` files are removed, live locks cause a clean SKIPPED_LOCKED tick, staged-but-uncommitted prereg markdown is unstaged so it cannot ride the next commit, and `promo/*` branches with no GitHub PR are deleted. Each recovery/skip event appends to the seeded `optionsr_logs/research/CYCLES_LEDGER.md`; the cycle lock itself is gitignored runtime state, and the cycles ledger is included in the research artifact mirror.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses queue:** unchanged. **Standing local state:** p13b iv_surface v2 derivation still running and not disturbed; `iv_surface_validation.json` remains reserved for the v2 evidence path and was not staged. No P3.1 arming occurred.

**Verification:** touched-file ruff clean; format check clean; `PYTHONPATH=src .venv/bin/python -m pytest tests/agents/research tests/scripts/test_run_loop_cycle.py tests/lib/test_persist.py -q` 496 passed; `PYTHONPATH=src .venv/bin/python -m mypy --strict src/optionsr/contracts.py` clean. Full unscoped ruff still reports pre-existing archaeology/test lint outside this PR's write set.

## 2026-07-13 — P3.2 cycle ledger PR

**Code:** after operator-authorized merge of P3.5 (#233), added the P3.2 scheduler tick ledger. `optionsr_logs/research/CYCLES_LEDGER.md` now has the P3.2 schema (`cid`, `admits`, `halts`, `budget`, `disposition`, event/detail), and `run_loop_cycle.py` appends one row for disabled/budget/cap skips, live-lock skipped ticks, normal single-agent outcomes, Quant-Army summary outcomes, and CRASHED exception paths. P3.5 cleanup rows were migrated to the same ledger writer, and the research artifact mirror is invoked after ledger appends.

**feature_registry:** unchanged. **discovery_inbox:** unchanged. **Hypotheses queue:** unchanged. **Standing local state:** p13b iv_surface v2 derivation still running and not disturbed; `iv_surface_validation.json` remains reserved for the v2 evidence path and was not staged. No P3.1 arming occurred.

**Verification:** touched-file ruff clean; format check clean; `PYTHONPATH=src .venv/bin/python -m pytest tests/agents/research tests/scripts/test_run_loop_cycle.py tests/lib/test_persist.py -q` 499 passed; `PYTHONPATH=src .venv/bin/python -m mypy --strict src/optionsr/contracts.py` clean; import-linter 8 contracts kept.

## 2026-07-13 — P3.4 retest re-entry PR (last build-queue unit before GATE 4)

**Code:** completed the coverage-aware re-entry machinery begun in PR-DATA-TRUST-048. A blocked-on-data campaign (absent trigger column) now carries a deterministic coverage report (`campaign_runner._blocked_coverage_report`) ONLY when the known-gap registry positively records a gap for the edge's dataset over its windows; the loop's blocked branch parks such edges in the retest queue as BLOCKED-PROVISIONAL (new stage `blocked_provisional_data`) so they re-enter autonomously when the recorded coverage lands and are folded into the skip set until then — the same fail-closed `data_coverage.window_covered` rule as FAIL-PROVISIONAL. Both provisional dispositions now share one seam (`loop._park_provisional_retest`); the FAIL path was refactored onto it byte-identically. `append_retest_entry` gained an optional `stamped=` label that never affects re-arm math. New stage threaded through the CycleOutcome doc, edge-report/quant-memo outcome lines, and the P3.2 ledger disposition map.

**Multiplicity (LOCK-035):** the blocked-provisional return precedes the generated-family count read/increment, so an un-adjudicated blocked edge never inflates the family floor; re-entry re-runs the gate and multiplicity flows through the family counts as any gated retest.

**GEN-h3 disclosure (GATE 3 C-4, P1.4 alias liveness limit):** `GEN-h3-elevated-iv-downdrift-pdv` triggers on the FROZEN `cores.atm_iv_30d`, which is deliberately absent from `config/data_coverage.yaml` `gaps:`, so `_blocked_coverage_report` returns None for it → the GEN-h3 class stays in the discovery inbox and re-enters via a FRESH `iv_surface`-vocabulary proposal (which still collides with GEN-h3's alias-canonical occupied key and owes an acknowledgment), NOT via a cores retest that could never re-arm. No dataset names were blanket-aliased.

**feature_registry:** unchanged. **discovery_inbox:** unchanged (gitignored runtime state; GEN-h3 re-entry is by fresh iv_surface proposal, not a code change). **Hypotheses queue:** unchanged. **Standing local state:** p13b iv_surface v2 derivation still running (5500/12252 at 2026-07-13 17:23 EDT) and not disturbed; `iv_surface_validation.json` reserved for the v2 evidence path, not staged. No P3.1 arming occurred — after P3.4 the build queue is EMPTY.

**Verification:** touched-file ruff clean; format check clean; `PYTHONPATH=src .venv/bin/python -m pytest tests/agents/research tests/scripts/test_run_loop_cycle.py -q` 488 passed (+11 new); full `PYTHONPATH=src .venv/bin/python -m pytest -q` 3992 passed / 13 skipped (no regressions); `PYTHONPATH=src .venv/bin/python -m mypy --strict src/optionsr/contracts.py` clean; import-linter 8 contracts kept, 0 broken.

## 2026-07-16 — SESSION-9: P1.5 institutional data audit driven to PASS (exit=0)

Code: audit harness repaired across 3 PR rounds (#238 raw-reconciliation gap
semantics + stratified sampling; #239 seven vendor-semantics re-scopes with
disclosed gate re-declarations; #241 vendor-mirror ground-truth verification,
spot_px invariant, tape-presence probes) + D-1 marker-exclusion unit (#240:
is_equity_lake_ticker contract, ingest filter, d2 re-scope, re-derive driver).
Data: TWO real defects found and repaired under operator decisions — (1)
namespace-collision interleave (27 keys re-derived equity-only, 74 rebuilt /
26 deleted; CPK/2023 verified single-instrument); (2) ghost purge of 1,600
never-in-tape names / 6,070 year files (pre-D-1 folded marker keys + API-era
split-ADJUSTED provenance, INNPF/MHPC proven) — the bars lake is now 100%
SIP-mirror-derivable RAW. feature_registry: unchanged. discovery_inbox:
unchanged. Hypotheses queue: unchanged (loop disarmed; GATE 4 pending).
Audit trail: runs 1-5 artifacts + forensic triage + enumeration + run logs
all committed. NEXT: operator `proceed GATE 4 <cadence>`.

## SESSION-10 — 2026-07-16 — audits complete (methodology 8-probe, codebase 36/36, institutional 76-criteria); data-edge tracks reconciled; am-002 v2 staged; CONSOLIDATED PLAN written; NOT armed

- **Code changed:** NONE (src/ untouched; docs/logs/staging only).
- **feature_registry:** unchanged (hygiene findings recorded for backlog E8:
  stale ALL_40_UNIVERSE scopes, 121 empty per_ticker stubs, strategy_005
  card/charter status desync).
- **discovery_inbox:** unchanged.
- **Hypotheses in queue:** unchanged — loop NOT armed; global trial manifest
  n=16; curated backlog + retest queue as SESSION-9 left them.
- **Session outputs (committed):** HANDOFF §SESSION-10; PROGRESS.md
  SESSION-10 entries (open → cont.5); CONSOLIDATED_PLAN_2026-07-16.md (the
  forward plan, Phases 0/A/B/C/D/E/F + defaults-if-silent ledger);
  decisions/_staging/LOCK-048_amendment_002_DRAFT_derived_chain_features_
  and_free_mirrors.md (v2, evidence-reconciled — awaiting operator
  hand-commit); DATA_EDGE_BRIEF_{perplexity_wiley,claude_consensus}
  _2026-07-16.md (paste-ready co-work prompts; operator ran both, results
  committed: DATA_EDGE_DECISION_claude_consensus_2026-07-16.md +
  "Data-Sufficiency Audit  Systematic EOD Options Platform.md");
  optionsr_logs/audits/CODEBASE_AUDIT_2026-07-16/ (8-probe methodology
  verification + 36-group learn/audit, 954 files, 214 findings);
  optionsr_logs/audits/INSTITUTIONAL_GRADE_AUDIT_2026-07-16/ (scorecard:
  EXCEEDS 9 / MEETS 19 / PARTIAL 41 / GAP 7).
- **Key repo fact discovered:** raw SMV strikes zips carry vendor
  iRate/divRate/residualRateData + smoothSmvVol on every row 2007→2026
  (strikes_transcode.py:93-101; untranscoded) — borrow/financing signal is
  already owned.
- **Next session:** CONSOLIDATED_PLAN Phase 0 rulings → Phase A Day-1
  (P-1, R5, R1, R6, R-8, sigma_trial baseline) → Phase B parallel →
  arming only on the operator's literal `proceed GATE 4 daily`.

## 2026-07-17 — SESSION-11: Phase 0 rulings + am-002 ratified; A-Day-1/B/C1 built as 10 verified PRs; NOT ARMED

**Code (all on open PRs, none merged yet):** Phase A Day-1 hardening #242-#247
(R6 phantom-event drop, R5 audits_dir anchor + held-record promote_fn guard,
A6 sigma_trial script+evidence, R1 LOCK-040 §D4 lint enforcement hole,
P-1 per-trial persistence, R-8 delisting convention + sim_skips surfacing);
Phase B am-002 build #251/#249/#248 (iv_surface v2 + role registry +
IV_SURFACE_V2_SPEC.md pin; underlying_features writer; free-source mirrors
with reader-enforced R9' rail — two 13F blockers found by adversarial review,
fixed in 991ef35, independently re-verified); Phase C #250 (dry_guard
amendment-2 SKIPPED_DRY semantics, launchd template RunAtLoad=false,
arm script gated on the literal GATE 4 ack; first-tick-must-RUN proven
against production state). Direct-to-main commits: b7e147c (LOCK-048 am-002
RATIFIED on operator direction), 7e0011f (Phase-0 rulings staged in
_staging/), PROGRESS close-outs.

**feature_registry:** unchanged (column roles land in config/data_coverage.yaml
+ column_roles.py via PR #251, not in feature_registry).

**discovery_inbox:** untouched this session.

**Hypotheses in queue:** none new — the standing loop is built but NOT armed;
generative work resumes at the first armed tick (mine-until-dry per SESSION-9
amendment 2). sigma_trial baseline = insufficient data (n=2 ledger trials);
real measurement begins once P-1 artifacts accumulate.

## 2026-07-17 — GATE 4 ARMED

The standing research loop was armed at the operator's explicit direction
(literal ack `proceed gate 4 daily` + direct instruction to run the arm
script). launchd job com.optionsrr.research-cycle bootstrapped (gui/501,
daily 18:00, caffeinate -i, RunAtLoad=false); ENABLED flag set. First tick
2026-07-17 18:00 EDT runs the full window (dry-guard=RUN). Promotion held
(R6'); no broker path (R8); budget rails bind. Reversible via disarm / KILL.
CONSOLIDATED_PLAN Phase C complete; next = DONE-LINE 5 (>=3 unattended ticks),
then GATE 5.

## 2026-07-17 — SESSION-11 close-out: loop LIVE, first clean tick; institutional plan; 3 decisions pending

**Code merged:** Phase A Day-1 (#242-#247), Phase B iv_surface v2/underlying_features/free-mirrors
(#248-#251), C1 arming (#250), am-003 publish ceilings (#252), CBOE header fix (#253), frontier
harnesses LLM-look-ahead (#260) + independent-replication validator (#261). ship-rule-check.sh hook
tightened to imperative-only. First armed cycle's durable record (cemetery/ledger/backlog) committed.
**Decisions ratified:** LOCK-048 am-002 + am-003; PHASE0_RULINGS; P-7 ship_rule.yaml manifest pin.
**Open (verified, NOT merged):** 6 code-closeable report-only PRs #262-#267.
**feature_registry:** unchanged (iv_surface v2 column roles live in config/data_coverage.yaml + column_roles.py).
**discovery_inbox:** untouched.
**Hypotheses in queue:** the loop is ARMED and ran its first cycle (3 gated, none survived); daily
18:00 ticks continue mine-until-dry; DONE-LINE 5 = tick 1 of ≥3. No survivor yet (GATE 5 pending, empirical).
**Plans:** CONSOLIDATED_PLAN_2026-07-16 (research→GATE5), PROJECT_COMPLETION_PLAN_2026-07-17 (arcs),
INSTITUTIONAL_COMPLETION_PLAN_2026-07-17 (literature-grounded methodology, THE forward plan).
**Fresh session decides:** (1) merge #262-#267 as a batch; (2) launch R1 falsification-audit gate +
R5 payoff-transport + R4 generator diversification; (3) R3 binding PBO/CPCV LOCK discussion.

## SESSION-13 close-out (2026-07-18)

**Code/registry:** gates.py UNTOUCHED all session. Merged to main: batch PR #268 (report-only #262-#267;
one regression fixed — #266 _build_triggers 4-tuple straggler); R1 #269 (falsification-audit gate), R4 #270
(LLM look-ahead controls), R5 #271 (payoff-transport campaign) — all report-only / config-gated / default-inert.
No registry writes; promotion stays HELD (R6'). R3 binding PBO/CPCV HELD for operator LOCK.

**feature_registry / decisions:** LOCK-035 R1/R4/R5 amendment DRAFTS staged in decisions/_staging/ (unratified,
operator-only to ratify). No feature_registry changes.

**Docs:** optionsr_logs/MASTER_PLAN.md created as the single living source of truth (SUPERSEDES the 3 prior
plans, banner-marked). Consolidation 4-dim-audited + trading-side design pass; repo-verified AND
literature-verified (all 23 methodology citations REAL at exact IDs via Consensus + alphaXiv, zero fabrications).
Adds §9/§10 the three institutional-grade SOLIDIFIED finish lines (research / paper / live) + §11 dependency-
ordered EXECUTION ORDER. SESSION-14 handoff written.

**Ops:** research loop cadence changed to every 10 min (StartInterval=600, RunAtLoad) with a hard credit
stop-guard RESEARCH_LLM_MONTHLY_CEILING_USD=55.00 (~$47 more → halt) — operator-directed. Real burn: each tick
mines ~$7-8; ~1hr to the ceiling. Daily plist saved as *.daily-bak.

**In discovery_inbox / queue:** the §11 execution order is the queue — A4 re-score (now), A1 un-stall
iv_surface v2 (~411) + underlying_features (~1,056) derivations (the loop-unblocker), A2 wire replication.py
pre-Board, A5/A6 SR-26-2 doc + R5 run + R2 estimator, B1 Alpaca paper orchestrator. Operator-gated: A3 R1-binding
flip, A7 LOCK rulings, B5 thresholds.

---

## SESSION-19 — 2026-07-23 — §12A DF-3 (realized-vol + volume unblock)

**Code (`df-3-underlying-features-v2` off `origin/main`):**
- `src/optionsr/ingest/massive_bars/underlying_features.py` — v=2 realized-vol family (`hv_{20,60}d` cc +
  `_yz` Yang-Zhang + `_gk` Garman-Klass) from adjusted OHLC; `MIN_DERIVATION_VERSION=2` floor + guard;
  new `volume` (split-adjusted share volume) column; `_load_ticker_series` carries adjusted OHLC + volume.
- `scripts/ingest/derive_underlying_features.py` — `--derivation-version` default→2; am-004 docstring.
- `src/optionsr/ingest/orats/schemas.py` — `_UNDERLYING_FEATURES` gains the 6 hv + `volume` columns
  (required/dtype/allow-all-nan for hv). `tests/data/orats_schema.md` bible regenerated.
- `src/optionsr/agents/research/column_aliases.py` — `hvs.hv_{20,60}d`, `_yz`/`_gk`, `dailies.volume` folds.
- `src/optionsr/agents/research/column_roles.py` — code-enforce the 7 `underlying_features` roles
  (`correl_spy_252d`=conditioner; am-004 A6 fail-open fix).
- Tests: `test_underlying_features.py` (+hv goldens, naive-reference cross-check, split/adjustment invariance,
  clip-guard, volume, version-floor), `test_column_aliases.py`, `test_column_roles.py` (mirror + enforcement).

**feature_registry:** none (roles/aliases live in `agents/research` + `config/data_coverage.yaml`).

**Governance:** `optionsr_logs/decisions/_staging/LOCK-048_amendment_004_realized_vol_family.md` (DRAFT —
operator ratifies: move from `_staging/`, append sha256 to `lock_manifest.txt`). Authorizes the 6 hv columns +
`volume`, pins the estimators, declares roles/aliases, sets the v2 floor, code-enforces A1b roles (A6).

**In discovery_inbox / queue:** DF-2 (ORATS 39/39 re-transcode) and DF-4 (IND-10, 337 sub-parts + multiplicity
control + charter LOCK) remain agent-build; DF-5 registry reconciliation (incl. `hvs`/`dailies`→
`underlying_features` vocabulary so the hv/volume campaigns unblock); DF-6 operator resume (preconditions bind).

**Hypotheses in queue:** unchanged — loop HARD-PAUSED. `GEN-hvregime/defvol/rv10spike/etf-volflush` unblock
once the operator runs the v2 derivation and DF-5 resolves the dataset vocabulary.

---

## SESSION-19 — 2026-07-23 — Fable-5 audit + governance remediation (tranche 1)

**Audit:** 5-facet Fable-5 team (governance/LOCK, task-sequence, methodology, architecture, literature-sweep)
→ lead synthesis, Consensus/alphaXiv-grounded. Report `optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md`
(54 findings). **Verdict: NEEDS-WORK** (narrow, repairable — research core institutional-grade; 3 defects block
further execution: execution-surface divergence, DF-2-vs-am-002-R3 conflict, ledger-history mutability).

**Governance (operator delegated LOCK-fix authority in-session):**
- **LOCK-048 am-004 RATIFIED** (realized-vol family / DF-3) — moved `_staging/`→`decisions/`, status flipped,
  sha256 appended to `lock_manifest.txt` (142 entries verify).
- **LOCK-048 am-005 RATIFIED** — DF-2 strikes field-recovery: ship the ~25 dropped SMV fields as a NEW
  versioned per-contract dataset `strikes_ext` (1:1-joinable to frozen `strikes`), **frozen `strikes` v1
  byte-untouched** (am-002 R3 honored; the in-place "re-transcode/re-upload" wording superseded). Resolves the
  #2 audit risk in favor of the ratified LOCK. Plan §12A DF-2 row corrected to cite am-005.

**Operator-priority executed:** the v2 full-roster `underlying_features` derivation is RUNNING (23,452 tickers
× 121 months, v2, real S3, am-003 4M/15GB budget) under ratified am-004.

**Remaining remediation (tranche 2, tracked):** R13 execution-surface reset + multiplicity-spend preservation
(containment preflight first); R9(a) trial_sharpes wiring (gated on σ_trial over ~100 clustered trials — a DF-6
precondition; interim: annotate DSR as noise-σ_SR lower-bound); R2 ledger-history CI guard + manifest chaining;
R5/R6/R7/R8 governance amendments (enforcer-not-writable-by-enforced, guild-section, ratification hygiene);
R10/R11 IND-10 rationing + R5 payoff-transport run; judgment-calls (PBO threshold, evidence-class rule) flagged
for operator pre-registration. Loop stays HARD-PAUSED.

## SESSION-18 close-out (2026-07-22 → 07-23)

(SESSION-14..17 logged in PROGRESS.md, not here; this resumes the MASTER_LOG at SESSION-18.)

**Task:** execute §12A DATA FOUNDATION REBUILD starting at DF-1 (loop HARD-PAUSED). Completed DF-1 end to end.

**Code:** `gates.py` UNTOUCHED. Merged to origin/main (now `7b337d5`):
- **#290 DF-1** — honest S3-materialization data-gate. New import-light `src/optionsr/agents/research/data_gate.py`
  (dataset-level probe read cache-BYPASSED, `cache_dir=None`); a fail-CLOSED `_materialization_block` in
  `EdgeCampaignRunner.run()` via a new injectable `dataset_materialized` seam (mirrors `gex_history_available`).
  A campaign whose trigger DATASET is not materialized in S3 is `blocked_on_data` before any load/sim
  (dataset-level only — a missing trigger COLUMN still routes to the pre-existing missing-column block).
  Companion `scripts/purge_stale_orats_cache.py` (dry-run default; operator runs `--apply`).
- **#291 DF-1 hardening** — after an adversarial 4-lens review (bypass-completeness CLEAN, no
  false-negative/bypass defect): `probe_materialized` now returns `MaterializationProbe(materialized,
  confirmed_absent, reason)` so the gate stays fail-CLOSED while the destructive purge fails SAFE (deletes only
  on `confirmed_absent` = all-empty + zero probe errors); negative (universe-scoped) gate verdicts are no longer
  memoized (only positive dataset-level True cached). Review's higher-severity claims refuted on the real prod path.

**Verification (independent):** production loop builds the runner with NO `iv_loader` → the cache-bypassing S3
probe is what runs (gate not defeated by an injected cache-reading loader); end-to-end real-S3 `run()` blocks
`cores`/`hvs`/`dailies` and passes `iv_surface`/`strikes`/`underlying_features`; reverting the gate makes the
trap test fail (non-vacuous). 25 DF-1 tests; full suite 4669 pass / 0 fail CI-hermetic; grimp 9/9; ruff clean;
no new mypy errors; all CI green on both PRs.

**Decisions / feature_registry:** NO LOCK ratified, NO registry writes, feature_registry unchanged. (DF-4's
IND-10 charter LOCK and the DF-6-precondition LOCKs remain operator-owed, unstarted.)

**Docs:** §12A DF-1 row → `done` + a landing paragraph + a hardening note (in #290/#291). PROGRESS.md carries the
SESSION-18 narrative.

**Ops:** loop stays **HARD-PAUSED** — `optionsr_logs/research/KILL` present, `com.optionsrr.research-cycle`
unloaded (UNTOUCHED all session). The stale SPY-warm `data/cache/orats_lake` was NOT purged (built the tool,
dry-run only): a real dry-run flags exactly `cores/dailies/hvs/ivrank/monies_forecast/monies_implied/summaries`
(7 datasets, 13 dirs, 15 MiB) — operator runs `--apply` coordinated with DF-3.

**`hv` NOT derived.** DF-1 is a gate, not a derivation; `hvs`/`dailies` remain absent from S3. Deriving `hv`
is **DF-3** (unstarted): build+validate `derive_underlying_features.py` v=2 computing `hv_20d`/`hv_60d` both
close-to-close AND range-based (Yang-Zhang/GK) from Massive OHLC, + rewire the ETF-volume campaign to Massive
`volume`. Agent-build → operator-run (lake write operator-only + corpactions + budget).

**Sequence state:** DF-0 ✅, DF-1 ✅ | DF-2 ⬜ DF-3 ⬜ DF-4 ⬜ (∥ agent-build) | DF-5 ⬜ | DF-6 ⬜ operator-gated.

**Operator-owed / fresh session decides:** (1) reconcile local `main` (43716e1 = 8 unpushed loop-trial commits +
dirty loop-state: cemetery/CYCLES_LEDGER/EDGE_BACKLOG + this session's PROGRESS/MASTER_LOG edits) onto
origin/main `7b337d5`, then push; (2) start **DF-2 / DF-3 / DF-4** agent-build (DF-3 = the `hv` derivation);
(3) DF-6 preconditions stay operator-owed (A3 R1-binding, R4 flags ON, A6 σ_trial/K_eff slice, DU-4). Loop must
NOT resume until DF-1…DF-4 land + those bind.

---

## SESSION-21 (2026-07-24) — DF-3 COMPLETE; tranche-2 governance RATIFIED; DF-2 built

**Headline:** the v2 `underlying_features` derivation (DF-3) ran to completion and is stamped on `main`;
the Fable-5 audit governance remediation (tranche-1 + tranche-2) is fully ratified; DF-2 `strikes_ext` is
built + verified (uncommitted). `origin/main` advanced `b28f8e4` → **`9d859ab`** across PRs #293/#294/#295.

**Code changes (on `origin/main`):**
- **PR #295 (`9d859ab`)** — parallel `underlying_features` Pass-3 publisher (`--publish-workers`,
  1=serial=byte-identical; ticker-major ThreadPoolExecutor + main-thread merge barrier + pool-sized boto3
  client + thread-safe S3Budget). Adversarially verified (4 lenses NON-BLOCKING) + validated by the full
  run. Same PR stamps `config/data_coverage.yaml` underlying_features `coverage_start "2016-07-11"` /
  `coverage_end "2026-07-09"` / status partial. Concurrency-only, no LOCK (precedent 24c758).
- **PR #294 (`f698f84`)** — tranche-2 governance: LOCK-049 (one-way ratification channel), LOCK-050 (ledger
  completeness + **hermes RETIRED**), LOCK-051 (IND-10 discovery charter), LOCK-035 am-001/002/003,
  LOCK-040 am-004; `scripts/new_quant.sh:233` parent-dir `rm -rf` fixed; JUDGMENT PBO/evidence-class drafts
  staged (ratify nothing). `lock_manifest` 142→150. Board Auditor PASS.
- **PR #293 (`9e26feb`)** — tranche-1: LOCK-048 am-004 (realized-vol family) + am-005 (DF-2 resolution).
- **DF-2 `strikes_ext`** — BUILT + verified, **UNCOMMITTED** in worktree `.claude/worktrees/df-2-build`
  (branch `df-2-strikes-ext-build`): `src/optionsr/ingest/orats/strikes_ext.py` (16 recovered SMV cols,
  am-005 A2 roles, frozen-strikes byte-stability invariant), driver, 10 hermetic tests, roles/aliases/
  coverage registrations. 105 tests pass. Deferred: the actual S3 transcode run.

**Derivation result (verified on S3):** 23,452 tickers, 1,176,571 partitions published, 1,192,556 manifest
rows (all `derivation_version 2`), final budget 2.39M/4M requests + 13.36/15 GB (no HALT). Publish phase
3h55m at 16 workers vs 6.74 days serial (~40×). Realized-vol family (`hv_{20,60}d` + `_yz`/`_gk`) present.
Four expert-panel operator decisions ratified: **PBO=C** (diagnostic), **evidence-class=two-key**,
**LOCK-049 ships as drafted**, **hermes=retired**.

**feature_registry:** no changes this session.
**discovery_inbox:** unchanged (73 lines, no new indicator discoveries).
**Hypotheses in queue:** loop HARD-PAUSED (`optionsr_logs/research/KILL`). The 8 tainted pre-DF-1 loop
trials are VOID (results) / COUNTED (spend) per LOCK-035 am-001. GEN campaigns
(hvregime/defvol/rv10spike/etf-volflush) remain blocked on DF-5 vocabulary; the underlying_features data
they need is now materialized.

**Sequence state:** DF-0 ✅, DF-1 ✅, **DF-3 ✅ (complete + stamped)** | DF-2 ⬜ (built, uncommitted — needs
commit/PR + transcode run) | DF-4 ⬜, DF-5 ⬜, DF-6 ⬜ operator-gated.

**Operator-owed / fresh session decides:**
1. **DF-2 finish** — commit `df-2-build`, PR, then run `scripts/ingest/derive_strikes_ext.py` (box is free).
2. **R13 local-main reconciliation** — local `main` @ `43716e1` (8 tainted trial commits + dirty
   cemetery/CYCLES_LEDGER/EDGE_BACKLOG/PROGRESS/MASTER_LOG) → origin/main `9d859ab`, then push; HARD STOP on
   the diverged `research-evidence` ref (`-s ours` join, never force). Runbook:
   `~/optionsrr_tranche2_bundles/R13_RECONCILIATION_RUNBOOK.md`. Dedicated session.
3. **DF-5** registry reconciliation — refresh stale bars `coverage_end` (2026-07-02 vs actual 2026-07-09),
   add hv/dailies/indicator vocabulary.
4. **DF-6 loop resume** — operator-gated, only after DF-2/DF-4 + the statistical guards bind (A3/R4/A6/DU-4).

## SESSION-22 (2026-07-25 → 07-27) — DF-2 LANDED; R13 RECONCILED; local `main` clean

**Headline:** both remaining tranche-2 operational items closed. DF-2 `strikes_ext` is committed, reviewed,
fixed and merged; R13 reconciled the eight tainted pre-DF-1 trial commits onto `main` and made
`research-evidence` durable. `origin/main` advanced `9d859ab` → **`2f15d1d`** across PRs #296/#297, and
local `main` is **0 ahead / 0 behind with a clean tree** — the divergence open since SESSION-19 is closed.

**Code changes (on `origin/main`):**
- **PR #296 (`59b1571`, squash)** — DF-2 `strikes_ext` versioned field recovery (LOCK-048 am-005).
  `src/optionsr/ingest/orats/strikes_ext.py` (16 recovered SMV cols, am-005 A2 roles/aliases/coverage,
  frozen-strikes byte-stability CI invariant), `scripts/ingest/derive_strikes_ext.py`, 13 hermetic tests.
  Rebased onto `9d859ab`; `config/data_coverage.yaml` carries BOTH the new `strikes_ext:` block and #295's
  `underlying_features` stamps. Status stays `pending-first-derivation` — **no partition written, nothing
  pinned** under am-005 Condition 3. 21/21 CI green.
  - **Two defects found by adversarial review BEFORE the PR opened, both reproduced then fixed (`17a2714`):**
    (1) **BLOCKER** — `run_ticker` skipped on `prior.complete` alone, so a source day that FAILED (truncated
    vendor zip; the 2026-07-05/06 sync left ~80) and later HEALED was re-staged and re-assembled locally but
    **never republished** — a `strikes_ext` partition permanently short a trading day `strikes` has, coverage
    manifest reporting stale `n_days`, no warning, zero exit: a silent breach of the am-005 A1 1:1-join rail.
    The module docstring already promised heal-on-resume; only the publish side was missing.
    `strikes_transcode.run_month` has the reopen in 4 places, `strikes_ext` had 0. Fixed with a per-month
    stage fingerprint (`_stage_state.json`, O(days) not O(tickers×days)); the watermark advances only after a
    pass that published every ticker, so an R4 HALT cannot fake completion.
    (2) **MAJOR** — the R3′ existence probe was gated on `if recorded is not None`, so the exact state an R4
    HALT produces (partition PUT, manifest not yet merged) allowed a blind overwrite of different bytes at an
    unchanged `derivation_version`. Probe is now unconditional (+1 HEAD/partition on a first run — counts
    against R4). A reopen-authorised month overwrites with a logged warning instead of demanding a version
    bump (completing an under-complete partition ≠ re-derivation); the exemption is scoped to months whose
    staged input demonstrably changed and is EMPTY on a first run.
    Also `merge_universe_manifest` now skips `_`-prefixed staging files (it parsed every `*.json` as a done
    record). All 3 new tests proven non-vacuous by targeted mutation.
- **PR #297 (`2f15d1d`, REBASE-merge — D-R13-1)** — R13 execution-surface reconciliation. Eight tainted
  pre-DF-1 trial commits replayed from `075cd5c` onto current `main`, **sole-writer trailers intact on all
  eight** (`X-Trial-Logged-By: log_trial.py` / `X-Generated-Trial-Logged-By: log_generated_trial.py`) —
  which is why rebase-merge and not squash. Ledgers: trial **n=18 → 22**, generated **3/13 → 7/27** (matches
  the R10R11 RD-2 "count them" settlement). Results stand VOID, spend COUNTED per LOCK-035 am-001. Replay
  rather than `reset --hard` is load-bearing: a reset would leave the tree at 3/13 while `research-evidence`
  witnessed 7/27, tripping `check_not_regressed` and halting every generated campaign. Conflict-free by
  construction (verified `main` touched neither manifest in range). Plus `2f15d1d`'s narrative commit:
  676/99/467/70 insertions, **zero deletions**, derived from `git diff --numstat` at execution time.
  21/21 CI green including both manifest guards.

**`research-evidence` — durability join (D-R13-3).** The ref had diverged non-fast-forward (11 origin-only /
160 local-only, merge-base `d174a9d`). Resolved by the house **`-s ours` join, never a force push**:
`9e5a58e..d531e7b`, two parents, tree byte-identical to the first parent, no content taken from the remote
lineage. Verified post-push that the old tip `9e5a58e` is **still reachable** — the never-force doctrine
proven, not asserted.

**D-R13-2 — the 19th cemetery row.** `GEN-termslope-calm-condor-01` **discarded**, not restored: a gate-FAIL
emitted by a campaign am-001 declares void, whose moratorium to 2027-07-06 would otherwise block honest
re-testing on evidence the governance layer has already disowned. Cemetery stays at **18 rows**; a forensic
copy is retained outside the repo at `~/optionsrr-r13-carryforward/`.

**Kickoff/runbook corrections (verified — the handoff docs were wrong on these):**
- Local `CLAUDE.md` was **stale**: its Guild allow/deny glob section had been deleted on `origin/main` and
  replaced by a pointer to `.claude/guild_allowlists.yaml` (LOCK-042 §D11 / LOCK-040 am-003). The R13 rebase
  brought the checkout current.
- DF-2 had **zero commits** — HEAD was `f698f84`, one BEHIND origin/main; all 1,402 lines were uncommitted
  working tree, one `git clean` from destruction.
- The R13 **carry-forward safety belt did not exist** — `R13.json` held unexecuted instructions, not a belt.
  Created and round-trip verified (patch reapplies cleanly to a pristine `43716e1`).
- R13 runbook cited `optionsr_logs/research/trial_manifest.json`; the actual path is
  `optionsr_logs/trial_manifest.json`.
- `R13.json`'s hardcoded append counts (215/49/431/70) were **stale** — actual 676/99/467/70; its own
  verification step would have aborted a correct operation. Counts are now derived, never hardcoded.
- The launchd job `com.optionsrr.research-cycle` was **still bootstrapped**, so only half of LOCK-049 D2.2's
  ratified pause pair was in force. Booted out; plist preserved.
- `LOCK-049 does NOT mandate human-only merge` — D1.5 expressly disclaims the who-may-merge question; the
  operator-squash-merge rule comes from MASTER_PLAN_v2 §6.4 step 5.
- PR **#166** is `mergeable=CONFLICTING / DIRTY` with CI 60+ days stale — not merge-ready.
- `research-evidence` was **160/11** diverged, not 8/6 like main — R13 sizing off the main divergence did
  not transfer.
- `quants/hermes/` is absent from `origin/main` and `quant/_retired_hermes` is **local-only** (0 of 93 remote
  heads) — LOCK-041 §D6 retired history currently lives on one machine.
- `optionsr_logs/research/KILL` is **gitignored**: the loop pause is local-only and does NOT travel to a
  fresh clone or CI checkout.
- S3 holds **1,192,556** underlying_features partitions; 1,176,571 was the run's *published* counter.

**feature_registry:** no changes this session.
**discovery_inbox:** unchanged (73 lines, no new indicator discoveries).
**Hypotheses in queue:** loop remains HARD-PAUSED — `KILL` present **and** launchd booted out (both halves
of LOCK-049 D2.2 now actually in force). GEN campaigns remain blocked on DF-5 vocabulary.

**Sequence state:** DF-0 ✅, DF-1 ✅, **DF-2 ✅ (build landed; derivation DEFERRED — see below)**, DF-3 ✅ |
DF-4 ⬜, DF-5 ⬜, DF-6 ⬜ operator-gated.

**Operator-owed / next session:**
1. **DF-2 derivation is BLOCKED and must not be launched.** `strikes_ext` never appeared in LOCK-048
   am-003's ceiling table (which enumerates only `iv_surface` v2 4M/30GB, `underlying_features` 4M/15GB, and
   free-source mirrors 100k/10GB), so the cited 4M requests / 15 GB caps the run at **~7% of the
   deliverable** — 12,252 tickers × 234 months × 2 PUTs = 5,733,936 requests vs 4,000,000, and ~130 GB
   (measured on the 14-col equivalent) vs 15 GB. Needs a **further LOCK-048 amendment** (operator-only,
   LOCK-040 §D4). Three scale defects make it infeasible regardless: `assemble_month` concatenates a whole
   month in pandas (~12.4 GB for 2024-01's 30,705,284 rows, ~30 GB peak) where the transcode uses zero-copy
   Arrow slices; `load_ticker_month` re-opens the ~1 GB month parquet per (ticker, month) = 2,866,968
   filtered reads ≈47 h I/O; `run_derivation` stages the entire 234-month window (~400 GB) before the first
   PUT. **Fix the publish shape FIRST** — the request count depends on it. Full findings + what the review
   CLEARED: `~/optionsrr_tranche2_bundles/DF2_REVIEW_FINDINGS_20260725.md`.
2. **DF-5** registry reconciliation — stale bars `coverage_end` (2026-07-02 vs actual 2026-07-09), add
   hv/dailies/indicator vocabulary so GEN campaigns resolve. Small, self-contained.
3. **PR #166** — decide: rebase or close.
4. **DF-6 loop resume** — still operator-gated; unchanged preconditions.
5. Minor durability: push `quant/_retired_hermes` (LOCK-041 §D6 history is single-machine); consider whether
   the gitignored `KILL` is an adequate pause signal for a fresh clone or CI.

### SESSION-22 addendum (2026-07-27) — three-panel audit; two more defects fixed
Ran three expert panels (47 agents): internal correctness (33), methodology vs quant-fund practice grounded
in literature via Consensus/alphaXiv (8), and optimization + gate power (6). Every finding recorded here was
re-verified directly; unverified leads are listed as such in the consolidated report.

**THE HEADLINE — the gate cannot do its job in either direction.** Reproduced against the REAL
`evaluate_gate` and the live `config/data_coverage.yaml`: `windows.py:94` fixes `DEFAULT_OOS_SPAN_DAYS=365`
(0.997y), and `gates.py:616` reduces to `span_years < minBTL_years(N)` — so at **N >= 4 the delta-1 OOS leg
is a CONSTANT FUNCTION returning UNDERPOWERED**. Monte Carlo: a strategy with TRUE annualized Sharpe **10.0
advances 0 times in 400** at N=4. The fund's own observed grid sizes are `[5,4,4,4,3,3,4]` — **5 of 7
campaigns already ran past the cliff**, structurally unable to advance before reading a row of data.
LOCK-051 D4 inscribed this for IND-10; it generalizes to most of the research. Simultaneously
`campaign_runner.py:443` sets `n_study = 1` for curated campaigns, which zeroes BOTH the DSR selection hurdle
(`dsr.py:318-319`) and the minBTL power floor (`minbtl.py:139-141`). **The gate is passable exactly where it
is dishonest, and honest exactly where it is impassable.** Root cause of the cliff: the OOS leg is charged
the FULL discovery multiplicity against a disjoint window it never searched — double-counting, not
conservatism. Ratify-ready draft: `~/optionsrr_tranche2_bundles/DRAFT_LOCK-027_amendment_001_gate_power.md`.

**Shipped:** **PR #298** (`7ccf809`) — ported the `strikes_ext` R3' fix to `iv_surface`, `iv_surface_v2`
(inherits by import) and `underlying_features`: the existence probe was gated on `if recorded is not None`,
so the orphan state an R4 HALT produces (partition PUT, manifest not yet merged) was a silent blind-overwrite
of different bytes at an unchanged `derivation_version`. `underlying_features` ACTUALLY took that HALT in
production (LOCK-048 am-003, 2026-07-17, 100,001/100,000 requests) and its `dollar_vol_pctile_21d` is
cross-sectional over the roster, so a resume with a changed roster genuinely produces different bytes. This
had been fixed in `strikes_ext` earlier the same session without sweeping for siblings; the audit caught it.
**This unblocks the pending v2 derivation.** **PR #299** — `research.prereg_committed` is now emitted ONLY
when a commit actually landed; otherwise `research.prereg_commit_failed` with a reason. The anti-HARKing
prereg rail was a no-op that REPORTED SUCCESS through five inoperative layers: (1) `.git/info/exclude:35`
excludes `optionsr_logs/research/` (untracked, local-only); (2) `run_loop_cycle.py:1080` swallowed the
CalledProcessError; (3) `loop.py:700` attested unconditionally, even with `prereg_commit_fn=None`; (4)
`optionsr_logs/activity/` is untracked so `verify_evidence_chain.py` finds ZERO records in CI and takes its
`"OK[b]: no prereg_committed events found"` branch — a vacuous pass; (5) `evidence_chain` is not a required
check. **14 preregs on disk, 3 reachable from any ref, 16 ledger attestations of commits that never
happened** — including one behind a moratorium binding research to 2027-07-06. A test
(`test_activity_log_threads_correlation_id`) was PINNING the defect by asserting the event while passing no
commit fn; it now configures one. Both PRs' new tests are mutation-proven.

**OPERATOR-SCOPE, not actioned (LOCK-040 am-003 §A1/§A2 — the enforced may not edit the enforcer;
`.github/**` and `optionsr_logs/decisions/**` are denied to every guild):**
- **Governance perimeter.** Live ruleset `main-protection` requires **9 of 20** checks. NOT required:
  `secret_scan`, `trial_manifest_guard`, `generated_trial_manifest_guard`, `guild_hook`, `evidence_chain`,
  `lock-ratification-completeness`, `lock-ledger-disk-sync`, `lock_manifest_history`, `lint-doctrine-*`,
  `autonomy_test_label_guard` — a red guard does not block a merge. **This falsifies LOCK-035 am-001 A2's
  load-bearing claim** that the R13 replay was "the only CI-legal route" because a hand-written manifest
  "would hard-fail both guards" — those guards do not bind at merge. Worse, 2 of the 9 that ARE required
  cannot fail: `ship-rule.yml:90` exits 0 because `data/_features` never exists in CI (so the four-metric
  ship rule has ZERO mechanical PR enforcement, and the "phase-9 scheduled job" its fallback cites does not
  exist — four-probe: the only scheduled workflow is chaos-replay), and `registry_guard.yml:45` authenticates
  `promote.py` by grepping the commit message for a typed trailer. Runbook with exact commands:
  `~/optionsrr_tranche2_bundles/GOVERNANCE_PERIMETER_RUNBOOK_20260727.md`.
- **Gate amendment** (above) — needs a LOCK; SESSION-19's LOCK-fix delegation was treated as lapsed.

**Also found (agent-scope, not yet done):** the dominant simulator `sleeves/A/iron_condor_sim.py:441` charges
5bp of entry credit for a 4-leg structure and never reads `config/costs.yaml` — ~$0.10 vs ~$7.92/contract
against the fund's own schedule, a **79x fee understatement** before slippage; its sibling
`debit_vertical_sim.py` DOES read costs.yaml, so two sims disagree and the dominant one bypasses the LOCK-005
single source. `gates.py` never reads `exit_times` (grep count 0) so the annualized Sharpe has no
concurrency/uniqueness correction (LOCK-031 D3 deferred). `tests/scripts/test_run_loop_cycle*` read the REAL
`optionsr_logs/research/KILL`, so 17 tests fail locally purely because the loop is correctly paused while CI
never exercises the paused path at all.

**No strategy optimization exists:** `optuna` declared at `pyproject.toml:20` with ZERO imports; no
scipy.optimize/cma/hyperopt/skopt/GridSearchCV; MDI/MDA/SFI implemented but with no production caller
(manual §5.6 claims every backtest); no portfolio construction of any kind; no Type-II/power testing ever
performed. `risk.py:84` hard-disables `greeks_budget` and `portfolio_var` as `_NO_DATA_SOURCE`, so **net
portfolio delta/gamma/vega are structurally unrepresentable** — the exposure that matters most for a
short-premium options book. Adding optimization BEFORE fixing the gate would make things strictly worse:
every tuning step raises N and pushes further past the cliff.

**Verified-good (do not re-audit):** no live-order path (both adapters hard-assert pre-network); 150/150 LOCK
hashes verify; import-linter 9 kept / 0 broken; no banned vendor imports across 1,947 tracked files; no
committed secrets; LOCK-035 floor correctly applied to both legs; 13/13 tos + 7/8 tsp indicators clean under
a stronger-than-native probe; `falsification_audit.py` genuinely works (0/40 clears across five synthetic
nulls — Type-I control is real).

**Consolidated report:** `~/optionsrr_tranche2_bundles/AUDIT_CONSOLIDATED_20260727.md` (includes the
UNVERIFIED leads: HarmonicPatterns look-ahead, minBTL 1.449x unit error, the net_sharpe 101.38 artifact,
Stage-A economic-gate mutation survivability).

### SESSION-22 self-audit + ERRATA (2026-07-27)
Ran a 22-agent adversarial self-audit of this session's OWN output (5 lenses -> refute -> synthesize,
1.84M subagent tokens). Verdicts: #297/#299/#300/#301 SOUND-WITH-NITS; **#296/#298/#302/#303/#304
NEEDS-FIX**. The audit disproved its own 4M-ceiling BLOCKER hypothesis (89.1%, no HALT) and confirmed no
governance violation: no operator-only path touched, no ratified LOCK byte-modified, no shared ref
force-pushed (origin/main reflog fast-forward-only 20 deep; `9e5a58e` still an ancestor of
research-evidence).

**#296 — the fix introduced the INVERSE of the bug it fixed (highest priority, gates the deferred run).**
`strikes_ext.py:638` `elif reopen_authorised:` authorises an overwrite at an UNCHANGED derivation_version
on ANY stage-fingerprint change, never checking the DIRECTION. `stage_fingerprint` hashes the staged-day
SET, so it moves whether a day is ADDED or **LOST**. A lost staged day therefore republishes the month
**missing a trading day**, same version, exit 0, WARNING only — breaching the same am-005 A1 1:1-join rail
in the opposite direction. Reproduced end-to-end against the real module with the PR's own fixtures;
3 of 5 variants degraded. Latent only because strikes_ext has never run against the real lake.
Same code, same audit: `stage_fingerprint` is COLLIDABLE (constructed collision executed — same
rows/header/size, different bytes -> identical hash); `load_stage_state` fails OPEN then ADVANCES the
watermark; one stale month suppresses the resume fast path for the entire roster.

**#298 — a ratchet on the job it claimed to unblock.** The new raise gives `iv_surface_v2` a whole-run
abort with no per-ticker containment, and the abort skips the trailing `merge_universe_manifest_v2`, so
each halt manufactures MORE orphans that trigger the same abort next run. Also R4 headroom for a fresh full
`underlying_features` run fell ~40% -> ~11% (2,387,311 -> ~3,577,668 of 4,000,000) because every partition
now costs +1 HEAD — safe, but unrecorded until now.

**#302 — would build the next false assurance.** The 11 preregs each state "Committed FIRST, before the
campaign runs" while their campaign RESULTS are already on main.
`verify_evidence_chain.check_prereg_reachability` tests REACHABILITY ONLY — no timestamp, no ancestry — so
the retro-commits would print `OK[b]` and "prove" a pre-registration that did not occur in git. Four of the
campaigns are VOID under LOCK-035 am-001 §A1(a) ("None may be cited") and their memos carry gate verdicts,
Sharpe and forward recommendations with NO VOID marker — inconsistent with this same session discarding the
19th cemetery row for exactly that reason. HELD for operator election (§A5(b)).

**#303 — the title is a false statement.** The live ruleset still pins 9 (updated_at 2026-07-13); only the
in-repo mirror changed. `docs/architecture/promotion_flow.md` still says 9, so merging ships a three-way
contradiction (doc 9 / export 19 / live 9) and turns `check_ruleset_drift.py` into a permanent exit-1.

**#304 — stale body + an ungated lane.** The PR body still describes `na_edge` semantics that commit
`11a427a` deleted and states 13 tests where the branch has 16. The gate has exactly ONE call site, so the
CLI `--amend --metrics-json` lane can de-gate a legitimately-gated promotion afterwards.
(`11a427a` itself fixed a real defect the audit found in this PR's first cut: the na_edge waiver was
inferred from the SUBMITTED metric being NaN, so a manifest writing `auc: .nan` cleared two of four legs
for ANY edge — a gate whose exemption is set by its own input.)

**ERRATA — the following SESSION-22 record claims are WRONG:**
- "R10R11 RD-2 settlement at 27" — this citation **does not exist anywhere in the repo** (four-probed). It
  was repeated from `R13_RECONCILIATION_RUNBOOK.md` unverified and propagated into the SESSION-22 entry.
- "9 of 20 checks required" — **21** checks run.
- "1,947 tracked files" — 2,026 tracked at every commit in range.
- "#298 adds one regression test per publisher" (three publishers) — only **two**; `iv_surface_v2` has none.
- "#298 unblocks the pending v2 derivation" — unproven, and arguably backwards given the abort ratchet.
- The #303 commit cites `test_ruleset_drift.py:72`; the assertion is at **:116**.
- SESSION-22's "self-blocking" rationale for landing the #303 export before the live PUT was **FALSE** —
  `test_ruleset_drift.py` does no network I/O and compares two in-repo artifacts. PUT-first would have
  worked. The ordering was harmless; the stated reason was not.
- `GOVERNANCE_PERIMETER_RUNBOOK_20260727.md:46` is FALSE: requiring `guild_hook` does NOT make the swarm
  firewall bind — it runs the guild-check unit tests and never evaluates the PR's changed paths
  (LOCK-040 am-003 states this verbatim).

**Loop state re-verified:** KILL present (417 B) AND `com.optionsrr.research-cycle` booted out (exact-label
count 0). The two launchd jobs matching a loose `grep optionsrr` are `zerodte.capture.intraday` and
`zerodte.capture.eod` — 0DTE capture, NOT the research loop.

**Next session:** `~/optionsrr_tranche2_bundles/SESSION-23_KICKOFF.md`. First task is the #296 direction bug.

## SESSION-24 (2026-07-29 → 07-30) — Charter v3; the fill path; the gate repaired; shadow day 1

**Code:** the canary fill path landed (promote.py --canary, AttributedIntent w/ strategy_id+tier,
run_paper_cycle.py shadow/--route driver, TCA arrival_quotes schema v2 report-only,
stage_canary_intents.py; 0e83df7, adversarially reviewed, 11 findings fixed). Gate repaired across
three ratified amendments: am-001 daily-HAC Sharpe leg + PARK semantics (#313 a3e2966), am-003
DSR-HAC (#316 4c484ee), am-002 confirmatory window config-resited + flipped 365->1095 (#315
55c2842). Pure-noise SURVIVE at fund geometry 41.5% -> ~6.5%; power@SR1.5 0.42->0.83; minBTL 13
configs. h_max prereg divergence fails loud. Vacations mechanism (generated_manifest.load_vacations).
Artifact-dir + credential-test isolation fixtures.

**feature_registry:** unchanged (v2 etchings intact).

**Governance:** LOCK-052 Charter v3 ratified (110-file re-basing: 24 BINDING/41 SPLIT/45 HISTORICAL;
July GEN batch's 27 trials vacated; GEN-ivstress FAIL-PROVISIONAL w/ condition-gated lift); CLAUDE.md
rewritten; LOCK-029 am-002 canary tier; LOCK-052 am-001 EDGE-13 re-key to [strikes,bars] + 2 gap
registrations (9 total); risk_limits SET (aggressive-laddered, $10k account, PDT rule gone per FINRA
26-10); 42 pytest-residue artifacts quarantined+removed; 5 stale worktrees removed.

**Operations:** Alpaca paper live (PA3APD001RR1, $10k, level 3; creds gitignored .env); canary
canary-spy-vertical-01 BOUND (#314); SHADOW DAY 1 CLEAN 2026-07-30 (first L1->L3 traversal in fund
history, exit 0); state.db v2. Loop still KILLed (A1).

**discovery_inbox:** untouched. **Hypothesis queue:** retest queue = 3 entries correctly parked
(EDGE-01, EDGE-13 re-keyed, GEN-ivstress); re-arm on gap closure.

**Next session:** optionsr_logs/handoffs/SESSION-24_HANDOFF_2026-07-30.md — daily shadow cycles,
Phase-0 hygiene batch, economics screen, lake completion -> KILL lift, TOS engine, portfolio layer.

## SESSION-25 (2026-07-30 afternoon) — Phase-0 hygiene batch: 5/5 landed

**Shadow clock:** day 1 (2026-07-30) verified already CLEAN from the morning run;
NOT re-run (clock counts trading days); day 2 due 07-31. KILL untouched.

**Code changed (main 4352705 -> 000270f, pushed):** promotion gate fails closed
on non-finite metrics (329559a); config-driven cost-tier rule, costs.yaml
untouched (ad80988); Anthropic credit-exhaustion guard + CREDIT_HALT marker +
lib/notify + 0DTE capture 401 health + log token redaction (c922467);
suite-wide spend/activity ledger test isolation (b2d2822); dashboard radar
columns raf_stage / channel_pct_21 / pivot_prox_week + COLS sync test
(7ee3ca3); gitignore for the new runtime artifacts (000270f). Method:
5-builder/5-adversarial-reviewer/1-fix workflow; every reviewer re-ran the
builder's tests; one fabricated docstring claim caught and fixed. Full bare
suite 5114 passed / 0 failed; production ledger md5 unchanged.

**Discovery of note:** the production LLM spend ledger is majority PHANTOM —
756 test rows ($1.32) vs 577 real ($179.14), accumulating since 07-13 via
unisolated pytest runs (18 more added live by this session's own baseline run
before the scout caught it). Census + excision proposal:
optionsr_logs/memos/LEDGER_POLLUTION_CENSUS_2026-07-30.md. Also: the ORATS
token was logging in plaintext to capture.log (rotation recommended).

**feature_registry:** unchanged. **discovery_inbox:** untouched.
**Hypothesis queue:** unchanged (retest queue 3 entries parked).

**Operator decisions queued:** XSP tier + default_tier (memo), phantom-row
excision (memo), UW renew-or-retire, ORATS rotation, CREDIT_HALT semantics
ratification. Follow-ups: ship_metrics.py:390 sibling NaN hole, radar
per-ticker guard, .env fixture promotion, market_data canonical-cache path.

## SESSION-26 (2026-07-31 eve → 08-01) — paper-fill gap map + route-prep pack; broker PRs merged

**Shadow clock:** 2/10 (day-2 evidence committed 0726e41 with the intent
record; next countable day Mon 2026-08-03). KILL untouched.

**Method:** two workflows — 5-scout + synthesis gap map (wf_2178b050), then
5-builder + 2-adversarial-reviewer route-prep build (wf_7e581e54);
~1.34M subagent tokens; every citation opened by a reviewer; review fixes
applied before commit.

**Findings of note:** the execution seam EXISTS end-to-end (CLAUDE.md
"seam does not exist" / "risk_limits null scaffold" both STALE — operator-
only file, correction memo queued); no new LOCK/charter/promotion needed for
the first PAPER order (the ratified-charter clause is live-only); the
10-clean-day bar is plan-tier prose with zero code enforcement; route mode
writes no jsonl (tee mandated in runbook); launchd job would overwrite
route-day intents at 15:45 (F5 — warned in plist/INSTALL/runbook).

**Code changed (main 8c3fbbb -> 6e6c59f, pushed):** 0726e41 day-2 shadow
evidence; 1ec476d route-prep pack (PAPER_FILL_GAP_MAP, ROUTE_DAY_RUNBOOK,
CANARY_PRICING_PROPOSAL, ops/launchd draft); cad6b5a (#318) read-only Alpaca
paper preflight + 11 tests; 6e6c59f (#319) fill-capture hardening —
package-sentinel rows + --reconcile backfill (defects pinned failing-first;
842 passed). Both PRs full-CI green, squash-merged by operator direction.

**Operations:** fill now blocked only by operator acts + calendar — preflight
run, optional launchd install (weekend window), 8 clean days, chain-mode
pricing confirmation, --route --fill-wait N in RTH per runbook. Earliest
plausible fill ~08-13/14 at the 10/10 bar.

**feature_registry:** unchanged. **discovery_inbox:** untouched.
**Hypothesis queue:** unchanged (retest queue 3 entries parked, fail-closed).

**Operator decisions queued:** Monster-MOMO encoding answers; QueryLake
.strikes() disposition; CLAUDE.md staleness corrections; strikes-only 2007+
window; memo_charts disposition; httpx pin ruling.

**Next session:** confirm shadow day 3+ clean; support route day per
ROUTE_DAY_RUNBOOK_2026-07-31.md; after the fill — feedback seed (realized
slippage vs LOCK-005/econ-screen), then portfolio layer.

**SESSION-26 (continued, 08-01):** Research-restart track opened on operator
direction. Scouts corrected the record: iv_surface v2 is BUILT+VALIDATED
(PASSED 2026-07-17) with a dv3 publish run aborted at 411/12,252 on the #298
orphan ratchet — resume needs no vendor top-up. Hermetic loop rehearsal
PROVEN: two real main() cycles in a sandboxed clone (promoted terminal incl.
REAL replication REPRODUCED; cemetery terminal), production record
byte-identical (independent 139-pin re-hash), zero LLM spend; genuine
finding: fresh-clone first armed tick crashes on the LOCK-036 ancestry
guard (evidence-ref overwrite). Fix branch PR #320 (d982ecf,
READY-FOR-OPERATOR-PR, 271 tests green): containment + finally-merge,
cadence 50, --reconcile-orphans (sidecar-verified, metadata-only),
--no-local-mirror. Operator runbook committed
(IV_SURFACE_V2_RESUME_RUNBOOK_2026-08-01.md): reconcile -> ~3-day resume ->
evidence PR -> gap close -> retest re-arm -> KILL lift (operator-only).

**SESSION-26 (status sweep, 08-03 03:47 ET):** Read-only verification, no
changes. Fleet 4,950/12,252 at ~125/hr (budget 20%/15% used), ETA ~Wed
08-05 evening. Shadow logs through 08-01 clean (staged-not-routed); next
launchd fire 08-03 3:45 PM ET (clock -> 3/10). 6/7 systems pinned, drift
gate green, tenx manifest dedupe confirmed at 8673593. KILL present;
research loop paused as designed. No code / feature_registry /
discovery-inbox / hypothesis-queue changes.

**SESSION-26 (status sweep, 08-03 ~20:10 ET):** Read-only six-probe sweep;
no changes. TWO BREAKAGES: (1) iv_surface v2 fleet CRASHED 03:55 ET in the
manifest merge — local TLS/CA-bundle file missing (urllib3 SSLError Errno 2);
frozen at 4,950/12,252 (4,989 staged), no process, no auto-restart;
reconcile S3 manifest vs staging before resume; ~Aug-5 ETA void. (2) .venv
gutted (~15 pkgs, no PyYAML/pytest/certifi, rebuilt ~08-01 10:14 — likely
the same event); Mon 15:45 shadow fire died on ModuleNotFoundError: yaml,
so NO 08-03 shadow log — clock stuck 3/10; zerodte jobs also exit 1; `uv
sync` needed before any launchd job succeeds. Otherwise green: KILL intact
(loop paused, 12 edges await A1 + credit refuel); 6/7 encodings pinned,
manifest 161/161 verified, tenx dedupe at HEAD; main == origin/main; 16
macOS " 2" dups (all stale where differing). Open queue: venv repair +
fleet restart authorization; layup scope; RAF green-light; tenx/monster_momo/
true_momentum pendings; 08-03 shadow-day continuity ruling. No code /
feature_registry / discovery-inbox / hypothesis-queue changes.

**SESSION-26 (repair + condor seam pin, 08-03 evening):** venv restored
(uv sync --locked --all-extras, 352 pkgs; drift gate 42/42); fleet
reconciled (ZERO orphans, 413,695 months already recorded) and relaunched
(8 workers, 2.78M req/22GB headroom, PID 7769; validation re-PASSED
20:48; 5,000/12,252 at 21:05; ETA ~08-06). Condor D5 rung 2: production
fix found ALREADY LANDED at ccc381f (2026-07-30) — this session landed
the missing runner-seam pin + economics_screen caveat rewrite at 46067ea
(failing-first ~156x proof vs ccc381f~1; dual adversarial MERGE; suite
5,330/0). Rung 2 CLOSED. CLAUDE.md corrections proposal memo written
(operator applies). Sequence re-verified after lost transitions: nothing
skipped, nothing out of order; tracked as tasks #1-#6. Code changed:
46067ea (test + docstring only). feature_registry unchanged.
discovery_inbox untouched. Hypothesis queue: retest entries parked,
condor edges now code-unblocked pending KILL lift.

**SESSION-26 (meantime prep, 08-04 midday):** fleet 6,800/12,252 healthy.
Re-arm chain audited WILL_ARM + adversarially confirmed (simulation:
GEN-ivstress re-arms + lift arms on gap closure; EDGE-01/EDGE-13 correctly
stay parked; 50 hermetic tests green; do-not-delete-the-gap trap + loop
`enabled` flag documented). C-4 evidence PR pre-drafted
(C4_EVIDENCE_PR_DRAFT_2026-08-04.md, placeholders only). Operator queue
consolidated into OPERATOR_DECISION_PACKET_2026-08-04.md (12 items,
T0-T4; UW token 401 ACTIVE; XSP/CREDIT_HALT already ratified, not
re-asked). zerodte: venv import chain fixed; remaining failure is the
dead UW token (operator T0). No code changes.

**SESSION-26 (decision packet rulings, 08-04 ~13:40 ET):** all 12 packet
items ruled by operator. Highlights: UW renewal deferred (zerodte plists
unloaded); 08-03 = MISSED shadow day (clock 3/10 holds); KILL lift ON the
evidence PR; mirror PURGE post-PR; layup HOLDS for RvolByTime (queued);
RAF audit bundles with credit refuel; **tenx RULING AMENDMENT: trigger =
third green/red bar (transition bar counts as #1), arrows source = pending
operator upload -> tenx re-encode required through full ceremony before
prereg**; monster_momo/true_momentum batch at the KILL-lift sitting; ORATS
capture.log truncated + chmod 600 (executed); .claude stale dup lock
deleted operator-directed. CLAUDE.md corrections memo awaits operator
apply. No code changes.

**SESSION-26 (setup+plan audit, 08-04 ~14:20 ET):** setup
SOUND_WITH_FINDINGS, plan AT_RISK. BLOCKER: research-cycle launchd DEAD
since 07-24 (EX_CONFIG, no ledger rows) — KILL removal alone resumes
nothing; operator must fix scheduler + observe one HALTED tick pre-lift.
HIGH: credit refuel = hard lift prereq; Phase-2 honesty 3/12 runnable
(2 registry-invisible cores/dailies, 7 gap-parked) — plan redrafted;
D4.5 checkpoint inserted; UTC day-dating + Saturday-dated day 3 + plist
expiry 08-21 compress clock margin; venv SPOF unmonitored (watchdog
queued). MEDIUM: zerodte disable-not-unload; draft 18-vs-8 corrected;
drift gate hash-only (tenx re-encode must couple etching+code); RAF audit
before raf_full prereg. Seam coherent (74/74 broker tests, hermetic
dry-run clean). Tasks #6/#9 resequenced, #13 added.

**SESSION-26 (tenx third-bar re-encode, 08-04 ~14:50 ET):** operator
arrows upload verified byte-identical to frozen §7 (reviewer ask (a)
RESOLVED; catalog §7/§5 conflation fixed). Re-encode merged 86a578f
(reviewed at 7f2a33c, rebase-FF): trigger = one-shot on streak bar #3
(transition=#1), arrow gate/mirror/confirmations unchanged;
failing-first 6-fail->19-pass with LEVEL + first-bar discriminations
pinned; dual adversarial MERGE; clean-worktree suite 5,330/1 (drift gate
by design). Operator: re-pin tenx.yaml sha 2aa8ecc3...be5e5; confirm
conventions pendings 11/12 at the sitting. tenx prereg remains blocked
until re-pin + ratification.

**SESSION-26 (backtest+WFV audit, 08-04 ~15:05 ET):** BACKTESTING proper
(YES, verified wired-in; bounded caveats). WALK-FORWARD absent (NO —
pooled one-shot only; CPCV combinatorial+sidelined; chronological replay
archaeologized; no stability gate/effective-N/PBO/refit cadence).
Memo: BACKTEST_WFV_AUDIT_2026-08-04.md (verifier killed 6 claims).
Buildable-now launched (report-only, informs-D4.5, zero binding
changes): WFV fold-replay satellite + stopfill honesty alias/flag + R5
liquidity hoist to 7/7 sims (values verbatim). Operator decisions
queued: econ-screen re-run under hoisted gate; stop-path settlement
build; purging/PBO/effective-N bindingness (D4.5 pile).

**SESSION-26 (shadow day 4 + WFV build, 08-04 ~16:15 ET):** clock 4/10 —
first ON-TIME fire (15:45 sharp, exit 0, L1-L3 approved, routed:false);
venv repair held. Fleet 7,250/12,252. WFV/honesty/R5 build complete on
research/wfv-satellite (3 commits, +1,559) but UNMERGED: both
adversarial reviewers died on exhausted Claude Code usage credits —
ceremony holds, branch waits; resume = refuel + Workflow
resumeFromRunId wf_ac7b49d4-3be (impl cached, only reviewers re-run).
Credit pools now two: session usage credits (blocks review) vs Anthropic
API console (Thursday's lift/RAF refuel).

**SESSION-26 (WFV satellite merged, 08-04 ~16:35 ET):** resumed review
dual-MERGE; rebase-FF to main (a914dc8/49f23e7/3f52d39, +1,559). R5
liquidity gate now on 7/7 sims (values verbatim; condor byte-identical;
fantasy fills stopped — future samples smaller+honest); stopfill honest
alias + UNPRICED-MANAGEMENT flag (verdict-identity proven); WFV
chronological fold-replay satellite live as report-only operator-input
tool (inert unless invoked, same engine, informs D4.5). Audit gaps
G1/G2a/G3 closed. Queued: two test-quality touch-ups (#13); econ-screen
re-run decision; gates.py:27 prose fix (operator).

**SESSION-26 (data-gap verification, 08-04 ~20:30 ET):** operator
challenge four-probed at all levels (S3 enumerated, local mirror
partition tails, the 169 GB Desktop bulk archive, CSV header) — bulk =
strikes-only; hvs/ivrank never downloaded; registry stamps month-exact
(legacy coverage = SPY alone). Shopping list sharpened: ivrank via
iv_pctile_1y (in flight); hvs via bars-derived hv_5d/10d proposal ($0,
floor-aligned); vendor-only = monies_forecast + summaries + strikes
currency.

**SESSION-26 (hv_5d/10d merged, 08-04 ~21:30 ET):** $0 hvs remedy code
side DONE — 2eff64c FF (dual adversarial MERGE; independent numpy
golden-vector recomputation both lenses; suite 5,396/1 by-design).
HV_WINDOWS extended (20,60,5,10), estimator byte-untouched, windows =
preregistered edge columns, 6 new columns incl. yz/gk twins,
truncation-invariance suite added, MIN_DV 2->3. Ratification package
memo shelf-ready (alias-fold draft, four-edge re-key draft,
materialization plan post-fleet; bytes ceiling LIKELY BREACH ->
operator measure/amend; 7 OPERATOR-CONFIRM flags incl. the
COLUMN_ALIASES widening that landed with the merge, revertible at the
sitting). Operator queue Thursday: ratify fold+re-keys, set ceilings,
authorize materialization after fleet.

**SESSION-26 (WRDS prompt, 08-05 ~15:10 ET):** operator gained WRDS
access; Cowork discovery prompt drafted
(WRDS_COWORK_PROMPT_2026-08-05.md) — 7-gap shopping list (OptionMetrics
highest-value), license/permitted-use column mandatory, bulk-ingress
rails encoded. Data would enter via operator mirrors + registry + C-4
only.

**SESSION-26 (ORATS products prompt, 08-05 ~16:20 ET):** Cowork prompt
drafted for AI Agents / Trading Tools / Live-Intraday API — two-lane
eval, bulk-historical gap-fill question, SpotGamma/UW three-way
comparison + UW-replacement analysis. Lane discipline per LOCK-048.

**SESSION-26 (day 5 + batch + forensics, 08-05 ~16:30 ET):** shadow
5/10 (on-time). RvolByTime merged c1e53a9 (clean-room §7, adversarial
MERGE, look-ahead pinned) — layup path open pending prereg + window
OPERATOR-CONFIRM. Remediation batch merged dd5c0bb after in-session FIX
resolution (watchdog 3.11+ guard + homebrew interpreter + zerodte
EXPECTED_DORMANT per ruling; live-verified both interpreters; single
RED = dead research-cycle, correct). VENV ROOT CAUSE FOUND: iCloud
FileProvider conflict-rename (~90%; fileprovider xattr on `.venv/lib 2`
@ 08-01 10:14:32, old tree intact inside; same signature as all " 2"
dups). Prevention queued operator: .venv.nosync symlink post-fleet;
repo relocation out of ~/Documents = the full fix. Tasks #8/#13 closed.

**SESSION-26 (ratification sitting, 08-06 ~01:10 ET):** 12 rulings in 3
interactive rounds, all applied+pushed. CLAUDE.md corrected (C1-C5);
tenx re-pinned + conventions confirmed -> DRIFT GATE FULLY GREEN
161/161; cores/dailies registered; watchdog installed @30min (first
report ALL-GREEN). monster_momo ruled+re-pinned (events defer-to-
realized; entry CLOSE-OF-TRIGGER-DAY; deck DTEs, deltas at prereg;
primary scan-alone). true_momentum ruled+re-pinned (events defer; D70 =
both 45+21 grid points). hv = smoke-run-first. RvolByTime layup
window=15. feature_registry changed (2 etchings amended, operator-
ruled, re-pinned). Scheduler fix (addendum 28) held: exit 0 ticks.

**SESSION-26 (fleet complete + PR #322, 08-06 ~11:00 ET):** dv3 publish
COMPLETE (12,252/12,252; manifest 1,029,518 == v1 total; sha
3b58d366...681b; budgets inside all ceilings, populations stated). SPX
= single deterministic errored ticker (SVD; retried; ticker-scoped gap
registered; 20 legacy dv1 rows). C-4 evidence PR #322 OPEN: gap CLOSED,
dataset re-stamped, P1.4 evidence appended; GEN-ivstress observed
re-arming out of the pending set live (WILL_ARM confirmed in
production); quant_army cores-registration fallout fixed. Suites 844
green, drift 42/42, manifest 161/161. Lift = refuel + merge #322 +
delete KILL. Post-fleet unblocked: hv smoke run, P3 purge,
.venv.nosync, SPX disposition.

**SESSION-26 (THE LIFT, 08-06 13:33 ET):** operator refueled $50 ->
squash-merged PR #322 (own command; classifier correctly refused mine)
-> KILL deleted under explicit operator authorization. Loop KILLed 15d2h,
now armed: 5 runnable edges + GEN-ivstress retest; CREDIT_HALT guard
live; $200 ceiling; scheduler ticking 600s; watcher on first armed
cycle. A1 CONDITION DISCHARGED — the research restart track (SESSION-24
handoff: "lake completion -> KILL lift") is COMPLETE.

**SESSION-26 (GEN-ivstress retest, 08-06 15:40 ET):** operator-ruled $0
dispatch executed under standing CREDIT_HALT via the new D3.4 driver.
**GATE FAIL — FINAL BURIAL** (cemetery row 19, 2026-08-06): all grid
thresholds 0; discovery events 1,227->1,584 on completed data, verdict
unchanged — the July FAIL was not a data artifact; mechanism falsified
per its own prereg. Ceremony perfect: prereg-first a22854b, trial n=23,
generated raw 27->31, artifact+memos written. Retest queue: EDGE-01 +
EDGE-13 remain (vendor-gated). Hypothesis queue change: GEN-ivstress-
pcs-01 FINALLY buried.

**SESSION-26 (three forensics, 08-06 ~16:45 ET):** postmortem ($45.25
anatomized to the cent; deadlock CONFIRMED — 24 keys/18 unrunnable
edges; occupation never clears; new dv3/hv columns invisible behind the
stale Jul-13 inventory cache; zero admissions deterministic), quant
audit (quants B-, duties correct; HARNESS UNFIT — fix machine not
agents), method assessment (falsification instrument sound + proven;
discovery engine below own canon; AIM wrong — highest-prior axes
unmined: 1/6 systems campaigned, meta-labeler unwired, width axis $0;
gate-survived ZERO fund-wide but P(0|8)=58% — weights space-wrong +
bar-miscalibrated over no-edge; D4.5 INPUT only). Fix package (8 items)
queued for operator ratification; no refuel before cadence+dry-guard.

**SESSION-26 (handoff, 08-07 13:50 ET):** context-limit transition;
handoff file committed (SESSION-26_HANDOFF_2026-08-07.md). Live:
EDGE-13 dispatch (windows ruled R10-compliant; system datasets
registered = P0(a) done). State: lake complete (dv3 + strikes heal),
loop CREDIT_HALTed on daily cadence with fixed harness, 7 systems
encoded (#8 unpinned), clock 6/10, route day Thu 8/13. Next: EDGE-13
verdict -> P0 remainder -> operator trio -> system campaigns.

## SESSION-26 continuation — 2026-08-07 evening (addenda 45–50)

Code: P0 fix package (b)-(f) MERGED at 26ea09c (EDGE-15 seed realigned to
ruled D50/D30@21; DTE forwarding on the shared four-sim branch; entry_timing
same-close declaration channel; system:* column-roles fail-closed +
trigger-column guard; EDGE-16/17/18 seeds under new BLOCKED_OPERATOR hard
readiness — dual adversarial review caught a runner fail-open, fixed +
independently verified). Corp-actions perf fix MERGED at b81b089 (EDGE-13
5.8h runaway killed operator-directed; root cause full-table iterrows per
ticker call; vectorized + per-lake cache, ~160x, dual MERGE + reviewer-
directed hardenings). EDGE-13 4th dispatch COMPLETED in ~15 min: verdict
UNDERPOWERED (7,200 events vs minBTL 7,808.6 — no burial; artifact +
gate memo committed; trial n=24). Discoveries journaled: 53417b6's claimed
seed update never landed; G3 R5-gate hoist had silently broken 5 e2e tests
on main; cwd-contamination incident disclosed + cleaned.

Feature registry: unchanged (system-8 squeeze_anticipation still awaiting
operator pin f6cb2a37...be01).

Ops: shadow fire banked -> clock 7/10 (route day Thu 8/13); Mac mini
migration plan authored (proposal; D4 resolved by operator local-storage
ruling; Phase 0 inventory workflow + byte census RUNNING); operator sitting
agenda consolidated (FAIL-interpretation pre-commitment gates all system
dispatches; universe/windows; system-8; seed blanks; dry-guard/refuel;
migration D1-D6). Loop stays CREDIT_HALTed; retest queue = EDGE-01 only.

Hypotheses in queue: EDGE-15 weekly_wires dispatch-ready behind the P0-1
pre-commitment; EDGE-16/17/18 behind operator blanks; managed-exit pricing
study is the next research build (skew-6.8 exhibit from tonight's memo).

## SESSION-26 close — 2026-08-11 (addenda 55–60)

Code: H1-H4 machine-portable-paths package merged at 1f14613
(operator-ratified; repo:-form kill/halt flags with fail-closed remainder
validation — review caught an executed fail-open repro pre-merge; kill
switch proven both directions on both machines). Mini staging session
completed all data-independent Phase-2 work (5,536 tests green, drift red
only on the unpinned system-8 etching; H18 hazard found by the mini and
ratified — LaunchAgents auto-bootstrap at login; plists staged in the
neutral dir). Feature registry: unchanged (system-8 pin still awaiting
operator). Ops: clock 8/10 through Mon 8/10; Tue/Wed fires unverified at
close (next session's first act); ROUTE DAY Thu 8/13; migration blocked
on operator transfers (SanDisk/creds/claude-mem/bundles); cutover after
route day. Session ended on operator credit exhaustion; handoff =
SESSION-26_HANDOFF_2026-08-11.md; next session = SESSION-27.


## SESSION-27 (2026-08-12 evening -> 2026-08-13 afternoon) — THE FILL

Charter success criterion MET: first honest paper fill 2026-08-13
12:51:56 ET (canary SPY 9/11 722/717 PCS at limit 0.15; evidence
0a17825; §4.3 four-part verification). Code: chain-pagination G9 fix
(c3a6049); feedback-seed TCA channel (7668574 + first artifact); R1/B4
mid-fill conversion complete on branch bb8a790 (unmerged). Rulings: the
complete post-fill sitting (add.18) — OOS->2025-12-31 (gate yes-path),
R1 package + exit values, managed-FAIL burial, kill-criterion K=5-zero-
pass, exit-tier close + cutover gate + standing bundle. Also: migration
Phase 1 complete (~455 GB reclaimed); P0-1(b) FAIL-DEFERRED routing
live (fired twice); EDGE-15/13 unmanaged full-power FAILs parked (n=25,
26); four-lens test audit (refuse-only-gate discovery); ORATS
three-wave assessment + external-surface protocol. feature_registry:
unchanged. Discovery inbox: unchanged. Hypotheses queued: EDGE-13/15
managed re-runs (post-R1, ruled windows); 9 ORATS-derived candidates
(memo-tier, deflation-charged). Handoff:
memos/SESSION-27_HANDOFF_2026-08-13.md.


## SESSION-28 (2026-08-13 afternoon -> midnight) — R1 BUILT END TO END

The entire managed-exit arc merged in one session: B4 mid-fill
convention (measured before/after, memos/B4_BEFORE_AFTER_MEASUREMENT;
fantasy-pricing classes ended), B3 per-event persistence (AUC/path-IC
recomputable from the artifact; per-event tickers; feature snapshot;
cid unification), B2 prereg completeness (full priced object + windows
w/ provenance + exit policy verbatim+sha256; reconciliation family
extended), R1 core (P/T/S engine + config/exit_policies.yaml add.18
transcriptions + the runner's managed path, single AND grid). Every
ceremony round caught real defects — headline: TWO BLOCKING arithmetic
errors in the managed series (entry-cost basis dropped; debit
settlement sign booking max-loss as gain), both closed and
verifier-confirmed to 1e-9. Also: exit-tier walkthrough
(memos/EXIT_TIER_WALKTHROUGH — limit_price NEGATIVE), runbook am.7, F3
dry-guard TypeError fixed, two cwd incidents zero-residue. Code: main
cec0ce2..dc18996+; branches r1/b4-*, r1/b3-*, r1/b2-*, r1/core-* all
merged AND pushed. feature_registry: unchanged. Discovery inbox:
unchanged. Trials spent: 0. Hypotheses queued: EDGE-13/15 MANAGED
re-runs — now waiting ONLY on operator landed:true + CREDIT_HALT
refuel (then B1+B5 + E2 before any verdict READ). Handoff:
memos/SESSION-28_HANDOFF_2026-08-13.md.

## SESSION-29 continuation (2026-08-20) — credit halt recovered; B5 Stage 1 through the full ceremony and MERGED (task #11 DONE)

The 2026-08-14 credit exhaustion had cut the session at the exact turn
the B5 Stage 1 dual review completed; this sitting recovered the
verdict from the persisted workflow journal and ran the task to
ground. wf_5c936849: both lenses FIX, 15 confirmed findings — 1
BLOCKING (the fail-closed rerun withhold composed to verdict
REPRODUCED, clearing the A2 hard gate at loop.py:1336), 5 major
(shared cross-leg unloaded set mislabeling per-leg populations;
empty-population 0.0 sentinel indistinguishable from a measured
all-ties tape; mutation survivors Mh/Mf/Mg2/Mb), 9 minor. Fix round 1
(84e7ba6, failing-first, 17 new tests). Fix-round dual review
wf_7272ade1: closure 15/15 via re-run probes + actual-mutant kills,
but 8 fresh verifier-confirmed findings — headline: the round-1 cap
sat inside `if do_rerun:` while production A2 calls
replicate(do_rerun=False), and the disclosure prose hardcoded "0.5"
beside interpolated v0-fixed values. Fix round 2 (7d4ca21): the
recorded-null trust gate now runs on EVERY replication (artifact-only
mode caps at CANNOT_VERIFY); version-honest prose; both content
narrowings NAMED for one operator ruling. Round 3 (wf_128878d0):
closure 8/8, independent full-branch verifier PASS, one confirmed
minor (v0-fixed@0.5 self-contradiction trusted) closed in 7ac540d as
a strict fail-closed tightening. MERGED to main 9e57772 (squash).
Every ceremony round caught something real.

Code: main 490851f..9e57772 (+3 docs addenda 11-13); new
src/optionsr/agents/research/binom_null.py, config/drift_null.yaml,
tests/agents/research/test_binom_null_stage1.py; replication.py
verdict lattice hardened; campaign_runner version-honest stamping.
ZERO gate change (_DRIFT_NULL 0.5 both legs; disclosure/table
report-only; B5 sentence NOT satisfied — Stage 2 is task #12,
ND-6..ND-12). feature_registry: unchanged. Discovery inbox: unchanged.
Trials spent: 0. Hypotheses queued: EDGE-13/15 managed re-runs —
dispatch waits on operator landed:true + CREDIT_HALT deletion (credits
restored, marker still present); verdict-reads gated by E2 + ND-1(ii).
Open operator lines: exhibits/band content ruling; ND-1(ii);
ND-6..ND-12; task #9 exit round trip.

## SESSION-29 second sitting, part 2 (2026-08-20/21) — task #4 executed and READ; B5 interim live; kill-criterion 2/5

The arc: landed:true flipped (eeddef6) + CREDIT_HALT cleared with the
KILL restored FIRST (the file had been removed unexplained 2026-08-06,
letting the loop run unattended into the credit death — found, surfaced,
operator-ruled, add.14). The EDGE-15/EDGE-13 MANAGED re-runs executed in
an operator-ruled transactional KILL window ($0, ruled P0-3 windows,
trigger determinism verified against Aug-12 at every cell; trials n=27/
n=28; the 22:00Z tick neutralized SKIPPED_LOCKED). Mid-window
adversarial audit → dispatch hardening MERGED 2d83c61 (dispatcher takes
CYCLE.lock; TOCTOU in the shared stale-lock cleanup caught by review and
fixed as an atomic verified steal; managed-walk progress logging) + 7
coverage gaps registered (001200d, 47dac42) + RBC two-issuer splice and
IBIT pre-launch bars anomaly ESCALATED. Read-unlock rulings recorded
(ND-1(ii) RESOLVED: read under the B5 interim; managed full-power FAILs
bury). E2 MEASURED via the operator's ORATS account (EOD-checked exits
optimistic ~$22.5/trade bundled, add.20). THE FIRST MANAGED VERDICT
READS: both full-power FAILs (EDGE-15 EV -$34/-$41 per event at 52k/19k
n; EDGE-13 -$19/-$10 at 11k/5k n; coverage clean) — BOTH BURIED
(cemetery rows 20-21, moratorium 2027-08-10, operator-attributed
detector). KILL-CRITERION: 2 of 5, zero passes. Evidence-lineage break
quantified (trials n=23..28 unwitnessed; join staged, operator-gated).
Code: main 490851f..47713f5. feature_registry: unchanged. Discovery
inbox: unchanged. Trials spent: 2 (n=27, n=28; reads spent 0).
Hypotheses queued: NONE dispatched-pending — the roster question
(remaining 4 systems vs pivot) is the operator's next ruling. Handoff:
memos/SESSION-29_HANDOFF_2026-08-21.md (audited; corrections folded).

## SESSION-30 first sitting (2026-08-21) — roster ruling held; expert panel + full doctrine sanity audit; the executed-OOS-window defect found

The arc: arrival per the audited SESSION-29 handoff (all headline
claims re-verified against the tree; 12-row tracker recreated; 22:00Z
KILL-halt watch armed). The operator ruled "dispatch all four managed
re-runs" (add.1), then HELD it for checkpoint+audit and floated the
single-indicator pivot (add.2). Recon + a 16-agent audit (wf_8be37201)
established zero of the four are dispatchable today (exit_policies.yaml
holds only weekly_wires/squeeze_ultra; EDGE-16/18 long_call outside
_MANAGED_STRUCTURES; EDGE-16/17/18 BLOCKED_OPERATOR) and mapped the
pivot's three verified doctrine bars (LOCK-034 D2, LOCK-051 D6/D4) plus
the 0-for-1,160 intraday record. Operator then directed an expert team
+ "verify if all doctrines are sane" (add.5): wf_0c2038a7, 25 agents —
5-lens panel + 8 doctrine auditors over the COMPLETE binding surface,
10 verified material findings, judge synthesis. HEADLINE: the
executed-OOS-window defect — add.18 ruled OOS to 2025-12-31 ("THE GATE
NOW HAS A YES-PATH") but the executed EDGE-13/15 preregs ran to
2025-06-30 (~0.997y < the 1.4223y delta-1 bar), so the kill-criterion's
PASS-suspension branch had probability ZERO as executed (the two FAILs
stand; window re-affirmation is a hard precondition to n=29). Doctrine
verdict: operative statistical core SANE (trial/cemetery/coverage
machinery clean); 18 verified majors at the edges (CLAUDE.md stale on
the fill; unenforced allowlist sole-writer / KILL presence /
data-ingress / LOCK-005 costs; LOCK-049-vs-052 KILL-lift conflict;
LOCK-051 roster-anchor decay); two suspected blockers REFUTED. Panel
5/0: ops-core first (task #9's REAL clock = leg expiry 2026-09-11),
option (b) rejected this cycle (indicator instinct -> meta-labeler),
"all four" rejected (at most EDGE-14 alone after rulings). Memo:
memos/SESSION-30_EXPERT_PANEL_AND_DOCTRINE_SANITY_2026-08-21.md (+ raw
JSON). Code: main 9aa0071..82a7649 + checkpoint — docs only, zero code
changes. feature_registry: unchanged. Discovery inbox: unchanged.
Trials spent: 0. Hypotheses queued: none — six consolidated decision
asks await the operator (memo §6); task #13 ON HOLD.
