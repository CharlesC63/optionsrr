# LOCK-032 — Claude model routing for the research-loop LLM roles (Fable 5 behind flags)

**Date:** 2026-06-09
**Lock ID:** LOCK-032
**Status:** ACTIVE
**Scope:** the `claude_models` block of `models/registry.yaml` (written ONLY via
`scripts/promote.py --set-claude-models`), its source config `config/claude_models.yaml`,
model resolution / safeguard fallback / cost estimation in
`src/optionsr/agents/research/auth.py`, and the call-site wiring in
`src/optionsr/agents/research/{hypothesis,board}.py`. No sleeve, signal, indicator,
gate, broker, or infra change.
**Tagline (commit):** LOCK-032 model routing — Fable 5 behind flags, Opus 4.8 fallback
**Authority:** operator handoff `optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md`
(2026-06-09), following Anthropic's release of Claude Fable 5 (Mythos-class) the same day.
**Filename note:** bare `LOCK-032.md` (consistent with LOCK-028/-030) so the
`contract-compat.yml` LOCK-pairing `sed` resolves `032` if a future change touches
`contracts.py`.

---

## Decision

### D1 — Per-role model routing behind feature flags; no silent swap

Three LLM roles are declared in the registry's `claude_models` block, each with
`primary: claude-fable-5` and `fallback: claude-opus-4-8`:

| Role | Feature flag | Default | Effect when OFF |
|---|---|---|---|
| `hypothesis_agent` | `FABLE5_HYPOTHESIS` | **false** | role calls the fallback (today's behaviour) |
| `board_reviewer` | `FABLE5_BOARD` | **false** | role calls the fallback (today's behaviour) |
| `audit_agent` | `FABLE5_AUDIT` | **true** | audit role only; never on the loop path |

`auth.resolve_model(role)` returns `(primary, fallback)`; `auth.active_model(role)`
applies the flag (env var override > registry default). Flags for the loop roles ship
OFF — the loop's behaviour is unchanged until the operator flips a flag. An explicit
`model=` constructor argument on `ClaudeHypothesisAgent` / `ClaudeBoardReviewer` pins
both (operator override), and a missing registry block falls back to the legacy
constants — hermetic fixtures unaffected.

### D2 — Registry schema extension ratified (LOCK-002 writer rule unchanged)

`claude_models` is a NEW category of content on the Group A→B interface file
`models/registry.yaml`: model-routing config plus a `pricing` map (USD per Mtok), in
addition to the per-sleeve lifecycle records LOCK-002 originally described. This record
ratifies that extension. The LOCK-002 writer rule is untouched: `scripts/promote.py`
remains the sole writer (`--set-claude-models` mode, shape-validated, atomic write,
`X-Promoted-By: promote.py` trailer enforced by `registry_guard.yml`). Hand-editing the
registry remains prohibited; `config/claude_models.yaml` is the editable source.

### D3 — Safeguard-classifier fallback contract (one retry, never the prompt)

Fable 5 carries live safeguard classifiers (cybersecurity / bio-chem / distillation).
On a safeguard-class 4xx from the primary model,
`auth.messages_create_with_fallback` MUST: (1) log `research.fable5_safeguard_hit` to
the activity ledger carrying the role and a sha256 of the prompt payload — NEVER the
prompt text; (2) retry EXACTLY ONCE against the configured fallback model; (3) surface
any further error. No unbounded retry; non-safeguard errors are never swallowed.

### D4 — Per-call cost ledger

Every LLM call through `messages_create_with_fallback` logs `research.llm_call` with
`cost_usd_estimate` computed by `auth.estimate_cost_usd` from the registry-declared
rates (`claude-fable-5`: $10 in / $50 out per Mtok; `claude-opus-4-8`: $5 / $25), with
prompt-cache reads billed at 10% of the input rate (`CACHED_INPUT_DISCOUNT = 0.9`).
Usage field names avoid the substring `token` (the ledger redactor blanks such keys).

### D5 — 30-day retention acknowledged (data governance)

Anthropic enforces mandatory 30-day data retention on all Fable/Mythos traffic, even
for previously zero-retention accounts. Research prompts can embed strategy
specifications. The operator accepts this exposure for the research loop; any future
role that would send position-level or account-level data requires a new decision
record first.

## Why

Fable 5 is the first Mythos-class model — built for days-long asynchronous agentic
work, the profile of the campaign loop's Hypothesis role and the three-reviewer Board.
It is also 2× Opus 4.8 per token with new safeguard/fallback semantics, so the swap is
gated: config and fallback machinery land now (flags off), the operator flips flags
only after reading `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md`.

## Evidence

- Registry write: commit `85befc6` (`X-Promoted-By: promote.py`, `X-Promote-Mode:
  claude-models`), +32 lines, `models/registry.yaml` only.
- Unit pins: `tests/agents/research/test_auth_resolve_model.py` (role resolution, flag
  defaults/overrides, cost arithmetic incl. cache discount, fail-loud on unknown
  role/missing block/unpriced model) and
  `tests/agents/research/test_fable5_safeguard_fallback.py` (one-retry fallback,
  redacted prompt hash, non-zero `cost_usd_estimate`, 5xx never swallowed).
- Audit: `optionsr_logs/audits/FABLE5_FULL_AUDIT_2026-06-09.md` §9 (readiness) and
  §8 finding S8-V9 (the schema-extension gap this record closes).

## Cross-references

- LOCK-002 — registry sole-writer rule (unchanged; D2 extends declared content only).
- LOCK-030 D6 — agent auth and the deliberate exclusion of the `anthropic` SDK from
  the resolved dependency set (unchanged; the SDK lives in the scheduler/execution
  environment).
- `optionsr_logs/handoffs/PR-FABLE5-FULLAUDIT-037_Lead_prompt.md` — the build spec.

## Manifest re-pins (governance)

- This record, `LOCK-032.md`, is appended to `optionsr_logs/decisions/lock_manifest.txt`
  (sha256, two-space, sha256sum-style) per `lock_integrity.yml`.
- `config/claude_models.yaml`, `auth.py`, and the call sites are not hash-pinned;
  editing them requires no manifest re-pin.

## Conditions (revoke / amend if)

- `FABLE5_HYPOTHESIS` / `FABLE5_BOARD` are flipped ON only by the operator, after the
  audit read — never by the loop, never by default.
- Model ids or pricing change only via `scripts/promote.py --set-claude-models` plus an
  amendment to this record.
- If the one-retry fallback contract, the prompt-redaction rule, or the flags-off
  default is weakened, this LOCK is void and must be superseded.

## Signatures (Group C Governance Board)

Machinery/config record — no sleeve moves tier, and the four-metric advancement gate is
untouched. Per the §6.3 convention for machinery PRs, Board review is optional and
operator merge governs. The load-bearing behaviour (flags-off default, one-retry
fallback, redacted ledger, sole-writer registry path) is enforced by hermetic CI tests.
