# GENERATIVE_HYPOTHESIS — the fund may ORIGINATE its own edges, inside every existing boundary

**Date:** 2026-06-12
**Status:** ACTIVE (mechanism + OFF-by-default switch; ratified by the three-Opus Board on the
PR-HYP-GEN-049 PR)
**Relates-to:** LOCK-030 (the autonomous research loop + binding gate), LOCK-035 (generated-family
multiplicity deflation), LOCK-036 (the git-durable, fail-closed generated counter).
**Scope:** `src/optionsr/agents/research/{generated_hypothesis.py,hypothesis.py,reports.py,board.py}`,
`scripts/research/run_loop_cycle.py`, `config/generated_hypothesis.yaml`. Devs-Runtime lane.
**Tagline (commit):** GENERATIVE_HYPOTHESIS — the discovery arm originates edges, off by default
**Authority:** Operator decision 2026-06-12 ("what about the fund discovering its own system") +
the PR-HYP-GEN-049 (HARDENED) handoff folding the 2026-06-13 design review.

This is a DECISION RECORD, not a LOCK: it changes no `lib/afml/gates.py` constant and no
four-metric ship-rule threshold (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, net Sharpe > 1.0). It
records the authority, the rate/cost limits, the off-by-default posture, and the human-LOCK boundary
that govern the autonomous discovery arm.

---

## Problem

Today `ClaudeHypothesisAgent.propose` only DRAWS from the curated `EDGE_BACKLOG` and sharpens the
mechanism. The fund cannot ORIGINATE a novel edge — the discovery space is bounded by what a human
already wrote down. The operator asked for the fund to "discover its own system": a generative arm
that proposes mechanism-first edge specs the curated backlog never contained.

A hypothesis factory is dangerous in exactly one way the original spec under-counted: it changes the
multiple-testing surface. The 2026-06-13 design review made this load-bearing — "never changes how
anything is judged" cannot survive contact with a machine that mines its own hypothesis space. That
correction shipped FIRST as LOCK-035 (the generated-family `n_study` deflation) and LOCK-036 (the
durable, fail-closed counter). This record governs the GENERATOR those two were built to make honest.

## Decision

### D1 — Generation is an explicit OPERATOR AUTHORITY, never a silent default

The discovery arm exists, but it is DORMANT until the operator arms it with the dedicated env switch
`HYPOTHESIS_GENERATIVE=1` (D3). The authority to turn the fund into a self-proposing system is the
operator's alone; the loop never self-arms generation, exactly as it never self-arms the loop itself
(the `ENABLED` flag) or the live broker path (reserved LOCK-029).

### D2 — Rate + cost limits bound the generator (config DATA, not code literals)

- At most ONE admitted generated edge per cycle (structurally guaranteed: one generative model call
  per cycle, plus at most one repair pass).
- At most THREE admitted generated edges per rolling 7 days; the rolling check runs BEFORE the model
  call, so a rate-limited cycle spends nothing.
- Every generative call (and the optional repair pass) routes through
  `messages_create_with_fallback`, so each is ledgered with a `cost_usd_estimate`.
- The single repair pass is SYNTACTIC-ONLY: it may feed back JSON / schema / column-existence /
  structure-allowlist / grid-shape / id-format errors. Substantive rejections (cemetery-or-retest
  column-level moratorium, an OPEN coverage gap, an unreachable or over-firing grid, a thin/echoed
  mechanism, an id collision) FAIL TERMINALLY for the cycle — feeding them back teaches evasion.

All limits live in `config/generated_hypothesis.yaml` (DATA the Board ratifies), never as code
literals (LOCK-027 §7).

### D3 — OFF by default; inert and byte-identical until armed

`HYPOTHESIS_GENERATIVE` defaults OFF and is a SEPARATE switch from the `FABLE5_HYPOTHESIS` model
flag. With it off, `ClaudeHypothesisAgent.propose` is byte-identical to the curated-only agent: the
cadence counter is never touched, no inventory is sampled, no generated-edge registry or backlog
section is written, and `EdgeSpec.generated` is never set (regression-pinned). When armed, generation
fires when the curated backlog yields no runnable candidate — retest-queued edges parked on data
legitimately count as "not runnable", so generation activating once curated runnable edges are
exhausted is INTENDED — or every `generate_every` cycles.

The only judging change a generated edge sees is the stricter effective `n_study`: its gate deflates
against the cumulative generated-family count (LOCK-035), read fail-closed (LOCK-036). `gates.py` and
`lib/afml/**` are untouched; an admitted edge sets `generated=True` and that flag — carried through
`hypothesis.params` to the campaign runner and the loop — activates the already-built deflation.

