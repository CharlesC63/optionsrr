# PR-L3-Risk-001 — L3 Risk node: approve-or-reject, never rewrite (D17)

**Branch:** `pr/l3-risk-001` (worktree `~/Documents/Projects/optionsrr-worktrees/l3-risk`, cut from `main@82d7b1b`)
**Authority:** LOCK-029 amd-1 §A2 (deterministic forever) / §A3 (component table) / §A10 (no sub-LOCK — routine deterministic component); D17 (`MASTER_PLAN_v2.md:2059`, ledger row `:2466`); checks roster (`MASTER_PLAN_v2.md:214`, `:612-614`); L5 read access (am-1:137-138). Built per the ACKed `BUILDOUT_PLAN_2026-07-08.md` §2.1 with operator decisions 1–4 (2026-07-08) applied.
**No commits made** — operator commits at terminal (D55): `git -c commit.gpgSign=false commit …`

## Files (all new; disjoint from pr/l6-monitor-001)

| Path | What |
|---|---|
| `src/optionsr/agents/broker/risk.py` | `RiskNode.review(sized, *, strategy_id) -> RiskDecision`; `RiskError` / `RiskRejected` (defined in-module per the `IntentError` precedent — `errors.py` untouched); `LedgerReader` protocol |
| `src/optionsr/agents/broker/risk_rules.py` | pure check math (`resulting_positions`, `position_limit_breaches`, `order_package_count`, `order_notional_estimate`, `Breach`) — no I/O/clock, mirror of `sizing_rules.py` |
| `config/runtime/risk_limits.yaml` | NULL SCAFFOLD — every threshold/path null; operator supplies all values (LOCK-040 §D6.1) |
| `tests/agents/broker/test_risk.py` | 45 hermetic node tests |
| `tests/agents/broker/test_risk_rules.py` | 21 pure-math tests |

`__init__.py` is deliberately NOT touched (disjoint-write-set decision): the authorized
export wiring for both Wave-β PRs ships as
`optionsr_logs/memos/PR-WaveBeta-init-exports.patch` — `git apply` it after BOTH PRs
merge (verified to apply cleanly against current `main`).

## Contract

- **Input:** L2's sized `OrderSpec` (`sizing.py:7` — "Its output is the input to L3
  Risk"); `strategy_id` threaded as a keyword arg exactly like `SizingNode.size`.
- **Approve:** returns frozen `RiskDecision{as_of, approved_order, checks, inputs,
  warnings}` where `approved_order` **is the input object** — byte-identity pinned by
  test (D17 never-rewrite; no field, sign, or quantity touched).
- **Reject:** raises `RiskRejected(check, reason, observed, limit)`.
  **Cannot-evaluate:** raises `RiskError`. Both are `BrokerError` descendants;
  rejection-as-exception follows the `SizingError` precedent (`errors.py:38-45`).
- **Checks** (deterministic order: kill_file, halt_file, position_limits, sleeve_cap,
  greeks_budget, portfolio_var, regulatory_limits):
  - `kill_file` / `halt_file`: operator-supplied paths, READ-only — file present ⇒
    reject; null path ⇒ `RiskError`. Paths must be ABSOLUTE after `~`-expansion
    (relative ⇒ `RiskError`); presence is tri-state via `stat()` — only a clean
    `FileNotFoundError` reads as "absent", any other stat failure fails closed
    (an unreadable kill switch never reads as "off"). L3 never creates/clears
    them. (No trading-side KILL path is inscribed in any LOCK yet — survey §1.6;
    paths are operator config.)
  - `position_limits`: WORST-CASE per-symbol |exposure| vs cap — this order
    counted in full plus the directional bounds (`buy_sum`/`sell_sum`) of ALL
    account working orders parsed from their ledger `spec_json` (closes the
    sequential-approval fail-open), order-touched symbols only, with a
    no-worsening exemption so risk-reducing/exit orders on an already-over-cap
    position are never trapped (closes the exit deadlock). Defective working-order
    rows (missing/malformed `spec_json`) ⇒ `RiskError`.
  - `sleeve_cap`: working orders per `strategy_id` (the only sleeve-attributed data in
    the L5 v1 schema) + package-count cap.
  - `greeks_budget` / `portfolio_var`: **declared, disabled, no v1 data source** — the
    L5 schema has no Greeks/marks/aggregates; enabled ⇒ `RiskError` (fail closed).
  - `regulatory_limits`: order-notional estimate (|net price| × packages × 100-if-any-
    OCC-leg via `is_occ21`) + account-wide working-order cap.
