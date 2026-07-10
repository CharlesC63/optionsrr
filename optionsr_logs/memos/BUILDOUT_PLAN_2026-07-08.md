# §PLAN — Buildout Plan (MP v2 → Phase C exit)

**Date:** 2026-07-08
**Author:** Claude Code (Fable 5), Phase 2 of the buildout prompt (v3)
**Basis:** `BUILDOUT_SURVEY_2026-07-08.md` (ACKed) + 9-agent implementation recon
(workflow `wf_aa2ff149-124`, 177 tool uses, 0 errors). Every anchor below is
`grep -Hn`-verified this session; corrected anchors from Survey §1.7 are applied.
**Commit rule:** nothing here is committed by the agent. All artifacts land on-disk
for operator review; operator commits at terminal
(`git -c commit.gpgSign=false commit …`). D55 seam intact.

---

## Corrections applied to the prompt (carried from §SURVEY + recon)

1. **Test path:** `tests/broker/**` does not exist and matches no convention
   (four-probed). All existing ladder tests live in `tests/agents/broker/`
   (test_intent.py, test_sizing.py, test_reconciliation_*.py, adapters). All new
   tests go there.
2. **KILL-file citation:** "LOCK-006 §3" is a repo-wide mis-citation — LOCK-006 is
   the regime-agreement gate (`LOCK-006.md:1`; zero kill/halt tokens). The
   operator-only-clearing rule lives ONLY in MP v2 prose (`MASTER_PLAN_v2.md:682-685,
   875`). The rule binds regardless; the plan cites MP v2 and flags the citation
   repair for the §5 doc lane.
3. **No trading-side KILL path exists anywhere** (four-probed; am-1 has zero KILL
   tokens). The only kill-file implementation is research-loop-side
   (`src/optionsr/agents/research/controls.py:66,72-73`; path
   `optionsr_logs/research/KILL` per `scripts/research/run_loop_cycle.py:53`,
   `docs/architecture/autonomous_loop.md:195`). The trading kill/halt paths are
   therefore **operator-supplied config values**, not doctrine constants.
4. **§A11 has no "Wave β"/"Phase C blocker" language.** Wave β is defined at
   `LOCK-043_intrinio_substrate_and_regime_service.md:342` (PR-L3 + PR-L6, paused
   2026-06-23, resumption tied to retired-Intrinio preconditions — operator's
   buildout prompt is the effective unpause). L3∥L6 parallelism rests on the
   dependency facts: L3 needs L2 (built, `535539e`); L6 needs L4+L5 (built,
   PR #167 / `06d2be7`); neither needs the other (§A11 order at am-1:208-224 is
   "not … a strict build order").
5. **Import chain already enforced.** pyproject Contract 1 "Three-groups isolation"
   (`pyproject.toml:179-190`) + CI (`.github/workflows/import_linter.yml:36-37`)
   enforce the full LOCK-007 chain (`LOCK-007.md:12-25`, Status ACTIVE). The §1
   `forbidden_imports.yaml` work is a declarative-artifact + anti-drift question,
   not an enforcement gap.
6. **gates.py path:** the four-metric constants live at
   `src/optionsr/lib/afml/gates.py:78-81` (`SHIP_AUC_MIN = 0.55`,
   `SHIP_PATH_IC_MIN = 0.04`, `SHIP_DSR_MIN = 0.95`, `SHIP_SHARPE_MIN = 1.0`);
   repo-root `lib/afml/gates.py` does not exist — CLAUDE.md's path is shorthand.
7. **Smoke script path:** `scripts/research/smoke_one_cycle.py` (not
   `scripts/smoke_one_cycle.py`). Out of scope for Phase 3 either way (§3.5 of the
   prompt forbids running it).
8. **Allowlist wiring is promote.py-only:** `config/runtime/strategy_allowlist.yaml`
   single writer is `scripts/promote.py` (§A5, am-1:127-130; the file's own header,
   `strategy_allowlist.yaml:3`). §4 step 2 must go through promote.py, never a hand
   edit.

---

## §0 Preflight (operator-only; enumerated, not executed)

0.1 **Reconcile `main` ahead-by-5.** Local `main` = `82d7b1b`, 5 doc/hygiene/registry
    commits ahead of `origin/main` (list in Survey §1.1). Decide: push as-is
    (recommended — all five are the Δ20/hygiene/hermes sequence already
    ledger-recorded in MP v2 §14.1 D49–D56) or review first. Canonical HEAD for all
    Phase 3 worktrees = `82d7b1bc1670cbaace5b5fe32f2c13b1da46b591`.

