#!/bin/bash
# Detached, SUPERVISED launcher for O-2 (strikes) + O-1b (bars).
# Both jobs are resume-safe (sidecars / year done-markers), so the supervisor
# simply restarts on any transient crash (e.g. botocore ReadTimeoutError,
# observed 05:2x on 2022-12). Botocore-level adaptive retries are enabled via
# env. Each restart is a fresh R4 budget run (ceilings bound every run).
set -a; source ~/.optionsrr/.env; set +a
export AWS_MAX_ATTEMPTS=10
export AWS_RETRY_MODE=adaptive
REPO=/Users/charleslyding/Documents/Projects/optionsrr
RUNNER=/Users/charleslyding/Documents/Projects/optionsrr-runner
cd "$REPO"

if ! pgrep -f "SUP_NAME=o2_supervisor" >/dev/null; then
  nohup bash -c 'export SUP_NAME=o2_supervisor
    for i in $(seq 1 50); do
      PYTHONPATH='"$RUNNER"'/src '"$REPO"'/.venv/bin/python \
        '"$RUNNER"'/scripts/ingest/transcode_orats_strikes.py \
        --start-month 2022-01 --end-month 2026-07 \
        --budget-requests 900000 --budget-gb 400 \
        >> '"$REPO"'/optionsr_logs/build_2026_07_10/o2_transcode.log 2>&1
      rc=$?
      echo "$(date "+%F %T") o2_supervisor: attempt $i exited rc=$rc" >> '"$REPO"'/optionsr_logs/build_2026_07_10/o2_transcode.log
      [ $rc -eq 0 ] && break   # clean completion
      [ $rc -eq 3 ] && break   # R4 budget HALT — operator decision, never auto-retry
      sleep 60
    done' >/dev/null 2>&1 &
  disown
  echo "o2 supervisor launched"
else
  echo "o2 supervisor already running"
fi

if ! pgrep -f "SUP_NAME=o1b_supervisor" >/dev/null && ! pgrep -f "backfill_bars_budgeted.py --start" >/dev/null; then
  nohup bash -c 'export SUP_NAME=o1b_supervisor
    for i in $(seq 1 50); do
      PYTHONPATH='"$RUNNER"'/src '"$REPO"'/.venv/bin/python \
        '"$RUNNER"'/scripts/ingest/backfill_bars_budgeted.py \
        --start 2022-01-01 --budget-requests 300000 --budget-gb 200 --yes \
        >> '"$REPO"'/optionsr_logs/build_2026_07_10/o1b_bars_backfill.log 2>&1
      rc=$?
      echo "$(date "+%F %T") o1b_supervisor: attempt $i exited rc=$rc" >> '"$REPO"'/optionsr_logs/build_2026_07_10/o1b_bars_backfill.log
      [ $rc -eq 0 ] && break
      [ $rc -eq 3 ] && break
      sleep 60
    done' >/dev/null 2>&1 &
  disown
  echo "o1b supervisor launched"
else
  echo "o1b supervisor/job already running"
fi
