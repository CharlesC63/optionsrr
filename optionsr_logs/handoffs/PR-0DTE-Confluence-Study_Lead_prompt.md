# PR-0DTE-Confluence-Study — pre-registered SPY-signal confluence study (3m/5m/15m) + MomentumContinuation completion

**Branch:** `feat/0dte-confluence-study`
**Run AFTER PR #111 merges** (verify; branch off updated `main`).
**THESIS work — second campaign of the 0DTE track.** Same rigor as study 1
(`ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md` pattern): pre-registration committed
BEFORE any engine code, bounded grid, every cell counted, DSR deflated at the full
study-internal N, **FAIL is an acceptable outcome**, no widening after results.

## Operator intent (recorded 2026-06-05)

1. **MomentumContinuation was untestable in study 1** (the I:SPX index series carries
   volume = 0; the trigger is volume-gated). Complete it on **SPY** bars, where price and
   volume come from the same traded instrument — no hybrid series.
2. **"When I trade discretionary, I combine the indicators."** Study 1 tested each
   indicator alone. This study tests pre-registered COMBINATION rules — confluence votes —
   because that is how the operator actually decides.
3. **Timeframes: 3m, 5m, 15m** (operator request). 3m and 15m are resampled from the
   Massive SPY 1m store (pin the exact resample rule in the prereg: bar-start labels,
   RTH-only, same convention as the native store).

## Why votes, not free combinations (binding)

2^21 indicator subsets is unfalsifiable garbage. The combination hypothesis is expressed
as TWO frozen composites over the SAME 21 canonical signed edges from study 1's trigger
table (recompute on SPY; parameters canonical, zero tuning):

- **C1 — single-TF confluence:** at each bar, `net_vote = Σ sign(edge_i)` over indicators
  with a defined edge. LONG fires when `net_vote >= +K`, SHORT when `<= -K`, **K = 5,
  fixed** (declared here, never swept).
- **C2 — multi-timeframe alignment** (the operator's actual process): entry on the fast
  TF (3m or 5m) when its `net_vote >= +K` AND the 15m `net_vote` agrees in sign (mirror
  for shorts). K = 5 on the entry TF; 15m agreement = sign only.

Both are RULE-BASED (no fitting) — the LOCK-017 ≤5-feature primary-model cap is not
implicated (nothing is trained); document this in the prereg.

## Stage-A grid (every cell counted)

| Family | Cells |
|---|---|
| C1 confluence: 3 TFs × {long,short} × 4 windows (OPEN/MIDDAY/CHARM/POWER) × 5 holds {5,10,15,30,60m} | 120 |
| C2 MTF-aligned: 2 entry TFs (3m, 5m) × 2 × 4 × 5 | 80 |
| M MomentumContinuation singles on SPY: 3 TFs × 2 × 4 × 5 | 120 |
| **Total Stage-A** | **320** |

Signals and forward returns BOTH on SPY (single instrument, no basis games). Same-session
return truncation; same Stage-A pass rule as study 1 (path-IC ≥ 0.04 AND n ≥ 30 AND
one-sided binomial p < 0.05); CPCV(6,2,0.01) fold-stability reporting. **N_study2 =
320 + 2·P** (P = Stage-A passers), the binding DSR deflation count.

## Stage-B (passers only)

Map each passer to **SPX 0DTE option structures** exactly as the operator trades it:
signal timed on SPY, executed as SPXW debit vertical + credit vertical (study-1 strike
rules) at the same timestamp using I:SPX 1m for spot and the frozen prior-EOD ORATS smile
(bounded, cached pulls) + the existing spread-crossing cost model. Four-metric gate, DSR
at the full N_study2. Report every cell with pricer error bands. **Additionally report
(informational, NOT a gate) the delta-1 expression**: per-event SPY net return after a
1-tick-equivalent cost — this quantifies the playbook's "delta-1 preserves the edge"
guidance with real numbers either way.

## Tasks (in order)

0. Preflight: verify #111 merged; cemetery check (4 `_0DTE` rows exist — this design is
   composites + a previously-untested indicator on a different series, not a re-litigation;
   record the distinction); verify SPY 1m store depth; pin the 1m→3m/15m resample rule.
1. **PRE-REGISTRATION COMMIT FIRST** — `ZERO_DTE_CONFLUENCE_STUDY_PREREG_<date>.md`: the
   composite definitions (K=5 frozen), grids, pass rules, Stage-B mapping, N accounting,
   kill criteria, the one-spec-correction allowance; commit BEFORE any engine code.
2. Engine: resampler (tested against hand-built bars) + SPY trigger/edge recompute
   (reuse `zero_dte_study.triggers`; MomentumContinuation now fires — smoke its event
   counts) + composite vote builder (hermetic tests: hand-computed votes on synthetic
   edges) + Stage-A runner (reuse `stage_a.py` machinery, parameterised by frame).
3. Stage-A real run (all 320 cells) → Stage-B on passers (+ the informational delta-1
   table). No widening; one pre-result spec correction max, documented.
4. Results record + cemetery for FAILs + trial manifest +1 (X-Trial-Logged-By trailer) +
   PROGRESS/MASTER_LOG. SURVIVORS feed the playbook (a quantified confluence gate) and,
   only via the paper protocol + operator decision, anything further.

## Hard constraints
Options = ORATS only; `ORATS_BASE_URL` untouched; `ib_async` only; no Claude trailers;
"advancement gate" terminology; deterministic seeds; hermetic tests (no network);
9/9 CI green; daily trend-direction family stays closed (this is intraday 0DTE).

## Done means
Prereg committed before engine (git-order proof); 320 Stage-A cells + Stage-B all
reported at honest N; MomentumContinuation has a real verdict; the confluence hypothesis
has a real verdict; delta-1 table included; records/logs/cemetery/manifest updated;
PR vs `main` 9/9 green; awaiting operator review. **A FAIL is a publishable answer.**

---
*Origin: operator 2026-06-05 — "momentum continuation does not work on spx. can we try
spy. when I trade discretionary, I combine the indicators to make a decision. can we try
again using 3min, 5min, 15min timeframe." Builds on study 1
(`ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md`) and the #109 SPY 1m store.*
