# LOCK-040 Amendment 001 — Research Governance: Family Mandates, Hypothesis Discipline, Correlation Gate, Indicator Library

**Status:** ACTIVE
**Date drafted:** 2026-06-22
**Operator:** Charles Lyding
**Amends:** LOCK-040 (Per-Quant Charter) — 2026-06-21
**Authority:** Master Plan v2 §4 (Quant Army populations), §5 (advancement gate), §8 (decisions & debt). LOCK-040 establishes the Quant Army as three peer quants with equal authority; this amendment governs *what they research and how they prove it*, leaving the per-quant operational charter (worktrees, branches, sign-offs) untouched.
**Folds:** —
**Superseded by:** —
**Supporting evidence:** `optionsr_logs/research/research_correlation_gate_methodology.md` (June 2026 memo, 132 lines, ~22 KB; cites Bailey/Lopez de Prado, D.E. Shaw, Millennium infrastructure literature, WorldQuant Brain criteria, AFML chapters 11/16)

---

## Context

LOCK-040 established three peer quants (Q-A, Q-B, Q-C) with equal authority to submit strategies through the advancement gate. The charter is silent on three structural questions that the build is about to force:

1. **What economic edge is each quant allowed to harvest?** Without per-quant mandates, three LLM-driven researchers converge on the easiest patterns and produce a structurally correlated book even if each individual strategy clears the gate.
2. **How is "correlated with what we already deployed" defined operationally?** The advancement gate references a correlation check but does not specify the basis, the window, the threshold, the tail-risk handling, or the cold-start fallback.
3. **What happens when a quant's mandate is saturated, and what happens when a quant invents a novel transformation that ought to be shared?** Without governance, indicators duplicate across strategy folders, the correlation gate degrades, and there is no audit trail for novel signals that become load-bearing.

This amendment closes all three. It does **not** modify the runtime trading stack, the advancement gate's existing statistical bars (DSR > 0.95, PBO < 0.10), or the per-quant operational charter from LOCK-040. It adds research-side governance that the Quant Army needs before the first strategy ships to paper.

The research memo cited above is the basis for §C in particular and is treated as supporting evidence, not as a separate decision artifact.

---

## Sub-decisions

### A1 — Three family mandates

Each quant is assigned exactly one **research family** at activation. The family is a structural mandate on the *economic mechanism* the quant is allowed to harvest. Families are chosen to be economically uncorrelated by construction:

| Quant | Family | Economic mechanism | Representative trade structures |
|---|---|---|---|
| **Q-A** | **Premium collection / vol selling** | Harvest the premium implied volatility commands over realized volatility; capture theta/dealer-hedging flow; monetize IV mean-reversion after stress | Credit verticals, iron condors, calendars, cash-secured puts, short strangles with defined risk |
| **Q-B** | **Directional / momentum / event** | Predict where price goes over the strategy's horizon; ride trend persistence, earnings drift, flow-driven repricing, and dealer-gamma-driven directional bias | Debit verticals, long calls/puts, diagonals, unusual-flow follow, gamma-flip directional plays |
| **Q-C** | **Mean-reversion / dispersion / relative-value** | Bet that mispricings revert: price extremes, vol-surface dislocations, dispersion between index and components, calendar RV, skew RV | Ratio spreads, butterflies, dispersion baskets, calendar relative-value, skew arb, statistical pairs |

**Family assignment is locked at quant activation.** Operator may re-mandate a quant to a different family only via a subsequent LOCK amendment that names the new family explicitly. A quant may not silently drift into another family by submitting strategies whose economic mechanism falls outside their mandate; the advancement gate rejects such submissions.

Rationale: real multi-strat shops (Millennium, Citadel, Balyasny, Point72/Cubist, ExodusPoint) enforce family mandates because pure idea-first models produce hidden factor concentration. With three quants and an LLM-driven research stack, the risk of convergence onto the easiest patterns is acute. Family mandates are the structural defense.

### A2 — Hypothesis file requirement

Every strategy submitted by any quant must register a **hypothesis file** at `src/optionsr/agents/strategies/<strategy_id>/hypothesis.md` **before any backtest result is computed**. The file contains three required fields:

