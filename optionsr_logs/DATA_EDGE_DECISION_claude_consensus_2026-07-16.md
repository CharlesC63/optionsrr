# Decision Matrix & Adversarial Check — Autonomous Options Research Platform

**Track:** Claude / Consensus + alphaXiv (prioritization arm)
**Date:** 2026-07-16 · **Rev 2** (post internal red-team; see *Corrections* at end)
**Counterpart:** Perplexity track (literature census)

Grades: **STRONG** (multiple top-journal replications, robust to controls) / **MODERATE** (1–2 good papers, or contested mechanism) / **THIN** (single paper, low citation, or contradicted) / **SILENT** (no admissible evidence).

> **Rev-2 note.** A red-team pass broke two of Rev 1's three headline conclusions. Rev 1 claimed your gate was mathematically unsatisfiable and that the 8-week hold bucket must be dropped. **Both were artifacts of my own errors, and both are retracted.** The corrected analysis is below; the retractions are itemized at the end. Read the *Corrections* section before trusting anything here, and apply the same skepticism to the Perplexity track.

> **Rev-3 note — the inventory error.** Rev 1–2 wrote a buy/derive/skip matrix **without first auditing what you already have.** You have **ORATS** and **Massive** wired up. That moots or changes five verdicts, including the brief's only "buy." See **D3.0** — read it before D3.

---

## D3.0 — What you already own (audit before you buy anything)

**Most of what D3 told you to derive or buy is already a field in ORATS or an endpoint in Massive.** This should have been step zero.

### ORATS — coverage 2007+ on EOD cores, which matches your lake exactly

| Brief said | ORATS reality | Impact |
|---|---|---|
| *"DERIVE parity-implied borrow from chains"* — flagged as the single best free derivation | **Already a field.** `borrow30`, `borrow2yr`/`borrow2y` — *"Implied HTB cost from call/put mid−theo averages."* Plus per-expiration `residualYieldRate` / `residualRateSlp` / `residualR2`, per-contract `residualRate` on strikes, and a `securityType` taxonomy that **flags HTB names directly** (types 1–2). | The Muravyev–Pearson exclusion filter is a **one-line filter on `securityType`/`borrow30`**, not a build. **Do it today.** |
| *"D4: chain-only event-uncertainty extraction (Dubinsky et al.)"* — graded STRONG, presented as work to do | **Already productized.** `exErnIv30d`, `orIvXern*` (ex-earnings IV), `impliedIee` / `ieeEarnEffect` / `earnEffect` (earnings IV adder), `impliedMove` / `impliedEarningsMove`, `fcstErnEffct` (predicted effect from 12+ quarters), `ernDate{K}` / `ernMv{K}` / `ernStraPct{K}` for 12 quarters. | Dubinsky's estimator is a **vendor field**. D4's "recoverable from chains alone" is right but understated — it's not recoverable, it's *already computed*. |
| **"BUY the forward earnings calendar"** — the brief's only affirmative purchase | **You likely already have it.** ORATS: `wksNextErn` + `nextErnTod` — and `nextErnTod` gives **disclosed time-of-day** (900/1200/1630 = pre-open/midday/post-close; 2359 = TBD). ORATS sources dividends from **Wall Street Horizon**. Massive: **TMX / Wall Street Horizon corporate events calendar (earnings, dividends, conferences, splits)** + Benzinga Earnings. | **The one purchase I recommended is probably already paid for.** WSH is *the* forward earnings-date vendor. **Verify entitlement before spending anything.** |
| *"#3 vol-of-vol — compute rolling SD of your ATM IV series"* | **Already a field.** `volOfVol` / `volOfIvol` = stdev of daily HV / ex-earnings IV. | Zero build. |
| *"#2 term slope, #7 skew, 1y IV percentile"* | **Native:** `contango`, `slope`/`deriv`, `ivPctile1y` / ivrank `ivPct1y`. | Zero build. |
| **"SKIP intraday options history"** (D5(b): *"the decisive purchase, if EOD/t+1 were negotiable"*) | **You already have a slice.** ORATS intraday: summaries / monies-implied / strikes-chain **Aug 2020+**; strikes-option **Jan 2022+**; 1-minute granularity. | **~6 years of intraday is enough to test the D5(b) fill-model question without buying anything.** This was the brief's "decisive purchase." It's partly in hand. |

### Two findings that change the analysis, not just the shopping list

