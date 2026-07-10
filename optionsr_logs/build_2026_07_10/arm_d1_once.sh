#!/bin/bash
# D-1 — arm EXACTLY ONE zero-seed Quant-Army cycle (R6: never re-arm).
# GATE 1 + GATE 2 proceeds received 2026-07-10 (operator, this session).
# Env-only arming (no ENABLED file): this invocation is the one cycle.
set -a; source ~/.optionsrr/.env; set +a
export AWS_MAX_ATTEMPTS=10
export AWS_RETRY_MODE=adaptive
export RESEARCH_LOOP_ENABLED=1
export QUANT_ARMY=1
# Windows chosen for the honestly-completed data sub-window at arm time:
# strikes lake complete 2022-01..2024-10; legacy IV datasets cover 2023+.
export RESEARCH_DISCOVERY_START=2023-01-01
export RESEARCH_DISCOVERY_END=2023-12-31
export RESEARCH_OOS_START=2024-01-01
export RESEARCH_OOS_END=2024-07-31
REPO=/Users/charleslyding/Documents/Projects/optionsrr
cd "$REPO"
echo "=== D-1 ARMED $(date '+%F %T %Z') — one cycle, no re-arm (R6) ==="
PYTHONPATH=src "$REPO/.venv/bin/python" scripts/research/run_loop_cycle.py
rc=$?
echo "=== D-1 CYCLE EXIT rc=$rc $(date '+%F %T %Z') ==="
exit $rc
