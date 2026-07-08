# PR-SYS-SQUEEZE-043 — Squeeze-Ultra system sleeve (H3, first system primary)

**Branch:** `pr/sys-squeeze-043` off `main` (must include #151 IND-GAPS-040 AND
PR-SYS-CORE-042 — verify both before writing code). Open as PR vs `main`. Do not
self-merge.
**Why:** the first LOCK-034 D2 system primary, and the template every later system PR
follows. Source system: the operator's Squeeze Ultra (source-verified import, lesson deck
2026-02-28 on file; deck rules extracted in the import audit Part 2 table). Book: **H3 —
position (2–8 weeks)**. Quants guild scope. Lake-only; no live data.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Quants paths only: `src/optionsr/sleeves/H3/squeeze_ultra/**`, the one registry line in
  `sleeves/registry.py`, one edge_backlog entry, `feature_registry/strategy_charter_v2/H3/`,
  tests, docs. NOTHING in `agents/**` beyond the backlog entry, no gate/sim changes.
- The score is DETERMINISTIC and CAUSAL — composed only from the already-truncation-
  invariant indicator layer + bars via `sleeves/_bars.py`. A truncation-invariance test
  over the composed `system_score` is REQUIRED (planted-look-ahead self-test included).
- No advancement verdicts, no gate literals (LOCK-027 §7). The deck's edge claims are
  HYPOTHESES — the gate decides; do not tune the formula against backtest results
  (that is exactly the overfitting the prereg discipline forbids). The formula below is
  pre-registered; implement it as specified, plainly.

## The system (pre-registered spec — implement, don't optimize)

### Score components (each ∈ [0,1], daily, per ticker)
1. **squeeze_context (weight 0.40):** compression state + release recency.
   `0.25·(squeeze_type/3)` while squeezing, plus a fired-release term: 1.0 on the day
   `squeeze_type` drops to 0 from ≥2 with `histogram > 0` (bullish release), decaying
   linearly to 0 over 10 trading days. Use `SqueezeUltra` sub-parts (DAILY params).
2. **trend_alignment (weight 0.30):** from `EmaFibStack` preset `zone_8_13_21`:
   1.0 if bullish-aligned AND sloping up; 0.5 if aligned only; 0 otherwise.
3. **entry_zone (weight 0.30):** pullback proximity to the 8/13/21 zone (the deck's GTC
   ladder zone): `max(0, 1 − |close − EMA13| / (1.5·ATR14))` — full credit at the zone
   mid, zero beyond 1.5 ATR.

`system_score = 100·(0.40·c1 + 0.30·c2 + 0.30·c3)`. Long-side only in v1 (the deck's
short mirror is a future system variant, not this PR).

### Spec.yaml (the pre-registration)
`system_id: squeeze_ultra` · `book: H3` · `dataset: system:squeeze_ultra` ·
`trigger_column: system_score` · `trigger_op: ">"` · **`trigger_threshold: 70`**
(pre-registered: requires meaningful credit on all three components; NOT tuned) ·
`universe:` the 22-ETF chain universe · `expected_events_per_year: 20–80` (band; actual
measured by the campaign) · `structures:` primary `debit_vertical` (deck: buy ~Δ40 / sell
~Δ20, 30 DTE — map to the sim's delta params), alternates `long_call`,
`put_credit_vertical` (menu only; one structure per campaign, n_study = 1) ·
`exit_policy:` documented from the deck (1/3 at 1.5 ATR, 1/3 at 2.5 ATR, conditions-stop)
with the honest note that the v1 campaign uses the sim's built-in hold/exit semantics and
the ATR management belongs to the future trader-agent layer.

### Mechanism statement (required; refine, don't replace)
Volatility compression (Bollinger inside Keltner) marks positioning withdrawal; the
subsequent expansion is a persistent, direction-resolving move because re-leveraging by
systematic vol-target and momentum flows is auto-correlated, and the 8/13/21 pullback
entry buys that flow at the zone where trend-following funds re-accumulate. Losing side:
late breakout-chasers paying expansion premium and theta sellers caught at compression
end — both transact for mandate/structural reasons. Falsifiable: across ≥30 triggered
events, post-cost mean P&L of the pre-registered structure ≤ 0, or indistinguishable from
unconditioned same-structure entries, falsifies the edge.

## Deliverables
1. `sleeves/H3/squeeze_ultra/{spec.yaml, primary_model.py (score_frame), features.py,
   __init__.py, tests/}` per the v1 skeleton convention; registry line; backlog entry
   (family `system_primary`, RUNNABLE).
2. Charter v2 etching: `feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml`
   hash-pinned in `lock_manifest.txt` (LOCK-034 D5 procedure per the directory README).
3. Tests: component math vs hand-computed vectors; composed-score truncation invariance +
   planted-look-ahead; spec validates; registry/backlog wiring; a hermetic end-to-end on
   fixture bars producing a trigger frame the runner dedups correctly.
4. **One supervised smoke** (operator-run command documented in the PR body, NOT CI):
   `scripts/research/smoke_one_cycle.py` shape against the real lake for SPY only,
   discovery/OOS windows as configured — report n_events and the gate verdict VERBATIM in
   the PR body, whatever they are. An UNDERPOWERED or FAIL verdict is an acceptable,
   informative outcome (LOCK-031 precedent); a suspicious ADVANCE gets flagged for Board
   scrutiny, not celebrated.
5. PROGRESS.md dated section.

## Acceptance criteria
All CI green; truncation suite green over the composed score; etching hash-pinned;
regression: zero change to any non-squeeze path. PR body carries the smoke numbers and
states this PR is the TEMPLATE for SYS-WIRES-044 (needs QuantPivots M/Q from #151) and
SYS-RAF-045.

**Out of scope:** threshold gridding, short-side variant, meta-labeler training, options
conditioning (Phase 4), Weekly-Wires/RAF (next PRs), mining, dashboard.

**End of PR-SYS-SQUEEZE-043 handoff.**