### D4 — Paper promotion is AUTONOMOUS; roster/book membership stays a HUMAN LOCK

A gate-passing generated edge self-promotes to `current_paper` exactly like a curated edge — paper
promotion is autonomous per LOCK-030 (the loop passes `initiated_by="research_loop"`, so
`current_live` stays unreachable). But ROSTER/BOOK membership for any gate-passing generated edge
remains a HUMAN LOCK: adding a generated edge to an H0/H1/H2/H3 book roster is a curation decision the
operator makes via a LOCK, never an autonomous action. Discovery and paper validation are autonomous;
roster curation is not.

## Invariants

- Zero trading authority is unchanged (Invariant 3 / LOCK-004): the model returns a STRUCTURED SPEC
  that is parsed and validated, never code and never executed text. Generated text reaches only
  `json.loads`, dataclass fields, markdown `write_text`, and the next prompt — never an
  `eval`/`exec`/`os.system` sink or a shell-meaningful `subprocess` argv element (FABLE5_FULL_AUDIT
  §7.5 / S7-V5, now asserted by `tests/agents/research/test_generated_hypothesis.py`). The `GEN-` id
  is regex-pinned so even the one model-authored value that reaches a list-form subprocess argv
  (`log_generated_trial.py --edge-id`) cannot carry a metacharacter.
- The deterministic gate remains the binding pass/fail; `lib/afml/gates.py` and the four-metric
  thresholds are untouched. The §7 no-hand-rolled-literals tripwire stays green.
- The cemetery / retest moratorium is enforced at the dataset+column+op DIRECTION level for `GEN-`
  ids (not just exact signal_id), so a fresh `GEN-` id with a buried/queued edge's trigger cannot
  evade it. Buried `GEN-` ids resolve through the durable generated-edge registry.
- Non-generated campaigns are byte-identical (curated params, prereg, edge report, auto-promo record,
  and gate `n_study` all unchanged; golden-pinned + 303 research tests green).

## Manifest re-pins (governance)

- This is NOT a `LOCK-*.md` file, so it is NOT subject to `lock_integrity.yml` (which pins
  `LOCK-*.md` against `lock_manifest.txt`). No LOCK hash or manifest re-pin is required; no existing
  LOCK file is modified.
- The generated-family trial manifest is written ONLY by `scripts/log_generated_trial.py`
  (LOCK-036), guarded by `generated_trial_manifest_guard.yml`. This record adds the GENERATOR that
  feeds that sole writer; it does not change the writer or the counter contract.

## Cross-references

- LOCK-030 — the autonomous research loop + binding gate; the authority for autonomous paper
  promotion and the `current_paper`-only ceiling.
- LOCK-035 — the generated-family multiplicity deflation (the honesty precondition this generator
  depends on).
- LOCK-036 — the git-durable, monotonic, fail-closed generated counter.
- LOCK-027 — gate methodology + the §7 no-hand-rolled-literals tripwire (untouched).
- `optionsr_logs/handoffs/PR-HYP-GEN-049-HARDENED_Lead_prompt.md` — the build spec this record
  governs; `optionsr_logs/HYP-GEN-049_DESIGN_REVIEW_2026-06-13.md` — the review it folds in.

## Conditions (revoke / amend if)

- If generated-edge volume ever risks the per-period promotion cap or the generated-family deflation
  proves too weak in practice, tighten `config/generated_hypothesis.yaml` (rate limits) or escalate
  the multiplicity rule (LOCK-035 Option B, the cross-edge BH-FDR) — both are config/methodology
  changes outside `gates.py`.
- If a generated edge is ever proposed for roster/book membership, that requires a HUMAN LOCK (D4);
  amend this record only to record such a LOCK, never to make roster curation autonomous.
- If the score-formula generation for `system:` datasets (out of scope in v1 — generated edges target
  EXISTING columns only) is ever wanted, it is a separate decision + PR.

## Rollback plan

Single-commit revert: set `HYPOTHESIS_GENERATIVE` unset (already the default) to disarm instantly
with no code change; or revert the PR to drop `generated_hypothesis.py`, the agent's generative
branch, the provenance lines, the production wiring, and `config/generated_hypothesis.yaml`. The
LOCK-035/036 deflation machinery is independent and stays — it is simply never activated without a
generator marking edges `generated=True`.
