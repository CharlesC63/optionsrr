# PR-L5-Schema-001 — Lead PR prompt (Claude Code session)

**Branch:** `pr-l5-schema-001`
**Authority:** LOCK-029 amendment-1 §A3 (file = `agents/broker/reconciliation.py`, db = `agents/broker/state.db`), §A6 (sole-writer, WAL, schema_version), §A11 step 4; LOCK-040 D2 row 1 (deterministic forever)
**Wave:** α (parallel with L1 + L2 — no upstream dependency; pure schema + writer)
**Sub-LOCK:** none required (deterministic, schema lives in code + migrations; if schema ever changes shape, THAT change opens a sub-LOCK per §A6)

---

## Worktree setup (do this FIRST)

You are running in a worktree session. Before any reads/edits, set up:

```bash
cd ~/Documents/Projects/optionsrr
git fetch origin main
git worktree add ../optionsrr-l5 -b pr-l5-schema-001 origin/main
cd ../optionsrr-l5
```

If the worktree already exists, just `cd ../optionsrr-l5` and `git status` to confirm you're on `pr-l5-schema-001`. All file operations from this point happen inside `../optionsrr-l5`. Push the branch to `origin` and open the PR from there.

---

## Mission

Land **L5 Reconciliation schema + writer**: sqlite at `agents/broker/state.db` (WAL mode), with the `reconciliation.py` module as sole writer (§A6). The writer reconciles broker activity into a position/balance/order ledger; readers (L1, L3, L6, Reporting, promote.py) consume the schema via read-only sqlite URIs. This PR ships the **schema + writer surface + read-only reader contract**; it does NOT yet drive real reconciliation cycles against a live broker (that's a follow-up PR after L4 paper traffic exists).

After this PR L2's `SqliteAccountStateReader` switches from fixture-fallback to a real (empty) db; L6 + Reporting have a schema to design against.

---

## Hard constraints (read first)

1. **No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`** anywhere
2. **Do not write the 8-letter word starting with "promo"** — use "advancement gate" or "LOCK-N gate"
3. **Do not touch `optionsr_logs/decisions/**` or `lock_manifest.txt`** — operator-only
4. **Sole-writer enforcement** (§A6): `state.db` is opened in read-write mode **only** in `reconciliation.py`. Any other module attempting RW open is a CI failure — a source-scan test enforces this (mirrors the pattern from the L4 PR's `no-live-host` source scan). All other modules use `file:...?mode=ro&immutable=1`
5. **WAL mode mandatory** — `PRAGMA journal_mode=WAL;` runs at every writer open; the test asserts WAL is active. WAL is required for concurrent readers
6. **Schema versioned** — `schema_version` table; current value `1`. Migrations (when needed) are functions keyed by `(from_version, to_version)`; v1→v2 doesn't exist yet, but the migration framework does
7. **All writes idempotent** — every insert uses `INSERT OR IGNORE` or `INSERT ... ON CONFLICT DO UPDATE` keyed on natural keys (broker_order_id, account+symbol, etc.). Replay of the same broker event stream → identical db state
8. **No live broker calls** — this PR ships schema and write surface only. Reconciliation drivers come later
9. **Backups note**: the file path `agents/broker/state.db` is listed in §A6 as included in the Mac-mini rsync mirror (Phase C). This PR doesn't ship the rsync wiring — just the file at the right path so Phase C wiring is mechanical

---

## File deliverables

```
src/optionsr/agents/broker/
├── reconciliation.py              ← NEW: writer + schema + migrations
├── reconciliation_schema.py       ← NEW: pure schema DDL strings + table classes
└── reconciliation_reader.py       ← NEW: read-only API (used by L1, L3, L6, Reporting, promote.py)

src/optionsr/agents/broker/state.db   ← NEW (git-tracked empty file? NO — git-ignore the .db, ship only schema)

.gitignore                         ← EDIT: add `src/optionsr/agents/broker/state.db` + WAL/SHM siblings
                                     (state.db is local-only; reproduced by running migrations on a fresh checkout)

scripts/
└── init_state_db.py               ← NEW: idempotent CLI to create/migrate state.db at the canonical path

tests/agents/broker/
├── test_reconciliation_schema.py  ← NEW: schema invariants, idempotency, WAL pragma
├── test_reconciliation_writer.py  ← NEW: writer API, ON CONFLICT semantics, schema_version guards
└── test_reconciliation_reader.py  ← NEW: read-only reader, RW-open denial from other modules

src/optionsr/agents/broker/__init__.py   ← EDIT: export ReconciliationWriter, ReconciliationReader, init_state_db
PROGRESS.md                              ← APPEND
optionsr_logs/decisions/**               ← DO NOT TOUCH
```

---

## Schema v1

Six tables. Natural keys explicit on every row.

```sql
-- schema_version: scalar registry of the current schema version
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY,
    applied_at TEXT NOT NULL                -- ISO-8601 UTC
);

-- accounts: one row per account known to the ladder
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,            -- broker account number
    venue TEXT NOT NULL CHECK (venue IN ('alpaca_paper','tastytrade_cert')),
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);

-- balances: time-series of balance snapshots; one row per (account, as_of)
CREATE TABLE IF NOT EXISTS balances (
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    as_of TEXT NOT NULL,                    -- ISO-8601 UTC
    equity TEXT NOT NULL,                   -- Decimal as string (no float coercion)
    cash TEXT NOT NULL,
    buying_power TEXT NOT NULL,
    PRIMARY KEY (account_id, as_of)
);

-- positions: current open positions; one row per (account, symbol)
CREATE TABLE IF NOT EXISTS positions (
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    symbol TEXT NOT NULL,                   -- OCC-21 for options, ticker for equities
    quantity TEXT NOT NULL,                 -- Decimal as string; signed (negative = short)
    avg_cost TEXT NOT NULL,                 -- Decimal
    as_of TEXT NOT NULL,
    PRIMARY KEY (account_id, symbol)
);

-- orders: every broker order observed; one row per broker_order_id
CREATE TABLE IF NOT EXISTS orders (
    broker_order_id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(account_id),
    strategy_id TEXT NOT NULL,              -- which strategy owns this order (from L1 dispatch)
    status TEXT NOT NULL CHECK (status IN ('dry_run','received','live','filled','cancelled','rejected')),
    submitted_at TEXT NOT NULL,
    last_updated_at TEXT NOT NULL,
    spec_json TEXT NOT NULL,                -- the full OrderSpec JSON for audit
    message TEXT                            -- broker note / rejection reason (credentials redacted upstream)
);

-- fills: every fill on every order; one row per (broker_order_id, fill_seq)
CREATE TABLE IF NOT EXISTS fills (
    broker_order_id TEXT NOT NULL REFERENCES orders(broker_order_id),
    fill_seq INTEGER NOT NULL,              -- broker-assigned sequence within an order
    leg_index INTEGER NOT NULL,             -- which OrderLeg in spec_json
    occ_symbol TEXT NOT NULL,
    quantity TEXT NOT NULL,                 -- Decimal as string, signed by action direction
    price TEXT NOT NULL,
    filled_at TEXT NOT NULL,
    PRIMARY KEY (broker_order_id, fill_seq, leg_index)
);
```

**Indexes:** `CREATE INDEX idx_orders_strategy ON orders(strategy_id);`, `CREATE INDEX idx_orders_account_status ON orders(account_id, status);`, `CREATE INDEX idx_balances_account_as_of ON balances(account_id, as_of DESC);`. Bench-justified: L1 + L3 readers will hot-path these.

**No PII, no credentials, no API responses verbatim** — only the `OrderSpec` JSON (which is already credential-free by LOCK-028) and broker-side ids.

---

## Writer API

```python
# reconciliation.py

class ReconciliationWriter:
    """Sole writer of state.db (§A6). Opens RW once; readers go through ReconciliationReader."""

    def __init__(self, db_path: Path = _CANONICAL_PATH) -> None: ...

    def init_schema(self) -> None:
        """Idempotent: create tables, set schema_version=1, enable WAL."""

    def upsert_account(self, account_id: str, venue: Literal["alpaca_paper", "tastytrade_cert"]) -> None: ...

    def record_balance(self, snap: AccountSnapshot) -> None: ...   # AccountSnapshot from L2

    def upsert_position(self, account_id: str, symbol: str, quantity: Decimal, avg_cost: Decimal, as_of: datetime) -> None: ...

    def record_order(self, account_id: str, strategy_id: str, order_result: OrderResult, order_spec: OrderSpec) -> None: ...

    def record_fill(self, broker_order_id: str, fill_seq: int, leg_index: int, occ_symbol: str, quantity: Decimal, price: Decimal, filled_at: datetime) -> None: ...

    def close(self) -> None: ...
    def __enter__(self) -> "ReconciliationWriter": ...
    def __exit__(self, *exc: Any) -> None: ...
```

```python
# reconciliation_reader.py

class ReconciliationReader:
    """Read-only API. Opens db with mode=ro&immutable=1 - cannot write."""
    def __init__(self, db_path: Path = _CANONICAL_PATH) -> None: ...
    def snapshot(self, account_id: str) -> AccountSnapshot: ...
    def positions(self, account_id: str) -> dict[str, Decimal]: ...
    def open_orders(self, account_id: str, strategy_id: str | None = None) -> list[dict[str, Any]]: ...
    def paper_evidence(self, strategy_id: str, since: datetime) -> dict[str, Any]:
        """Bundle consumed by promote.py for A2 attestation."""
```

---

## Acceptance tests

### Schema invariants
- `init_schema()` is idempotent — calling twice does not error, schema_version row count stays 1
- After `init_schema()`, `PRAGMA journal_mode` returns `wal`
- All six tables present with the exact columns specified
- All `CHECK` constraints reject invalid values (e.g., venue='ibkr' fails)

### Writer correctness
- `record_order` then a second `record_order` with the same `broker_order_id` and updated status → row updated, not duplicated; `last_updated_at` advances
- `record_fill` with the same `(broker_order_id, fill_seq, leg_index)` → idempotent (no error, no duplicate)
- `upsert_position` updates `quantity` + `avg_cost` + `as_of` for an existing `(account_id, symbol)`
- All Decimal fields round-trip exactly (no float precision loss) — test with values like `Decimal("0.000001")` and `Decimal("123456789.987654")`
- Bad strategy_id type → schema accepts (TEXT), but the writer rejects empty string with `ValueError`
- Writes outside `with` context after `close()` → `sqlite3.ProgrammingError`

### Reader correctness
- Reader opened on the same db sees writer's writes after commit
- Reader attempting any `INSERT`/`UPDATE`/`DELETE` → `sqlite3.OperationalError` (read-only)
- `snapshot(account_id)` returns the latest `balances` row joined with current `positions` for that account
- `paper_evidence(strategy_id, since)` returns a dict containing `{order_count, fill_count, gross_pnl, first_order_at, last_order_at}` over the window

### Sole-writer enforcement (CI guard)
- Source-scan test: no module under `src/optionsr/` other than `reconciliation.py` opens `state.db` without `mode=ro` in its URI. Pattern: grep for `sqlite3.connect.*state\.db` and ensure every hit outside `reconciliation.py` includes `mode=ro` query string
- Source-scan test: no module imports `ReconciliationWriter` except `reconciliation.py` itself + `scripts/init_state_db.py` + tests under `tests/agents/broker/test_reconciliation_*.py`

### Migration framework
- A no-op `migrate(from_version=1, to_version=1)` returns without error
- A registered fake migration `(1, 2)` runs on a v1 db; `schema_version` advances; running it again is a no-op (idempotent)
- Missing migration → `ReconciliationError("no migration path from N to M")`

### init_state_db.py CLI
- `python scripts/init_state_db.py` on a clean directory creates the file at `src/optionsr/agents/broker/state.db`, schema v1, WAL on
- Running it twice is idempotent
- `--db-path /tmp/foo.db` honored
- Exit code 0 on success, 1 on any error

### Hook compliance
- All three hooks pass; ruff, mypy, pytest green

---

## Implementation notes

- **`_CANONICAL_PATH`** = `Path(__file__).resolve().parents[3] / "src/optionsr/agents/broker/state.db"` (mirrors the tastytrade `_REPO_ROOT` pattern in `config.py`). Tests override via constructor.
- **`.gitignore`** the .db files (`*.db`, `*.db-wal`, `*.db-shm` under that path) — the file is local-only and reproduced by `init_state_db.py` on fresh checkout
- **Decimal handling**: store as `TEXT` (sqlite has no native Decimal; `TEXT` round-trips exactly via `str(Decimal)` ↔ `Decimal(str_value)`). Helper module-level converters.
- **`mode=ro&immutable=1`**: `immutable=1` is the strong form — even if the underlying file changes, this handle sees a frozen snapshot. Use it for readers that don't need live updates (Reporting). For L1 / L3 that need fresh state per cycle, use `mode=ro` without `immutable=1` (still read-only, but reopens see new writes).
- **`paper_evidence`** is intentionally a thin SQL query — the gating logic lives in `promote.py` (LOCK-036). L5 only provides the data shape.
- **No reconciliation driver** in this PR. The function that polls a broker adapter, diffs vs db state, and calls writer methods comes after L4 generates real paper traffic.

---

## Commit shape

```
L5: state.db schema + sole-writer + read-only reader

sqlite WAL at agents/broker/state.db. Six tables (schema_version,
accounts, balances, positions, orders, fills). Idempotent migrations
framework. Source-scan CI guard enforces sole-writer (§A6). Decimal
fields stored as TEXT for exact round-trip.

Authority: LOCK-029 amendment-1 §A3/§A6/§A11 step 4; LOCK-040 D2 row 1.

- src/optionsr/agents/broker/reconciliation.py (new, writer)
- src/optionsr/agents/broker/reconciliation_schema.py (new, DDL)
- src/optionsr/agents/broker/reconciliation_reader.py (new, RO)
- scripts/init_state_db.py (new, CLI)
- .gitignore (state.db + WAL/SHM)
- tests/agents/broker/test_reconciliation_*.py (3 new files, hermetic)
- src/optionsr/agents/broker/__init__.py (exports)
- PROGRESS.md
```

---

## Definition of done

- [ ] Branch `pr-l5-schema-001` pushed; PR opened against `main`
- [ ] All acceptance tests green
- [ ] `pytest`, `ruff`, `mypy` clean on touched files; source-scan guards green
- [ ] PROGRESS.md appended
- [ ] No banned phrases, no banned word

After merge → L2's `SqliteAccountStateReader` swaps fixture-fallback for the real db (small follow-up). Reconciliation driver (the cycle that polls the broker and writes the db) is its own PR after L4 paper traffic exists. **L6 HARD-tier Monitor** unblocks once L4 + L5 are both on main.