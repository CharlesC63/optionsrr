# OptionsRR — Session Start Brief

You are working on OptionsRR. Before doing anything in this repo, do exactly this:

1. Read `docs/architecture/three_groups.md`.
2. Read `docs/sleeves/catalog.md` (the 12 strategy sleeves).
3. Read `docs/signals/catalog.md` (the 6 signal sleeves).
4. Read `docs/indicators/catalog.md` (the 9 indicators / 73 sub-parts).
5. Read the three most recent `optionsr_logs/decisions/LOCK-*.md` files.
6. Read `OptionsRR_CLAUDE_MANUAL.md` if you have not already in this session.
7. Summarise in 3 sentences: which sleeves are currently `current_live`,
   which are `current_paper`, which are RESEARCH-RESTART, and what the
   most recent LOCK changed.

## Hard rules (do not relitigate)
- 12 strategy sleeves, 6 signal sleeves, 9+ indicators. No silent additions.
- Four-metric ship rule: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0.
- AFML pipeline per `OptionsRR_CLAUDE_MANUAL.md` §5. Locked params.
- Three groups, three legal interfaces. No cross-talk except via `models/registry.yaml`,
  `LOCK-NN.md`, and `@stable_contract`.
- Broker = tastytrade via the pinned `tastytrade` SDK (LOCK-028). `ib_async`/IBKR retired; never `ib_insync`.
- `mypy --strict` runs only on `src/optionsr/contracts.py`.

## Guild allow/deny

Quants allow: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`,
  `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.
Quants deny:  `src/optionsr/agents/**`, `infra/**`, `models/registry.yaml`.

Devs Platform allow: `src/optionsr/contracts.py`, `src/optionsr/lib/**`, CI, hooks.
Devs Infra allow:    `infra/**`, AWS, secrets, `models/registry.yaml` (via promote.py only).
Devs Runtime allow:  `src/optionsr/agents/**`, broker integration.

## Carry-forward (preserved verbatim from OptionsR)
- The 9 indicators / 73 sub-parts in `src/optionsr/indicators/` and `tests/indicators/`.
- `config/costs.yaml` (LOCK-005).
- `data/cemetery.parquet` (dead hypotheses; check it before proposing experiments).
- AFML locked methodology from M-A3.6 (triple-barrier params, CPCV split, weights, DSR formula).

## Restart from scratch (NOT carried over)
- All model weights.
- All SHAP-survivor locks. Re-run MDA / SFI per sleeve from scratch.
- The OptionsR trial-manifest count. OptionsRR starts at N=0.
- Promotion status of any sleeve. All 12 begin at RESEARCH-RESTART.

## Session checkpoint protocol
- Session end: run `claude-mem checkpoint`. Then append to
  `optionsr_logs/MASTER_LOG.md` a single section summarising what changed in
  code, what changed in `feature_registry`, what is still in
  `docs/indicators/discovery_inbox.md`, and what hypotheses are still in queue.
