# INDEPENDENT AUDIT — OptionsRR Data-Foundation Strategy (§12A DF-0…DF-6, SESSION-16/17)

**Auditor:** Fable 5 (independent pass, model `claude-fable-5`), 2026-07-22.
**Commissioned:** operator, SESSION-17, to verify the data-foundation strategy follows the project's
core idea, meets institutional-grade standards, and is grounded in the academic literature (Consensus +
alphaXiv connectors).
**Verdict:** **SOUND-WITH-CONDITIONS.**
**Evidence basis:** repo master plan §0/§2/§9/§12/§12A, `src/optionsr/lib/afml/gates.py`, `dsr.py`,
`minbtl.py`, `generated_manifest.py`, `config/generated_multiplicity.yaml`,
`optionsr_logs/generated_trial_manifest.json`, `tests/indicators/tos/test_truncation_invariance.py`,
`src/optionsr/ingest/massive_bars/underlying_features.py`,
`docs/architecture/model_risk_framework_sr26-2.md`, PROGRESS.md tail + 39 peer-reviewed/preprint sources.

> This artifact is the full Fable-5 report, committed as governance evidence per the SR-26-2 /
> OCC 2026-13 model-risk framework (independent review of a material methodology decision). Its binding
> conditions are folded into master-plan §12A DF-3/DF-4/DF-6.

## 1. HEADLINE VERDICT

**SOUND-WITH-CONDITIONS** — DF-0…DF-3 and DF-5 are faithful, overdue data-integrity work; DF-4 (opening
337 indicator sub-parts to LLM discovery) is defensible **only if** the multiplicity/look-ahead machinery
the plan itself names (A6 σ_trial/K_eff wiring, A3 R1-binding, R4 flags ON) is made a **hard precondition
of DF-6** — which, as written, it is not.

## 2. PER-AXIS FINDINGS

### (A) Core-idea fidelity — PASS with one structural objection
- DF-0/DF-1/DF-5 are exactly what the mission requires. SESSION-16's evidence (~17h/$150, 4 hypotheses,
  0 verdicts, every campaign BLOCKED-ON-DATA/UNDERPOWERED, plus the stale SPY-only cache producing a
  degenerate 150-trade false-negative campaign, CAMP-9159) shows the loop was burning credits on a
  dishonest substrate. Hard-pausing and installing a fail-closed data preflight (DF-1) is the
  deterministic-gate ethos applied to data. Not infrastructure for its own sake.
- DF-2/DF-3 complete data already owned — no new subscriptions, no scope creep. Correct.
- **Structural objection is DF-4(d).** LOCK-034 D2's "indicators are confirmation-only" was not just
  taxonomy — it was a multiplicity control keeping 337 sub-parts out of the primary search space. DF-4
  dissolves that boundary. Routing it through a charter LOCK is correct governance, but the operator
  should ratify knowing it trades a structural control for search breadth **on the shorter (≤10y bars)
  panel** — the regime §12 row 3 already calls structurally hard at the DSR bar.
- Prereg/no-look-ahead discipline preserved in form (prereg-first git order, every-grid-cell-counted
  n_study LOCK-031 D2, monotonic reset-protected cumulative-configurations floor LOCK-035 [27 configs /
  7 campaigns], cemetery moratoria, pre-Board replication at the pinned commit). Ahead of most published
  practice. The two channels it does NOT count are the crux of §3.

### (B) Institutional-grade rigor — strong skeleton, three inert organs
- The DSR implementation is faithful to Bailey–López de Prado [1] (verified line-by-line in `dsr.py`);
  `minbtl.py` correctly implements the False-Strategy Theorem [2]. UNDERPOWERED (report, no-FAIL,
  no-cemetery) semantics are a genuinely good design — they prevent cemetery-poisoning by underpowered nulls.
- **Three controls the enlarged search space needs are merged-and-inert:** (i) `deflated_sharpe(trial_sharpes=…)`
  is coded but **unwired** — `gates.py:473/565` pass no trial Sharpes, so σ_SR falls back to estimation
  error, i.e. the gate assumes trials differ ONLY by noise — precisely what an LLM mining 337 heterogeneous
  features violates; σ_trial unmeasured (n=4 pathological); K_eff not built [6]. (ii) R1 falsification is
  report-only pending A3 — a falsified survivor can still reach the promo PR. (iii) R4 LLM look-ahead
  controls (FinCAD suppression, pre-2007-citation requirement) are default OFF.
