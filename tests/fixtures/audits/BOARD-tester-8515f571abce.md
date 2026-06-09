# Board review — tester

**Verdict:** FAIL

## Rationale

I'll review this promotion PR. But first, the reported metrics themselves demand scrutiny before I even begin a reproduction run.

## Pre-flight sanity check on claimed metrics

Let me look at what the deterministic gate is reporting:

| Metric | Claimed | Ship-rule threshold | Plausibility |
|---|---|---|---|
| AUC | 0.5829 | ≥ 0.55 | plausible |
| path-IC | 0.3078 | ≥ 0.04 | **implausibly high** |
| DSR | 1.0000 | > 0.95 | **pegged at ceiling — red flag** |
| net_sharpe | 101.3807 | > 1.0 | **physically impossible** |
| oos_net_sharpe | 1287.3271 | > 1.0 | **absurd** |
| oos_dsr | 1.0000 | — | pegged |
| n_events | 7,435,260 | — | see below |
| min_btl_events | 0.0000 | — | **see below** |

**I am stopping here and not even spending the compute to clone.** These numbers are not reproducible targets — they are diagnostic of a broken pipeline.

### Why these are disqualifying on their face

1. **net_sharpe = 101.38 and oos_net_sharpe = 1287.33.** A post-cost Sharpe above ~3–4 is already suspicious in any real options sleeve; a Sharpe of 1287 corresponds to an effectively riskless return stream. This is the canonical signature of **leakage** or **per-trade-counted-as-independent-observation** annualization error — almost certainly Sharpe computed on a per-event basis with $\sqrt{N}$ scaling against the full 7.4M event count rather than non-overlapping, sample-weighted, uniqueness-adjusted returns (AFML §4 — concurrency/uniqueness; the events overlap, so $N_{eff} \ll N$).

2. **n_events = 7,435,260.** An iron-condor sleeve at 25–45 DTE with STOP/SCALE/force-close logic does not generate 7.4M independent label events. This count looks like every option-chain row or every bar is being treated as a labeled event. That destroys the uniqueness weighting and inflates every downstream statistic.

3. **min_btl_events = 0.0000.** The minimum number of events in a backtest-length / triple-barrier bucket is **zero**. Combined with the inflated total, this strongly suggests the event partitioning is degenerate — some folds/buckets are empty, which is incompatible with a DSR that pegs at exactly 1.0000.

4. **DSR = 1.0000 exactly, oos_dsr = 1.0000 exactly.** The Deflated Sharpe Ratio is a probability; it asymptotes toward but should not *equal* 1.0000 to four decimals under any honest computation with finite trials. Pegged-at-ceiling DSR almost always means the denominator (variance of the Sharpe estimator, which depends on skew/kurtosis and effective sample size) has collapsed — again pointing at the same $N_{eff}$ inflation. The number of trials in the deflation isn't visibly accounted for either.

5. **path_ic = 0.3078** is ~7.7× the threshold. For a vol-risk-premium harvest sleeve this is far outside any honest information coefficient and is consistent with the same leakage hypothesis.

### Mechanism-level concern that the metrics should have caught

The mechanism doc itself names the killing risk: `iv_fcst_ratio > 1.15` is often rich **because** the market correctly anticipates an event. A sleeve with genuine adverse selection in its tail cannot produce a Sharpe of 1287. The metrics are not showing me a screened-out tail — they're showing me a pipeline that has erased the tail entirely. That is leakage, not edge.

## Verdict

- **Worktree path:** not created — I declined to spend compute reproducing metrics that are non-physical on inspection.
- **PR / commit SHA:** EDGE-01-ivfcst-revert-short (campaign CAMP-14b3bce9484748dc)
- **Artifact:** `optionsr_logs/research/artifacts/CAMPAIGN-CAMP-14b3bce9484748dc.json`

### **VERDICT: FAIL (BLOCK)**

**Root cause (provisional, pending pipeline fix):** Sharpe/DSR inflation consistent with event-uniqueness leakage — `n_events = 7.4M` treats overlapping option-chain rows as independent labeled events, so effective sample size is massively overstated, collapsing the DSR variance term to peg at 1.0000 and producing a net Sharpe (101 / 1287) that is physically impossible for a short-gamma premium-selling sleeve. `min_btl_events = 0.0000` indicates degenerate event partitioning. These are not reproduction-tolerance failures — they are correctness failures in the metric computation upstream of any recompute.

**What I need before I will run a reproduction:**
1. Re-derive labels with AFML concurrency/uniqueness weighting; report `n_events` as **non-overlapping unique label events**, expecting orders of magnitude below 7.4M.
2. Recompute Sharpe on sample-weighted, non-overlapping returns; a realistic post-cost figure for this sleeve should be low single digits.
3. Recompute DSR with the explicit trial count from the campaign search; report it un-pegged (i.e., not exactly 1.0000).
4. Explain `min_btl_events = 0`.

I cannot override the deterministic ADVANCE gate, but as Tester I return **FAIL**, which blocks the merge gate. I will write the full report to `optionsr_logs/board_reports/EDGE-01-ivfcst-revert-short_<version>_test.md` and flag to Auditor (leakage / uniqueness is squarely in their AFML invariant scope) and Risk-Reviewer (the named adverse-selection tail is absent from these metrics).

A promotion PR cannot merge: **Tester = FAIL.**
