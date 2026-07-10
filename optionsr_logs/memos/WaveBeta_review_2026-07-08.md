# Wave-β adversarial review — findings + fix disposition

**Date:** 2026-07-08/09 (session), workflow `wf_d5b3408a-012`
**Method:** 5 finder dimensions (L3 correctness, L3 doctrine, L6 correctness,
L6 doctrine, cross-cutting) over the two uncommitted worktree diffs + the
governance drafts; every non-nit finding independently adversarially verified
(instructed to refute, execution-backed). 23 agents, 295 tool uses.
**Outcome:** 18 findings confirmed, 0 refuted → deduped to 14 distinct defects
→ **12 fixed in the worktrees, 2 documented** (one by operator decision, one
pending a follow-up PR). All gates re-run green after fixes.

## L3 (pr/l3-risk-001)

| # | Sev | Finding | Disposition |
|---|---|---|---|
| 1 | HIGH | `position_limits` rejected risk-reducing closing orders; with the package cap this DEADLOCKED any exit of an over-cap position (execution-verified: position 150 / cap 100 / package cap 20 → zero approvable orders) | **FIXED**: worst-case check now carries a no-worsening exemption (`with_order > cap AND with_order > without_order`) — partial/full closes of over-cap positions pass; increases still reject. Tests: reducing-long, reducing-short, the exact deadlock scenario, increase-still-rejects |
| 2 | HIGH | `position_limits` ignored in-flight working orders — sequential approvals against the stale positions table stacked to 5× the cap (fail-open, execution-verified) | **FIXED**: `pending_exposure()` folds ALL account working orders (parsed from their `spec_json`) at directional bounds (`buy_sum`/`sell_sum` — any subset may fill; a working sell never licenses a bigger buy). Tests: buys fold, sells bound shorts, directional-not-netted, missing/malformed `spec_json` → `RiskError` |
| 3 | MED | Tests wrote fabricated approved/rejected events into the REAL durable activity ledger (`_node` defaulted `activity_root=None`) | **FIXED**: autouse fixture pins `OPTIONSRR_ACTIVITY_ROOT` (the documented write-time seam) to `tmp_path` for the whole module |
| 4 | MED | `kill_file: ~/KILL` silently never fires (no `expanduser`; resolved to `<repo>/~/KILL`) | **FIXED**: `~` expanded; test pins HOME-relative flag firing |
| 5 | MED | Flag check conflated cannot-evaluate with absent: ENOTDIR/ELOOP read as "off", EACCES escaped as raw `PermissionError` | **FIXED**: tri-state `stat()` — only `FileNotFoundError` is "absent"; any other `OSError` → `RiskError` (an unreadable kill switch never reads as "off"). ENOTDIR test |
| 6 | LOW | Relative flag paths resolved against `__file__`-derived repo root — silent divergence across worktrees/installs | **FIXED**: absolute paths required after `~`-expansion; relative → `RiskError`; yaml comments updated |
| 7 | LOW | Latent: positions-table symbol format unpinned vs `OrderLeg.occ_symbol` (Alpaca-compact vs OCC-21) — mismatch reads as 0 current | **DOCUMENTED** (comment at the read + PR-body known-debt flag); pinning belongs to the reconciliation-driver follow-up that owns L5 writes |
| 8 | LOW | CODEOWNERS left `config/runtime/risk_limits.yaml` (operator-only numerics, LOCK-040 §D6.1) unprotected | **FIXED**: line added |

## L6 (pr/l6-monitor-001)

| # | Sev | Finding | Disposition |
|---|---|---|---|
| 9 | HIGH ×2 (two dimensions) | Recon sweep violated its own all-or-nothing invariant: only quotes were pre-validated; a mid-loop defect (fractional venue position, broken touch) left partial writes + starved later symbols | **FIXED**: prepare/land split — EVERY exit is fully validated and constructed before ANY file is written. Residual (documented in the docstring): a write-phase filesystem error can still land a valid prefix; the raise is loud and lists what landed |
| 10 | MED ×2 | Detector reset consumed the trip BEFORE the exit was durably written — a failed write discarded the kill signal | **FIXED**: reset moved after the successful land (flat-position/suppressed paths reset intentionally, logged). Signal-retention test: broken touch aborts, next good-quote observation still exits |
| 11 | MED | Two streams on one symbol each flattened the FULL account position — 2× over-close flips the book (L5 has no strategy column) | **FIXED**: per-symbol pending-exit mark suppresses duplicate exits (drift + recon paths), cleared when the position reads flat. Scope limit documented: per-instance; §A7's single-L6-writer design guards cross-process. Tests: suppression, clear-on-flat re-exit, recon respects/sets the mark |
| 12 | MED | Kill/halt paths optional (default None) → a flag-less monitor is immune to the operator flag | **BY OPERATOR DECISION** (2026-07-08 §3: "read operator-supplied halt/kill state **if configured**"). Mitigation added: the armed event logs `kill_file_configured`/`halt_file_configured` so unflagged arming is visible in the durable ledger; docstrings note the wiring obligation |
| 13 | LOW | SPRT accepted `alpha + beta >= 1` → inverted Wald boundaries, instant false trips | **FIXED**: constructor validation + param test |
| 14 | LOW | Duplicate filename (frozen clock + constant injected `id_factory`) silently clobbered a pending exit via `os.rename` | **FIXED**: refuse-to-clobber guard on the final name + exclusive-create (`"x"`) tmp write. Test reproduces the exact collision |
| 15 | LOW | Label sanitization (only `/`, NUL) admitted whitespace/newline labels → §A7 grammar-breaking filenames | **FIXED**: allowlist grammar `[A-Za-z0-9._-]+` (underscores stay legal — repo ids like `regime_v0_1_0` carry them; field parsing anchors on first/last `_`). Tests: 5 refused shapes + underscore-allowed |

## Cross-cutting

| # | Sev | Finding | Disposition |
|---|---|---|---|
| 16 | LOW | CODEOWNERS gated `LOCK-*.md` at root only; a LOCK file materialising elsewhere would be ungated | **FIXED**: un-anchored `LOCK-*.md` pattern added, commented as deliberate defense-in-depth beyond D40's letter (operator may trim) |

Disjoint write sets, no `__init__.py`/`errors.py` touches, parity-test efficacy,
and clean-tree checks all PASSED in the review (no findings).

## Post-fix verification (both worktrees, 2026-07-09)

```
l3-risk:    pytest tests/agents/broker/  313 passed (247 pre-existing + 66 new)
l6-monitor: pytest tests/agents/broker/  296 passed (247 pre-existing + 49 new)
both:       ruff check + format --check  clean
both:       PYTHONPATH=src lint-imports  Contracts: 7 kept, 0 broken
main:       tests/test_forbidden_imports_parity.py  3 passed
```
