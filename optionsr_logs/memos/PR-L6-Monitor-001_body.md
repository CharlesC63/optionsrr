# PR-L6-Monitor-001 — L6 HARD-tier Monitor: drift/mismatch → §A7 exit queue (D19)

**Branch:** `pr/l6-monitor-001` (worktree `~/Documents/Projects/optionsrr-worktrees/l6-monitor`, cut from `main@82d7b1b`)
**Authority:** LOCK-029 amd-1 §A2 (deterministic forever) / §A3 (component table) / §A7 (exit queue) / §A8 (quote source) / §A10 (no sub-LOCK for the routine component); D19 (`MASTER_PLAN_v2.md:2060`, ledger row `:2468`). Built per the ACKed `BUILDOUT_PLAN_2026-07-08.md` §2.2 with operator decision 3 (2026-07-08) applied: **exit_queue writes only; L6 reads kill/halt state if configured, refuses to arm on either, and never creates, clears, or owns a global KILL file** — KILL-write semantics deferred to an operator-drafted LOCK-044+ (§A10 new-single-writer-artifact trigger; `MASTER_PLAN_v2.md:1266`).
**No commits made** — operator commits at terminal (D55).

## Files (all new; disjoint from pr/l3-risk-001)

| Path | What |
|---|---|
| `src/optionsr/agents/broker/monitor.py` | `HardMonitor` + hand-rolled deterministic `CusumDetector` / `PageHinkleyDetector` / `SprtDetector` + `DriftDetector`/`PositionsReader` protocols + `MonitorError` |
| `tests/agents/broker/test_monitor_hard.py` | 47 hermetic tests (detectors, arming, drift path, recon path, over-close guard, §A7 filename discipline, SOFT-tier isolation) |
| `tests/agents/broker/test_exit_queue_drain.py` | 2 integration tests: HardMonitor-written files drained by the **real** `IntentNode` |

The existing SOFT-tier monitor (`src/optionsr/agents/monitor.py`, LOCK-006 §3
regime-agreement emitter) is untouched and not imported — pinned by test.
`__init__.py` deliberately NOT touched; exports ship in
`optionsr_logs/memos/PR-WaveBeta-init-exports.patch` (apply after BOTH merges).

## Contract

