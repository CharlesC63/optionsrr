# PR-L1-Intent-001 — Lead PR prompt (Claude Code session)

**Branch:** `pr-l1-intent-001`
**Authority:** LOCK-029 amendment-1 §A3 (file = `agents/broker/intent.py`), §A5 (strategy_allowlist gating), §A7 (exit-queue drain), §A11 step 3; LOCK-040 D2 row 1 (deterministic forever); LOCK-002 (firewall)
**Wave:** α (parallel with L2 + L5 — no upstream dependency)
**Sub-LOCK:** none required (deterministic node, no authority ambiguity)

---

## Worktree setup (do this FIRST)

You are running in a worktree session. Before any reads/edits, set up:

```bash
cd ~/Documents/Projects/optionsrr
git fetch origin main
git worktree add ../optionsrr-l1 -b pr-l1-intent-001 origin/main
cd ../optionsrr-l1
```

If the worktree already exists, just `cd ../optionsrr-l1` and `git status` to confirm you're on `pr-l1-intent-001`. All file operations from this point happen inside `../optionsrr-l1`. Push the branch to `origin` and open the PR from there.

---

## Mission

Land **L1 Intent**: the deterministic node that reads (a) drained HARD-tier exits from `agents/broker/exit_queue/` and (b) live-allowlisted strategy intents, and emits a stream of `OrderSpec` shapes ready for L2 sizing. Pure Python, on-disk inputs only, no Claude / no network. The "drain exits first, then read intents" ordering is load-bearing per §A7 — exits cannot be starved by new intents.

L1 is the **entry node** of the ladder. After this PR an `OrderSpec` can flow L1 → L2 (next PR) → L3 → L4 → broker.

---

## Hard constraints (read first)

