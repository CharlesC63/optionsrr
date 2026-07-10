#!/bin/bash
# Detached launcher for the O-2 strikes transcode + O-1b bars backfill.
# Both are resume-safe (sidecars / year done-markers); safe to re-run anytime.
set -a; source ~/.optionsrr/.env; set +a
REPO=/Users/charleslyding/Documents/Projects/optionsrr
RUNNER=/Users/charleslyding/Documents/Projects/optionsrr-runner
cd "$REPO"
if ! pgrep -f "transcode_orats_strikes.py --start-month" >/dev/null; then
  PYTHONPATH="$RUNNER/src" nohup "$REPO/.venv/bin/python" \
    "$RUNNER/scripts/ingest/transcode_orats_strikes.py" \
    --start-month 2022-01 --end-month 2026-07 \
    --budget-requests 900000 --budget-gb 400 \
    >> "$REPO/optionsr_logs/build_2026_07_10/o2_transcode.log" 2>&1 &
  disown
  echo "o2 launched pid $!"
else
  echo "o2 already running"
fi
if ! pgrep -f "backfill_bars_budgeted.py --start" >/dev/null; then
  PYTHONPATH="$RUNNER/src" nohup "$REPO/.venv/bin/python" \
    "$RUNNER/scripts/ingest/backfill_bars_budgeted.py" \
    --start 2022-01-01 --budget-requests 300000 --budget-gb 200 --yes \
    >> "$REPO/optionsr_logs/build_2026_07_10/o1b_bars_backfill.log" 2>&1 &
  disown
  echo "o1b launched pid $!"
else
  echo "o1b already running"
fi
