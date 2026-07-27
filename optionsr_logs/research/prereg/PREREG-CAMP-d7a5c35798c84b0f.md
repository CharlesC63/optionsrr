> # ⚠️ CITATION CORRECTION — ONE CITED BURIAL DOES NOT EXIST ⚠️
>
> **This banner was written by hand on 2026-07-27 and prepended after the fact. It is
> NOT part of what the research loop produced.** Commit B of PR #308 changed this file in
> exactly four ways: it prepended this banner; it added an inline correction to the
> `**Committed:**` line; it struck through the trailing git-order sentence in place; and
> it appended a `POST-HOC COMMIT PROVENANCE` section. Each is labelled where it appears,
> and the diff for this file deletes exactly **2 lines** — the two corrected in place.
> Recover the loop's original output with `git show f7de4f0:<this path>` (commit A of
> PR #308).
>
> **This file is NOT stamped VOID, and this banner does not void it.** `CAMP-d7a5c35798c84b0f` is
> **not** one of the four campaigns in the LOCK-035 amendment 001 VOID table
> (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:51-54` — rows: `CAMP-7e58b8cbec974100`, `CAMP-e572eae594284ea7`,
> `CAMP-1e81d85375a44322`, `CAMP-9159cf1c124148be`), so §A1(a) does not reach it. The
> campaign was BLOCKED-ON-DATA and the deterministic gate never ran, so this file carries
> no gate verdict and no DSR, AUC, path-IC, Sharpe or backtest statistic *produced by* the
> campaign; where a prereg names such a figure at all it is an ex-ante threshold, not a
> result.
> It also consumed no LOCK-035 multiplicity spend: `grep -c d7a5c35798c84b0f
> optionsr_logs/trial_manifest.json optionsr_logs/generated_trial_manifest.json` returns
> `0` for both, and §A1(b) counts only "The +14 configurations / +4 campaigns and the
> global trial-manifest entries n=19…22" (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:83-84`).
>
> **What IS wrong with this file — one citation, not the file.** At **line 25**
> (`cemetery_ack`) — line numbers are those of the **original** artifact,
> `git show f7de4f0:<this path>`, before this banner shifted them — it cites
> `GEN-termslope-calm-condor-01` as *buried*; verbatim: `'GEN-termslope-calm-condor-01 (buried, moratorium 2027-07-06): acknowledged — calm-regime condor selling on term_slope_30_90; no overlap in column, regime, side, or structure.'`.
> `data/cemetery.parquet` holds **18 rows** and contains **no row for that edge** —
> verified by direct read on 2026-07-27. The 19th row was deliberately **discarded,
> never written**: `optionsr_logs/MASTER_LOG.md:1733-1736` (D-R13-2). The only
> `2027-07-06` moratorium in the cemetery belongs to `GEN-ivstress-pcs-01` (row 17) —
> a different edge, from a different, non-VOID campaign.
>
> **And the edge it names is itself VOID.** `GEN-termslope-calm-condor-01` is row 1 of
> the VOID table cited above, and §A1(a) (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:74-81`) names "cemetery burial"
> among the products of which "None may be cited … in a prereg". So the citation would
> be barred even if the burial existed.
>
> **Scope of this correction: the citation is void; the file is not.** No number in this
> file has been revised, and nothing here re-adjudicates the campaign.

---

# PREREG CAMP-d7a5c35798c84b0f

**Committed:** 2026-07-22T00:03:49.297138+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-31258d17
**Sleeve:** GEN-defvol-regime-pdv-01
**Edge:** GEN-defvol-regime-pdv-01
**Repo HEAD (campaign start):** 0e812d10d9049321314a5d4b87949049f29295cd
**config/costs.yaml sha256 (LOCK-005):** 1736d5d3cc3972da8fc4e3d6cb7862d08e4837ab117a3452b1edc9a137a81a1b

## Reproducibility manifest (institutional #34/#71 — additive, report-only)
**PYTHONHASHSEED:** unset (hash randomization active; runner determinism does not rely on it)
**Process-global RNG seeding:** none — the research runner sets no process-global numpy/random seed; the pipeline's stochastic steps use explicitly-seeded local generators (``numpy.random.default_rng`` with fixed integer seeds), so results are deterministic without a process seed.
**Python:** 3.12.12
**numpy:** 1.26.4
**pandas:** 2.3.3
**scipy:** 1.17.1
**Coverage snapshot (registry as-of token):** bars:2016-07-05..2026-07-02,iv_surface:2007-01-03..2026-06-24,strikes:2007-01-03..2026-06-24

Report-only provenance: this manifest pins the seed policy, environment library versions, and the data-coverage snapshot for third-party recreation; it does NOT enter the deterministic four-metric gate and changes no verdict.

## Mechanism (required)
(1) Economic mechanism: volatility clusters at the monthly horizon — when the trailing-month realized vol (hv_20d) of a LOW-BETA defensive mega cap (staples/healthcare/utilities/megacap financials, names whose normal hv_20d runs ~10-15% annualized) rises into the 15-20%+ band, it marks a broad institutional de-risking regime, because defensive names only realize that vol when vol-target, risk-parity and drawdown-constrained portfolios are actively de-levering across the book. That de-levering is mechanically slow (committee governance, scheduled rebalance windows, margin schedules), so the state predicts both continued elevated realized vol and negative drift over the following 2-8 weeks. The option market's marginal seller in this state is the IV-rank-anchored income seller who reads post-rise IV as 'rich' against the name's unconditional 1-year distribution and sells puts into the regime; conditional on the regime, the volatility risk premium compresses or inverts (stress-state realized >= implied), so the put side is under-, not over-priced for the state. A 25-45 DTE 40-delta/20-delta put debit vertical monetizes the negative conditional drift with largely offsetting vega across the two legs (mitigating the 'buying expensive vol' objection) at defined risk. The universe is deliberately restricted to defensive/low-beta mega caps so the hv_20d 0.15-0.20 grid is a genuine regime extreme for every member (for high-beta names those levels are unconditionally normal and the trigger would be dishonest — that restriction is declared here in prereg, not discovered post hoc). (2) Who loses and why they transact anyway: IV-rank/percentile-mandated premium sellers (income overlays, covered-strangle and CSP programs whose rulebooks fire when rank is high) anchor on the unconditional vol distribution rather than the regime-conditional one; dip-buyers anchored to pre-stress prices in 'safe' blue chips supply the delta. Both transact by mandate/heuristic, not state-conditional valuation. (3) Persistence: IV-rank selling heuristics are commercialized, retail- and overlay-institutionalized, and sticky; deleveraging cascades take weeks by construction; taking the other side requires being short 'safe' blue chips into elevated vol — career- and mandate-expensive, so the state-conditional discount is not arbitraged away. (4) Falsifiable prediction: conditional on hv_20d >= threshold (grid {0.15, 0.17, 0.19, 0.20}, all within the observed column range, upper tail vs reference p50 ~0.117), 25-45 DTE 40/20-delta put debit verticals entered at crossed spread earn positive post-cost expectancy clearing LOCK-027 including the disjoint-OOS delta-1 leg (conditional forward drift negative beyond drift-null); if defensive-name vol spikes resolve as V-shaped recoveries with flat-to-positive drift, the verticals bleed their debit and the memo FAILs. Honest notes and declared biases: per-symbol hv_20d distributions NOT COMPUTED (field-level lake pulls returned only trade_date/ticker on the probe; grid rests on inventory reference stats and the declared defensive-universe restriction; if realized event counts run narrower than estimated, UNDERPOWERED parking is accepted). Events cluster in stress tapes — clustering deflates effective n; drift-null binomial + honest sqrt(events/yr) annualization apply. Long-only defined-risk debit structure: no early-assignment bias. Standing P1.4 universe-freeze liquidity-momentum bias acknowledged — it is conservative (anti-flattering) for a short-drift hypothesis. Per-strike liquidity gate applies at both traded legs; engine skips are honest sample loss and will be reported.

## Params
{'edge_id': 'GEN-defvol-regime-pdv-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'hvs', 'trigger_column': 'hv_20d', 'trigger_op': '>=', 'trigger_threshold': None, 'trigger': 'hvs.hv_20d >= grid[0.15, 0.17, 0.19, 0.2]', 'structure': 'put_debit_vertical', 'confirmation': 'cemetery_search and retest_queue_check consulted (twice each) this cycle; all surfaced collisions named in cemetery_ack with material differences. Prereg committed before any engine run; W=21 (default) liquid_priced screening; costs per config/costs.yaml, crossed-spread entry fills; per-strike liquidity gate at both traded legs; declared regime/universe restriction (defensive low-beta mega caps) committed in prereg, not post hoc; sections whose inputs were not computed are marked NOT COMPUTED.', 'stops': 'Defined risk: max loss = net debit paid at entry (crossed spread: long leg at ask, short leg at bid; missing quotes or non-positive width = engine skip, honest sample loss). No intraperiod stop; settle at expiry against RAW underlying close per engine (2-8 week hold within 25-45 DTE). Debounce: one event per name per regime episode (first threshold crossing; re-arm only after hv_20d < 0.12).', 'sample_target': 200, 'universe': ['KO', 'PEP', 'PG', 'JNJ', 'MRK', 'WMT', 'COST', 'MCD', 'T', 'VZ', 'SO', 'DUK', 'WM', 'ABT', 'MDT', 'MMC', 'CL', 'KMB', 'GIS', 'SYY', 'ED', 'AEP', 'XOM', 'CVX', 'JPM', 'BAC', 'CSCO', 'IBM', 'V', 'MA', 'HD', 'LOW', 'UNP', 'HON', 'GILD'], 'trigger_threshold_grid': [0.15, 0.17, 0.19, 0.2], 'generated': True, 'title': 'Defensive-Name Vol-Regime Continuation: buy 25–45 DTE put debit verticals when trailing-month realized vol in low-beta mega caps is at regime highs', 'long_delta': 0.4, 'short_delta': 0.2, 'target_dte': 35, 'target_dte_low': 25, 'target_dte_high': 45, 'book': 'H3', 'cemetery_ack': ['EDGE-01-ivfcst-revert-short (moratorium until 2027-05-27 + retest queue): acknowledged — EDGE-01 SOLD premium on IV-forecast reversion (monies_forecast iv_fcst_ratio trigger). This memo is LONG premium (debit vertical), triggered on REALIZED vol regime (hvs.hv_20d), and its thesis is the state-conditional INVERSION of the premium EDGE-01 tried to sell — opposite side, different dataset/column, different losers (IV-rank sellers vs vol buyers). Not a premium-selling memo; no moratorium subject matter reproposed.', 'EDGE-13-squeeze-ultra-system (retest queue): acknowledged — delta-1/system squeeze-breakout momentum system on price/vol COMPRESSION; this memo triggers on realized-vol EXPANSION regimes with a defined-risk options expression; different signal state and P&L driver.', 'GEN-ivstress-pcs-01 (buried, moratorium 2027-07-06): acknowledged — that edge SOLD put credit spreads on an implied-vol stress trigger (short premium). This memo takes the OPPOSITE side in a related state: LONG put debit verticals on a REALIZED-vol regime trigger (hvs.hv_20d, different alias-canonical column and dataset), predicting the sellers in that state are the losers — the mirror image, materially different mechanism and side.', 'GEN-termslope-calm-condor-01 (buried, moratorium 2027-07-06): acknowledged — calm-regime condor selling on term_slope_30_90; no overlap in column, regime, side, or structure.']}

~~Committed FIRST, before the campaign runs (the git-order discipline).~~ **STRUCK POST HOC 2026-07-27 — FALSE FOR THIS FILE:** this artifact was not committed to git until 2026-07-27, after the campaign had already run; see "POST-HOC COMMIT PROVENANCE" below. The deterministic four-metric advancement gate disposes; the Hypothesis agent has zero trading authority.

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written change to this file — this
section, the banner at the top where one is present, the inline correction on the
`**Committed:**` line, and the struck-through git-order sentence — is labelled as such
where it appears. Those two corrections are the only lines of the loop's output that
were touched. Recover the loop's original output with:

```
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-d7a5c35798c84b0f.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-22T00:03:49.297138+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | not applicable — the deterministic gate never ran for this campaign (BLOCKED-ON-DATA), so it produced no trial-manifest or cemetery entry. The campaign nonetheless ran, and blocked, before this file entered git. |

**Why this matters.** `optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names
"prereg-first commits" in the charter's **Append-only evidence** invariant — bullet 7
under the heading at `:172`. Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`.
That invariant was **not** satisfied for this artifact: the file sat untracked on the
machine that wrote it while its campaign ran, and reached git only on 2026-07-27, after
the campaign had finished. Committing it now is the honest disclosure of a control that
was already broken — it is **not** a retroactive claim that the control held.

**What was NOT changed.** The `## Mechanism` and `## Params` sections — the
experimental design — are untouched, and so is every field the replication parser
reads (`src/optionsr/agents/research/replication.py:249` `parse_prereg`). Nothing in
this remediation revises, softens or re-adjudicates a single number. The only prose
altered above is the trailing git-order sentence, which is struck through in place
rather than deleted, and the `Committed:` line, which keeps its original value and its
machine-readable token and gains an inline correction.
