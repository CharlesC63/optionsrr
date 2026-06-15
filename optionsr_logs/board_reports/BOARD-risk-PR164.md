# Governance Board — Risk Reviewer Report — PR #164

- **PR:** [#164 — PR-GEN-HANDSHAKE-FIXES](https://github.com/CharlesC63/optionsrr/pull/164)
  — "column handshake + anthropic extra + durable rejection log (arms #163)"
- **Branch / HEAD:** `pr/gen-handshake-fixes` @ `b97bef2`
- **Worktree (read-only):** `/Users/charleslyding/Documents/Projects/optionsrr/worktrees/pr-gen-handshake-fixes`
- **Reviewer:** Group C Risk Reviewer (Opus, read-only)
- **Date:** 2026-06-15
- **Source of truth:** `docs/manual/OptionsRR_CLAUDE_MANUAL.md` §5, §6.3, §7, §10 Phase 12;
  `docs/architecture/three_groups.md`

## VERDICT: **PASS** (1 non-blocking NOTE)

This PR makes three research-loop changes (off-by-default generative mode follow-up to #163).
It adds **no** trading, sizing, broker, promotion, or registry logic. The merge-gate
risk surface (caps / slippage / correlation / regime / drift) is **N/A — nothing is sized
or promoted** — so this review focuses on the admission-surface and exposure-path risks the
parent prompt called out. All substantive guards survive; no new path to live/broker/sizing
was introduced.

---

## 1. Admission-surface risk (the load-bearing item)

The handshake (`canonicalize_trigger_column`, `generated_hypothesis.py:100`) strips a
proposal's **own** `"<dataset>."` prefix from `trigger_column`, so a model that restates
`dataset="cores", trigger_column="cores.gen_test_col"` now admits with the bare
`gen_test_col`. This makes MORE proposals admit. Verified it weakens **no** substantive guard:

- **Canonicalisation runs BEFORE every check.** `validate_generated_proposal`
  (`generated_hypothesis.py:647`) calls `proposal = canonicalize_trigger_column(proposal)`
  as its **first statement**, before id/collision, family, structure-allowlist,
  column-existence, op/grid, universe, mechanism, moratorium, coverage, and reachability.
  Every downstream check therefore sees the canonical (bare) proposal. ✓

- **Moratorium key is computed from the canonical bare column.** The collision key at
  `generated_hypothesis.py:751` is
  `(proposal.dataset, proposal.trigger_column, _op_direction(proposal.trigger_op))` —
  evaluated AFTER canonicalisation. The `occupied` set
  (`occupied_column_keys`, `:544`) stores the SAME shape from both curated `EDGE_SPECS`
  (`:571`) and the full generated registry (`:577`), all bare. Therefore a dataset-prefixed
  restatement of an already-occupied trigger canonicalises to the bare column, produces the
  **identical** key, and **collides** (`moratorium_overlap`). It does **NOT** become a new,
  distinct generated-family test. ✓ (Confirmed by `test_validate_admits_dataset_prefixed_trigger_column`
  + `occupied_column_keys` symmetry.)

- **Mismatched prefix still rejects.** `canonicalize_trigger_column` strips ONLY the
  proposal's own `"<dataset>."` prefix (`:119`). A foreign prefix
  (`"hvs.gen_test_col"` on `dataset="cores"`) is left untouched →
  `inventory.get` returns `None` → `unknown_column` (syntactic) →
  `inv_col is None` short-circuits the moratorium/coverage/reachability block (`:749`) →
  proposal rejects. ✓ (`test_validate_rejects_mismatched_dataset_prefix`,
  `test_canonicalize_leaves_mismatched_prefix_untouched`.)

- **Stripping to empty is refused** (`:121` `if bare:`), leaving the existence check to reject. ✓

- **All other substantive guards run on the canonical proposal:**
  - coverage check — `windows_fully_covered` (`:764`) ✓
  - reachability / over-firing oracle — `_reachability_rejection` (`:783`) ✓
  - mechanism-quality — `_mechanism_rejection` (`:743`) ✓
  - edge-id collision — `:659` (`edge_id in existing_ids`) ✓
  - rate limits — see §2 below ✓

- **Repair-pass hint is a one-shot SYNTACTIC repair only.** The new `unknown_column`
  feedback (`:688`) names valid bare columns; it is consumed only on the single syntactic
  repair pass (`hypothesis.py:363`, `if not outcome.ok and outcome.repairable and not repaired`).
  Substantive rejections remain **TERMINAL** — never fed back to the model
  (`hypothesis.py:287-290`), preserving the "do not teach evasion" property. ✓

**Result:** the admission surface widens by exactly one benign case (a real column the model
mislabelled with its own dataset prefix). It cannot smuggle a buried/retest/live-occupied
trigger past the moratorium, a data-blind column past coverage, or an over-firing column
past reachability.

## 2. Multiplicity integrity (LOCK-035 / LOCK-036)

- **`gates.py` is NOT in the diff** (`git diff --name-only origin/main...HEAD` →
  pyproject, run_loop_cycle, generated_hypothesis, hypothesis, test, uv.lock only).
  The deflated four-metric gate constants are untouched. ✓
- **No multiplicity config touched** (`config/generated_multiplicity*` not in diff). ✓
- **Deflation still bites on admitted edges.** `proposal_to_edge_spec` sets
  `generated=True` **unconditionally** (`generated_hypothesis.py:828`); per the project
  flow that flag rides EdgeSpec → `hypothesis.params` → campaign → loop and activates the
  LOCK-035/036 generated-family `n_study` deflation. Admitting via the handshake does NOT
  bypass the deflated gate — a handshake-admitted edge is still `generated=True` and still
  faces the deflated `n_study`. ✓
- **Rate limits intact.** `_try_generate` checks the rolling-7d limit
  (`recent_admission_count >= cfg.max_admits_per_rolling_7d`) BEFORE the model call
  (`hypothesis.py:305-314`) against the durable registry, and admits at most one per cycle
  (single return path). The handshake changes neither. ✓

## 3. No broker / live exposure

- **No promote / current_live / broker / sizing references** in either generative source
  file (`grep` for `current_live|promote|tastytrade|alpaca|*_order|position_size|kelly` →
  NONE). The only legal interface to live is `models/registry.yaml` via `scripts/promote.py`
  (Devs-only; `three_groups.md:23`, manual §7.1), and this PR touches neither. ✓
- **`anthropic` extra is a research-loop LLM client only** (`pyproject.toml` `[research]`
  extra, optional, not in core deps). It carries **no trading authority** — it is the
  hypothesis/board LLM client. ✓
- **No broker / data-vendor SDK pulled.** anthropic's transitive deps in `uv.lock` are
  `anyio, distro, docstring-parser, httpx, jiter, pydantic, sniffio, typing-extensions` —
  no tastytrade, no Alpaca, no ORATS/Massive. ✓
- **httpx pin unchanged.** `pyproject.toml` retains `httpx>=0.27,<0.28` (`:33`); the diff
  shows no `+/-` to that pin. anthropic 0.109.1 resolves under the existing cap (the
  `{ name = "httpx" }` line in the lock diff is anthropic's dependency *reference*, not a
  new resolved version). ✓ Note: this avoids the tastytrade-12.x httpx>=0.28.1 conflict
  documented in the manifest (LOCK-028 broker isolation preserved).

## 4. Audit-log risk (durable rejection log — observability only)

- **Never crashes the cycle.** `ClaudeHypothesisAgent._persist_rejection`
  (`hypothesis.py:399-416`) wraps `append_rejected_proposal` in
  `try/except Exception: pass` ("never crash the cycle on an audit-log write failure"). ✓
- **Redacts secrets.** `append_rejected_proposal` (`generated_hypothesis.py:220`) runs the
  full record through `optionsr.lib.activity_log.redact` before writing. The redactor
  recurses dicts/lists and value-scrubs every string for secret-shaped substrings
  (`sk-`, `Bearer`, `token=`, `AKIA`, …) even under non-secret keys like `raw`
  (`activity_log.py:156-181`). Verified by
  `test_append_rejected_proposal_is_append_only_and_redacts` (an `sk-ant-...` value in
  `raw` is scrubbed). ✓
- **Durable & append-only.** O_APPEND + `flock(LOCK_EX)` + `fsync`
  (`generated_hypothesis.py:226-233`); one JSON line per record, never mutated. Mirrors the
  activity-log durability model. ✓
- **Inert when off.** `_persist_rejection` returns immediately if `_rejection_log_path is
  None` (`hypothesis.py:399`), and the whole generative path runs only when
  `HYPOTHESIS_GENERATIVE` is set (`run_loop_cycle.py:283,485`). Off-by-default switch-off
  byte-identical behaviour is preserved. ✓ (`test_agent_rejection_log_inert_when_unwired`.)

## 5. Capacity / correlation

- **N/A by construction.** This PR promotes no edge and sizes nothing. Live-sleeve
  return-correlation (the usual Risk Reviewer check, manual §6.3) does not apply — there is
  no candidate sleeve OOF series to correlate.
- **No new auto-promote / auto-size path.** Confirmed: the generative source reaches neither
  `promote.py`, `current_live`, the Risk Agent's sizing/fractional-Kelly (manual §5.10 /
  §7), nor any broker adapter. Admitted generated edges enter the RESEARCH backlog and still
  face the full deterministic gate + the three-Opus Board before any promotion. ✓

---

## NOTE (non-blocking)

- The durable rejection log `optionsr_logs/research/generated_rejections.jsonl` truncates
  `raw` to 8000 chars and `detail` to 2000 (`generated_hypothesis.py:217-219`) — appropriate
  bounding. As an append-only committed artifact it grows unboundedly across cycles; this is
  consistent with the existing trial-manifest / evidence-branch model and is observability
  only, but a future housekeeping/rotation policy would be reasonable. No action required for
  this PR.

## Cited findings summary

| Check | Result | Cite |
|---|---|---|
| Canonicalisation before all guards | ✓ | `generated_hypothesis.py:647` |
| Moratorium key from bare column; prefixed restatement collides | ✓ | `:751`, `:544`, `:571`, `:577` |
| Mismatched prefix still rejects | ✓ | `:119`, `:686`, `:749` |
| Coverage / reachability / mechanism / id-collision intact | ✓ | `:743`, `:764`, `:783`, `:659` |
| Rate limit ≤3/7d (pre-call) + ≤1/cycle | ✓ | `hypothesis.py:305-314` |
| `gates.py` / multiplicity config untouched; deflation still bites | ✓ | diff name-list; `generated_hypothesis.py:828` |
| No promote / current_live / broker / sizing path | ✓ | grep NONE; `three_groups.md:23`; manual §7.1 |
| anthropic extra: no broker/vendor SDK; httpx pin 0.27.2 unchanged | ✓ | `uv.lock` anthropic deps; `pyproject.toml:33` |
| Rejection log: swallows errors / redacts / durable / inert when off | ✓ | `hypothesis.py:399-416`; `generated_hypothesis.py:220-233`; `activity_log.py:156` |

**Highest pairwise correlation against live sleeves:** N/A (nothing sized/promoted; no
candidate OOF series).
**Slippage delta (stated − modeled):** N/A (no cost model / backtest in this PR).

---

**Risk Reviewer verdict: PASS.** One of three Board roles; merge still requires PASS from
Auditor and Tester.
