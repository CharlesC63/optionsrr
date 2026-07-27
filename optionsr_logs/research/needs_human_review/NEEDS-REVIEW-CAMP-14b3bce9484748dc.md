# NEEDS HUMAN REVIEW CAMP-14b3bce9484748dc

Sleeve EDGE-01-ivfcst-revert-short cleared the deterministic gate (ADVANCE) but the Board did not unanimously PASS.
Dissent: auditor:CONCERNS, tester:FAIL, risk:CONCERNS

---

## POST-HOC COMMIT PROVENANCE — added 2026-07-27; NOT part of the original artifact

**This section is not pre-registration and must never be read as any.** It was written
by hand on 2026-07-27, after the campaign had already run, and appended to a file the
research loop had already produced. Every hand-written addition to this file — this
section, and the banner at the top where one is present — is labelled as such where it
appears; nothing the loop wrote was edited or deleted. Recover the loop's original
output with:

```
git show f7de4f0:optionsr_logs/research/needs_human_review/NEEDS-REVIEW-CAMP-14b3bce9484748dc.md
```

| fact | value |
| --- | --- |
| artifact class | research-loop Board-dissent routing record (`_route_needs_human_review`, `loop.py:415`) |
| loop wrote this file to **local disk** | 2026-06-09 (campaign ran 2026-06-09 03:10 EDT; the loop emitted no timestamp field into this record) |
| file **first entered git** | 2026-07-27 — commit `f7de4f0` on `gov/research-evidence-remediated`; the identical bytes were first pushed 2026-07-27T06:31:08Z as `4561522` on `gov/commit-research-evidence` (PR #302) |
| had the campaign already run when this file entered git? | **YES** |
| were the campaign's results already on `origin/main`? | no manifest entry (this campaign predates the generated-family manifest); its ADVANCE verdict was subsequently diagnosed as a `_series` self-join `n_events` leak and the gate was repaired by `optionsr_logs/decisions/LOCK-031_gate_fix_uniqueness.md:9-10,71,89` |

**Why this matters.** `optionsr_logs/decisions/LOCK-034_charter_v2.md:186` names
"prereg-first commits" in the charter's **Append-only evidence** invariant — bullet 7
under the heading at `:172`. Check it with
`grep -Hn "prereg-first commits" optionsr_logs/decisions/LOCK-034_charter_v2.md`.
The invariant names *preregs*, so it does not bind this file directly — this file is not
a prereg. What it establishes is that the loop's evidence was meant to reach git as it
was produced. This file did not: it sat untracked on the machine that wrote it and first
reached git on 2026-07-27. Recording that here is the honest disclosure of a gap — it is
**not** a retroactive claim that any control held.

**What was NOT changed.** The four original lines above are exactly as the loop
emitted them. This section adds provenance only; it revises nothing.
