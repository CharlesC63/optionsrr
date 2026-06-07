# LOCK-027 — Validation-stack recalibration (false-negative remediation)

**Date:** 2026-06-07
**Lock ID:** LOCK-027
**Status:** ACTIVE
**Tagline (commit):** `LOCK-023 charter amendment per decision record`
**Scope:** the OptionsRR validation machinery — the Stage-A screen and Stage-B
advancement gate of the 0DTE study engine (`src/optionsr/sims/zero_dte_study/`),
the canonical gate helper `src/optionsr/lib/afml/gates.py`, manual §5, and the
discretionary paper protocol. It does **not** re-run, re-test, or re-adjudicate
any study; it fixes the instrument. The re-adjudication campaign is a separate
pre-registered handoff (`PR-NearMiss-OOS-Readjudication`) that runs only after
this merges.
**Basis:** `optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`
— three independent oversight audits (statistical methodology / data hygiene /
execution semantics, ~460k tokens, repo untouched). Headline: **the engine is
bit-for-bit correct and the data is clean, but the gates were structurally
miscalibrated toward false negatives**, plus two corrupt I:SPX sessions and four
anti-conservative conventions.
**Authority:** operator-authorized 2026-06-07 — "make sure our backtesting and
forwardtesting and overall strategy validation … is 100% accurate and robust so
we are not getting false negatives."
**Methodology basis:** AFML §§8, 11.4, 12, 14.2; Bailey & López de Prado (2014)
"The Deflated Sharpe Ratio"; Bailey, Borwein, López de Prado & Zhu (2014)
"Pseudo-Mathematics and Financial Charlatanism"; Benjamini & Hochberg (1995)
"Controlling the False Discovery Rate"; Newey & West (1987) HAC estimator;
Wilson (1927) score interval.

---

## Decision

