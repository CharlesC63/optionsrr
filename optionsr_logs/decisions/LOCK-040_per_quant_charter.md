# LOCK-040 — Per-quant charter rule (and LLM authority boundary, folded)

**Date:** 2026-06-21
**Lock ID:** LOCK-040
**Status:** ACTIVE (operator self-ratification under Master Plan v2 §14.3; D10.1-D10.6 satisfied at fc73ecd)
**Folds:** LOCK-038 (LLM authority boundary, never ratified standalone). LOCK-038's content
becomes §D6 of this record.
**Supersedes:** the implicit guild-authored research model (formally retired by LOCK-042).
**Amends:** none. This is an additive rule on the research side.
**Scope:** `quants/**` (new directory), `optionsr_logs/decisions/LOCK-040.md`,
`scripts/lint_quant_charter.py` (new), `.claude/hooks/quant-charter-check.sh` (new),
`docs/master_plan/MASTER_PLAN_v2.md` §D-references only.
**No change to:** `lib/afml/gates.py` constants, `lib/afml/gates.py` ship-rule math,
the four-metric threshold (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, Sharpe > 1.0),
LOCK-011 global trial manifest, LOCK-035 generated-family deflation, LOCK-036 manifest
durability, any agent code, any broker code, or the L1–L6 ladder (the ladder does not
yet exist).
**Tagline (commit):** LOCK-040 — per-quant charter rule + LLM authority boundary folded
**Authority:** Master Plan v2 §6 (LOCK ledger queue), §10 (dispatch), §12 (Phase A entry),
§14 D09 + D10.

---

## D0 — Why this LOCK exists

Master Plan v2 settles the Quant Army as the runtime-research authority model and retires
guild-authored research (LOCK-042 will close the retirement). Before any quant can be
instantiated under LOCK-041, the rule that **every instantiated quant carries its own
charter** must be binding. Without LOCK-040, a quant's authority class (deterministic /
hybrid / LLM-advisory / operator) is implicit, the LLM authority boundary (LOCK-038) is
ungoverned, and the audit trail for "who decided what under whose authority" does not
exist. LOCK-040 is the smallest, most contained ratification on the queue; it has no
external dependency (no data, no broker, no Massive options) and unblocks LOCK-041 and
LOCK-042.

## D1 — Principle (one sentence)

Every instantiated quant exists if and only if it has a committed charter file under
`quants/<quant_id>/charter.md` declaring its authority class, write scope, and the
artifacts it may produce; charters are immutable after ratification and may be amended
only by a new LOCK.

## D2 — The four authority classes

A quant's `authority_class` is exactly one of:

| Class | What it may do | What it may never do |
|---|---|---|
| `deterministic` | Produce code, configs, and audit artifacts. Outputs are byte-reproducible given inputs. | Use any LLM call at decision time. May use LLMs only for drafting prose memos. |
| `hybrid` | Produce code + memos. LLM calls allowed at research time. Outputs must still be byte-reproducible (LLM output is a frozen artifact, not a runtime call). | Make any LLM call inside `src/optionsr/agents/broker/**` or any ladder rung. |
| `llm_advisory` | Produce memos and SOFT-tier signals only. May call LLMs at any time. | Touch any file under `src/optionsr/agents/broker/**`, `src/optionsr/contracts.py`, `models/registry.yaml`, `lib/afml/gates.py`, `optionsr_logs/decisions/**`, or any feature card the gate consumes. |
| `operator` | Operator-only role for Charles. May edit anything subject to the rest of the LOCK ledger. | Be assigned to any non-operator quant. There is exactly one `operator` charter. |

A quant whose charter declares a class not in this enumeration is rejected by the lint
check (D7) and is not instantiated.

## D3 — Charter file contract

Every `quants/<quant_id>/charter.md` MUST contain, in order:

1. `# Quant Charter — <quant_id>`
2. A YAML frontmatter block with these required keys:
   - `quant_id` (string, matches the directory name, snake_case)
   - `authority_class` (one of `deterministic | hybrid | llm_advisory | operator`)
   - `created_at` (ISO-8601 date)
   - `lock_id` (the LOCK that ratified the charter; for the first cohort: `LOCK-041`)
   - `write_scope` (list of glob patterns under repo root)
   - `read_scope` (list of glob patterns; `["**"]` is permitted)
   - `artifact_kinds` (list, subset of `{code, config, memo, audit, board_report, lock_draft}`)