- SR 26-2 doc is honest. Refinement: classifying the gate as "control, not model" holds only while the
  gate's own inputs (n_study, σ_SR) are validated — an unmeasured σ_trial is model risk INSIDE the control.
- **Quantitative finding (new, checkable):** under the LOCK-035 cumulative floor,
  `false_strategy_min_backtest_length` at SR*=1.0 gives minBTL ≈ 4.1y at N=27, ≈ 6.4y at N=100, ≈ 8.6y at
  N=337, ≈ **10.6y at N≈1,000 — exceeding the 10.0y bars panel**. So the indicator-discovery budget is
  finite: once the generated family accrues a few hundred–1,000 cumulative configurations, every
  subsequent bars-floored campaign is structurally UNDERPOWERED forever. Honest (the gate says so), but a
  rationed budget, not an open frontier — the plan nowhere states this.

### (C) Academic grounding — instincts literature-consistent; sequencing is not
The literature demands multiplicity control **before and during** search, not retrofitted after
[1][2][3][4][10]; the plan's own DF-4(c) says this, but the enforcement items are outside the DF-6 resume gate.

## 3. ACADEMIC EVIDENCE TABLE

| # | Claim | Verdict | Citations |
|---|---|---|---|
| 1 | Multiple-testing controls for a 337-feature LLM-amplified search; is "widen n_study/DSR" sufficient? | **Qualified.** DSR-style deflation is the right family [1][2], but the count must reflect all trials incl. unreported/considered [3][4][10], effective (clustered) counts [6], and empirical cross-trial dispersion — not the noise-only fallback wired now. Config-counting is a lower bound; "widen n_study" as a slogan is insufficient without K_eff + σ_trial + PBO/CPCV [2][9]. | [1][2][3][4][6][9][10] |
| 2 | Is DSR>0.95 the right ship metric at this search intensity? | **Supported as one leg, not alone.** [1]; pair with power/min-length & serial-correlation-aware inference [2][38][39]. HLZ t≥3.0 [3] / Chordia t≥3.4–3.8 [10] imply a per-study floor of 27 with noise-σ fallback is too lax; the four-metric stack + BH-FDR + minBTL + falsification + replication reaches the t≥3 spirit **only when R1 binds and σ_trial/K_eff are wired**. | [1][2][3][10][38][39] |
| 3 | Is truncation-invariance an adequate causality guarantee for precomputed indicator features? | **Qualified.** Genuine, non-vacuous proof of *transform* causality. Does NOT cover input-side PIT: retroactive corp-action adjustment, PIT universe for cross-sectional features, execution-timestamp alignment, delisting retention — where missing delist returns are large/negative [30][31] and survivorship truncation manufactures spurious predictability [32]; short-premium payoffs worsen it (repo DU-4, open). | [30][31][32] |
| 4 | Close-to-close hv_20d/hv_60d vs range-based estimators | **Contradicted (as-specified) — range-based is materially better and free here.** Close-to-close imprecise; Garman-Klass/Parkinson ~5–7x efficiency [17]; robust to microstructure noise [18][19]; Yang-Zhang handles overnight gaps/drift [18] and wins forecasting comparisons [20]. Massive OHLC is complete in the lake — closes-only discards free precision and attenuates vol-regime ICs (errors-in-variables). | [17][18][19][20] |
| 5 | Economic foundation (VRP, vol-regime, gamma/flow) | **Supported with caveats.** VRP robustly documented/risk-premium-grounded [21][22][26], cross-sectional delta-hedged predictability [23]; caveats: time-variation/insignificance windows [24], microstructure noise [25]. Dealer-gamma real but intraday [27][28][29] (GEX sleeve capture-dependent, set aside). **Payoff-transport gap stands: all evidence is delta-hedged/straddle/variance-swap; literature silent on defined-risk verticals/condors — only the un-run R5 closes it.** | [21]–[29] |
| 6 | Is "expect a survivor: NO" calibrated? | **Supported — correctly calibrated, arguably the only defensible prior.** Median 73% backtest→live Sharpe deterioration [7]; backtest Sharpe barely predicts OOS (R²<0.025) [8]; 26% OOS / 58% post-publication decay [11]; ~45% false rejections absent MHT control [10]. Counterweights exist [12][14][16], but for a new machine-mined discovery at net-of-cost Sharpe>1 / DSR>0.95 on ≤10–19y panels, "NO" is right; on the 10y bars panel, lower still. | [3][7][8][10][11][12][13][14][15][16] |
| 7 | Does opening 337 features + LLM generation preserve prereg? | **Qualified — preserved in form, two uncounted snooping channels remain.** (i) LLM implicit search (features considered, not run) is uncounted [3][4]. (ii) LLM pretraining is look-ahead INTO the prereg: a model that has read 2007–2026 history + the anomaly literature can "pre-register" hindsight — a demonstrated failure mode with detection/mitigation [33][34][35]; reported LLM-agent alpha ≠ deployment evidence [37]; safe frameworks constrain generation + enforce dedup/FDR [36]. (iii) Adaptive reuse of one frozen panel is PBO [2][9] — R3 HELD. Today R4 is OFF, K_eff absent. | [2][3][4][9][33][34][35][36][37] |

