# PR-SIM-DV-FIX — Debit-vertical pricing contract fix + spec-faithful deltas/DTE

**Branch:** `pr/sim-dv-fix` off `main` (must include #154 / SYS-SQUEEZE-043). Open as PR
vs `main`. Do not self-merge. **Devs guild scope** (runtime/sim seam).
**Why:** flagged by the SYS-SQUEEZE-043 Lead, out of its Quants scope: (1)
`campaign_runner._price` passes the debit-vertical sim a `[ticker, trade_date]` frame but
the wired sim hard-requires `exit_date` → ANY non-empty debit-vertical campaign KeyErrors
(latent only because the smoke priced n=0). Squeeze-Ultra's primary structure is
debit_vertical, so the fund's first system currently cannot produce a priced verdict.
(2) The dv sim's frozen Δ50/Δ30, 18–28 DTE diverges from the pre-registered etched spec
(Δ40/Δ20, ~30 DTE) — the campaign must test what was registered, not what the engine
happens to freeze.

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- Do NOT touch `lib/afml/gates.py`, `contracts.py`, `models/registry.yaml`, any LOCK file,
  the etched `strategy_charter_v2/H3/squeeze_ultra.yaml` (hash-pinned — if the spec and
  the engine still cannot match after this PR, that is an amendment decision for the
  operator, not a silent edit), or the score code under `sleeves/H3/squeeze_ultra/`.
- No silent behavior change to OTHER structures: the iron-condor path and the five
  PR-SIM-01 sims must be regression-pinned byte-identical.
- Per-file ruff; hermetic tests; the real-lake smoke is operator-documented, not CI.

## Scope

### 1. Fix the `_price` ↔ debit-vertical sim contract (the KeyError)
Read both sides first (`campaign_runner._price` debit_vertical branch;
`sleeves/A/debit_vertical_sim.py` signature/required columns). Fix on the SIM side
preferred: derive `exit_date` internally from entry + the sim's holding policy (as the
iron-condor sim does) instead of requiring it as an input column — the runner's
one-row-per-(ticker,trade_date) trigger frame is the LOCK-031 structural unit and should
not need to know exit dates. If the sim's design genuinely needs a caller-supplied
exit_date, compute it in `_price` from the spec's DTE policy and document why. Either way:
a regression test that a non-empty debit-vertical trigger frame prices end-to-end (this
exact KeyError, reproduced first, then fixed).

### 2. Spec-faithful parameters
Bring `debit_vertical` into the PR-SIM-01 configurable signature: accept
`long_delta` / `short_delta` (defaults = current frozen behavior, regression-pinned) and a
DTE target/window param. Wire `campaign_runner._price` to pass the EdgeSpec's
`long_delta`/`short_delta` (the seam already exists for the five newer sims) + the spec's
DTE. Result: the Squeeze-Ultra campaign runs Δ40/Δ20 ~30 DTE as etched. Add the same
seed-table plumbing for any system spec DTE field SYS-CORE-042 defined.

### 3. Re-run the supervised smoke (operator-run command in PR body)
After the fix: the Squeeze-Ultra campaign shape over the real lake for the 4-ETF pilot
(SPY/QQQ/IWM/DIA), discovery + OOS windows as configured. Report VERBATIM in the PR body:
trigger counts per ticker, priced n_events (discovery + OOS), skip reasons histogram, and
the gate verdict. Honesty rules: if triggers ≈ 0 at the pre-registered threshold 70, that
is an UNDERPOWERED-by-construction finding to REPORT — threshold changes are an operator
spec-amendment decision (etched-spec amendment via decision record), never an in-PR tune.
A FAIL verdict is acceptable and informative. A surprising ADVANCE → flag for Board
scrutiny before anyone celebrates.

### 4. Tests
The reproduced-then-fixed KeyError test; delta/DTE param pass-through (fixture chain
proves the selected strikes honor Δ40/Δ20); default-args regression for legacy callers;
dispatch-table integrity unchanged for all other structures.

## Acceptance criteria
1. All CI green; regression pins prove zero change to non-dv paths and to dv-with-defaults.
2. The smoke numbers in the PR body, verbatim, whatever they are.
3. PR body cites the SYS-SQUEEZE-043 flag, states which side (sim vs runner) owns
   `exit_date` now and why, and lists any remaining spec↔engine mismatch as an operator
   decision item.

**Out of scope:** new structures, ATR-management exits (trader-agent layer), threshold
changes, Weekly-Wires/RAF (next), mining, dashboard.

**End of PR-SIM-DV-FIX handoff.**
