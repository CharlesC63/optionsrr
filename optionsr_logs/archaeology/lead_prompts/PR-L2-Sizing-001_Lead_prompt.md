# PR-L2-Sizing-001 — Lead PR prompt (Claude Code session)

**Branch:** `pr-l2-sizing-001`
**Authority:** LOCK-029 amendment-1 §A3 (file = `agents/broker/sizing.py`), §A11 step 3; LOCK-040 D2 row 1 (deterministic forever); LOCK-028 (OrderSpec contract)
**Wave:** α (parallel with L1 + L5 — no upstream dependency)
**Sub-LOCK:** none required (deterministic node, no authority ambiguity)

---

## Worktree setup (do this FIRST)

You are running in a worktree session. Before any reads/edits, set up:

```bash
cd ~/Documents/Projects/optionsrr
git fetch origin main
git worktree add ../optionsrr-l2 -b pr-l2-sizing-001 origin/main
cd ../optionsrr-l2
```

If the worktree already exists, just `cd ../optionsrr-l2` and `git status` to confirm you're on `pr-l2-sizing-001`. All file operations from this point happen inside `../optionsrr-l2`. Push the branch to `origin` and open the PR from there.

---

## Mission

Land **L2 Sizing**: the deterministic node that takes an unsized `OrderSpec` produced by L1, applies the strategy's sizing rule against an account-state snapshot, and returns a sized `OrderSpec` (same shape, `OrderLeg.quantity` filled in). Pure Python, on-disk inputs only, no Claude / no network.

L2 is the **second node** of the ladder. Its output is the input to L3 Risk.

---

## Hard constraints (read first)

