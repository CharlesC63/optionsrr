# PR-DASH-01 — Discretionary dashboard/scanner skeleton (LOCK-034 D7, Phase 8)

**Branch:** `pr/dash-01` off `main` (≥ `29d1eee`). Open as PR vs `main`. Do not self-merge.
**Design:** `docs/design/ADS_ALPHA_MINING_AND_SCANNER_DESIGN_2026-06-10.md` §3 — follow it.
**Charter:** LOCK-034 D7 (`docs/architecture/discretionary_support.md`). Recommendations
only; this PR is NOT gated on Phase-0 hygiene (it adds no autonomous writer).
**Operator decisions recorded (2026-06-10, design-doc §5):** 6-PR split as written ·
`deap` admitted later via LOCK-001 protocol (MINE scope, not this PR) · White's RC enters
`lib/afml` as a diagnostic first (MINE scope) · host `localhost:8765` · radar starts with
the 22-ETF chain universe + a custom watchlist file (NOT the 26 preset groups yet).

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- **D7 boundary is structural:** new package `src/optionsr/dashboard/` may import ONLY
  `optionsr.{data,indicators,signals,lib}` read paths. Add an import-linter contract
  forbidding `dashboard → agents.*` (broker, research, swarm) and ship it in this PR's CI.
  No broker credentials, no order entry, no writes to registry/loop/cemetery/manifest.
- **Data: Massive bars + ORATS lake ONLY.** Never Polygon/ThetaData (charter hard rule).
  UW panels are out of scope until the subscription resumes (PR-DASH-03).
- Read-only against the lakes: the dashboard may use the existing read-through caches but
  must not trigger live ORATS API fetches (lake/cache misses render as "no data", never a
  vendor call — reuse the cache-only client_factory pattern from the audit scripts).
- localhost only (bind 127.0.0.1:8765); no auth surface, no external exposure.

## Scope (skeleton + 3 agents — keep it shippable)

1. `src/optionsr/dashboard/backend/main.py` — FastAPI app + WebSocket diff push + REST
   snapshot endpoint; orchestrator loop (configurable cadence, default 60s; EOD data makes
   faster polling pointless until intraday data lands).
2. `agents/market_data.py` — Massive lake reader (canonical bars per pending LOCK-033
   convention) + ORATS `summaries`/`cores` for IV-rank/percentile per ticker.
3. `agents/technical.py` — batch pass of `optionsr.indicators.tos` (+ `tsp` where cheap)
   over the scan universe; expose the system-relevant sub-parts (squeeze_type,
   ideal_squeeze, TM TotalScore + labels, RAF fire/ready/aim, TenX state, HiLo band).
4. `agents/radar.py` — the SqueezeUltra-radar-style table: per ticker — squeeze tier,
   ideal-squeeze flag, TM score, RS percentile vs SPY, 52-week range position, simple
   regime tag. Universe = the 22-ETF chain universe + `config/dashboard_watchlist.yaml`
   (operator-editable, created with a sensible seed).
5. `frontend/` — single static `index.html` + vanilla JS (their no-build-step choice):
   radar table with sort/filter + per-ticker detail pane fed by the WS stream.
6. Pydantic card models (`models/cards.py`) as the backend↔frontend contract.
7. `scripts/dashboard/run_dashboard.sh` — operator entry point.

**Out of scope (later PRs):** trade cards + structure policy (DASH-02), positioning/GEX
panel + macro (DASH-02), UW flow + mining_reader (DASH-03), incremental indicator engine,
auth, deployment.

## Tests
- Hermetic agent tests with tiny fixture frames (no lake dependency in CI): radar row
  assembly, IV-rank computation, indicator sub-part exposure names.
- Import-boundary test: the import-linter contract itself + a unit test asserting
  `optionsr.dashboard` never imports `optionsr.agents`.
- WS smoke: app boots, snapshot endpoint serves a fixture payload.

## Acceptance criteria
1. `bash scripts/dashboard/run_dashboard.sh` on the operator's Mac serves the radar at
   `http://127.0.0.1:8765` against the real local lake cache.
2. All CI green incl. the new import-linter contract; ruff/format clean; no `contracts.py`
   or `models/registry.yaml` changes.
3. PR body: screenshot or text-render of the radar table on real data, the D7 boundary
   statement, and the deferred-scope list.
4. PROGRESS.md dated section.

**End of PR-DASH-01 handoff.**
