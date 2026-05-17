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
