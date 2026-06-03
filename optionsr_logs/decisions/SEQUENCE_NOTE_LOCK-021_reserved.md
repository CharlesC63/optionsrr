# Numbering note — LOCK-021 is RESERVED, not missing

**Date:** 2026-06-03
**Status:** INFORMATIONAL (not a ratified LOCK; intentionally NOT named
`LOCK-021.md` so it is excluded from the `lock_integrity` manifest check)

## Why the LOCK sequence jumps 020 → 022

The ratified decision records skip `LOCK-021`. This is **deliberate**, not a
filing error or a lost record. `LOCK-021` was reserved for the **S-FLOW-PERSIST**
indicator (memo Part 5 §LOCK-011: directional-sweep flow persistence, fields
`nip` / `c_dpx`), whose data source is **Unusual Whales (UW)**, not ORATS.

It is **BLOCKED** pending a separate UW endpoint audit:

- The `nip` / `c_dpx` fields have zero ingestion hits in `src/` — UW client
  infrastructure exists only in worktrees and has never landed on `main`.
- A holding-pattern handoff exists at
  `optionsr_logs/handoffs/PR-LOCK-021_Lead_prompt.md` marked **DO NOT EXECUTE**;
  it is a placeholder, not a draft decision.
- `ORATS_AUDIT_2026-05-24.md` records that LOCK-021 "needs its own Phase 1
  against UW" before it can be written.

## Board decision (2026-05-24): Option C — defer indefinitely

Per `STRATEGY_005_UNHOLD_2026-05-24.md`, LOCK-021 was excluded from Strategy
005's `lock_dependencies` (which lists only LOCK-006, -017, -018, -019, -020,
-022) because **no top-10 strategy hard-depends on `nip` / `c_dpx`**. The three
options weighed were: (A) full UW endpoint audit, (B) merge UW infrastructure
then audit, (C) defer indefinitely — **C was selected**.

## Resolution

LOCK-021 stays reserved. It may only be ratified once UW infrastructure lands
on `main` (or a standalone UW Phase-1 audit completes) and the S-FLOW-PERSIST
indicator is re-derived under the OptionsRR AFML pipeline. Until then the
020 → 022 gap is expected and documented here. The next free sequential numbers
(LOCK-025, LOCK-026) are used by the Phase-0 gate-hardening and Strategy 005
deprecation records in this PR.
