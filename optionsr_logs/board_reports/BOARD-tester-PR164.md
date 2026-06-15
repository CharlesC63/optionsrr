# Group C Governance Board — TESTER report — PR #164

**Verdict: PASS**

- **PR:** #164 — `pr/gen-handshake-fixes` ("arm generative hypothesis mode — handshake, anthropic extra, rejection log", PR-GEN-HANDSHAKE-FIXES)
- **Commit SHA tested:** `b97bef2fdd048abbca9ec69989086ac584fdffe8` (PR HEAD)
- **Parent:** `da8fda4` (Merge #163, `pr/hyp-gen-049`)
- **Worktree:** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-gen-handshake-fixes`
- **Reviewer:** Tester (read-only; no source edits, no push, no merge)
- **Date:** 2026-06-15

---

## Scope note (LOCK-027 / LOCK-006)

This PR touches the **research-loop generative hypothesis path** (`agents/research/**`,
Devs-Runtime lane). It does **not** promote a sleeve and does **not** alter `lib/afml/gates.py`
or any of the four ship-rule metric constants (AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95,
post-cost Sharpe > 1.0). The four-metric ship rule is therefore **not the gating artifact here** —
there is no model to re-train. The PR's own verification claim is the gate: hermetic test counts,
lint/type/import contracts, and the locked-environment integrity (`httpx` held, `anthropic` extra).
This report reproduces that claim independently on a clean PR-HEAD checkout. The gate constants
were confirmed untouched (gates.py not in the diff; the new test module asserts no `0.95 / 0.04 / 0.55`
literal appears in it).

## Environment fingerprint

- Python: **3.12.12** (`.venv/bin/python`)
- uv: **0.11.8**
- Source resolved via `PYTHONPATH=src` (src layout). `--no-sync` used throughout (the
  pre-synced dev-extra `.venv`, not the author's environment).
- `uv lock --locked` → **Resolved 171 packages** (no drift; lockfile consistent with pyproject).
- No author `.venv` / `mlruns/` / `data/` cache reused; checks run against the worktree at PR HEAD.

## Reproduced claims (PR-claimed vs reproduced)

| Check | PR claim | Reproduced | Match |
|---|---|---|---|
| `pytest tests/agents/research/test_generated_hypothesis.py -q` | 62 passed (13 new) | **62 passed** in 3.39s | ✅ |
| `pytest tests/agents/research -q` | 365 passed / 2 skipped | **365 passed, 2 skipped** in 18.63s | ✅ |
| `pytest tests/scripts/test_run_loop_cycle.py -q` (PYTHONPATH=src) | 17 passed | **17 passed** in 0.19s | ✅ |
| `ruff check <4 changed files>` | clean | **All checks passed!** | ✅ |
| `ruff format --check <4 changed files>` | clean | **4 files already formatted** | ✅ |
| `lint-imports` (PYTHONPATH=src) | 7 kept / 0 broken | **Contracts: 7 kept, 0 broken** (291 files, 451 deps) | ✅ |
| `mypy --strict src/optionsr/contracts.py` | clean | **Success: no issues found in 1 source file** | ✅ |
| `httpx` in uv.lock | 0.27.2 (held) | **httpx 0.27.2** | ✅ |
| `anthropic` in uv.lock | 0.109.x present | **anthropic 0.109.1**, under `research` extra `>=0.40,<1.0` | ✅ |

The 13 new tests (62 = 49 prior + 13) cover the three fixes:
items 1(a)/1(b)/1 handshake (`test_canonicalize_*`, `test_validate_admits_dataset_prefixed_trigger_column`,
`test_validate_rejects_mismatched_dataset_prefix`, `test_unknown_column_feedback_lists_valid_columns`,
`test_generation_prompt_instructs_bare_column`, `test_agent_admits_dataset_prefixed_proposal_with_bare_column`)
and item 3 durable rejection log (`test_append_rejected_proposal_*`, `test_agent_persists_*`,
`test_agent_rejection_log_inert_when_unwired`).

## New-behavior spot-check (not trusting green dots)

Read the test bodies and independently exercised both new paths on **real (non-stub) code**:

**Item 1 — column handshake** (`canonicalize_trigger_column`, generated_hypothesis.py:437-460;
called at validate line 647):
- `validate_generated_proposal(trigger_column="cores.gen_test_col")` → `ok=True`, admitted
  `EdgeSpec.trigger_column == "gen_test_col"` (BARE) — the runner resolves the real lake column.
- A **mismatched** prefix `"hvs.gen_test_col"` on `dataset="cores"` is left untouched and still
  rejects `unknown_column` (syntactic). Only the proposal's own-dataset prefix is stripped — the
  safety boundary holds; this cannot be used to reach a column outside the inventory.
- End-to-end `agent.propose` with a dataset-qualified column writes the bare column to params,
  registry, and backlog (no `cores.cores.gen_test_col` double-prefix echo).

**Item 3 — durable rejected-proposal log** (`append_rejected_proposal`, generated_hypothesis.py:978-1035;
wired via `ClaudeHypothesisAgent._persist_rejection`, hypothesis.py):
- Two real `append_rejected_proposal` calls produced two append-only JSONL lines in correlation-id
  order; the full parsed proposal payload is preserved (`proposal.trigger_column == "gen_test_col"`).
- A secret-shaped value (`sk-ant-secret-value-123456`) in the raw model text is **redacted** before
  the write (reuses `optionsr.lib.activity_log.redact`).
- A malformed-JSON rejection persists the `raw` text but carries **no** `proposal` key (never parsed).
- The agent path: substantive rejection (mechanism echo) and malformed JSON both land a durable line;
  inert when `rejection_log_path` is unwired (switch-off byte-identical regression preserved). The
  write uses `O_APPEND` + `flock` + `fsync` and a `try/except` that never crashes the cycle.

## Locked-environment integrity

- `anthropic` is an **optional** extra (`[project.optional-dependencies].research = ["anthropic>=0.40,<1.0"]`),
  not a hard dependency — the hermetic suites stub the client, so the loop stays runnable without it.
- `httpx>=0.27,<0.28` is the **data-stack** pin (pyproject core deps); the lock holds it at **0.27.2**.
  tastytrade 12.x (which forces httpx>=0.28.1) is deliberately NOT a resolved lock dependency
  (lazy-imported in the execution/verify env only), so the anthropic extra resolving under the cap
  does not perturb the broker pin. New lock entries pulled by anthropic (distro 1.9.0,
  docstring-parser 0.18.0, jiter 0.15.0) are benign transitive deps under the httpx cap.

## Three-group invariants

- `lint-imports` 7/7 KEPT: three-groups isolation, sleeve independence, signal→strategy direction,
  pipeline layer isolation, S_FLOW_meta-only pipeline import, labels-writer internal, dashboard read-only.
- Diff is confined to `agents/research/**` + `scripts/research/` + the test module + `pyproject.toml`/`uv.lock`.
  No edit to `lib/afml/gates.py`, `contracts.py`, `models/registry.yaml`, or any sleeve/signal/indicator.
- Zero trading authority unchanged (LOCK-004 / Invariant 3): the new code paths take model-authored
  text only into `json.loads`, dataclass fields, and `write_text` audit trails — never an
  eval/exec/os.system/shell sink. Confirmed by `test_generated_text_is_never_executed` and
  `test_metachar_edge_id_is_rejected_before_any_subprocess`, which I re-ran green.

## Tolerance check

All reproduced counts/values are **exact matches** to the PR claim (test counts identical; lockfile
versions identical to the byte). No 1e-4-class numeric metric is in play for this PR (no model
re-train). **Tolerance: PASS.**

## Determinism

All suites are hermetic (stub Anthropic client, injected lake/system stat seams, `tmp_path`,
fixed `now_fn`). Reran the generative suite and the two new behaviors independently — identical
results. No non-determinism observed.

## Notes

- The prompt flagged `tests/scripts/test_compute_ship_metrics.py` (cited as 5 items) as a possible
  local editable-install artifact. On this checkout that file ran **7 passed in 45.97s** — no failure
  to discount. Moot for this PR (not in the diff).
- All commands run with `--no-sync` against the pre-synced dev-extra `.venv`; no author cache reused.

## Largest absolute delta vs PR claim

**0** — every reproduced count and lockfile version matched the PR's stated verification exactly.

---

**Run log:** local — commands and outputs captured in this Board review session (worktree
`/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-gen-handshake-fixes`, HEAD `b97bef2`).

**TESTER verdict: PASS.**
