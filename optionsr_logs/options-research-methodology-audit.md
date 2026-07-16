# Methodology Audit: Autonomous Options-Research System

**Date:** July 16, 2026
**Basis:** Peer-reviewed evidence retrieved via Consensus and arXiv/alphaXiv academic search.

**Scope note:** peer-reviewed evidence on several of the exact design choices under audit (meta-labeling, CPCV embargo sizing, "IV rank" specifically) is thin; where that is the case it is stated explicitly rather than extrapolated. Evidence strength is graded strong / moderate / thin per verdict.

---

## Q1. Meta-labeling over technical primaries — **QUESTIONABLE**

*(Architecture: sound, moderate evidence; the primary-signal premise: contradicted by the weight of evidence, strong.)*

Split this in two. The meta-labeling *architecture* — primary decides side, ML layer sizes confidence — has support, but almost entirely from practitioner/framework literature rather than adversarial peer review: [Meta-Labeling: Theory and Framework](https://consensus.app/papers/details/dcc28abe86fc5bb88e679484a03d8b03/?utm_source=claude_desktop) shows in controlled experiments that meta-labeling improves Sharpe and drawdown of a *given* base strategy [1]; a student replication found event-sampling + triple-barrier + meta-labeling improved Bollinger-band strategies [2]; and CUSUM-sampled triple-barrier labels beat time-bar/next-bar prediction after costs in crypto [3]. Critically, meta-labeling filters and sizes an existing edge — it cannot manufacture one. And the link between classification metrics and P&L is statistically significant but *weak* (low correlation coefficient) [4], so a good AUC on the meta-labeler is only loosely evidence of tradeable edge.

The primary-signal premise is where the literature is against you. After data-snooping corrections (White's Reality Check, SPA, stepwise FDR), technical-rule profitability in mature, liquid US markets is largely gone: the best of 7,846 rules on the DJIA fails once snooping is accounted for in the recent period [5]; FX rule profits weakened materially over time [6]; only 2 of 17 US futures markets showed significant net profits [7]; across 41 country indices, predictability "diminishes drastically over time," markets turn unpredictable in the final years, results are "very sensitive to moderate transaction costs," and recently-best rules underperform buy-and-hold out-of-sample [8]. Studies on large-cap US names (AAPL/MSFT/NVDA, 2000–2022) found *no* rules profitable in-sample and out-of-sample after snooping corrections [9]; in China, surviving rules went negative out-of-sample after costs [10]; in crude oil, no persistence in rule performance [11]; in FX, rules are profitable only episodically, consistent with adaptive markets [12]. The residual positive evidence sits in emerging/young/less-liquid markets [13][14] — largely outside the ≥$10, ≥$10M-ADV US universe.

**Out-of-sample success rates after costs, per the literature:** roughly 0–12% of technical rule families survive snooping + cost corrections in liquid US equities/futures post-2000, and survivors show no persistence [5][7][8][9][11]. The saving grace: P&L is expressed through IV-conditioned option structures, so realized edge may come from vol premia (Q5) rather than direction. Test that attribution explicitly.

## Q2. Multiple-testing stack — **SOUND**

*(Moderate-to-strong evidence; ahead of common practice, with three gaps.)*

The stack (BH-FDR q=0.10 screen → DSR>0.95 vs a permanent, never-resetting trial ledger → pre-registration → cemetery → family dedup) implements essentially everything the core literature demands: DSR against the trial count [16], recognition that ~7 trials suffice to find a 2-year SR>1 backtest from zero true edge and that a minimum backtest length (MinBTL) exists for a given trial count [17], Sharpe haircuts under multiple testing [19], and t≈3.0+ hurdles for new discoveries [20], with empirically derived hurdles of t≈3.4–3.8 and an estimated ~45% false-rejection rate for uncorrected research [21]. A never-resetting cumulative count is *conservative* — the right direction. (Counterpoint for calibration: some argue published-predictor FDR estimates are overstated [27], so the bar being high is a feature, not a bug.)

Gaps vs current best practice:

1. **No PBO/CSCV.** Probability of Backtest Overfitting via combinatorially symmetric cross-validation is the standard complement to DSR [18], and simulation work shows CPCV+PBO+DSR jointly discriminate overfit strategies far better than walk-forward alone [23]. CPCV is already running — computing PBO from the same splits is nearly free.
2. **Trial-count clustering.** DSR's trial count should be the number of *effectively independent* trials; the ONC clustering algorithm exists precisely to compute this and feeds the DSR [24]. The dedup ledger approximates this crudely; correlated-but-not-duplicate hypotheses will overstate N (conservative) but also distort the variance-across-trials input to DSR (not necessarily conservative).
3. **No power/Type-II control.** Harvey & Liu's double-bootstrap framework sets hurdles balancing false discoveries against *missed* discoveries [22]; the "underpowered" verdict is good but should be quantified (MinBTL-style [17]) rather than binary. Also adopt the recent Sharpe-inference corrections for non-normal, serially correlated returns [25] — highly relevant to condor return distributions — and the practitioner guidance consolidating this [26].

## Q3. Purged CPCV + 1% embargo — **QUESTIONABLE** on the embargo constant; purging design is sound

*(Evidence: thin — this is the least-studied element of the stack.)*

CPCV with purging demonstrably dominates K-fold and walk-forward on PBO and false-discovery prevention in controlled synthetic environments [23]. Purging on *label end-times* (which the system does) is the load-bearing leakage control for triple-barrier labels. But the "1% embargo" is a heuristic from López de Prado's book, not a derived quantity, and no peer-reviewed study calibrating embargo size to label horizon was found. Reason it through instead: the embargo exists to absorb serial dependence *beyond* label overlap. The max label horizon is ~40 trading days (8-week holds). On a 10-year panel (~2,500 obs), 1% ≈ 25 days < 40 — insufficient; on 20 years it's ~50 days — barely adequate. Worse, the features include a 252-day IV percentile and long EMA stacks, whose autocorrelation extends far beyond any practical embargo; no feasible embargo covers that, which means the effective sample size is smaller than the event count implies.

Recommendations: (a) set embargo = max(label horizon, feature half-life you're willing to tolerate), i.e., ≥ 40–60 trading days explicitly, not a percentage; (b) validate empirically with leakage probes — shuffled-label tests and decision-time leakage benchmarks of the kind proposed in the recent paired-evaluation literature ([When Alpha Disappears](https://www.alphaxiv.org/abs/2605.23959)) [28]; (c) recognize cross-sectional leakage: CPCV splits time, but ~8,000 tickers sharing market regimes are not 8,000 independent draws — uniqueness weighting helps, but report effective N.

## Q4. Ship-rule thresholds — **SOUND but incomplete**

*(Moderate evidence; one metric is weakly informative, one gap for spread payoffs.)*

The individual numbers are defensible. AUC ≥ 0.55 is a realistic floor for daily-horizon financial classification, but AUC correlates only weakly with strategy P&L [4] — keep it as a sanity gate, not a selection criterion. Path-IC ≥ 0.04 is consistent with the fundamental-law heuristic (IC 0.04 × √600 events/yr ≈ IR 1.0), i.e., internally consistent with the Sharpe gate. Annualizing by √(events/year) instead of √252 is correct and conservative for event-driven strategies. DSR > 0.95 against the cumulative ledger is textbook [16].

Two problems. First, calibrate expectations for what "pass" means live: across 215 bank-marketed systematic strategies, the *median* Sharpe deterioration backtest→live was 73%, worse for complex strategies (by >30ppt) [30]; across 888 Quantopian algos, backtest Sharpe predicted out-of-sample Sharpe with R² < 0.025 [29]. A post-cost backtest Sharpe of 1.0 at the gate is a live expectation of ~0.3–0.5. If that's below the hurdle, the gate is too loose — consider shipping at ≥1.5 post-cost, or explicitly planning capital for a haircut. Second, Sharpe/AUC/IC are all central-moment metrics; condors and credit verticals have high win rates with fat left tails, exactly the shape where Sharpe inference misleads [25]. Add tail gates: CVaR/max-loss per event, skew-adjusted PSR (the DSR machinery already ingests skew/kurtosis — verify it is fed strategy-level, not fold-averaged, moments), and a minimum event count from a formal power calculation [17][22].

## Q5. Which edge classes are real at EOD, 2-day–8-week horizons — mixed verdicts

- **Variance-risk-premium harvesting (short delta-hedged vol): SOUND gross, QUESTIONABLE net — strong evidence on both halves.** The negative VRP in index and single-name options is one of the best-documented facts in the field [32][33]. Cross-sectional delta-hedged option strategies show large gross spreads, some claiming survival after costs with Sharpe > 2 [34]. But the most direct recent test: of 24 delta-hedged option anomaly portfolios, *17 were significant gross and zero survived transaction costs* without dedicated cost-mitigation, which restored only 7 [35]. Post-2015 decay is real at the index level: 2006–2020 realized S&P 500 VRP was statistically indistinguishable from zero [36], and index straddle returns became less negative over the post-GFC era [49]. Single-name VRP persists but is a cost problem, and much of it is earned *overnight* [37] — which the EOD-to-EOD holding structure actually captures. Conditional versions (IV high relative to matched moneyness/RV) strengthen it [38].
- **IV-rank/percentile mean reversion: literature is thin on "IV rank" as such — flagged explicitly.** The nearest well-documented relatives are the IV–RV gap and conditional-IV-quantile strategies [38], which support the *direction* of the cheap-IV→debit / rich-IV→credit rule, but no peer-reviewed study validates 1-year IV percentile per se as a standalone signal. Treat it as plausible-but-unvalidated.
- **Term-structure carry: SOUND — strong evidence, with a maturity caveat.** IV term-structure slope robustly predicts straddle returns cross-sectionally: high-slope minus low-slope straddle portfolios earn large, factor-unexplained spreads [39], on the order of 7%/month gross with Sharpe ≈ 2 for *short-dated* straddles — and, importantly, *no* predictability for longer-dated straddles [40]. Index-level slope (VIX term structure) predicts variance-asset returns [41], and volatility carry works as a strategy class [42]. The 7–21 DTE bucket is where this lives; the 30–45 DTE bucket is where it demonstrably fades [40].
- **Event/earnings IV: SOUND but two-sided and cost-hungry — strong evidence.** Pre-earnings long straddles earn *positive* returns (+3.3% over days −3 to 0) because the market underestimates announcement uncertainty [43][44][45]; the post-announcement crush rewards short-vol entered just before [47]. Ex-ante structure signals exist in the data (historical vs implied earnings move [45]; concave IV curves flag event risk and predict straddle underperformance [48]). Caveats: profits concentrate in small/illiquid/high-spread names [44], retail loses 5–14% around announcements largely *to spreads and mistiming*, with market makers the beneficiaries [46] — the same costs apply here; and short-dated short premium around events carries assignment/pin risk an EOD system observes only once a day [47].
- **Trend/momentum expressed via defined-risk spreads: thin literature, and the adjacent evidence is negative.** No credible peer-reviewed study of technical/momentum signals monetized through option spreads at these horizons was found. The direction-signal evidence is Q1's (weak post-2000 in liquid US names [5][8][9]), and published equity anomalies generally net ~4bp/month after real costs [73]. Don't extrapolate; treat this class as unproven.

Also relevant everywhere in this question: apparent EOD "mispricings" partly evaporate under microstructure scrutiny — noisy option quotes inflate measured premia and mean reversion [50].

## Q6. EOD-quote fills — **QUESTIONABLE as currently framed**

*(Moderate-to-strong evidence; the bias direction depends on the fill rule.)*

What the literature actually says: quoted spreads materially overstate what executable traders pay — effective spreads average roughly half of posted in equities [52], and in options, effective spreads adjusted for execution timing are ~1/3 smaller than conventional measures on average and up to 5× smaller for timing-aware flow [51]. But that discount is earned by *intraday* execution timing, which this system structurally cannot do — so don't borrow it. Meanwhile, midpoint-referenced measures are themselves biased: the midpoint systematically misstates value (bias 13–18% typical, up to ~97% for low-priced instruments) [53], and end-of-day option quotes are asymmetrically skewed by market-maker inventory (asks more shock-sensitive than bids), distorting anything computed from EOD mid-quotes [54]. Option spread levels also shifted regime with multiple-listing competition [56][55] — 2007-era costs are not 2026 costs.

Net assessment: (a) if the backtest charges full EOD NBBO spread on entries, it likely *overstates* costs modestly (edge understated) — acceptable conservatism; (b) if it fills at or near EOD mid, it *understates* costs badly for an EOD trader; (c) the subtler, nastier bias: signals, fills, and P&L marks all derive from the same noisy EOD quote snapshot, which manufactures spurious mean-reversion edge — the exact biases documented in [50][53][54]. "Conservative stop-fill accounting" addresses stops but not this marks-signal coupling. Fix: compute signals from day t quotes but fill and mark from day t+1 quotes (entry is already t+1 — extend it to marking), and stress every survivor at 100% / 75% / 50% of quoted spread.

## Q7. No flow/GEX data — exposure is **modest at these horizons**

*(Moderate evidence.)*

The strongest documented flow edges need data the system doesn't have and mostly operate at horizons shorter than its own: signed open-buy put-call ratios predict ~40bp next-day, >1% next-week — but that's *non-public* signed volume [57], and the informative components are open-buy trades [58], with theory and evidence that informed traders route to options [59]. Option-induced stock order imbalance predicts cross-sectional returns [60], and index put flow predicts weekly index returns [61]. Dealer-gamma effects are predominantly *intraday* phenomena (intraday momentum from short-gamma hedging [62]; gamma-imbalance-driven intraday momentum/reversal and fragility [63]) — inaccessible to an EOD system regardless of data.

Two mitigations from existing data: net gamma exposure constructed from *open interest and greeks* — i.e., computable from EOD chains — predicts cross-sectional stock returns (low-net-gamma stocks outperform) [64]; and call–put IV spreads (volatility spreads), pure IV-surface objects, predict returns especially into earnings [65]. More broadly, at multi-day-to-multi-week horizons the majority of documented option-market predictability loads on surface shape already in hand: skew predicts returns [66], and the surface's term/skew structure transmits information cross-sectionally [67]; option volume imbalance adds mainly short-horizon increments [68]. Conclusion: the honesty is warranted, but the missing data is not the binding constraint at 2-day–8-week horizons; the OI-based GEX proxy [64] is free alpha being left out.

## Q8. Failure modes the controls do NOT cover — the literature's list

1. **Calendar alpha decay.** Anomaly returns fall 26% out-of-sample and 58% post-publication [69]; decay worsens ~5ppt of Sharpe per publication-year, driven by crowding *and* overfitting-sensitivity variables [71]; most accounting anomalies fail when extended backward or forward in time [72]; net of real costs the average published anomaly earns ~4bp/month [73]. The gates test whether an edge *was* real in 2007–2026, not whether it still exists in 2026. Nothing in the ship rule weights recency.
2. **Complexity penalty.** Live-vs-backtest Sharpe deterioration is >30ppt worse for the most complex strategies [30] — a 340-feature GBM meta-labeler is in the penalized class. Hidden trials from seeds/hyperparameters/early-stopping are trials the ledger doesn't count.
3. **Backtest metrics don't transfer.** Backtest Sharpe has near-zero predictive power for out-of-sample performance (R²<0.025); higher moments and drawdown behavior predict better [29] — the gates don't use them.
4. **Marks-noise coupling** (Q6): signal, fill, and mark from one noisy quote snapshot fabricates edge [50][53][54]. Truncation-invariance CI tests catch look-ahead, not this.
5. **Regime non-representativeness.** 2007–2026 spans ZIRP, two vol regime breaks, and the post-2022 0DTE migration that structurally changed where single-name premium sits — a US-only concern that US-only data can't diversify. (Documented decay of index VRP post-2006 [36][49] is the visible symptom.)
6. **Instrument-level frictions absent from EOD data:** early assignment on short legs (documented to make short-premium-near-expiry unviable in backtests that model it [47]), dividend risk, and pin risk [63].
7. **Semantic hypothesis drift.** Cemeteries stop exact re-mining; they don't stop resurrecting a dead idea in new clothes. Cluster trials (ONC [24]) rather than string-matching them.

---

## Ranked: 5 highest-impact changes the evidence supports

1. **Re-anchor edge attribution from direction to premia.** Require every shipped strategy to decompose P&L against passive benchmarks of the documented edge classes (short single-name VRP, term-structure carry, pre/post-earnings vol) [32][34][39][40][44]; ship only strategies whose alpha survives *relative to* the matching passive premium, not relative to zero. The technical-direction layer is the component the literature most strongly contradicts [5][8][9]; the IV layer is the component it most strongly supports. This flips the evidentiary weakest link out of the load-bearing position.
2. **Fix the EOD fill/mark coupling and cost calibration.** Mark and fill from t+1 quotes rather than the signal-day snapshot; charge a calibrated fraction of quoted spread (stress 50/75/100%) informed by effective-vs-quoted evidence [51][52][53][54]; adopt explicit cost-mitigation routing logic, which is the difference between 0 and 7 surviving strategies in the closest published test [35]. This is the single largest source of both false positives and false negatives in the P&L.
3. **Add PBO/CSCV and a paper-trading incubation gate, and plan for a ~50–73% live haircut.** Compute PBO from the existing CPCV splits [18][23]; require a fixed out-of-time incubation (paper) period before capital; size the Sharpe gate so post-haircut expectation clears the hurdle [29][30].
4. **Size the embargo to the horizon, not a percentage, and add leakage probes.** Embargo ≥ max label span (~40–60 trading days), verify with shuffled-label and decision-time leakage tests [28], and report effective sample size accounting for cross-sectional regime commonality [23]. Cheap change; protects everything downstream.
5. **Upgrade the trial ledger and add recency + tail gates.** Cluster trials via ONC before feeding DSR [24][16]; add a post-2015-subsample performance requirement to counter documented alpha decay [69][71][73]; add CVaR/max-loss-per-event and skew-aware Sharpe inference [25] as ship criteria for spread payoffs; and count GBM seed/hyperparameter sweeps as ledger trials.

Honorable mention: build the OI-based net-gamma proxy [64] and call-put IV spread [65] from the existing chains — the two best-documented "flow-adjacent" signals that need no new data.

---

## References

[1] [Meta-Labeling: Theory and Framework](https://consensus.app/papers/details/dcc28abe86fc5bb88e679484a03d8b03/?utm_source=claude_desktop) (Joubert, 2022)
[2] [Does Meta-Labeling Add to Signal Efficacy?](https://consensus.app/papers/details/832a40abc2345a188afe65b1746ff1f6/?utm_source=claude_desktop) (Singh et al., 2019)
[3] [Algorithmic crypto trading using information-driven bars, triple barrier labeling and deep learning](https://consensus.app/papers/details/a7d5061ddbc35e36b04c475c5be1f848/?utm_source=claude_desktop) (Grądzki et al., 2025, Financial Innovation)
[4] [Effect of labeling algorithms on financial performance metrics](https://consensus.app/papers/details/7508fd09fc0d57b5bc3aaef0871fca63/?utm_source=claude_desktop) (Kovačević et al., 2022)
[5] [Data‐Snooping, Technical Trading Rule Performance, and the Bootstrap](https://consensus.app/papers/details/d44e019194235c9e94e158ebd482f2a1/?utm_source=claude_desktop) (Sullivan, Timmermann & White, 1999, Journal of Finance)
[6] [Technical Trading-Rule Profitability, Data Snooping, and Reality Check: Evidence from the Foreign Exchange Market](https://consensus.app/papers/details/9236a2a74a3e552ea3985f7ef36c89c3/?utm_source=claude_desktop) (Qi & Wu, 2005, JMCB)
[7] [A reality check on technical trading rule profits in the U.S. futures markets](https://consensus.app/papers/details/01072afb700b5954aa91232dbdb94432/?utm_source=claude_desktop) (Park & Irwin, 2009, Journal of Futures Markets)
[8] [The predictive ability of technical trading rules: an empirical analysis of developed and emerging equity markets](https://consensus.app/papers/details/dc658aa14639547291e61a9687a50ed8/?utm_source=claude_desktop) (Rink, 2023)
[9] [Evaluating Technical Trading Strategies in US Stocks: Insights From Data-Snooping Test](https://consensus.app/papers/details/773f47330a855942aff1ae5b6d32f8e5/?utm_source=claude_desktop) (Wang et al., 2025)
[10] [Profitability of technical trading rules in the Chinese stock market](https://consensus.app/papers/details/c90dd58847695cce86937d83a6e51364/?utm_source=claude_desktop) (Chuang et al., 2024)
[11] [Performance of technical trading rules: evidence from the crude oil market](https://consensus.app/papers/details/894718a2f1de536a8477c3603af51c72/?utm_source=claude_desktop) (Psaradellis et al., 2018)
[12] [FX technical trading rules can be profitable sometimes](https://consensus.app/papers/details/3eb0d0a4adf053d79b1d66fcb5504109/?utm_source=claude_desktop) (Zarrabi et al., 2017)
[13] [Technical Trading: Is it Still Beating the Foreign Exchange Market?](https://consensus.app/papers/details/01d0500bc8875edc9b296433f6301a37/?utm_source=claude_desktop) (Hsu et al., 2016)
[14] [Reexamining the profitability of technical analysis with data snooping checks](https://consensus.app/papers/details/f624c327536d5dddba937fdb91380b23/?utm_source=claude_desktop) (Hsu & Kuan, 2004)
[16] [The Deflated Sharpe Ratio: Correcting for Selection Bias, Backtest Overfitting, and Non-Normality](https://consensus.app/papers/details/378afd063fd15487a4fcb21af0850767/?utm_source=claude_desktop) (Bailey & López de Prado, 2014, JPM)
[17] [What to Look for in a Backtest](https://consensus.app/papers/details/1d2c1e40ddc650ecbbd00b4a83701803/?utm_source=claude_desktop) (López de Prado, 2013)
[18] [Computing the Probability of Overfitting in the Backtesting and Optimization of Investment Strategies](https://consensus.app/papers/details/dad5b8cfdbad5a0f91a8d052407af09a/?utm_source=claude_desktop) (López de Prado, 2013)
[19] [Backtesting](https://consensus.app/papers/details/26c79e6752075f64842d5bd2e1a67f72/?utm_source=claude_desktop) (Harvey & Liu, 2015, JPM)
[20] [Editor's Choice … and the Cross-Section of Expected Returns](https://consensus.app/papers/details/3568af295ac75e38b7e082106da51311/?utm_source=claude_desktop) (Harvey, Liu & Zhu, 2016, RFS)
[21] [Anomalies and False Rejections](https://consensus.app/papers/details/1d8418a8125a5f258abb205a4bc0658e/?utm_source=claude_desktop) (Chordia, Goyal & Saretto, 2020, RFS)
[22] [False (and Missed) Discoveries in Financial Economics](https://consensus.app/papers/details/ffbf7057f48e5d65b7507d5d9200ebe2/?utm_source=claude_desktop) (Harvey & Liu, 2020, Journal of Finance)
[23] [Backtest overfitting in the machine learning era: A comparison of out-of-sample testing methods in a synthetic controlled environment](https://consensus.app/papers/details/74befee8949a5747b0839780019057a5/?utm_source=claude_desktop) (Arian et al., 2024)
[24] [A Practitioner's Guide to the Optimal Number of Clusters Algorithm](https://consensus.app/papers/details/4bd802da17075375aa19beb3dd29181b/?utm_source=claude_desktop) (Andrews, 2023)
[25] [Sharpe Ratio Inference: A New Standard for Decision Making and Reporting](https://consensus.app/papers/details/a5bf04463c2f5b8e8d1a6b474c79443f/?utm_source=claude_desktop) (López de Prado et al., 2026)
[26] [Enhanced Backtesting for Practitioners](https://consensus.app/papers/details/34b9fd507dfa54bcb7624a7268935da0/?utm_source=claude_desktop) (Joubert et al., 2024)
[27] [Most claimed statistical findings in cross-sectional return predictability are likely true](https://consensus.app/papers/details/bb3c4a93d36457b8bb46623dc6380745/?utm_source=claude_desktop) (Chen, 2021)
[28] [When Alpha Disappears: A One-Switch Benchmark for Decision-Time Leakage in Financial Backtests](https://www.alphaxiv.org/abs/2605.23959) (2026, arXiv)
[29] [All That Glitters Is Not Gold: Comparing Backtest and Out-of-Sample Performance on a Large Cohort of Trading Algorithms](https://consensus.app/papers/details/cbf1b88914f55668987babb345905af4/?utm_source=claude_desktop) (Wiecki et al., 2016)
[30] [Quantifying Backtest Overfitting in Alternative Beta Strategies](https://consensus.app/papers/details/df15834241b85f16a52df4f546753386/?utm_source=claude_desktop) (Suhonen et al., 2017, JPM)
[32] [Delta-Hedged Gains and the Negative Market Volatility Risk Premium](https://consensus.app/papers/details/a5554d9ab6af5078a188ca0cc34d6a46/?utm_source=claude_desktop) (Bakshi & Kapadia, 2003, RFS)
[33] [Variance Risk Premiums](https://consensus.app/papers/details/aa330c81450d5cf6b34212059cd0fbb0/?utm_source=claude_desktop) (Carr & Wu, 2009, RFS)
[34] [Option Return Predictability](https://consensus.app/papers/details/0dafce41f1e3521b8590bb0b342400f7/?utm_source=claude_desktop) (Cao & Han et al., 2017, RFS)
[35] [Transaction Costs and Cost Mitigation in Option Investment Strategies](https://consensus.app/papers/details/a51e21c7b68e5dd791d7f4402ef543fb/?utm_source=claude_desktop) (O'Donovan et al., 2024)
[36] [Exploring the Variance Risk Premium Across Assets](https://consensus.app/papers/details/db0fd9754cf65b46b571efc32881aee5/?utm_source=claude_desktop) (Heston et al., 2023)
[37] [The asymmetry in day and night option returns](https://consensus.app/papers/details/4947e075c76750ad899061bbdbb29c7b/?utm_source=claude_desktop) (Bhat et al., 2024)
[38] [Cross-Section of Option Returns and the Volatility Risk Premium](https://consensus.app/papers/details/c12d8e9021d65323bd768b3c387aa9d1/?utm_source=claude_desktop) (Fritzsch et al., 2021)
[39] [Equity Volatility Term Structures and the Cross Section of Option Returns](https://consensus.app/papers/details/85f28e86c7415a72bbd1a536099c1524/?utm_source=claude_desktop) (Vasquez, 2017, JFQA)
[40] [The term structure of equity option implied volatility](https://consensus.app/papers/details/7ce17c702c355f859a6e5098719e964c/?utm_source=claude_desktop) (Jones et al., 2012)
[41] [Risk Premia and the VIX Term Structure](https://consensus.app/papers/details/32a3f36bd6b55896aa7e6847ab3a5a98/?utm_source=claude_desktop) (Johnson, 2017, JFQA)
[42] [Term Structure Forecasts of Volatility and Option Portfolio Returns](https://consensus.app/papers/details/916775b47eb75c29b6375a83369c3a52/?utm_source=claude_desktop) (Campasano, 2018)
[43] [Earnings announcements and option returns](https://consensus.app/papers/details/ba370eba7f01505989ad8afd3d2c236e/?utm_source=claude_desktop) (Chung & Louis, 2016)
[44] [Anticipating Uncertainty: Straddles around Earnings Announcements](https://consensus.app/papers/details/3b6769cb76725f8e913db2be0cd48f43/?utm_source=claude_desktop) (Gao et al., 2018, JFQA)
[45] [The Efficiency of Weekly Option Prices around Earnings Announcements](https://consensus.app/papers/details/10e4e8932f6a5020a52af0ffa435ac46/?utm_source=claude_desktop) (Milian, 2023)
[46] [Losing is Optional: Retail Option Trading and Earnings Announcement Volatility](https://consensus.app/papers/details/923da5ccd0a1589a8bddb1f2be08a9e7/?utm_source=claude_desktop) (de Silva et al., 2022)
[47] [17-Year Backtest of Straddles around SP500 Earnings Announcements](https://consensus.app/papers/details/8515c6940f6654d98a1cd8f56021aa3f/?utm_source=claude_desktop) (Khan et al., 2024)
[48] [Pricing Event Risk: Evidence from Concave Implied Volatility Curves](https://consensus.app/papers/details/1c4537aae1d25ca8a08cd0d7cc27c202/?utm_source=claude_desktop) (Alexiou et al., 2025)
[49] [Expected option returns during the post-GFC era](https://consensus.app/papers/details/4356ce5671c95ca99e27273a6d9a34c2/?utm_source=claude_desktop) (Yan et al., 2020)
[50] [Very Noisy Option Prices and Inference Regarding the Volatility Risk Premium](https://consensus.app/papers/details/a7a27e96ef1d5f138611408ba9730000/?utm_source=claude_desktop) (Duarte et al., 2024)
[51] [Options Trading Costs Are Lower than You Think](https://consensus.app/papers/details/91e7a7bd6fd75c71a26aed3e79507231/?utm_source=claude_desktop) (Muravyev & Pearson, 2020, RFS)
[52] [Posted versus effective spreads: Good prices or bad quotes?](https://consensus.app/papers/details/8335e36d105c5450afee42cdbf929319/?utm_source=claude_desktop) (Petersen & Fialkowski, 1994, JFE)
[53] [Bias in the effective bid-ask spread](https://consensus.app/papers/details/7f52c6c03d215f75a736c894fb3ab94a/?utm_source=claude_desktop) (Hagströmer, 2021, JFE)
[54] [Market Maker Inventory, Bid–Ask Spreads, and the Computation of Option Implied Risk Measures](https://consensus.app/papers/details/bd43626999e855b18dab3571d1152ad9/?utm_source=claude_desktop) (Eraker et al., 2022)
[55] [Competition, Market Structure, and Bid‐Ask Spreads in Stock Option Markets](https://consensus.app/papers/details/c9e988fafa075ebbaabb65f3508ada39/?utm_source=claude_desktop) (Mayhew, 2002, Journal of Finance)
[56] [The Behavior of Bid-Ask Spreads and Volume in Options Markets during the Competition for Listings in 1999](https://consensus.app/papers/details/b525562edf145eadb63d1ddf254a2020/?utm_source=claude_desktop) (de Fontnouvelle et al., 2003, Journal of Finance)
[57] [The Information of Option Volume for Future Stock Prices](https://consensus.app/papers/details/8834fa7da20251e987bc968555e0bf48/?utm_source=claude_desktop) (Pan & Poteshman, 2004)
[58] [Why Does the Option to Stock Volume Ratio Predict Stock Returns](https://consensus.app/papers/details/1c82a47eb8035d1a8db1a2b559168c8d/?utm_source=claude_desktop) (Ge et al., 2016, JFE)
[59] [Option Volume and Stock Prices: Evidence on Where Informed Traders Trade](https://consensus.app/papers/details/2544ea2c8e5c574fa3ce7fa4cdec1d2d/?utm_source=claude_desktop) (Easley, O'Hara & Srinivas, 1998, Journal of Finance)
[60] [Does Option Trading Convey Stock Price Information](https://consensus.app/papers/details/b1af4290602455b8a936a52e82e2122c/?utm_source=claude_desktop) (Hu, 2014, JFE)
[61] [Index Option Trading Activity and Market Returns](https://consensus.app/papers/details/c6c3a9f0d1c55f608c8320caeb1e3dee/?utm_source=claude_desktop) (Chordia et al., 2020, Management Science)
[62] [Hedging demand and market intraday momentum](https://consensus.app/papers/details/daa1769f2ffb58d588e1b315f3eb9e62/?utm_source=claude_desktop) (Baltussen et al., 2021, JFE)
[63] [Gamma Fragility](https://consensus.app/papers/details/70a13a4ad8305d80b3a58f2ab9d5bc71/?utm_source=claude_desktop) (Barbon et al., 2020)
[64] [Option gamma and stock returns](https://consensus.app/papers/details/8e640b17797651ab987e923556b2e2bc/?utm_source=claude_desktop) (Soebhag, 2023, Journal of Empirical Finance)
[65] [Volatility Spreads and Earnings Announcement Returns](https://consensus.app/papers/details/12ec86d03c08589d8e7dccb37fcf2466/?utm_source=claude_desktop) (Atilgan, 2013)
[66] [Jump risk, stock returns, and slope of implied volatility smile](https://consensus.app/papers/details/ba6a45f4fa4859ba8ba39e47f33ea2d8/?utm_source=claude_desktop) (Yan, 2010, JFE)
[67] [Informed options trading on the implied volatility surface: A cross‐sectional approach](https://consensus.app/papers/details/33c31ebe41665b0788bee73001f8a441/?utm_source=claude_desktop) (Kim et al., 2020)
[68] [Option Volume Imbalance as a predictor for equity market returns](https://www.alphaxiv.org/abs/2201.09319) (Oxford/Turing, 2022, arXiv)
[69] [Does Academic Research Destroy Stock Return Predictability](https://consensus.app/papers/details/91c15861c4fc5b96bc84c44174fcd8ec/?utm_source=claude_desktop) (McLean & Pontiff, 2016, Journal of Finance)
[71] [Why and How Systematic Strategies Decay](https://consensus.app/papers/details/1b9cab4f5e2e563ab43e1dedeeeea958/?utm_source=claude_desktop) (Falck et al., 2021)
[72] [The History of the Cross Section of Stock Returns](https://consensus.app/papers/details/fcb63d7d028f57888e571238d0098ade/?utm_source=claude_desktop) (Linnainmaa & Roberts, 2016)
[73] [Zeroing In on the Expected Returns of Anomalies](https://consensus.app/papers/details/1b9890ae7d465ddb99736db894bd3b79/?utm_source=claude_desktop) (Chen & Velikov, 2020, JFQA)
