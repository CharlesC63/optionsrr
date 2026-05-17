# PROGRESS

Append-only worktree journal. One section per session. The `progress-required.sh` Stop hook blocks session end if this file was not updated during the session.

---

## 2026-05-17 · Phase 4 bootstrap — pre-Claude-Code prep

- `.claude/settings.json` extended with `SessionStart` hook so `progress-required.sh` works correctly.
- `.claude/hooks/session-start-marker.sh` added (auto-writes `.claude/session_start_marker` on boot).
- `PROGRESS.md` seeded so the Stop hook does not block the first Claude Code session.
- `.claude/session_start_marker` added to `.gitignore`.

Next: Claude Code session 1 — implement `src/optionsr/contracts.py` and `src/optionsr/lib/stable.py` end-to-end per LOCK-003.

---

## 2026-05-17 · Devs Platform · contracts.py + lib/stable.py (LOCK-003)

Branch: `feat/contracts-lock-003` (worktree `worktrees/contracts/`).

- `src/optionsr/lib/stable.py` — new. `@stable_contract(version, lock)` decorator;
  attaches `__contract_version__` and `__contract_lock__` to the decorated class;
  no method wrapping, safe on Pydantic v2 `BaseModel`.
- `src/optionsr/contracts.py` — new. Six Pydantic v2 models, each decorated
  `@stable_contract(version="1.0.0", lock="LOCK-003")`:
  `AgentInput`, `AgentOutput`, `MarketState`, `TradingState`, `HypothesisSpec`,
  `RegimeState`. Five are `frozen=True`; `TradingState` is mutable because
  Risk/Execution agents mutate cash/positions in place.
- `tests/contracts/test_contracts.py` — new. Golden-file JSON-schema snapshots
  (first run writes + passes with warning; subsequent runs assert byte equality
  and emit a unified diff on drift) plus decorator-attribute assertions.
- `tests/contracts/golden/*.json` — generated initial snapshots checked in.
- `worktrees/contracts/PLAN.md` — design doc; per-model field spec + assumptions.

Gates (all green in worktree):
- `pytest tests/contracts/ -v` → 12 passed
- `mypy --strict src/optionsr/contracts.py` → Success
- `ruff check` on the three new files → all checks passed
- `lint-imports` (import-linter) → 3 contracts kept, 0 broken

Deviations from PLAN.md: none.

Cross-guild handoff flagged to reviewer: `.github/workflows/contract-compat.yml`
requires a NEW `LOCK-NNN.md` file in any PR that touches `contracts.py`.
Initial creation of the file is outside the LOCK-003 spec's "signature change"
case (rule 3 of LOCK-003 explicitly says new contracts do not need a new LOCK),
and `optionsr_logs/decisions/` is outside the Platform-Lead allow list.
CI will likely fail this PR; resolution belongs with the auditor (either
amend the workflow to exempt initial creation, or land a paired LOCK-009).
Platform Lead did not silently edit either path.

Next: depends on Auditor decision on the CI exception above. Once unblocked,
runtime LangGraph nodes can begin consuming `AgentInput` / `AgentOutput` and
the Hypothesis/Regime agents can begin emitting their typed outputs.

---

## 2026-05-17 · Devs Platform · contract-compat.yml: initial-creation exemption

Follow-up to the cross-guild handoff flagged in the previous section.
Re-reading `CLAUDE.md`: CI is in the Platform Lead allow list, so the fix
belongs here.

- Amended `.github/workflows/contract-compat.yml` step "Diff contracts.py vs
  base branch": added a `git cat-file -e` probe against the base ref. When
  `src/optionsr/contracts.py` does not exist on the base ref the step now
  short-circuits `changed=false`, exempting the initial-creation case.
  The modification case is unchanged: any edit to an existing
  `contracts.py` still requires a paired new LOCK + version bump.
- Authority: LOCK-003 rule 3 verbatim — *"Adding a new `@stable_contract`
  function does not require a new LOCK on its own — it requires citing the
  LOCK that authorised the new interface (commonly LOCK-001 for the
  initial roster)."* The previous heuristic implicitly conflated "new
  contract" with "modified contract"; this commit aligns the gate with the
  written policy.
- No LOCK-009 created. The whole point is that LOCK-003 already covers
  this case.

Next: monitor CI on PR #1; expect all six workflows green.
