#!/usr/bin/env bash
# Resume the iv_surface SCHEMA-v2 (dv3) full-roster publish — PARALLEL path.
#
# Ports the PROVEN underlying_features 16-worker parallel-publish pattern
# (commit 9bc874a, merged via #295 / branch df-3-parallel-publish; supervisor
# precedent: data/cache/resume_v2_parallel.sh, SESSION-21 cutover 2026-07-24,
# byte-identical workers=1 vs workers=16, 41 tests, R4/R3' rails held).
# Mechanism: ONE driver process; --publish-workers N is a ticker-major
# ThreadPoolExecutor with a MAIN-THREAD coverage-manifest merge barrier at the
# merge_every cadence and ONE shared thread-safe S3Budget — the aggregate
# spend of all workers is a single locked counter, so the sum of all workers'
# spend provably never exceeds the operator ceiling (am-003 rail R4). The
# driver runs its own trailing manifest merge in a `finally` block and prints
# "done. totals=... final budget: ..." at the end of the log.
#
# SWITCHOVER FROM THE LIVE SERIAL RUN (operator-driven; never automated):
#   1. Leave the running serial publish alone until you decide to switch.
#      To switch: kill -INT <serial-pid> (SIGINT -> KeyboardInterrupt -> the
#      driver's finally-merge lands every collected coverage row, the #320
#      machinery). Do NOT use -TERM: no SIGTERM handler exists, Python
#      default-terminates without running `finally`, stranding since-last-merge
#      rows (still repaired by step 2 + the per-month atomic sidecars, but
#      -INT avoids needing the repair).
#   2. Repair any stragglers the stop orphaned (record-only, no partition
#      PUTs; sidecar-verified rows only):
#        PYTHONPATH=src .venv/bin/python scripts/ingest/derive_iv_surface_v2.py \
#          --start-month 2007-01 --end-month 2026-06 \
#          --budget-requests <remaining> --budget-gb <remaining> --reconcile-orphans
#   3. Relaunch with THIS script. The done-record sidecars under
#      data/cache/iv_surface_v2_staging make finished tickers SKIP; incomplete
#      tickers re-derive from their first month (per-ticker trailing state)
#      and republish byte-identically under the ETag guard — no double PUTs.
#   The window/staging/version below MUST match the serial run
#   (2007-01..2026-06, dv3, default staging, MIRROR OFF) or the sidecars
#   won't match.
#
# BUDGET (aggregate am-003 rail): pass the REMAINING headroom — the am-003
# ceilings (4,000,000 requests / 30 GB decimal) MINUS the stopped serial run's
# spend. CAUTION: an interrupted run logs NO final budget line — the "done.
# totals=... final budget:" line prints only on clean exit. Use the LAST
# periodic "[budget ...]" snapshot in its log, then subtract an ADDITIONAL
# stale-window margin the operator sets: spend since that snapshot is unlogged
# (worst case ~one logging interval of tickers; at ~234 months x 3 requests
# per ticker that can be tens of thousands of requests). Alternative bound:
# count done-record sidecars added since launch and multiply by the per-ticker
# request estimate. Over-granting here can breach the AGGREGATE am-003 ceiling
# across the two runs — under-grant and relaunch rather than guess high. The
# driver refuses anything above the ceilings in code
# (enforce_am002_budget_ceiling), and the single shared S3Budget HALTs the
# whole pool at the cap (R4 never degrades).
set -euo pipefail

usage() {
  cat >&2 <<'EOF'
usage: resume_iv_surface_v2_parallel.sh <publish-workers> <budget-requests> <budget-gb>

  <publish-workers>  REQUIRED worker count (>= 1) — the operator's launch
                     decision; no default is baked into code (LOCK-040 D6.1
                     hygiene). Precedent: the underlying_features parallel
                     publish ran at 16 workers (data/cache/resume_v2_parallel.sh,
                     2026-07-24, byte-identical to serial).
  <budget-requests>  REQUIRED remaining R4 request headroom (<= 4000000,
                     LOCK-048 am-003).
  <budget-gb>        REQUIRED remaining R4 byte headroom, DECIMAL GB (<= 30).

env: RESUME_DRY_RUN=1 prints the exact driver command and exits (no launch).
EOF
  exit 2
}

[ $# -eq 3 ] || usage
WORKERS=$1
BUDGET_REQUESTS=$2
BUDGET_GB=$3
case "$WORKERS" in '' | *[!0-9]*) usage ;; esac
[ "$WORKERS" -ge 1 ] || usage
case "$BUDGET_REQUESTS" in '' | *[!0-9]*) usage ;; esac

REPO="$(cd "$(dirname "$0")/../.." && pwd)"
LOG="$REPO/data/cache/derive_iv_surface_v2_parallel.log"

# Window/version/staging pinned to the live serial run's invocation
# (verified 2026-08-02: --start-month 2007-01 --end-month 2026-06
#  --budget-requests 4000000 --budget-gb 30 --derivation-version 3
#  --no-local-mirror) — only the budget becomes the REMAINING headroom and
# --publish-workers is added.
CMD=(
  "$REPO/.venv/bin/python" scripts/ingest/derive_iv_surface_v2.py
  --start-month 2007-01 --end-month 2026-06
  --budget-requests "$BUDGET_REQUESTS" --budget-gb "$BUDGET_GB"
  --derivation-version 3
  --no-local-mirror
  --publish-workers "$WORKERS"
)

if [ "${RESUME_DRY_RUN:-0}" = "1" ]; then
  echo "${CMD[*]}"
  exit 0
fi

# Refuse to launch while another derivation is writing: two concurrent
# writers race the coverage-manifest read-modify-write and double-spend the
# aggregate budget. Stop the serial run first (header step 1).
if pgrep -f "derive_iv_surface_v2.py" >/dev/null 2>&1; then
  echo "REFUSED: a derive_iv_surface_v2.py process is already running" >&2
  echo "(pgrep -fl derive_iv_surface_v2.py to inspect; stop it per header step 1)" >&2
  exit 3
fi

cd "$REPO"
nohup caffeinate -i env PYTHONPATH=src "${CMD[@]}" >>"$LOG" 2>&1 &
PID=$!
echo "resumed iv_surface v2 dv3 publish (PARALLEL, $WORKERS workers, MIRROR OFF) — detached PID $PID"
echo "watch: tail -f $LOG"
echo "the driver validates first, then publishes; the trailing coverage-manifest"
echo "merge runs in the driver's finally block; stragglers from an earlier abort"
echo "are repaired by --reconcile-orphans (see header)."
