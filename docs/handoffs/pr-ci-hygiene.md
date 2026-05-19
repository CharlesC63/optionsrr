# pr-ci-hygiene — Add pytest as required CI check + interpreter assertion

> **Inheritance.** Issue #23 surfaced two coupled gaps after the
> Phase-8 audit: (a) the test suite is not part of any required CI
> check — every `*.yml` under `.github/workflows/` is a structural
> validator, none invoke `pytest`; (b) Apple Framework Python 3.14
> repeatedly shadowed `uv`'s managed 3.12 mid-session, producing
> inflated test counts in PROGRESS.md across PR-G..PR-L.  This PR
> closes both with a single workflow file + a root-`conftest.py`
> interpreter assertion.  No other scope.
>
> **Lands BEFORE PR-N** per Issue #23's "Proposed fix" preamble.
> PR-N then becomes the first non-trivial change the new pytest
> workflow exercises against the SOFT-MODE wiring.

## 0. Pre-flight (Claude Code: run these first)

```
git checkout main && git pull origin main
git log --oneline -1   # expect: bdde144 (PR-M) or newer
uv run pytest -q       # expect: 607 passed, 7 skipped (PR-M baseline)
```

If pytest fails on `ModuleNotFoundError: No module named 'vcr'`
(post-merge venv corruption — the exact phenomenon this PR is meant
to make loud later), run:

```
rm -rf .venv && uv sync --extra dev && xattr -dr com.apple.quarantine .venv
uv run pytest -q
```

If 607 ≠ baseline, **stop and ping** — something landed between
PR-M and this PR's kickoff that needs review.

## 1. Branch + scope

- Branch: `feat/ci-hygiene` (flat).
- Forked from `main` at PR-M's squash commit (`bdde144`) or later.
- **Closes Issue #23.**
- Three-part scope; **nothing else**:
  1. New `.github/workflows/pytest.yml` workflow that runs the full
     test suite on every PR + push to `main`.
  2. Root `conftest.py` (new) that asserts the active interpreter
     is Python 3.12.x at pytest collection time.  Local AND CI
     coverage of the shadowing failure mode.
  3. One-paragraph patch to `docs/design/phase8.md` §11
     reconciling the "no-op via path filter" promise with §2.5/§9.3
     reality.  Reference PR-M's stub commit `6442821` as the
     bridge pattern.

