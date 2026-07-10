#!/bin/bash
# GATE 2 proceed (2026-07-10): the deep backfills.
# - Bars 2016-06-20 -> 2021-12-31: launches immediately (no shared-manifest race).
# - ORATS strikes 2007-01 -> 2021-12 (O-3): launches ONLY after O-2 completes,
#   because both merge orats/_manifests/strikes_universe.parquet (single-writer
#   read-modify-write) — the chain-waiter serializes them. O-3 carries the R3
#   forbid guard so it can NEVER write inside the 2022+ working window.
set -a; source ~/.optionsrr/.env; set +a
export AWS_MAX_ATTEMPTS=10
export AWS_RETRY_MODE=adaptive
REPO=/Users/charleslyding/Documents/Projects/optionsrr
RUNNER=/Users/charleslyding/Documents/Projects/optionsrr-runner
cd "$REPO"

if ! pgrep -f "SUP_NAME=bars_deep" >/dev/null && ! pgrep -f "backfill_bars_budgeted.py --start 2016" >/dev/null; then
  nohup bash -c 'export SUP_NAME=bars_deep
    for i in $(seq 1 50); do
      PYTHONPATH='"$RUNNER"'/src '"$REPO"'/.venv/bin/python \
        '"$RUNNER"'/scripts/ingest/backfill_bars_budgeted.py \
        --start 2016-06-20 --end 2021-12-31 \
        --budget-requests 300000 --budget-gb 200 --yes \
        >> '"$REPO"'/optionsr_logs/build_2026_07_10/bars_deep_backfill.log 2>&1
      rc=$?
      echo "$(date "+%F %T") bars_deep: attempt $i exited rc=$rc" >> '"$REPO"'/optionsr_logs/build_2026_07_10/bars_deep_backfill.log
      [ $rc -eq 0 ] && break
      [ $rc -eq 3 ] && break
      sleep 60
    done' >/dev/null 2>&1 &
  disown
  echo "bars_deep supervisor launched"
else
  echo "bars_deep already running"
fi

if ! pgrep -f "SUP_NAME=o3_waiter" >/dev/null && ! pgrep -f "SUP_NAME=o3_supervisor" >/dev/null; then
  nohup bash -c 'export SUP_NAME=o3_waiter
    # Wait for O-2 completion (clean done-line + no O-2 python) before O-3.
    while true; do
      if grep -q "done. final budget" '"$REPO"'/optionsr_logs/build_2026_07_10/o2_transcode.log \
         && ! pgrep -f "transcode_orats_strikes.py --start-month 2022" >/dev/null; then
        break
      fi
      sleep 300
    done
    export SUP_NAME=o3_supervisor
    for i in $(seq 1 100); do
      PYTHONPATH='"$RUNNER"'/src '"$REPO"'/.venv/bin/python \
        '"$RUNNER"'/scripts/ingest/transcode_orats_strikes.py \
        --start-month 2007-01 --end-month 2021-12 \
        --forbid-from 2022-01-01 --forbid-to 2099-12-31 \
        --budget-requests 4000000 --budget-gb 2000 \
        >> '"$REPO"'/optionsr_logs/build_2026_07_10/o3_transcode.log 2>&1
      rc=$?
      echo "$(date "+%F %T") o3_supervisor: attempt $i exited rc=$rc" >> '"$REPO"'/optionsr_logs/build_2026_07_10/o3_transcode.log
      [ $rc -eq 0 ] && break
      [ $rc -eq 3 ] && break
      sleep 120
    done' >/dev/null 2>&1 &
  disown
  echo "o3 chain-waiter launched (starts after O-2 completes)"
else
  echo "o3 waiter/supervisor already running"
fi
