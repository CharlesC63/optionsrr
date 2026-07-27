> # ⛔ VOID — DO NOT CITE ⛔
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
> **Why this file is stamped VOID:**
>
> - **It is a product of campaign `CAMP-9159cf1c124148be` (edge `GEN-hvregime-longput-etf-01`)** — row 4 of the
>   four-campaign VOID table at `optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:51-54`. Those four campaigns were adjudicated
>   between 2026-07-18T08:00Z and 2026-07-21T01:38Z on a checkout of `main` that did
>   **not** contain the DF-1 honest-data gate
>   (`src/optionsr/agents/research/data_gate.py`) — `…LOCK-035_amendment_001….md:43-46`.
>   That record rules on four campaigns "whose substrate is now known to have been
>   dishonest" (`…LOCK-035_amendment_001….md:18`).
>
> **Effect — LOCK-035 amendment 001 §A1(a) (`optionsr_logs/decisions/LOCK-035_amendment_001_tainted_pre_df1_trial_disposition.md:74-81`):** no gate verdict, DSR,
> path-IC, AUC, Sharpe, PBO, backtest statistic, Board opinion or cemetery burial
> appearing in this file carries **any** adjudicative weight, and none of it may be
> cited — for or against any edge, family, sleeve, indicator or system — in a prereg,
> edge report, Board record, promotion memo, master-plan row, or any later LOCK. The
> file is retained as **history** and is stamped VOID. The multiplicity spend the
> campaign consumed remains COUNTED, permanently (§A1(b)).
>
> **This is not a re-adjudication.** No number below has been revised. Any conclusion
> this file appears to support must be re-derived from scratch on the post-DF-1
> substrate before it may be relied on.

---

# PREREG CAMP-9159cf1c124148be

**Committed:** 2026-07-21T01:29:14.611118+00:00 — **MISLEADING LABEL, CORRECTED POST HOC 2026-07-27:** this is
the timestamp at which the research loop *wrote this file to the local filesystem*. It
is **not** a git commit and never was. This file first entered git on 2026-07-27; see
"POST-HOC COMMIT PROVENANCE" at the end of this file. The literal label is left in
place only because `src/optionsr/agents/research/dry_guard.py:78` parses the exact
token and the date that follows it; renaming it would silently change that guard's
behaviour.
**Hypothesis:** H-1cb5f574
**Sleeve:** GEN-hvregime-longput-etf-01
**Edge:** GEN-hvregime-longput-etf-01
**Repo HEAD (campaign start):** 245545e52f5ba3d9c9a3c4d9ea936cf58fa67201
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
(1) Economic mechanism: volatility regimes are persistent at the quarterly scale — when 60-day realized vol (hvs.hv_60d) on broad index ETFs is elevated, the conditional distribution over the next 2-8 weeks carries both higher vol and fatter left tails (vol clustering + the leverage/feedback effect). The dominant option-supply flows on index products — put-write indices (PUT/WPUT-style), covered-call income ETFs, and short-vol yield overlays — sell premium continuously at prices anchored to long-run average premia and to distribution targets, so monthly-tenor index puts systematically underprice regime persistence once realized vol has shifted up. Buying ~40-delta, 25-60 DTE ETF puts in the elevated-regime state purchases vega and crash convexity below regime-fair value. The universe is deliberately ETF-only so the absolute HV threshold is a coherent cross-sectional regime filter (index-scale vol, matching the observed 0.10-0.23 hv_60d range). (2) Who loses and why they transact anyway: systematic index put-sellers and derivative-income mandates are the counterparties — their charter is continuous premium harvesting on exactly these ETFs, so they keep writing puts through the elevated regime at anchored prices rather than stepping aside; dip-buyers supply the delta on the other side out of anchoring to recent higher prices. Both transact for mandate/behavioral reasons, not because the price is fair for the regime in force. (3) Persistence: the flows are structural — put-write and income products cannot pause selling without abandoning their product; exploiting the underpricing requires holding negative-carry long-vega positions through noisy multi-week windows with lumpy payoffs, which fast capital declines; vol clustering itself is a physical market property that cannot be arbitraged away. (4) Falsifiable prediction: long puts (~40-delta), 25-60 DTE (closest to 45), entered at crossed-spread ask on index/sector ETFs when hvs.hv_60d > threshold (bounded, reachable grid 0.14/0.16/0.18/0.20 within the observed 0.0975-0.2321 range, p95=0.194), settled at expiry on RAW close, beat the drift-null (matched unconditional long-put entries) post-cost and clear LOCK-027 (AUC>=0.55, path-IC>=0.04, DSR>0.95, post-cost Sharpe>1.0, plus disjoint-OOS delta-1 leg). If monthly index IV already fully prices regime persistence (conditional entries do not beat unconditional post-cost), the mechanism is falsified. HONESTY NOTES: conditional event frequencies and the IV-response lag were NOT computed this cycle (vol columns did not materialize on my lake handles; grid and expected-events band derive from inventory percentile stats only); long puts fight positive index drift — the drift-null comparison is exactly the falsification test; long-premium structure has no early-assignment exposure; standing P1.4 frozen-universe liquidity-momentum bias applies; W=21 default liquid_priced universe; ETF-only universe declared in prereg, not discovered post hoc.