- **§A7 exit path (verified against the real L1 parser, `intent.py:119-133`):**
  filename `<UTC %Y%m%dT%H%M%S%f>_<strategy>_<uuid>.json` — the timestamp prefix is
  load-bearing (filename sort IS L1's drain order); payload = ONE `OrderSpec` via
  `model_dump_json()`; atomic write = temp name ending `.tmp` (never `.json`, so L1's
  glob can never see a partial) then `os.rename`. L6 never writes into `processed/`
  and never creates `.error.txt` siblings (those are L1's outputs). The exit flows
  L1 → L2 → L3 → L4 like any other order: **no direct L6→L4 submission, no L3
  bypass** — pinned end-to-end by the drain integration test.
- **Exit construction (rules, not thresholds):** closing action per position sign
  (`SELL_TO_CLOSE` long / `BUY_TO_CLOSE` short), quantity = |position| (fractional ⇒
  `MonitorError`, LOCK-028 legs are integer-only), marketable limit at the observed
  touch — sell→bid as a **credit (positive)**, buy→`-ask` as a **debit (negative)**
  (LOCK-028 sign convention; contract v1.0.0 is LIMIT/DAY-only so market exits are
  impossible without a contract PR under a new LOCK, `contracts.py:375-377`).
- **Drift path:** one injected `detector_factory` per `(strategy_id, symbol)` stream;
  a trip against a live position writes exactly one exit; the detector resets only
  AFTER the exit is durably on disk (a failed write retains the accumulated signal);
  a trip against a flat position logs and writes nothing.
- **Over-close guard (review fix):** L5 positions are account-level, so an exit
  always flattens the whole per-symbol book — a per-symbol pending-exit mark
  suppresses duplicate exits (drift AND recon paths) until the position reads flat,
  preventing two streams on one symbol from 2×-closing and flipping the book.
  Scope: per-instance; §A7's single-L6-writer design guards cross-process.
- **Reconciliation path:** `check_reconciliation(broker_positions, quotes=...)` diffs
  the venue book against `ReconciliationReader.positions()` (L5 ships no break
  surface yet — deferred per `reconciliation.py:24-26`); any delta flattens the
  **venue** book via §A7 exits (runbook: `MASTER_PLAN_v2.md:2186`), labelled
  `recon-mismatch` (L5 positions carry no strategy column). All-or-nothing
  VALIDATION (review fix): every exit is fully prepared — quote present and sane,
  quantity integral, label grammar-safe — before ANY file is written; a write-phase
  I/O error still raises loudly listing what landed (those files are valid exits).
- **§A7 filename discipline (review fixes):** strategy labels validated against
  `[A-Za-z0-9._-]+` (underscores legal — repo ids carry them; parsing anchors on
  first/last `_`); a duplicate final filename REFUSES rather than clobbering the
  pending exit; the tmp file is created exclusively (`"x"`).
- **Refuse-to-arm (SafetyControls precedent):** ships disarmed, never self-arms;
  `arm()` refuses while kill/halt present or the ledger is unreadable
  (`query_lake.py:101` posture); a flag appearing mid-session disarms on the next
  entry. The flags are only ever `Path.exists()`-read.
- **Determinism (§A2):** stdlib + pydantic only; injected `clock` and `id_factory`
  (uuid appears only in filenames, never in a decision); **no default detector
  parameters anywhere** — CUSUM `threshold/drift`, PH `threshold/delta`, SPRT
  `mu0/mu1/sigma/alpha/beta` are all required kwargs (LOCK-040 §D6.1: numerics are
  operator-only; the manual names only the detector family, no values). Runtime
  wiring will need an operator-populated parameter source — proposed name
  `config/runtime/monitor_hard.yaml`, NOT created in this PR.

## Detector provenance

`river` 0.21.2 is already a locked dependency but exposes only PageHinkley (no CUSUM
class, no SPRT), so all three are hand-rolled (~40 lines each, standard formulations:
two-sided CUSUM per Page 1954; two-sided PH over a running mean; Wald SPRT for a
Gaussian mean shift with `log((1-β)/α)` / `log(β/(1-α))` boundaries) — uniform,
byte-auditable, zero new dependencies.

## Tests (operator-required set, all present + green)

drift-detected → HARD exit written to queue (long + short variants, §A7-name regex,
payload round-trip); kill-file present → refuse-to-arm (and mid-session disarm; flag
file never cleared — asserted); reconciliation-mismatch → HARD exit (venue book
flattened, flat-venue logged-only, missing-quote aborts with no partial writes);
L1-drain integration (real `IntentNode.emit()`: exits first, filename order, moved to
`processed/`, second cycle idempotent). Plus detector unit tests
(trip/no-trip/parameter-validation ×7), atomicity (no `.tmp` residue, emission-order
sort), per-stream independence, determinism (identical inputs ⇒ identical filename +
bytes), fractional-position and broken-touch refusals, SOFT-tier isolation.

## Verification (2026-07-08/09, worktree, main venv interpreter per HANDOFF L37)

- Focused broker tests: 313 (L3) / 296 (L6) passed
- import-linter: 7 contracts kept, 0 broken (via PYTHONPATH=src)
- Repo-wide pytest and ruff are pre-existing-red on base at 82d7b1b (50 failed /
  3498 passed; 240 ruff findings) — this PR adds zero new failures/findings by
  set-diff against local main
- Full pytest requires 16 pre-existing uncollectable files
  (strategy_005_vrp_ic_index import errors) to be --ignore'd; those are tracked
  as separate cleanup

The 3 new files contribute zero findings to the repo-wide ruff set
(byte-identical to the main baseline by diff).

## Adversarial review

Multi-agent find→verify pass (23 agents): 8 L6-side findings CONFIRMED — one HIGH
(recon partial-write invariant violation, found independently by two dimensions) —
**all fixed** except the optional-flag default, which stands by operator decision
2026-07-08 §3 ("if configured"; the armed event now records the flag-configuration
state in the durable ledger). Full table + dispositions:
`optionsr_logs/memos/WaveBeta_review_2026-07-08.md`.

## Operator follow-ups (not in this PR)

- Draft LOCK-044+ for trading-side KILL-write semantics (then a follow-up PR gives
  L6 its KILL-write arm under that authority).
- Supply detector parameters + kill/halt paths at runtime-wiring time
  (`config/runtime/monitor_hard.yaml` proposed).
- After both Wave-β merges: `git apply optionsr_logs/memos/PR-WaveBeta-init-exports.patch`.
