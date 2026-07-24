# Evidence class — OPTION 1 (STRICT): only post-cutoff evidence may upgrade a system past RESEARCH

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `EVIDENCE_CLASS_COMMON_HEADER.md` at ratification; the
> ratified number is operator decision OD-J8.

Audit basis: R9(d) (`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md:144`)
and the §2.2 item-2 adjudication (`audit:26`).

---

## D1 — Backtest evidence cannot upgrade a system past RESEARCH

Pre-model-cutoff backtest evidence is classified a CONTAMINATED PRIOR. A
Charter-v2 alpha system may be recorded in `models/registry.yaml` above
RESEARCH only on the strength of POST-cutoff evidence: either

- (a) forward paper-trading fills executed at or after the generating model's
  operator-confirmed knowledge cutoff, or
- (b) backtest events dated strictly after that cutoff numbering at least
  `STAGE_A_MIN_EVENTS` (30, `gates.py:82`; the same floor
  `lookahead.py:82-83` already uses for the probe).

Gate ADVANCE (`gate.py:35-56`) plus Board sign-off remain NECESSARY but are no
longer SUFFICIENT. No gate constant changes; `lib/afml/gates.py` is untouched.

## D2 — A confirmed cutoff is a hard precondition

No system may be upgraded while the generating model's `knowledge_cutoff` is
null or `confirmed: false`. Today that is true of BOTH registry-named models
(`config/model_knowledge_cutoffs.yaml:50-52` and `:62-64`), including the
production primary `claude-fable-5`.

**Consequence, ratified in advance: with the config as it stands, NOTHING can
be promoted at all.** This is not a figure of speech. `resolve_knowledge_cutoff`
raises `CutoffUnavailableError` on a null cutoff (`lookahead.py:168-173`) rather
than invent a date, so the rule cannot even be evaluated for any campaign the
production loop generates.

The operator's remedies, both operator-only:
1. Source and confirm a cutoff for `claude-fable-5` in
   `config/model_knowledge_cutoffs.yaml` (`owner: "operator"`, `config:39`), or
2. pin the hypothesis role to a model that has a confirmed date by setting
   `FABLE5_HYPOTHESIS=false` (`models/registry.yaml:22-23`;
   `auth.feature_flag_enabled`, `auth.py:161-183`) AND flipping
   `claude-opus-4-8`'s `confirmed` to true after checking it against the model
   card (`config:65-69` records that this value is self-reported and
   《confirm》-pending).

Note this option's own arithmetic against the six real grid campaigns
(`_staging/PBO_OBSERVATIONS_2026-07-23.json`, out-of-VCS transcription): under
the ONLY date present anywhere in the config, `2026-01-31`, **4 of 6 campaigns
have ZERO post-cutoff events** and only **2 of 6** reach 30 post-cutoff events.
D1(b) would therefore admit at most 2 of the 6 campaigns run to date — and 0
while the primary's cutoff stays null.

## D3 — The ratchet is acknowledged, not discovered later

Every model upgrade advances the cutoff and RESETS the clean window toward
zero. If model refresh outpaces data accumulation, the post-cutoff evidence base
never grows and the fund remains at RESEARCH indefinitely. This amendment
ratifies that outcome as preferable to promoting on contaminated evidence.
Revisiting it requires a further amendment.

## D4 — Deferred implementation

Conditions **(I1)–(I4)** of the shared header apply in full. Option 1 does not
strictly need the packet label to function (D1 is a promotion-authority rule,
enforced at the registry write), but (I1) is still required for any packet to
state the class truthfully rather than defaulting to the conservative class
forever.

## Conditions

1. Applies to Charter-v2 alpha systems only — `regime_v0_1_0` carve-out per the
   shared header.
2. LOCK-029 live authority is unaffected and unimplied.
3. Effect today: the fund is frozen at RESEARCH until D2 is satisfied.
4. Retroactive effect: NONE (`registry:34 current_live: {}`;
   `optionsr_logs/research/held_promotions/` has never been created on disk in
   either checkout).
