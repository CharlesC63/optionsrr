# Evidence class — OPTION 4 (HYBRID): mandatory label + mandatory probe + one hard block

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `EVIDENCE_CLASS_COMMON_HEADER.md` at ratification; the
> ratified number is operator decision OD-J8.

Audit basis: R9(d) (`audit:144`) and the §2.2 item-2 adjudication (`audit:26`).

---

## D1 — Evidence-class labelling

VERBATIM Option 2 §D1: the four classes `E0_PRE_CUTOFF_BACKTEST` / `E1_MIXED` /
`E2_POST_CUTOFF_BACKTEST` / `E3_POST_CUTOFF_PAPER`, default `E0` when the cutoff
cannot be resolved, `(cutoff UNCONFIRMED)` stated verbatim when it resolves
unconfirmed, boundary `event.date() > cutoff` ⇒ POST.

## D2 — Mandatory probe and the ONE hard block

VERBATIM Option 3 §D1 and §D2: the probe is mandatory pre-Board for grid
campaigns; `MEMORIZATION_SUSPECTED` hard-blocks; `UNDERPOWERED` is never an
all-clear and never blocks; `PROBE_UNRUNNABLE` is recorded and never blocks.

## D3 — Ceiling, softened

`E0`/`E1` may reach `current_paper` but not `current_live`, and `E0` carries the
paper-observation minimum of
《**OD-J6** = 60 trading days · RECOMMENDED · operator confirms or overrides》
per Option 2 §D2. Unlike Option 1, **nothing is frozen at RESEARCH.**

OD-J6 is a bare policy number with no derivation in this repo. Do not ratify the
token; replace it with an operator-confirmed value or strike the clause.

## D4 — Cross-model disagreement is a SEPARATE operator decision

VERBATIM Option 3 §D3, including its recorded weakness: both active generator
slots are Anthropic, so `ensemble_diversify: true` screens shared-PROMPT
idiosyncrasy far better than shared-PRETRAINING memorization. The flip of
`config/generator_diversification.yaml:60` is operator decision **OD-J5** and is
NOT ratified by this amendment.

## D5 — Operator action that makes the whole family runnable

The operator SHOULD source and confirm a `knowledge_cutoff` for `claude-fable-5`
in `config/model_knowledge_cutoffs.yaml` (currently
`knowledge_cutoff: null, confirmed: false`, `config:50-52`). Until then every
generated campaign labels `E0` and the probe records `PROBE_UNRUNNABLE`. The
conservative convention already written into that file's header applies: when in
doubt, prefer the LATEST plausible cutoff.

**This remedy is a no-op unless shared-header condition (I1) lands.** Today the
reporting path reads cutoffs only from `models/registry.yaml`
(`a1_pre_paper.py:281,:285`), where `knowledge_cutoff` does not exist, and it
never reads `config/model_knowledge_cutoffs.yaml` at all — that file's only
consumer under `src/` is `lookahead.py:108`, which `a1_pre_paper.py` does not
import. Confirming a date in the config would change nothing until (I1) wires
`resolve_knowledge_cutoff` into the reporting path.

## D6 — Deferred implementation

Shared-header conditions **(I1)–(I4)** ALL apply and are ALL mandatory for
Option 4. (I4) is operator decision **OD-J7** and must be answered before any
code is written.

## Conditions

1. No gate constant changes; `lib/afml/gates.py` untouched, LOCK-027 §7
   preserved.
2. LOCK-029 live authority unaffected and unimplied.
3. Applies to Charter-v2 alpha systems only — `regime_v0_1_0` carve-out.
4. The probe is GRID-ONLY (`lookahead.py:586`); curated single-threshold
   campaigns receive the LABEL but no PROBE. Disclosed, not closed; tracked with
   audit M2 (`audit:90`).
5. Retroactive effect: NONE (`registry:34 current_live: {}`;
   `optionsr_logs/research/held_promotions/` has never been created on disk in
   either checkout).