**Explicit non-goals** (any PR with this scope should refuse to do
these): no `scripts/compute_ship_metrics.py` changes; no
`.github/workflows/ship-rule.yml` edits (SOFT-MODE is PR-N's job);
no new tests beyond the conftest assertion-as-import-time-check;
no Pydantic model changes; no `pyproject.toml` `requires-python`
edits.

## 2. Files this PR touches

```
.github/workflows/pytest.yml       # NEW — 8th required check
conftest.py                        # NEW — root, interpreter assertion (~35 LOC)
docs/design/phase8.md              # MOD — one-paragraph §11 amendment only
PROGRESS.md                        # MOD — this PR's entry
```

**Untouched** (do not edit, do not reorder, do not add fields to):

- `pyproject.toml` — `requires-python = ">=3.12,<3.13"` is the
  source of truth; the conftest reads it implicitly via sys.
- `scripts/compute_ship_metrics.py` — PR-M's stub stays until PR-N.
- `.github/workflows/ship-rule.yml` and the other 6 workflows.
- `src/optionsr/**` — no code changes; no contracts touched.
- `tests/**` — no test additions (the assertion fires at *all*
  pytest invocations via the root conftest; no per-test wiring).

## 3. `.github/workflows/pytest.yml`

```yaml
name: pytest

on:
  pull_request:
  push:
    branches: [main]

jobs:
  pytest:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4

      - name: Set up uv
        uses: astral-sh/setup-uv@v3
        with:
          enable-cache: true
          cache-dependency-glob: uv.lock

      - name: Pin Python 3.12 (matches pyproject.toml requires-python)
        run: uv python install 3.12

      - name: Sync dependencies
        run: uv sync --extra dev

      - name: Assert active interpreter is Python 3.12.x
        # Belt-and-suspenders: conftest.py at repo root also enforces
        # this at pytest collection time, but a workflow-level check
        # surfaces the failure mode before the suite even runs.
        run: |
          uv run python -c "import sys; v=sys.version_info; \
            assert v[:2]==(3,12), \
            f'expected Python 3.12.x, got {v.major}.{v.minor}.{v.micro}'"

      - name: Run pytest
        # §13.2 lock: --tb=short for readable failures in CI, -q for
        # log volume. No -k filters — the whole suite or nothing.
        run: uv run pytest --tb=short -q
```

**`actions/checkout@v4` and `astral-sh/setup-uv@v3`** match the
versions used by the 7 existing required workflows (consistency
matters for the cache key).

## 4. Root `conftest.py`

```python
"""Root pytest conftest — interpreter-version assertion (Issue #23).

Fires at pytest collection time, BEFORE any test module imports.
Catches the Apple Framework Python 3.14 / uv 3.12 shadowing failure
mode that inflated PROGRESS.md test counts across PR-G..PR-L.

Local AND CI coverage: CI re-asserts in the pytest workflow step
above, but a developer running ``pytest`` outside the workflow
needs the same loud-fail.  ``pyproject.toml`` pins
``requires-python = ">=3.12,<3.13"``; this conftest enforces it.
"""

from __future__ import annotations

import sys

_EXPECTED_MAJOR_MINOR = (3, 12)


def _assert_interpreter() -> None:
    actual = sys.version_info[:2]
    if actual != _EXPECTED_MAJOR_MINOR:
        major, minor, micro = sys.version_info[:3]
        raise RuntimeError(
            f"OptionsRR requires Python "
            f"{_EXPECTED_MAJOR_MINOR[0]}.{_EXPECTED_MAJOR_MINOR[1]}.x "
            f"(pyproject.toml requires-python = '>=3.12,<3.13').  "
            f"Got Python {major}.{minor}.{micro}.  Fix:\n"
            "  uv python pin 3.12\n"
            "  rm -rf .venv && uv sync --extra dev\n"
            "  xattr -dr com.apple.quarantine .venv   # macOS only\n"
            "Issue #23 has the full diagnosis."
        )


_assert_interpreter()
```

**Why import-time (not a fixture)**: a fixture only fires when a
test that uses it runs.  Import-time execution catches the bad
interpreter before any test collects, which is when the
shadow-3.14 bug actually does its damage (test discovery picks up
stale `__pycache__` from a different sys.path).

## 5. `docs/design/phase8.md` §11 one-paragraph patch (§13.3 lock)

§11 currently says (line 615):

> PR-M | S_FLOW_meta sleeve | ... | Yes — but ship-rule is still a
> no-op until PR-N lands the CLI

That sentence is what PR-M's "Scope deviation" amendment exposed
as inaccurate.  §13.3 of THIS handoff locks the fix at one
paragraph (do NOT rewrite §2.5 or §9.3):

**Add this paragraph immediately after §11's PR-table block (i.e.
after the row enumerating PR-O)**:

> **ship-rule.yml path-filter caveat.** §2.5 originally framed the
> workflow as "a silent no-op because the path-relevance filter
> exits the job before reaching the missing script."  This is
> path-only, not path-AND-script-exists: any PR that adds a new
> `src/optionsr/sleeves/*/` directory triggers the filter, the
> workflow runs through, and the missing
> `scripts/compute_ship_metrics.py` fails with exit code 2.  PR-M
> hit this and bridged the gap with a minimal no-op stub at the
> script path (commit `6442821`; the stub returns
> `{"ship": null, "reason": "stub-pending-PR-N"}` and exits 0).
> Future sleeve-introducing PRs landing before PR-N should follow
> the same stub pattern OR sequence themselves after PR-N's real
> CLI lands.  PR-N replaces the stub.

**Do NOT** touch §2.5 or §9.3 — they describe the workflow's path
filter and sleeve-discovery step accurately; the inconsistency is
§11's claim about the runtime effect, not the filter design.

## 6. Hard guards

This PR ships none of its own — its job is to surface guards that
already exist (the `requires-python` pin and the test suite) at the
CI boundary.  The new conftest's `_assert_interpreter` is itself
the hard guard for the interpreter case.

## 7. Tests

**None.**  Predicted delta: **0 net** (no new test code, just CI
wiring + an import-time assertion in the root conftest).  The
conftest assertion fires at every pytest invocation; if it ever
trips a real bug, the assertion's `RuntimeError` shows up in CI
logs with the remediation steps inline.

