# Evidence class — OPTION 2 (LABEL + DISCOUNT): every promotion carries a class; contaminated evidence is discounted, not forbidden

> STATUS: **DRAFT — STAGING ONLY.** Not ratified, not manifested, wires
> nothing. Merge with `EVIDENCE_CLASS_COMMON_HEADER.md` at ratification; the
> ratified number is operator decision OD-J8.

Audit basis: R9(d) (`audit:144`) and the §2.2 item-2 adjudication (`audit:26`).

---

## D1 — Four evidence classes, one mandatory label

Every A1 pre-paper packet and every held-promotion record MUST carry exactly one
`evidence_class`:

| class | definition |
|---|---|
| `E0_PRE_CUTOFF_BACKTEST` | all events dated on or before the generating model's cutoff |
| `E1_MIXED` | some post-cutoff events, fewer than `STAGE_A_MIN_EVENTS` (30, `gates.py:82`) |
| `E2_POST_CUTOFF_BACKTEST` | ≥ 30 post-cutoff backtest events |
| `E3_POST_CUTOFF_PAPER` | ≥ 30 forward paper fills executed at or after the cutoff |

Where no cutoff can be resolved, the class is `E0_PRE_CUTOFF_BACKTEST` by
default — **an unknown cutoff is never treated as favourable.** Where a cutoff
resolves but `confirmed: false`, the class is computed AND the packet states
`(cutoff UNCONFIRMED)` verbatim next to it; an unconfirmed date never silently
upgrades a class.

The boundary is `event.date() > cutoff` ⇒ POST, per shared-header condition
(I2) — the existing convention at `a1_pre_paper.py:300` and `lookahead.py:321`.

## D2 — The class governs the CEILING, not the gate

- `E0` / `E1` → may reach `current_paper`; may NOT reach `current_live` (which
  is independently reserved behind LOCK-029 in any case).
- `E0` additionally requires a minimum paper-observation period of
  《**OD-J6** = 60 trading days · RECOMMENDED · operator confirms or overrides》
  before any live petition is drafted, and the Board minute MUST record the
  class verbatim.
- `E2` / `E3` → no additional ceiling from this amendment.

No gate verdict, no DSR input, and no gate constant changes. This is a
promotion-CEILING rule layered on the existing LOCK-030 paper autonomy.

**OD-J6 is a bare policy number with no derivation in this repo.** It is
recorded as a token above, not as ratified text, and MUST be replaced by an
operator-confirmed value (or struck) before ratification. Do not ratify the
token.

## D3 — The Board must state the class, not infer it

A Board sign-off that does not name the evidence class is void. The class is
computed DETERMINISTICALLY from the campaign artifact's `per_trial` event dates
and the resolved cutoff — never asserted by an LLM.

## D4 — Deferred implementation, and why the label is inert without it

Conditions **(I1)–(I2)** of the shared header are MANDATORY for this option.
Without (I1) the reporting path resolves `cutoff=None` on every run — the only
cutoff source it reads is `models/registry.yaml`
(`a1_pre_paper.py:281,:285`) and `knowledge_cutoff` does not exist in that file
— so `evidence_class` would be permanently `E0` and the operator's remedy of
confirming a date in `config/model_knowledge_cutoffs.yaml` would be a no-op.
Ratifying D1 without (I1) ratifies a label that cannot change.

Rendered line (illustrative shape, not a byte-pin):

```
- **Evidence class (this amendment, D1): E0_PRE_CUTOFF_BACKTEST** — 0 of 197
  pooled gate-cell events dated after 2026-01-31 (cutoff UNCONFIRMED, source
  config/model_knowledge_cutoffs.yaml); ceiling = current_paper.
```

## Conditions

1. Fund can still ship to paper today; nothing is frozen at RESEARCH.
2. Applies to Charter-v2 alpha systems only — `regime_v0_1_0` carve-out per the
   shared header.
3. LOCK-029 live authority is unaffected and unimplied.
4. No gate constant changes; `lib/afml/gates.py` untouched, LOCK-027 §7
   preserved.
5. Retroactive effect: NONE.