- **Determinism:** stdlib + pydantic + yaml only; injected `clock`; on-disk inputs
  only; no LLM/network/randomness; `lib/afml/gates.py` neither imported nor duplicated;
  no boto3. Activity log counts-only (`broker.risk.approved` / `.rejected`).

## Null-semantics tests (operator-required, all present + green)

1. shipped scaffold rejects/refuses ANY order (`test_shipped_null_scaffold_refuses_any_order` — reads the real `config/runtime/risk_limits.yaml`);
2. operator-supplied valid config approves a valid order;
3. each missing required cap fails closed with `RiskError` (parametrized ×7: kill_file, halt_file, position cap, 2 sleeve caps, 2 regulatory caps) — asserted NOT a `RiskRejected`;
4. greeks_budget / portfolio_var fail closed if enabled without L5 inputs (×2).

Plus: one rejecting test per check; the exit-deadlock/no-worsening family
(risk-reducing long + short approved over-cap, the exact reviewed deadlock scenario,
increases still rejected); the working-order-fold family (buys fold, sells bound
shorts, directional-not-netted, spec_json defects fail closed); kill/halt path
resolution (`~` expands, relative refused, ENOTDIR fails closed); config-defect
family (missing file / non-mapping / schema mismatch / unknown check / missing block /
non-bool enabled / non-positive cap / ledger read failure); D17 byte-identity;
determinism; counts-only logging. An autouse fixture pins `OPTIONSRR_ACTIVITY_ROOT`
to `tmp_path` so no test writes into the real durable ledger.

## Verification (2026-07-08/09, worktree, main venv interpreter per HANDOFF L37)

- Focused broker tests: 313 (L3) / 296 (L6) passed
- import-linter: 7 contracts kept, 0 broken (via PYTHONPATH=src)
- Repo-wide pytest and ruff are pre-existing-red on base at 82d7b1b (50 failed /
  3498 passed; 240 ruff findings) — this PR adds zero new failures/findings by
  set-diff against local main
- Full pytest requires 16 pre-existing uncollectable files
  (strategy_005_vrp_ic_index import errors) to be --ignore'd; those are tracked
  as separate cleanup

One `# noqa: N818` on `RiskRejected` (a verdict, not a malfunction) — same naming
family as the pre-existing `LiveTradingNotEnabled`, which trips N818 on `main` too;
the 5 new files contribute zero findings to the repo-wide ruff set (byte-identical
to the main baseline by diff).

## Adversarial review

Multi-agent find→verify pass (23 agents): 8 L3-side findings CONFIRMED — two HIGH
(exit deadlock; working-order fail-open, both execution-verified) — **all fixed or
documented**, gates re-run green. Full table + dispositions:
`optionsr_logs/memos/WaveBeta_review_2026-07-08.md`.

## Known debt (carried, documented in-code)

- Positions-table symbol format vs `OrderLeg.occ_symbol` space is unpinned until the
  reconciliation driver lands (review finding #7; comment at the read site).

## Operator follow-ups (not in this PR)

- Supply real values in `config/runtime/risk_limits.yaml` before the first cert trip
  (the ladder approves nothing until then — by design). Paths must be absolute.
- Choose + create the trading-side kill/halt paths; consider inscribing them in the
  LOCK-044+ sub-LOCK that will own L6's KILL-write semantics.
- After both Wave-β merges: `git apply optionsr_logs/memos/PR-WaveBeta-init-exports.patch`.
