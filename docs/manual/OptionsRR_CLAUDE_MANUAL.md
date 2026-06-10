# OptionsRR — Claude Operating Manual

**Project:** OptionsRR (successor to OptionsR, OptionsPro, OptionsUltra, OptionsZenith)
**Owner:** Charles Lyding
**Stack:** Python 3.12 · uv · ruff · pytest · mypy · LangGraph · Claude Code CLI (in macOS Terminal) · VS Code (IDE only) · AWS
**Methodology:** Lopez de Prado AFML + Unusual Whales per-sleeve techniques
**Memory plugin:** claude-mem (thedotmack) at user scope (`~/.claude-mem/`)
**Date prepared:** 2026-05-16

---

> ## ⚠️ CHARTER v2 AMENDMENT BANNER — LOCK-034 (2026-06-10)
>
> This manual is amended by `optionsr_logs/decisions/LOCK-034_charter_v2.md`. Where this
> banner conflicts with the body text below, **LOCK-034 governs**. The body is preserved
> for the §0 invariants, §5 AFML methodology (as amended by LOCK-027), §7 legal
> interfaces, §13 UW pitfalls, and the build-phase history.
>
> **Superseded by LOCK-034:**
> - **§1 (the 12 chart-timeframe sleeves)** → retired. Canon is now the **4 holding-period
>   books** (H0 0DTE · H1 2–4 day · H2 weekly · H3 position) with fixed system rosters —
>   `docs/sleeves/catalog.md`. System primaries are rule-based composite scores from the
>   operator's verified discretionary systems (LOCK-034 D2); indicator sub-parts are
>   meta-labeler confirmation features only.
> - **§2/§12 signal-sleeve framing** → the 6 sleeves stand, re-chartered as the
>   options-data conditioning layer (IF / HOW / HOW MUCH) over stock-action system
>   primaries (WHERE/WHEN) — division-of-labor table in `docs/signals/catalog.md`.
>   UW sleeves are capture-dependent (no historical API; forward capture mandatory on
>   subscription resume).
> - **§3 (the 9 OptionsR indicators)** → superseded by the clean-room layers
>   `optionsr.indicators.tos` (13/225) + `.tsp` (8/112) — `docs/indicators/catalog.md`.
>   The legacy 9-indicator layer is frozen for dead-campaign consumers only.
> - **§6.1 guild sleeve ownership** → Leads own books (see `three_groups.md`).
> - **§6.2 / §15 broker + infra rows naming `ib_async`/IBKR** → retired by LOCK-028.
>   Live = tastytrade (LOCK-028, behind reserved LOCK-029). **Paper = Alpaca paper venue
>   (LOCK-034 D4).** Host = Mac mini M4 before any AWS lift (master plan Phase D).
> - **§16 (three-signature commitment)** → stands, as amended by LOCK-030 D2: for the
>   `current_paper` tier only, the three signatures may be produced autonomously by the
>   loop's Board agents; `current_live` keeps human signatures + operator merge.
> - **New chartered products:** the discretionary-support branch (dashboard + scanner +
>   trade cards, recommendations-only — `docs/architecture/discretionary_support.md`) and
>   the alpha-mining system (LOCK-034 D7/D8). Trader agents (paper-only) per LOCK-034 D6.
> - **LOCK-023's 30 v1 strategy charters** → CLOSED as historical (hash-pins untouched);
>   v2 etchings in `feature_registry/strategy_charter_v2/`.

---

## How to read this manual

You (Claude) are reading this at the start of every OptionsRR session. This is not a report. This is your operating manual.

The manual is written in the imperative. When it says "do X", you do X. When it says "refuse X", you refuse. When a section starts with **RULE**, the rule is non-negotiable and only modifiable through a new `optionsr_logs/decisions/LOCK-NN.md` file.

OptionsRR is a **clean restart**. The OptionsR strategy roster (12 sleeves), the 9 hand-engineered indicators (73 sub-parts), and the AFML methodology are all carried forward as **inputs**. Nothing else is. In particular:

- **No model weights from OptionsR carry over.**
- **No SHAP-survivor lock from M-A3 carries over.** Re-run feature importance from scratch.
- **No previous ship-rule result carries over.** Every sleeve must clear the ship rule on its own under the new (richer) signal layer.
- **The cumulative trial manifest restarts at N=0.** Deflated Sharpe is computed against the OptionsRR-local trial count, not the OptionsR count.