1. **Economic mechanism** — a plain-English statement of why the strategy is expected to be profitable. Must name the specific market inefficiency being harvested (premium, momentum, mean-reversion sub-mechanism). One paragraph minimum, three paragraphs maximum.
2. **Data sources used** — the explicit list of feeds the strategy consumes (OHLCV bars via Massive, options chains + Greeks via ORATS, order flow via Unusual Whales, dealer positioning via SpotGamma, etc.). Each entry names the feed and the specific endpoint or field family used.
3. **Regime conditioning** — which regimes (as defined by LOCK-043 once ratified; placeholder taxonomy until then: low-vol/normal-vol/high-vol; positive-gamma/zero-cross/negative-gamma; trending/ranging) the strategy is *active* in and which it is *gated off* in. A strategy that claims to be active in all regimes is implicitly betting on no regime structure and is rejected at the advancement gate.

The hypothesis file is **append-only after the first backtest commit** that references it. Material changes to the economic mechanism require a new `hypothesis_v2.md` and a new strategy id; this prevents post-hoc rationalization of overfit results.

What the hypothesis file does **not** require: declaration of the transformation logic, the parameter values, or the ML wrapper choices. These live in code and are visible in version control. Narrating them in prose adds bureaucracy that will not be kept honest.

Rationale: AFML chapter 11 establishes that hypothesis-before-data is the single largest defense against the False Strategy paradox. Lopez de Prado's specific prescription is that the economic mechanism must be written down before any test statistic is computed. The append-only constraint operationalizes this for the OptionsRR research loop.

### A3 — Correlation gate

The advancement gate from LOCK-040 references a correlation check. This sub-decision specifies it operationally.

**Basis: factor-neutralized residual PnL correlation.** Each strategy's daily PnL is regressed against a minimum factor set: SPX market β, VIX level Δ, VIX skew Δ (25-delta risk reversal), and a generic momentum factor. The residual is the strategy's "alpha stream." Correlation is computed pairwise on these residuals, not on raw PnL. Raw PnL correlation is known to be unreliable for systematic short-horizon strategies (two strategies long the same instrument with different exit logic can show low historical PnL correlation but blow up together in live trading).

**Window: rolling 63 trading days, live PnL only.** Backtest PnL correlation is biased toward zero by overfitting (Lopez de Prado & Bailey, False Strategy Theorem, 2018) and is not admissible for the gate. For cold-start candidates with fewer than 63 days of live history, the fallback is **factor-exposure correlation** computed on whatever live history exists (minimum 21 days), supplemented by a backtest-based estimate that is **explicitly discounted by 30%** to account for overfitting bias.

**Threshold:**
- **Hard ceiling: 0.40 pairwise** on factor-neutralized residual PnL against any single deployed strategy. A candidate exceeding this against any existing strategy is rejected unless it provides Sharpe compensation of at least 0.5 above the current book average (Lopez de Prado SR×correlation indifference curve, Bailey & Lopez de Prado, *The Strategy Approval Decision*).
- **Steady-state target: book average pairwise < 0.25.** This is a target, not a hard rule; the operator reviews it as part of the daily ops briefing.

**Options-specific supplements (both apply):**
- **Net vega by tenor bucket overlap.** Compute aggregate net vega across the book in 5 tenor buckets (1W, 1M, 3M, 6M, 1Y+). A candidate whose net vega in any bucket exceeds 25% of the current book net vega in that bucket is treated as concentrated and requires operator override regardless of residual-PnL correlation.
- **Cornish-Fisher conditional tail correlation.** Compute correlation on the worst-decile days for the existing book. If a candidate shows unconditional residual correlation < 0.40 but conditional tail correlation > 0.70, it is treated as a 0.70-correlation strategy for admission purposes. This catches the classic options failure mode where two vol-selling strategies look uncorrelated in calm markets but collapse together in a VIX spike.

**Governing math:** Lopez de Prado's SR×correlation indifference curve is the dynamic admission rule. The 0.40 ceiling is the hard floor below which the curve operates; the curve may reject strategies with correlation below 0.40 if Sharpe contribution is insufficient.

Rationale: detailed in `optionsr_logs/research/research_correlation_gate_methodology.md`. The memo's recommendation of 0.40 (not the earlier informal 0.35) is calibrated to a 3-strategy book where every admitted strategy should provide meaningful marginal Sharpe; pure-WorldQuant 0.70 thresholds apply to thousand-signal libraries and are not appropriate here.

### A4 — Saturation rule

A quant's family is **saturated** when no viable candidate strategy in that family can clear the correlation gate against the existing deployed set. Saturation is a normal state, not a failure.

