# LOCK-029 amendment 002 — bounded plumbing-canary allowlist channel

**Status:** RATIFIED (operator directive 2026-07-30, in-session "please commit";
this file's move out of `_staging/` + its `lock_manifest.txt` pin land in the
same operator-directed commit per the LOCK-049 ceremony)
**Amends:** LOCK-029 amendment 001 §A5 (strategy allowlist single-writer and
entry ceremony), which otherwise remains BINDING in full (LOCK-052 A.1)
**Date staged:** 2026-07-30
**Why:** the Completion Plan v2 fill track requires one deliberately trivial
"canary" strategy to exercise L1→L5 end-to-end in paper. Under §A5 as written
this is impossible by design: `promote.py` is the sole allowlist writer and
hard-refuses any manifest that does not clear the four-metric ship rule with
all four metrics finite — and a plumbing canary never has such a manifest. The
2026-07-30 plan audit rated this a BLOCKER (the only legal path to the plan's
central deliverable did not exist).

## D1 — the canary tier

`config/runtime/strategy_allowlist.yaml` gains a third tier, `canary:`,
distinct from `paper:` and `live:`. L1 (IntentNode) treats canary ids as
intent-eligible for the PAPER venue only. Nothing about the `paper:`/`live:`
tiers or their §A5 ceremony changes.

## D2 — inscribed bounds (per entry, enforced at intent time)

Every canary entry carries, and L1 enforces before any order is emitted:
- `max_package_quantity: 1` (1-lot only; may be stricter than, never looser
  than, `config/runtime/risk_limits.yaml`),
- `underlyings:` a subset of `[SPY, XSP]`,
- `structures:` 2-leg defined-risk verticals and single legs only,
- `expires:` a hard calendar date — the entry is void after it regardless of
  state (a stale canary can never linger),
- `purpose:` one sentence naming the plumbing question it answers.

## D3 — writer and ceremony

`promote.py --canary` becomes the sole writer of the `canary:` tier. It is
EXEMPT from the ship-rule manifest assert and instead requires:
1. a canary manifest documenting purpose, bounds, and expiry (D2 fields),
2. the same operator squash-merge ceremony as §A5 (no autonomous entry), and
3. refusal if the canary tier already holds an unexpired entry — ONE canary
   at a time, fund-wide.
Retirement: `promote.py --canary-retire <id>` (or expiry) removes the entry;
open canary positions are closed at retirement.

## D4 — evidentiary quarantine

Canary fills are PLUMBING evidence only (fills, reconciliation, exits, fill
quality). They are never a paper-protocol record, never enter gate or
promotion statistics, never write into `config/costs.yaml`, and their TCA rows
carry `venue=alpaca_paper_sim, tier=canary` (mirrors LOCK-028's cert-sandbox
quarantine language and the plan-audit TCA ruling).

## D5 — no risk relaxation

All `config/runtime/risk_limits.yaml` checks apply to canary orders unchanged.
A canary may be stricter than the account limits; it may never loosen any L3
check, and the kill/halt flag files bind it identically.

## Ratification record

Drafted under the operator's 2026-07-29 full-authority grant (LOCK-052
ratification record). Binds nothing until the operator executes the
ratification steps in the Status line.