The validation instrument is recalibrated in seven ways. Every parameter is
**pre-registered here** before any future run uses it. The four-metric ship rule
for **live advancement is unchanged** (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95,
net Sharpe > 1.0); it simply now requires adequate power (n ≥ minBTL) before it
may render FAIL, and reads honest (non-inflated) inputs. What does **not** change:
prereg-first, bounded grids, the cemetery, FAIL-is-an-answer, manifest
accounting, and the OOS quarantine discipline (#113 is the model).

### §1 — Stage-A screen for event/crossing triggers (remediates Audit Finding 2 + 3.2)

The all-bars **path-IC ≥ 0.04 arm is DEMOTED to a reported diagnostic** (the
column stays, the gate is removed). The audit's highest-confidence false-negative
mechanism: `stage_a.py` computed path-IC over ALL in-window bars while strategies
fire on crossings (1.4–10 % of bars); a signal with perfect event-level
correlation but no off-event information produces all-bars IC ≈ 0.000 ± 0.005 —
the 0.04 bar sat ~8 noise-SDs out of reach. 12 of 13 full-grid-Bonferroni-
significant cells across both 0DTE studies were killed **solely** by this arm.

The replacement Stage-A screen requires **all three**:

(a) **One-sided binomial vs the in-window drift null.** The null success
probability is the **unconditional** `P(fwd_return > 0)` over the SAME
`(frame, window, hold)` population (the same bars over which path-IC is computed),
direction-matched (a short cell's null is `P(signed_return > 0)` on the
sign-flipped population). Computed once per `(frame, window, hold)` and reported
in a `drift_null` column. The legacy-against-0.5 p-value is retained as
`binom_p_vs_half`. Remediates Finding 3.2: a 0.5 null in a 0.53–0.54 drift tape
is anti-conservative (MomCont's p 0.002 → 0.029 under the drift null).

(b) **Minimum economic effect:** `mean_net ≥ 1.0 bp/event` **AND** `t-stat ≥ 2`,
where the t-stat is **cluster-robust** — a Newey-West (Bartlett-kernel) HAC
standard error on the per-event net series with lag = the maximum number of
events whose hold windows overlap (the overlapping-label autocorrelation
horizon). A statistically significant but economically trivial cell does not pass.

(c) **BH-FDR q = 0.10** (Benjamini-Hochberg step-up) applied to the drift-null
binomial p-values **across the whole study grid**. This is the family-wise
discovery control for the screen; a cell "passes the binomial" iff its drift-null
p-value survives BH at q = 0.10.

`n_events ≥ 30` is unchanged. The conjunction is
`n ≥ 30 AND economic_effect AND BH-FDR-survival`.

### §2 — Stage-B / advancement gate: power-gated, no NaN auto-FAIL (remediates Finding 1)

The four-metric ship rule (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net
Sharpe > 1.0) is **UNCHANGED for live advancement**, but is now evaluated **only
when `n_events ≥ minBTL`** (`lib/afml/minbtl.py`). The minBTL target is the
**gate's implied per-event Sharpe at the study's trial count**: equivalently,
`minBTL_events = false_strategy_min_backtest_length(n_trials = N_study,
target_annual_sharpe = ship_rule.post_cost_sharpe_min (1.0),
periods_per_year = events_per_year)`, with `events_per_year` measured on the
cell's own event series. (Algebraically this reduces to the honest statement
"required track-record span in years ≥ the selection-bias bracket(N)²"; at
N_study = 844 over a ~2-year window the bracket² ≈ 10 yr, so such a study is
**structurally underpowered** — exactly the audit's finding that the DSR > 0.95
gate at trial_count = 844 is a calibrated rejection machine requiring ann.
Sharpe 3.3–5.8 to pass at the n available.)

Below minBTL the verdict is **UNDERPOWERED** — reported, **no FAIL, no cemetery
row**; the cell may accrue events via paper/forward capture and be re-evaluated
when powered. This implements the manual §5 rule "a sleeve with MinBTL >
available history is not promotable" for the per-event-study case, where it was
previously silently converting UNDERPOWERED into FAIL.

**Rule-based constant-edge triggers** (the edge value is constant at fire bars —
7–10 of the 21 triggers) make AUC and path-IC undefined by construction (zero
edge variance among events). Those two legs are **N/A-by-design, declared per
cell** (`auc_na_by_design` / `path_ic_na_by_design`), and are treated as
satisfied — not `NaN → advanced=False`. Previously those families were auto-dead
at Stage-B regardless of PnL.

### §3 — Honest annualization (remediates Finding 3.1)

Per-event Sharpe is annualized by **√(events/year)** measured on the cell's own
event series, not √252. With 72–90 events/yr the legacy √252 inflated |Sharpe|
~1.78× (the celebrated discovery 2.11 was ~1.19 honest; OOS −0.64 was honestly
−0.34). The legacy column is **kept and renamed `sharpe_legacy252`** for
cross-study comparability. **All gates read the honest column.**

### §4 — Delta-1 stop semantics (remediates Finding 3.3)

The level-invalidation exit is renamed **`breach_close_exit`** — it is **not** a
stop order; it exits at the breach bar's CLOSE, capturing bounces a real stop
forfeits (the discovery cell 2.11 → 0.96 with a true stop-level fill). Delta-1
tables now report **both** `net_engine` (the old breach-close convention) and
`net_stopfill` (exit at `min(low[i], open[j])` on the breach bar for longs;
`max(high[i], open[j])` for shorts — i.e. filled at the stop level unless the bar
gapped through it). **Gates evaluate `net_stopfill`** (the conservative column).

### §5 — Paper-protocol kill rule (remediates Finding 5; supersedes the 2026-06-06 playbook rule)

The discretionary paper protocol's kill rule "hit-rate < 55 % OR cum net < 0 at
N ≥ 30" had an exact-binomial false-kill rate of 28.6 % one-shot on a TRUE 60 %
edge (~51 % if monitored continuously to N = 100). It is **superseded** by:

- **Kill iff the Wilson 80 % upper bound of hit-rate < 0.55**, evaluated
  **one-shot** at N = 50 **and** N = 100 (not continuously). False-kill on a true
  60 % edge ≈ 5.7 % at N = 50 — ~5× fewer false kills at modest cost.
- **Cum-net rule:** kill iff cumulative net < 0 **at N = 100** (not N = 30).

This is an operator/discretionary protocol change (paper trades are logged to
`data/paper/trades.csv`); the Wilson computation is provided by
`lib/afml/gates.py::wilson_score_interval` / `paper_protocol_kill` so the rule is
reproducible and single-sourced.

### §6 — Trial accounting (documentation only — no numeric change)

Restated for clarity, unchanged in value: the manifest count increments **+1 per
campaign**; DSR deflates at the **study-internal pre-registered cell count**.
Both are to be stated in every pre-registration. No statistic changes.

### §7 — Root cause + the single-source-gate rule (the LOCK-025 recurrence)

**Root cause, recorded explicitly.** LOCK-025 (2026-06-03) already fixed minBTL
enforcement (D6) and demoted a miscalibrated path-IC gate (D4) — but only at the
three production call-sites in its scope (`optionsr.promotion.gate`,
`optionsr.pipeline.ship_metrics`, the strategy-005 LOCK-018 gate). The 0DTE study
engine was written the **next day** (commits `6c5158a` / `379a716`, 2026-06-04),
hand-rolled its own gate from the **un-amended** manual §5 text, imported only the
low-level `deflated_sharpe` primitive, and thereby **re-created both failure
modes** the day after they were fixed.

**Binding rule:** **no module outside `lib/afml/` may hand-roll an
advancement/screen verdict.** The new canonical helper
`lib/afml/gates.py::stage_a_screen` / `stage_b_gate` (and the §1/§2 legs incl.
minBTL/UNDERPOWERED and N/A-by-design) encapsulates the LOCK-027 methodology; the
study engine **calls it**. A CI tripwire greps `src/optionsr/sims/**` for
hand-rolled gate literals (`> 0.95`, `>= 0.04`, `>= 0.55` in comparison context
outside `lib/afml/`) and fails with a pointer to this section — crude but
effective recurrence protection. **Manual §5 is amended in this same PR** so the
source of truth can never again lag the locked methodology.

---

## Public API (new — `lib/afml/gates.py`)

```python
# Family-wise / robustness primitives
def benjamini_hochberg(pvalues, q: float = 0.10) -> np.ndarray: ...      # bool reject mask
def drift_null_prob(fwd_returns) -> float: ...                          # unconditional P(fwd>0)
def newey_west_tstat(x, lag: int) -> float: ...                         # HAC(Bartlett) t of the mean
def wilson_score_interval(successes: int, n: int, confidence: float = 0.80) -> tuple[float, float]: ...
def paper_protocol_kill(hits: int, n: int, cum_net: float | None = None, *,
                        confidence: float = 0.80, hit_floor: float = 0.55) -> dict: ...

# Stage-A screen (LOCK-027 §1): per-cell stats + grid-level BH-FDR finalize
def stage_a_screen(*, signed_net, wins, n, drift_null, path_ic, nw_lag,
                   cost_per_event: float = 0.0) -> StageACellScreen: ...
def finalize_stage_a_grid(df: pd.DataFrame, *, q: float = 0.10) -> pd.DataFrame: ...

# Stage-B advancement gate (LOCK-027 §2/§3): minBTL/UNDERPOWERED, N/A-by-design,
# √(events/yr) annualization + legacy column, four-metric verdict.
def stage_b_gate(*, net_pnls, edges, event_times, n_study) -> StageBGateResult: ...

# Delta-1 OOS verdict (LOCK-027 §2/§3/§4): minBTL/UNDERPOWERED + binomial + net_stopfill.
def delta1_oos_verdict(*, net_stopfill, binom_p, event_times, n_trials) -> Delta1Verdict: ...
```

Constants are defined once in `gates.py` (`SHIP_AUC_MIN = 0.55`,
`SHIP_PATH_IC_MIN = 0.04`, `SHIP_DSR_MIN = 0.95`, `SHIP_SHARPE_MIN = 1.0`,
`STAGE_A_MIN_EVENTS = 30`, `STAGE_A_MIN_EFFECT_BPS = 1.0`,
`STAGE_A_MIN_TSTAT = 2.0`, `BH_FDR_Q = 0.10`). `gates.py` is typed (mypy-strict
is required only for `contracts.py`).

---

## Engine + data changes in this PR (machinery only — no study verdict changes)

1. `sims/zero_dte_study/stage_a.py` — drift_null per `(window, hold)`; binomial
   vs drift null (`binom_p_vs_half` retained); BH-FDR pass flag; path-IC demoted
   to `path_ic` diagnostic column; cluster-robust t on mean net; screen routed
   through `gates.stage_a_screen` / `finalize_stage_a_grid`.
2. `sims/zero_dte_study/stage_b.py` + `oos_trial.py` — minBTL/UNDERPOWERED path;
   N/A-by-design AUC/IC for constant-edge cells; √(events/yr) annualization +
   `sharpe_legacy252`; verdicts routed through `gates.stage_b_gate` /
   `gates.delta1_oos_verdict`.
3. `sims/zero_dte_study/confluence.py` — I:SPX staleness guard (skip events whose
   entry/exit label is > 5 min stale; `n_skipped_stale` reported);
   `breach_close_exit` rename + `net_stopfill`; `is_half_day` tag; POWER
   session-last-bar exclusion (`fwd ≡ 0` artifact, count reported); the loader
   coverage assertion (SPY ≥ 380 1m RTH bars but I:SPX/1m < 300 ⇒ loud warning).
4. Data repair — re-ingest I:SPX 1m for **2024-08-22** and **2025-09-09**; if the
   Massive feed still serves the gaps, document them as feed-permanent in the
   store README and rely on the staleness guard. Integrity report either way.

The old studies' numbers (#110, #112, #113) **STAND as recorded**; the audit is
the reinterpretation layer. No historical results / prereg / decision records are
edited. ORATS untouched; `ORATS_BASE_URL` untouched; `ib_async` only.

---

## Cross-references

- Audit: `optionsr_logs/audits/VALIDATION_FALSE_NEGATIVE_AUDIT_2026-06-07.md`
- LOCK-025 (the partial fix this completes): `LOCK-025_phase0_gate_hardening.md`
- LOCK-008 / LOCK-011 (honest trial-manifest N feeding DSR + minBTL)
- Manual §5 (amended in this PR): `docs/manual/OptionsRR_CLAUDE_MANUAL.md`
- Follow-on (separate, after this merges): `PR-NearMiss-OOS-Readjudication`

## Conditions (revoke / amend if)

- A real per-fold OOS-prediction attribution exists → path-IC may be re-promoted
  from diagnostic to a true per-path blocking hurdle (mirrors LOCK-025 D4).
- A future study supplies a credible per-event cost series at Stage-A → the §1(b)
  economic-effect leg evaluates `mean_net` net of that cost (default 0.0 cost is
  the gross-of-cost index-screen floor; the 1 bp bar is the minimum-effect guard).
- Adoption of a newer Sharpe-inference standard supersedes the DSR/minBTL basis.

## Signatures (Group C Governance Board)

Not a promotion PR (no `models/registry.yaml` change, no sleeve advancement —
machinery only). Board review optional; operator merge governs.
