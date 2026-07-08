# PR-GATE-GLOBAL-MULTIPLICITY — deflate the generated-edge family's multiple-testing surface

**Branch:** `pr/gate-global-multiplicity` off `main`. PR vs `main`. **Do not self-merge.**
**Guild:** Devs (runtime / gate plumbing). Touches the campaign runner + loop + a new LOCK.
**Lands BEFORE PR-HYP-GEN-049** — it is the statistical prerequisite for honest generative discovery.

**Why.** Today the gate deflates DSR / minBTL for **per-campaign grid size only**:
`n_study = 1` on the single-threshold path (`campaign_runner.py:209`) and `len(grid)` on the grid
path (`:401`), flowing to `stage_b_gate` / `delta1_oos_verdict` (`gate.py:46,52`) and
`deflated_sharpe` / `false_strategy_min_backtest_length` (`gates.py:472-479`). The global
`optionsr_logs/trial_manifest.json` (n=12) is **never read by any gate function** — `dsr.py:14-17`
states the manifest-wiring "belongs to Phase 8+," which was never built. BH-FDR is applied within one
campaign's grid only (`campaign_runner.py:375`). The only cross-campaign control is the per-period
promotion cap (`controls.py:67`, =1) — a throughput limiter, not a statistical correction.

A generative agent (049) that self-proposes dozens–hundreds of edges over time creates a large
cumulative multiple-testing surface that is **currently uncontrolled**: each edge's DSR is computed as
if it were the only hypothesis ever tested. This PR installs the honest machinery — **inert and
byte-identical until 049 marks edges `generated`.**

## Hard rules
- No `Co-Authored-By: Claude`, no robot-emoji line, no 8-letter P-word in commits/PR body.
- **`gates.py` constants and the four-metric thresholds (LOCK-027) are UNTOUCHED.** This changes how
  `n_study` is *sourced* at the call sites, never any constant or any function in `lib/afml/`.
- **Byte-identical regression for every current (non-generated) edge** — with no generated edges in
  existence, every campaign's `n_study` and gate verdict are unchanged (golden-pinned).
- The exact deflation schedule is a **methodology decision** → recorded in a new LOCK (amendment to
  LOCK-027) and **ratified by the Board on this PR**. The Lead implements the mechanism + a
  conservative default; the Board owns the final schedule.

## Scope

### 1. Provenance flag (dormant)
Add an optional `generated: bool = False` to the edge/campaign provenance (`EdgeSpec` in
`edge_backlog.py` and `CampaignResult` in `campaign_runner.py`). Default `False` → today's behavior.
First check whether these are `@stable_contract` types; if so, this is an additive optional field
(backward-compatible) and must be documented in the contract + pass `mypy --strict` where applicable.

### 2. Generated-family trial counter
A persistent counter of adjudicated **generated-edge** campaigns and their grid sizes. Use a dedicated
`optionsr_logs/generated_trial_manifest.json` (NOT the existing trial manifest) so the generated
family is cleanly scoped and curated-human trials never inflate it. It increments only when a
`generated=True` campaign is adjudicated. **Read-before-gate:** today `loop.py:370-372` increments the
manifest *after* gating — the effective family count must be read *before* the gate runs for the
current cycle (and include the current campaign, i.e. `count_before + 1`).

### 3. `n_study` sourcing
At the runner/loop layer:
- `generated == False` → effective `n_study = local_grid_size` (exactly as today). Pin byte-identical.
- `generated == True` → effective `n_study = max(local_grid_size, generated_family_count)`, where
  `generated_family_count` is the aggregation from §2. Pass it through the existing `gate.py:46,52`
  signatures. **No change to `gates.py`.** The aggregation rule is a **config constant**
  (`config/*.yaml`), not a code literal; conservative default = the cumulative generated-family
  configuration count.

### 4. LOCK amendment
New decision record at `optionsr_logs/decisions/LOCK-0NN_*.md` (next free number, ~LOCK-035) amending
LOCK-027's methodology: states that generative discovery's cumulative family must deflate the gate;
presents **Option A** (the `n_study` floor from the family count — the default implemented here) vs
**Option B** (cross-edge BH-FDR over the family's `binom_p` values); records the default + rationale;
notes the constants live in config. The three-Opus Board ratifies this record on the PR.

### 5. Tests (hermetic)
- Non-generated campaign → `n_study` unchanged, gate verdict byte-identical (golden pin against a
  current campaign).
- Generated campaign with family count `K` → effective `n_study = max(grid, K)`; assert DSR and minBTL
  move accordingly.
- Ordering regression: the family count is read **before** its increment for the current cycle.
- Flag-off / no-generated-edges → whole suite byte-identical (regression pin).

## Acceptance criteria
All CI green; the non-generated golden regression pin; the LOCK present and Board-ratified; `gates.py`
and `lib/afml/**` untouched (CI tripwire stays green). PR body carries a **worked example**: a
synthetic edge that ADVANCEs at `n_study = grid_size` but FAILs at `n_study = family_count` —
demonstrating the deflation actually bites. PROGRESS.md updated (Stop hook).

**Out of scope:** the generator, inventory, validators (all PR-HYP-GEN-049); the mining GP; any
`gates.py` constant change.

**End of PR-GATE-GLOBAL-MULTIPLICITY handoff.**
