#!/usr/bin/env bash
set -u

cd /Users/charleslyding/Documents/Projects/optionsrr

LOG_ROOT="optionsr_logs/pr-q.4.1"
RUN_LOG="$LOG_ROOT/run_$(date +%Y%m%d_%H%M%S).log"
BUCKET="optionsrr-orats-569016464204"
START="2015-01-01"
END="2025-04-30"

TICKERS=(SPY QQQ IWM DIA XLK XLF XLE XLV XLI XLC XLU XLY XLP XLB XLRE SMH XBI KRE ITB IYR XOP GDX ARKK)

echo "pilot count: ${#TICKERS[@]}" | tee -a "$RUN_LOG"
if [ "${#TICKERS[@]}" -ne 23 ]; then
  echo "ABORT: expected 23 tickers, got ${#TICKERS[@]}" | tee -a "$RUN_LOG"
  exit 1
fi

for T in "${TICKERS[@]}"; do
  TLOG="$LOG_ROOT/${T}.log"
  echo "===== $T =====" | tee -a "$RUN_LOG"
  echo "[$(date +%H:%M:%S)] deleting old summaries for $T" | tee -a "$TLOG"
  AWS_PROFILE=optionsrr aws s3 rm "s3://${BUCKET}/historical/${T}/summaries/" --recursive 2>&1 | tee -a "$TLOG"

  echo "[$(date +%H:%M:%S)] backfilling $T summaries ${START}..${END}" | tee -a "$TLOG"
  AWS_PROFILE=optionsrr PYTHONPATH=src .venv/bin/python scripts/backfill_orats.py --ticker "$T" --source summaries --start "$START" --end "$END" --max-rps 30 2>&1 | tee -a "$TLOG"

  echo "[$(date +%H:%M:%S)] $T done" | tee -a "$RUN_LOG"
done

echo "ALL TICKERS COMPLETE" | tee -a "$RUN_LOG"