**① `orFcst20d` makes family #6 worse, not better — and for a new reason.**
ORATS ships `orFcst20d` (realized-vol forecast) **with published signal thresholds**: `iv30d / orFcst20d > 1.15` = overpriced (sell), `< 0.85` = underpriced (buy). Your IV−RV family (#6) is therefore **not a research finding you'd be discovering — it's a vendor-published signal with vendor-published cutoffs that every ORATS subscriber sees.** [McLean & Pontiff](https://consensus.app/papers/details/91c15861c4fc5b96bc84c44174fcd8ec/?utm_source=claude_desktop) (−58% post-publication) and [Falck, Rej & Thesmar](https://consensus.app/papers/details/1b9cab4f5e2e563ab43e1dedeeeea958/?utm_source=claude_desktop) apply with unusual force: this isn't in a journal, it's in a **product tooltip**. Rev 2 demoted #6 on transaction costs (via a 4-citation ASX study). **The stronger reason to demote it is that it's commoditized.**

**② `correlSpy1y` directly estimates the input D0 calls load-bearing.**
*"`correlSpy{1m,1y}` — ex-earnings IV correlation w/ SPY. >0.7 = macro-driven; <0.3 = idiosyncratic."* This is the **ρ** whose value D0 says decides your power budget — available per name, as a field, back to 2007. Rev 2's "Monday step 1: measure ρ" is a **query**, not a project. It also lets you *select* the universe on ρ (favor `correlSpy1y < 0.3` names) rather than merely measure it — which is a lever Rev 1–2 never considered.

### Revised purchase verdict

**Buy nothing. Verify entitlements instead.** The affirmative purchase from Rev 2 (forward calendar) collapses into a Massive/ORATS entitlement check. The one genuinely absent category remains **signed options flow**, which has no historical vendor at any price.

**Massive additionally covers** (worth an entitlement check, all previously graded SKIP): daily **off-exchange/ATS short volume** + bi-monthly FINRA short interest; **SEC 8-K text + EDGAR index** (the free earnings mirror, already wired); fundamentals (XBRL); Benzinga analyst ratings/consensus/guidance; ETF Global constituents & fund flows; economic data. *Note: daily off-exchange short volume is **not** the BJZZ retail proxy — BJZZ needs sub-penny trade prices — but it is a real, available, EOD-compatible dark-pool/short-flow series that the brief wrongly implied you had no access to.*

**Caveat on all of it:** your brief states *"new data can only enter as bulk historical files (no research-path API calls)."* ORATS/Massive are APIs. ORATS `hist-eod-*` supports date-range fans (60-trading-day cap) and full-history pulls, so **bulk extraction is a paging exercise, not a licensing one** — but confirm that a bulk-extracted-then-frozen snapshot satisfies your own point-in-time rule before treating any of this as admissible.

---

## D0 — Your statistical budget (corrected)

A defined-risk credit vertical collecting 1/3 of width (win `+0.5R`, lose `−1R`, R = max loss) at a 70% win rate:

| per-event mean | per-event SD | **per-event Sharpe** | skew | kurtosis (raw) |
|---|---|---|---|---|
| +0.050R | 0.6874R | **0.0727** | −0.87 | 1.76 |

→ **189 independent events/yr** ⇒ annualized Sharpe 1.0. *(Kurtosis is non-excess, which is the correct convention for Bailey–López de Prado — only raw k reduces the DSR denominator to Lo's `Var(SR)=(1+SR²/2)/T`.)*

**The key input is `σ_trial`, the cross-trial dispersion of estimated Sharpes.** Under the DSR null (all true SRs = 0), dispersion *is* sampling noise, so it is pinned by panel length: `σ_trial ≈ √(1/T_years)` → **0.23 at 19 years**. It is not free.

**DSR at the full 19-year panel, true annualized Sharpe = 1.0, σ_trial = 0.23:**

| trials `N` | SR0 (ann) | DSR | |
|---|---|---|---|
| 10 | 0.36 | 0.997 | **PASS** |
| 50 | 0.52 | 0.978 | **PASS** |
| **100** | **0.58** | **0.962** | **PASS** |
| 500 | 0.70 | 0.897 | fail |
| 1000 | 0.75 | 0.858 | fail |

**Your gate is satisfiable. Your trial budget is roughly 100–150.**

**Minimum detectable annualized Sharpe** (σ_trial tied to panel length):

| years | σ_trial | N=1 | N=10 | N=50 | N=100 | N=500 | N=1000 |
|---|---|---|---|---|---|---|---|
| 5 | 0.45 | 0.75 | 1.47 | 1.80 | 1.91 | 2.15 | 2.24 |
| 10 | 0.32 | 0.53 | 1.04 | 1.26 | 1.34 | 1.51 | 1.58 |
| **19 (full lake)** | **0.23** | 0.38 | 0.75 | 0.91 | **0.97** | 1.09 | 1.14 |

**Years of panel required** for DSR>0.95 at true Sharpe 1.0: N=10 → 10.8y · N=50 → 15.8y · N=100 → **17.9y** · N=1000 → 24.6y.

**You need essentially the whole lake.** At N=100 the requirement is 17.9 of your 19 years. There is no margin: any shortening of the panel (regime filters, warm-up windows, holdout splits) pushes you under. **This is the real constraint — not trial count, and not data coverage.**

**The one thing that would break this — and you must measure it.** If your realized `σ_trial` is 0.5 rather than the null-implied 0.23, everything inverts:

| σ_trial | N=10 | N=50 | N=100 | N=1000 |
|---|---|---|---|---|
| **0.23** (null-implied) | PASS | PASS | **PASS** | fail |
| **0.50** (measured?) | fail | fail | **fail** | fail |

σ_trial = 0.5 on a 19-year panel is **2.2× the sampling noise**, which means your trials are genuinely heterogeneous — you're testing unrelated hypotheses, and DSR punishes that correctly. **σ_trial is the single number that decides whether your programme is viable, and it is directly measurable from your first 20 trials. Measure it before anything else in this document.**

**What actually follows:**

1. **Cluster trials before counting them** ([ONC](https://consensus.app/papers/details/4bd802da17075375aa19beb3dd29181b/?utm_source=claude_desktop)). Dense parameter sweeps *inside* one family are correlated → low σ_trial → nearly free. Unrelated families are expensive. This is the lever.
2. **Deleting one family is worth almost nothing.** N=100→88 moves MDE 0.970→0.959 (**+0.011**). *(Rev 1 claimed a family deletion beat four years of data. False — that comparison required deleting 90% of all trials. Retracted.)*
3. **Protect panel length above all.** At N=100 you need 17.9 of 19 years. Anything that shortens the usable panel costs more than any feature decision.

**Breadth (corrected).** Rev 1 applied the *long-only* design effect `N/(1+(N−1)ρ)` to what are in fact *dollar-neutral long-short* portfolios. In a long-short spread the common volatility factor **cancels identically**, so it does not destroy breadth. Corrected, using decile legs and residual ρ≈0.05:

| hold | rebal/yr | Rev 1 (wrong, long-only) | **corrected (long-short), 19y** |
|---|---|---|---|
| 2 days | 126 | 9,540 | **85,596** |
| 1 week | 50 | 3,816 | **34,238** |
| 4 weeks | 12 | 909 | **8,152** |
| **8 weeks** | 6 | ~~454~~ | **4,076** |

**→ "Drop the 8-week bucket" is retracted.** 4,076 effective observations ≫ the ~3,572 the 19-year panel provides at 189/yr. Breadth is not your binding constraint at any hold in your range. This also resolves a Rev-1 internal contradiction (48 effective obs/yr vs. the 189/yr the same section required).

---

## D1 — The minimal feature-family set (8 families)

Ranked by evidence × capacity in a liquid universe × post-2015 survival × implementability at **EOD signals, full-quoted-spread fills, verticals/condors**.

**1. Idiosyncratic volatility of underlying — STRONG. Rank #1.**
[Cao & Han, JFE 2013](https://consensus.app/papers/details/7a10ffdf3e705c9ab150f5dc63f4b2d6/?utm_source=claude_desktop) (216 cites): delta-hedged option return decreases *monotonically* in underlying IdioVol; not explained by standard factors; distinct from stock anomalies and vol-mispricing. Mechanism is dealer arbitrage cost — **structural, so it shouldn't decay from publication**. Bars-only, zero data cost, one parameter. *Highest evidence-to-multiplicity ratio in the pool, and absent from your candidate list.*

**2. Term-structure slope / carry — STRONG.**
[Vasquez, JFQA 2017](https://consensus.app/papers/details/85f28e86c7415a72bbd1a536099c1524/?utm_source=claude_desktop) (51 cites): IV slope positively predicts straddle returns; robust to higher-order option factors and jump risk. Corroborated by [Jones & Wang](https://consensus.app/papers/details/7ce17c702c355f859a6e5098719e964c/?utm_source=claude_desktop) (~7%/mo, SR≈2, short-dated) and [Campasano](https://consensus.app/papers/details/916775b47eb75c29b6375a83369c3a52/?utm_source=claude_desktop) (forward-vol carry, not exposed to liquidity/vol risk). **Caveat:** Jones & Wang find it *only* in short-dated straddles with *no* time-series predictability — hedging pressure, not risk premium ⇒ capacity-limited, decay plausible.

**3. Volatility uncertainty (vol-of-vol) — MODERATE→STRONG.**
[Cao et al.](https://consensus.app/papers/details/aae42c0e2efa511787acdbd350b0c9c2/?utm_source=claude_desktop) / [QJF 2023](https://consensus.app/papers/details/a172b8b72dac563c88f5e863a99d1935/?utm_source=claude_desktop): delta-hedged returns decrease in vol-of-vol; robust across IV/EGARCH/realized measures, firm characteristics, jump risk. Mechanism (dealer model risk + gambling preference) is **orthogonal to #1/#2** — the reason it earns a slot despite fewer citations. Rolling SD of your ATM IV series.

**4. Concave-IV event flag — MODERATE. Conditioner, not alpha.**
[Alexiou, Rompolis & Vasquez](https://consensus.app/papers/details/1c4537aae1d25ca8a08cd0d7cc27c202/?utm_source=claude_desktop) (14 cites): short-dated IV curves turn concave pre-earnings (bimodal RND); concave firms show higher |EAD return| and higher post-announcement realized vol — **concavity is an ex-ante event-risk signal**. Straddle/strangle/calendar returns *significantly lower* when concave. Costs one trial and protects every short-vol family from being run into an event. Absorbs "butterfly convexity" — concavity *is* the convexity signal, better anchored.

**5. Turnover-conditioned short-horizon momentum — MODERATE→STRONG (downgraded).**
[Medhat & Schmeling, RFS 2021](https://consensus.app/papers/details/eb955f80e3b45272aecb2f881480a5f8/?utm_source=claude_desktop): last-month return × turnover ⇒ reversal in low-turnover, **momentum in high-turnover**; "survives transaction costs and is **strongest among the largest, most liquid, most extensively covered stocks**" — a verbatim description of your `≥$10 / ≥$10M ADV` universe, the rare case where your liquidity filter *helps*. Corroborated by [Chiang & Zheng](https://consensus.app/papers/details/2f8fdc7bdef45b8090e4b7c38352fa09/?utm_source=claude_desktop) and (as a *refinement*, requiring high turnover **and** high price-to-52wk-high) [Chen et al. 2024](https://consensus.app/papers/details/d7ced932f1a15739bfb80590d4bfa572/?utm_source=claude_desktop).
**Downgraded from Rev 1's STRONG:** [Yue, Zhang & Tan (Pacific-Basin Finance Journal 2022)](https://consensus.app/papers/details/0c0952ce72b553e793358fb4b5b5cc1e/?utm_source=claude_desktop) fail to replicate in China. Different market, but a failed out-of-sample replication is exactly the evidence a census will omit and I should not have.

**6. IV−RV gap / VRP — STRONG gross, cost-fragile. Demoted.**
[Goyal & Saretto, JFE 2009](https://consensus.app/papers/details/ee2f68ff9d245143b15c8d369335bedd/?utm_source=claude_desktop) (361 cites), corroborated by [Bai et al.](https://consensus.app/papers/details/0ba97a56cdec5be7b1154e90d77676fb/?utm_source=claude_desktop), [Fritzsch et al.](https://consensus.app/papers/details/c12d8e9021d65323bd768b3c387aa9d1/?utm_source=claude_desktop) — most-cited signal in the pool.
**The cost objection, stated honestly.** [Do, Israelsen & Truong, JFM 2016](https://consensus.app/papers/details/43634cfb1a345d8abba7b7693bc60de9/?utm_source=claude_desktop) find profitability *"hinges on the ability of traders to achieve effective spreads well inside the quoted spreads and to intelligently time their trades."* **But this is an ASX study (n=4 citations), not US** — Australian single-name options have far wider spreads and thinner market-making than US penny-pilot names. Rev 1 called this "airtight" for a US signal, which commits the exact venue-transport error this brief condemns elsewhere. **Treat it as a hypothesis to test on your own US chains, not a verdict.**
**The sentence Rev 1 omitted, and it matters most to you:** Do et al. also find *"ignoring the existence of **initial margins** dramatically overstates estimated returns to **short option positions**."* You run credit verticals. **Margin, not spread, may be the bigger drag — and your backtest should model it.**

**7. RNS / 25Δ skew — MODERATE→STRONG. Must be orthogonalized.**
Use the **option-side** result: [Bali & Murray, JFQA 2013](https://consensus.app/papers/details/0e555b8c651f57c1830b58e52b0c7add/?utm_source=claude_desktop) (214 cites) — delta/vega-neutral skewness assets, strong *negative* RNS→return relation, unexplained by standard or option factors. **Mandatory control:** [Wu & Zhu, Management Science 2023](https://consensus.app/papers/details/c4f56003c66c5cf69467cdb7830e3c2c/?utm_source=claude_desktop) — up to **44%** of skew cross-section is structural (business cyclicality + default risk). Raw skew = beta + credit risk in disguise.
*Live contradiction: [Chordia et al., JFQA 2020](https://consensus.app/papers/details/46fb8a29171650d1a07e78d95d4670df/?utm_source=claude_desktop) find RNS predicts **stock** returns positively; Bali–Murray find RNS predicts **option** returns negatively. Both can hold. You trade options — use Bali–Murray's sign.*

**8. OI net gamma — THIN. Conditioner only.**
[Soebhag, JEF 2023](https://consensus.app/papers/details/8e640b17797651ab987e923556b2e2bc/?utm_source=claude_desktop): high NGE underperforms low by ~10%/yr; low NGE negatively predicts realized vol; *"the volatility predictability stems from a non-informational channel."* Mechanism corroborated by [Baltussen et al., JFE 2021](https://consensus.app/papers/details/daa1769f2ffb58d588e1b315f3eb9e62/?utm_source=claude_desktop) (gamma hedging → intraday momentum, 60+ futures, 1974–2020) and [Ni, Pearson & Poteshman, JFE](https://consensus.app/papers/details/00f6db59793954a6b7d502a06400bf9e/?utm_source=claude_desktop) (expiration pinning, ~16.5bp).
**Graded THIN: single author, low citations, no independent replication of the *return* result.** ~10%/yr ≈ Sharpe 0.5–0.8, below your MDE of 0.97 — **you cannot detect it standalone.** Use as conditioner. *(Applying this citation-count standard consistently: it is also why #5 is downgraded and why the ASX result in #6 no longer decides anything.)*

### Dropped

| Candidate | Verdict | Why |
|---|---|---|
| **Call−put IVS / put-call parity** | **DROP as alpha → EXCLUSION FILTER** | See D3①. [Cremers & Weinbaum, JFQA 2010](https://consensus.app/papers/details/e3ab522684d85dcaac1b58070805006f/?utm_source=claude_desktop) (509 cites) report predictability *"decreas[ing] considerably over the sample period"* — **sample ends 2005**. Post-2015 survival unsupported. |
| **O/S ratio** | **DROP** | [Sheng 2021](https://consensus.app/papers/details/c6da8fa10c3b54938f10fd50a9e6b3cf/?utm_source=claude_desktop), [Cai & Zhu 2018](https://consensus.app/papers/details/9d03f30fdd9c535294199b67fd0092e0/?utm_source=claude_desktop): *"mostly a characteristic effect"* (beta, illiquidity, IdioVol). [Johnson & So](https://consensus.app/papers/details/a6e8ba4ee2215793a3632092e3b239e0/?utm_source=claude_desktop)'s mechanism is short-sale costs. Repackaged #1. |
| **Put-call ratios (unsigned)** | **DROP** | [Pan & Poteshman](https://consensus.app/papers/details/8834fa7da20251e987bc968555e0bf48/?utm_source=claude_desktop) (740 cites) needs **signed CBOE open-buy volume you cannot buy historically**. [Blau et al.](https://consensus.app/papers/details/75ec38518715558a99d176509512fc57/?utm_source=claude_desktop): unsigned P/C works but is *"fleeting"* (daily) — incompatible with t+1 entry. |
| **ΔOI proxies** | **DROP (⊂ #8)** | [Harris et al.](https://consensus.app/papers/details/d26fcad51d1d5e6b9effc7b03194aa15/?utm_source=claude_desktop) is descriptive. Literature **SILENT** on ΔOI as a standalone option-return predictor. |
| **Butterfly convexity** | **MERGE → #4** | Same object, one published event interpretation, half the multiplicity. |
| **VRP conditioning** | **MERGE → #2/#6 overlay** | [Lehnert](https://consensus.app/papers/details/12f52f4856f353679804e2d4d45003c2/?utm_source=claude_desktop): VIX term-structure *shape* manages short-straddle exposure to ~20% ann. alpha. One trial, not eight. |

**Independent support for a short list:** [Neuhierl, Tang, Varneskov & Zhou, Management Science 2025](https://consensus.app/papers/details/ac43fe9c863552d5b298e6f027abf400/?utm_source=claude_desktop): *"there are only **a few** option characteristics that have significant incremental predictive power after controlling for the large set of firm characteristics… the strongest are associated with asset mispricing, future tail return realizations, and **short-selling costs**."* Two of three are in your set (#4, #7); the third is D3①.

---

## D2 — Power per family

Baseline: **189 independent events/yr** ⇒ Sharpe 1.0. **MDE at 19 years, N=100 = 0.97.** Breadth is *not* binding (D0); **panel length is**.

| # | Family | Documented effect | Hold | 19-yr eff. obs | vs MDE 0.97 | Powered? |
|---|---|---|---|---|---|---|
| 1 | IdioVol | Monotonic decile spread, JFE-grade | 4 wk | ~8,152 | likely > | **Yes** |
| 2 | Term slope | ~7%/mo straddle, SR≈2 | 2–4 wk | 8k–17k | > | **Yes** |
| 3 | Vol-of-vol | Consistent monotonicity | 4 wk | ~8,152 | ~ | **Marginal** |
| 4 | Concave-IV | Event flag | Event | ~8,000 | > | **Yes** |
| 5 | Turnover-momentum | Survives costs, large-cap | 4 wk | ~8,152 | > | **Yes** (China replication fails) |
| 6 | IV−RV | Large gross; net = **open question** | 4 wk | ~8,152 | ? | **Test, don't assume** |
| 7 | RNS (orthogonalized) | Bali–Murray | 1–4 wk | 8k–34k | > | **Yes** |
| 8 | Net gamma | ~10%/yr (SR≈0.5–0.8) | 4 wk | ~8,152 | **<** | **No — undetectable standalone** |

**Structurally underpowered / inadmissible:**
- **#8 standalone** — documented effect sits below MDE. Conditioner only.
- **Signed flow** — unobservable, not underpowered.
- ~~All 8-week holds~~ — **retracted** (Rev 1 error; 4,076 effective obs is ample).

**The binding constraint is panel length, not events.** At N=100 you need 17.9 of 19 years. **Every regime filter, warm-up window, and holdout split spends the resource you cannot replace.** Prefer combinatorial-purged CV over walk-forward ([Arian et al.](https://consensus.app/papers/details/74befee8949a5747b0839780019057a5/?utm_source=claude_desktop): CPCV shows lower PBO and better DSR than walk-forward, which shows *"notable shortcomings in false discovery prevention"*) — it is the only choice here that buys back panel.

---

## D3 — Alternative data: buy / mirror / derive / skip

**Revised for Rev 3.** "ALREADY OWN" = present in ORATS/Massive; verify entitlement rather than purchase.

| Category | **Verdict** | Cost | Best citation |
|---|---|---|---|
| Earnings calendar — historical | **ALREADY OWN** (ORATS `hist-eod-earnings`, `ernDate{K}`; Massive 8-K/EDGAR) — else MIRROR FREE | $0 | [SEC Item 2.02 dataset](https://sec-api.io/datasets/earnings-results-form-8-k-item-2-02) |
| **Earnings calendar — forward** | **~~BUY~~ → ALREADY OWN, verify** (ORATS `wksNextErn`+`nextErnTod`; Massive TMX/Wall Street Horizon) | $0 if entitled | [Johnson & So, JFQA 2018](https://consensus.app/papers/details/47f687a396ae5c82a1b9277cbdd71e3c/?utm_source=claude_desktop) |
| Short interest & borrow | **ALREADY OWN** — ORATS `borrow30`/`borrow2yr`, `securityType` HTB flag → use as filter | $0 | [Muravyev & Pearson, JF 2016](https://consensus.app/papers/details/fd64ddf03c4b5928aca428c82e1ee02f/?utm_source=claude_desktop) |
| Signed options flow | **SKIP** — no history exists at any price. *The only genuinely absent category.* | — | [Pan & Poteshman](https://consensus.app/papers/details/8834fa7da20251e987bc968555e0bf48/?utm_source=claude_desktop) |
| Dealer positioning (GEX) | **DERIVE** — same primitive (OI × greeks) | $0 | [Soebhag](https://consensus.app/papers/details/8e640b17797651ab987e923556b2e2bc/?utm_source=claude_desktop) |
| Intraday options history | **PARTLY ALREADY OWN** — ORATS 1-min, Aug 2020+ ⇒ **test the fill model, don't buy** | $0 for 2020+ | [Muravyev & Pearson, RFS 2020](https://consensus.app/papers/details/91e7a7bd6fd75c71a26aed3e79507231/?utm_source=claude_desktop) |
| Fundamentals | **SKIP** — ~30 trials (own it via Massive; *having* it isn't a reason to use it) | $0 | [Choy & Hope, JFE 2023](https://consensus.app/papers/details/1fa6eee3dcbc53f5bcd50676cdcdcb3e/?utm_source=claude_desktop) |
| 13F / insider | **SKIP** — 45-day lag ≫ hold | free | [Chen, Da & Huang, RFS 2018](https://consensus.app/papers/details/2378e63f9d3d5ac5ad5e870e82753996/?utm_source=claude_desktop) |
| News / sentiment | **SKIP** (own via Massive/Benzinga; still skip) | $0 | [Boehmer et al., JF 2021](https://consensus.app/papers/details/542c6acd94985c48aba734e3825fe1a0/?utm_source=claude_desktop) |
| Macro & CBOE indices | **ALREADY OWN** (Massive Economy) — 1-trial overlay | free | [Lehnert](https://consensus.app/papers/details/12f52f4856f353679804e2d4d45003c2/?utm_source=claude_desktop) |
| TRF retail proxies (BJZZ) | **SKIP** — needs sub-penny TAQ; unrecoverable from EOD bars | free | [Boehmer et al., JF 2021](https://consensus.app/papers/details/542c6acd94985c48aba734e3825fe1a0/?utm_source=claude_desktop) |
| **Off-exchange/ATS short volume** *(new — Rev 3)* | **ALREADY OWN** (Massive, daily) — **not** BJZZ, but EOD-compatible short-flow. Ungraded: literature check pending. | $0 | — |

**The shopping list is empty. The entitlement checklist is not.** Every row above except signed flow is either owned or derivable.

### ① Short interest & borrow → DERIVE, and treat with care

**The derivation dominates the paid feed.** [Muravyev, Pearson & Pollet, JF 2016](https://consensus.app/papers/details/fd64ddf03c4b5928aca428c82e1ee02f/?utm_source=claude_desktop): *"the option implied lending fee predicts future realized lending fees and stock returns **better than actual lending fees**… the option-implied lending fee predicts stock returns, but implied volatility spread and skew do not."* **A free derivation from your own chains strictly beats Markit/S3/Ortex at their own job.** This is the clearest free-beats-paid case in the list. Ortex/FINRA reference points: [FINRA free bulk files](https://www.finra.org/finra-data/browse-catalog/equity-short-interest/files), [ORTEX](https://public.ortex.com/help-stock-short-interest-data-row/).

**Why it is mostly not tradeable — corrected argument.** [Muravyev, Pearson & Pollet, JFE 2025](https://consensus.app/papers/details/2be044184028553ebcf1fbc0a65b4090/?utm_source=claude_desktop): option-signal predictability drops **~two-thirds** after adjusting for borrow fees. [JF 2025, 162 anomalies](https://consensus.app/papers/details/3d8d63fbec855eb2b5e99df9fda3158b/?utm_source=claude_desktop): average long-short goes from +0.14%/mo to **−0.01%** net of fees.

The fee is capitalized into the put by put-call parity, so the predicted decline and the price you pay for it are largely the same number. **But Rev 1 overreached in three ways, and the corrections matter:**

- **Rev 1 only ever considered *buying* the rich put. You trade *credit* verticals — short premium.** A short put spread on a high-fee name *collects* the capitalized fee with a truncated tail. That case deserved a direct answer and didn't get one. The answer: you collect the fee **and** wear the expected decline; EV ≈ 0 again, *not* because harvesting is impossible but because it's a fair trade.
- **What is genuinely harvestable is the *wedge* (implied fee − actual fee), not the fee.** That is what a conversion/reversal monetizes. MPP measure it: implied fees are *"on average only slightly higher than quoted borrowing fees"* and the lending-market risk premium is *"approximately zero."* **The wedge is small on average and requires stock-borrow access and capital — an institutional barrier, not a structural one.** Rev 1's "structurally unharvestable" was wrong; "small, and not accessible to you" is right, and it's a weaker claim.
- **MPP's −0.01%/mo is an average over 162 *stock* anomalies' *stock* returns.** Transporting it onto option P&L crosses the same payoff gap this brief condemns below. It bounds the *stock*-side edge, not yours.

**→ Verdict unchanged, reasoning repaired: compute the parity-implied fee and use it as an *exclusion filter* (drop the ~12% high-fee name-dates) so fee-driven pseudo-signal cannot contaminate #1–#8.** Highest-value free derivation you can build — as a **control**.

### ② Earnings calendar — **Rev 2 reverses the forward verdict to BUY**

Two different objects:

- **Realized dates (backtest) → FREE.** SEC 8-K **Item 2.02** covers **Aug 2004→present, ~2.2M records, survivorship-bias-free, monthly ZIP bulk**. Spans your lake. **Paying for historical earnings dates is money set on fire.**
- **Forward scheduled dates (live) → BUY.** Rev 1 said don't, citing [Johnson & So, JFQA 2018](https://consensus.app/papers/details/47f687a396ae5c82a1b9277cbdd71e3c/?utm_source=claude_desktop) — **which finds the opposite.** They show firms scheduling **later-than-expected** dates announce **worse** news, and *"equity markets **fail to reflect** the information in these disclosures until the announcement itself"* while option markets *do* price the volatility-timing component. That is a documented, **un-arbitraged, forward-looking** signal available weeks ahead — and it needs the forward calendar as its **input**. **Rev 1 listed it as the best citation for not buying the thing it argues for.**

**→ BUY the forward calendar (low cost tier — [Zacks/Nasdaq Data Link](https://data.nasdaq.com/databases/ZEE)).** It is now the only affirmative purchase in this brief. It is cheap, it spans forward, and it unlocks both the D4 T−3 window *and* the Johnson–So scheduling signal.

### The rest, briefly

- **Signed flow → SKIP (impossibility, not judgment).** Canonical results ([Pan & Poteshman](https://consensus.app/papers/details/8834fa7da20251e987bc968555e0bf48/?utm_source=claude_desktop), [Ge, Lin & Pearson](https://consensus.app/papers/details/1c82a47eb8035d1a8db1a2b559168c8d/?utm_source=claude_desktop)) need CBOE proprietary signed open/close volume, never sold as history. Unusual Whales is forward-capture-only ⇒ **zero rows** in a frozen 2007–2026 panel, full multiplicity charge.
- **Dealer positioning → DERIVE.** Vendor GEX = exchange OI × greeks, which you own. Soebhag builds it from those inputs. **The free derivation captures ~all documented alpha because it's the same primitive.** Vendors sell convenience.
- **Fundamentals → SKIP.** [Cao et al. RFS 2017](https://consensus.app/papers/details/0dafce41f1e3521b8590bb0b342400f7/?utm_source=claude_desktop) show SR>2, but it's a **~30-characteristic family** (would consume a quarter of your ~100-trial budget for one family); [Neuhierl et al.](https://consensus.app/papers/details/ac43fe9c863552d5b298e6f027abf400/?utm_source=claude_desktop) find little incremental power after firm controls; [Choy & Hope](https://consensus.app/papers/details/1fa6eee3dcbc53f5bcd50676cdcdcb3e/?utm_source=claude_desktop) trace attenuation to changing fundamentals.
- **News/sentiment → SKIP.** [Boehmer et al.](https://consensus.app/papers/details/542c6acd94985c48aba734e3825fe1a0/?utm_source=claude_desktop) find public news sentiment explains *little* of even retail-imbalance predictability. Weak prior, huge researcher-degrees-of-freedom surface.
- **TRF retail → SKIP, structurally.** BJZZ identifies retail trades from **sub-penny prices in TAQ trade data**. Your lake is daily OHLCV; sub-penny increments do not survive daily aggregation. **Not merely unpurchased — unrecoverable in principle from EOD bars.**

---

## D4 — Event timing without a calendar (**substantially weakened in Rev 2**)

**Rev 1 claimed you could infer announcement *dates* from the term structure, citing [Crego & Kapraun, Management Science 2023](https://consensus.app/papers/details/2dfdf05242655de88311b626643617ed/?utm_source=claude_desktop). That was a misreading and it is the most consequential error in this brief.** They identify the ***informativeness*** of a **known, scheduled** announcement from the term-structure discontinuity — they *condition on* the date, they do not infer it. Their own results (insiders trading "one month before," analysts as substitutes) require the date as an input. **Rev 1 substituted *informativeness* → *date*, which is what produced the wrong "don't buy the calendar" verdict.**

**What actually survives — and it is less than Rev 1 claimed:**

| Edge | Recoverable from chains alone? | Grade |
|---|---|---|
| **Concave-smile event flag** | **Fully.** [Alexiou et al.](https://consensus.app/papers/details/1c4537aae1d25ca8a08cd0d7cc27c202/?utm_source=claude_desktop) construct it with **no calendar input** — genuinely chain-only, genuinely ex-ante. | **STRONG** |
| **Event-uncertainty magnitude** | **Fully.** [Dubinsky, Johannes, Kaeck & Seeger, RFS 2019](https://consensus.app/papers/details/9c76538602d559978486efe6ba7e7cbe/?utm_source=claude_desktop) (70 cites): estimators that separate announcement uncertainty from day-to-day vol, *"rely **only on option price information available prior to the announcement**."* **But note: their model puts jumps on *known* announcement dates** — again conditioning on timing. Magnitude yes; date no. | **STRONG (magnitude only)** |
| **Post-announcement crush** | **Mostly** — needs only the realized date, free from EDGAR historically. | **STRONG** |
| **Date inference itself** | **Weak.** Quarterly periodicity + prior-year 8-K dates bound the window to ~±3 days; no published method sharpens this from chains alone. **Literature is SILENT on chain-only date inference.** | **SILENT** |
| **Pre-announcement straddle drift** | **No.** [Gao, Xing & Zhang, JFQA 2018](https://consensus.app/papers/details/3b6769cb76725f8e913db2be0cd48f43/?utm_source=claude_desktop): +3.34% from **T−3 to announcement**. A 3-day window needs the date known in advance and exactly right; ±3-day uncertainty destroys it. | **MODERATE, needs calendar** |

**→ Residual value of a paid forward calendar: MODERATE, not LOW. Combined with Johnson & So (D3②), it is a BUY.**

Two honest offsets that keep it from being decisive: Gao et al. find the drift *"more pronounced for smaller firms… less trading volume/higher transaction costs"* — **your `ADV ≥ $10M` filter selects the names where it is weakest**; and Alexiou et al. show straddle returns are *lower* exactly when the event is visible in the smile — the market prices what your detector detects.

---

## D5 — Adversarial pass

### (a) The case for buying NOTHING — **weakened, and no longer my recommendation**

Rev 1 built this on D0 ("purchases are strictly dominated by deletions"). **That beam is gone:** the gate is satisfiable at N≈100, and deleting one family buys +0.011 MDE, not +0.48. What survives:

1. **The two purchases you'd most want, you provably don't need.** Parity-implied fee *beats* the paid feed ([MPP JF 2016](https://consensus.app/papers/details/fd64ddf03c4b5928aca428c82e1ee02f/?utm_source=claude_desktop)); historical earnings dates are free and complete from 8-K back to 2004. **Free dominates paid on evidence, not price.**
2. **Post-publication decay is real and hits bought signals hardest.** [McLean & Pontiff, JF 2016](https://consensus.app/papers/details/91c15861c4fc5b96bc84c44174fcd8ec/?utm_source=claude_desktop): −26% OOS, −58% post-pub. [Chen & Velikov, JFQA 2020](https://consensus.app/papers/details/1b9890ae7d465ddb99736db894bd3b79/?utm_source=claude_desktop): net of spreads + decay + modern era, the average anomaly nets **4bp/mo**. [Falck, Rej & Thesmar](https://consensus.app/papers/details/1b9cab4f5e2e563ab43e1dedeeeea958/?utm_source=claude_desktop) add the operationally sharpest result: *"the number of operations required to calculate the signal"* predicts OOS decay — **complex derived signals, exactly what vendor data enables, decay faster mechanically.**
3. **You haven't exhausted the free lake.** #1 (IdioVol, 216 cites, monotonic, structural mechanism) is bars-only and **wasn't on your candidate list.**

**Revised recommendation: buy the forward earnings calendar (cheap). Buy nothing else.** The "buy nothing at all" position now rests only on (1)–(3), which argue against *specific* purchases, not against purchasing.

### (b) The case that exactly one purchase is decisive

**If — and only if — you relax full-quoted-spread fills, it is intraday options history.** [Muravyev & Pearson, RFS 2020](https://consensus.app/papers/details/91e7a7bd6fd75c71a26aed3e79507231/?utm_source=claude_desktop): timing-adjusted effective spreads are *"**one-third smaller**"* than conventional effective spreads on average, and *"five times smaller"* for the timing subset — *"striking implications for the profitability of options trading strategies that involve taking liquidity."* *(Rev 1 rendered this as "you pay 3–5× the sophisticated participant." That misstates it: one-third smaller = 1.5×, and the paper compares conventional-effective vs timing-adjusted-effective, whereas your baseline is the full quoted spread — related, but different objects.)*

**Why I still don't recommend it.** The conditional fails: intraday execution timing is incompatible with *"EOD signals, t+1 entry"* — a structural commitment. Buying tick history to model fills you've pre-committed not to pursue buys a counterfactual. **Decide first whether EOD/t+1 is negotiable. If yes, this is decisive and nothing else is close. If no, skip it — and test #6 at your real fills rather than assuming either outcome.**

### (c) Where I contradict the Perplexity track — flagged for reconciliation

A census weights by citation count and abstract-level claims. That produces predictable errors — **and Rev 1 committed several of them itself, which is the best evidence that the failure mode is real.**

| # | Perplexity will likely say | I say | Decisive test |
|---|---|---|---|
| **1** | **IVS / parity deviations are top-tier** (509+341+313 cites) | **Largely a borrow-fee artifact; use as filter.** Cremers–Weinbaum's sample **ends 2005** and reports decay within it. | Regress IVS-sorted **vertical** returns on parity-implied fee **and** on the implied−actual fee *wedge* separately. *(Rev 1's test — "if alpha vanishes I'm right" — was not decisive: a short vertical is supposed to load on the fee. **Only the wedge separates "artifact" from "priced carry."**)* |
| **2** | **IV−RV is #1** (361 cites) | **Right on evidence, untested at your fills.** The contrary evidence is **ASX with 4 citations**, not US. | Backtest #6 at quoted / mid / mid+⅓ spread, **with initial margin modelled** (Do et al.'s omitted finding). |
| **3** | **O/S is well-supported** (327+321 cites) | **Repackaged IdioVol + borrow costs.** The corrections are low-cited and a census will underweight them. | Double-sort O/S × IdioVol. If O/S alpha dies within IdioVol quintiles, drop it. |
| **4** | **More families ⇒ more chances** | **Directionally wrong but weakly so.** N=100→10 buys +0.22 MDE; one family buys +0.011. **Rev 1 inflated this ~20×.** The real constraint is **panel length** (17.9 of 19 years at N=100). | Agree the objective is *P(≥1 true survivor)*, then note it's nearly flat in N over 10–150. |

**Where the other track is likely right and I was wrong:** if measured `σ_trial` ≈ 0.5 rather than 0.23, my D0 "PASS" inverts to "FAIL" everywhere and Rev 1's pessimism was accidentally correct for the wrong reason. **Measure it.**

**The genuinely load-bearing gap — SILENT, and the thing to fix first.** The entire D1 evidence base is **delta-hedged option returns and long-short straddles**. You trade **defined-risk verticals and iron condors, 2 days–8 weeks**. A search returns almost nothing of quality on vertical/condor returns in a US single-name cross-section — practitioner notes, an [SPX-only 0DTE study](https://consensus.app/papers/details/07edc9db87e957b19b08c4c91b59ee3a/?utm_source=claude_desktop), an [ASX condor study](https://consensus.app/papers/details/f1fa8c83af675952830fc0b359f9b262/?utm_source=claude_desktop) (n=1 stock, 3 years). **Every effect size here is transported across a payoff gap no paper has validated.** Delta-hedging isolates the vol premium continuously; a vertical truncates both tails and holds discretely.

**Rev 1 identified this gap and then violated it three times** (ASX cost result → US signal; MPP stock-anomaly returns → option P&L; the whole delta-hedged base → verticals). That is not a coincidence — **it is how easy this error is to make, which is exactly why it should be your first piece of original work.** Neither track can cite its way out.

---

## One-page decision matrix

**Feature families:**

| Family | Evidence | Post-2015 survival | Cost | Verdict | Best citation |
|---|---|---|---|---|---|
| **1. IdioVol** | STRONG | Likely intact (structural) | $0 | **ANCHOR — build first** | [Cao & Han, JFE 2013](https://consensus.app/papers/details/7a10ffdf3e705c9ab150f5dc63f4b2d6/?utm_source=claude_desktop) |
| **2. Term slope** | STRONG | Moderate (hedging pressure ⇒ decays) | $0 | **INCLUDE** | [Vasquez, JFQA 2017](https://consensus.app/papers/details/85f28e86c7415a72bbd1a536099c1524/?utm_source=claude_desktop) |
| **3. Vol-of-vol** | MOD→STRONG | Likely intact | $0 | **INCLUDE** (orthogonal) | [Cao et al., QJF 2023](https://consensus.app/papers/details/a172b8b72dac563c88f5e863a99d1935/?utm_source=claude_desktop) |
| **4. Concave-IV** | MODERATE | Intact (2025) | $0 | **INCLUDE as conditioner** | [Alexiou et al.](https://consensus.app/papers/details/1c4537aae1d25ca8a08cd0d7cc27c202/?utm_source=claude_desktop) |
| **5. Turnover-momentum** | MOD→STRONG ⬇ | Intact US; **fails in China** | $0 | **INCLUDE, watch** | [Medhat & Schmeling, RFS 2021](https://consensus.app/papers/details/eb955f80e3b45272aecb2f881480a5f8/?utm_source=claude_desktop) |
| **6. IV−RV / VRP** | STRONG gross | **Net = open question** | $0 | **TEST at real fills + margin** | [Goyal & Saretto, JFE 2009](https://consensus.app/papers/details/ee2f68ff9d245143b15c8d369335bedd/?utm_source=claude_desktop) |
| **7. RNS / skew** | MOD→STRONG | Moderate | $0 | **INCLUDE — orthogonalize** | [Bali & Murray, JFQA 2013](https://consensus.app/papers/details/0e555b8c651f57c1830b58e52b0c7add/?utm_source=claude_desktop) |
| **8. OI net gamma** | **THIN** | Unknown | $0 | **CONDITIONER — below MDE** | [Soebhag, JEF 2023](https://consensus.app/papers/details/8e640b17797651ab987e923556b2e2bc/?utm_source=claude_desktop) |
| ~~IVS / parity~~ | STRONG→artifact | **Declining since 2005** | $0 | **FILTER, not alpha** | [MPP, JFE 2025](https://consensus.app/papers/details/2be044184028553ebcf1fbc0a65b4090/?utm_source=claude_desktop) |
| ~~O/S~~ | MOD→characteristic | Weak | $0 | **DROP** (⊂ #1) | [Sheng, FRL 2021](https://consensus.app/papers/details/c6da8fa10c3b54938f10fd50a9e6b3cf/?utm_source=claude_desktop) |
| ~~Put-call ratio~~ | STRONG, **needs signed data** | n/a | — | **DROP** | [Blau et al., JBF 2014](https://consensus.app/papers/details/75ec38518715558a99d176509512fc57/?utm_source=claude_desktop) |
| ~~ΔOI~~ | **SILENT** | — | $0 | **DROP** (⊂ #8) | [Harris et al.](https://consensus.app/papers/details/d26fcad51d1d5e6b9effc7b03194aa15/?utm_source=claude_desktop) |
| ~~Butterfly~~ / ~~VRP cond.~~ | — | — | $0 | **MERGE → #4 / #2** | [Lehnert](https://consensus.app/papers/details/12f52f4856f353679804e2d4d45003c2/?utm_source=claude_desktop) |

**Data categories:** see D3 table above. **One buy: the forward earnings calendar.**

---

## What to do Monday, in order (Rev 3)

0. **Audit entitlements first — ORATS + Massive.** *This should have been step zero in Rev 1 and wasn't.* Five D3 verdicts collapse into a checklist: forward earnings calendar (`wksNextErn`+`nextErnTod` / TMX-WSH), borrow (`borrow30`, `securityType`), ex-earnings IV (`exErnIv30d`, `impliedIee`), vol-of-vol (`volOfVol`), intraday (Aug 2020+). **Do not spend money before this.**
1. **Measure `σ_trial`** on your first ~20 trials — decides viability (0.23 → PASS at N≈100; 0.50 → FAIL everywhere). For the ρ half, ORATS `correlSpy1y` is a **query, not a project** — and it lets you *select* the universe on ρ (`correlSpy1y < 0.3` = idiosyncratic), not merely measure it.
2. **Validate the payoff-structure transport.** Reproduce one delta-hedged result (#1, Cao–Han) and re-run it as a vertical. **If it doesn't survive, the entire D1 literature is inadmissible for your instrument** — no data fixes that. *Still the largest unaddressed risk in the programme.*
3. **Ship the borrow filter today.** It's a filter on `securityType` (HTB = 1,2) / `borrow30`, not a build. Drop high-fee name-dates before any feature testing.
4. **Protect panel length.** At N=100 you need 17.9 of 19 years. Combinatorial-purged CV, not walk-forward.
5. **Cluster trials before counting.** Budget ≈100–150 clustered trials.
6. ~~Buy the forward earnings calendar.~~ → **Verify you already have it** (see step 0).
7. **Test #6 (IV−RV) at quoted / mid / mid+⅓ spread, with initial margin modelled — using the ORATS Aug-2020+ intraday slice.** This tests D5(b)'s "decisive purchase" for free. Note #6 is also **commoditized** (`orFcst20d` ships with published 1.15/0.85 thresholds), which is a stronger reason to demote it than the ASX cost study.
8. **Re-run this brief's D0 numbers yourself.** Rev 1 got them wrong in a way that survived a confident write-up. Scripts: `/tmp/dsr.py`, `/tmp/dsr2.py`, `/tmp/fix.py`, `/tmp/fix2.py`.

---

## Corrections (Rev 1 → Rev 2)

Itemized so the Perplexity track can audit the reconciliation:

| # | Rev 1 claim | Status |
|---|---|---|
| 1 | *"Once trials pass ~50, no sample length rescues you — INFEASIBLE."* | **RETRACTED.** Froze `σ_trial`=0.5 while sweeping T to 5,233 years. Under the DSR null, dispersion *is* sampling noise and must shrink as √(1/T). Corrected: **gate passes at N≈100 on 19 years.** |
| 2 | *"Drop the 8-week hold bucket — 454 effective obs."* | **RETRACTED.** Applied the **long-only** design effect to **dollar-neutral long-short** portfolios, where the common factor cancels. Corrected: **~4,076 effective obs. Breadth is not binding at any hold.** |
| 3 | *"Deleting a family beats four years of data."* | **RETRACTED.** Required deleting 90% of trials, not one family. One family = **+0.011 MDE**. ("four" should also have read "fourteen.") |
| 4 | *"Term-structure kinks → announcement date"* (Crego & Kapraun) | **RETRACTED.** Paper identifies **informativeness of a known scheduled** announcement; it conditions on the date. **Chain-only date inference: literature is SILENT.** |
| 5 | Forward earnings calendar → **don't buy**, citing Johnson & So | **REVERSED → BUY.** Johnson & So find an **un-arbitraged forward signal requiring that calendar**. Cited against its own finding. |
| 6 | Borrow fee *"structurally unharvestable in options"* | **SOFTENED.** Correct claim: the harvestable object is the implied−actual **wedge**, measured ≈0 on average, and it needs borrow access. Rev 1 also ignored the **short**-vertical case, which is this platform's actual instrument. |
| 7 | Do et al. *"closes the loop"* / *"nearly airtight"* on IV−RV costs | **DOWNGRADED.** **ASX, 4 citations** — a venue transport this brief condemns elsewhere. Also omitted its most relevant finding: **initial margins** dominate for short option positions. |
| 8 | *"You pay ~3–5× the sophisticated participant."* | **CORRECTED.** Muravyev–Pearson: *one-third smaller* (1.5×) on average; 5× only for the timing subset — and vs. *conventional effective*, not quoted. |
| 9 | Medhat & Schmeling **STRONG** | **DOWNGRADED to MOD→STRONG.** [Yue et al. 2022](https://consensus.app/papers/details/0c0952ce72b553e793358fb4b5b5cc1e/?utm_source=claude_desktop) fail to replicate in China; Rev 1 listed only corroborations. |
| 10 | Citation-count standard applied only where convenient | **FIXED.** Applied consistently: it now also downgrades #5 and the ASX result in #6, not just Soebhag. |
| **11** | **Wrote the whole D3 buy/derive/skip matrix without auditing existing entitlements** | **Rev 3.** You have **ORATS + Massive**. Borrow, ex-earnings IV, vol-of-vol, forward earnings calendar, and 2020+ intraday are **already owned**. Rev 2's only affirmative purchase (forward calendar) collapses to an entitlement check. **The most basic error in the brief and the last one found — I researched the market before checking the inventory.** |
| **12** | *"Monday step 1: measure ρ"* framed as a project | **Rev 3.** ORATS `correlSpy1y` is a field. It's a query — and it enables *universe selection* on ρ, a lever Rev 1–2 missed entirely. |
| **13** | #6 (IV−RV) demoted on transaction costs (4-cite ASX study) | **Rev 3: stronger reason found.** `orFcst20d` ships with **published thresholds** (1.15 sell / 0.85 buy). It's not a research finding — it's a **product tooltip** every subscriber sees. Decay logic applies far harder than the cost argument. |

**Unchanged and still load-bearing:** parity-implied fee beats the paid feed (and ORATS already computes it); 8-K Item 2.02 makes historical calendars free; GEX is derivable from OI×greeks; signed flow has no history at any price; BJZZ retail is unrecoverable from EOD bars; **the payoff-structure transport gap is the biggest unaddressed risk in the programme.**

**Error pattern across three revisions, stated plainly so the Perplexity track can weight this brief accordingly:** Rev 1 was confidently wrong on arithmetic (frozen σ_trial, long-only breadth formula), confidently wrong on a citation direction (Johnson & So, Crego & Kapraun), and confidently wrong on inventory (never checked ORATS/Massive). **Each error survived a fluent write-up and was caught only by adversarial re-reading.** Weight the *tests* in this document above its *verdicts*.

---

### Sources

Academic citations hyperlinked inline (Consensus). Non-academic:
[SEC 8-K Item 2.02 dataset](https://sec-api.io/datasets/earnings-results-form-8-k-item-2-02) · [Cboe DataShop](https://datashop.cboe.com/) · [Cboe free historical data](https://www.cboe.com/us/options/market_statistics/historical_data/) · [FINRA Equity Short Interest (free bulk)](https://www.finra.org/finra-data/browse-catalog/equity-short-interest/files) · [Nasdaq Data Link — Zacks Earnings Estimates History](https://data.nasdaq.com/databases/ZEE) · [ORTEX coverage](https://public.ortex.com/help-stock-short-interest-data-row/) · [Options data provider comparison](https://www.alphanume.com/blog/best-options-data-providers-for-systematic-trading-research)