## 4. TOP RISKS (ranked)
1. **Sequencing risk — the biggest.** DF-6's gate is "DF-1…DF-4 land." The items that make DF-4 safe
   (A6 wire trial_sharpes/measure σ_trial/K_eff/n_study policy; A3 R1 binding; R4 flags ON) are named but
   **not DF-6 preconditions** (DF-4(c) is a one-clause sub-bullet with no acceptance criterion). Opening
   the search space before the controls bind is exactly how false discoveries are manufactured
   [1][2][3][10]. Partially mitigated on paper; not mitigated in the gate.
2. **LLM pretraining look-ahead into prereg** — controls merged but default OFF while handing the LLM 337
   new features [33][34][35].
3. **Structural underpowering on the bars panel** — indicator campaigns cap ~10y; monotonic family floor
   pushes minBTL past the panel at N≈10³ cumulative configs. Not acknowledged in DF-4.
4. **Close-to-close-only realized vol in DF-3** — free, material precision loss vs YZ/GK from OHLC already
   in the lake [17][18][20]; biases the very conditioning DF-3 exists to unblock.
5. **Delisting/survivorship (DU-4) unverified** as discovery moves onto bars-derived features [30][31][32].
6. **Panel-reuse without binding PBO/CPCV** (R3 HELD) [2][9].
7. **σ_SR units reconciliation** (annualized vs per-period) when trial_sharpes is wired — keep a blocking check.

## 5. CONCRETE RECOMMENDATIONS
1. Amend §12A: **DF-6 preconditions = DF-1…DF-4 + A3 ruled + R4 flags ON + the A6 minimum slice** (wire
   `trial_sharpes` at `gates.py:473/565` units-reconciled; measure σ_trial on first ~100 clustered trials +
   publish power). If declined, record the deviation IN the IND-10 LOCK.
2. In the IND-10 LOCK, **pre-register a feature taxonomy** (337 → 21 clusters + declared families);
   estimate **K_eff by correlation clustering** [6]; publish both raw cumulative floor AND K_eff with every verdict.
3. **State the discovery budget** in DF-4 (structural ceiling ≈10³ configs at SR*=1.0 on the 10y panel);
   ration grid sizes; require mechanism-grounded prereg (R4 pre-2007 citation); aim the widest searches at
   the 19.47y chain panel (~10⁵-config headroom).
4. **DF-3: add Yang-Zhang (and optionally Garman-Klass)** columns from the same Massive OHLC alongside
   close-to-close (keep cc for ORATS parity) [17][18][20].
5. Make **DU-4 a precondition for indicator-family campaigns** [30][31][32]; verify Massive histories
   include delisted tickers.
6. Surface the report-only PBO diagnostic in every indicator-campaign packet; press R3 (binding PBO/CPCV)
   before any indicator-family survivor binds [2][9].
7. n_study policy (A7): **hybrid floor** = max(per-study grid, cumulative generated-family configs, K_eff of
   the clustered programme) — ruled by LOCK before DF-6.
8. Keep DSR>0.95 as ONE leg [1]; the actual hurdle is the stack + R1-binding + replication answering HLZ
   [3] — do not ship on DSR alone; publish MDE/power beside every DSR.

## 6. WHAT COULD NOT BE VERIFIED
- S3/lake contents directly (relied on the 11-agent lake-confirmation results in §12A).
- Whether Massive bar history includes delisted tickers (DU-4) — open; flagged as a precondition.
- ORATS `hvs` methodology (close-to-close vs intraday conventions) — DF-3 recommendation does not depend on it.
- Execution-timestamp alignment in the campaign sim (signal-at-close-t vs earliest-fill-t+1) — worth a
  one-time verification before indicator campaigns run.