0.2 **Disposition PR #166** (`pr/bars-lake-write-perf`, OPEN, `mergeStateStatus:
    DIRTY`). Options: (a) rebase onto current main and re-run CI (it was 12/14
    green when opened, pytest/guild_hook pending); (b) defer untouched (it is not
    on the Phase C critical path — bars-lake write perf is research substrate);
    (c) close. Recommendation: **(b) defer**, revisit after Wave β lands.

0.3 **Refresh `docs/HANDOFF_STATE.md`** against the chosen HEAD. Known staleness to
    fix while there: the "tech-debt #45" mislabel at `:41` (row is TECH DEBT #3 at
    `:45`); the M17 checkpoint path (now
    `optionsr_logs/audits/OptionsRR_Checkpoint_2026-07-07_M17_pre_drift_audit.md`);
    a Wave β unpause note superseding `LOCK-043:342`'s Intrinio-conditioned pause.

---

## §1 Governance blockers (land before Wave β merges)

### 1.1 `.github/CODEOWNERS` (draft: agent; commit + settings: operator)

Draft content (owner = repo owner `CharlesC63`, confirmed via `gh repo view`):

```
# D40 (MASTER_PLAN_v2.md:2489): operator-only-write doctrine paths.
/LOCK-*.md                    @CharlesC63
/optionsr_logs/decisions/     @CharlesC63
/docs/master_plan/            @CharlesC63
# CODEOWNERS protects itself.
/.github/CODEOWNERS           @CharlesC63
```

Operator terminal work (NOT agent work — no branch-protection API calls from the
agent): in the GitHub ruleset for `main`, (a) require code-owner review on PRs
touching these paths, and (b) add a **push ruleset with file-path restrictions**
on `optionsr_logs/decisions/**`, `LOCK-*.md`, `docs/master_plan/**` with the bypass
list narrowed to the operator only. (b) is what actually closes the M17 "bypass
rights still enabled" debt — CODEOWNERS alone only gates PRs, not direct pushes.
Single-maintainer caveat: GitHub will not let a PR author self-approve; keep the
operator in the bypass list so operator terminal commits to doctrine paths still
flow. Verification: after enabling, attempt (as a test identity or via a scratch
branch PR) a change under `optionsr_logs/decisions/**` and confirm it cannot merge
without code-owner review and cannot be pushed directly.

This is HANDOFF TECH DEBT #1 (`docs/HANDOFF_STATE.md:43`, URGENT PENDING — "before
any more LOCK-* work AND before iCloud repo move").

### 1.2 `forbidden_imports.yaml` (draft: agent; commit: operator)

Canonical name per `docs/HANDOFF_STATE.md:45` and the M17 checkpoint
(`optionsr_logs/audits/…M17_pre_drift_audit.md:112`): **`forbidden_imports.yaml`**,
gating PR-L3-Risk-001 (TECH DEBT #3, LOCK-007).

Reality check (recon): the chain `agents → sleeves → signals → indicators →
validation → data → lib` is **already enforced end-to-end** by pyproject Contract 1
(`pyproject.toml:179-190`, "layers" semantics = all reverse imports incl.
transitive fail) and runs in CI on every push/PR
(`.github/workflows/import_linter.yml:25-37`). `optionsr.validation` exists as an
empty package (0-byte `__init__.py`), so its edges are vacuously enforced until
code lands.

**Recommended disposition (default unless operator overrides at ACK):** create
`forbidden_imports.yaml` at repo root as the *declarative doctrine artifact* —
schema_version, the 7-layer chain verbatim, provenance comments citing LOCK-007 +
Contract 1 — plus a parity test `tests/test_forbidden_imports_parity.py` asserting
the YAML's layer list is byte-identical to pyproject Contract 1's `layers`. This
closes TECH DEBT #3 literally, adds anti-drift teeth, and changes zero enforcement
semantics. Alternative (operator may prefer): declare the debt satisfied by
Contract 1 and strike the HANDOFF row — that is a doc-only operator edit.

Known adjacent gap (NOT Wave β scope; goes to §5 doc/CI lane): Contract 2's
sleeve-independence roster (`pyproject.toml:194-210`) still lists the 12 retired v1
sleeves and omits H0/H1/H2/H3 — book-sleeve mutual independence is currently
unenforced.

### 1.3 Repo move out of `~/Documents/` — DEFERRED

TECH DEBT #2 (`docs/HANDOFF_STATE.md:44`): after 1.1 lands. Operator manual work
(iCloud sync root per L32/L33; update `.cursorrules`, HANDOFF_STATE, launchd
plists, project paths). Noting the recurring iCloud rename-churn hazard for any
file-move work until then.

---

## §2 Wave β — PR-L3-Risk-001 ∥ PR-L6-Monitor-001

Parallel-eligible per the dependency argument in Corrections #4. Each PR is one
Lead worktree off the §0.1 canonical HEAD; operator commits.

### 2.1 PR-L3-Risk-001

**Doctrine:** D17 (`MASTER_PLAN_v2.md:2059` — "It must approve-or-reject; never
rewrite"; D-ledger row `:2466`), checks list (`:214`, `:612-614`), dispatch row
(`:2325`), authority = LOCK-029 am-1 §A2 "deterministic forever" (am-1:59-64) +
§A3 component table; L5 read access per am-1:137-138 ("Readers: … L3 (risk
limits)") and `reconciliation_reader.py:4-5`. No sub-LOCK needed (§A10,
am-1:190-206: routine deterministic component, no authority ambiguity).

**Files:**

| Path | Action |
|---|---|
| `src/optionsr/agents/broker/risk.py` | create — `RiskNode`, `RiskResult`, `RiskError`, `RiskRejected` |
| `src/optionsr/agents/broker/risk_rules.py` | create — pure check functions, no I/O/clock (mirrors `sizing_rules.py`) |
| `config/runtime/risk_limits.yaml` | create — scaffolding, ALL thresholds null (operator supplies) |
| `tests/agents/broker/test_risk.py` | create |
| `tests/agents/broker/test_risk_rules.py` | create |
| `src/optionsr/agents/broker/__init__.py` | **adjacent touch, needs this plan's ACK**: add exports to `__all__` + docstring ladder-list line (pattern: `__init__.py:54,57-83`) |

`errors.py` is NOT touched: `RiskError` subclasses `BrokerError` but lives in
`risk.py`, per the L1 precedent (`IntentError` defined at `intent.py:70-71`, not in
errors.py).

**Interface (recon-grounded):**

- Input: the sized `OrderSpec` (L2's output is L3's input, `sizing.py:7`);
  signature mirrors L2 — `RiskNode.review(sized: OrderSpec, *, strategy_id: str)
  -> RiskResult`. `strategy_id` threads as a keyword arg exactly as into
  `SizingNode.size` (`sizing.py:117-124`); tier is NOT carried on the order
  (`intent_strategy_loader.py:23-25`) and v1 checks are tier-agnostic, so tier is
  not threaded.
- Constructor (keyword-only injected deps, L2 pattern `sizing.py:101-114`):
  `limits_path: Path` (the risk_limits.yaml), `reconciliation_reader`
  (`ReconciliationReader`, `immutable=False` per `reconciliation_reader.py:11-12`),
  `account_id: str`, `clock: Callable[[], datetime]`, `activity_root: Path | None`.
- **Approve** → `RiskResult` (frozen pydantic, mirroring `SizingResult`
  `sizing.py:81-95`): `as_of`, `approved_order: OrderSpec` (**byte-identical** to
  the input — D17 never-rewrite, verified by test), `checks: dict[str, str]`
  (check → "pass"/"skipped-disabled"), `inputs: dict[str, Any]`, `warnings:
  list[str]`.
- **Reject** → raise `RiskRejected(RiskError)` carrying structured fields
  (`check`, `reason`, `observed: str`, `limit: str`). **Cannot-evaluate**
  (malformed yaml, unreadable db, unknown schema_version, null-configured check
  that is enabled) → raise `RiskError`. Both paths are fail-closed; exception-based
  rejection follows the codebase's only precedent (`errors.py:38-45` —
  "every deterministic rejection path … is an error, not a fallback").
- Activity logging: counts-only `log_activity("broker.risk.reviewed"/"rejected")`
  with `_ACTOR="risk_node"`, per `sizing.py:64-66,287-303` (no notional dollars in
  the durable ledger).
- Determinism: pure Python + stdlib + pydantic + yaml; on-disk inputs only;
  injected clock; no LLM, no network, no randomness (LOCK-040 D2 row 1 via
  am-1 §A2). Does not import or touch `lib/afml/gates.py`.

**Checks (MP_v2:214 + :612-614), v1 data-honest design.** L5's v1 schema has no
Greeks/notional/marks and no sleeve-attributed positions (`reconciliation_schema.py:140-164`;
only `orders.strategy_id` attributes anything to a strategy). Therefore:

| Check | v1 computation | Data source |
|---|---|---|
| position limits | per-symbol resulting quantity vs `max_position_quantity` | `ReconciliationReader.positions()` + order legs |
| sleeve cap | working orders per strategy vs `max_open_orders_per_strategy`; package count vs `max_package_quantity` | `.open_orders(account, strategy_id)` + order |
| Greeks budget | **declared, no v1 data source** — enabled → `RiskError` (fail closed); shipped `enabled: false` with comment | (none in L5 v1) |
| portfolio VaR | same treatment as Greeks budget | (none in L5 v1) |
| kill-file state | path from yaml; file exists → `RiskRejected` | operator-supplied path |
| halt state | path from yaml; file exists → `RiskRejected` | operator-supplied path |
| regulatory limits | v1 = `max_order_notional` (computable: Σ|limit_price|·qty·multiplier from the order itself) + `max_working_orders_account` | order + `.open_orders(account)` |

Greeks/VaR enablement requires a future data source (options marks — Phase D
territory); shipping them fail-closed-if-enabled keeps the check registry honest
without inventing data. The first Phase C strategy is equity-only, where both are
moot.

**`config/runtime/risk_limits.yaml` scaffolding shape** (no numeric values —
LOCK-040 §D6.1; nulls throughout; operator fills before the first cert trip):

```yaml
schema_version: 1
kill_file: null      # operator-supplied path; null = unconfigured -> RiskError (fail closed)
halt_file: null      # operator-supplied path; MP v2:214 lists halt state as a distinct check;
                     # no halt artifact exists anywhere today (four-probed) - operator defines
checks:
  position_limits:   {enabled: true,  max_position_quantity: null}
  sleeve_cap:        {enabled: true,  max_open_orders_per_strategy: null, max_package_quantity: null}
  greeks_budget:     {enabled: false} # no L5 v1 data source; enabling without one -> RiskError
  portfolio_var:     {enabled: false} # same
  regulatory_limits: {enabled: true,  max_order_notional: null, max_working_orders_account: null}
```

Enabled-with-null-threshold → `RiskError` (fail closed): the ladder cannot pass an
order until the operator supplies numbers. That is the intended posture.

**Tests (`tests/agents/broker/`, hermetic per house style — docstring citing
LOCK-029 am-1, `tmp_path` only, injected frozen clock, fixture yaml + inline
sqlite from `CREATE_STATEMENTS`; threshold numbers in test fixtures are synthetic
test data, not operational values):**

1. approve path: fully-configured limits, passing order → `RiskResult`, checks all
   "pass", `approved_order == sized_order` (byte-identity via `model_dump_json`).
2. one reject per check: position limit breach; sleeve-cap breach (working orders);
   package-quantity breach; kill file present; halt file present; notional breach;
   account working-order breach.
3. fail-closed family: null threshold on enabled check → `RiskError`; malformed
   yaml → `RiskError`; missing db + no balances row → `RiskError` (wraps L5
   `KeyError` per `account_state.py:110-115` pattern); unknown `schema_version` →
   `RiskError`; `greeks_budget.enabled: true` → `RiskError`.
4. invariants: never-rewrite (no field of any leg differs on approve); determinism
   (identical inputs → identical `RiskResult`); counts-only activity log.

### 2.2 PR-L6-Monitor-001

**Doctrine:** D19 (`MASTER_PLAN_v2.md:2060`; D-ledger row `:2468`), dispatch row
(`:2326`), §A7 exit queue (am-1:148-158), §A8 quote source (am-1:160-172), §A2
deterministic-forever, L6-as-L5-reader (am-1:137-138). SOFT/HARD division:
existing `src/optionsr/agents/monitor.py` is the LOCK-006 §3 regime-agreement
SOFT emitter and is **not modified**; SOFT-tier drift/regime/IC alerts route to
the operator outside the ladder (D19).

**Files:**

| Path | Action |
|---|---|
| `src/optionsr/agents/broker/monitor.py` | create — `HardMonitor` + in-module deterministic detectors (CUSUM, Page-Hinkley, SPRT) |
| `tests/agents/broker/test_monitor_hard.py` | create |
| `tests/agents/broker/test_exit_queue_drain.py` | create — integration: HardMonitor-written files drained by the real `IntentNode` |
| `src/optionsr/agents/broker/__init__.py` | adjacent touch (exports), needs this plan's ACK |

**Detectors.** `river` 0.21.2 is already a locked dependency (`pyproject.toml:21`)
but exposes only PageHinkley — no CUSUM class, no SPRT. Decision: **hand-roll all
three** as small pure-Python classes inside `monitor.py` (~40 lines each; numpy
available if needed, `pyproject.toml:43-45`). Rationale: uniform byte-auditable
implementations on the deterministic ladder beats a mixed river/hand-rolled split;
no new dependency. All detector parameters (thresholds, drift magnitudes, SPRT
error rates) are **constructor-injected with no defaults** — the agent sets no
numeric ladder values (LOCK-040 §D6.1); the manual specifies none
(`OptionsRR_CLAUDE_MANUAL.md:453` names only the detector family; the "§390" cite
in the SOFT monitor's docstring is stale). Tests use synthetic parameters. Runtime
wiring will need an operator-populated parameter source — named as a follow-up in
the PR body (candidate `config/runtime/monitor_hard.yaml`), NOT created here.

**HardMonitor contract:**

- Constructor (keyword-only): `exit_queue_dir: Path`, `reconciliation_reader`,
  `account_id: str`, detector params (per stream), `kill_file: Path | None`,
  `clock`, `id_factory: Callable[[], str]` (default `uuid4` — injected so tests
  are deterministic; the uuid appears only in filenames per §A7's literal
  `<timestamp>_<strategy>_<uuid>.json`), `activity_root`.
- **Refuse-to-arm** (mirrors `SafetyControls` precedent, `controls.py:65,106-116`):
  ships disarmed; `arm()` refuses with a logged reason when the kill file exists,
  when `state.db` is unreadable, or when any upstream input error propagates
  (`query_lake.py:101` inscribes the refuse-to-arm-on-error posture). Code never
  clears the kill file (MP_v2:682-685, :875).
- Inputs: quote/fill updates are **pushed by the caller** (`on_quote(...)`,
  `on_fill(...)` hooks taking the LOCK-028 Quote shape) — §A8 binds the *source*
  (broker adapter stream, never the research lake); adapter wiring is runtime-loop
  work, so the monitor is stream-agnostic and hermetic. Ledger side via
  `ReconciliationReader` (positions/snapshot/open_orders).
- **HARD exits** (the only ladder-facing output): on detector trip or
  reconciliation mismatch, write one exit `OrderSpec` per affected position to
  `exit_queue/` per §A7, exactly matching what L1 already parses
  (`intent.py:119-133`): filename `<UTC-timestamp>_<strategy>_<uuid>.json`
  (filename sort = drain order, so timestamp prefix is load-bearing); content =
  single `OrderSpec` via `model_dump_json()`; **atomic write = temp name NOT
  ending in `.json`** (`<name>.json.tmp` → `os.rename`), per `intent.py:124-125`.
  Exit construction rule (a rule, not a threshold): closing action per position
  sign (`SELL_TO_CLOSE`/`BUY_TO_CLOSE`), quantity = |position|, limit_price at the
  last observed touch (sell → bid, buy → ask; LOCK-028 sign convention preserved).
  Constraint inherited from contract v1.0.0: LIMIT/DAY only — market exits are
  impossible without a contract PR under a new LOCK (`contracts.py:375-377`).
- **Reconciliation mismatch**: L5 ships no break/drift surface (four-probed;
  deferred per `reconciliation.py:24-26`). v1: `check_reconciliation(broker_positions:
  dict[str, Decimal])` diffs caller-supplied adapter positions against
  `ReconciliationReader.positions()`; any symbol delta → HARD exit(s) + logged
  event (runbook anchor `MASTER_PLAN_v2.md:2186`).
- **KILL-file WRITE is deferred out of this PR.** MP v2 assigns kill-file writes to
  L6 (`:217`, :682-683) but `MASTER_PLAN_v2.md:1266` marks "Halt firing +
  KILL-file write semantics" sub-LOCK-worthy, and §A10 (am-1:198-199) requires a
  sub-LOCK for a **new single-writer artifact** — the trading KILL file is exactly
  that, and unlike state.db/exit_queue it is NOT named in the umbrella (zero KILL
  tokens). v1 therefore: HARD exits only; L6 *reads* the kill file (refuse-to-arm);
  the KILL-write lands after the operator drafts LOCK-044+ (operator-only, D40).
  ← **operator decision at ACK** if you prefer KILL-writes in v1 anyway.
- LLM: none anywhere in the module (§A2). Any future LLM annotation happens
  outside the ladder and cannot modify drift signals or trigger halts.

**Tests:**

1. drift path: synthetic stream trips each detector (CUSUM, PH, SPRT
   independently) → exit file appears in `tmp_path` queue with §A7-conformant
   name, parses via `OrderSpec.model_validate_json`, correct closing action/qty,
   touch-priced.
2. kill-file present → `arm()` refuses with reason; no exit ever written while
   disarmed; monitor never deletes/truncates the kill file.
3. reconciliation mismatch (ledger vs supplied broker positions) → HARD exit for
   the affected symbol only.
4. atomicity: no `*.json` visible mid-write (temp suffix), rename lands the final
   name; filenames sort in emission order.
5. **L1-drain integration** (`test_exit_queue_drain.py`): HardMonitor writes 2
   exits → real `IntentNode.emit()` (constructor per `intent.py:92-105`, empty
   allowlist fixture) drains them first into `processed/`, batch `all_orders`
   ordering per `intent.py:83-86`.
6. SOFT monitor untouched: no import of `optionsr.agents.monitor`; that file's
   tests still pass unmodified.

---

## §3 PR-REPORTING-A1 (after §2 merges; Phase-C-blocking per §A11 step 6)

**Doctrine:** §A9 (am-1:174-188) — report family A1/A2/B1/B2, "All four are
deterministic Python writing markdown. No LLM in the report generation path";
authority row am-1:53; A1 contents spec `MASTER_PLAN_v2.md:562-579`; operator
seam `:312-315` ("Operator squash-merge is the final commit point — … authorizes
paper (after A1)"); §A5 (am-1:127-130) — the A1 squash-merge is what promotes
research → `paper:` via promote.py under the LOCK-036 fail-closed counter.

**Scope:** A1 ONLY (§A11 step 6: "A1 first — gates the first paper promotion").
A2/B1/B2 are stubbed as named functions raising `NotImplementedError` with their
§A9 trigger/inputs/outputs in docstrings — the four-template shape is visible, one
is real.

**Files:** `src/optionsr/agents/broker/reporting.py`,
`tests/agents/broker/test_reporting.py`, `__init__.py` adjacent touch (ACK).

**Contract:**

- `render_a1(strategy_id, *, gate_verdict_path, prereg_path, board_report_paths,
  campaign_log_path, out_root) -> Path` writing
  `optionsr_logs/reports/promotion/<strategy>/A1.md` (am-1:180; `MASTER_PLAN_v2.md:567`).
  `promotion/` does not exist yet and is created on demand;
  `optionsr_logs/reports/` is already in the persistence mirror list
  (`lib/persist.py:90`). Filename convention must not collide with the separate
  edge-report renderer (`agents/research/reports.py:4` writes
  `optionsr_logs/reports/<edge_id>_<date>.md`).
- **Trigger enforcement:** implements the LOCK's condition — "Gate ADVANCE + Board
  unanimous PASS" (am-1:180) — as a fail-closed precondition (refuses to render
  otherwise). Noting the discrepancy with MP v2's softer `:564-565` wording; the
  ratified LOCK governs. ← flagged in the PR body.
- Contents per `MASTER_PLAN_v2.md:569-577`: strategy identity/sleeve/book/universe;
  pre-registered test plan; all four gate metrics per window with Wilson bounds
  (READ from the gate-verdict JSON — reporting never recomputes and never imports
  `lib/afml/gates.py`); Disjoint-OOS Council vote; three Board reviews verbatim;
  per-trade summary stats; known-debt flags. "Every number … reproducible from the
  campaign log without re-running an LLM" (`:568-569`).
- Deterministic: on-disk inputs only, injected clock for the report timestamp, no
  LLM, no network.

**Tests:** fixture gate-verdict/prereg/board files → A1.md rendered at the right
path with all seven content sections present; trigger unmet (gate not ADVANCE, or
any Board vote ≠ PASS) → refuses (fail closed); deterministic output for identical
inputs; missing input file → error, no partial file left behind (temp+rename).

---

## §4 First equity strategy + Phase C exit (sequenced, do not reorder)

1. **Charter/gate one equity-only strategy** through the Quant Army / LOCK-034
   advancement path. Four-metric gate per LOCK-027, constants ONLY at
   `src/optionsr/lib/afml/gates.py:78-81`. Cemetery check before proposing
   (CLAUDE.md carry-forward).
2. **Wire into the L1 allowlist via `scripts/promote.py`** (sole writer — §A5,
   am-1:127-130; never hand-edit `strategy_allowlist.yaml`). Mechanically: the
   operator squash-merge of the A1 report is the promotion event.
3. **Trip end-to-end in tastytrade cert sandbox.** Equity tickers already pass
   through the broker layer (`symbology.py:151-153` equity-vs-option predicate;
   `alpaca_adapter.py:137,151` routes both) — no OrderSpec widening needed; the
   `occ_symbol` field name carrying a bare equity ticker is a doc nit for the §5
   lane. Cert hard-assert stands (`errors.py:28-34`).
4. **Phase C exit clock** per `MASTER_PLAN_v2.md:2251` (§12.3 table, defined at
   `:2242`): "One equity-only strategy completes 30 consecutive trading days of
   cert-sandbox operation with L5 reconciliation drift = 0 AND L6 HARD-tier
   behaving as charter specifies." Clock-start restated at `:2080`.

Not before Wave β: `MASTER_PLAN_v2.md:2092` ("Writing a new strategy ahead of
Wave β … charter work without the ladder is debt").

---

## §5 Parallel lanes (plan-only; NOT Phase C critical path)

| Lane | Anchor | Status |
|---|---|---|
| Phase 4.5 ORATS integrity panel (chains/Greeks/IV-surface/strike-coverage/expiry) | `optionsr_logs/audits/phase3.5/OptionsRR_DataAudit_Phase3.5_Report.md:151`; M17 checkpoint `:135` | clock-blocked on ORATS sync; NOTE "Phase 4.5" never appears in MP v2 — it lives in the audit docs |
| LOCK-047 Data Validation Doctrine | forward-refs only (Phase3.5 report `:117-139`, M17 `:136`, `data_dictionary.md:6`); four-probed absent | to-be-created AFTER Phase 4.5; LOCK drafting = operator (D40) |
| LOCK-045 §5.2 transcode-contract rewrite (37↔39) | §5.2 at `LOCK-045_research_lake_substrate_and_facade.md:158`, 39-field clause `:166`; D52 ratified `MASTER_PLAN_v2.md:2501` | DRF-007 not landed; §5.2 still 39-only; operator LOCK edit |
| PR-ORATS-INGEST-002 | blocked per `optionsr_logs/archaeology/checkpoints/OptionsRR_Checkpoint_2026-06-30_post_M12.md:85` (awaits DRF-005 + DRF-007) | prep after §5.2 rewrite |
| PR-GEN-LOOP-SYMMETRY | Lead prompt exists: `optionsr_logs/handoffs/PR-GEN-LOOP-SYMMETRY_Lead_prompt.md:1`; reconcile-hint bug `:37-41` (`generated_manifest.py:238`); `HYPOTHESIS_GENERATIVE` off-by-default (`config/generated_hypothesis.yaml:10-12`, `hypothesis.py:121`) | ready to dispatch; must not touch gates.py / lib/afml |
| Δ22.C family-mandate enforcement | mandate chartered `LOCK-040_amendment_001_research_governance.md:30`; work item `CURSOR_NEW_CHAT_BOOTSTRAP_2026-07-07_v2.md:60`; `config/research_families.yaml` + `family_check.py` four-probed absent | dispatch-gated "after Phase 3.5b panel closes"; enforce at memo intake, NOT gate.py |
| Δ22.B LOCK-032 supersession + claude_models.yaml comment | `LOCK-032.md:1,5,118`; task row `CURSOR_NEW_CHAT_BOOTSTRAP_2026-07-07_v2.md:58` | **operator hand only** ("D40 — you do not draft") |
| Mac-mini unattended host | `MASTER_PLAN_v2.md:1811` (cache daemon), `:2487` (D38) | deferred, after/alongside Phase C exit |
| Massive access-key rotation watch | deferral inscribed `LOCK-045_amendment_003_bucket_successor.md:63-64` (handoff cite "62-63" is off by one); K41 `MASTER_PLAN_v2.md:2554` | standing watch item |
| PR-DOC-002 / Δ21 doc-drift sweep | HANDOFF TECH DEBT #4 (`HANDOFF_STATE.md:46`) | enriched list below |

**PR-DOC-002 enriched work-list** (from this buildout's verification; all doc-only):
MP v2 §2/§8.3/§9.3 ladder tables truth-up (`:210-217, :1857-1867, :1946-1956` —
cite `:2058` as truth); D10 row `:2459` + §6.3 prose `:1312-1314` ratification
flips; arch-2b banner + `intent.py`-in-L4 node label
(`optionsrr_arch_2b_live.dot:3,20,23` + `.svg`, provenance
`…ArchitectureAudit.md:58`); LOCK-006 §3 kill-file mis-citations
(`MASTER_PLAN_v2.md:685, 875, 1024, 1266` — and decide whether to inscribe the
KILL rule in a LOCK, since it currently lives only in MP prose); "LOCK-038 D2 row
11" citations (LOCK-038 FOLDED, no surviving row text); Contract 2 sleeve roster
H0–H3 gap (`pyproject.toml:194-210`); `errors.py:51` `SqliteAccountStateReader`
name drift; SOFT monitor "manual §390" stale cite (`monitor.py:13`); §8.3
allowlist regex blind to `boto3.Session(...).client("s3")` (Survey §1.5); mark
`optionsr_logs/OptionsRR_MasterPlan_current.md` superseded/operational-only;
HANDOFF_STATE refresh (§0.3); LOCK-029 identity trichotomy (Survey §1.6.1 —
operator disposition).

---

## §6 Explicitly NOT next

- No new strategy before Wave β (`MASTER_PLAN_v2.md:2092`).
- No LOCK-029.L3/L6 sub-LOCKs for the routine deterministic components —
  §A10 (am-1:203-206) gives full constitutional cover. The ONE §A10-triggered
  exception: the trading KILL file as a new single-writer artifact (L6 write
  semantics), deferred to an operator-drafted LOCK-044+ (see §2.2).
- No Phase D / options strategy before Phase C exit + options-data readiness
  (`MASTER_PLAN_v2.md:2093-2094` — dormant ORATS/universe YAMLs untouched; no
  Massive options purchase).
- No live capital, no multi-strategy concurrency, no portfolio-level risk rung,
  no paper→live cutover (MP v3 / future-LOCK territory).
- Agent-side: no commits/pushes/merges, no branch-protection mutations, no
  KILL/halt clearing, no registry/claude_models edits, no boto3 S3 clients in any
  new module, no numeric ladder values anywhere (nulls + injected params only).

---

## Phase 3 execution mechanics (for the ACKed build)

- Worktrees off canonical HEAD, one per PR: branches `wave-beta/l3-risk`,
  `wave-beta/l6-monitor`, `wave-beta/a1-reporting`; dirs under
  `~/Documents/Projects/optionsrr-worktrees/` (LOCK-041 worktree mechanics —
  shared `.git`, per LOCK-041:63-78; the guild pre-commit hook is
  per-Lead-worktree + `ACTIVE_GUILD`-keyed and does not bind this flow because the
  operator commits from an operator session, `guild-check.sh:4-7`).
- Test invocation (HANDOFF L37, `HANDOFF_STATE.md:82`):
  `~/.local/bin/uv run --no-sync python -m pytest tests/agents/broker/ -q`,
  plus `~/.local/bin/uv run --no-sync lint-imports --config pyproject.toml`.
- Order: §1 drafts (CODEOWNERS + forbidden_imports.yaml + parity test) → 3.2 L3 ∥
  3.3 L6 → STOP for operator merge of both → 3.4 A1 → STOP. PR body drafts to
  `optionsr_logs/memos/PR-L3-Risk-001_body.md`, `PR-L6-Monitor-001_body.md`,
  `PR-REPORTING-A1_body.md`.
- Every worktree left clean (no staging, no commits); diffs enumerated in each PR
  body for the operator's commit ceremony.

## Open decisions for the operator (answer with the ACK, or defaults apply)

1. **forbidden_imports.yaml**: create declarative mirror + parity test
   (**default**) vs mark TECH DEBT #3 satisfied by Contract 1 (doc-only).
2. **`__init__.py` adjacent touches** (export wiring for risk/monitor/reporting,
   3 one-line-ish edits + docstring lines): authorized by ACK (**default**) vs
   skip exports (modules stay import-by-path).
3. **L6 KILL-file write**: defer to operator LOCK-044+ sub-LOCK, v1 = HARD exits
   only (**default**, per §A10 + MP_v2:1266) vs include writes in v1 with
   operator-dictated semantics.
4. **PR #166**: defer (**default**) / rebase / close.

**STOP.** Awaiting operator ACK (`proceed` / `Proceed` / `PROCEED`) before Phase 3
(§BUILD).
