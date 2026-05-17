# LOCK-005 · `config/costs.yaml` is the single source of execution costs (carry-forward)
Date: 2026-05-16
Status: ACTIVE

## Decision

`config/costs.yaml` is the canonical, single-source-of-truth for every execution-cost assumption used by every sleeve, every backtest, every ship-rule run, and every chaos-replay perturbation. The file's structure (commission tiers, slippage tiers, regulatory fees, financing) is locked. Numeric values are revisable only via a successor LOCK that records old and new values side-by-side with citation.

**What this means in practice.**

- No sleeve may inline its own commission, fee, or slippage assumption.
- No backtest may pass a `--cost-override` flag that diverges from `costs.yaml`.
- The post-cost Sharpe in the four-metric ship rule is computed against `costs.yaml`, period.
- Chaos-replay's cost-shock profile multiplies `costs.yaml` values by a fixed factor (default 1.5×, see `scripts/chaos_replay.py`). The base values do not change.
- `scripts/compute_ship_metrics.py` reads `costs.yaml` at import time and fails fast if the file is malformed.

**Carry-forward from OptionsR.** The current `costs.yaml` is the freshly authored Phase 1 file (IBKR tiered commissions, slippage by liquidity tier, SEC/FINRA regulatory fees, and Reg-T financing). It supersedes any cost file from OptionsR.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §0 invariant 3, §8.
- OptionsR audit: at least three sleeves shipped with inline cost assumptions that diverged from the master file, producing pre-cost Sharpe numbers that vanished after the divergence was reconciled.

## Conditions (revoke if X happens)

Revoke only on broker change (IBKR → another). Even then, the principle of single-source costs survives; a successor LOCK records the new file and the same enforcement applies.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
