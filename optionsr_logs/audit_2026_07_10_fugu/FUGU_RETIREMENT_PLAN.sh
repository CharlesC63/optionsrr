#!/usr/bin/env bash
echo "DO NOT EXECUTE WITHOUT OPERATOR ACK"
set -euo pipefail

# FUGU retirement plan only. It emits git mv commands for operator/build PR use.
# It does not delete anything. Dependency-safe order: refactor importers first,
# then move retired providers/tests/docs. Destination convention follows operator
# directive: optionsr_logs/archive/<name>_retired_2026-07-10/.

ARCHIVE_ROOT="optionsr_logs/archive"
DATE="2026-07-10"

# -----------------------------------------------------------------------------
# PHASE 0 — prerequisite refactors (manual build PRs, not git mv yet)
# -----------------------------------------------------------------------------
cat <<'TODO'
# BEFORE executing any git mv below, land build/refactor PRs that:
# 1. Replace campaign_runner imports of strategy_005 and sleeves.A with MP-v2 H1/H2/H3 generic sims.
#    Evidence: src/optionsr/agents/research/campaign_runner.py:950, :966, :973.
# 2. Replace scripts/research/run_loop_cycle.py zero-DTE charter path with H1/H2/H3 quant-family charter routing.
#    Evidence: scripts/research/run_loop_cycle.py:57.
# 3. Ensure tests no longer import retired Strategy 005 / Sleeve A / zero_dte / swarm code.
# 4. Decide whether .claude/guild_allowlists.yaml is retained as build-time allowlist or renamed.
TODO

# -----------------------------------------------------------------------------
# PHASE 1 — runtime swarm/guild orchestration retired (LOCK-042)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}"
git mv src/optionsr/agents/swarm "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}/src_optionsr_agents_swarm"
git mv scripts/swarm "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}/scripts_swarm"
git mv tests/swarm "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}/tests_swarm"
# Work-order logs are not code; archive only after operator confirms no active work orders.
git mv optionsr_logs/swarm "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}/optionsr_logs_swarm"
git mv optionsr_logs/work_orders "$ARCHIVE_ROOT/swarm_runtime_retired_${DATE}/optionsr_logs_work_orders"

# -----------------------------------------------------------------------------
# PHASE 2 — zero-DTE study/capture retired (operator doctrine: insufficient data)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/zero_dte_retired_${DATE}"
git mv src/optionsr/sims "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/src_optionsr_sims"
git mv scripts/zero_dte "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/scripts_zero_dte"
git mv docs/zero_dte "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/docs_zero_dte"
git mv tests/sims "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/tests_sims"
git mv tests/zero_dte "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/tests_zero_dte"
git mv optionsr_logs/zero_dte_study "$ARCHIVE_ROOT/zero_dte_retired_${DATE}/optionsr_logs_zero_dte_study"

# -----------------------------------------------------------------------------
# PHASE 3 — Strategy 005 / VRP IC / iron-condor archaeology (after runner refactor)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/strategy_005_retired_${DATE}"
git mv src/optionsr/strategies "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/src_optionsr_strategies"
git mv scripts/strategy_005 "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/scripts_strategy_005"
git mv tests/strategies "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/tests_strategies"
git mv feature_registry/feature_cards/strategy_005_vrp_ic_index.yaml "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/feature_card_strategy_005_vrp_ic_index.yaml"
git mv feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/strategy_charter_strategy_005_vrp_ic_index.yaml"
# Only after no imports remain:
git mv scripts/eod_backtester_greenlight.py "$ARCHIVE_ROOT/strategy_005_retired_${DATE}/scripts_eod_backtester_greenlight.py"

# -----------------------------------------------------------------------------
# PHASE 4 — legacy sleeves retired by LOCK-034 (after campaign/sim refactor)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}"
git mv src/optionsr/sleeves/A "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/A"
git mv src/optionsr/sleeves/A2 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/A2"
git mv src/optionsr/sleeves/A_195 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/A_195"
git mv src/optionsr/sleeves/B1 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/B1"
git mv src/optionsr/sleeves/B3 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/B3"
git mv src/optionsr/sleeves/D "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/D"
git mv src/optionsr/sleeves/I39 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/I39"
git mv src/optionsr/sleeves/I78 "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/I78"
git mv src/optionsr/sleeves/M "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/M"
git mv src/optionsr/sleeves/MR "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/MR"
git mv src/optionsr/sleeves/QB "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/QB"
git mv src/optionsr/sleeves/_0DTE "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/_0DTE"
git mv src/optionsr/sleeves/S_FLOW_meta "$ARCHIVE_ROOT/legacy_sleeves_retired_${DATE}/S_FLOW_meta"

# -----------------------------------------------------------------------------
# PHASE 5 — UW-touching research indicators isolated/retired from research path
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}"
git mv src/optionsr/indicators/tsp/flow_panel.py "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/tsp_flow_panel.py"
git mv src/optionsr/indicators/tsp/dark_pool_levels.py "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/tsp_dark_pool_levels.py"
# Signal clients import UW; move only after L1 live-only replacement or explicit live-only package split.
# git mv src/optionsr/signals/S_FLOW "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/signals_S_FLOW"
# git mv src/optionsr/signals/S_DP "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/signals_S_DP"
# git mv src/optionsr/signals/S_GEX "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/signals_S_GEX"
# git mv src/optionsr/signals/S_NETP "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/signals_S_NETP"
# git mv src/optionsr/signals/S_SM "$ARCHIVE_ROOT/uw_research_touchpoints_retired_${DATE}/signals_S_SM"

# -----------------------------------------------------------------------------
# PHASE 6 — stale docs/manuals/handoffs (after operator doc triage)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/stale_docs_retired_${DATE}"
# Archive, do not delete, documents whose live instructions still say IBKR/ib_async/Intrinio/legacy 0DTE.
# Exact file list should be reviewed from FUGU_REPO_AUDIT_evidence.md Stage 2 tables.
# Suggested candidates:
# git mv docs/manual/OptionsRR_CLAUDE_MANUAL.md "$ARCHIVE_ROOT/stale_docs_retired_${DATE}/OptionsRR_CLAUDE_MANUAL.md"
# git mv docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md "$ARCHIVE_ROOT/stale_docs_retired_${DATE}/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09.md"
# git mv docs/architecture/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md "$ARCHIVE_ROOT/stale_docs_retired_${DATE}/AUTONOMY_CONSOLIDATION_PLAN_2026-06-09_AUDIT.md"

# -----------------------------------------------------------------------------
# PHASE 7 — local stale data/cache archiving (operator-confirmed only)
# -----------------------------------------------------------------------------
mkdir -p "$ARCHIVE_ROOT/local_data_cache_retired_${DATE}"
# These are local/cache datasets, not canonical S3. Move only after operator confirms no needed repro run.
# git mv data/cache "$ARCHIVE_ROOT/local_data_cache_retired_${DATE}/data_cache"
# git mv data/capture "$ARCHIVE_ROOT/local_data_cache_retired_${DATE}/data_capture"

printf '\nPlan complete. Review evidence and dependency notes before operator ACK.\n'
