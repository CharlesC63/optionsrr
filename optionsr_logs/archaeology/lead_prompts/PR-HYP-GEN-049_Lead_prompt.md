# PR-HYP-GEN-049 — Generative hypothesis mode: the fund proposes its own edges

**Branch:** `pr/hyp-gen-049` off `main` (must include #156 and PR-DATA-TRUST-048 — the
retest/coverage machinery must exist before a generative brain starts proposing). Open as
PR vs `main`. Do not self-merge. **Devs-Runtime scope** (Hypothesis agent) — this is the
`FABLE5_HYPOTHESIS` flag's real payload.
**Why (operator decision 2026-06-12):** "what about the fund discovering its own system."
Today `ClaudeHypothesisAgent.propose` only DRAWS from the static `EDGE_BACKLOG.md` and
sharpens mechanisms. Generative mode lets the brain ORIGINATE novel, mechanism-first edge
specs — the discovery arm of the fund — inside every existing safety boundary.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- **Zero trading authority unchanged** (manual Invariant 3 / LOCK-004): generated output
  is a STRUCTURED SPEC, parsed and validated — never code, never executed text. Reject on
  any parse/validation failure (no retry-into-compliance loops beyond one repair pass).
- The deterministic gate remains binding; generative mode changes WHAT gets proposed,
  never how anything is judged. No gates.py / contracts / registry changes.
- Ships behind `FABLE5_HYPOTHESIS`-adjacent env `HYPOTHESIS_GENERATIVE=1` (default OFF —
  a separate switch from the model flag; the operator arms it explicitly). With it off,
  behavior is byte-identical to today (regression-pinned).
- Cost discipline: generative calls go through `messages_create_with_fallback` (ledger +
  cost_usd_estimate as established); at most ONE generative call per cycle.

## Scope

### 1. The generative seam in `ClaudeHypothesisAgent`
When the backlog yields no runnable candidate (today's skip branch) — or every N cycles
(`HYPOTHESIS_GENERATE_EVERY`, default 5) — invoke generative mode: prompt the configured
model with (a) the EDGE-DESIGN charter rules, (b) the runnable dataset/column inventory
(lake datasets + registered `system:` scores + their columns — provided as a literal
context table, machine-generated), (c) the structure engine allowlist + configurable
params, (d) the cemetery + retest-queue ids WITH retirement reasons (so it learns from
failures), and (e) the trial-manifest count. Required output: STRICT JSON matching a new
`GeneratedEdgeProposal` schema — edge_id (namespaced `GEN-`), title, family, mechanism
(the four-part charter statement), dataset, trigger_column, trigger_threshold_grid,
structure (+deltas/DTE), universe, sample_target, expected_events_per_year band.

### 2. Validation + admission (deterministic, no LLM)
`validate_generated_proposal`: schema-strict; dataset+column must EXIST (probe the
inventory, never trust the model); structure in the engine allowlist; grid sane
(ascending, within the column's plausible range); universe ⊆ chain universe; edge_id not
in cemetery/retest/backlog (also reject trivial near-duplicates: same dataset+column+op
within grid overlap of an existing edge); mechanism non-empty and not a template echo.
PASS → append to `EDGE_BACKLOG.md` via a controlled writer (ledger event
`research.edge_generated`, prereg-style commit through the evidence-branch push) and
proceed through the NORMAL loop (prereg → campaign → gate → disposition). REJECT → ledger
`research.edge_generation_rejected` with reasons; cycle continues on the skip path.
Rate limit: ≤1 admitted generated edge per cycle, ≤3 per rolling 7 days (echoing the
LOCK-008 discovery-rate discipline; constants in config, not code literals).

### 3. Trial honesty + governance
Every adjudicated generated edge increments the manifest exactly like backlog edges (it
already would — assert it). The auto-promotion record and edge report must carry the
`generated: true` provenance flag so the Board sees origin. Add a short decision record
`optionsr_logs/decisions/GENERATIVE_HYPOTHESIS_2026-06-12.md` recording the operator
authority, the rate limits, the off-by-default switch, and that roster (book) membership
for any gate-passing generated edge remains a HUMAN LOCK decision — paper promotion is
autonomous per LOCK-030, roster curation is not.

### 4. Tests (hermetic — stub model client)
Valid proposal → backlog append + ledger + normal loop flow; every validation rejection
class (unknown column, banned structure, cemetery duplicate, malformed JSON, mechanism
echo); rate limiter; switch-off byte-identical regression; one-repair-pass bound; the
no-execution assert (generated text never reaches eval/exec/subprocess — extend the
existing S7-V5 test pattern).

### 5. Supervised smoke (operator-run, verbatim in PR body)
One generative cycle against the real lake with the stub REPLACED by the live model
(operator runs it; needs the API key): show the generated proposal JSON, the validation
outcome, and — if admitted — the full campaign + gate result, whatever it is.

## Acceptance criteria
All CI green; regression pin with the switch off; the decision record present; smoke
artifacts verbatim; PR body states the autonomy claim precisely: with this merged +
armed, the loop can originate → prereg → test → adjudicate → route edges with zero
operator action, within the cemetery/retest/cost/rate boundaries.

**Out of scope:** mining GP (separate, paused), roster/book changes, score-formula
generation for `system:` datasets (generated edges target EXISTING columns only in v1),
meta-labeler, dashboard.

**End of PR-HYP-GEN-049 handoff.**
