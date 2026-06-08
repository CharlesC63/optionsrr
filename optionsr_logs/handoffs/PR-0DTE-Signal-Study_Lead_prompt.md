# PR-0DTE-Signal-Study — pre-registered SPX 0DTE scalp study (Tier-H historical + Tier-F forward registration)

**Branch:** `feat/0dte-signal-study`
**Run AFTER PR #109 merges** (verify `gh pr view 109` shows MERGED; branch off updated `main`).
**THIS IS THESIS WORK** — the first predictive work of the 0DTE track. Everything before
(#105–#109) built instruments and data. The full rigor machinery applies: pre-registration
before results, honest N, bounded grids, DSR at the true trial count, no iterate-until-pass.
**A FAIL verdict is an acceptable, reportable outcome.** Do not widen any grid after seeing
results.

## Operator requirements (binding, recorded 2026-06-04)

- **SPX 0DTE only** (SPXW PM-settled). Underlying series: **I:SPX 1m/5m** via
  `load_intraday("I:SPX", res, source="auto")` (≥2y on disk, dups=0). The SPY×10 proxy is
  PROHIBITED for level-anchored work (fallback-only elsewhere).
- **Scalps:** typical hold 5–10 min, hard max 30–60 → **hold grid {5, 10, 15, 30, 60} min**.
- **Both structure families:** directional (long option; debit vertical) AND premium-selling
  (credit vertical; iron fly). Strike selection rules are FIXED in the pre-registration
  (e.g., directional = first OTM strike; credit short strike = nearest 25Δ from the
  prior-EOD smile; widths fixed). No strike-rule search.
- **Time-of-day windows (pre-registered):** OPEN 09:30–10:15 · MIDDAY 10:15–14:00 ·
  CHARM 14:00–15:30 · **POWER 15:30–16:00** (operator amendment: late session is tradeable
  and must be tested as its own window — see `docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md`).
- **Options data: ORATS ONLY** (operator FINAL ruling 2026-06-04, supersedes all earlier
  notes). Option PnL = `optionsr.sims.zero_dte_pricer` frozen-prior-EOD-smile BSM reprice
  with **documented error bands** (day-1 calibration: abs mean ≈5.98 / ATM ≈7.57 SPX pts) —
  never presented as measured fills.

## Two evaluation tiers (data reality — do not blur them)

- **Tier-H (historical, claims allowed):** the 21 bar-indicator families below on 2y of
  I:SPX minute bars + ORATS EOD smiles. This is the backtest.
- **Tier-F (forward, NO historical claims):** flow/GEX/charm/dark-pool features (UW
  greek-flow, GEX-by-strike, tide, dark-pool levels, charm zones). The capture store
  started 2026-06-04 — there is no history. These are REGISTERED now (exact feature
  definitions frozen) and evaluated only on accruing capture + the paper protocol.
  Evidence grades from the research doc: signed delta flow = Tier-A mechanism (primary
  forward family); GEX regime = conditioning; flip-cross/max-pain = exploratory-labelled.

## Families (Tier-H: one canonical trigger per indicator — no trigger search)

All **13 `tos`** indicators (intraday branches; canonical/intraday presets only) and all
**8 `tsp`** bar indicators. One pre-registered long trigger + its mirror short trigger per
indicator, derived from each indicator's primary documented signal (e.g., Squeeze fire,
RAF fire, TM signal cross, Turtle breakout state change, MAEC state transition, Gann swing
flip, KDE level touch-reject, Harmonic pattern_code fire with direction, MA-lines stack
state change, Daily/Quant pivot break, HOLB/LOHB trigger, 10x bar, HiLo cross, Sam Cloud
cross, Momentum Continuation/Reversal fires, Chande Donchian break, Swing-Levels causal
break, TMS cross). The EXACT table is written in the pre-registration (Task 1) BEFORE any
backtest runs. Parameters: canonical defaults + documented intraday presets ONLY
(`SqueezeUltraParams.intraday()` etc.). Exits: (a) time-stop at the hold tier; (b) one
level-invalidation stop (entry-bar extreme breach) — exactly these two policies.

