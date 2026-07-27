# Edge memo — GEN-defvol-regime-pdv-01

**Written:** 2026-07-22T00:06:52.406840+00:00
**Correlation id:** CAMP-d7a5c35798c84b0f
**Hypothesis:** H-31258d17  ·  **Sleeve:** GEN-defvol-regime-pdv-01
**Outcome:** BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.

## Executive summary
The edge proposes: (1) Economic mechanism: volatility clusters at the monthly horizon — when the trailing-month realized vol (hv_20d) of a LOW-BETA defensive mega cap (staples/healthcare/utilities/megacap financials, names whose normal hv_20d runs ~10-15% ann… The deterministic gate did not run (the campaign was blocked before it). Recommendation: Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

## 1. Hypothesis & mechanism

(1) Economic mechanism: volatility clusters at the monthly horizon — when the trailing-month realized vol (hv_20d) of a LOW-BETA defensive mega cap (staples/healthcare/utilities/megacap financials, names whose normal hv_20d runs ~10-15% annualized) rises into the 15-20%+ band, it marks a broad institutional de-risking regime, because defensive names only realize that vol when vol-target, risk-parity and drawdown-constrained portfolios are actively de-levering across the book. That de-levering is mechanically slow (committee governance, scheduled rebalance windows, margin schedules), so the state predicts both continued elevated realized vol and negative drift over the following 2-8 weeks. The option market's marginal seller in this state is the IV-rank-anchored income seller who reads post-rise IV as 'rich' against the name's unconditional 1-year distribution and sells puts into the regime; conditional on the regime, the volatility risk premium compresses or inverts (stress-state realized >= implied), so the put side is under-, not over-priced for the state. A 25-45 DTE 40-delta/20-delta put debit vertical monetizes the negative conditional drift with largely offsetting vega across the two legs (mitigating the 'buying expensive vol' objection) at defined risk. The universe is deliberately restricted to defensive/low-beta mega caps so the hv_20d 0.15-0.20 grid is a genuine regime extreme for every member (for high-beta names those levels are unconditionally normal and the trigger would be dishonest — that restriction is declared here in prereg, not discovered post hoc). (2) Who loses and why they transact anyway: IV-rank/percentile-mandated premium sellers (income overlays, covered-strangle and CSP programs whose rulebooks fire when rank is high) anchor on the unconditional vol distribution rather than the regime-conditional one; dip-buyers anchored to pre-stress prices in 'safe' blue chips supply the delta. Both transact by mandate/heuristic, not state-conditional valuation. (3) Persistence: IV-rank selling heuristics are commercialized, retail- and overlay-institutionalized, and sticky; deleveraging cascades take weeks by construction; taking the other side requires being short 'safe' blue chips into elevated vol — career- and mandate-expensive, so the state-conditional discount is not arbitraged away. (4) Falsifiable prediction: conditional on hv_20d >= threshold (grid {0.15, 0.17, 0.19, 0.20}, all within the observed column range, upper tail vs reference p50 ~0.117), 25-45 DTE 40/20-delta put debit verticals entered at crossed spread earn positive post-cost expectancy clearing LOCK-027 including the disjoint-OOS delta-1 leg (conditional forward drift negative beyond drift-null); if defensive-name vol spikes resolve as V-shaped recoveries with flat-to-positive drift, the verticals bleed their debit and the memo FAILs. Honest notes and declared biases: per-symbol hv_20d distributions NOT COMPUTED (field-level lake pulls returned only trade_date/ticker on the probe; grid rests on inventory reference stats and the declared defensive-universe restriction; if realized event counts run narrower than estimated, UNDERPOWERED parking is accepted). Events cluster in stress tapes — clustering deflates effective n; drift-null binomial + honest sqrt(events/yr) annualization apply. Long-only defined-risk debit structure: no early-assignment bias. Standing P1.4 universe-freeze liquidity-momentum bias acknowledged — it is conservative (anti-flattering) for a short-drift hypothesis. Per-strike liquidity gate applies at both traded legs; engine skips are honest sample loss and will be reported.

## 2. Literature & prior

Prior: not requested.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | hvs.hv_20d >= grid[0.15, 0.17, 0.19, 0.2] |
| confirmation | cemetery_search and retest_queue_check consulted (twice each) this cycle; all surfaced collisions named in cemetery_ack with material differences. Prereg committed before any engine run; W=21 (default) liquid_priced screening; costs per config/costs.yaml, crossed-spread entry fills; per-strike liquidity gate at both traded legs; declared regime/universe restriction (defensive low-beta mega caps) committed in prereg, not post hoc; sections whose inputs were not computed are marked NOT COMPUTED. |
| structure | put_debit_vertical |
| stops/targets | Defined risk: max loss = net debit paid at entry (crossed spread: long leg at ask, short leg at bid; missing quotes or non-positive width = engine skip, honest sample loss). No intraperiod stop; settle at expiry against RAW underlying close per engine (2-8 week hold within 25-45 DTE). Debounce: one event per name per regime episode (first threshold crossing; re-arm only after hv_20d < 0.12). |
| sample_target | 200 instances |

## 4. Deterministic gate

The gate did not run (campaign blocked before evaluation).

## 5. Empirical analysis

Empirical analysis not computed (no campaign series).

## 6. Sharpe bootstrap CI

Not computed (no campaign series).

## 7. Nearest cemetery analog

No comparable cemetery entry within similarity threshold.

## 8. Board critique

Board: not requested.

## 9. Calibration & next step

The historical gate above is **necessary, not sufficient**. The forward 200+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

**Next step:** Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

---
*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written addition to this file — this
section, and the banner at the top where one is present — is labelled as such where it
appears; nothing the loop wrote was edited or deleted. Recover the loop's original
output with:

```
git show f7de4f0:optionsr_logs/research/memos/CAMP-d7a5c35798c84b0f_blocked.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-22T00:06:52.406840+00:00 |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | not applicable — the deterministic gate never ran for this campaign (BLOCKED-ON-DATA), so it produced no trial-manifest or cemetery entry. The campaign nonetheless ran, and blocked, before this file entered git. |

**Why this matters.** `optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names
"prereg-first commits" in the charter's **Append-only evidence** invariant — bullet 7
under the heading at `:172`. Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`.
The invariant names *preregs*, so it does not bind this file directly — this file is not
a prereg. What it establishes is that the loop's evidence was meant to reach git as it
was produced. This file did not: it sat untracked on the machine that wrote it and first
reached git on 2026-07-27. Recording that here is the honest disclosure of a gap — it is
**not** a retroactive claim that any control held.

**On the file's own last line of loop output, "Generated by
reports.write_edge_report".** That string is hard-coded at
`src/optionsr/agents/research/memo/composer.py:146` and misnames the producer.
`reports.write_edge_report` writes a *different* artifact, into its own
`reports_dir` under a name derived from the **edge id and the date** (`edge_report_path`,
`src/optionsr/agents/research/reports.py:66-71`) — not into `research/memos/`, and not
this file. The artifact-class row above states the actual writer.

**What was NOT changed.** Every value the loop reported in this memo — including any
gate verdict, AUC, path-IC, DSR, Sharpe, bootstrap CI, event count or per-ticker table it
contains — is exactly as the loop emitted it. Nothing in this remediation revises, softens or re-adjudicates a single result;
the banner (where present) governs how the numbers may be *used*, not what they are.
