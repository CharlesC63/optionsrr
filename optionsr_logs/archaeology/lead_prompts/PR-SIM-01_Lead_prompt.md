# PR-SIM-01 — Five new option-structure sims + dispatch table refactor

**Role:** Lead-Strategy (autonomous, headless).
**LOCK:** none (additive; no contract amendment). New sims register via the dispatch table.
**Depends on:** PR-GATE-FIX-031 must be merged first (this PR runs against the dedup'd trigger pipeline).

## Why

Today the research loop ships **two structures**: `iron_condor` and `debit_vertical`. Every backlog edge with another structure returns `blocked_on_engine` and never gets tested. That throttles the whole research throughput.

This PR adds **five new sims** sharing one column contract with the existing two, plus a dispatch-table refactor in `campaign_runner._price`. Net effect: 4-6 backlog edges flip from `blocked_on_engine` to `runnable`.

Out of scope for this PR (separate tickets, in order):
- butterfly (PR-SIM-02 — three-strike payoff, medium effort)
- calendar (PR-SIM-03 — two expiries, hard; unblocks EDGE-03)
- diagonal (PR-SIM-04 — calendar + strike asymmetry)
- TOS-indicator confirmation overlay (PR-SIM-05)

## Required deliverables (single PR, branch `pr/sim-01-vertical-coverage`)

### 1. Five new sim modules

Each sim lives next to its closest existing analog and exposes a top-level `simulate_<structure>_pnl(triggers, *, chain_loader, underlying_loader, cost_model)` returning `(pnl_df, skips)` with the SAME columns as `debit_vertical_sim`:

- `ticker`, `trade_date`, `expir_date`, `entry_credit_or_debit`, `pnl_dollars`, `pnl_pct`, `cost_dollars`, `legs_json` (optional diagnostic)

**New files (mirror the debit_vertical_sim shape — it's the cleaner template):**

| Module path | Structure | Payoff |
|---|---|---|
| `src/optionsr/sleeves/A/long_call_sim.py` | `long_call` | single long call, hold to t1 or expiry-intrinsic |
| `src/optionsr/sleeves/A/long_put_sim.py` | `long_put` | single long put, mirror of long_call |
| `src/optionsr/sleeves/A/put_debit_vertical_sim.py` | `put_debit_vertical` | long higher-strike put, short lower-strike put |
| `src/optionsr/sleeves/A/call_credit_vertical_sim.py` | `call_credit_vertical` | short lower-strike call, long higher-strike call (bear call) |
| `src/optionsr/sleeves/A/put_credit_vertical_sim.py` | `put_credit_vertical` | short higher-strike put, long lower-strike put (bull put) |

All five MUST:

1. Use ORATS chain reads via the passed `chain_loader` — never reach into the lake directly.
2. Reuse `_pick_expiry` from `debit_vertical_sim` (factor it into a shared helper if needed — see deliverable 3).
3. Default deltas: long-single ~30Δ; debit verticals 30/15Δ long/short; credit verticals 30/15Δ short/long. **Make deltas configurable via `EdgeSpec`** (deliverable 4).
4. Mark-to-expiry intrinsic at `min(target_dte, force_close_dte)` — same triple-barrier convention `debit_vertical_sim` uses.
5. Apply the passed `cost_model` (cost_bps + per-contract). Single-leg sims charge ONE contract; verticals charge TWO.
6. Raise `<Structure>SimSkip` (subclass `RuntimeError`) on degenerate states (no chain row, missing quote, target delta outside available strikes) — same pattern as the existing two.
7. Return the SKIP reason in the `skips` tuple so `campaign_runner` can log it.

### 2. Dispatch table refactor

In `src/optionsr/agents/research/campaign_runner.py`:

Replace the lines ~321-339 if/else:

```python
if spec.structure == "iron_condor":
    sim = self._ic_sim or self._default_ic_sim()
    pnl_df, _skips = sim(sim_triggers, orats_chain_loader=chain_loader, ...)
else:  # debit_vertical
    sim = self._dv_sim or self._default_dv_sim()
    ...
```

With a dispatch table:

```python
_SIM_DISPATCH: dict[str, tuple[str, str]] = {
    "iron_condor":            ("_ic_sim",  "_default_ic_sim"),
    "debit_vertical":         ("_dv_sim",  "_default_dv_sim"),
    "long_call":              ("_lc_sim",  "_default_lc_sim"),
    "long_put":               ("_lp_sim",  "_default_lp_sim"),
    "put_debit_vertical":     ("_pdv_sim", "_default_pdv_sim"),
    "call_credit_vertical":   ("_ccv_sim", "_default_ccv_sim"),
    "put_credit_vertical":    ("_pcv_sim", "_default_pcv_sim"),
}
```

And `_price` becomes:

```python
override_attr, default_attr = _SIM_DISPATCH[spec.structure]
sim = getattr(self, override_attr, None) or getattr(self, default_attr)()
# call sim with kwargs appropriate to that structure
```

Keep the existing `orats_chain_loader=` kwarg name for iron_condor (back-compat); use `chain_loader=` for the new ones (matches debit_vertical's signature).

### 3. Shared helpers

Move these utilities from `debit_vertical_sim` into `src/optionsr/sleeves/_common/sim_helpers.py` (new file) so the five new sims can import them:

- `_pick_expiry(chain, *, low, high, target)`
- `_repo_config_path`
- `_require_quote(leg, field, label)`
- `_leg_in_chain(...)`
- `CostModel` dataclass (if not already shared)

The existing two sims import from the new helper module — back-compat preserved via re-export from the original module path.

### 4. EdgeSpec extension — configurable deltas

Today `EdgeSpec` hardcodes the structure's deltas inside each sim. Add optional fields:

```python
@dataclass(frozen=True)
class EdgeSpec:
    # ... existing ...
    long_delta: float | None = None    # default per structure
    short_delta: float | None = None   # default per structure
    target_dte: int = 35               # already exists; confirm
    force_close_dte: int = 5           # already exists; confirm
```

Each sim resolves `spec.long_delta or <default>` and `spec.short_delta or <default>`. This lets future edges tune strike selection without forking sims.

### 5. Allowlist expansion

In `campaign_runner.py` (~line 229):

```python
_STRUCTURES_WITH_ENGINE = {
    "iron_condor",
    "debit_vertical",
    "long_call",
    "long_put",
    "put_debit_vertical",
    "call_credit_vertical",
    "put_credit_vertical",
}
```

Edges with `structure` not in this set still return `blocked_on_engine` — that's the gate for butterfly/calendar/diagonal until their PRs land.

### 6. Backlog refresh

Update `src/optionsr/agents/research/edge_backlog.py`:

- EDGE-06 (put wall hold): switch `structure="debit_vertical"` → `structure="put_credit_vertical"` (matches the actual mechanic — sell put premium when wall holds, not buy a debit spread)
- EDGE-08 (charm direction): switch to `call_credit_vertical` OR `put_debit_vertical` depending on charm sign (use whichever the original edge note specifies — read the edge's mechanism docstring)
- Add a comment for any edge that changes structure: `# PR-SIM-01: was debit_vertical, real structure is X`

EDGE-03 (calendar) stays blocked until PR-SIM-03.

### 7. Tests

`tests/sleeves/A/test_new_sims_smoke.py` — new file. For each of the 5 new sims:

- Build a synthetic ORATS chain (mirror the fixtures in `tests/sleeves/A/test_debit_vertical_sim.py`)
- Run sim on a 2-trade trigger DataFrame
- Assert: output columns match contract; pnl is finite; positive credit for credit verticals, negative for debit; long_call PnL = max(spot_at_exit - strike, 0) - debit
- One degenerate case per sim asserting `<Structure>SimSkip` raised correctly

`tests/agents/research/test_dispatch_table.py` — new file. Assert each structure in `_STRUCTURES_WITH_ENGINE` has an entry in `_SIM_DISPATCH` and vice versa. Catches future drift.

### 8. Smoke validation

Re-run `scripts/research/smoke_one_cycle.py`. Hypothesis agent will probably pick the same EDGE-01 (iron_condor) again — that's fine, confirms back-compat. Then manually pick an edge whose new structure is now runnable (e.g. EDGE-08 → put_debit_vertical) by editing `agents/research/loop.py`'s edge picker OR running a one-off campaign script (`scripts/research/run_one_campaign.py --edge EDGE-08` — write this small script if it doesn't exist).

Acceptance: at least one campaign with each of the 5 new structures completes (any outcome — `gate_fail`, `gate_underpowered`, etc., as long as the campaign runs end-to-end without `blocked_on_engine`).

## Out of scope

- Butterfly, calendar, diagonal — separate PRs
- Modifying `lib/afml/*` (PR-GATE-FIX-031 already covers gate math)
- Live broker integration for the new structures (paper-runner skeleton handles all of these once it ships)
- Strangle (long/short) — separate PR-SIM-02 (originally scoped here, but moved out to keep this PR digestible)

## Three-group invariants

- Allow-list edits: `sleeves/A/*.py`, `sleeves/_common/sim_helpers.py`, `agents/research/campaign_runner.py`, `agents/research/edge_backlog.py`, `agents/research/types.py` (for EdgeSpec extension), new test files.
- No edits to `agents/swarm/**`, `infra/**`, `models/registry.yaml`, `lib/afml/**`.
- Contract change: EdgeSpec gets optional fields with defaults — back-compat. Add `@stable_contract` annotation if not already present.

## Ship-rule reminders

- NO `Co-Authored-By: Claude` in commits or PR body
- NO Claude-generated footer
- "advancement gate" / "LOCK-N gate" only — never the 8-letter p-word
- Squash-merge after self-review

## Required PR body sections

1. **What** — bullet list of the 5 new sims + dispatch refactor + backlog flips
2. **Why** — 4-6 backlog edges become runnable (cite EDGE-06, EDGE-08, anything else)
3. **Evidence** — test output (pytest), at least one smoke with a new structure end-to-end
4. **Files changed** — auto-listed by gh
5. **Out of scope** — note the follow-up PR-SIM-02/03/04/05 queue

## Acceptance gate (Lead self-review before squash-merge)

- [ ] All 5 new sim files present + exporting `simulate_*_pnl`
- [ ] Dispatch table populated for all 7 structures (iron_condor + debit_vertical + 5 new)
- [ ] Allowlist expanded
- [ ] EdgeSpec extension back-compat (existing edges still work)
- [ ] Shared helpers extracted, original two sims still import cleanly
- [ ] Backlog flips applied with inline comments
- [ ] `pytest tests/sleeves/A/test_new_sims_smoke.py tests/agents/research/test_dispatch_table.py -q` passes
- [ ] Smoke runs at least one new structure end-to-end without `blocked_on_engine`
- [ ] No forbidden phrases (ship-rule hook passes)
- [ ] Existing iron_condor + debit_vertical smokes unchanged (regression check)

## Reference templates

- Cleaner: `src/optionsr/sleeves/A/debit_vertical_sim.py` (526 lines) — use as the structural template
- More complex: `src/optionsr/strategies/strategy_005_vrp_ic_index/iron_condor_sim.py` (384 lines)
- Both already share entry-credit / mark-to-expiry / cost-model logic — extract into `_common/sim_helpers.py` and the new sims become ~80-150 LOC each

End-to-end target: ONE squash-merged PR. After this lands, the research loop's structural coverage goes from 2 → 7, and the next nightly cycle has a real shot at finding a non-iron-condor edge that survives gate + Board.

---
*Depends on PR-GATE-FIX-031 (must merge first)*
*Follow-up: PR-SIM-02 (strangle), PR-SIM-03 (butterfly), PR-SIM-04 (calendar — unblocks EDGE-03), PR-SIM-05 (diagonal), PR-SIM-06 (TOS-indicator confirmation overlay)*