**Default behavior: quant goes idle.** The quant pauses new submissions in their assigned family. The operator decides among three resolutions:

1. **Wait** — accept that the family is full at current capacity caps; quant remains idle until a deployed strategy retires.
2. **Re-mandate** — assign the quant to a new family via a subsequent LOCK amendment. This is the explicit path; silent family drift is not allowed.
3. **Accept a replacement candidate** — see below.

**Replacement candidate path.** A quant may submit a strategy explicitly proposed as a *replacement* for a specific deployed strategy in their family. The replacement candidate must:

- Name the incumbent strategy it proposes to replace.
- Beat the incumbent on a defined metric chosen at submission time (Sharpe, Sortino, max drawdown, or DSR). The metric and the threshold are recorded in the candidate's hypothesis file.
- Clear the correlation gate against the full deployed set **excluding the incumbent**.
- Receive explicit operator approval, recorded as a decision artifact at `optionsr_logs/decisions/replacement_<incumbent_id>_by_<candidate_id>.md`. The advancement gate does not auto-approve replacement candidates even if all numeric criteria are met; the operator's signature is required.

Rationale: idle-by-default prevents family drift; replacement path keeps quants productive without silent mandate erosion. This matches the discipline of multi-strat pods where saturated PMs sit on capital rather than drift across mandates.

### A5 — Shared Indicator Library

#### A5.1 — Library structure

Technical indicators (squeeze detectors, momentum oscillators, vol estimators, Greek rollups, flow classifiers, regime overlays) live at the **platform level**, not inside any quant's strategy folder:

```
src/optionsr/research/indicators/
├── __init__.py
├── squeeze_ultra_v1.py
├── momentum_continuation_v1.py
├── yang_zhang_volatility_v1.py
├── ... (additional indicators as promoted; see A5.2)
└── tests/
    └── test_<indicator>_v<n>.py   (pinned reference outputs)
```

Each indicator file exposes a stable public interface (function or class) with versioned semantics. Material parameter changes that affect output require a new version file (`<name>_v2.py`); the prior version remains available and is not modified. Bug fixes that change output go through a separate **indicator correction** decision artifact at `optionsr_logs/decisions/indicator_correction_<name>_v<n>.md` and require backfill of any strategy that consumed the pre-fix output.

Each indicator file must have a corresponding unit test that **pins its output on a fixed reference dataset** — at minimum, 10 sample dates from SPY daily bars in a fixed historical window, with expected values to four decimal places. This pinning is what makes the indicator a governed artifact rather than a piece of incidental code.

Quants **consume** indicators via import (`from optionsr.research.indicators.squeeze_ultra_v1 import squeeze_state`) and **never reimplement** the same indicator in their strategy folder. The advancement gate rejects any strategy that contains a private copy of an indicator already in the shared library.

A quant may invent a strategy-private transformation that lives only in their strategy folder (`src/optionsr/agents/strategies/<id>/private_indicators/`). This is allowed and explicitly *not* governed by §A5.2 below; it remains private until the quant proposes promotion.

#### A5.2 — Promotion process

A quant who invents a novel transformation that produced live-validated edge may propose its promotion to the shared library. Promotion is **optional** (a quant may keep an indicator strategy-private indefinitely) and **gated** (acceptance is not automatic).

The six-stage lifecycle:

**Stage 1 — Local invention.** Indicator is implemented inside the strategy folder at `private_indicators/`. It is implicitly part of the strategy's code and goes through the normal advancement gate as part of the strategy.

**Stage 2 — Live validation.** The strategy using the indicator reaches paper or live tier and survives a minimum of **60 trading days of out-of-sample use**. The indicator's output is logged daily alongside the strategy's PnL during this period.

**Stage 3 — Promotion proposal.** The quant submits a proposal as a decision artifact at `optionsr_logs/decisions/indicator_promotion_<name>.md` containing:
- Mathematical definition (formula, parameters, edge cases)
- Proposed file name and version (`<name>_v1.py`)
- A unit test pinning output on a fixed reference dataset (matching A5.1 standards)
- A correlation matrix of the new indicator against every existing indicator in the shared library, computed on a 1-year SPY daily bar window
- Justification for distinctness if any pairwise correlation > 0.7 against existing indicators
- The live performance log from Stage 2