3. A prose section `## Mandate` (≤ 200 words) stating what the quant is for.
4. A prose section `## Authority boundary` (≤ 150 words) restating the D2 row for this
   quant's class, in the quant's own words.
5. A prose section `## Termination` stating the condition under which the quant is
   retired and who may retire it.

Anything else (research log, methodology notes) lives under
`quants/<quant_id>/notes/**` and is NOT part of the charter contract.

## D4 — Write scope rules

The `write_scope` glob list is checked by the lint (D7) against every commit attributed
to a quant. The following invariants MUST hold for every charter:

- `deterministic` and `hybrid` quants MAY include `src/optionsr/sleeves/**`,
  `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`,
  `notebooks/research/**`, `optionsr_logs/audits/**`, `optionsr_logs/memos/**`, and
  their own `quants/<quant_id>/**`.
- `deterministic` and `hybrid` quants MUST NOT include any path under
  `src/optionsr/agents/broker/**`, `src/optionsr/contracts.py`, `lib/afml/gates.py`,
  `models/registry.yaml`, or `optionsr_logs/decisions/**`.
- `llm_advisory` quants MUST be restricted to `quants/<quant_id>/**`,
  `optionsr_logs/memos/**`, and a SOFT-tier signal directory to be specified by
  LOCK-041 (placeholder: `optionsr_logs/soft_signals/**`).
- The `operator` charter has `write_scope: ["**"]`.

Any charter whose `write_scope` violates these rules is rejected by the lint.

## D5 — Ratification gate (what makes a charter acceptable)

A charter is acceptable if and only if:

1. `scripts/lint_quant_charter.py quants/<quant_id>/charter.md` exits 0 (D7 implements
   this).
2. The charter is committed in a PR titled `quant(charter): instantiate <quant_id>`
   and the PR description cites the LOCK ratifying the cohort (initially LOCK-041).
3. The Board (per the existing guild-board mechanism) records a `BOARD-charter-<sha>.md`
   review under `optionsr_logs/board_reports/`.
4. After ratification, the charter file's content hash is recorded in
   `optionsr_logs/decisions/lock_manifest.txt` alongside the LOCK that ratified it.

A charter that fails any of (1)–(4) is treated as not instantiated.

## D6 — LLM authority boundary (folded from LOCK-038)

The following rules govern LLM use across the project. They previously lived in the
LOCK-038 draft and are absorbed here verbatim in intent:

### D6.1 Principle

LLMs are advisory tools. They have **zero authority** anywhere on the L1–L6 ladder and
zero authority over any artifact the gate consumes. LLMs may draft prose, suggest
features, and produce SOFT-tier signals. LLMs may never set a number that becomes an
`OrderSpec` field, a sizing multiplier, a risk limit, a gate threshold, or a feature
card the gate scores.

### D6.2 Authority table

| Surface | LLM may write here? | Notes |
|---|---|---|
| `src/optionsr/agents/broker/**` | NEVER | L1–L6 ladder code. |
| `src/optionsr/contracts.py` | NEVER | Cross-group contracts. |
| `lib/afml/gates.py` | NEVER | Gate constants and math. |
| `models/registry.yaml` | NEVER | Cross-group registry. |
| `optionsr_logs/decisions/**` | NEVER as authority; YES as draft assistant whose output a human commits | LOCK records are operator decisions. |
| `feature_registry/**` (cards the gate consumes) | NEVER as authority; YES as draft of features that a `deterministic`/`hybrid` quant must independently verify and own | The owning quant signs off, not the LLM. |
| `optionsr_logs/memos/**`, `optionsr_logs/audits/**`, `quants/<id>/notes/**` | YES | Prose surfaces. |
| `optionsr_logs/soft_signals/**` (placeholder) | YES, only via `llm_advisory` quants | Operator alerts only; never an order. |

### D6.3 Hybrid namespace rule

A `hybrid` quant's LLM-produced artifacts (transcripts, prompts, drafts) live under
`quants/<quant_id>/notes/llm/**` and are read-only at runtime. Any code derived from an
LLM draft must pass through the same gate + Board review as deterministic code; the LLM
origin is documented but confers no authority.

### D6.4 Enforcement

