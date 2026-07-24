# Evidence class — OPTION 3 (SCREEN): mandatory memorization probe + cross-model disagreement; no evidence-class ceiling

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `EVIDENCE_CLASS_COMMON_HEADER.md` at ratification; the
> ratified number is operator decision OD-J8.

Audit basis: R9(d)'s closing clause — "consider cross-model disagreement as a
cheap memorization screen" (`audit:144`).

---

## D1 — The existing post-cutoff probe becomes a mandatory pre-Board artifact

`src/optionsr/agents/research/lookahead.py` MUST be run against every
GRID-campaign survivor before Board adjudication, via `run_lookahead_harness`
(`lookahead.py:638-646`), and its report attached to the A1 packet. The
post-cutoff probe's verdict is one of `MEMORIZATION_SUSPECTED` / `CLEAN` /
`UNDERPOWERED` (`lookahead.py:271`).

This is a WIRING requirement, not a build requirement: the module, its config
(`config/model_knowledge_cutoffs.yaml`) and its CLI driver
(`scripts/research/llm_lookahead_probe.py`) already exist and are report-only
today.

## D2 — Only the strongest signal blocks

- `MEMORIZATION_SUSPECTED` — PRE-cutoff net Sharpe ≥ `MEMO_PRE_STRONG_SHARPE`
  (`lookahead.py:88`, which is `SHIP_SHARPE_MIN`, i.e. the gate's own ship bar,
  not an invented threshold) AND POST-cutoff net Sharpe retaining ≤
  `MEMO_DECAY_RETAINED_FRACTION` = 0.5 of it (`lookahead.py:94`) — is a HARD
  BLOCK on promotion past RESEARCH.
- `UNDERPOWERED` is explicitly **NOT an all-clear** and does NOT block. It is
  recorded as "probe could not run", and the packet says so in those words. The
  module already refuses to fake this: `memorization_suspected` is `None` on
  UNDERPOWERED (`lookahead.py:272,:338-339`).
- `CLEAN` narrows but does not close the gap, and the packet must say so.

Power floor for the probe: 30 PRE **and** 30 POST events (`lookahead.py:331`,
`:82-83`). On the six real grid campaigns only 2 of 6 clear it
(`_staging/PBO_OBSERVATIONS_2026-07-23.json`; see the shared header's
provenance disclosure — those artifacts are outside version control).

## D3 — Cross-model disagreement, as a SEPARATE and EXPLICIT operator decision

The audit's "cheap memorization screen" maps to
`config/generator_diversification.yaml:60 ensemble_diversify` (currently
`false`). Flipping it to `true` calls BOTH Anthropic slots per hypothesis
(`config:35-42`) and dedupes their proposals.

**This flip is NOT ratified by this amendment.** It is operator decision
**OD-J5**, because it is a cost-and-determinism decision, not a free screen:

- it roughly DOUBLES generation token spend per hypothesis (both active slots
  are called instead of the single primary→fallback path, `config:57-59`);
- it changes the redacted `_prompt_hash` sequence, so any hermetic fixture that
  pins single-call generation needs review;
- **recorded weakness:** both active slots are Anthropic (`config:35-42`), so it
  screens shared-PROMPT idiosyncrasy far better than shared-PRETRAINING
  memorization — which is the actual R9(d) hazard. The genuinely independent
  slot `nonanthropic-candidate` (`config:43-47`) stays `active: false` pending an
  operator-provisioned key and R8/vendor review (`config:30-33`); activating it
  is a separate decision again.

`config:55 fincad_contract_enabled` and `config:65 require_pre2007_citation` are
R4 items with their own unratified draft
(`_staging/LOCK-035-amend-R4-DRAFT.md`) and are NOT in this amendment's scope.

## D4 — No evidence-class ceiling

This option deliberately imposes NO promotion ceiling from evidence provenance.
Backtest evidence remains sufficient to reach paper, subject to D2. No
`evidence_class` label is required, so shared-header condition (I1) is not
strictly needed for Option 3 — but see the Conditions.

## D5 — Deferred implementation

Shared-header conditions **(I3)** and **(I4)** apply in full and are MANDATORY.
(I4) — where the hard block sits relative to
`cfg.controls.record_promotion()` (`loop.py:1042`) — is operator decision
**OD-J7** and must be answered before any code is written.

## Conditions

1. No gate constant changes; `lib/afml/gates.py` untouched, LOCK-027 §7
   preserved.
2. Where the generating model has no resolvable cutoff, D1 cannot run and the
   packet MUST record `PROBE_UNRUNNABLE — no resolvable knowledge cutoff for
   <model>`. **That state does NOT block promotion under this option, and that
   leniency is ratified knowingly.** Today it is the state for every campaign
   the production loop generates (`config:50-52`, `claude-fable-5:
   knowledge_cutoff: null`).
3. The probe is GRID-ONLY: `select_cell` raises on a single-threshold artifact
   (`lookahead.py:586`), so curated campaigns receive no screen. This is the
   same hole as audit M2 (`audit:90`) and is disclosed, not closed, here.
4. Applies to Charter-v2 alpha systems only — `regime_v0_1_0` carve-out.
5. Retroactive effect: NONE.
