# PR-StructuralLevels-Study — pre-registered first-touch level-interaction study (campaign #5; first campaign of the mechanism-first track)

**Branch:** `feat/structural-levels-study`
**Run order:** ONLY after `PR-NearMiss-OOS-Readjudication` completes (one campaign at
a time). **THESIS work. Prereg-first. FAIL is an acceptable, reportable outcome.**
**Charter:** `docs/zero_dte/EDGE_RESEARCH_CHARTER.md` (commit it with this PR if the
oversight layer's copy is untracked; READ-ONLY content).

## Mechanism statement (copy into the prereg verbatim, §0)

Price interacts non-randomly with structural reference levels — prices where actual
transactions clustered or that anchor trader behavior (prior-day high/low/close,
opening-range bounds, intraday VWAP, whole-dollar marks). Resting limit orders and
protective stops cluster at these levels; anchored traders supply liquidity on first
approach. Prediction: the FIRST touch of such a level produces directionally biased
forward returns — bounce (price rejects the level) or break (stop-driven
continuation after a close beyond it) — distinguishable from the in-window drift
base rate. Losing side: stopped-out holders and late breakout chasers, who transact
for risk-management reasons and therefore keep transacting. Persistence: anchoring
and stop placement are behavioral/mandatory, not arbitrageable away at 5–60 min
horizons after costs. Validated cousin: KDE-support OPEN long (the sole survivor of
1,160 indicator cells) is a transaction-density instance of this same mechanism.

## Task 0 — cemetery + preflight

Cemetery check (`data/cemetery.parquet`): no level-interaction family present
(current rows: KDE option-structure ×4, MomCont delta-1 ×2 — different hypotheses;
record the distinction). Verify #115 merged and `lib/afml/gates.py` is the gate
path (the no-handrolled-gates tripwire must stay green).

## Task 1 — PREREG COMMIT FIRST

`ZERO_DTE_STRUCTURAL_LEVELS_PREREG_<date>.md` BEFORE any engine code. Contents:
mechanism statement (§0 above), the frozen grid (below), windows, gates, kill
rules, **N_study5 = exact cell count of the frozen grid**, trial accounting
(manifest +1; DSR/FDR at study-internal N), one-pre-result-spec-correction budget,
declared exclusions: no options pricing (delta-1 SPY only; ORATS untouched), no
AUC (rule-based), all-bars path-IC reported as diagnostic only (LOCK-027).

### Frozen grid (every cell counted; no additions without spec-correction budget)

- **Data:** SPY 1m, Massive store. **Discovery window 2017-01-03 → 2023-12-29.
  Confirmation OOS window 2024-01-02 → 2026-06-03** (disjoint; survivors only;
  assert in code that no OOS bar enters discovery frames and vice versa).
- **Levels L (7), all causal:** `prior_day_high`, `prior_day_low`,
  `prior_day_close` (completed prior RTH session); `or30_high`, `or30_low`
  (09:30–10:00 ET opening range, valid only after 10:00); `vwap` (expanding
  intraday RTH VWAP); `whole_dollar` (nearest $1 SPY mark ≈ 10 SPX pts).
- **Interaction event:** FIRST touch per (session, level, approach side). Touch =
  bar low ≤ level ≤ bar high. Approach side = sign of (close[i−1] − level).
  Re-touches excluded. OR levels cannot fire before formation; VWAP touches
  before 10:00 excluded (warm-up).
- **Response R (2):** `bounce` — enter at the touch bar's close, direction AWAY
  from the level (touch from above ⇒ long off support-style touch… direction =
  approach side); `break` — first CLOSE beyond the level after a touch, enter at
  that close, direction THROUGH the level. One event may spawn at most one bounce
  and one break candidate; both recorded, independent cells.
- **Frames (2):** 5m, 15m (resampled via the audited `resample_ohlcv_1m` rule).
- **Windows (2):** OPEN (09:30–10:15 ET), MIDDAY (10:15–14:00 ET). POWER excluded
  (audit Finding 4); CHARM deferred to a follow-up prereg if the mechanism
  confirms.
- **Holds (3):** 10 / 30 / 60 min nominal → bars per frame; flag degenerate
  collapses per the established convention.
- **Exits:** time stop at hold + the engine's breach-close invalidation
  (entry-bar extreme), both `net_engine` and `net_stopfill` reported, **gates on
  `net_stopfill`**. Level-anchored stops are a future exit-policy study — NOT in
  this grid.
- **Costs:** delta-1 SPY, 2 × $0.01 per round trip (the #113 convention).
- **Grid size:** 7 × 2 × 2 × 2 × 3 = **168 cells** (approach side pools within a
  cell; direction is event-determined, so cells mix longs/shorts — the directional
  hit-rate is "moved in predicted direction," and the drift null is applied
  per-event-direction, i.e. each event's null is the in-window base rate of its
  own predicted direction).

### Gates (all via `lib/afml/gates.py`; no hand-rolled comparisons)

Stage-A per cell (discovery window): n ≥ 30 else UNDERPOWERED; cluster-robust
one-sided binomial vs the direction-matched drift null; mean `net_stopfill` ≥ 1bp
with t ≥ 2; BH-FDR q = 0.10 across the 168 cells. Stage-B (survivors): honest
√(events/yr) Sharpe > 1.0 AND DSR(trial_count=168) > 0.95 **only at n ≥ minBTL**,
else STAGE-A-CONFIRMED/UNDERPOWERED-FOR-ADVANCEMENT. **OOS confirmation (all
Stage-A survivors, regardless of Stage-B):** on 2024-01-02 → 2026-06-03, per-cell
drift-null binomial p < 0.05 AND mean `net_stopfill` > 0 with t ≥ 2. SURVIVE both
⇒ playbook appendix + Wilson paper protocol (N=50). FAIL ⇒ cemetery row per cell.

## Task 2 — engine (`src/optionsr/sims/zero_dte_study/levels.py`)

New event builder only; reuse the audited machinery (resampler, forward returns,
excursions, delta-1 tables, gates). Causality is the whole game: levels computed
strictly from completed bars/sessions; truncation-invariance tests BLOCKING.

## Task 3 — tests (hermetic)

Synthetic-session fixtures with hand-placed touches (first-touch-only assertion;
approach-side correctness; OR formation timing; VWAP warm-up exclusion;
whole-dollar nearest-mark tie behavior frozen and tested); bounce-vs-break event
spawning; discovery/OOS quarantine assertions both directions; truncation
invariance across every level type; gates called via lib (tripwire green).

## Task 4 — run + record

Discovery run → Stage-A CSV; survivors → Stage-B + OOS run → results decision
record (verdict either way, per cell); cemetery on FAIL; **trial manifest +1**
(`X-Trial-Logged-By: log_trial.py` trailer); PROGRESS/MASTER_LOG.

## Hard constraints

No options pricing; ORATS + `ORATS_BASE_URL` untouched; no parameter sweeps beyond
the frozen grid (touch ε, OR span 30m, whole-dollar spacing are FROZEN — varying
them is a new prereg); `ib_async` only; no Claude trailers; "advancement gate"
terminology; deterministic; hermetic tests; 9/9 CI green; root CLAUDE.md untouched.

## Done means

Prereg committed before engine (git-order proof); 168 cells reported at honest
N_study5; OOS confirmation run for every Stage-A survivor; verdicts + cemetery +
manifest + logs recorded; PR vs `main` 9/9 green; awaiting operator review.

---
*Origin: operator 2026-06-08 — "I want to start fresh with edge research rather
than a amalgamation of tos indicators" + approval of the levels-first
recommendation. First campaign under the mechanism-first charter.*