`scripts/lint_quant_charter.py` enforces (a) the authority table by static path check
against `write_scope`, (b) the hybrid namespace rule by directory check. The hook
`.claude/hooks/quant-charter-check.sh` runs the lint on every commit that touches
`quants/**`.

## D7 — Implementation (what gets written for ratification)

1. `scripts/lint_quant_charter.py` (≤ 200 lines):
   - Parses the YAML frontmatter, validates required keys (D3).
   - Validates `authority_class` ∈ D2 enumeration.
   - Validates `write_scope` against D4 invariants.
   - Validates section presence (D3 sections 1–5).
   - Exits non-zero with a precise error on any violation.
2. `.claude/hooks/quant-charter-check.sh` (≤ 30 lines):
   - On any commit touching `quants/**`, runs the lint on every changed charter.
   - Fails the commit on non-zero exit.
3. `quants/.gitkeep` to create the directory.
4. This LOCK record itself.
5. An append to `optionsr_logs/decisions/lock_manifest.txt`.

No agent code, no broker code, no gate code, no feature code is touched by LOCK-040.

## D8 — What this LOCK does NOT do

- Does **not** instantiate any quant. LOCK-041 does that.
- Does **not** retire guild-authored research. LOCK-042 does that.
- Does **not** modify the gate, the four-metric ship rule, or any AFML pipeline component.
- Does **not** authorize any broker or trading code.
- Does **not** address SOFT-tier signal routing in detail; LOCK-041 names the destination
  for `llm_advisory` outputs.
- Does **not** allow LLM authority over the ladder, the gate, contracts, or the registry
  — those are NEVER in D6.2 and have no LOCK that can reverse them short of a v3 master
  plan.
- Does **not** delete LOCK-038. LOCK-038 remains as a reserved id with this record
  cross-referenced; the manifest line for LOCK-038 reads "folded into LOCK-040."

## D9 — Test plan

1. `python3 scripts/lint_quant_charter.py tests/fixtures/quant_charter/valid_deterministic.md` → exit 0.
2. `... valid_hybrid.md` → exit 0.
3. `... valid_llm_advisory.md` → exit 0.
4. `... invalid_class.md` → exit non-zero, message names the bad class.
5. `... missing_section.md` → exit non-zero, message names the missing section.
6. `... bad_write_scope_broker.md` (write_scope includes
   `src/optionsr/agents/broker/**` for a hybrid quant) → exit non-zero.
7. `... bad_hybrid_llm_dir.md` (hybrid quant's LLM artifacts not under
   `quants/<id>/notes/llm/**`) → exit non-zero.
8. Hook test: commit a malformed charter, observe pre-commit failure.

Fixtures live under `tests/fixtures/quant_charter/**`. Tests live under
`tests/quants/test_lint_quant_charter.py`.

## D10 — Acceptance criteria for ratification

The Board ratifies LOCK-040 when:

1. `scripts/lint_quant_charter.py` exists and all eight D9 tests pass.
2. `.claude/hooks/quant-charter-check.sh` is installed and demonstrated to block a
   malformed charter commit in a clean local clone.
3. The LOCK-040 PR carries no `Co-Authored-By: Claude` or "🤖 Generated with Claude Code"
   trailers.
4. `optionsr_logs/decisions/lock_manifest.txt` is appended with the LOCK-040 line.
5. The LOCK-038 line in the manifest is updated in the same PR to read
   "folded into LOCK-040."
6. `docs/master_plan/MASTER_PLAN_v2.md` is unchanged by this PR (the plan already
   anticipates LOCK-040 in §6/§10/§14).

## D11 — Known debt this LOCK creates

- **K40.1**: SOFT-tier signal destination is a placeholder
  (`optionsr_logs/soft_signals/**`); LOCK-041 must name it concretely.
- **K40.2**: The lint validates `write_scope` against D4 invariants, but does not yet
  enforce that a quant's actual commits stay within `write_scope` — that requires a
  server-side check that LOCK-041 will design.
- **K40.3**: The `operator` charter is the only charter that can read or modify
  `lib/afml/gates.py` and `optionsr_logs/decisions/**`; this concentrates authority
  in the operator role by design. If the project ever needs delegated decision
  authority, a future LOCK must amend D2 explicitly.
- **K40.4**: The Board review process for charters (D5.3) reuses the existing
  `BOARD-*` mechanism; LOCK-041 may need to specialize it for charters.
