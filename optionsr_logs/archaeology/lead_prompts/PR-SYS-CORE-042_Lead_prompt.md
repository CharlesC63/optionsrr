# PR-SYS-CORE-042 — System-score dataset seam + H-book skeleton (Charter v2 Phase 3 enabler)

**Branch:** `pr/sys-core-042` off `main` (must include #151 / IND-GAPS-040). Open as PR vs
`main`. Do not self-merge.
**Why:** LOCK-034 D2 makes deck systems the primary side models, each a continuous
`system_score` column thresholded by the campaign runner. The runner currently loads ONLY
ORATS lake datasets (`campaign_runner._build_triggers` → `load_iv(ticker, dataset, ...)`).
System scores are computed from the indicator layer on Massive bars — they need a first-
class dataset path. This PR builds that seam + the H-book directory skeleton, so each
system PR after it is pure Quants work (a score function + a spec + a prereg).

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Do NOT touch `lib/afml/gates.py` constants, `contracts.py`, `models/registry.yaml`, any
  `LOCK-*.md`, the gate routing in `agents/research/gate.py`, or the LOCK-031 dedup helper.
- The runner must keep returning raw series only — **no advancement verdicts anywhere**
  (LOCK-027 §7). The seam supplies a column; the existing gate machinery does the rest.
- All score computation is CAUSAL (indicator layer is already truncation-invariant; the
  composition must not break that) and lake-only (no network; cache-miss → empty frame).
- Mining stays paused: nothing under `src/optionsr/mining/` may be created.
- Per-file ruff; one commit per scope item.

## Scope

### 1. System-score dataset seam in the campaign runner
- Convention: `EdgeSpec.dataset` values prefixed `system:` (e.g. `system:squeeze_ultra`)
  resolve through a new **system registry** instead of `orats_lake.load_iv`.
- New module `src/optionsr/sleeves/registry.py`: `SYSTEM_SCORES: dict[str, ScoreFrameFn]`
  where `ScoreFrameFn(ticker, *, start, end) -> pd.DataFrame` returns columns
  `[trade_date, system_score, ...named sub-components]`. Registration is EXPLICIT (a
  literal dict — no auto-discovery; fixed-roster discipline per LOCK-034 D1).
- `campaign_runner._build_triggers` (or its loader seam): when `spec.dataset` starts with
  `system:`, route to the registry; otherwise unchanged behavior (regression-pinned).
  The LOCK-031 one-row-per-(ticker,trade_date) dedup applies identically (score frames are
  already one row/day, but the invariant test must cover the new path).
- Keep the seam injectable for hermetic tests (mirror the `iv_loader` pattern).

### 2. H-book skeleton + spec schema
- Directories `src/optionsr/sleeves/{H0,H1,H2,H3}/__init__.py` (the LOCK-034 D1 layout).
  The retired v1 sleeve dirs are NOT deleted in this PR (separate cleanup decision).
- `src/optionsr/sleeves/_spec.py`: a small typed loader/validator for system `spec.yaml`
  (fields: system_id, book, expected_events_per_year band, universe, dataset
  (`system:<id>`), trigger_column (`system_score`), trigger_op/threshold, structure menu
  (primary structure first — must be in the runner's `_STRUCTURES_WITH_ENGINE`),
  exit_policy (documented; executed by the sims' existing semantics — the decks' ATR
  scale-out management is the future trader-agent layer, NOT simulated here; say so
  honestly in the schema docstring), mechanism_required: true).
- `feature_registry/strategy_charter_v2/{H0..H3}/.gitkeep` + a README describing the
  etching procedure (hash-pin in `lock_manifest.txt` per LOCK-034 D5; etching happens in
  each system PR, not here).

### 3. Bars access for score functions
Score functions need daily OHLCV. REUSE the existing read path — discover what is current
(`data/cache/massive_lake/` reader if PR-UNIVERSE-EXPAND-038 has landed, else the
`strategy_005` `massive_loader.load_massive_panel` raw-bars path the condor sim already
uses). Do NOT build a new lake reader here; wrap whichever exists behind one small
`sleeves/_bars.py:load_daily_bars(ticker, start, end)` helper so system PRs are insulated
from the 038 migration.

### 4. Edge-backlog integration
`agents/research/edge_backlog.py`: support entries whose dataset carries the `system:`
prefix (family `system_primary`, readiness RUNNABLE only when the system id is present in
`SYSTEM_SCORES` — fail-safe: unknown id → blocked_on_engine, never a crash). NO new
backlog entries in this PR (the system PRs add their own).

### 5. Threshold policy (v1 — pre-registered single threshold)
Each system spec declares ONE pre-registered trigger threshold (deck-derived). The
BH-FDR-gridded threshold sweep (LOCK-034 D2's full vision) raises `n_study` per cell and
is a SEPARATE future PR against the runner — out of scope here; note it in the docs so
nobody hand-rolls a sweep meanwhile.

### 6. Tests (hermetic)
Registry routing (system: vs lake datasets, regression on the lake path); dedup invariant
on the system path; spec validator (good/bad fixtures, structure-menu vs engine allowlist);
`_bars.py` seam with fixture frames; edge_backlog readiness fail-safe.

## Acceptance criteria
1. All CI green; full suite green; zero behavior change on every existing lake-dataset
   campaign path (regression test proves the EDGE-01-shaped flow byte-identical).
2. A toy end-to-end: a synthetic registered system + tiny fixture bars runs
   prereg-shape → triggers → (stub sim) → gate inputs in a hermetic test.
3. PR body: the seam diagram (spec.dataset `system:` → registry → score frame → dedup →
   sim → gate), the threshold-policy note, and which bars path `_bars.py` wraps.

**Out of scope:** any real system (SYS-043+ PRs), threshold gridding, sims changes,
v1 sleeve dir cleanup, mining, dashboard.

**End of PR-SYS-CORE-042 handoff.**
