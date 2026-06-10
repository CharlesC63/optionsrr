#!/usr/bin/env bash
# OptionsRR discretionary radar — operator entry point (PR-DASH-01).
#
# Serves http://127.0.0.1:8765 against the local lake caches (cache-only:
# misses render as "no data", never a vendor call). Localhost only — never
# bind a public interface; there is no auth surface (LOCK-034 D7).
#
# Env knobs (all optional):
#   DASHBOARD_CADENCE_SECONDS  scan cadence, default 60
#   DASHBOARD_CACHE_ROOT       lake cache root, default data/cache
#   DASHBOARD_WATCHLIST        watchlist yaml, default config/dashboard_watchlist.yaml
set -u

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$REPO_ROOT"

exec env PYTHONPATH=src .venv/bin/python -m uvicorn \
  --factory optionsr.dashboard.backend.main:create_app \
  --host 127.0.0.1 --port 8765 --log-level info