1. **No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`** anywhere
2. **Do not write the 8-letter word starting with "promo"** — use "advancement gate" or "LOCK-N gate"
3. **Do not touch `optionsr_logs/decisions/**` or `lock_manifest.txt`** — operator-only
4. **Deterministic only** (LOCK-040 D2 row 1): no LLM call, no `claude_*`, no `openai`, no `anthropic` imports. Pure Python + stdlib + `pydantic`. `ruff` rule against new third-party deps in this module
5. **`scripts/promote.py` is the sole writer** of `config/runtime/strategy_allowlist.yaml` (§A5). L1 reads it, never writes
6. **Exit drain is atomic.** Each `.json` in `exit_queue/` is processed via rename to `exit_queue/processed/<filename>` — never deleted, never partially read. Use `os.rename` (atomic on same filesystem) on a successfully-parsed file
7. **No live-order path opened.** L1 just produces `OrderSpec` instances; nothing here makes broker calls
8. **`OrderSpec` is the canonical contract** (LOCK-028 / contracts.py). L1 does not redefine or extend it. Use `optionsr.contracts.OrderSpec`
9. **Tests hermetic** — `tmp_path` fixtures only; no real filesystem outside it; no network

---

## File deliverables

```
src/optionsr/agents/broker/
├── intent.py                       ← NEW: L1 node
└── intent_strategy_loader.py       ← NEW: pluggable strategy-spec loader (deterministic shim)

src/optionsr/agents/broker/exit_queue/   ← NEW dir (git-tracked .gitkeep + processed/.gitkeep)

config/runtime/
└── strategy_allowlist.yaml         ← NEW: starting state with empty paper: and live: lists, schema_version: 1

tests/agents/broker/
├── test_intent.py                  ← NEW: drain ordering + parse + emit
├── test_intent_allowlist.py        ← NEW: yaml parsing, tier dispatch, schema_version guard
└── conftest.py                     ← EDIT only if shared fixture warranted

src/optionsr/agents/broker/__init__.py   ← EDIT: export IntentNode, IntentBatch
PROGRESS.md                              ← APPEND a session section
optionsr_logs/decisions/**               ← DO NOT TOUCH
```

---

## Contract / signatures

```python
# intent.py

class IntentBatch(BaseModel):
    """One L1 emission: ordered list of OrderSpecs, exits first, then new intents."""
    model_config = ConfigDict(frozen=True)
    as_of: datetime
    exits: list[OrderSpec]           # drained from exit_queue/ THIS cycle
    new_intents: list[OrderSpec]     # from allowlisted strategies THIS cycle
    @property
    def all_orders(self) -> list[OrderSpec]:
        return [*self.exits, *self.new_intents]  # exits first, ALWAYS

class IntentNode:
    def __init__(
        self,
        *,
        exit_queue_dir: Path,
        allowlist_path: Path,
        strategy_loader: StrategyLoader,    # deterministic, file-based
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None: ...

    def emit(self) -> IntentBatch: ...
```

`StrategyLoader` is a `Protocol` with one method:
```python
class StrategyLoader(Protocol):
    def load_intents(self, strategy_id: str, as_of: datetime, tier: Literal["paper","live"]) -> list[OrderSpec]: ...
```

The default `FileStrategyLoader` reads from `agents/strategies/<strategy_id>/intents/<YYYY-MM-DD>.jsonl` (one `OrderSpec` per line). If the file is missing or empty, returns `[]` (a strategy with nothing to say this cycle is normal).

---

## Allowlist YAML shape (`config/runtime/strategy_allowlist.yaml`)

```yaml
# Single writer: scripts/promote.py (LOCK-002 firewall extension, §A5).
# L1 reads this; never writes.
schema_version: 1
paper: []
live: []
```

L1 must:
- Refuse to start if `schema_version` is missing or ≠ `1` (raise `IntentError`)
- Refuse to start if `paper:` or `live:` keys are missing (must be present, can be empty lists)
- Dedupe strategy ids (a malformed allowlist with duplicates fails loud, doesn't silently merge)
- Reject any strategy id appearing in both `paper:` and `live:` (raise `IntentError` — a strategy can be in exactly one tier)

---

## Acceptance tests

### Exit drain (load-bearing)
- Empty `exit_queue/` + empty allowlist → `IntentBatch(exits=[], new_intents=[])`
- 3 valid exit `.json` files + 2 strategies emitting 1 intent each → batch with `exits` length 3, `new_intents` length 2, **`all_orders` returns exits first in filename-sorted order, then intents in allowlist order**
- After successful emit, all 3 exit files are in `exit_queue/processed/`, none remain in `exit_queue/`
- A malformed exit file (bad JSON / fails `OrderSpec.model_validate`) is **NOT** moved to processed/; it remains in `exit_queue/` with a sibling `<filename>.error.txt` written next to it (root cause + traceback); the batch still emits whatever else parsed; an activity-log entry of event `broker.intent.exit_parse_error` is written
- `os.rename` is the only move operation (atomic). If `processed/` doesn't exist, L1 creates it; if rename fails on a parsed file, that file is left in place with an `.error.txt` sibling and processing continues
- `.tmp` / dotfiles / non-`.json` files in `exit_queue/` are ignored (not parsed, not moved, not errored)

### Allowlist parsing
- Missing file → `IntentError("strategy_allowlist.yaml not found at <path>")`
- `schema_version: 2` → `IntentError("schema_version mismatch")`
- `schema_version: 1`, missing `paper:` key → `IntentError`
- Same strategy id in both tiers → `IntentError("strategy <id> in both paper: and live:")`
- Duplicate strategy id within one tier → `IntentError("duplicate strategy id")`

### Tier propagation
- A strategy in `paper:` receives `tier="paper"` in its `load_intents` call
- A strategy in `live:` receives `tier="live"`
- Tier is **not** carried on the `OrderSpec` itself (the routing decision is L4's, downstream) — but L1 logs the tier in the activity log entry for each emitted intent

### Determinism
- Same inputs (frozen clock, same files) → byte-identical `IntentBatch` across runs
- No `random`, no `time.time()` outside the injected `clock`, no `os.urandom`
- mypy: zero new errors over baseline; `intent.py` and `intent_strategy_loader.py` clean

### Hermetic posture
- Zero filesystem writes outside `tmp_path` in tests
- No network in CI

### Activity logging
- Every emit writes one `broker.intent.emit` activity event with `{exit_count, intent_count, tier_counts}` (no credentials, no payload bodies)
- Each parse error writes `broker.intent.exit_parse_error` with filename + truncated reason

### Hook compliance
- `.claude/hooks/ship-rule-check.sh`, `.claude/hooks/progress-required.sh` pass
- `ruff check`, `mypy src/optionsr/agents/broker/intent.py src/optionsr/agents/broker/intent_strategy_loader.py`, `pytest -q tests/agents/broker/test_intent*.py` all green

---

## Implementation notes

- **Filename-sorted exit ordering** is the spec — `sorted(exit_queue_dir.glob("*.json"))`. Filename convention `<timestamp>_<strategy>_<uuid>.json` (per §A7) naturally sorts by timestamp.
- **`StrategyLoader` Protocol** mirrors the tastytrade `_BrokerGateway` pattern — inject a fake in tests, use `FileStrategyLoader` in production.
- **Atomic exit drain** — parse first into a list (`(filename, OrderSpec | None, error_msg | None)`), then rename successes after the full batch is materialized. Crash mid-batch leaves files on disk; next cycle reprocesses idempotently.
- **No reconciliation, no risk, no sizing here.** L1 just emits the `OrderSpec` shape. L2/L3 are next.
- **Allowlist locking:** L1 reads the file once per `emit()`; no lock needed (writer is operator-driven via `promote.py`, single-threaded squash-merge).

---

## Commit shape

```
L1: Intent node + strategy allowlist scaffolding

Sibling to L4 broker adapters under agents/broker/. Reads HARD-tier exits
from exit_queue/ first (drain-before-intents ordering per §A7), then
strategy intents from config/runtime/strategy_allowlist.yaml tiers. Emits
IntentBatch[OrderSpec] for downstream L2/L3/L4.

Authority: LOCK-029 amendment-1 §A3/§A5/§A7/§A11 step 3; LOCK-040 D2 row 1.

- src/optionsr/agents/broker/intent.py (new)
- src/optionsr/agents/broker/intent_strategy_loader.py (new)
- src/optionsr/agents/broker/exit_queue/.gitkeep + processed/.gitkeep
- config/runtime/strategy_allowlist.yaml (new, empty tiers, schema_version 1)
- tests/agents/broker/test_intent.py, test_intent_allowlist.py (new, hermetic)
- src/optionsr/agents/broker/__init__.py (exports)
- PROGRESS.md (session summary)
```

---

## Definition of done

- [ ] Branch `pr-l1-intent-001` pushed; PR opened against `main`
- [ ] All acceptance tests green
- [ ] `pytest`, `ruff`, `mypy` clean on touched files
- [ ] PROGRESS.md appended
- [ ] No banned phrases, no banned word

After merge → **L3 Risk** dispatches next (which consumes L1's output via L2). L2 + L5 likely already in flight in parallel.