**Stage 4 — Review.** The Three-Opus Board reviews against four criteria:
- **Distinctness:** correlation < 0.7 against every existing library indicator on the 1-year reference window, OR a defensible reason why a higher-correlation variant is still useful (e.g., different parameter regime captures behavior the existing variant misses)
- **Reproducibility:** the pinned unit test runs and passes; a third party could re-implement from the documentation alone
- **Documentation quality:** the formula is clear, parameters are named and bounded, edge cases are spelled out
- **Operational safety:** no data dependencies the platform does not already have; no per-call costs that change the strategy's cost profile

The Board issues a written recommendation. The operator gives final approval.

**Stage 5 — Promotion.** On approval, the indicator file moves from `private_indicators/` to `src/optionsr/research/indicators/<name>_v1.py`. The decision artifact at `indicator_promotion_<name>.md` becomes the permanent record of inventor, validating strategy, and approval. All quants may now import it.

**Stage 6 — Versioning discipline.** Once promoted, the indicator is governed per A5.1: material parameter changes require `<name>_v2.py` plus a separate LOCK amendment; bug fixes require an indicator correction artifact and backfill review.

**Fast-path provision (for future scaling, not active today).** When promotion volume exceeds Board review capacity, a fast-path may be introduced for indicators that re-implement a canonically published formula (e.g., Yang-Zhang volatility, Corwin-Schultz spread). The fast-path requires only Stages 1, 3, and an abbreviated Stage 4 verifying the published reference. Activation of the fast-path requires its own amendment.

Rationale: real shops (AQR factor library, WorldQuant Brain) maintain promotion processes precisely because without them, indicators duplicate across researchers with slight parameter variations, the correlation gate begins lying (two strategies using near-identical signals show as uncorrelated because residual PnL diverges through path dependency), and there is no audit trail for novel signals that become load-bearing. The six-stage process is calibrated to add friction proportional to the load-bearing risk.

### A6 — Platform infrastructure forward references

This sub-decision is forward-only and creates no obligations beyond reference:

| Platform service | Status | LOCK reference |
|---|---|---|
| ML toolkit (AFML stack: meta-labeling, purged CV, fractional differentiation, triple-barrier, HMM regime features) | Required of all quants; build deferred | Future amendment or new LOCK |
| Execution discipline (DSR > 0.95, PBO < 0.10, paper-to-live degradation ≤ 50%, square-root market impact, survivorship correction) | Active in current advancement gate | LOCK-040 |
| Regime classifier (vol regime, gamma regime, trend regime, skew regime as platform-owned classification consumed by all quants) | Planned next | LOCK-043 (to be ratified) |
| Data access layer (OHLCV, options chains + Greeks, order flow, dealer positioning) | All quants have read access to all data | LOCK-029 amendment 001 (research-side data is platform shared) |

These services are platform infrastructure. They are not per-quant specialties. Every quant uses the ML toolkit; every quant clears the same execution discipline gate; every quant consumes the same regime classifier output once available.

---

## Manifest entry

Upon ratification, append to `optionsr_logs/decisions/lock_manifest.txt`:

```
<sha256>  LOCK-040_amendment_001_research_governance.md
```

The amendment is a separate manifest entry, not a modification of LOCK-040's existing entry, per Master Plan v2 §6.4 step 6 and the LOCK-023 / LOCK-029 amendment precedent.

---

## What this amendment does **not** change

- The runtime trading stack (LOCK-029 umbrella; L1–L6 ladder is unaffected)
- The per-quant operational charter from LOCK-040 (worktrees, branches, sign-offs, peer review)
- LOCK-041 (Quant Army worktree infrastructure)
- LOCK-042 (Retire Guilds)
- The advancement gate's existing statistical bars (DSR > 0.95, PBO < 0.10) — these are unchanged; the correlation gate in A3 is a supplement to, not a replacement for, the existing bars

---

## Open items deferred to subsequent decisions

- **LOCK-043:** Platform regime classifier service — definitions of vol/gamma/trend/skew regimes, output format at `agents/regime/state.json`, change-control discipline. Referenced in A2 and A6.
- **Future amendment:** Build-out of the platform ML toolkit at `src/optionsr/research/ml_toolkit/`. Referenced in A6.
- **Future decision artifact:** First indicator promotion under §A5.2 once a quant has a Stage 2-cleared candidate. Not blocked by this amendment.

---

*Drafted 2026-06-22. Ratified by operator 2026-06-22.*