## Params
{'edge_id': 'GEN-hvregime-longput-etf-01', 'family': 'vol_pricing', 'readiness': 'runnable', 'dataset': 'hvs', 'trigger_column': 'hv_60d', 'trigger_op': '>', 'trigger_threshold': None, 'trigger': 'hvs.hv_60d > grid[0.14, 0.16, 0.18, 0.2]', 'structure': 'long_put', 'confirmation': 'Discovery window 2022-01-03 → 2025-06-30 on the frozen liquid_priced universe (W=21); mandatory disjoint OOS confirmation window 2025-07-01 → 2026-06-24 including the delta-1 leg (net_stopfill), per LOCK-027. Drift-null binomial vs matched unconditional long-put entries; BH-FDR across the 4-cell grid; UNDERPOWERED parking if any cell < 60 events.', 'stops': 'No intraday stops; defined-risk long premium — max loss is the debit paid at crossed-spread entry (long fills at ask). Hold to expiry, settle against RAW underlying close per engine. De-overlap entries per name (one open position per ETF at a time). Per-strike liquidity gate at the traded leg (nonzero OI+volume, bid>0, bounded relative spread); failures are honest skips.', 'sample_target': 240, 'universe': ['SPY', 'QQQ', 'IWM', 'DIA', 'MDY', 'EEM', 'EFA', 'FXI', 'EWZ', 'XLE', 'XLF', 'XLK', 'XLI', 'XLV', 'XLY', 'XLP', 'XLU', 'XLB', 'SMH', 'XBI', 'KRE', 'XRT', 'GDX', 'TLT', 'HYG'], 'trigger_threshold_grid': [0.14, 0.16, 0.18, 0.2], 'generated': True, 'title': 'Persistent-vol regimes vs anchored put-writers: long index-ETF puts 25-60 DTE when 60d realized vol is elevated', 'long_delta': 0.4, 'target_dte': 45, 'target_dte_low': 25, 'target_dte_high': 60, 'book': 'H3', 'cemetery_ack': []}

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
git show f7de4f0:optionsr_logs/research/prereg/PREREG-CAMP-9159cf1c124148be.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop pre-registration record (`_write_prereg`, `loop.py:330`) |
| loop wrote this file to **local disk** | 2026-07-21T01:29:14.611118+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | `b7a160a` (trial manifest n=22) and `f90f4f7` (generated manifest n=27), authored 2026-07-21T01:38:23Z / 01:38:29Z and landed on `origin/main` at 2026-07-27T02:47:24Z by the PR #297 rebase-replay — **~3h44m before this file entered git** |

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
