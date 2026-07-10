# PR-CLEAN-003 — Unblock main CI: prune manifest orphans + gate parked test files

**Branch:** `pr/clean-003-manifest-orphans` (worktree
`~/Documents/Projects/optionsrr-worktrees/clean-003`, cut from `main@b9ceac3`)
**Authority:** hygiene follow-up to two already-ratified retirements — the
PR-CLEAN-002 / PR #180 strategy_005 park (root sweep; `strategy_005_vrp_ic_index`
package + `scripts/strategy_005/` removed from the tree while their manifest
entries and test consumers remained) and the D56 / PR-DOC-002 LOCK-043 retirement
edits (which changed the two LOCK-043 files' bytes after their hashes were pinned).
This PR records those already-landed states; it makes no new decision. Built per
the operator's PR-CLEAN-003 dispatch (2026-07-09, failure inventory verified
17:22 EDT against PR #195 CI runs 28996014308/28996014309).
**No commits made** — operator commits at terminal (D55).

## Contract — no runtime behavior change

Two files, zero runtime surface:

| Path | What |
|---|---|
| `optionsr_logs/decisions/lock_manifest.txt` | −23 entries whose disk paths no longer exist (17 strategy_005 code files under `../../src/…/strategy_005_vrp_ic_index/` + `../../scripts/strategy_005/`, 6 `../strategy_005/lock_018_rerun/` audit artifacts); 2 LOCK-043 hashes refreshed to current disk state (`355bbd…→cb0260…`, `9af5a5…→52f757…`, disk re-verified immediately before the edit). No entries added; remaining 132 lines byte-identical and order-preserved. |
| `conftest.py` | module-level `collect_ignore_glob` gating the 16 test files whose imports break on the parked package (list lifted verbatim from CI run 28996014308 and re-verified locally: exactly 16). Gated, not deleted — a future strategy revival PR restores them by removing entries. Existing `_assert_interpreter()` untouched. |

Notes recorded during execution:
- No bare-directory manifest entry for `strategy_005_vrp_ic_index` exists
  (grep for the un-suffixed path returned nothing), so the 23 file entries are
  the complete orphan set.
- Pre-edit full-manifest sweep confirmed the failure inventory is EXACTLY the
  23 MISSING + 2 HASH_MISMATCH — no other entry is missing or drifted.
- Manifest out-of-tree reference census (operator stop-condition 5): besides
  67 decisions-local files, entries reference `../../feature_registry/**` (38),
  `../audits/**` (13), `../memos/**` (9), `../verdicts/**` (4), `../policies/**`
  (1) — all verify clean and none were touched.
- Wave β untouched: no file under `src/optionsr/agents/broker/**`, no
  `.github/CODEOWNERS`, no `forbidden_imports.yaml`, no `pyproject.toml`.

## Why this fixes both required checks

- **lock_integrity**: red purely on the 23 dangling paths + 2 stale hashes; the
  post-edit manifest verifies `manifest OK` with every `LOCK-*.md` still covered.
- **pytest**: CI's bare `uv run pytest --tb=short -q` died at COLLECTION (exit 2)
  on the 16 import-broken files — a failure mode markers cannot gate because it
  happens at import time. `collect_ignore_glob` removes them from collection;
  the remaining strategy_005 runtime tests are fixture-gated and auto-skip on CI
  (which is why CI was green at PR #180 despite the park).

## Verification (exact operator block, run from the worktree root)

```
=== 1. Manifest self-consistency
manifest OK

=== 2. Every LOCK-*.md is covered
(no UNCOVERED lines)

=== 3. pytest collection is clean
3562 tests collected in 7.96s        (zero ERROR lines)

=== 4. Focused broker tests still green
247 passed in 6.96s
```

On the broker-test expectation: this branch is cut from `main@b9ceac3`, which
does not yet contain the Wave β modules, so the broker suite here is the 247
pre-existing tests — all green. The 313 (L3) / 296 (L6) counts live on
`pr/l3-risk-001` / `pr/l6-monitor-001`, which this PR does not touch; once those
merge over this fix, main's broker suite lands at 313 + 49 new L6 tests.

## Operator follow-ups (not in this PR)

- After merge, re-run CI on #195/#196 (both are BEHIND main; update branch or
  rebase to pick up this fix so the required checks can go green without bypass).
- The 16 gated files + the 5 `tests/scripts/test_compute_ship_metrics.py` local
  failures remain the (c)-bucket triage item from the 2026-07-09 scoping note.
