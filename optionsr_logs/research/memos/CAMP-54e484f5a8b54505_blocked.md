# Edge memo — GEN-h3-elevated-iv-downdrift-pdv

**Written:** 2026-07-10T16:40:45.029218+00:00
**Correlation id:** CAMP-54e484f5a8b54505
**Hypothesis:** H-42dc821f  ·  **Sleeve:** GEN-h3-elevated-iv-downdrift-pdv
**Outcome:** BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.

## Executive summary
The edge proposes: (1) Economic mechanism: a name whose 30-day ATM implied vol sits in the upper tail of the panel distribution (cores atm_iv_30d, observed inventory stats p50=0.126, p95=0.198) is a name the option market itself flags as undergoing a distress… The deterministic gate did not run (the campaign was blocked before it). Recommendation: Eligible again once the trigger data (or the structure's simulator) lands; no fabricated test was run.

## 1. Hypothesis & mechanism

(1) Economic mechanism: a name whose 30-day ATM implied vol sits in the upper tail of the panel distribution (cores atm_iv_30d, observed inventory stats p50=0.126, p95=0.198) is a name the option market itself flags as undergoing a distress or information event (guidance cut, leverage stress, litigation/regulatory overhang) and/or subject to lottery demand. Two documented forces align at the 25-45 day horizon: (a) post-event underreaction — institutions unwind losing positions slowly to control impact and analyst revisions lag, so the initial bad news keeps propagating into price for weeks; (b) the idiosyncratic-vol/lottery-demand effect — high-IV names are systematically overpriced by lottery-seeking buyers and subsequently underperform at the monthly horizon. We express long the downside drift with a 25-45 DTE put debit vertical (long ~0.45-delta / short ~0.25-delta): the short skew-rich lower-strike put finances part of the debit and caps vega, so we are NOT net buyers of the very premium richness that the trigger selects — the position monetizes direction, not vol level. (2) Who loses and why they transact anyway: lottery-demand buyers of the stock and of upside optionality who overpay for volatile names (preference for skewness, not information); dip-buyers anchored to pre-event prices supplying liquidity into institutional unwinds; and put overwriters selling downside premium into these names for income mandates — all transact for reasons orthogonal to the event's information content. (3) Persistence: shorting distressed high-IV names in delta-1 requires scarce borrow and carries squeeze risk, so the drift is structurally under-arbitraged; lottery preference and anchoring are stable behavioral regularities; institutional unwind pacing is deliberate by design; and the defined-risk spread expression is less crowded than short-stock or naked-put expressions. (4) Falsifiable prediction: conditional on cores atm_iv_30d >= threshold (grid below) for a universe name on day t (liquid_priced predicate, W=21 default), a put debit vertical opened t+1 at crossed spread (35 DTE target, 25-45 window, per-strike liquidity gate at both legs, engine skips = honest sample loss) has positive post-cost expectancy and passes LOCK-027; if conditional 25-45 day forward returns are flat/positive or the structure fails the gate including the disjoint-OOS delta-1 leg, the hypothesis FAILS. Distinction from EDGE-01 (moratorium): EDGE-01 SOLD IV-forecast reversion premium (short-vol carry); this memo takes no net short-vol carry — it is a directional, defined-risk, capped-vega debit structure whose P&L comes from underlying drift, not vol reversion. Distinction from EDGE-13 (parked): that is pre-breakout LOW-vol compression; this triggers on the opposite tail (elevated IV, post-event). Bias note: the short American lower-strike put can be assigned early if the underlying collapses through it; engine settles at expiry only — bounded, documented bias on a max-loss-capped position. Discovery 2022-01-03..2024-12-31; disjoint OOS 2025-01-02..2026-07-01. Events-per-year band is a prereg estimate from the inventory tail frequencies (p75→deep-tail thresholds across a 25-name roster), not computed engine counts; not computed: per-cell engine event counts.

## 2. Literature & prior

Prior: not requested.

## 3. Edge spec

| field | value |
| --- | --- |
| trigger | cores.atm_iv_30d >= grid[0.15, 0.18, 0.22, 0.3] |
| confirmation | Mandatory disjoint OOS: discovery 2022-01-03..2024-12-31, confirmation 2025-01-02..2026-07-01; both LOCK-027 legs including disjoint-OOS delta-1 leg via lib/afml/gates.py. |
| structure | put_debit_vertical |
| stops/targets | None intraday; defined-risk structure, max loss = debit paid; hold to expiry, settle on RAW underlying close. |
| sample_target | 240 instances |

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

The historical gate above is **necessary, not sufficient**. The forward 240+-instance calibration is the **paper-trading phase** that begins only after advancement to `current_paper`; estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) before any human-gated live consideration. Live capital is never reachable from this research loop.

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
git show f7de4f0:optionsr_logs/research/memos/CAMP-54e484f5a8b54505_blocked.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop quant memo — written by the `_memo` closure in `scripts/research/run_loop_cycle.py` (`memos_dir` at `:996`, `compose_memo(...)` at `:1039`, `path.write_text(...)` at `:1053`) |
| loop wrote this file to **local disk** | 2026-07-10T16:40:45.029218+00:00 |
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
