# OptionsRR MASTER_LOG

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