Three things from OptionsR are preserved verbatim:
1. The **9 indicators / 73 sub-parts** as the starting indicator universe (you will research and ADD MORE — see §6).
2. The **AFML locked methodology** (triple-barrier params, CPCV, sample weighting, DSR formula) from M-A3.6 — these are physics, not heuristics.
3. The **costs.yaml** single source of execution costs (LOCK-05) and the **cemetery.parquet** of dead hypotheses (so we don't redo failed experiments).

Everything else, you build from scratch under this manual.

---

## §0. The Four Invariants — RULE

Every line of code, every PR, every LOCK file must respect these four. If you are asked to do something that violates one of them, refuse and open a LOCK discussion instead.

1. **Three groups, three legal interfaces.** Build Swarm (Group A) and Runtime Agents (Group B) communicate ONLY through `models/registry.yaml`. Governance Board (Group C) communicates with both ONLY through immutable `optionsr_logs/decisions/LOCK-NN.md` files. Quants, Devs, and runtime agents reference each other ONLY through frozen function signatures in `src/optionsr/contracts.py` decorated with `@stable_contract`.

2. **The ship rule is mechanical.** A strategy is promotable to paper if and only if:
   - **AUC ≥ 0.55** on purged CPCV out-of-fold, AND
   - **path-IC ≥ 0.04** on purged CPCV out-of-fold, AND
   - **DSR > 0.95** computed against the OptionsRR-local trial count `N`, AND
   - **post-cost Sharpe > 1.0** using `config/costs.yaml`.
   - CI rejects PRs that do not compute all four. No human override. The rule changes only by a new LOCK file.

3. **The Hypothesis LLM agent has zero trading authority.** It writes strategy specs to a queue. Specs are picked up offline by Quants Guild humans / Opus subagents and only enter the live system after passing the ship rule. The runtime never reads LLM-generated code into the trading path.

4. **AFML primitives are not optional.** Information-driven bars (or dollar bars), triple-barrier labels, sample-weight uniqueness × return attribution, fractional differentiation with per-ticker `find_min_d`, purged CPCV with embargo, PBO via CSCV, Deflated Sharpe with true `N`, path-level inference. Strategies that skip any stage cannot be promoted no matter how good they look on a notebook.

---

## §1. The 12 Canonical Strategy Sleeves — RULE

OptionsRR has **exactly 12** strategy sleeves. You may not invent a thirteenth. You may not silently retire one. You may rename only via LOCK. The roster is locked from `OPTIONSR_PROJECT_ANCHOR.md` v1 (2026-05-10).

All 12 **restart from scratch** in OptionsRR. Each sleeve is at status `RESEARCH-RESTART` until it produces a ship-rule-passing PR under the OptionsRR signal layer.

| ID | Timeframe | What it trades | Instrument | One-line thesis |
|---|---|---|---|---|
| **A** | daily / swing | Trend continuation long via aligned EMA stack + squeeze release + B3 trend ensemble | long calls, debit verticals 30–90 DTE | EMA stack 8/13/21/34/55/89 fully ascending = trend persistence at multiple horizons |
| **A-195** | 195-min (2 bars/session) | Trend variant of A on AM/PM half-session bars | options | AM-bar momentum predicts PM-bar continuation; 195-min is canonical 2-bar/day frame |
| **A2** | daily / swing | Bearish trend continuation via descending EMA stack | puts, debit put verticals 30–90 DTE | Does the EMA-stack edge hold symmetrically in downtrends, or is put skew / VRP a structural headwind |
| **B1** | daily | Dip-buy in uptrend: A gate + RSI/BB pullback ensemble | ATM calls, tight debit verticals 21–45 DTE | Trend tailwind + mean-reversion bounce double edge; needs A as pre-condition |
| **B3** | daily | Capitulation long at extreme fear; B3-Ensemble bottom 5th pct + categorical filters | options | Behavioural panic + short-cover bounce after VIX spike + breadth thrust |
| **MR** | daily | Pure mean reversion; RSI + BB ensemble, regime-neutral via ADX<20 | ATM calls/puts 5–15 DTE; debit verticals if IV>50pct | RSI(2)<10 in flat regime; differentiator from B1 is no EMA-stack requirement |
| **QB** | daily / 1–5 day hold | Quick bearish mean reversion; fade bounce inside descending EMA stack | put debit verticals 7–21 DTE | Exhaustion of short-covering during downtrends |
| **I39** | 39-min (10 bars/session) | ORB + VWAP reversion + mid-session continuation | 0DTE / 1DTE SPX, QQQ, SPY ATM | First-bar opening-range breakout confirmed by 2nd-bar momentum |
| **I78** | 78-min (5 bars/session) | Gamma pin plays + EOD positioning trades | 0DTE / 1DTE ATM | GEX concentration > 2× pins price near Call/Put walls 68–78% of sessions |
| **0DTE** | intraday (5/15/30/60 min lookbacks) | Two variants: directional ATM long + premium-collection iron flies | SPX 0DTE options | 0DTE-Dir on negative-GEX momentum, 0DTE-PC on positive-GEX low-VIX VRP |
| **D** | daily / 30–45 DTE | Premium collection via VRP; iron condors on index ETFs | iron condors SPY/QQQ/IWM | VRP positive across multi-lookback realized vol vs IV; chop-filter regime gate |
| **M** | macro / index overlay | Regime-conditional macro overlay sleeve | options | Cross-sleeve regime gate + portfolio-level macro hedge |

**Sleeve directory layout** (one per sleeve, all created on day 1 as empty stubs):

```
src/optionsr/sleeves/
  A/         A_195/     A2/        B1/        B3/        MR/
  QB/        I39/       I78/       _0DTE/     D/         M/
  _regime/   (Regime Agent — not a strategy sleeve)
```

Every sleeve directory contains the same skeleton:

```
sleeves/<ID>/
  __init__.py
  spec.yaml          # frozen sleeve identity + ship-rule targets
  features.py        # what features this sleeve consumes (signal-sleeve calls)
  primary_model.py   # rule-based side model
  meta_labeler.py    # XGBoost / LightGBM meta-labeler
  pipeline.py        # AFML pipeline orchestration for this sleeve
  bet_sizing.py      # Kelly-fractional sizing (Ch 10)
  tests/
```

---

## §2. The 6 Signal Sleeves — RULE

Signal sleeves are **feature/signal modules**, not strategies. They never trade. They produce features and primary-model probabilities that the 12 strategy sleeves above consume.

| ID | Signal family | Horizon | Rating | Key UW endpoints | Feeds strategy sleeves |
|---|---|---|---|---|---|
| **S-IV** | IV-surface state (ORATS) | swing (2+ wk) | ★★★★★ | ORATS `Summaries` + `Cores` + `Strikes` + `Monies Implied` | A, A2, B1, D |
| **S-FLOW** | Aggressive flow (strict filters) | 1–5 days | ★★★★ | `/option-trades/flow-alerts`, `/screener/option-contracts`, `/stock/{ticker}/flow-recent` | A, A2, B1, QB |
| **S-GEX** | GEX dealer positioning | all horizons | ★★★★★ | `/stock/{ticker}/spot-exposures/strike`, `/greek-exposure/strike` | I39, I78, 0DTE, A, A2, M (regime) |
| **S-NETP** | Net premium / market tide | 5min – daily | ★★★ | `/net-prem-ticks`, `/market-tide` | I39, I78, 0DTE, M |
| **S-DP** | Dark pool confirmation | 1–5 days | ★★ | `/darkpool/recent`, `/darkpool/{ticker}` | B1, QB, A2 (confirming) |
| **S-SM** | Smart money (insider + congress) | swing (2+ wk) | ★★★ | `/insider/transactions`, `/congress/recent-trades` | A, B1 (fundamental quality filter) |

**Signal-sleeve directory layout** (parallel to strategy sleeves):

```
src/optionsr/signals/
  S_IV/    S_FLOW/    S_GEX/    S_NETP/    S_DP/    S_SM/
```

Every signal sleeve contains:

```
signals/<ID>/
  __init__.py
  client.py          # thin UW client, only that sleeve's allowed endpoints
  features.py        # the feature computations this sleeve owns
  spec.yaml          # which endpoints, what horizons, what filters
  tests/
```

**RULE.** A strategy sleeve may import from `src/optionsr/signals/` but never from another strategy sleeve. A signal sleeve may not import from any strategy sleeve at all. CI enforces via import-linter.

---

## §3. The 9 Indicators — STARTING UNIVERSE (carry-forward, RESEARCH-RESTART)

Charles's 9 hand-engineered indicators (73 sub-part columns total) are the **starting indicator universe** for OptionsRR. They are not the locked feature set. Their previous SHAP-survival status from M-A3 is informational only — every sleeve re-runs feature importance from scratch.

**You will be asked to research and add more indicators in §6.** The 9 below are the floor, not the ceiling.

### 3.1 The catalog

| # | Indicator | Sub-parts | Native trigger | What it measures |
|---|---|---|---|---|
| 1 | `squeeze_ultra` | 8 | `signal == ±1` | Bollinger / Keltner compression with 8/13/21 EMA-stack confirmation |
| 2 | `ready_aim_fire` | 12 | `state == ±3` (FIRE) | Triple-stochastic + Fisher transform + TEMA + ADX state machine |
| 3 | `hi_lo_pro` | 6 | `band == ±2` | Dual-timeframe stochastic for overbought / oversold extremes |
| 4 | `ema_fib_stack` | 7 | `bull_aligned`/`bear_aligned == 1` | Fibonacci-spaced EMA ribbon (8, 13, 21, 34, 55, 89) for trend regime |
| 5 | `momentum_continuation` | 6 | `signal == ±1` | MACD + Bollinger %B + volume surge confirmation |
| 6 | `b3_ensemble` | 10 | (continuous, no discrete trigger) | Multi-horizon trend / persistence / drawdown / vol-Z ensemble |
| 7 | `quant_pivots` | 12 | `above_h2`/`below_l2 == 1` | Statistical pivot bands from rolling up/down moves with σ extensions |
| 8 | `ten_x_bars` | 7 | `signal == ±1` | Color-coded ADX-volume bar regime (green / yellow / red) |
| 9 | `reversal_signals` | 5 | `signal == ±1` | LOHB / HOLB swing-failure pattern at 21-bar extremes |

**Total: 73 sub-part columns.** Full per-column catalog lives in `docs/indicators/catalog.md` (seed it from the OptionsR catalog file `OptionsR_9_Indicators_Catalog.md` carried forward).

### 3.2 Indicator implementation rules

- All 9 indicators are re-implemented in pure pandas / numpy under `src/optionsr/indicators/` — **no ThinkScript, no external library dependencies for the indicator math itself.**
- Each indicator has its own file: `squeeze_ultra.py`, `ready_aim_fire.py`, etc.
- Each indicator has a test file in `tests/indicators/` with 19 standard tests: output shape, dtype, no-leakage (no future bars used), unified-builder consistency, deterministic given same seed, vectorised vs row-by-row equivalence, NaN handling on burn-in.
- All 73 sub-part columns are computed bar-by-bar across the 40-ticker universe at both **daily** and **195-min** timeframes (and at the sleeve's native timeframe when different).
- 8 of 9 indicators carry a discrete native-trigger column. `b3_ensemble` is continuous-only.

### 3.3 SHAP / importance rules — RESTART

- M-A3's SHAP-survivor list (17 of 28 features) is **informational only** in OptionsRR. Do not import it into the lock chain.
- Every sleeve runs MDI, MDA, and SFI from scratch on its own training window per Ch 8 AFML.
- A sub-part is **production for a sleeve** only after that sleeve's PR ships under the four-metric rule AND records its importance ranking in `feature_registry/cards/<sub_part>.yaml` under `production_strategies`.
- The pruning floor is per-sleeve, not global. A sub-part may be production for Sleeve A and not for Sleeve B1, and that's fine — the registry tracks it cleanly.

### 3.4 Native triggers as side models — RESTART

In OptionsR's M-A4 work, three rule-based side models were tested:
- `squeeze_ultra__signal == ±1` (momentum side)
- `ready_aim_fire__state == ±3` (trend side)
- `hi_lo_pro__band == ±2` (reversion side)

**All three failed the ship rule in M-A4.** In OptionsRR you re-run those three side models with the new 6-signal-sleeve feature layer (S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM) added to the meta-labeler. **Do not assume they will fail again.** The whole point of OptionsRR is to give them a richer signal layer and let the ship rule decide.

The M-A4 failure mode is stored in `data/cemetery.parquet` so you can compare delta cleanly: same labels, same CPCV split, +6 signal sleeves on the meta-labeler.

---

## §4. Indicator Research — Add More — RULE for the Indicator-Discovery Swarm

Charles's instruction: *"research from the beginning and perhaps add more."* Section §3 is the floor. This section is how you find the ceiling.

### 4.1 What "add an indicator" means

A new indicator is a new file under `src/optionsr/indicators/` that produces one or more sub-part columns and is registered in `feature_registry/`. It enters the candidate pool for any sleeve's meta-labeler. It does NOT automatically enter production — it must clear the ship rule via a sleeve that uses it.

### 4.2 The Indicator-Discovery Swarm — workflow

When Charles says **"run the indicator-discovery swarm"** (or `/indicator-swarm` in Claude Code), you do this, in order:

1. **Coordinator (Sonnet, main thread)** — open `docs/indicators/discovery_inbox.md`, list the K candidate ideas already on the inbox, accept N new ideas from the prompt.

2. **Researcher Quants (Opus, parallel subagents, read-only)** — for each candidate idea, spawn an Opus subagent with this task envelope:
   - **Literature search.** Search SSRN, arXiv (q-fin.ST and q-fin.TR), and the canonical AFML / Bouchaud / Hasbrouck reading list for the proposed indicator. Cite ≥3 sources.
   - **Mathematical specification.** Write a 1-page spec: inputs (OHLCV / options chain / IV surface), parameters with default values, output columns, vectorised pandas implementation, expected stationarity properties, burn-in length.
   - **Economic rationale.** Two paragraphs: why this should carry alpha; what fragility / regime-dependence is expected; what existing indicator family it overlaps with.
   - **Failure-mode list.** Three ways the indicator could leak (look-ahead, survivorship, sample selection); three ways it could correlate with the existing 73 sub-parts.
   - **Output:** `docs/indicators/proposals/<indicator_name>.md`. No code yet.

3. **Skeptic LLM (Opus, one subagent)** — reviews all proposals together. Output: `docs/indicators/skeptic_report.md` with PASS / REVISE / REJECT per proposal. Common reject reasons: not stationary, leaks future bars, fully redundant with existing sub-part, no economic rationale.

4. **Implementation (Quants Guild Lead with sub-agent, one per PASSed proposal)** — implement `src/optionsr/indicators/<name>.py` plus `tests/indicators/test_<name>.py` (19-test pattern) plus feature-registry card per sub-part. PR titled `feat(indicator): add <name>`. CI gates: tests green, ruff green, mypy green on contracts only, registry-lint green.

5. **Importance check on a target sleeve** — once the indicator is merged, the Quant owning the target sleeve runs MDA + SFI on a single CPCV fold using the existing meta-labeler enriched with the new sub-parts. Result logged in `optionsr_logs/indicator_eval/<indicator>.md`. **The indicator does NOT need to clear the ship rule by itself.** It only needs to be non-redundant and non-leaky.

6. **Production status** — the indicator becomes `production_strategies: [<sleeve_id>]` for each sleeve whose ship-rule-passing PR uses it. The registry tracks this automatically via `scripts/promote.py`.

### 4.3 Candidate seed ideas (drop into discovery inbox on day 1)

These are starter ideas Charles can prioritise. The swarm researches each.

**Microstructure / price-action**
- VPIN (Volume-Synchronised Probability of Informed Trading, Easley-Lopez de Prado-O'Hara)
- Kyle's λ (price impact estimator)
- Roll spread estimator on tick data
- Hasbrouck information share (multi-venue)
- Cumulative depth imbalance from L2 quotes
- Tick-rule order-flow imbalance
- Realised semivariance (upside vs downside variance separation)

**Volatility surface (complement S-IV)**
- ATM IV term-structure slope (front vs 30d vs 90d)
- Risk-reversal skew (25d call IV − 25d put IV) / ATM IV
- Butterfly (10d wings vs ATM) — convexity premium
- IV-rank vs IV-percentile spread
- Realised-vs-implied spread by tenor (VRP curve)
- Variance-risk-premium term structure

**Options flow (complement S-FLOW)**
- Net delta flow (signed Δ × premium × side)
- Net gamma flow
- Net vega flow
- Multi-leg flow detection (vertical / butterfly / strangle identification)
- Repeat-flow persistence over N days
- Flow-to-OI ratio at strike level

**Dealer positioning (complement S-GEX)**
- Charm exposure (Δ decay near expiry)
- Vanna exposure (Δ sensitivity to IV)
- Zero-vanna level
- Speed / colour (higher-order dealer hedging)

**Cross-asset**
- Equity-bond return correlation regime
- DXY momentum + USD-funding-stress composite
- Credit-spread-Z (HY / IG OAS Z-score)
- VIX-VVIX divergence
- Sector dispersion (cross-sectional realised vol)

**Behavioural / sentiment**
- Put-call ratio Z-score (multiple lookbacks)
- Retail-flow share (TRF off-exchange share as proxy)
- News sentiment via UW headline classifier
- Search-volume Z (FRED / Google Trends — defer if no clean data)

**ML-derived (compositional, not raw)**
- PCA loadings 1–3 on the 73 sub-parts (orthogonalise the indicator block)
- t-SNE / UMAP cluster ID of recent regimes (regime fingerprinting)
- Symbolic-regression-discovered indicators (use `gplearn` or `PySR`, audit every survivor)

**RULE.** No more than 5 new indicators promoted to candidate pool per week. The discovery swarm runs as fast as Charles wants; the **promotion rate** is rate-limited because every new indicator inflates the trial count N for DSR.

### 4.4 What disqualifies a proposal immediately

- It uses future bars (any indicator referencing `t+k` where `k≥0` against the labelled bar `t`).
- It uses survivorship-biased data (e.g., current S&P 500 constituents for historical backtests).
- It is mathematically identical to an existing sub-part up to a constant or monotonic transform.
- It cannot be implemented in pure pandas / numpy (or with a single bounded numerical optimisation per row).
- Its computation depends on data not in the OptionsRR data lake.

---

## §5. AFML Methodology — RULE (locked, do not relitigate)

Every sleeve's pipeline executes these steps in this order. Any deviation requires a new LOCK file.

### 5.1 Bars

- **Daily-frequency sleeves (A, A2, B1, B3, MR, QB, D):** dollar bars at ticker-specific dollar thresholds calibrated to ~5 bars/day on average. Fall back to time bars only with a sleeve-level LOCK justification.
- **Intraday sleeves (A-195, I39, I78, 0DTE):** native time bars at the sleeve's published frequency (195-min, 39-min, 78-min, 5-min for 0DTE).
- **M sleeve:** daily time bars on index aggregates (no dollar bars for the macro overlay).

### 5.2 Fractional differentiation

- Compute `find_min_d(close)` per ticker using ADF p-value floor 0.01.
- Store `d` in `feature_registry/per_ticker/<ticker>.yaml`.
- Apply `frac_diff(close, d)` to produce `fd_close` — feature.
- All price-derived features (return, log-return, % change vs SMA, etc.) are computed on `fd_close`, never raw `close`.

### 5.3 Triple-barrier labels (locked params)

```yaml
pt:           1.25          # profit target multiplier
sl:           1.0           # stop-loss multiplier
vert_barrier: 20            # bars (sleeve-native frequency)
volatility:   ewma_100      # 100-bar EWMA for σ_t
side:         primary_model # filtered triple-barrier when primary side model exists
```

Only **TRIGGERED bars** are labelled — bars where the sleeve's primary side model fires. Non-triggered bars are skipped, not labelled `0`. This is the AFML Ch 3.7 meta-labelling pattern.

### 5.4 Sample weights

`weight_i = uniqueness_i × |return_attribution_i|` per Ch 4.

Time-decay weight from Ch 4.6 is added on top: `w_i = w_i × decay(t_i)` with `decay` a linear function from `c` at the oldest sample to `1.0` at the newest. Default `c = 0.5`.

### 5.5 Purged CPCV with embargo

```yaml
n_splits:      6
test_groups:   2
embargo_pct:   0.01         # 1%, trailing-only (no leading embargo)
```

Folds use `groupKFold`-style splitting on the bar index but with Ch 7 purge + embargo on label end-times, not bar end-times.

### 5.6 Feature importance

Run **all three** every backtest, log to feature registry:
- **MDI** (Mean Decrease Impurity) — fast, used only as a sanity check.
- **MDA** (Mean Decrease Accuracy) — the canonical AFML importance.
- **SFI** (Single Feature Importance) — required for stand-alone evaluation.

**SHAP** is also computed and logged but is treated as auxiliary, not as a primary importance metric. The Ch 8 audit verdict is MDA-based.

### 5.7 Models

- **Primary (side) model:** rule-based per the indicator native triggers OR a logistic regression on ≤5 features. Never a black-box for the primary side. The primary model's job is to produce `side ∈ {-1, +1}`.
- **Meta-labeller:** XGBoost or LightGBM binary classifier. Class is `1` if the triple-barrier label is `+1` and side is `+1`, OR label is `-1` and side is `-1`; otherwise `0`. `is_unbalance=False`; balance is handled by sample weights, not by `is_unbalance`.

### 5.8 PBO, Deflated Sharpe, Min Backtest Length

- **PBO** via CSCV (Combinatorially-Symmetric Cross-Validation, Ch 11) with the same 6×2 partition.
- **Deflated Sharpe** uses **Pearson kurtosis** (not Fisher excess kurtosis) per the M-A3.6 audit.
- **`N`** is the OptionsRR-local trial manifest count, incremented atomically by `scripts/log_trial.py` for every backtest that completes. Cemetery entries from OptionsR count as historical trials only if their config has been re-evaluated under OptionsRR's pipeline.
- **MinBTL** is computed per Ch 12 and logged. A sleeve with MinBTL > available history is not promotable.

> **Amendment — LOCK-027 (2026-06-07, validation-stack recalibration).** For
> **per-event studies** (the 0DTE study engine and any future event/crossing
> screen), the methodology above is operationalised by the single canonical helper
> `optionsr.lib.afml.gates` — **no module outside `lib/afml/` may hand-roll an
> advancement/screen verdict** (a CI tripwire enforces this; the 0DTE engine
> re-broke the LOCK-025 fix by hand-rolling its own gate the next day). The
> recalibration: (1) the **Stage-A screen** for event triggers is a one-sided
> binomial vs the **in-window drift null** + a minimum-economic-effect leg (mean
> net ≥ 1 bp/event AND cluster-robust Newey-West t ≥ 2) + **BH-FDR q = 0.10** across
> the grid — the all-bars path-IC ≥ 0.04 arm is **demoted to a reported diagnostic**
> (it was structurally unreachable for crossing triggers). (2) The four-metric ship
> rule is **unchanged for live advancement** but is evaluated **only when
> `n_events ≥ minBTL`** — below it the verdict is **UNDERPOWERED** (reported, not a
> FAIL, no cemetery row), and rule-based **constant-edge** cells declare AUC/path-IC
> **N/A-by-design** rather than `NaN → FAIL`. (3) Per-event Sharpe is annualized by
> **√(events/year)** (the legacy √252 is kept as `sharpe_legacy252`; all gates read
> the honest column). (4) Delta-1 tables report both `net_engine` and the
> conservative `net_stopfill`; gates evaluate `net_stopfill`. See
> `optionsr_logs/decisions/LOCK-027_validation_recalibration.md`.

### 5.9 Path-level inference — RULE

Predictions and IC are computed at **path level**, never fold level. M-A3's mistake was averaging IC across folds; OptionsRR concatenates per-fold OOS predictions into a single path and computes IC once on that path.

> **Amendment — LOCK-027.** The **all-bars** path-IC used by the 0DTE event-study
> Stage-A screen is *not* a per-path IC (events fire on 1.4–10 % of bars); it is
> therefore **demoted to a reported diagnostic** for event/crossing triggers (it no
> longer gates). This mirrors LOCK-025 D4 (which demoted an overall-IC gate in the
> production path). True path-level IC remains the rule wherever per-fold OOS
> prediction attribution exists.

### 5.10 Bet sizing — Ch 10

Bet size is `m = 2 × CDF(z) − 1` where `z` is the meta-labeller probability standardised. Cap at fractional Kelly with `f = 0.25 × kelly_full`. Per-sleeve risk budget is in `config/risk.yaml`.

---

## §6. The Three-Group Architecture — RULE

### 6.1 Group A — The Build Swarm (session-scoped, Claude Code worktrees)

**Quants Guild** — three Opus-backed leads:

| Lead | Owns strategy sleeves | Owns signal sleeves |
|---|---|---|
| **Lead-A** (Trend & continuation) | A, A-195, A2, B1 | S-IV, S-FLOW |
| **Lead-B** (Mean reversion & quick fade) | B3, MR, QB, D | S-DP, S-SM |
| **Lead-C** (Intraday & macro) | I39, I78, 0DTE, M | S-GEX, S-NETP |

Each Lead spawns per-sleeve Opus quant subagents in parallel worktrees, one per active sleeve. Quants allow list: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`. Quants deny list: `src/optionsr/agents/**` (runtime), `infra/**` (Terraform), `models/registry.yaml` (only Devs may edit, via `scripts/promote.py`).

**Devs Guild** — three Sonnet-backed leads:

| Lead | Owns |
|---|---|
| **Lead-Platform** | `src/optionsr/contracts.py`, `src/optionsr/lib/`, build system, CI, hooks |
| **Lead-Infra** | `infra/` (Terraform), AWS, secrets, registry write path |
| **Lead-Runtime** | `src/optionsr/agents/` (LangGraph runtime nodes), broker integration (ib-async) |

For `pyproject.toml` change protocol, see LOCK-001 Dependency change protocol.

### 6.2 Group B — The Runtime Agents (continuous, LangGraph)

Six LangGraph nodes, deterministic orchestration. PostgresSaver for checkpoints.

| Node | Model | Role |
|---|---|---|
| **Orchestrator** | deterministic Python | Routes events; no LLM |
| **Regime Agent** | HMM (hmmlearn) + LightGBM twin | Classifies market state from 6-vector regime input |
| **Hypothesis Agent** | Claude Opus | Generates strategy specs; **no trading authority** (LOCK-04) |
| **Signal Research Agent** | XGBoost meta-labeller | Per-sleeve runtime meta-labeller inference |
| **Risk Agent** | rules + fractional Kelly | Position sizing, per-sleeve and portfolio-level caps |
| **Execution Agent** | rules + slippage model, `ib_async` | IBKR order routing; **never** `ib_insync` |
| **Monitor Agent** | CUSUM / Page-Hinkley / SPRT via `river` | Drift detection; pauses sleeves on drift |

### 6.3 Group C — The Governance Board (event-scoped, read-only)

Three Opus reviewers in read-only worktrees, spawned on every promotion PR:
- **Auditor** — checks AFML methodology compliance line-by-line.
- **Tester** — re-runs the four ship-rule metrics on a clean clone of the PR branch.
- **Risk Reviewer** — checks risk caps, slippage assumptions, correlation to existing live sleeves.

PASS from all three required to merge a promotion PR. Comments only — Board cannot push code.

---

## §7. The Three Legal Interfaces — RULE

### 7.1 `models/registry.yaml` — Group A → Group B firewall (LOCK-02)

The only place Quants hand artifacts to runtime. Structure:

```yaml
current_paper:
  sleeve_A_v0_7_2:
    artifact_uri:   s3://optionsrr-models/sleeve_A/v0.7.2/model.joblib
    schema_uri:     s3://optionsrr-models/sleeve_A/v0.7.2/schema.json
    config_uri:     s3://optionsrr-models/sleeve_A/v0.7.2/config.yaml
    ship_metrics:
      auc:        0.582
      path_ic:    0.047
      dsr:        0.971
      sharpe:     1.34
    promoted_by:  LOCK-007
    promoted_at:  2026-06-15T14:22:00Z
current_live:
  # populated after 30 days clean paper
```

`scripts/promote.py` is the **only** allowed writer. CI workflow `registry_guard.yml` rejects any PR that touches this file outside `promote.py`.

### 7.2 `optionsr_logs/decisions/LOCK-NN.md` — Board → everyone, immutable

Append-only. Filename schema `LOCK-001.md` through `LOCK-999.md`. Once committed and tagged, the file is hash-locked via `lock_integrity.yml` CI workflow — any modification fails CI.

Template:

```markdown
# LOCK-NNN · Title
Date: YYYY-MM-DD
Status: ACTIVE | SUPERSEDED-BY-LOCK-MMM
## Decision
## Evidence
## Conditions (revoke if X happens)
## Signatures
- Auditor: <name>
- Tester:  <name>
- Risk:    <name>
```

### 7.3 `src/optionsr/contracts.py` — agent ↔ agent firewall (LOCK-03)

Every function passed between groups is decorated:

```python
@stable_contract(version="1.0.0", lock="LOCK-003")
def agent_step(state: TradingState) -> AgentOutput:
    ...
```

`mypy --strict` runs on this file only. CI workflow `contract-compat.yml` checks that no PR modifies an existing `@stable_contract` signature without a new LOCK reference and a version bump.

---

## §8. The Locked LOCK Files — RULE

Seed the project with these eight LOCK files on day 1. They are the constitution.

- **LOCK-001** — Three-group architecture (Quants / Devs / Runtime / Board)
- **LOCK-002** — `models/registry.yaml` is the A→B firewall; only `scripts/promote.py` may write
- **LOCK-003** — `@stable_contract` requires explicit LOCK reference for any signature change
- **LOCK-004** — Hypothesis Agent has zero trading authority
- **LOCK-005** — `config/costs.yaml` is the single source of execution costs (carry-forward)
- **LOCK-006** — Regime Agent validation path uses HMM-likelihood + LightGBM-AUC, not the four-metric ship rule (regime is a classifier, not a strategy)
- **LOCK-007** — Two sleeve layers: 12 strategy sleeves consume 6 signal sleeves; signal sleeves never trade
- **LOCK-008** — Indicator-Discovery Swarm protocol (§4); promotion rate-limited to 5 new indicators/week

Any future LOCK is a free addition (LOCK-009+). LOCK-001..LOCK-008 are immutable in this project.

---

## §9. The Repo Skeleton — target end state

```
optionsrr/
├── CLAUDE.md                       # session-start brief; links here
├── pyproject.toml                  # uv, ruff, pytest, mypy --strict on contracts only
├── .pre-commit-config.yaml
├── .claude/
│   ├── settings.json               # hooks: ruff-after-edit, progress-required, ship-rule
│   └── hooks/
├── .github/workflows/
│   ├── contract-compat.yml
│   ├── ship-rule.yml
│   ├── chaos-replay.yml
│   ├── lock_integrity.yml
│   ├── registry_guard.yml
│   └── import_linter.yml           # enforces sleeve / signal / indicator boundaries
├── docs/
│   ├── architecture/three_groups.md
│   ├── guilds/{quants.md, devs.md}
│   ├── sleeves/catalog.md          # the 12 strategy sleeves
│   ├── signals/catalog.md          # the 6 signal sleeves
│   ├── indicators/
│   │   ├── catalog.md              # the 9 indicators / 73 sub-parts
│   │   ├── discovery_inbox.md      # pending candidate indicators
│   │   ├── proposals/              # Researcher-Opus output per candidate
│   │   └── skeptic_report.md       # latest skeptic pass
│   └── lessons.md
├── src/optionsr/
│   ├── __init__.py
│   ├── contracts.py                # @stable_contract Pydantic v2 models
│   ├── lib/
│   │   ├── stable.py               # the @stable_contract decorator
│   │   └── afml/                   # bars, frac-diff, labels, weights, CPCV, PBO, DSR
│   ├── indicators/                 # 9 indicators + new ones from swarm
│   ├── signals/                    # 6 signal sleeves (S_IV ... S_SM)
│   ├── sleeves/                    # 12 strategy sleeves (A ... M) + _regime
│   ├── agents/                     # LangGraph runtime nodes
│   ├── validation/                 # ship_rule.py, dsr.py, pbo.py, minbtl.py
│   └── data/                       # UW / ORATS / IBKR clients
├── feature_registry/
│   ├── cards/                      # one yaml per sub-part / feature
│   ├── per_ticker/                 # per-ticker frac-diff `d` values
│   └── lint_script.py
├── models/registry.yaml            # Group A → B firewall
├── optionsr_logs/
│   ├── decisions/                  # LOCK-001..LOCK-NNN
│   ├── MASTER_LOG.md
│   ├── indicator_eval/             # MDA/SFI results per new indicator
│   └── ship_runs/                  # per-run JSON of four ship metrics
├── config/
│   ├── costs.yaml                  # LOCK-005, carry-forward
│   └── risk.yaml
├── data/
│   ├── .gitignore
│   └── cemetery.parquet            # dead hypotheses, carry-forward
├── notebooks/research/             # exploratory, never imported by src/
├── infra/                          # Terraform
├── scripts/
│   ├── promote.py                  # only writer of registry.yaml
│   ├── validate_lock.py
│   ├── compute_ship_metrics.py
│   ├── feature_card_lint.py
│   ├── log_trial.py                # increments OptionsRR-local N
│   └── indicator_swarm.py          # spawns Researcher / Skeptic / Implementer
└── tests/
    ├── contracts/
    ├── indicators/
    ├── signals/
    ├── sleeves/
    ├── runtime/
    └── integration/
```

---

## §10. Phase-by-Phase Build Plan — Step-by-Step Playbook

Execute phases in order. Within a phase, execute the numbered steps in order. **Do not skip steps.** Each phase has explicit checkpoints (✅ **Done when:** …). Each phase ends with a green CI run and a `claude-mem` checkpoint.

**Notation in this section:**
- `[USER]` — Charles does this himself in the terminal or editor, no Claude involved.
- `[CLAUDE]` — Charles asks Claude (or a subagent) to do it.
- `[CI]` — GitHub Actions runs automatically; you wait for green.
- `[CHECKPOINT]` — stop, verify, commit, then continue.

---

### Phase 0 — Pre-flight (no Claude, 20 min)

**Goal:** lock down every decision that you would otherwise re-litigate under fatigue, and stand up the two-window workstation: **VS Code as IDE**, **macOS Terminal as Claude Code runtime** — they are separate processes that never share a window.

**Step 0.0** `[USER]` Set up the build workstation. VS Code is for reading and editing files only. Claude Code runs in a Mac Terminal (or iTerm2) window you keep open side-by-side.

```bash
# Run all of these in macOS Terminal.app (or iTerm2). DO NOT use VS Code's integrated terminal.

# 1. Install VS Code (IDE only — no Claude extension, no integrated-terminal usage)
brew install --cask visual-studio-code

# 2. Install Node.js 18+ (required by Claude Code), then the Claude Code CLI globally
brew install node
npm install -g @anthropic-ai/claude-code
claude --version                       # confirm install

# 3. Install the `code` shell command so you can open files from Terminal
#    In VS Code: Cmd+Shift+P → "Shell Command: Install 'code' command in PATH"

# 4. Install the minimum VS Code extensions you need as a plain Python IDE
code --install-extension ms-python.python
code --install-extension ms-python.vscode-pylance
code --install-extension charliermarsh.ruff
code --install-extension ms-python.mypy-type-checker
code --install-extension tamasfe.even-better-toml
code --install-extension redhat.vscode-yaml
code --install-extension github.vscode-github-actions
# DO NOT install the Anthropic Claude Code VS Code extension — we drive everything from Terminal.
```

**Workflow contract** (do not deviate):
- **VS Code = IDE only.** You use it to read files, edit by hand, view git diffs in the Source Control panel, and run the Python/Ruff/mypy extensions. Nothing else. Do not launch the Claude Code CLI inside VS Code's integrated terminal — it stays closed.
- **macOS Terminal (or iTerm2) = Claude Code runtime.** Open a Terminal window, `cd ~/projects/optionsrr`, run `claude`. Keep this window open in a second monitor or alongside VS Code; this is where every `[CLAUDE]`-tagged step happens.
- **Two-window discipline.** Claude edits files → you alt-tab to VS Code → review the diff in the Source Control panel → alt-tab back to Terminal to accept/continue. Never edit a file in VS Code while Claude Code is mid-edit in the same file.
- **Auto-revert in VS Code.** Settings → Files: Auto Save = `afterDelay`, and Files: Hot Exit = `onExit`. This way, when Claude rewrites files from Terminal, VS Code re-reads them automatically without prompting "file changed on disk".

**Step 0.1** `[USER]` Open a scratch file `~/optionsrr_preflight.md` and paste the following block verbatim:

```
Repo name:              optionsrr
Repo location:          ~/projects/optionsrr
GitHub repo:            <username>/optionsrr (private)
Python:                 3.12
Package manager:        uv
Linter/formatter:       ruff
Test runner:            pytest
Type checker:           mypy --strict on src/optionsr/contracts.py only
LLM for Quants leads:           Claude Opus
LLM for sleeve quants:          Claude Opus
LLM for indicator Researcher:   Claude Opus
LLM for Skeptic:                Claude Opus
LLM for Board:                  Claude Opus
LLM for Devs leads:             Claude Sonnet
LLM for coordinator:            Sonnet (default main thread)
Data stack:
  - ORATS Advanced Live Intraday (options chains, IV surface, Greeks)
  - Unusual Whales (flow, GEX, dark pool, insider, congress, net premium)
  - IBKR Market Data via ib_async (live underlying ticks/quotes)
```

**Step 0.2** `[USER]` Provision AWS resources by hand (Terraform comes later in Phase 3):
- S3 buckets: `optionsrr-models`, `optionsrr-data`, `optionsrr-orats`
- RDS Postgres t3.micro for PostgresSaver
- ElastiCache Redis t3.micro for ORATS hot cache
- IB Gateway EC2 instance (or local container for development)

**Step 0.3** `[USER]` Create `~/.optionsrr/.env` with these keys (chmod 600, **never commit**):

```
ORATS_TOKEN=<from orats.com account>
UNUSUAL_WHALES_TOKEN=<from unusualwhales.com>
IBKR_HOST=127.0.0.1
IBKR_PORT=4002
IBKR_CLIENT_ID=17
ANTHROPIC_API_KEY=<from console.anthropic.com>
AWS_PROFILE=optionsrr
```

**Step 0.4** `[USER]` Mirror those secrets into AWS Secrets Manager at the canonical paths so production code never reads `.env`:
- `optionsr/prod/orats/token`
- `optionsr/prod/unusual_whales/token`
- (IBKR auth comes from IB Gateway, not Secrets Manager)

**Step 0.5** `[USER]` In **macOS Terminal**, authenticate the Claude Code CLI once so it picks up your Anthropic key and is ready before Phase 2:

```bash
claude login           # opens browser to console.anthropic.com
claude config list     # confirm default model = claude-opus (sonnet auto-selected per task)
```

**Step 0.6** `[USER]` Open the legacy OptionsR repo (~10 min triage). Save `~/optionsrr_preflight/optionsr_triage.md` with:
- The list of LOCK-1…LOCK-24 + L01–L05 (titles only).
- `sha256` of `config/costs.yaml`.
- Row count of `data/cemetery.parquet`.
- Absolute paths of the 9 indicator implementation files + their test files.

✅ **Done when:** VS Code installed as IDE (no Claude extension), Claude Code CLI installed and authenticated **in macOS Terminal** (`claude --version`, `claude config list` both succeed from Terminal.app, not from inside VS Code), preflight scratch file is complete, AWS resources exist, `.env` is in place, Secrets Manager has the two tokens, triage doc is saved.

---

### Phase 1 — Repo skeleton (Mac Terminal only, no Claude, 30 min)

**Goal:** stand up the directory tree from §9 and copy carry-forward artifacts. **Nothing should require Claude in this phase.** All commands run in **macOS Terminal**; VS Code is opened only to look at the result.

**Step 1.1** `[USER]` In Terminal, initialise the repo, then open it in VS Code as a separate window:

```bash
cd ~/projects && mkdir optionsrr && cd optionsrr
git init -b main
uv init --python 3.12 --name optionsr
code .                              # opens the repo in VS Code as an IDE window; keep this Terminal window for Claude Code
```

**Step 1.2** `[USER]` Create the full directory tree from §9 with empty stub files:

```bash
mkdir -p src/optionsr/{lib/afml,indicators,signals,sleeves,agents,validation,data}
mkdir -p src/optionsr/signals/{S_IV,S_FLOW,S_GEX,S_NETP,S_DP,S_SM}
mkdir -p src/optionsr/sleeves/{A,A_195,A2,B1,B3,MR,QB,I39,I78,_0DTE,D,M,_regime}
mkdir -p feature_registry/{cards,per_ticker}
mkdir -p docs/{architecture,guilds,sleeves,signals,indicators/proposals}
mkdir -p optionsr_logs/{decisions,indicator_eval,ship_runs,cemetery}
mkdir -p tests/{contracts,indicators,signals,sleeves,runtime,integration,afml}
mkdir -p .claude/hooks .github/workflows config data infra scripts notebooks/research models
touch models/registry.yaml
find src tests -type d -exec touch {}/__init__.py \;
```

**Step 1.3** `[USER]` Write `pyproject.toml`. Required dependencies pinned to compatible versions: `langgraph`, `langgraph-checkpoint-postgres`, `pydantic>=2`, `hmmlearn`, `xgboost`, `lightgbm`, `mlflow>=3`, `optuna`, `river`, `py-vollib`, `ib-async`, `httpx`, `vcrpy`, `pandas`, `numpy`, `scipy`, `mlfinpy`. Dev: `ruff`, `pytest`, `pytest-asyncio`, `mypy`, `import-linter`.

**Step 1.4** `[USER]` Write `.gitignore` (include `.env`, `__pycache__/`, `*.pyc`, `.venv/`, `mlruns/`, `*.joblib`, `data/*.parquet` except `cemetery.parquet`).

**Step 1.5** `[USER]` Copy carry-forward artifacts from the OptionsR repo (using paths from the Phase 0 triage doc):

```bash
cp /path/to/OptionsR/config/costs.yaml      config/costs.yaml
cp /path/to/OptionsR/data/cemetery.parquet  data/cemetery.parquet
cp /path/to/OptionsR/src/.../indicators/*.py src/optionsr/indicators/
cp /path/to/OptionsR/tests/indicators/*.py   tests/indicators/
```

**Step 1.6** `[USER]` Sanity-check the indicator import paths inside the copied files. If any of them imported from an OptionsR-specific module path, rewrite the import to `src.optionsr.indicators...` only — do NOT modify the indicator math.

**Step 1.7** `[USER]` First commit (do **not** push yet):

```bash
git add -A
git commit -m "chore: bootstrap repo skeleton + carry-forward (9 indicators, costs, cemetery)"
```

✅ **Done when:** `git log --oneline` shows exactly one commit, the directory tree matches §9, and `python -c "from optionsr.indicators import squeeze_ultra"` succeeds inside `uv run`.

---

### Phase 2 — Constitution (your editor, no Claude, 45 min)

**Goal:** the highest-leverage 45 minutes of the whole project. Write the constitutional docs **by hand** before any LLM touches the repo, so Claude can never argue with them later.

**Step 2.1** `[USER]` Write `docs/architecture/three_groups.md` by pasting §6 of this manual verbatim, plus a one-paragraph preface explaining this file is canonical.

**Step 2.2** `[USER]` Write `docs/guilds/quants.md` with the Quants Guild allow/deny lists from §6.1.

**Step 2.3** `[USER]` Write `docs/guilds/devs.md` with Lead-Platform / Lead-Infra / Lead-Runtime ownership from §6.1.

**Step 2.4** `[USER]` Write `docs/sleeves/catalog.md` containing the 12-sleeve table from §1.

**Step 2.5** `[USER]` Write `docs/signals/catalog.md` containing the 6-signal-sleeve table from §2.

**Step 2.6** `[USER]` Write `docs/indicators/catalog.md` containing the 9-indicator table from §3, plus the §3.3 SHAP-restart note. Append the full 73-sub-part catalog from the OptionsR carry-forward file.

**Step 2.7** `[USER]` Write `docs/indicators/discovery_inbox.md` seeded with the §4.3 candidate list (one bullet per idea, status: `pending`).

**Step 2.8** `[USER]` Write `docs/lessons.md` distilling L01–L05 from the OptionsR triage to ≤500 words.

**Step 2.9** `[USER]` Write `CLAUDE.md` at repo root using the verbatim contents from §11 of this manual. Claude Code auto-loads this file at session start.

**Step 2.10** `[USER]` Commit:

```bash
git add docs/ CLAUDE.md
git commit -m "docs: constitution (architecture, guilds, sleeves, signals, indicators, lessons, CLAUDE.md)"
```

✅ **Done when:** all 9 docs exist, none are placeholders, `CLAUDE.md` is verbatim from §11.

---

### Phase 3 — Hooks, CI, LOCK files (45 min)

**Goal:** install the guardrails before Claude writes a single line of code.

**Step 3.1** `[USER]` Write `.claude/settings.json` to wire up the three hooks. Then write each hook script under `.claude/hooks/`:
- `ruff-after-edit.sh` (PostToolUse on Write|Edit) — runs `uv run ruff check --fix && uv run ruff format`.
- `progress-required.sh` (Stop hook) — blocks session end if `PROGRESS.md` was not updated in the worktree.
- `ship-rule-check.sh` (UserPromptSubmit) — if the prompt contains words like "promote" or "ship", verifies a fresh `optionsr_logs/ship_runs/*.json` exists with all four metrics passing, else aborts the prompt.

Mark all three executable: `chmod +x .claude/hooks/*.sh`.

**Step 3.2** `[USER]` Write the six GitHub Actions workflows in `.github/workflows/` (one file each):
- `contract-compat.yml` — fails if `@stable_contract` signatures change without a new LOCK ref.
- `ship-rule.yml` — runs `scripts/compute_ship_metrics.py` on any PR that touches `src/optionsr/sleeves/**`.
- `chaos-replay.yml` — quarterly cron + on-demand; replays current_live on perturbed history.
- `lock_integrity.yml` — hashes every `optionsr_logs/decisions/LOCK-*.md` against a manifest; rejects modification.
- `registry_guard.yml` — rejects writes to `models/registry.yaml` outside `scripts/promote.py`.
- `import_linter.yml` — runs `import-linter` to enforce sleeve / signal / indicator boundaries.

**Step 3.3** `[USER]` Write `optionsr_logs/decisions/LOCK-001.md` through `LOCK-008.md` using the bullets from §8 of this manual. One file each. Every file follows the template in §7.2.

**Step 3.4** `[USER]` Compute the SHA-256 of each LOCK file and append the hashes to a new file `optionsr_logs/decisions/lock_manifest.txt`. `lock_integrity.yml` reads this file.

**Step 3.5** `[USER]` Initial MASTER_LOG entry:

```bash
echo "$(date +%Y-%m-%d) Phase 0-3 complete; constitution sealed." >> optionsr_logs/MASTER_LOG.md
```

**Step 3.6** `[USER]` Commit, tag, and push:

```bash
git add -A
git commit -m "chore(governance): hooks + 6 CI workflows + LOCK-001..LOCK-008 + lock_manifest"
git tag lockset-genesis-v1
git remote add origin git@github.com:<username>/optionsrr.git
git push -u origin main --tags
```

**Step 3.7** `[USER]` On GitHub: enable branch protection on `main` requiring all six CI checks to be green.

✅ **Done when:** the repo is on GitHub, six CI workflows are visible in the Actions tab, branch protection is enforced, and `lockset-genesis-v1` tag is published.

---

### Phase 4 — claude-mem + first Claude Code session (30 min)

**Goal:** install the memory plugin and exercise the entire constitution by landing `contracts.py` end-to-end.

**Step 4.1** `[USER]` Open Claude in a conversational session (not Claude Code yet) to install claude-mem at user scope:

```bash
cd ~
claude
```

Inside that session, run:

```
/plugin marketplace add thedotmack/claude-mem
/plugin install claude-mem
```

Exit, restart, verify with `/plugins`. Confirm `~/.claude-mem/` exists.

**Step 4.2** `[USER]` Open the OptionsRR project in Claude Code:

```bash
cd ~/projects/optionsrr && claude
```

**Step 4.3** `[CLAUDE]` Seed Claude with a strict bootstrapping prompt (paste verbatim):

> Read `CLAUDE.md`, `docs/architecture/three_groups.md`, `docs/sleeves/catalog.md`, `docs/signals/catalog.md`, `docs/indicators/catalog.md`, and `LOCK-001` through `LOCK-008`. Confirm the architecture in your own words in 3 sentences. This is the canonical state of OptionsRR; any conflict with prior memory defers to these files. Do not write any code until I send the next prompt.

**Step 4.4** `[CLAUDE]` Once Claude has acknowledged in 3 sentences, send the Phase 4 build prompt (verbatim):

> Spawn an Opus subagent as Devs Guild Platform Lead in a git worktree under `worktrees/contracts/`. Task: implement `src/optionsr/contracts.py` with Pydantic v2 models for `AgentInput`, `AgentOutput`, `MarketState`, `TradingState`, `HypothesisSpec`, `RegimeState`. Each `@stable_contract(version="1.0.0", lock="LOCK-003")`. Implement `tests/contracts/test_contracts.py` with schema golden-file tests using `model_json_schema()`. Write `PLAN.md` and `PROGRESS.md` per protocol. Open PR with body referencing LOCK-003. Do not touch any file outside the Devs allow list.

**Step 4.5** `[CI]` Wait for `contract-compat`, `import_linter`, and the standard `ruff` + `pytest` checks to go green on the PR.

**Step 4.6** `[USER]` Self-review the PR (read every line; do not just glance). Merge.

**Step 4.7** `[CHECKPOINT]` Run `claude-mem checkpoint` and append a one-line entry to `optionsr_logs/MASTER_LOG.md`:

```
YYYY-MM-DD Phase 4 complete; contracts.py landed via Opus subagent.
```

✅ **Done when:** `src/optionsr/contracts.py` exists with six `@stable_contract` models, all CI green, PR merged, MASTER_LOG updated, claude-mem checkpointed.

---

### Phase 5 — Indicator carry-forward + feature registry seed (90 min)

**Goal:** prove the 9 carry-forward indicators run clean in OptionsRR, then seed the feature registry with all 73 sub-parts + the 18 OptionsRR signal features + the 6-vector regime state. **No production marks anywhere — every sleeve must re-earn its features.**

**Step 5.1** `[USER]` Run the carry-forward indicator tests:

```bash
uv run pytest tests/indicators/ -v
```

All **171** tests (19 × 9) must pass. If any fail, fix the import path or the data shim — do NOT modify the indicator math.

**Step 5.2** `[USER]` Write `scripts/feature_card_lint.py` — a small Pydantic-backed validator that loads every YAML under `feature_registry/cards/` and checks against the schema in §10 Phase 5 (`feature_id`, `indicator`, `sub_part`, `description`, `lineage`, `implementation_uri`, `ticker_scope`, `timeframe`, `stationarity`, `trial_count`, `production_strategies`, `importance`, `performance`, `notes`).

**Step 5.3** `[CLAUDE]` Spawn a Sonnet subagent to seed the 73 indicator sub-part cards (no thinking required, mechanical work):

> Spawn a Sonnet subagent. Read `docs/indicators/catalog.md` and `src/optionsr/indicators/*.py`. Generate exactly 73 YAML files under `feature_registry/cards/`, one per sub-part column. Schema is in §10 Phase 5 of `OptionsRR_CLAUDE_MANUAL.md`. Set `trial_count: 0`, `production_strategies: []`, empty importance dicts. Verify `python scripts/feature_card_lint.py` exits 0 before committing. No code outside `feature_registry/`.

**Step 5.4** `[CLAUDE]` Spawn a second Sonnet subagent for the 18 OptionsRR signal features:

> Spawn a Sonnet subagent. Read §12 ("The 18 OptionsRR Signal Features") in `OptionsRR_CLAUDE_MANUAL.md`. Generate one YAML card per feature (`f1` through `f13`, plus `f5a`/`f5b`/`f5c`/`f5d`/`f5e`) under `feature_registry/cards/`. For S-IV features, the `lineage` field must cite the exact ORATS endpoint and field name from §12 and Appendix E. Validate with `feature_card_lint.py`.

**Step 5.5** `[CLAUDE]` Spawn a third Sonnet subagent for the regime-state card:

> Spawn a Sonnet subagent. Generate `feature_registry/cards/regime_state.yaml` for the 6-vector regime input: `gex_sign`, `gex_distance`, `term_structure`, `tide_z`, `iv_percentile_1y`, `dp_share`. Cite Appendix E for the IV-related fields.

**Step 5.6** `[USER]` Run the lint script:

```bash
uv run python scripts/feature_card_lint.py
```

Expect 73 + 18 + 1 = **92 cards** validated.

**Step 5.7** `[USER]` Commit:

```bash
git add feature_registry/ scripts/feature_card_lint.py tests/indicators/
git commit -m "feat(registry): seed 92 feature cards (73 sub-parts + 18 signal features + regime state)"
```

✅ **Done when:** 171 indicator tests pass, 92 cards validate clean, no card has `production_strategies` populated, commit pushed and CI green.

---

### Phase 6 — AFML primitives (120 min)

**Goal:** land every AFML primitive once, test it once, never relitigate.

**Step 6.1** `[CLAUDE]` Spawn an Opus subagent as Devs Platform Lead with this envelope:

> Spawn an Opus subagent as Devs Platform Lead in worktree `worktrees/afml-primitives/`. Implement `src/optionsr/lib/afml/` with these modules, in this order, each with a matching test in `tests/afml/`:
>
> 1. `bars.py` — `dollar_bars(df, threshold)` + `premium_imbalance_bars(df)`.
> 2. `frac_diff.py` — `frac_diff_FFD(series, d)` and `find_min_d(series, adf_threshold=0.01)`. Per-ticker `d` is written to `feature_registry/per_ticker/<ticker>.yaml`.
> 3. `labels.py` — `triple_barrier_labels(events, pt=1.25, sl=1.0, vert=20, vol=ewma_100)` + filtered triple-barrier for meta-labelling.
> 4. `weights.py` — `uniqueness_x_return(labels)` and `time_decay(weights, c=0.5)`.
> 5. `cpcv.py` — `PurgedCPCV(n_splits=6, test_groups=2, embargo_pct=0.01)`.
> 6. `pbo.py` — `compute_pbo(folds)` via CSCV per Ch 11.
> 7. `dsr.py` — `deflated_sharpe(returns, trial_count, kurtosis="pearson")`. Trial count is loaded from `optionsr_logs/trial_manifest.json`.
> 8. `minbtl.py` — `min_backtest_length(target_sharpe, observed_sharpe, kurtosis)`.
> 9. `importance.py` — `mdi(model)`, `mda(model, X, y, scorer)`, `sfi(model_class, X, y, scorer)`. SHAP via `treeexplainer` is auxiliary only.
>
> Prefer `mlfinpy` where it returns identical output to a custom impl; document any divergence in a comment block. Each module has a dedicated test file. Open one PR with all 9 modules. Reference LOCK-003.

**Step 6.2** `[CI]` Wait for green: `contract-compat`, `ship-rule` (will skip; no sleeve changed), `import_linter`, ruff, mypy on contracts, pytest.

**Step 6.3** `[USER]` Self-review and merge.

**Step 6.4** `[CHECKPOINT]` `claude-mem checkpoint`; MASTER_LOG entry: `Phase 6 complete; AFML primitives landed`.

✅ **Done when:** all 9 AFML modules + tests are merged; `tests/afml/` is green.

---

### Phase 7 — Signal-sleeve clients (90 min)

**Goal:** stand up each of the six signal sleeves. Each is its own commit so problems isolate cleanly.

**For each signal sleeve in order — S-IV, S-FLOW, S-GEX, S-NETP, S-DP, S-SM — do steps 7.1 through 7.5:**

**Step 7.1** `[CLAUDE]` Spawn an Opus subagent as Quants Guild Lead (Lead-A for S-IV/S-FLOW, Lead-C for S-GEX/S-NETP, Lead-B for S-DP/S-SM):

> Spawn an Opus subagent in worktree `worktrees/signal-<ID>/`. Implement `src/optionsr/signals/<ID>/` with:
> - `client.py` — thin client for ONLY the endpoints in §2 of `OptionsRR_CLAUDE_MANUAL.md`. For S-FLOW: strict filters (size>OI, ask_perc≥0.7, max_multileg≤0.1) live INSIDE the client, never at the call site.
> - `features.py` — the feature computations producing the columns this sleeve owns per §12.
> - `spec.yaml` — endpoints, horizons, filter parameters, refresh cadence.
> - `tests/signals/<ID>/test_*.py` — recorded `vcrpy` cassettes; no live API calls in CI.
>
> For S-IV specifically: pull from ORATS using the endpoints in Appendix E. Cache to Redis with 15-minute TTL. Snapshot to `s3://optionsrr-orats/snapshots/{ticker}/{tradeDate}/{HH}{MM}.parquet` every 15 min. Token from AWS Secrets Manager `optionsr/prod/orats/token`. Use exact ORATS field names (`smvVol`, `iv30d`, `dlt25Iv30d`, `dlt75Iv30d`, `ivPctile1y`, `contango`, etc).
>
> For all UW signal sleeves: token from `optionsr/prod/unusual_whales/token`, Redis cache, no S3 snapshot (UW endpoints are already historical-queryable).
>
> Open PR. Reference LOCK-007 (signal sleeves never trade).

**Step 7.2** `[CI]` Wait for green on the per-sleeve PR.

**Step 7.3** `[USER]` Self-review and merge.

**Step 7.4** `[CHECKPOINT]` `claude-mem checkpoint`; MASTER_LOG entry: `Phase 7 partial: signal sleeve <ID> shipped`.

**Step 7.5** Move to the next signal sleeve and repeat.

✅ **Done when:** all 6 signal-sleeve directories are populated, six PRs merged, `tests/signals/` green, ORATS S3 snapshots are landing every 15 min.

---

### Phase 8 — Regime Agent end-to-end (120 min)

**Goal:** prove the Group A → registry → Group B handoff works on a real model. The Regime Agent is the lowest-stakes target (it's a classifier, not a strategy — LOCK-006).

**Step 8.1** `[CLAUDE]` Spawn the Quants subagent (the model):

> Spawn Opus subagent as Quants Lead-C in worktree `worktrees/regime-model/`. Implement `src/optionsr/sleeves/_regime/`:
> - 4-state HMM via `hmmlearn` on the 6-vector regime input (gex_sign, gex_distance, term_structure from ORATS `Summaries.iv90d - iv30d`, tide_z, iv_percentile_1y from ORATS `Cores.ivPctile1y`, dp_share).
> - LightGBM twin classifier on the same 6-vector for cross-check.
> - Fit on 2010–2023 SPY+VIX.
> - MLflow log the run.
> - S3 artifact: `s3://optionsrr-models/_regime/v0.1.0/{model.joblib, schema.json, config.yaml}`.
> - Update `models/registry.yaml` via `scripts/promote.py` (write `current_paper.regime_v0_1_0`).
> - Reference LOCK-001, LOCK-006.

**Step 8.2** `[CI]` Wait for green: `registry_guard` must accept the write because it came from `promote.py`.

**Step 8.3** `[USER]` Self-review and merge.

**Step 8.4** `[CLAUDE]` Spawn the Devs subagent (the runtime node):

> Spawn Opus subagent as Devs Lead-Runtime in worktree `worktrees/regime-runtime/`. Implement `src/optionsr/agents/regime.py` as a LangGraph node:
> - Loads the current_paper artifact URI from `models/registry.yaml` at node startup.
> - `predict(state: MarketState) -> RegimeState` returns one of 4 HMM states + confidence.
> - Tests in `tests/runtime/test_regime_node.py` using mocked artifact + fixture state.
> - Reference LOCK-001, LOCK-002.

**Step 8.5** `[CI]` Wait for green, including `contract-compat` (RegimeState contract is already locked from Phase 4).

**Step 8.6** `[USER]` Self-review and merge.

**Step 8.7** `[CLAUDE]` Spawn the Auditor (Board self-review):

> Spawn Opus subagent as Auditor in read-only worktree `worktrees/board-regime-audit/`. Review both merged PRs from Phase 8 line-by-line for AFML compliance and three-group invariants. Output `optionsr_logs/board_reports/regime_v0_1_0_audit.md` with PASS/FAIL plus violation list. Comments only — do NOT push code.

**Step 8.8** `[CHECKPOINT]` `claude-mem checkpoint`; MASTER_LOG: `Phase 8 complete; Regime Agent live, A→B handoff exercised`.

✅ **Done when:** Regime model is in `models/registry.yaml.current_paper`, runtime node loads it cleanly, Auditor report is PASS, MASTER_LOG updated.

---

### Phase 9 — Sleeve A end-to-end (one full session, all-day)

**Goal:** the first strategy sleeve. **This is the template every other sleeve copies.** Treat this phase as the test of whether OptionsRR's machinery actually works.

**Step 9.1** `[USER]` Pick the 40-ticker universe and write `config/universe.yaml`. Suggested seed: SPY, QQQ, IWM, NVDA, TSLA, AAPL, MSFT, AMZN, META, GOOGL, plus 30 high-options-volume names. **Lock it now**; changing later inflates the trial manifest N.

**Step 9.2** `[USER]` Backfill ORATS history for the universe (via the historical tier of the API or by archive download):

```bash
uv run python scripts/backfill_orats.py --universe config/universe.yaml --start 2015-01-01 --end <yesterday>
```

Result: Parquet partitions under `s3://optionsrr-orats/historical/{ticker}/year=YYYY/month=MM/`. Lock the manifest sha256 in `data/orats_backfill_manifest.txt`.

**Step 9.3** `[CLAUDE]` Spawn the Sleeve-A Quants subagent (use the envelope below verbatim):

> Spawn Opus subagent as Quants Lead-A in worktree `worktrees/sleeve-A-v0.1.0/`. You are the OptionsRR Quant for Sleeve A (trend continuation long).
>
> **Restart status.** Sleeve A in OptionsRR begins at status RESEARCH-RESTART. No model weights or feature locks from OptionsR's M-A3 / M-A4 carry over. SHAP-survivor list is informational only.
>
> **Features.**
> - Indicator candidates: all 73 sub-parts from §3.
> - Signal candidates: S-IV f1..f5 plus f5a–f5e (term slope, iv-rank, vrp, earn-effect, contango) per §12; S-FLOW f8 aggressive_flow + f9 vwks; S-GEX f6 gex_sign + f7 gex_distance (regime-level only); S-SM f13 congress_leader_signal (quality gate, never primary trigger).
> - You may consume any indicator that exists in `src/optionsr/indicators/`. You may NOT consume features from signal sleeves you don't own.
>
> **Pipeline.** AFML pipeline per §5. Bars = dollar bars on the 40-ticker universe. Frac-diff `d` per ticker from `feature_registry/per_ticker/`.
>
> **Primary side model.** Start with EMA-stack rule: long when `ema_fib_stack__bull_aligned == 1`. Compare against logistic-on-EMA-stack-dispersion as a second side. Document both in `PLAN.md`.
>
> **Meta-labeller.** XGBoost or LightGBM binary classifier on all candidate features + `regime_state`. `is_unbalance=False`.
>
> **Validation.** Purged CPCV 6×2, embargo 1%. Path-level IC computation.
>
> **Ship metrics.** Compute AUC, path-IC, DSR (with N pulled from trial manifest at start of run), post-cost Sharpe via `config/costs.yaml`. Write a single JSON to `optionsr_logs/ship_runs/sleeve_A_<timestamp>.json`. Increment N atomically via `scripts/log_trial.py`.
>
> **Ship-rule decision.** If all four metrics clear, open a promotion PR titled `promote(sleeve_A): v0.1.0`. PR body references LOCK-002 and LOCK-007. The PR must include the ship-run JSON, the MDA importance report, and the per-ticker `d` table.
>
> If any metric fails, write the failure mode to `data/cemetery.parquet` (append) and `optionsr_logs/cemetery/<run>.md` with exact metric values; do NOT open a PR.

**Step 9.4** `[CLAUDE]` While Sleeve A runs (may take hours), spawn the Board on the eventual PR (only if a PR exists):

> When the Sleeve A promotion PR opens, spawn three Opus subagents in read-only worktrees: Auditor, Tester, Risk Reviewer. Each writes to `optionsr_logs/board_reports/sleeve_A_v0_1_0_<role>.md`. All three must PASS before merge.

**Step 9.5** `[CI]` Wait for `ship-rule.yml` to re-compute the four metrics from scratch on a clean PR clone. If it disagrees with the JSON the subagent submitted, the PR fails.

**Step 9.6** `[USER]` Self-review (read the JSON, the MDA report, and the per-ticker d table). If all three Board subagents say PASS, merge.

**Step 9.7** `[CHECKPOINT]` `claude-mem checkpoint`; MASTER_LOG: `Phase 9 outcome: sleeve_A v0.1.0 SHIPPED to paper / sent to cemetery (whichever happened)`.

✅ **Done when:** sleeve_A has either reached `current_paper` in `models/registry.yaml` OR has a cemetery entry; the full machinery has been exercised end-to-end at least once.

---

### Phase 10 — GEX-heavy intraday sleeves (next full session)

**Goal:** copy the Phase 9 template against the four highest-GEX-sensitivity sleeves first, because the S-GEX signal sleeve has the strongest a-priori rating.

Build in this exact order. Each step is a separate session:

**Step 10.1** Sleeve **0DTE-Dir** — negative-GEX momentum, restricted universe (NVDA, TSLA, SPY, QQQ on event days). Repeat Phase 9 steps 9.3–9.7 with the sleeve spec swapped in.

**Step 10.2** Sleeve **I78** — S-GEX max-gamma + S-NETP for positive-GEX pin sessions.

**Step 10.3** Sleeve **I39** — S-GEX walls + S-NETP 5-min, ORB+VWAP primary side.

**Step 10.4** Sleeve **0DTE-PC** — S-GEX positive far-from-flip, low-VIX VRP iron flies.

After each: `[CHECKPOINT]`, MASTER_LOG, claude-mem.

✅ **Done when:** all 4 sleeves have made a ship-or-cemetery decision and the manifest reflects N≥5 (counting Phase 9 + any retries).

---

### Phase 11 — Mean reversion + swing fill-in

**Goal:** complete the 12-sleeve roster. Order is dictated by signal-sleeve dependency, not preference.

**Step 11.1** Sleeves **B1** and **QB** — S-FLOW persistence + S-DP confirmation.

**Step 11.2** Sleeve **A2** — symmetric S-IV inverted (use ORATS `dlt25Iv30d - dlt75Iv30d` with the opposite sign convention for put-side) + S-FLOW put-side.

**Step 11.3** Sleeve **D** — S-IV term structure (ORATS `iv90d - iv30d`, `vrp_30d`) + S-GEX positive-regime gate.

**Step 11.4** Sleeves **MR** and **B3** — 9-indicator stack + S-GEX gating.

**Step 11.5** Sleeve **A-195** — A-template on 195-min bars.

**Step 11.6** Sleeve **M** (macro overlay) — only after all other sleeves have live signals to overlay.

Each step follows the Phase 9 pattern. After each: checkpoint, MASTER_LOG, claude-mem.

✅ **Done when:** all 12 sleeves have an entry in `models/registry.yaml.current_paper` OR `data/cemetery.parquet`. The trial manifest N reflects the truth.

---

### Phase 12 — Steady state + indicator-discovery rhythm

**Goal:** transition from build mode to operating mode. Project life is now governed by four recurring activities.

**Step 12.1** — **Weekly:** Coordinator runs `/indicator-swarm` against `docs/indicators/discovery_inbox.md`. Cap promotions at ≤5 new indicators per week (LOCK-008). Each new indicator runs through the §4.2 workflow.

**Step 12.2** — **On every new indicator merged:** the sleeve(s) for which the indicator is in scope re-run their pipeline with the new feature in the candidate pool. Ship rule re-evaluated. Trial manifest increments.

**Step 12.3** — **Quarterly:** `chaos-replay.yml` cron runs against every `current_live` sleeve on a perturbed historical window (shuffled news events, doubled slippage, randomised borrow rates). A sleeve that fails chaos replay is demoted from `current_live` back to `current_paper` automatically via `scripts/demote.py`.

**Step 12.4** — **Monthly:** Auditor + Tester + Risk Reviewer subagents do a Board sweep across all `current_live` + `current_paper` sleeves. Output: `optionsr_logs/board_reports/monthly_<YYYY-MM>.md`.

**Step 12.5** — **On every drift trip from Monitor Agent:** affected sleeves auto-pause via the Risk Agent. Page Charles. Investigation re-opens the sleeve in a worktree under Phase 9's pattern. Whether it's a re-ship or a cemetery entry depends on root-cause.

✅ **Done when:** OptionsRR is no longer in build mode — it's running. Phase 12 has no "end"; it's the operating loop.

---

## §11. CLAUDE.md — exact contents

`CLAUDE.md` is what Claude reads at session start (Claude Code auto-loads it). Paste this verbatim:

```markdown
# OptionsRR — Session Start Brief

You are working on OptionsRR. Before doing anything in this repo, do exactly this:

1. Read `docs/architecture/three_groups.md`.
2. Read `docs/sleeves/catalog.md` (the 12 strategy sleeves).
3. Read `docs/signals/catalog.md` (the 6 signal sleeves).
4. Read `docs/indicators/catalog.md` (the 9 indicators / 73 sub-parts).
5. Read the three most recent `optionsr_logs/decisions/LOCK-*.md` files.
6. Read `OptionsRR_CLAUDE_MANUAL.md` if you have not already in this session.
7. Summarise in 3 sentences: which sleeves are currently `current_live`,
   which are `current_paper`, which are RESEARCH-RESTART, and what the
   most recent LOCK changed.

## Hard rules (do not relitigate)
- 12 strategy sleeves, 6 signal sleeves, 9+ indicators. No silent additions.
- Four-metric ship rule: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0.
- AFML pipeline per `OptionsRR_CLAUDE_MANUAL.md` §5. Locked params.
- Three groups, three legal interfaces. No cross-talk except via `models/registry.yaml`,
  `LOCK-NN.md`, and `@stable_contract`.
- `ib_async`. Never `ib_insync`.
- `mypy --strict` runs only on `src/optionsr/contracts.py`.

## Guild allow/deny

Quants allow: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`,
  `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`.
Quants deny:  `src/optionsr/agents/**`, `infra/**`, `models/registry.yaml`.

Devs Platform allow: `src/optionsr/contracts.py`, `src/optionsr/lib/**`, CI, hooks.
Devs Infra allow:    `infra/**`, AWS, secrets, `models/registry.yaml` (via promote.py only).
Devs Runtime allow:  `src/optionsr/agents/**`, broker integration.

## Carry-forward (preserved verbatim from OptionsR)
- The 9 indicators / 73 sub-parts in `src/optionsr/indicators/` and `tests/indicators/`.
- `config/costs.yaml` (LOCK-005).
- `data/cemetery.parquet` (dead hypotheses; check it before proposing experiments).
- AFML locked methodology from M-A3.6 (triple-barrier params, CPCV split, weights, DSR formula).

## Restart from scratch (NOT carried over)
- All model weights.
- All SHAP-survivor locks. Re-run MDA / SFI per sleeve from scratch.
- The OptionsR trial-manifest count. OptionsRR starts at N=0.
- Promotion status of any sleeve. All 12 begin at RESEARCH-RESTART.

## Session checkpoint protocol
- Session end: run `claude-mem checkpoint`. Then append to
  `optionsr_logs/MASTER_LOG.md` a single section summarising what changed in
  code, what changed in `feature_registry`, what is still in
  `docs/indicators/discovery_inbox.md`, and what hypotheses are still in queue.
```

---

## §12. The 18 OptionsRR Signal Features (seed list for §2 signal sleeves)

These are the f1..f18 features owned by the six signal sleeves. **S-IV is now sourced entirely from ORATS** — use the exact ORATS field names below. Seed cards for all 18 during Phase 5.

| ID | Name | Owning signal sleeve | Source / definition |
|---|---|---|---|
| f1 | `dCVOL_z` | S-IV (ORATS) | Z-score of daily change in ATM 30d call IV; computed from `Summaries.dlt50` call-side or interpolated from `Strikes.callMidIv` at the 50 call-delta strike |
| f2 | `dPVOL_z` | S-IV (ORATS) | Z-score of daily change in ATM 30d put IV; from `Strikes.putMidIv` at the 50 put-delta (i.e. 50-call-delta) strike |
| f3 | `volspread` | S-IV (ORATS) | `dlt25Iv30d - dlt75Iv30d` from `Summaries` (25Δ put IV minus 25Δ call IV, normalised by `iv30d`) |
| f4 | `volspread_chg` | S-IV (ORATS) | Daily change in `volspread` |
| f5 | `smirk` | S-IV (ORATS) | (`dlt25Iv30d` − `dlt75Iv30d`) / `iv30d` from `Summaries` |
| f5a | `term_slope_30_90` | S-IV (ORATS) | `iv90d` − `iv30d` from `Summaries` — IV term-structure slope |
| f5b | `iv_rank_1y` | S-IV (ORATS) | `ivPctile1y` from `Cores`, or `ivRank1y` from `IV Rank` endpoint |
| f5c | `vrp_30d` | S-IV (ORATS) | `iv30d` − `orHv30d` from `Cores` — variance risk premium proxy |
| f5d | `earn_effect_norm` | S-IV (ORATS) | `impliedEarningsMove` / `absAvgErnMv` from `Summaries`+`Cores` — implied vs realised earnings move |
| f5e | `contango_signed` | S-IV (ORATS) | `contango` field from `Summaries` (signed short-term contango of ATM IV ex-earnings) |
| f6 | `gex_sign` | S-GEX (UW) | Sign of dealer gamma exposure at current spot from `/stock/{ticker}/spot-exposures/strike` |
| f7 | `gex_distance` | S-GEX (UW) | Distance from spot to zero-gamma flip, normalised by ATM 1σ (σ = ORATS `iv30d` for consistency) |
| f8 | `aggressive_flow` | S-FLOW (UW) | Sum of (premium × side) for trades passing strict filters from `/option-trades/flow-alerts` |
| f9 | `vwks` | S-FLOW (UW) | Volume-weighted Kelly score from `/stock/{ticker}/option-contracts` |
| f10 | `net_premium_z` | S-NETP (UW) | Z-score of net premium tick aggregation from `/net-prem-ticks` |
| f11 | `pcr_change` | S-NETP (UW) | Daily change in put/call ratio |
| f12 | `dp_imbalance` | S-DP (UW) | (dark-pool buy print volume − sell) / total dark-pool volume at NBBO edge |
| f13 | `congress_leader_signal` | S-SM (UW) | Aggregate signal from top-N congressional leader trades, lagged 45d (STOCK Act lag) |

---

## §13. Critical UW pitfalls — RULE (every signal-sleeve subagent must cite this)

Every Quants subagent working on a signal sleeve OR a sleeve that consumes one MUST cite which of these does NOT apply to its work, in the PR body.

1. **Never trade IV alone without flow + GEX context.** IV is a state variable, not a signal.
2. **Never aggregate retail-vs-institutional flow without strict size > OI + ask% ≥ 70% filters.** Retail flow is noise.
3. **Never use politician trades as entry triggers.** STOCK Act 45-day lag.
4. **Never trade dark-pool prints as a primary signal.** Non-stationary (Buti-Rindi-Werner 2022).
5. **Never over-rely on market-tide on calm days.** Directional alpha concentrated in stress regimes.
6. **Never ignore decay.** Cremers-Weinbaum level went from 63 → 14 → 0 bps/week (1996–2005). Walk-forward validate aggressively. The feature-card `performance.decay_curve_path` exists for this.
7. **Never mix horizons.** 0DTE signals → 0DTE trades. Monthly IV → swing trades. Most common amateur mistake.

---

## §14. claude-mem operating rules

claude-mem auto-captures via SessionStart / UserPromptSubmit / PostToolUse / Stop / SessionEnd hooks at user scope (`~/.claude-mem/`). It coexists with the project hooks above — no conflict.

| claude-mem captures | claude-mem does NOT capture |
|---|---|
| Tool-call observations ("ran ship_rule on run abc, got AUC=0.58") | Architectural rules (those live in `docs/`, version-controlled) |
| Mid-session decisions ("decided 4 HMM states not 3") | Irreversible decisions (those live in `LOCK-NN.md`) |
| What was attempted and what worked | Contracts between groups (`contracts.py` + `registry.yaml`) |
| Cumulative project flavour over weeks | The 12 sleeves / 6 signal sleeves / 9 indicators canon |

**Two house rules:**

1. **Session start:** *Read `CLAUDE.md`, `docs/sleeves/catalog.md`, `docs/indicators/catalog.md`, and the three most recent LOCK files. Summarise the current state of the registry.* Context starts with the bible, not the diary.
2. **Session end:** *Summarise what changed in code, what changed in `feature_registry`, and what hypotheses are still in `docs/indicators/discovery_inbox.md`.* claude-mem captures this cleanly into the next session.

---

## §15. AWS infrastructure (~$55–75/mo target, carry-forward)

| Component | Purpose | Spec | Cost |
|---|---|---|---|
| EC2 t3.small + Elastic IP | LangGraph runtime + IB Gateway sidecar | always-on | ~$15/mo |
| RDS Postgres t3.micro | LangGraph PostgresSaver checkpoints + state | always-on | ~$15/mo |
| ElastiCache Redis t3.micro | Hot UW snapshot cache, idempotency keys | always-on | ~$12/mo |
| S3 (`optionsrr-models`, `optionsrr-data`, `optionsrr-orats`) | Model artifacts + Parquet snapshots; ORATS 15-min intraday snapshots and historical chain backfill | pay-per-use | ~$5/mo |
| AWS Batch + Fargate Spot | Nightly backtests, weekly retrains, regime refit, **indicator-discovery swarm runs** | pay-per-use | ~$10/mo avg |
| Step Functions | Orchestrates Batch + promotion gates | pay-per-use | ~$2/mo |
| CloudWatch | Logs, Monitor CUSUM alarms | pay-per-use | ~$3/mo |

Terraform lives in `infra/`. Devs Infra Lead (Sonnet) owns it. **Never let any Quants subagent touch Terraform.**

Data costs separate (target ~$200/mo): ORATS Advanced Live Intraday, Unusual Whales, IBKR Market Data (live equity ticks/quotes via `ib_async`, no separate vendor). API keys in AWS Secrets Manager under `optionsr/prod/<vendor>/token` (`orats`, `unusual_whales`).

---

## §16. The single most important commitment

No signal, no matter how beautiful in a notebook, enters paper without a LOCK file with three Opus signatures (Auditor + Tester + Risk Reviewer). You will be tempted to bypass this for a "small" change. Don't.

OptionsR's M-A4 result — all three side models failing the ship rule — was a **successful outcome** of this constitution, not a failure. The system told the truth before capital was committed. OptionsRR exists to give the same machinery a richer signal layer (the 6 UW signal sleeves) **and** a wider indicator layer (the 9 carry-forward indicators plus new ones from the discovery swarm), so the 12 canonical strategy sleeves have a fair shot at clearing the bar.

If a sleeve still fails the ship rule under OptionsRR with its full signal + indicator stack — accept the verdict. Write the cemetery entry. Move on.

---

## Appendix A — First-three-days checklist

**Day 1**
- [ ] Phase 0 pre-flight + carry-forward triage; S3 + Postgres provisioned.
- [ ] Phase 1 repo skeleton; first commit.
- [ ] Stop. Constitution deserves a clear head.

**Day 2**
- [ ] Phase 2 docs (`three_groups`, `quants`, `devs`, `sleeves/catalog`, `signals/catalog`, `indicators/catalog`, `discovery_inbox`, `lessons`, `CLAUDE.md`).
- [ ] Phase 3 hooks + CI + LOCK-001..LOCK-008 + branch protection.
- [ ] Phase 4 claude-mem install + first `contracts.py` PR end-to-end.

**Day 3**
- [ ] Phase 5 indicator carry-forward (171 tests green) + feature registry seed (73 + 13 + 1 = 87 cards).
- [ ] Phase 6 AFML primitives.
- [ ] Phase 7 six signal-sleeve clients.
- [ ] Phase 8 Regime Agent end-to-end (Quants + Devs + Auditor).

By end of Day 3 the entire ship-rule machinery has been exercised. Days 4–7 are Sleeve A rebuild (Phase 9).

---

## Appendix B — Indicator-Discovery Swarm command reference

```
/indicator-swarm                 # Coordinator opens inbox, accepts up to N new ideas
/indicator-swarm propose <name>  # add a single candidate idea to discovery_inbox.md
/indicator-swarm researcher      # spawn Researcher-Opus subagents on all unscored proposals
/indicator-swarm skeptic         # spawn Skeptic-Opus on current proposal batch
/indicator-swarm implement <name>  # spawn Implementer-Opus on a PASSed proposal
/indicator-swarm status          # tabulate inbox, proposals, in-flight, merged
```

All run as subagents under the Quants Guild Lead whose sleeve scope is most relevant.

---

## Appendix C — Per-sleeve composition matrix (quick reference)

```
                   S-IV   S-FLOW  S-GEX   S-NETP  S-DP   S-SM
A      (trend L)    P      P       Reg     -       -      Q
A-195  (trend AMP)  -      -       P       P       -      -
A2     (trend S)    P-inv  P-put   Reg     -       C      Q-neg
B1     (dipbuy)     -      P       Reg     -       C      Q
B3     (capit)      -      -       Flip    Stress  -      -
MR     (pure)       -      -       Pos     -       -      -
QB     (quick bear) -      P-put   Reg     -       C      -
I39    (ORB+VWAP)   -      C       P       P       -      -
I78    (gamma pin)  -      -       P       P       -      -
0DTE                -      C       P       P       -      -
D      (iron cond)  Term   -       Pos-FF  -       -      -
M      (macro)      Term   -       Idx     Tide    Stress -

P = primary,  C = confirming,  Q = quality filter,  Reg = regime gate
Pos = positive-GEX-required,  Pos-FF = positive-GEX far-from-flip
Flip = near-flip-required,  Stress = stress-regime-only,  Idx = index level
Term = term structure,  P-inv / P-put = inverted / put-side primary
```

---

## Appendix D — UW endpoint reference card

```
S-IV    /stock/{ticker}/interpolated-iv     ΔCVOL, ΔPVOL, term structure  [Swing]
        /stock/{ticker}/greeks              call-put spread, smirk        [Swing/1-5d]

S-GEX   /stock/{ticker}/spot-exposures/strike    zero-gamma, walls        [ALL]
        /stock/SPY/spot-exposures/strike         index regime classifier

S-FLOW  /option-trades/flow-alerts (size>OI, ask≥0.7, ≤0.1 multileg, OTM)  [1-5d]
        /screener/option-contracts          daily watchlist gen           [1-5d/swing]
        /stock/{ticker}/flow-recent         5-day persistence test        [1-5d]
        /stock/{ticker}/option-contracts    VWKS                          [1-10d/swing]

S-NETP  /stock/{ticker}/net-prem-ticks      entry timing                  [0DTE/intra]
        /market/market-tide                 market-wide confirm           [0DTE/intra]
        /stock/{ticker}/options-volume      P/C shift                     [0DTE/intra]

S-SM    /insider/transactions               cluster opportunistic buys    [Swing]
        /congress/recent-trades             leaders only, repeat adds     [Swing]

S-DP    /darkpool/{ticker}, /darkpool/recent  large prints at NBBO edge   [1-5d conf]

Event:  /stock/{ticker}/earnings, /financials  calendar + fundamentals
```

---

## Appendix E — ORATS Advanced Live Intraday endpoint reference card

All endpoints under `https://api.orats.io/datav2/`. Auth: `token` query param from AWS Secrets `optionsr/prod/orats/token`. Cache 15-min TTL in Redis; snapshot to `s3://optionsrr-orats/snapshots/{ticker}/{tradeDate}/{HH}{MM}.parquet`.

```
ENDPOINT                 KEY FIELDS                                                   USED BY
────────────────────────────────────────────────────────────────────────────────────────────
/strikes                 callMidIv, putMidIv, callBid/AskIv, putBid/AskIv,            f3 volspread
  ?ticker=&tradeDate=    smvVol (ORATS final IV), delta, gamma, theta, vega, rho,    f5 smirk
                         phi, callValue, putValue, callOpenInterest, putOpenInterest,
                         callVolume, putVolume, stockPrice, spotPrice, residualRate,
                         extSmvVol

/monies/implied          vol5..vol100 (seed vol at each call delta), atmiv, slope,    f3 volspread,
  ?ticker=&tradeDate=    deriv, fit, calVol (smoothed ATM term IV), unadjVol,         f4 volspread_chg
                         earnEffect, residualYieldRate, mwVol

/monies/forecast         vol0..vol100 forecast at each delta                          [research only]
  ?ticker=&tradeDate=

/summaries               iv10d, iv20d, iv30d, iv60d, iv90d, iv6m, iv1y,               f5a term_slope_30_90
  ?ticker=                dlt5Iv30d, dlt25Iv30d, dlt75Iv30d, dlt95Iv30d,              f5d earn_effect_norm
                         exErnIv* (ex-earnings versions), impliedMove,
                         impliedEarningsMove, fwd30_20, fwd60_30, fwd90_60,
                         fwd90_30 (forward vols), contango, skewing, ieeEarnEffect,
                         annActDiv, annIdiv, borrow30, borrow2y

/cores                   assetType, priorCls, mktCap, cVolu, pVolu, cOi, pOi,         f1 dCVOL_z,
  ?ticker=                orFcst20d, orIvFcst20d, orIvXern20d, orIvXernInf,           f2 dPVOL_z,
                         iv200Ma, atmIvM1..M4, atmFitIvM1..M4, atmFcstIvM1..M4,       f5e contango_signed
                         dtExM1..M4, iRate5wk, iRateLt, slope, slopeInf, slopeFcst,
                         deriv, ivPctile1m, ivPctile1y, ivStdvMean, ivSpyRatio,
                         beta1m, beta1y, contango, divYield, divFreq, nextErn,
                         lastErn, absAvgErnMv, impliedIee, fcstR2, sector,
                         bestEtf, sectorName, orHv1d..orHv1000d, orHvXern* variants,
                         clsHv* (close-to-close hv), straPxM1/M2,
                         ernDate1..12 + ernMv1..12 (historical earnings moves)

/hist/dailies            clsPx, hiPx, loPx, open, stockVolume, unadj* variants        [backtests]
  ?ticker=&tradeDate=

/hist/hv                 orHv1d..orHv1000d, clsHv5d..clsHv1000d,                      f5c vrp_30d
  ?ticker=                with orHvXern/clsHvXern variants                            (iv30d - orHv30d)

/hist/divs               exDate, divAmt, divFreq, declaredDate                        [event filter]
  ?ticker=

/hist/earnings           earnDate, anncTod (Before=900, After=1630, During=1200,      [event filter,
  ?ticker=                Unknown=2359)                                                f5d normalizer]

/hist/splits             splitDate, divisor                                           [adjustments]
  ?ticker=

/ivrank                  iv, ivRank1m, ivPct1m, ivRank1y, ivPct1y                     f5b iv_rank_1y
  ?ticker=                Formula: (Current IV - Low) / (Max - Min)                   (use ivPctile1y
                                                                                       from /cores OR
                                                                                       ivPct1y here)
```

**Critical mapping (S-IV features → ORATS source):**
```
f1  dCVOL_z              /cores                 cVolu                 z-score over 60d
f2  dPVOL_z              /cores                 pVolu                 z-score over 60d
f3  volspread            /summaries             dlt25Iv30d - dlt75Iv30d
f4  volspread_chg        /summaries             Δ(dlt25Iv30d - dlt75Iv30d) over 5d
f5  smirk                /strikes               putMidIv(Δ-25) - callMidIv(Δ+25)
f5a term_slope_30_90     /summaries             iv90d - iv30d
f5b iv_rank_1y           /ivrank OR /cores      ivPct1y  OR  ivPctile1y
f5c vrp_30d              /summaries + /hist/hv  iv30d - orHv30d
f5d earn_effect_norm     /summaries + /cores    impliedEarningsMove / absAvgErnMv
f5e contango_signed      /cores                 contango  (signed)
```

**Rate limits + caching policy** (see §10 Phase 7):
- Live intraday refresh: 15-min Redis TTL on `/strikes`, `/monies/implied`, `/summaries`
- EOD snapshot: pull `/cores` once per ticker per `tradeDate`, persist to parquet
- Historical pulls (`/hist/*`): cache forever keyed by `(ticker, tradeDate)`
- Never bypass cache in feature builders — only the `orats_client.fetch()` wrapper may hit the API directly

---

Welcome to OptionsRR. All 12 sleeves restart from scratch. The 9 indicators are the floor. Add more.