- σ_trial's actual value — unmeasured (n=4 pathological); precisely why A6 should gate DF-6.
- One Consensus query was rate-limited twice before succeeding; all literature claims are backed by
  returned results, none from memory.

## 7. REFERENCES
1. The Deflated Sharpe Ratio (Bailey & López de Prado, 2014, J. Portfolio Management)
2. Computing the Probability of Overfitting / PBO-CSCV (Bailey, Borwein, López de Prado & Zhu, 2013)
3. … and the Cross-Section of Expected Returns (Harvey, Liu & Zhu, 2016, RFS)
4. Backtesting (Harvey & Liu, 2015, J. Portfolio Management)
5. Lucky Factors (Harvey & Liu, 2021, JFE)
6. Detection of false investment strategies using unsupervised learning (López de Prado & Lewis, 2019, Quant. Finance)
7. Quantifying Backtest Overfitting in Alternative Beta Strategies (Suhonen, Lennkh & Perez, 2017)
8. All That Glitters Is Not Gold (Wiecki et al., 2016, J. Investing)
9. Backtest overfitting in the ML era (Arian et al., 2024, Knowledge-Based Systems)
10. Anomalies and False Rejections (Chordia, Goyal & Saretto, 2020, RFS)
11. Does Academic Research Destroy Stock Return Predictability? (McLean & Pontiff, 2016, J. Finance)
12. Anomalies across the globe: once public, no longer existent? (Jacobs & Müller, 2020, JFE)
13. When do systematic strategies decay? (Falck, Rej & Thesmar, 2022, Quant. Finance)
14. Publication Bias and the Cross-Section of Stock Returns (Chen & Zimmermann, 2019, RAPS)
15. Understanding Alpha Decay (Pénasse, 2022, Management Science)
16. Does Peer-Reviewed Research Help Predict Stock Returns? (Chen, Lopez-Lira & Zimmermann, arXiv 2212.10317)
17. Properties of Range-Based Volatility Estimators (Molnár, 2012, Int. Rev. Financial Analysis)
18. Testing range estimators of historical volatility (Shu & Zhang, 2006, J. Futures Markets)
19. Range-Based Estimation of Stochastic Volatility Models (Alizadeh, Brandt & Diebold, 2002, J. Finance)
20. Forecasting volatility using return and range-based models (Raju et al., 2017 — Yang-Zhang favored)
21. Variance Risk Premiums (Carr & Wu, 2009, RFS)
22. Delta-Hedged Gains and the Negative Market Volatility Risk Premium (Bakshi & Kapadia, 2003, RFS)
23. Option Return Predictability (Cao et al., 2017, RFS)
24. Exploring the Variance Risk Premium Across Assets (Heston et al., 2023)
25. Very Noisy Option Prices and Inference Regarding the VRP (Duarte, Jones & Wang, 2024)
26. The Pricing of Tail Risk and the Equity Premium (Andersen, Fusari & Todorov, 2019, JBES)
27. Hedging demand and market intraday momentum (Baltussen et al., 2021, JFE)
28. Gamma Fragility (Barbon & Buraschi, 2020)
29. The Impact of Option Hedging on Spot Market Volatility (Anderegg et al., 2022, JIMF)
30. The Delisting Bias in CRSP Data (Shumway, 1997, J. Finance)
31. The Delisting Bias in CRSP's Nasdaq Data (Shumway & Warther, 1999, J. Finance)
32. Survivorship Bias in Performance Studies (Brown, Goetzmann, Ibbotson & Ross, 1992, RFS)
33. Summoning the Oracle to Slay It: Mitigating Look-Ahead Bias in Financial Backtesting with LLMs (arXiv 2605.24564)
34. Detecting Lookahead Bias in LLM Forecasts (arXiv 2512.23847)
35. MemGuard-Alpha (arXiv 2603.26797)
36. Hubble: LLM-Driven Agentic Framework for Safe Alpha Factor Discovery (arXiv 2604.09601)
37. The Alpha Illusion (arXiv 2605.16895)
38. Sharpe Ratio Inference: A New Standard (López de Prado et al., 2026)
39. Robust Performance Hypothesis Testing with the Sharpe Ratio (Ledoit & Wolf, 2008, J. Empirical Finance)
