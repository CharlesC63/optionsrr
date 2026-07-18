# LOCK-035 AMENDMENT (R4) — DRAFT (staging; NOT ratified)

**Status:** DRAFT for operator ratification. This file lives under
`optionsr_logs/decisions/_staging/` and is NOT a ratified decision. `decisions/`
proper is operator-only; do not move this file there without operator sign-off.

**Scope:** R4 — LLM look-ahead controls. Three inference-time controls layered
onto the generative discovery arm (PR-HYP-GEN-049), all CONFIG-GATED and
REPORT-ONLY by default. `lib/afml/gates.py` and the four-metric ship-rule verdict
are untouched (LOCK-027 §7 preserved).

## What R4 adds

1. **FinCAD [Li-26] suppression prompt-contract.**
   `src/optionsr/agents/research/fincad_contract.py` exposes
   `FINCAD_SUPPRESSION_SYSTEM` (names "parametric look-ahead bias" verbatim;
   orders reasoning from ECONOMIC MECHANISM not recall of specific historical
   dates/outcomes; requires a pre-2007 mechanism citation) and
   `fincad_system(enabled)`. When enabled it is threaded as a `system=` kwarg into
   `_sharpen_mechanism` and `_call_model`. When disabled it returns `None` and NO
   `system` key is added — the model call and its redacted `_prompt_hash` are
   byte-identical to pre-R4.

2. **Generator diversification (ensemble-dedup + defined-but-inactive
   non-Anthropic slot).** `generator_diversification.py` resolves the ordered
   generator slots. The two Anthropic slots (Fable-5 + Opus) are the ACTIVE
   diversification; when `ensemble_diversify` is on, both are called and their
   proposals are deduped across models via the EXISTING `canonical_column_key`
   collision machinery (cross-model twins fold to one, first-admitted wins). A
   third, NON-Anthropic slot is DEFINED-BUT-INACTIVE: it is filtered out of the
   active set unless the operator BOTH sets `active: true` AND provisions its
   `key_env`. As shipped it constructs no client and names no vendor host — no new
   external endpoint is reachable from the loop (R8-safe).

3. **Pre-2007 mechanism-citation prereg field.** Optional `mechanism_citation` on
   `GeneratedEdgeProposal` (params-only carry into the prereg; NOT on `EdgeSpec`).
   `citation_rejection` flags a missing/no-year/post-2007 citation but rejects it
   ONLY when `require_pre2007_citation` is on.

## LOCK-035 accounting invariant (unchanged)

The three controls are CONDITIONERS/CONTROLS on the generation PROCESS. They do
NOT consume a standalone alpha trial and do NOT increment the trial/family
ledgers: a generated edge still consumes exactly ONE alpha trial as today, and
the generated-family multiplicity deflation is unchanged. Ensemble-dedup admits
at most one edge/cycle (`max_admits_per_cycle = 1`), so calling two models never
inflates the trial count.

## Config flags (all NON-BINDING, default OFF)

`config/generator_diversification.yaml`, each with an env override (env wins):

| Flag | Env override | Default | On effect |
|------|--------------|---------|-----------|
| `fincad_contract_enabled` | `R4_FINCAD_CONTRACT` | false | adds the FinCAD `system` contract + requests a citation in the prompt |
| `ensemble_diversify` | `R4_ENSEMBLE_DIVERSIFY` | false | calls both Anthropic slots + dedups across models |
| `require_pre2007_citation` | `R4_REQUIRE_PRE2007_CITATION` | false | a missing/post-2007 citation becomes a substantive rejection |

With every flag off (the shipped default), the discovery arm is byte-identical to
the pre-R4 agent — verified by hermetic tests (prompt hash, single-model
generation, flag-only citation, prereg body).

## Operator arming sequence

1. Capture a fresh generation-prompt golden BEFORE arming (turning
   `R4_FINCAD_CONTRACT` on changes model outputs by design).
2. Arm the FinCAD contract (`R4_FINCAD_CONTRACT=1`) and/or citation requirement
   (`R4_REQUIRE_PRE2007_CITATION=1`) — no new endpoint, safe to arm.
3. `ensemble_diversify` doubles Anthropic LLM spend/cycle; confirm the
   `llm_monthly_ceiling_usd` budget before arming.
4. The non-Anthropic slot MUST NOT be activated without a paired R8/vendor-review
   sign-off provisioning its provider, model id, client wiring, and `key_env`.

## Constraint compliance

- `gates.py` never opened; controls are additive/separate from the four-metric
  verdict.
- Report-only default: every new behavior defaults OFF (byte-identical).
- R8 bucket-only: no `api.orats.io` / `*.massive.com` / Unusual Whales host is
  referenced; the non-Anthropic slot is defined-but-inactive with lazy client
  construction only inside the active+keyed branch.
- No promotion/arming/registry/plist/KILL surface touched. This draft lives only
  under `optionsr_logs/decisions/_staging/`.
