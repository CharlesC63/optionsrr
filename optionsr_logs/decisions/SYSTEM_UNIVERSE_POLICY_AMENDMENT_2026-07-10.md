# System-charter etch amendment — universe by policy (2026-07-10)

**Record type:** strategy-charter v2 etch amendment, per the LOCK-034 D5
amendment-by-decision-record procedure (LOCK-023 machinery extended to
`feature_registry/strategy_charter_v2/`; precedent:
`SQUEEZE_ULTRA_GRID_AMENDMENT_2026-06-12.md`).
**Systems:** `weekly_wires` (H2), `raf_full` (H2), `squeeze_ultra` (H3).
**Operator directive:** the 2026-07-10 ruling on the P0.4 flagged known-debt
("lets fix this") — the three etched charters declared the retired 22-ETF
roster as their campaign universe with the falsified "single names carry no
chains in the lake" rationale.
**Files amended (byte-identical twins, same commit as this record):**
- `feature_registry/strategy_charter_v2/H2/weekly_wires.yaml`,
  `…/H2/raf_full.yaml`, `…/H3/squeeze_ultra.yaml` (etched copies; sha256
  re-pinned in `optionsr_logs/decisions/lock_manifest.txt` in the same commit —
  prior lines replaced, never duplicated)
- `src/optionsr/sleeves/H2/weekly_wires/spec.yaml`, `…/H2/raf_full/spec.yaml`,
  `…/H3/squeeze_ultra/spec.yaml` (working copies)
- `src/optionsr/agents/research/edge_backlog.py` EDGE-13/14/15 seed entries
  (the runner-input mirrors of the etched contracts; `_CHAIN_ETFS` retired)
- `src/optionsr/sleeves/_spec.py` (loader: `universe_policy` field, exactly-one-of
  validation) + `src/optionsr/agents/research/campaign_runner.py` (the
  resolution seam `_expand_universe_policy`)

**Field amended:** the explicit 22-ticker `universe:` list →
`universe_policy: liquid_chain` in all three specs. `liquid_chain` = the
constitutional research universe (LOCK-048 D2, ratified 2026-07-10, +
QuantArmyCharter §6.1): chain-bearing per the strikes coverage manifest AND
`liquid_priced`, resolved to concrete tickers **as-of each campaign's
discovery-window end** by the campaign runner
(`optionsr.data.universe.resolve_liquid_chain_universe`; fail-LOUD on an
unreadable/empty manifest or a zero-ticker resolution — no roster fallback,
RESEARCH_COMPLETE P0.4). The committed pre-registration carries the POLICY
(`universe: []` + `universe_policy: liquid_chain` in the verbatim params —
`spec_to_params` passes it through), and the campaign artifact records the
realized resolved ticker set. No other spec field changes.

