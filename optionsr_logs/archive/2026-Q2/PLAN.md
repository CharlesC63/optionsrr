# PLAN — `contracts.py` + `lib/stable.py` (LOCK-003)

Devs Guild Platform Lead · 2026-05-17 · branch `feat/contracts-lock-003`

## Scope

Initial creation of the cross-group communication primitives mandated by
LOCK-003: the `@stable_contract` decorator and the six Pydantic v2 models
that travel between Quants → Runtime → Board.

Files touched (allow list only):
- `src/optionsr/lib/stable.py` — decorator (new file).
- `src/optionsr/contracts.py` — six BaseModels (new file).
- `tests/contracts/test_contracts.py` — golden-schema + decorator-attribute tests.
- `tests/contracts/golden/*.json` — generated on first run.
- `worktrees/contracts/PLAN.md` (this file).
- `PROGRESS.md` (append-only at repo root).

## `src/optionsr/lib/stable.py`

```python
def stable_contract(*, version: str, lock: str) -> Callable[[type[T]], type[T]]:
    def decorator(cls: type[T]) -> type[T]:
        cls.__contract_version__ = version  # type: ignore[attr-defined]
        cls.__contract_lock__ = lock        # type: ignore[attr-defined]
        return cls
    return decorator
```

- Keyword-only args, `version` (semver) and `lock` (e.g., `"LOCK-003"`).
- No runtime validation, no method wrapping — never interferes with
  `BaseModel.model_json_schema()` or model construction.
- Module docstring states that the decorator + `models/registry.yaml` +
  `optionsr_logs/decisions/LOCK-NN.md` are the only legal cross-group
  interfaces (per `docs/architecture/three_groups.md`).
- Strict-typing posture: full annotations so `mypy --strict` on any caller
  passes when the decorator is applied.

## `src/optionsr/contracts.py`

Six models, each decorated with `@stable_contract(version="1.0.0", lock="LOCK-003")`.
All use Pydantic v2 (`BaseModel`, `Field`, `ConfigDict`). Imports are restricted
to stdlib + `pydantic` + `decimal` to honour the LOCK-007 one-way import chain
(contracts are the lowest layer; they may not depend on `lib/`, `data/`,
`validation/`, etc.).

### 1. `AgentInput` (frozen)
Generic envelope into any LangGraph node.
- `node: str` — node name ("regime", "hypothesis", "risk", ...).
- `event_id: str` — orchestrator-issued idempotency key.
- `as_of: datetime` — wall-clock event time, UTC.
- `payload: dict[str, Any]` — node-specific input data.
- `trace_id: str | None` — distributed-trace correlation id.

### 2. `AgentOutput` (frozen)
Generic envelope out of any LangGraph node.
- `node: str`.
- `event_id: str` — echoes input.
- `as_of: datetime`.
- `status: Literal["ok", "skip", "error"]`.
- `payload: dict[str, Any]`.
- `error: str | None` — populated iff `status == "error"`.

### 3. `MarketState` (frozen)
Snapshot of market context for Risk/Execution agents.
- `as_of: datetime`.
- `session: Literal["pre", "rth", "post", "closed"]`.
- `spx_last: Decimal`.
- `vix_last: Decimal`.
- `realized_vol_5d: float`.
- `is_holiday: bool`.

### 4. `TradingState` (NOT frozen — Risk/Execution mutate it)
Durable per-account state.
- `as_of: datetime`.
- `account_id: str`.
- `cash: Decimal`.
- `nlv: Decimal` — net liquidating value.
- `positions: list[dict[str, Any]]` — open positions (kept generic at the
  contract layer; sleeve-specific position shape lives downstream).
- `working_orders: list[dict[str, Any]]` — unfilled IBKR orders.

### 5. `HypothesisSpec` (frozen)
Output of the Hypothesis Agent (Opus, no trading authority per LOCK-004).
A strategy spec, not an order.
- `hypothesis_id: str`.
- `sleeve_id: str` — must be one of the 12 strategy sleeves (validation
  deferred to the downstream Quants layer; contracts only carry the string).
- `as_of: datetime`.
- `rationale: str` — Opus's natural-language justification.
- `features: dict[str, float]` — proposed feature vector.
- `params: dict[str, Any]` — proposed sleeve parameter overrides.
- `confidence: float` — Field(ge=0.0, le=1.0).

### 6. `RegimeState` (frozen)
Output of the Regime Agent per LOCK-006 (HMM + LightGBM agreement).
- `as_of: datetime`.
- `regime_label: Literal["trend_up", "trend_down", "chop", "high_vol", "crisis"]`.
- `probabilities: dict[str, float]` — full distribution over labels.
- `hmm_likelihood: float` — log-likelihood from the HMM.
- `lgbm_auc: float` — held-out AUC of the LightGBM twin.
- `agreement: float` — Field(ge=0.0, le=1.0); HMM/LightGBM agreement metric
  (LOCK-006 gate).

### Field-spec assumptions (flagged explicitly)

The §6 manual is light on per-contract field lists. Where I had to choose,
the rule was: minimal honest fields drawn from §6.2 node roles and LOCK-006.
Any field addition is a future LOCK event by LOCK-003 rule 2.

Notable assumptions:
- `payload` on `AgentInput`/`AgentOutput` is `dict[str, Any]`. This keeps
  the envelope contract-stable while node-specific schemas evolve under
  separate contracts later (e.g., when a future LOCK splits per-node IO).
- `positions` / `working_orders` on `TradingState` are typed loosely for the
  same reason; an IBKR-specific position contract is out of scope here.
- `RegimeState` labels are the 5-state set canonical in M-A regime work.
  Manual is underspecified; flagged as assumption.

## Golden-file test strategy

`tests/contracts/test_contracts.py` parametrises over the 6 models.

For each model:
1. Compute `schema = model.model_json_schema()`.
2. Canonicalise: `text = json.dumps(schema, sort_keys=True, indent=2) + "\n"`.
3. Path: `tests/contracts/golden/<ModelName>.json`.
4. **First run detection**: file missing → write it, emit a warning via
   `warnings.warn("golden created: <path>")`, and pass.
5. **Drift detection**: file exists → read it, assert string equality.
   On mismatch raise `AssertionError` with a `difflib.unified_diff`.

A separate test asserts `cls.__contract_version__ == "1.0.0"` and
`cls.__contract_lock__ == "LOCK-003"` on every model.

## Risks

- **Pydantic v2 schema instability across patch versions.** `pyproject.toml`
  pins `pydantic>=2.7,<3.0`, so minor changes to `model_json_schema()` are
  possible. Mitigation: the golden file is checked in; any drift surfaces as
  a test failure that requires a deliberate new LOCK + version bump, exactly
  the LOCK-003 protocol.
- **CI `contract-compat.yml` heuristic.** The workflow requires a NEW LOCK
  file in any PR that touches `contracts.py`. This PR is the file's initial
  creation, but writing new LOCK files is outside the Platform-Lead allow
  list. Surfaced explicitly in the PR body as a cross-guild handoff for the
  Auditor — Platform Lead will not silently add LOCK files to pass CI.
- **`frozen=True` choice per model.** `TradingState` is intentionally mutable
  because Risk/Execution agents mutate cash/positions in place. The other five
  models are immutable snapshots.