## Tasks (in order)

0. **Preflight:** verify #109 data inventory (store row counts vs the decision record);
   check `data/cemetery.parquet` for dead hypotheses overlapping this design (report any);
   read `docs/zero_dte/FLOW_SERVICES_RESEARCH_2026-06-04.md` §3/§6 and
   `OptionsRR_CLAUDE_MANUAL.md` §5 (locked AFML params).
1. **PRE-REGISTRATION COMMIT (the audit anchor).** Write
   `optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`: the full trigger
   table (21 indicators × long/short), windows, hold grid, structures + strike rules,
   exits, cost model spec, Stage-A pass rule, the four-metric advancement gate, kill
   criteria, Tier-F registered feature definitions, and the **TOTAL trial count
   N_study** (every Stage-A cell counts; Stage-B counts again). Update the trial
   manifest. **Commit this file BEFORE writing any backtest code** (separate commit —
   the timestamp separation is the pre-registration proof).
2. **Cost model (mandatory, spread-crossing):** per-trade cost = crossed half-spread by
   moneyness × time-of-day bucket, measured from the captured ORATS/UW chain snapshots
   (recent days), applied to all historical fills + a slippage floor; pricer error bands
   propagated to PnL intervals. All results NET. Hermetic tests.
3. **Stage-A underlying screen (CPCV per locked params):** for each (trigger × window):
   event count, directional hit rate, **path-IC** on I:SPX forward returns over the hold
   grid. Apply the pre-registered Stage-A pass rule (declared in Task 1; e.g., path-IC
   ≥ 0.04 with a minimum event count). Screens COUNT toward N_study.
4. **Stage-B option PnL (passers only):** frozen-smile pricer + Task-2 costs; both
   structure families; per (passer × structure × hold × window). **Advancement gate =
   four-metric ship rule** (AUC ≥ 0.55 where classification applies, path-IC ≥ 0.04,
   **DSR > 0.95 deflated at FULL N_study**, Sharpe > 1.0 net). Report EVERY cell — no
   cherry-picking; CIs with pricer error bands.
5. **Results record:** `ZERO_DTE_SIGNAL_STUDY_RESULTS_<date>.md` — SURVIVORS and FAILS,
   all cells, negative results appended to `data/cemetery.parquet`. PROGRESS + MASTER_LOG.
   **No charter/LOCK/registry/`lock_manifest.txt` mutation; survivors do NOT auto-advance**
   — advancement is a separate operator decision gated on the forward paper protocol.
6. **Tier-F forward harness:** implement the registered flow/GEX/charm feature
   computations against the capture store + UW greek-flow endpoints as a scoring harness
   (no historical claims; output = daily forward scorecards the paper protocol consumes).

## Hard constraints
- Options = ORATS only (final). `ORATS_BASE_URL` untouched; bounded ORATS hist pulls
  (2y SPX dte≤1 EOD strikes) with on-disk caching. `ib_async` only.
- n_trials honesty: every evaluated cell counts; no post-hoc grid widening; one
  pre-result spec correction maximum, documented, before any Stage-B run.
- No Claude trailers; "advancement gate" terminology; deterministic seeds; 9/9 CI green;
  hermetic tests for harness components (no network in tests).

## Done means
Branch pushed, PR vs `main`, 9/9 CI green: pre-registration committed BEFORE results
(verifiable in git history); cost model tested; Stage-A + Stage-B complete with every cell
reported at honest N; results record + cemetery updated; Tier-F harness producing forward
scorecards; logs updated; awaiting operator review. **Deliverable: an honest SURVIVORS/
FAILS verdict on the 21-indicator 0DTE scalp design — the input to the discretionary
playbook, the ThinkScript ports, and any future `_0DTE` sleeve advancement.**

---
*Origin: operator scalp requirements + "both structures" + POWER-window amendment +
"options always ORATS" final ruling (2026-06-04); data foundation #106/#108/#109;
evidence grades from FLOW_SERVICES_RESEARCH_2026-06-04.*
