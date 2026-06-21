# LOCK-038 — folded into LOCK-040

**Status:** FOLDED (no standalone ratification)
**Date folded:** 2026-06-21
**Folded into:** [LOCK-040 — Per-quant charter rule (and LLM authority boundary, folded)](LOCK-040_per_quant_charter.md), §D6.

The LLM authority boundary draft that lived in workspace as
`LOCK-038_llm_authority_boundary.md` was never ratified standalone. Its content
is absorbed verbatim in intent into LOCK-040 §D6 (LLM authority boundary):

- §D6.1 Principle — LLMs have zero ladder authority.
- §D6.2 Authority table — `agents/broker/**`, `contracts.py`, `gates.py`,
  `models/registry.yaml`, `decisions/**`, `feature_registry/**` are NEVER
  written by LLMs as authority.
- §D6.3 Hybrid namespace rule — hybrid quants' LLM artifacts confined to
  `quants/<quant_id>/notes/llm/**`.
- §D6.4 Enforcement — `scripts/lint_quant_charter.py` +
  `.claude/hooks/quant-charter-check.sh`.

The LOCK-038 id is reserved (not reused) and this marker file is the
canonical pointer to where its content lives. The LOCK-040 manifest line
is the sole new entry from this fold; LOCK-038 has no separate manifest
entry because there is no separate ratified artifact.

**Reference:** Master Plan v2 §6 D09; LOCK-040 §D8 (last bullet).
