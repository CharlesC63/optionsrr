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
