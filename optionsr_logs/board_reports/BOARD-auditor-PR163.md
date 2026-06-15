# Board Report — Auditor (Group C) — PR #163 (PR-HYP-GEN-049, HARDENED)

- **Worktree (read-only):** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-hyp-gen-049`
- **PR:** https://github.com/CharlesC63/optionsrr/pull/163 (`pr/hyp-gen-049` → `main`)
- **Diff under review:** `main...HEAD` — 4 commits (ad3c227, d155e0e, bae9c51, 874e899); +2761/−6 across 10 files
- **Reviewer:** Auditor (Opus), AFML methodology + three-group invariants
- **Date:** 2026-06-15

## Verdict: **PASS**

Every check below was walked line-by-line; none skipped. The PR activates the autonomous
discovery arm (`ClaudeHypothesisAgent` may ORIGINATE edge specs), OFF by default, and adds NO
judging change beyond the already-shipped LOCK-035/036 generated-family deflation, which it
activates merely by setting `EdgeSpec.generated=True`. Two non-blocking notes (N1, N2).

---

## Per-item findings (file:line evidence)

### 1 — `lib/afml/gates.py` and `lib/afml/**` are UNTOUCHED ✓

- `git diff --name-only main...HEAD` lists exactly 10 files; NONE is under `src/optionsr/lib/`.
  An explicit `grep 'lib/afml'` over the name-only diff returns NONE.
- The only judging change is the effective `n_study` sourcing, which already shipped in
  LOCK-035 (#161) / LOCK-036 (#162). This PR activates it by carrying `generated=True` through
  `hypothesis.params` (`hypothesis.py:93-94`) into the campaign runner and loop. `EdgeSpec.generated`
  itself is a pre-existing field (`edge_backlog.py:180`, NOT in this diff).
- The loop's `gate_fn` is left at its default `evaluate_gate` — `run_loop_cycle.py:530` documents
  "gate_fn defaults to evaluate_gate (lib/afml; no hand-rolled literals)"; no override is wired.
- No gate function or constant is changed anywhere in the diff.

### 2 — §7 no-hand-rolled-literals tripwire ✓

A diff-wide grep for the four ship-rule literals (`0.95` / `0.04` / `0.55` / Sharpe `1.0`) finds them
ONLY in the allowed places:
- The decision record's verbatim no-change boundary sentence
  (`GENERATIVE_HYPOTHESIS_2026-06-12.md:15`).
- The same boundary sentence quoted as a comment in `config/generated_hypothesis.yaml:5-6`
  ("...live ONLY in lib/afml/gates.py and are NOT touched here (LOCK-027 section 7)") — a no-change
  declaration, not a hand-rolled threshold.
- A test docstring asserting their ABSENCE (`test_generated_hypothesis.py`: "No gate threshold
  literal (0.95 / 0.04 / 0.55) appears here — gates.py is...").

The other numeric literals in changed SOURCE are NOT ship-rule thresholds:
- `s.quantile(0.95)` / p5/p50/p95 percentile knots (`run_loop_cycle.py:310`,
  `generated_hypothesis.py:438,447-448`) — distribution percentiles for the reachability oracle.
- `over_firing_max_fraction: 0.90` (`generated_hypothesis.yaml:37`, `generated_hypothesis.py:310`) —
  a firing-rate POLICY datum, the first such convention in the repo, anchored to the percentile
  sidecar (config DATA, not a gate constant).
- `trigger_threshold_grid=[0.55, 0.6, 0.65]` and fixture `auc: 0.4` in tests — trigger thresholds /
  a deliberately-failing fixture, not ship-rule constants.

§7 tripwire stays green.

### 3 — Decision-record ratification (D1–D4 match implementation) ✓

`optionsr_logs/decisions/GENERATIVE_HYPOTHESIS_2026-06-12.md` read in full; each decision matches:
- **D1 (operator authority, never silent default):** `_generative_armed()` keys off
  `HYPOTHESIS_GENERATIVE` only (`run_loop_cycle.py:272-279`), separate from the loop `ENABLED` flag
  and the `FABLE5_HYPOTHESIS` model flag. Wired at `run_loop_cycle.py:485,490-491`.
- **D2 (rate/cost limits as config DATA):** `max_admits_per_cycle: 1`,
  `max_admits_per_rolling_7d: 3`, `rolling_window_days: 7`, `generate_every: 5` all live in
  `config/generated_hypothesis.yaml:20,26-28` and `GeneratedHypothesisConfig`
  (`generated_hypothesis.py:302-305`). Rolling limit is checked BEFORE the model call
  (`hypothesis.py:304-313`); ≤1 admit/cycle is structural (one `_call_model` per `_try_generate`).
  Single SYNTACTIC-only repair pass (`hypothesis.py:355-370`); substantive rejections are TERMINAL
  via `ValidationOutcome.repairable` (`generated_hypothesis.py:280-288`).
- **D3 (off-by-default; inert/byte-identical until armed):** `generative=False` default
  (`hypothesis.py:124`); `propose()` touches the cadence counter only inside
  `if self._generative` (`hypothesis.py:234-237`). `test_switch_off_is_curated_only_and_touches_nothing`
  pins this.
- **D4 (paper promotion autonomous; roster/book a HUMAN LOCK):** the loop self-promotes to
  `current_paper` only via `initiated_by="research_loop"` (`run_loop_cycle.py:152,156-176`);
  `current_live` is unreachable. No roster/book mutation exists anywhere in the diff (no
  `models/registry.yaml`, no sleeve roster touch).
- Correctly NOT a LOCK file: `lock_integrity.yml:3-4,59-60` globs `LOCK-*.md` ONLY; the record's
  filename has no `LOCK-` prefix, so `lock_manifest.txt` need not (and does not) pin it
  (`grep -c GENERATIVE lock_manifest.txt` → 0). No manifest re-pin required.

### 4 — Zero trading authority (Invariant 3 / LOCK-004) + S7-V5 no-execution ✓

- Diff-wide grep for `eval(` / `exec(` / `os.system` / `compile(` / `__import__` /
  `subprocess.Popen` / `shell=True` in changed SOURCE returns ONLY docstrings describing the
  invariant and the `GEN_ID_RE` / `_ECHO_TEMPLATE_RE` regex literals — no live sink.
- Model output is traced to data sinks only: `json.loads` (`generated_hypothesis.py:366` via
  `_parse`), dataclass fields (`GeneratedEdgeProposal`, `EdgeSpec`), markdown/json `write_text`
  (`append_edge_backlog`, `append_generated_registry`, `_bump_cadence`), and the next prompt
  (`_repair_prompt`, `hypothesis.py:472-478`).
- The ONE model-authored value reaching a subprocess argv is `--edge-id` in
  `log_generated_trial.py` (`run_loop_cycle.py:249-267`) — list-form argv (no shell), and the id is
  `GEN_ID_RE`-pinned `^GEN-[a-z0-9][a-z0-9-]{2,63}$` (`generated_hypothesis.py:88`), enforced at
  admission (`generated_hypothesis.py:613`). Defense-in-depth proven by
  `test_metachar_edge_id_is_rejected_before_any_subprocess` (rejects `GEN-a;rm`, `GEN-$(x)`,
  `GEN-../etc`, etc.).
- `test_generated_text_is_never_executed` injects a real `__import__('os').system('touch …'); rm -rf /`
  payload into the mechanism free-text, admits it as DATA, and asserts the sentinel never appears and
  `os.system` is never called with it — S7-V5 PROVEN, not merely asserted.

### 5 — Three-group invariants ✓

- import-linter passes: `uv run python -m importlinter.cli lint` → EXIT=0, no contract violation.
  (The `lint-imports` console-script wrapper errored on package-path resolution in the worktree env;
  the module CLI is authoritative and green.)
- No illegal cross-group imports: `generated_hypothesis.py` imports only from
  `agents/research/**` (`data_coverage`, `edge_backlog`); `hypothesis.py` imports
  `agents/research/**` plus the shared platform seam `optionsr.lib.activity_log` (logging, legal).
  No broker/live/execution/`tastytrade`/`alpaca`/`ib_async` import in any changed file.
- All 10 changed files are within the Devs-Runtime lane: `agents/research/**` (4),
  `scripts/research/**` (2), `config/**` (1), `tests/**` (1), `docs`/`PROGRESS.md` (1),
  `optionsr_logs/decisions/**` (1). No `lib/afml/`, `contracts.py`, `models/registry.yaml`,
  `infra/**`, sleeves/signals/indicators, or `LOCK-*.md`.

### 6 — Coverage / cemetery / multiplicity methodology ✓

- **Cemetery + retest column-level moratorium (incl. LIVE generated edges):**
  `occupied_column_keys` (`generated_hypothesis.py:511-545`) unions (a) curated/cemetery/retest ids
  resolved via `spec_for`, and (b) EVERY admitted generated-registry entry — LIVE or buried — keyed
  on `(dataset, trigger_column, op_direction)`. The validator rejects an overlap as a SUBSTANTIVE
  `moratorium_overlap` (`generated_hypothesis.py:700-710`). The agent seeds `occupied` from
  `backlog ∪ cemetery_signal_ids` plus the full durable registry
  (`hypothesis.py:316-318`). Covered by `test_live_generated_column_blocks_fresh_gen_id`,
  `test_buried_generated_column_blocks_fresh_gen_id`, `test_agent_rejects_duplicate_of_live_generated_edge`.
- **Admission-time coverage check:** `windows_fully_covered(...)` over the proposal's actual
  universe + discovery/OOS windows; an OPEN gap is a SUBSTANTIVE `coverage_gap` reject
  (`generated_hypothesis.py:712-729`). Covered by `test_reject_coverage_gap_is_substantive`.
- **`generated=True` → LOCK-035/036 family deflation:** an admitted spec carries `generated=True`
  (`generated_hypothesis.py:777`), flattened into `hypothesis.params["generated"]`
  (`hypothesis.py:93-94`); the loop's generated-family seams (`run_loop_cycle.py:216-269,526-527`)
  are guarded on `campaign.generated` and target the SEPARATE `generated_trial_manifest.json`
  (LOCK-036), fail-closed via `repo_root`. `test_generated_edge_gate_uses_deflated_family_n_study`
  proves end-to-end that the generated edge's gate sees the deflated family floor (`seen == [50]`).

## Process / hygiene

- ✓ Research-agents test suite green on the worktree: **352 passed, 2 skipped** (`uv run pytest
  tests/agents/research/ -q`).
- ✓ Provenance additions in `board.py:129+` and `reports.py:265+` are conditional on
  `generated`/`campaign.generated`, so every curated auto-promo record and report stays
  byte-identical (and HASHLOG-stable).
- ✓ Registry/backlog/cadence writers use atomic `tempfile`+`os.replace` (durable, no torn writes);
  `read_generated_registry` is fail-safe on a missing/corrupt registry.

## Notes (non-blocking)

- **N1 — `lint-imports` console-script env quirk.** The packaged `lint-imports` entry point reported
  "Could not find package 'optionsr'" in this read-only worktree (uv env not resolving the src
  package via that wrapper). The import contracts themselves PASS via
  `python -m importlinter.cli lint` (EXIT=0). Tooling/env artifact only; no contract violation.
- **N2 — Corrupt-registry rolling counter.** `read_generated_registry` returns `[]` on a corrupt
  registry (`generated_hypothesis.py:799-804`), so the rolling rate limit would count zero that
  cycle. This is the same conservative-toward-admission fail-safe the code documents; bounded
  because ≤1 admit/cycle still holds and the registry is rewritten on the next append. Acceptable as
  designed; flagged for record fidelity.

## Required fixes

None. PASS.