**Ratification:** operator merge of the carrying PR (LOCK-034 §6.3
machinery-PR convention, the same path that ratified the 2026-06-12 grid
amendment and LOCK-045 amendment-003's multi-hash refresh).

## Why

The 22-ETF lists' sole recorded rationale — "single names carry no chains in
the lake" — is FALSIFIED: the SMV strikes transcode materialised full-market
chains (8,000+ chain-bearing tickers per
`orats/_manifests/strikes_universe.parquet`), and LOCK-048 D2 made chain
membership predicate-derived. The binding RESEARCH_COMPLETE directive rules
"all 22/23-ETF-era framing is dead — no roster, fallback, doc, or memo may
quote it as a universe." These systems are the operator's verified deck
systems; testing them only on a roster chosen under a falsified premise
contradicts the mission ("test and verify with AFML backtests over the full
universe").

## The peek, disclosed

**Campaign data WAS observed under the original preregs before this
amendment.** Editing a prereg after observing data is a data-conditioned act
and is disclosed per the 2026-06-12 precedent:

- `squeeze_ultra`: `CAMP-fe4072a48b4842b5` (4-ETF pilot smoke, zero triggers),
  `CAMP-2d3982a941e54bc5` (grid smoke; no BH survivor), and
  `CAMP-538f35fab7cb44d6` (FAIL-PROVISIONAL, parked in the retest queue on a
  data-coverage gap).
- `raf_full`: `CAMP-58364b4cc19c42c4` (4-ETF pilot; 188 discovery / 113 OOS
  events).
- `weekly_wires`: `CAMP-wires046pilot4a` (4-ETF pilot; 221 discovery / 153 OOS
  events).

Mitigations, all structural:

1. **The new universe is doctrine-fixed, not performance-chosen.** The
   `liquid_chain` policy is the constitutional universe the operator ruled for
   ALL research (LOCK-048 D2 + Charter §6.1) — it was not selected from any
   observed score distribution, and no per-system carve-outs were made.
2. **Strict superset.** Every originally pre-registered ticker remains inside
   the policy universe (the 22 ETFs are all chain-bearing and among the most
   liquid names) — the original prereg population is still tested, analogous
   to the grid amendment keeping threshold 70 in the family.
3. **Trigger contracts untouched.** Grids, ops, structures, deltas, DTE bands,
   exit policies, and score formulas are byte-unchanged; only the universe
   declaration form changed.
4. **Trial accounting (below):** each amended prereg consumes a trial.
5. **The queued squeeze_ultra retest** (`CAMP-538f35fab7cb44d6`) re-enters
   under the amended spec when its coverage gap heals; its re-run increments
   the manifest as any campaign does.

## Trial-manifest accounting

Per the precedent rule ("editing a pre-registration after observing data is a
trial-consuming act"), this amendment increments the trial manifest **three
times** — one per amended system prereg — with cids
`SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10:{squeeze_ultra,raf_full,weekly_wires}`.
Future campaigns under the amended specs increment the manifest per campaign
as always (LOCK-027 §6); grid cells stay study-internal (`n_study = 5`).

## What this amendment does NOT do

- No trigger/threshold/grid change; no structure, window, DTE, delta, or
  exit-policy change; no score-formula change.
- No gate-constant or `lib/afml/gates.py` change (LOCK-027 §7).
- No change to any OTHER backlog entry's pre-registered universe
  (`_INDEX_ETFS` / `_SECTOR_ETFS` pins on non-system entries are untouched).
- No change to `expected_events_per_year` bands: they were declared against
  the original 22-name subsets and are retained as provenance (the gate
  annualizes by REALIZED events/yr, LOCK-027 §3 — the bands are informational,
  and re-declaring them for the policy universe would be a guess).
- Does not touch LOCK-034 D1 rosters, LOCK-048, or the promotion path.

## Addendum — trial-manifest reconciliation + guard fix (same PR, disclosed)

Running the three increments surfaced a **forked trial manifest**: main's copy
ended at n=12 while the durable `research-evidence` ref held n=13
(`CAMP-79d2166eae224002`, 2026-06-16) — an increment whose session commit
(`3f231cc6…`) was orphaned by the squash-merge workflow and survived only on
the evidence belt (LOCK-036 working as designed). `log_trial.py`'s two guards
then deadlocked: the regression belt refused the stale n=12 file, and the
ancestry check refused the evidence-restored n=13 file (its last recorded
commit is not in main's lineage). The tool's own documented reconciliation was
therefore impossible — and the research loop's next campaign increment would
have hit the same wall.

Resolution, all in this PR:

1. Manifest restored from the evidence ref per the guard's reconciliation
   procedure (n=13 preserved — no count ever lost).
2. `scripts/log_trial.py` ancestry guard extended: a last recorded commit
   reachable from a durable evidence ref (`refs/heads/research-evidence` /
   `origin/research-evidence`) is accepted — those are exactly the refs the
   regression belt already trusts, and in that state the full count is intact
   on disk. A commit durable NOWHERE still refuses (the true reset signature;
   fail-closed per LOCK-036 is unchanged). Test:
   `tests/registry/test_log_trial_durability.py::test_ancestry_check_tolerates_commit_durable_on_evidence_ref`.
3. The three amendment increments then ran: **N = 16**
   (n=14 squeeze_ultra, n=15 raf_full, n=16 weekly_wires, cids
   `SYSTEM_UNIVERSE_POLICY_AMENDMENT_2026-07-10:<system>`). DSR consumers now
   deflate against N=16.

## New etch pins (sha256, re-pinned in `lock_manifest.txt` this commit)

```
5f179cc35814dfca26f19b59da0055b9683c512fe7288cc36a7fb46fc2902482  ../../feature_registry/strategy_charter_v2/H3/squeeze_ultra.yaml
11519013cf4383a81c40a6ef9a5ea769a56e28a1c42febb5e0d3bc2648c8ce70  ../../feature_registry/strategy_charter_v2/H2/raf_full.yaml
1fe59d2f43d07c5800ed41a5205c51bca117156d96b1ce6e025c5e6c1d0b24a7  ../../feature_registry/strategy_charter_v2/H2/weekly_wires.yaml
```