Optionally: a `tests/test_interpreter_assertion.py` could be added
to pin the conftest's behavior, but that's testing a guard with
itself — skipped here.  Issue #23 follow-ups can add it if desired.

## 8. Pre-flight gates

```
uv run pytest -q                               # expect 607 passed, 7 skipped
uv run lint-imports                            # 6 contracts kept
uv run ruff check conftest.py                  # clean
uv run ruff format --check conftest.py         # clean
# Workflow file is YAML; no ruff coverage.  Validate manually:
yq . .github/workflows/pytest.yml >/dev/null   # YAML parses
```

## 9. Commit message (final)

```
ci: PR-CI-hygiene — add pytest workflow + interpreter assertion

Closes Issue #23.

- New .github/workflows/pytest.yml: runs `uv run pytest --tb=short
  -q` on every PR and push to main. Will be added as the 8th
  required check in branch protection AFTER this PR merges
  (GitHub UI step — see Post-merge plan below).
- New conftest.py at repo root: asserts sys.version_info[:2] ==
  (3, 12) at pytest collection time. Local + CI coverage of the
  Apple Framework Python 3.14 shadowing failure mode that
  inflated PROGRESS.md test counts across PR-G..PR-L.
- docs/design/phase8.md §11: one-paragraph amendment
  reconciling the "no-op via path filter" promise with §2.5/§9.3
  reality. References PR-M commit 6442821 as the stub-bridge
  pattern.

Refs Issue #23. Lands before PR-N per the issue's "Proposed fix"
preamble.
```

## 10. PR body skeleton

Same shape as PR-G..PR-M. Headers: Summary / What this PR DOES /
What this PR does NOT do / Implementation notes / CI / Refs.  No
`Co-Authored-By: Claude` trailer.  No `🤖 Generated with Claude
Code` line.  **CI expectation section** should mention that the
new `pytest` workflow will run on this PR (and pass) but is NOT
yet a required check — required-status promotion happens in branch
protection settings AFTER merge.

## 11. PROGRESS.md entry template

```markdown
## 2026-05-19 · Devs Platform · CI-hygiene — pytest + interpreter assertion

Branch: `feat/ci-hygiene` (forked from `main` @ `bdde144`, PR-M's
squash merge).

Closes Issue #23.  Two-part CI gap closure: (1) full pytest suite
now runs on every PR + push to main via
`.github/workflows/pytest.yml`; (2) root `conftest.py` asserts
`sys.version_info[:2] == (3, 12)` at collection time, surfacing the
Apple Framework Python 3.14 shadowing that produced inflated
PROGRESS.md counts in PR-G..PR-L.

### Files edited / created

```
.github/workflows/pytest.yml        # NEW — workflow definition
conftest.py                         # NEW — root, ~35 LOC
docs/design/phase8.md               # MOD — §11 one-paragraph patch
PROGRESS.md                         # MOD — this entry
```

### Locked-design honor roll

1. §13.1 Python pin is 3.12.x (matches `pyproject.toml`
   `requires-python = ">=3.12,<3.13"`).  conftest hard-codes
   `(3, 12)` as the expected `(major, minor)`. ✓
2. §13.2 pytest invocation is `uv run pytest --tb=short -q` — no
   `-k` filters, no test-selection narrowing. Failures surface
   naturally. ✓
3. §13.3 phase8.md §11 patch is a single paragraph appended after
   the PR-table block.  §2.5 and §9.3 untouched. ✓

### Branch-protection follow-up (manual, post-merge)

Adding the workflow file does NOT make it a required check.  After
this PR merges:

1. Visit
   https://github.com/CharlesC63/optionsrr/settings/branches.
2. Edit the `main` branch protection rule.
3. Under "Require status checks to pass before merging", add
   `pytest` to the required list (it appears in the picker only
   after running at least once on `main`, which the merge of this
   PR triggers).
4. Save.

Once that's done the required-check count goes 7 → 8 and a future
PR that breaks tests will fail at the gate instead of merging.

### Pre-flight gates (all green)

- `uv run pytest -q` — 607 passed, 7 skipped (no change from
  baseline; this PR adds no test code).
- `uv run lint-imports` — 6 contracts kept.
- `uv run ruff check conftest.py` — clean.
- `yq . .github/workflows/pytest.yml >/dev/null` — YAML parses.

Next: PR-N (CLI + ship-rule.yml SOFT-MODE bring-up).  The new
pytest workflow will be the first check that exercises PR-N's
diff in CI.
```

