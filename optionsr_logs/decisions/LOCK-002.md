# LOCK-002 · `models/registry.yaml` is the A→B firewall; only `scripts/promote.py` may write
Date: 2026-05-16
Status: ACTIVE

## Decision

`models/registry.yaml` is the single, authoritative interface between Group A (Build Swarm) and Group B (Runtime Agents). It records, per sleeve:

- `artifact_uri`, `schema_uri`, `config_uri` (S3 paths)
- `ship_metrics` (auc, path_ic, dsr, sharpe)
- `promoted_by` (LOCK ref)
- `promoted_at` (UTC timestamp)
- `current_paper` / `current_live` lifecycle bucket

**Writers.** `scripts/promote.py` is the **only** allowed writer. No human, no Quant subagent, no Devs subagent, and no runtime node may edit this file directly. CI workflow `registry_guard.yml` rejects any commit that modifies `models/registry.yaml` without a `Signed-off-by: promote.py` (or `X-Promoted-By: promote.py`) trailer.

**Readers.** Runtime nodes (Group B) read this file at boot and on every Monitor-triggered reload. Group C reads it for audit. Quants do not read it — they reference their own work via S3 URIs that `promote.py` writes.

**Lifecycle.** A sleeve is born at `RESEARCH-RESTART`, moves to `current_paper` via a green ship-rule + PASS from Governance Board, and may move to `current_live` only after 30 days of clean paper trading. Every transition is one LOCK file.

## Evidence

- `OptionsRR_CLAUDE_MANUAL.md` §7.1, §8.
- OptionsR audit: two of the four largest production incidents originated from runtime nodes reading model paths from environment variables instead of the registry; the registry was bypassed during emergency hot-fixes. The firewall closes that hole.

## Conditions (revoke if X happens)

Revoke only if `scripts/promote.py` is replaced by a different automation AND the replacement is itself referenced in a successor LOCK. Direct human editing of `registry.yaml` is never re-enabled.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
