# BOARD — Risk Reviewer Report — PR #163 (PR-HYP-GEN-049)

- **Role:** Group C Governance Board — Risk Reviewer (read-only worktree)
- **PR:** https://github.com/CharlesC63/optionsrr/pull/163
- **Branch:** `pr/hyp-gen-049` → `main`
- **Worktree:** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-hyp-gen-049`
- **PR commit range reviewed:** `cc2a78b..874e899` (HEAD `874e899`)
- **Diffstat:** +2761 / -6 across 10 files; **`lib/afml/**` untouched, `models/registry.yaml` untouched, no broker/sim/cost file in diff.**
- **Reviewed:** 2026-06-15
- **Source of truth:** `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §6.3 (Board), §10 Phase 12 Step 12.5 (drift auto-pause), §5/§7 (interfaces/no-literals); `docs/architecture/three_groups.md`; `optionsr_logs/decisions/GENERATIVE_HYPOTHESIS_2026-06-12.md` (D1–D4); LOCK-030 (paper-only ceiling), LOCK-035 (generated-family deflation), LOCK-036 (fail-closed counter), LOCK-027 §7 (no hand-rolled literals).

## VERDICT: PASS

This is a **generative-DISCOVERY** PR, not a position-sizing / promotion-of-a-sleeve PR. The relevant risk surface is therefore: (a) the false-discovery / multiple-testing surface a self-proposing agent creates; (b) the unbounded-LLM-cost surface; (c) the autonomy boundary (can a generated edge gain trading authority / roster membership without a human); (d) correlation/duplication of self-proposed edges; (e) wasted/blind campaigns; (f) the off-by-default posture. Each is adjudicated below with file:line evidence. All six pass. Nothing in this PR is `current_live` or alters the four-metric gate, the cost model, or any sizing/stop logic.

---

## Scope confirmation

- **No live sleeves; correlation-to-live vacuous.** `models/registry.yaml` is **not in the diff** and `current_live` remains empty (Charter v2: every system begins at RESEARCH). The classic "pairwise correlation vs live sleeves" check is **vacuously satisfied** — there is nothing to correlate against. **Highest pairwise correlation vs live: N/A.** The generative duplication-control surface (item 4 below) is the live-correlation analogue for this PR and IS enforced.
- **No cost/sim/sizing/broker change.** Diff touches only `agents/research/{generated_hypothesis.py,hypothesis.py,reports.py,board.py}`, `scripts/research/run_loop_cycle.py`, `scripts/research/smoke_generative_cycle.py`, `config/generated_hypothesis.yaml`, the decision record, `PROGRESS.md`, and the test. `config/costs.yaml` (LOCK-005) and `lib/afml/gates.py` (LOCK-027 §7) are untouched. **Slippage delta (stated − my model): 0.00** — no slippage/cost assumption is stated or altered.
- **Tests re-run locally:** `uv run pytest tests/agents/research/test_generated_hypothesis.py -q` → **49 passed in 1.64s**.

---

## 1. Multiplicity is controlled — PASS

The central risk: a hypothesis factory inflates the multiple-testing surface. Confirmed the generator CANNOT inflate without a matching deflation, and the deflation is the pre-existing LOCK-035/036 machinery — this PR only *activates* it by marking edges `generated=True`.

| Control | Finding | Cite |
|---|---|---|
| Admitted edge sets `generated=True` | `proposal_to_edge_spec` builds the `EdgeSpec` with `generated=True` | `generated_hypothesis.py:777` |
| Flag flows into `hypothesis.params` | `spec_to_params` writes `params["generated"]=True` only when `spec.generated` (curated params stay byte-identical) | `hypothesis.py:93-94` |
| Runner rebuilds the flag | `_resolve_spec` sets `generated=bool(p.get("generated", False))`; `spec_for("GEN-…")` is None by design so the rebuild path is the live one | `campaign_runner.py:602` |
| Runner carries it into the campaign | `generated=spec.generated` forwarded to `CampaignResult` | `campaign_runner.py:253, 468` |
| Loop deflates the gate | `if campaign.generated and cfg.generated_family_count_fn is not None: effective_n_study = max(local_n_study, family_count)` → `replace(campaign, n_study=effective_n_study)` BEFORE the gate | `loop.py:388-406` |
| Read fail-closed (LOCK-036) | `family_count_including(...)` raises `GeneratedManifestResetError` on a regressed counter → loop records a CRITICAL anomaly and **HALTS** (stage="halted") rather than gate against a stale/too-low floor | `loop.py:395-403`; `run_loop_cycle.py:242-247` |
| Post-gate increment | the family manifest is incremented AFTER the gate via `log_generated_trial.py` (`check=True`), so the next generated edge sees this one | `loop.py:438-444`; `run_loop_cycle.py:249-260` |

`loop.py` / `campaign_runner.py` are **NOT in this PR's diff** — the deflation is the prior LOCK-035/036 work and is correctly left untouched; `lib/afml/gates.py` is untouched (only how `n_study` is *sourced* changes). A generated edge's gate is strictly harder than a curated edge's. **PASS.**

## 2. Rate + cost limits bound the surface — PASS

| Control | Finding | Cite |
|---|---|---|
| ≤1 model call + ≤1 repair pass | `_try_generate` has exactly three `_call_model` SITES (338 initial; 341 parse-repair; 358 validation-repair) but they are **mutually exclusive**: 341 fires only if first parse returned None; 358 is guarded by `not repaired`, so once 341 fires (`repaired=True`) 358 is blocked. Max **2** calls/cycle (1 + 1 repair). | `hypothesis.py:338, 341, 358; repaired guard 355` |
| Repair is SYNTACTIC-only | the second-validation repair runs only when `outcome.repairable` (= every rejection `kind=="syntactic"`); a single substantive rejection makes the proposal terminal and is never fed back (anti-evasion) | `hypothesis.py:355`; `generated_hypothesis.py:280-288` (`repairable`) |
| Rolling rate limit checked BEFORE the model call | `recent = recent_admission_count(...); if recent >= cfg.max_admits_per_rolling_7d: ... return None` — the registry read + the `return None` precede the first `_call_model` (338), so a rate-limited cycle spends **$0** | `hypothesis.py:301-313` (rate check) precedes `338` (first call) |
| ≤1 admit/cycle structural | one generative attempt per `propose()`; `_try_generate` returns at most one `Hypothesis` | `hypothesis.py:243-246` |
| Every call cost-ledgered | both `_sharpen_mechanism` and `_call_model` route through `messages_create_with_fallback` (no raw `client.messages.create` anywhere in the two files) | `hypothesis.py:197, 460` |
| Limits are config DATA | `generate_every`, `max_admits_per_cycle`, `max_admits_per_rolling_7d`, `rolling_window_days`, `over_firing_max_fraction` all live in `config/generated_hypothesis.yaml` and load via `GeneratedHypothesisConfig.from_yaml` (conservative defaults on missing/corrupt file). None is a gate constant (LOCK-027 §7). | `config/generated_hypothesis.yaml:20, 26-28, 37`; `generated_hypothesis.py:312-335` |

**Observation (non-blocking):** in a *forced-cadence* cycle that generates nothing admissible while a runnable curated edge also exists, `propose()` may spend up to the 2 generative calls PLUS 1 curated-sharpen call (`_propose_curated`, `hypothesis.py:252`) = 3 cost-ledgered calls that cycle. This does NOT violate the generative bound (the "≤1 call + ≤1 repair" contract is scoped to `_try_generate`, which holds), every call is ledgered, and the curated-sharpen call is the pre-existing curated-only behaviour that would have happened anyway absent generation. Recorded as an observation, not a finding. **PASS.**

## 3. No new trading authority; paper-only; roster = HUMAN LOCK — PASS

| Control | Finding | Cite |
|---|---|---|
| Self-promote to `current_paper` ONLY | loop hardcodes `slot="current_paper"` and `initiated_by="research_loop"` | `loop.py:566, 571`; `run_loop_cycle.py:151-152` |
| `current_live` unreachable for the loop | `promote()` fails closed: `if slot=="current_live" and initiated_by not in _LIVE_GRANT_INITIATORS: raise`. `_LIVE_GRANT_INITIATORS = frozenset({"human"})` — `research_loop` (and `None`) are rejected | `promote.py:452-457; 423` |
| Roster/book membership = HUMAN LOCK | decision record **D4** binds adding any gate-passing generated edge to an H0/H1/H2/H3 roster to a HUMAN LOCK; "Discovery and paper validation are autonomous; roster curation is not." Conditions clause re-affirms it. | `GENERATIVE_HYPOTHESIS_2026-06-12.md:74-81, 126-127` |
| Zero-execution invariant | generated text reaches only `json.loads`, dataclass fields, markdown `write_text`, and the next prompt. No `eval`/`exec`/`os.system`/shell-`subprocess` sink in the generative code. The only model-authored string reaching a list-form subprocess argv (`log_generated_trial.py --edge-id`) is the `GEN-` id, regex-pinned by `GEN_ID_RE = ^GEN-[a-z0-9][a-z0-9-]{2,63}$` (no metacharacter possible) | `generated_hypothesis.py:88`; grep for broker/exec sinks in generative code → NONE (only docstring mentions) |
| No broker/live path reachable | no `tastytrade`/`alpaca`/order/execution import is reachable from `agents/research` generative seam (`run_loop_cycle.py` docstring asserts "no live-order / broker path is reachable from `agents/research`") | grep over `generated_hypothesis.py`, `hypothesis.py`, `run_loop_cycle.py` |

**PASS.** Invariant 3 (zero trading authority, manual §6.3 / LOCK-004) preserved; LOCK-030 paper-only ceiling preserved; live path remains behind reserved LOCK-029 + the human-grant allowlist.

## 4. Duplication / correlation control — PASS

The generative analogue of the live-correlation check: prevent the generated family from silently accumulating correlated/duplicate edges.

| Control | Finding | Cite |
|---|---|---|
| Column-level moratorium key | `occupied_column_keys` reserves `(dataset, trigger_column, op_direction)` — `_op_direction` collapses `>`/`>=`→`gt`, `<`/`<=`→`lt` | `generated_hypothesis.py:506-545` |
| Curated + cemetery + retest seeded | the agent passes `set(backlog) | set(cemetery_signal_ids)` as `ids`; curated/buried/retest ids resolve via `spec_for` | `hypothesis.py:316-318`; `generated_hypothesis.py:535-538` |
| LIVE generated siblings covered (adversarial-review fix) | the **entire** append-only generated registry is iterated (not just ids in `ids`), so a live generated sibling — absent from both the curated backlog and the cemetery skip set — still occupies its `(dataset,column,op-dir)`. Without this a fresh `GEN-` could reuse a live sibling's trigger and double-test it. | `generated_hypothesis.py:539-544` + docstring 524-533 |
| Buried/queued `GEN-` covered | seeding from the whole registry recovers a buried generated edge keyed only on its dead signal_id back to its real trigger (design-review finding #2) | `generated_hypothesis.py:530-533` |
| Enforced at admission | `validate_generated_proposal` rejects `key in occupied` as a **substantive** (terminal, non-repairable) `moratorium_overlap` | `generated_hypothesis.py:699-710` |

**PASS.** Two generated-family members cannot test the same `(dataset, column, op-direction)` — including against live siblings, buried/queued edges, and the active curated backlog. This is the structural guarantee that the self-proposing family does not accumulate duplicate/correlated exposure.

## 5. Coverage + reachability guard wasted / blind campaigns — PASS

| Control | Finding | Cite |
|---|---|---|
| OPEN-coverage-gap column rejected | admission re-checks coverage authoritatively over the proposal's actual universe via `windows_fully_covered`; `report.covered is False` → substantive `coverage_gap` reject ("a slot would be burned discovering it") | `generated_hypothesis.py:712-729` |
| Unreachable grid rejected (EDGE-01 lesson) | `_reachability_rejection`: if even the SMALLEST cell is beyond `stats.max` → substantive `unreachable_grid` (the 1.30-vs-1.230 / 70-vs-69.42 lesson) | `generated_hypothesis.py:480-487` |
| Over-firing grid rejected (EDGE-13 lesson) | if the MOST-SELECTIVE (largest) cell's estimated fire-fraction > `over_firing_max_fraction` (0.90, config) → substantive `over_firing_grid` (saturated/degenerate, ~every bar) | `generated_hypothesis.py:490-497`; `config/generated_hypothesis.yaml:37` |
| Inventory column must exist | dataset+column must be a runnable inventory column (syntactic `unknown_column`, never trusts the model) | `generated_hypothesis.py:647-656` |
| Reachability fail-safe direction | no `stats` (distribution un-materialised) → no reachability claim → do NOT reject on reachability (runtime power-based selection still governs); mirrors the coverage-UNKNOWN fail-safe at its own layer | `generated_hypothesis.py:473-474` |

**PASS.** A generated edge cannot burn a slot discovering data-blindness or fire on ~every bar; both EDGE-01/EDGE-13 lessons are generalized to generation time.

## 6. Off by default — PASS

| Control | Finding | Cite |
|---|---|---|
| Separate dedicated switch | `_generative_armed()` reads `HYPOTHESIS_GENERATIVE` only (env unset/anything-not-truthy → False); explicitly separate from `FABLE5_HYPOTHESIS` (model flag) and the loop `ENABLED` flag | `run_loop_cycle.py:279` |
| Inventory sampler bound only when armed | `inventory_fn=_make_inventory_fn() if _generative else None` — the lake-touching sampler is not even constructed when off | `run_loop_cycle.py:491` |
| Byte-identical when off | with `generative=False` (ctor default) the cadence counter is never bumped, no inventory sampled, no registry/backlog written, `EdgeSpec.generated` never set; `propose()` is byte-identical to the curated-only agent (regression-pinned in the suite) | `hypothesis.py:124, 233-234`; decision record D3 (`GENERATIVE_HYPOTHESIS_2026-06-12.md:59-67`) |

**PASS.** The entire generative surface is dormant until the operator explicitly arms it; rollback is `unset HYPOTHESIS_GENERATIVE` with no code change (decision record Rollback plan).

---

## Risk-cap checklist (adapted to a discovery PR)

- [✓] Multiplicity deflation activated, not inflated (item 1)
- [✓] Rate limit ≤3 admits/rolling-7d, checked before any model spend (item 2)
- [✓] ≤1 model call + ≤1 syntactic repair per generative attempt (item 2)
- [✓] Cost-ledgered via `messages_create_with_fallback`; limits are config DATA (item 2)
- [✓] Paper-only ceiling; `current_live` fails closed; roster = HUMAN LOCK (item 3)
- [✓] Zero trading authority / no broker reachable / no exec sink (item 3)
- [✓] Column-level duplication/correlation moratorium incl. live siblings (item 4)
- [✓] Coverage + reachability + over-firing admission guards (item 5)
- [✓] Off by default; byte-identical when disarmed (item 6)
- [✓] `lib/afml/gates.py` + four-metric thresholds untouched (LOCK-027 §7)

## Slippage check

- No slippage/cost assumption is stated, introduced, or altered by this PR. `config/costs.yaml` (LOCK-005) and the per-cell sim pricing are untouched. **Stated cost vs my modeled cost: N/A; slippage delta = 0.00.** A generated edge that reaches a campaign prices through the same unchanged CostModel as any curated edge; no frictionless backtest is introduced.

## Correlation table

| vs live sleeve | pairwise corr | flag |
|---|---|---|
| (none — `current_live` empty) | N/A | — |

**Highest pairwise correlation vs live sleeves: N/A (no live sleeves exist).** The generative duplication control (item 4) is the operative correlation guard for this PR and is enforced at the `(dataset, column, op-direction)` level against curated, buried, queued, AND live generated siblings.

## Regime conditioning

- **N/A for this PR.** This PR adds no sleeve spec and promotes nothing to paper; regime-state permits and drift-behaviour (pause/shrink/continue) are properties of a sleeve at its paper-promotion, not of the discovery generator. A generated edge that later reaches paper is still subject to the unchanged downstream regime/Risk-Agent wiring. Recorded as N/A, not a gap.

## Drift response (manual §10 Phase 12 Step 12.5)

- **N/A for this PR.** The Monitor-Agent thresholds (CUSUM / Page-Hinkley / SPRT, manual §6.2/§10) and the Risk-Agent auto-pause on a drift trip are runtime wiring not in this diff. This PR does not place anything into live paper trading; the Phase-12 auto-pause path is exercised at paper promotion, not at discovery. The fail-closed *generated-manifest* drift guard (a counter regression → CRITICAL anomaly + loop HALT, `loop.py:395-403`, LOCK-036) IS present and is the discovery-arm analogue of a drift trip. Recorded as N/A for the trading-drift sense, with the manifest-drift halt noted as present.

---

## Required fixes

**None.** No FAIL condition. No blocking finding. One non-blocking observation recorded under item 2 (forced-cadence cycle may spend up to 3 cost-ledgered calls — within bounds, all ledgered, and the curated-sharpen call is pre-existing behaviour).

## Summary line

- Worktree: `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-hyp-gen-049`
- PR: https://github.com/CharlesC63/optionsrr/pull/163
- Verdict: **PASS**
- Highest pairwise correlation vs live sleeves: **N/A (current_live is empty)**
- Slippage delta (stated − my model): **0.00 (no cost/slippage assumption touched; LOCK-005 intact)**
- Report: `/Users/charleslyding/Documents/Projects/optionsrr/optionsr_logs/board_reports/BOARD-risk-PR163.md`