## 12. Expected delta

- Baseline: **607 passed, 7 skipped**.
- Post-PR: **607 passed, 7 skipped** (no test code added).
- 6 import-linter contracts kept (no contract changes).
- New CI workflow file (~30 LOC YAML) + new root conftest.py
  (~35 LOC) + one paragraph appended to phase8.md §11.

## 13. LOCKED design decisions (do NOT re-ask)

### §13.1 LOCK: Python pin is 3.12.x (matches pyproject.toml)

`pyproject.toml` already declares `requires-python = ">=3.12,<3.13"`
(checked in this session at line 6). The conftest's
`_EXPECTED_MAJOR_MINOR = (3, 12)` constant matches that pin
hard-coded; it does NOT parse `pyproject.toml` dynamically because
parsing tomllib at every test collection is wasteful and the
constant moves together with `requires-python` in a single PR if
the pin ever changes (a phase-9 concern, not a PR-CI-hygiene
concern).

**Do NOT**: parse `pyproject.toml` in conftest; widen to 3.12+
(silently accepts 3.13 once pyproject is bumped — that should be
an explicit decision, not an inheritance); use a range like
`>= (3, 12)` (lets 3.14 through, which is the failure mode this
PR exists to catch).

### §13.2 LOCK: pytest CI invocation

`uv run pytest --tb=short -q`.  No `-k` filters.  No test-class
selection.  No xfail/skip overrides.  The full suite is the gate;
running a subset would defeat the purpose of the required check.

`--tb=short` keeps CI logs readable when something fails.  `-q`
keeps the volume manageable for the 607-test suite (will scale
linearly with future PRs).

**Do NOT**: add `--maxfail=1` (we want to see every failure on a
broken push, not just the first); split into parallel jobs (the
suite runs in <60s; sharding adds overhead and complicates
flake-debugging); add `-x` (same reason as `--maxfail=1`).

### §13.3 LOCK: phase8.md §11 patch scope

Single paragraph appended after §11's PR-table block.  Text per §5
of this handoff, references PR-M's stub commit `6442821`
explicitly so future readers can locate the precedent.

**Do NOT**: rewrite §2.5 or §9.3 (they describe the workflow
correctly; §11's inaccuracy is about the runtime effect, not the
filter design); add a new §11.5 sub-section (the bridge pattern
is a footnote-level clarification, not a structural change);
modify the §11 PR-plan table itself.

---

## 13b. Pre-flight ambiguities — none surfaced

This handoff is small enough (3 files, ~60 LOC + 1 paragraph) that
no §13b pings surfaced during drafting.  If you encounter ambiguity
that isn't covered by §13.1–§13.3 — for example, the conftest's
behavior on non-CPython interpreters (PyPy?), or the branch-
protection promotion timing — ping before guessing.

## 14. Post-merge plan

After this PR squash-merges:

1. `git checkout main && git pull origin main`.
2. Confirm baseline: `uv run pytest -q` shows **607 passed, 7
   skipped**.
3. **Manual GitHub UI step** (see §11 PROGRESS template above):
   add `pytest` to the `main` branch's required status checks at
   https://github.com/CharlesC63/optionsrr/settings/branches.
4. Open PR-N (`docs/handoffs/PR-N.md` — not yet drafted) only
   after step 3 succeeds, so PR-N's diff is the first non-trivial
   change the new required check sees.

PR-N's natural scope (per phase8.md §11):
- Replace `scripts/compute_ship_metrics.py` stub with the real CLI
  invoking `optionsr.pipeline.ship_metrics.compute_ship_metrics`.
- Patch `.github/workflows/ship-rule.yml` for SOFT-MODE bring-up
  (`--mode soft`, `cost_bps=0`, `dsr_threshold=0.5`).
- Add a "SOFT MODE ACTIVE" section to `PROGRESS.md` per
  phase8.md §11 line 630.

PR-O (HARD-MODE flip) lands within 7 days of PR-N per phase8.md
§15.