1. **No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`** anywhere
2. **Do not write the 8-letter word starting with "promo"** — use "advancement gate" or "LOCK-N gate"
3. **Do not touch `optionsr_logs/decisions/**` or `lock_manifest.txt`** — operator-only
4. **Deterministic only** (LOCK-040 D2 row 1): no LLM call, no `claude_*`, no network. Pure Python + stdlib + `pydantic` + numpy (already pinned)
5. **`OrderSpec.limit_price` sign convention** (LOCK-028): negative = debit, positive = credit. Sizing rules MUST preserve this. Multiplying a debit-priced spread by N still costs N × |limit_price|; the limit_price field itself does not change with sizing
6. **`OrderLeg.quantity` is the only mutable field this PR touches** — leg actions, leg symbols, order_type, time_in_force, limit_price are all frozen
7. **Tests hermetic** — `tmp_path` only, no real filesystem outside it
8. **No live-order path opened**

---

## File deliverables

```
src/optionsr/agents/broker/
├── sizing.py                   ← NEW: SizingNode + canonical sizing rules
└── sizing_rules.py             ← NEW: pure functions for each sizing rule

src/optionsr/agents/broker/account_state.py   ← NEW: read-only snapshot reader (NOT writer — L5 owns writes)

config/runtime/
└── sizing_defaults.yaml        ← NEW: per-rule default parameters (operator-tunable)

tests/agents/broker/
├── test_sizing.py              ← NEW: per-rule unit tests + integration
└── test_sizing_rules.py        ← NEW: pure-function tests for each rule

src/optionsr/agents/broker/__init__.py   ← EDIT: export SizingNode, SizingResult
PROGRESS.md                              ← APPEND
optionsr_logs/decisions/**               ← DO NOT TOUCH
```

`account_state.py` is a **read-only** view over L5's `state.db` for now. It must accept an injected `db_path` and use `sqlite3` in read-only URI mode (`file:...?mode=ro&immutable=1`). If `state.db` doesn't exist yet (L5 lands in parallel), the reader falls back to a fixture snapshot from `config/runtime/account_state_fixture.yaml` so L2 is self-contained until L5 merges. Tests cover both paths.

---

## Sizing rules to ship in v1

Three canonical rules (per `HypothesisSpec.params.sizing_rule`):

### 1. `fixed_contracts`
Trivial: `quantity = params["contracts"]` for each leg. Used for sanity strategies and as the default. Rejects `params["contracts"] <= 0`.

### 2. `fixed_notional`
Targets a dollar exposure. For equities: `quantity = floor(target_notional / spot_price)`. For multi-leg options: `package_count = floor(target_notional / abs(limit_price) / 100)`; each leg's `quantity = package_count * leg.ratio` where `leg.ratio` is read from the unsized order (default 1 per leg). Floor at 1 if `floor` yields 0 but `target_notional > 0` (avoid silent dropping; emit an activity-log warning).

### 3. `kelly_capped`
`fraction = min(kelly_fraction, params["kelly_cap"])` against current equity. Then `target_notional = fraction * equity`, then the `fixed_notional` math. `kelly_fraction` is read from the strategy's pre-registered edge stats at `agents/strategies/<id>/edge_stats.json` (`{"mean": ..., "var": ...}`); if file missing → `SizingError("edge_stats.json required for kelly_capped sizing")`. Hard cap defaults to 0.25 (one-quarter Kelly) per Lopez de Prado's conservative practice; operator-tunable via `sizing_defaults.yaml`.

Out of scope for v1 (named so reviewers don't ask): vol-targeting, drawdown-throttled sizing, gamma-budgeting. Each is its own future PR/sub-LOCK.

---

## Contract / signatures

```python
# sizing.py

class SizingResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    as_of: datetime
    sized_order: OrderSpec
    rule: Literal["fixed_contracts", "fixed_notional", "kelly_capped"]
    inputs: dict[str, Any]    # rule-specific echo for audit (no credential data)
    warnings: list[str] = Field(default_factory=list)

class SizingNode:
    def __init__(
        self,
        *,
        account_state_reader: AccountStateReader,
        rules_path: Path = Path("config/runtime/sizing_defaults.yaml"),
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None: ...

    def size(self, unsized: OrderSpec, *, strategy_id: str, rule: str, params: dict[str, Any]) -> SizingResult: ...
```

```python
# account_state.py

class AccountSnapshot(BaseModel):
    model_config = ConfigDict(frozen=True)
    equity: Decimal
    cash: Decimal
    positions: dict[str, Decimal]    # symbol -> quantity (signed, equities + options)
    as_of: datetime

class AccountStateReader(Protocol):
    def snapshot(self) -> AccountSnapshot: ...

class SqliteAccountStateReader:
    """Read-only sqlite reader. Falls back to YAML fixture if db missing."""
    def __init__(self, db_path: Path, *, fixture_path: Path | None = None) -> None: ...
    def snapshot(self) -> AccountSnapshot: ...
```

---

## Acceptance tests

### Per-rule correctness
- `fixed_contracts`: all legs receive `params["contracts"]`; original leg ratios preserved when present
- `fixed_notional` equity, `target_notional=10000`, `spot=150` → `quantity=66` (floor); zero-floor case emits warning and quantity=1
- `fixed_notional` 2-leg call vertical, `target_notional=10000`, `limit_price=-2.00` (debit $2) → `package_count = floor(10000 / 2 / 100) = 50`; both legs `quantity=50`
- `kelly_capped`: missing `edge_stats.json` → `SizingError`; with mean=0.01, var=0.02, cap=0.25, equity=$100k → `target_notional = min(0.5, 0.25) * 100000 = 25000` then `fixed_notional` math
- Unknown rule → `SizingError("unknown sizing rule")` (never silently default)

### Contract preservation
- `sized_order.limit_price == unsized.limit_price` (always — sign and magnitude unchanged)
- `sized_order.legs[i].action == unsized.legs[i].action`
- `sized_order.legs[i].occ_symbol == unsized.legs[i].occ_symbol`
- `sized_order.legs[i].quantity > 0` for all legs (gt=0 already enforced by `OrderLeg`)
- Frozen-model invariants intact (mutation attempts raise)

### account_state.py
- Reads from `state.db` when present (test creates a minimal schema-versioned db inline)
- Falls back to `account_state_fixture.yaml` when db missing → snapshot loads; logs `broker.sizing.fixture_fallback` activity event
- Read-only mode prevents writes (test attempting INSERT raises `sqlite3.OperationalError`)

### Determinism
- Same `(unsized, strategy_id, rule, params, account_snapshot)` → byte-identical `SizingResult`
- No `random`, no `time.time()` outside injected `clock`
- mypy clean, zero new errors

### Hermetic posture
- Zero network; sqlite uses `tmp_path` databases

### Activity logging
- Every `size()` emits one `broker.sizing.applied` event with `{strategy_id, rule, package_count, leg_count}` (no credentials, no notional dollar amount in case of regulated logging concerns — keep counts only)

### Hook compliance
- All three hooks pass; `ruff`, `mypy`, `pytest` green

---

## Implementation notes

- **No reconciliation writes from L2** — L5 owns `state.db` writes (§A6). L2 is a pure reader.
- **`fixture_path` fallback** is temporary scaffolding so L2 is testable before L5 lands. After L5 merges, fixture path becomes a test-only convenience; production builds always have `state.db`. Don't remove the path now — the umbrella explicitly says L1 and L5 are parallel-eligible (§A11 step 3 + step 4 sequencing is conservative).
- **Per-leg ratios** read from the unsized `OrderSpec`: today `OrderLeg` has no `ratio` field. Treat `ratio = 1` per leg for v1 and emit a follow-up note in PROGRESS.md flagging that ratio-based sizing for asymmetric spreads needs a contract extension (`OrderLeg.ratio: int = 1` would be a LOCK-028 contract bump — out of scope here).
- **Decimal vs float**: equity/cash/limit_price are `Decimal`; ratios and counts are `int`; `kelly_fraction` calculations may use `float` internally but the resulting `target_notional` is `Decimal` for the final divide.

---

## Commit shape

```
L2: Sizing node + canonical sizing rules

Sibling to L1 intent under agents/broker/. Takes an unsized OrderSpec and
produces a sized OrderSpec via one of three rules: fixed_contracts,
fixed_notional, kelly_capped (Lopez de Prado conservative 1/4 Kelly default
cap). limit_price sign convention preserved (LOCK-028).

Authority: LOCK-029 amendment-1 §A3/§A11 step 3; LOCK-040 D2 row 1.

- src/optionsr/agents/broker/sizing.py (new)
- src/optionsr/agents/broker/sizing_rules.py (new)
- src/optionsr/agents/broker/account_state.py (new, read-only)
- config/runtime/sizing_defaults.yaml (new)
- config/runtime/account_state_fixture.yaml (new, fallback for pre-L5 testing)
- tests/agents/broker/test_sizing.py, test_sizing_rules.py (new, hermetic)
- src/optionsr/agents/broker/__init__.py (exports)
- PROGRESS.md
```

---

## Definition of done

- [ ] Branch `pr-l2-sizing-001` pushed; PR opened against `main`
- [ ] All acceptance tests green
- [ ] `pytest`, `ruff`, `mypy` clean on touched files
- [ ] PROGRESS.md appended
- [ ] No banned phrases, no banned word

After merge → **L3 Risk** consumes the sized `OrderSpec`. L3 is the next serial step.