# PR-N — ship-metrics CLI + SOFT-MODE bring-up

**Status:** Drafted 2026-05-19 5:12am EDT. Source of truth for all Phase-8 PR-N
work. If anything below disagrees with `docs/design/phase8.md`, **trust
phase8.md and ping Charles before guessing**.

**Five-part scope:**
1. Replace `scripts/compute_ship_metrics.py` stub (PR-M, commit `6442821`, 48 LOC)
   with the real CLI implementing phase8.md §9.1.
2. One-line patch to `.github/workflows/ship-rule.yml` (add `--mode soft \`
   between `--strict \` and `--out ...` at L83).
3. Replace `tests/scripts/test_compute_ship_metrics_stub.py` (76 LOC) with
   `tests/scripts/test_compute_ship_metrics.py` (real CLI tests).
4. Open GitHub issue "Phase-8 soft-mode flip pending" assigned to @CharlesC63,
   due PR-N merge + 7 days. Per phase8.md §11 binding obligation.
5. Append `## SOFT MODE ACTIVE` section to `optionsr_logs/MASTER_LOG.md` at
   merge time. Per phase8.md §11 binding obligation.

---

## §0 Pre-flight

Run before ANY branch work:

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git status --short            # MUST be empty
git checkout main
git pull origin main          # confirm at ebe20a6 (PR-CI-Hygiene squash)
git log --oneline -3          # ebe20a6 / bdde144 / cdb5a7d
rm -rf .venv
uv sync --extra dev
xattr -dr com.apple.quarantine .venv
uv run pytest -q              # MUST report 607 passed, 7 skipped
```

If pytest is not green, **stop and ask** — PR-N is gated on a clean baseline.

**Soft-mode contract (verbatim, do not paraphrase):**

> Soft mode loosens **only DSR and cost**: `dsr_threshold=0.5` (vs hard
> `0.95`), `cost_bps=0.0` (vs hard `5.0`). AUC ≥ 0.55, path-IC ≥ 0.04, and
> post-cost Sharpe > 1.0 **remain in force even under `--mode soft`**. Soft
> mode is plumbing-validation for the first real ship-rule CI run, NOT
> permission to ship weak alpha.

Confirmed inline in `src/optionsr/pipeline/ship_metrics.py` lines ~315-325.

---

## §1 Branch setup

```bash
git checkout -b feat/phase8-ship-cli
git push -u origin feat/phase8-ship-cli   # ask before pushing
```

Branch name is flat (`feat/phase8-ship-cli`, no extra slashes). One PR off
this branch closes at PR-N merge; PR-O gets its own branch.

---

## §2 Commit 1 — handoff file

Stage this file (`docs/handoffs/PR-N.md`) and commit:

```bash
git add docs/handoffs/PR-N.md
git commit -m "docs(handoffs): PR-N — ship-metrics CLI + SOFT-MODE bring-up

Source of truth for Phase-8 PR-N. §13 locks 10 design decisions; §14
captures the MASTER_LOG / GitHub-issue rituals required at merge time
per phase8.md §11.

Refs: phase8.md §8.2, §9.1, §9.2, §10, §11 (PR-N / PR-O rows)."
```

**Stop and ask before pushing.**

---

## §3 Commit 2 — real CLI (`scripts/compute_ship_metrics.py`)

Replace the entire file. Estimated ~180-220 LOC.

### CLI signature (phase8.md §9.1 verbatim)

```
usage: compute_ship_metrics.py
  --sleeve SLEEVE              [required] sleeve name, e.g. S_FLOW_meta
  [--config PATH]              defaults to src/optionsr/sleeves/{sleeve}/config.yaml
  [--features FEATURES ...]    defaults to config.yaml `features`
  [--label-name NAME]          defaults to config.yaml `label_name`
  [--tickers TICKERS]          defaults to config.yaml `ticker_universe`
  [--asof-start ISO]           defaults to features dataset min
  [--asof-end ISO]             defaults to features dataset max
  [--features-root PATH]       defaults to Path("data/_features")
  [--labels-root PATH]         defaults to Path("data")
  [--out PATH]                 [required when invoked from CI]
  [--strict]                   exit 1 iff ship_rule.passed == false
  [--mode {hard,soft}]         default `hard`
```

`argparse.parse_known_args()` is **preserved** (PR-M stub precedent) — unknown
args do NOT crash; they are silently dropped. PR-N's test asserts this
invariant carries forward.

### Build order (orchestration pipeline)

The CLI is a thin orchestrator over PR-G..PR-L deliverables. Order:

1. `parse_known_args` → resolve `--config` default from `--sleeve`
2. Load `config.yaml` via `yaml.safe_load`
3. **Resolve effective args**: CLI > config.yaml > hard-coded defaults
4. Resolve `git_sha` via §13.6 snippet
5. Load features (PR-G) from `--features-root`
6. Auto-detect `--asof-start` / `--asof-end` if missing (features index
   min/max)
7. Load labels (PR-I) from `--labels-root`, label_name
8. Resolve tickers (config/universe.yaml lookup for `ALL_S_FLOW_ELIGIBLE`)
9. Build `TrainingMatrix` (PR-J)
10. Run walk-forward → `WalkForwardReport` (PR-K)
11. Call `compute_ship_metrics(...)` (PR-L) with **keyword-only** args:

```python
report = compute_ship_metrics(
    wf_report=wf_report,
    matrix=matrix,
    sleeve=args.sleeve,
    git_sha=git_sha,
    labels_root=args.labels_root,
    n_trials=None,                # let aggregator default to wf_report.n_trials
    cost_bps=resolved_cost_bps,   # from config; aggregator overrides if mode==soft
    mode=args.mode,
)
```

12. Serialize `report.model_dump()` to `--out` JSON (pretty-printed, sorted
    keys)
13. If `--strict` and `not report.ship_rule.passed` → `sys.exit(1)`
14. Else `sys.exit(0)`

### git_sha resolution snippet (§13.6 lock)

```python
def _resolve_git_sha() -> str:
    """Resolve git SHA for provenance. Tries git, then GITHUB_SHA, then 'unknown'."""
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        sha = os.environ.get("GITHUB_SHA", "").strip()
        if sha:
            return sha
        warnings.warn("git_sha unresolved; using 'unknown'", stacklevel=2)
        return "unknown"
```

### Commit

```bash
git add scripts/compute_ship_metrics.py
git commit -m "feat(scripts): replace compute_ship_metrics stub with real CLI

Implements phase8.md §9.1 full CLI surface. Orchestrates the PR-G..PR-L
pipeline (load → matrix → walk-forward → ship-metrics → serialize). Soft
mode (cost_bps=0, dsr_threshold=0.5) overrides happen inside
compute_ship_metrics aggregator; CLI is a pass-through for --mode.

Preserves: parse_known_args (PR-M stub precedent), --out-creates-JSON
invariant, exit-0-on-success default. --strict exits 1 iff
ship_rule.passed == false per §9.2.

Refs: phase8.md §8.2, §9.1, §9.2; PR-M stub commit 6442821 (replaced)."
```

**Stop and ask before pushing.**

---

## §4 Commit 3 — `.github/workflows/ship-rule.yml` one-line patch

### Exact edit (L83 in pre-PR-N file)

**Before:**
```yaml
            uv run python scripts/compute_ship_metrics.py \
              --sleeve "$SLEEVE" \
              --strict \
              --out "optionsr_logs/ship_runs/${SLEEVE}-pr-${{ github.event.pull_request.number }}.json"
```

**After:**
```yaml
            uv run python scripts/compute_ship_metrics.py \
              --sleeve "$SLEEVE" \
              --strict \
              --mode soft \
              --out "optionsr_logs/ship_runs/${SLEEVE}-pr-${{ github.event.pull_request.number }}.json"
```

Diff = exactly one line added. No other edits. PR-O reverts this single line.

### Timeout adjustment (§13.10 lock)

Same commit, add to the per-sleeve job (or top-level job, wherever
`timeout-minutes` currently sits — if absent, add at job level):

```yaml
    timeout-minutes: 60
```

Rationale: PR-N is the first real ship-rule CI run; pipeline runtime per
sleeve is unobserved. 60-minute ceiling is generous. Tighten in PR-O once
observed runtime is known.

### Commit

```bash
git add .github/workflows/ship-rule.yml
git commit -m "ci(ship-rule): add --mode soft + 60-minute timeout

Adds --mode soft \\ to the per-sleeve compute_ship_metrics.py invocation
(L83). Soft mode loosens dsr_threshold (0.95→0.5) and cost_bps (5→0)
ONLY; AUC, path-IC, and Sharpe thresholds remain in force.

PR-O reverts the --mode soft line in a single-line diff to flip to hard
mode within 7 days of this merge per phase8.md §11.

Adds timeout-minutes: 60 as a first-real-run safety ceiling; tighten in
PR-O once observed runtime is known.

Refs: phase8.md §11 (PR-N / PR-O rows), §13.10 lock in PR-N.md."
```

**Stop and ask before pushing.**

---

## §5 Commit 4 — replace stub tests

### Files

- **Delete**: `tests/scripts/test_compute_ship_metrics_stub.py` (76 LOC)
- **Add**: `tests/scripts/test_compute_ship_metrics.py` (~150 LOC)

### Test surface (§13.4 lock — exactly these 7 tests)

All tests use `subprocess.run([sys.executable, "scripts/compute_ship_metrics.py", ...])`.
A pytest fixture builds a synthetic `tests/fixtures/test_sleeve/` with a
minimal `config.yaml` + tiny features parquet + tiny labels parquet so the
CLI can run end-to-end without depending on real Phase-8 data.

1. **`test_default_mode_hard_writes_report`** — invoke without `--mode`,
   assert exit 0, `--out` JSON exists, `payload["ship_rule"]["mode"] == "hard"`.
2. **`test_explicit_mode_soft_writes_soft_marker`** — invoke with
   `--mode soft`, assert exit 0, `payload["ship_rule"]["mode"] == "soft"`,
   `payload["ship_rule"]["dsr_threshold"] == 0.5`,
   `payload["metrics"]["cost_bps"] == 0.0`.
3. **`test_strict_exits_1_on_failed_ship_rule`** — fixture sleeve has
   labels that fail AUC; invoke `--strict --mode soft`, assert exit 1, JSON
   still written.
4. **`test_strict_exits_0_on_passed_ship_rule`** — fixture sleeve has
   labels that pass; invoke `--strict --mode soft`, assert exit 0.
5. **`test_out_json_matches_ShipMetricsReport_schema`** — load `--out`
   JSON, assert keys match `ShipMetricsReport.model_fields`.
6. **`test_unknown_args_tolerated`** — pass
   `--future-flag-not-yet-supported foo`, assert exit 0 (preserves PR-M
   stub invariant per §13.9).
7. **`test_missing_sleeve_arg_errors`** — invoke without `--sleeve`, assert
   exit code 2 (argparse missing-required convention), no JSON file
   created.

### Note: §8.3 hard guards NOT re-tested here

The 5 hard guards (length match, AUC single-class, n_trials, cost_bps,
mode-invalid) live in `tests/pipeline/test_ship_metrics.py` per phase8.md
§8.4. PR-N does NOT duplicate them — these CLI tests are smoke tests, not
unit tests of the aggregator.

### Commit

```bash
git rm tests/scripts/test_compute_ship_metrics_stub.py
git add tests/scripts/test_compute_ship_metrics.py
git add tests/fixtures/test_sleeve/   # synthetic fixture
git commit -m "test(scripts): replace stub-contract tests with real CLI tests

Deletes test_compute_ship_metrics_stub.py (76 LOC, PR-M stub-era).
Adds test_compute_ship_metrics.py with 7 subprocess-driven tests
covering hard/soft mode, --strict pass/fail, JSON schema, unknown-args
tolerance, and missing-required-arg errors.

Synthetic fixture under tests/fixtures/test_sleeve/ keeps CLI tests
self-contained (no dependency on real Phase-8 features/labels).

Aggregator-level guard tests live in tests/pipeline/test_ship_metrics.py
per phase8.md §8.4 — not duplicated here.

Refs: phase8.md §8.4, §9.1, §9.2; PR-N.md §5, §13.4, §13.9."
```

**Stop and ask before pushing.**

---

## §6 Commit 5 — PROGRESS.md + MASTER_LOG.md + GitHub issue (§14 rituals)

### Three parts

1. **PROGRESS.md** — standard PR entry with build summary, file list, test
   delta, runtime, soft-mode contract paraphrase.

2. **`optionsr_logs/MASTER_LOG.md`** — append at the bottom:

```markdown
## SOFT MODE ACTIVE

**Activated:** 2026-05-DD at PR-N merge (commit <SHA>).
**Target deactivation:** PR-N+7 days (2026-05-DD+7) via PR-O.
**Scope:** ship-rule CI runs use `--mode soft` (dsr_threshold=0.5,
cost_bps=0.0). AUC/path-IC/Sharpe remain hard.
**Tracking issue:** #<ISSUE_NUMBER> (created at PR-N merge).
**Removal contract:** PR-O deletes this section in the same PR that
removes `--mode soft` from `.github/workflows/ship-rule.yml`.
```

3. **GitHub issue** — created via `gh issue create` at merge time (not
   pre-merge). Title and body template in §14.

### Commit

```bash
git add PROGRESS.md optionsr_logs/MASTER_LOG.md
git commit -m "docs(progress): PR-N entry + MASTER_LOG SOFT MODE ACTIVE marker

PROGRESS.md gains PR-N session entry (build summary, file list, test
delta, soft-mode contract restatement).

optionsr_logs/MASTER_LOG.md gains ## SOFT MODE ACTIVE section per
phase8.md §11 binding obligation. PR-O deletes this section in the
same PR that flips to hard mode.

Refs: phase8.md §11; PR-N.md §6, §14."
```

**Stop and ask before pushing.**

---

## §7 Pre-PR-create checks (local)

Before `gh pr create`:

```bash
git log --oneline main..feat/phase8-ship-cli   # expect 5 commits
uv run pytest -q                                # expect 607 + N new = ~614 passed
uv run ruff format --check .                    # expect "180+ files already formatted"
uv run ruff check . --no-fix --statistics       # expect 12 errors (pre-existing,
                                                # phase-9; PR-N must not add any)
```

If ruff count > 12, **stop and fix** before pushing — PR-N must not
contribute new lint errors.

---

## §8 Push + open PR

```bash
git push origin feat/phase8-ship-cli   # ask first
```

PR body template lives at `/tmp/pr-n-body.md` (drafted before
`gh pr create`). Open with:

```bash
gh pr create \
  --title "feat(phase8): PR-N — ship-metrics CLI + SOFT-MODE bring-up" \
  --body-file /tmp/pr-n-body.md
```

**No `Co-Authored-By: Claude`, no `🤖 Generated with Claude Code`, no Test
Plan section.** Per locked user instruction.

---

## §9 Expected CI behavior

All 8 required checks must pass:

| Check | Expected |
|---|---|
| contract-compat | green (no contract changes) |
| import_linter | green (no new cross-layer imports) |
| lock_integrity | green (uv.lock untouched) |
| per_ticker_guard | green |
| registry_guard | green |
| **ship-rule** | **green — FIRST REAL RUN against S_FLOW_meta in soft mode** |
| universe_lock | green |
| pytest | green at 607 + ~7 new = ~614 |

If ship-rule fails, **the failure is informative**: it tells us either
(a) the CLI has a bug, (b) the sleeve doesn't pass even soft-mode thresholds
(AUC/path-IC/Sharpe still HARD), or (c) the fixture pipeline can't reach the
aggregator. Do NOT bypass; diagnose and fix.

---

## §10 PR body skeleton (enumerated bullets — PR-K/PR-L precedent)

### Summary

PR-N replaces the PR-M ship-metrics CLI stub with the full
phase8.md §9.1 implementation and wires `.github/workflows/ship-rule.yml`
to invoke it in SOFT mode. First real ship-rule CI run against the
S_FLOW_meta sleeve. PR-O (≤7 days from merge) reverts the one-line
`--mode soft` addition to flip to hard mode.

### What this PR DOES

1. Replaces `scripts/compute_ship_metrics.py` (PR-M stub, commit
   `6442821`, 48 LOC) with the full §9.1 CLI (~200 LOC). Orchestrates
   the PR-G..PR-L pipeline: load config → load features (PR-G) → load
   labels (PR-I) → build matrix (PR-J) → run walk-forward (PR-K) → call
   `compute_ship_metrics` (PR-L) → serialize report.
2. Adds `--mode soft \` to `.github/workflows/ship-rule.yml` L83
   between `--strict \` and `--out ...`. Exactly one line added; PR-O
   reverts it.
3. Adds `timeout-minutes: 60` to the ship-rule job (first-real-run
   safety ceiling; tighten in PR-O).
4. Deletes `tests/scripts/test_compute_ship_metrics_stub.py` (76 LOC)
   and adds `tests/scripts/test_compute_ship_metrics.py` (~150 LOC, 7
   tests). Aggregator-level guards stay in
   `tests/pipeline/test_ship_metrics.py` per §8.4.
5. Appends `## SOFT MODE ACTIVE` section to
   `optionsr_logs/MASTER_LOG.md` per phase8.md §11 binding obligation.

### What this PR does NOT do

- No phase8.md edits — the spec already covers everything PR-N needs.
- No new aggregator logic in `src/optionsr/pipeline/ship_metrics.py` —
  PR-L locked the surface; PR-N is pure CLI plumbing.
- No new tests in `tests/pipeline/` — §8.4 already covers
  aggregator-level guards.
- No `pyproject.toml` changes.
- No edits to existing CI workflows other than the single-line
  ship-rule patch + timeout.

### Implementation notes

1. **Soft mode loosens DSR + cost ONLY** (per `ship_metrics.py` L315-325):
   `dsr_threshold` 0.95→0.5, `cost_bps` 5→0. AUC ≥ 0.55, path-IC ≥ 0.04,
   Sharpe > 1.0 remain HARD even with `--mode soft`. Soft mode is
   plumbing-validation, not permission to ship weak alpha.
2. **CLI is a pure pass-through for `--mode`**: the soft override
   branch is inside `compute_ship_metrics()`, not duplicated in
   `scripts/compute_ship_metrics.py`. PR-O cannot drift from PR-N on
   thresholds because they live in one place.
3. **`labels_root` is plumbed via CLI**, not pulled from
   `TrainingMatrix` (no such field). Default
   `Path("data")` matches PR-I's writer location.
4. **`asof_start` / `asof_end` auto-detect** from the features dataset
   when not provided — avoids hard-coding dates or making them required.
5. **`git_sha` provenance**: `git rev-parse HEAD` with fallback to
   `GITHUB_SHA` env var, then `"unknown"` with warning. 6-line snippet
   in §3.

### SOFT → HARD transition plan

- **PR-N merge** opens GitHub issue "Phase-8 soft-mode flip pending" due
  PR-N+7 days, assigned to @CharlesC63. Appends `## SOFT MODE ACTIVE` to
  `optionsr_logs/MASTER_LOG.md`.
- **PR-O** (≤7 days later) reverts the single `--mode soft \` line and
  deletes the MASTER_LOG section + closes the issue. One-line workflow
  diff plus two doc cleanups. No CLI changes.

### CI expectation

All 8 required checks should pass green, including ship-rule for the
first time on a real sleeve. If ship-rule fails, the failure is
informative — diagnose, don't bypass.

### Refs

- Closes — (no issue tracked; PR-N is spec-driven)
- docs/handoffs/PR-N.md §3, §4, §5, §6, §13.1-§13.10.
- docs/design/phase8.md §8.2, §8.3, §8.4, §9.1, §9.2, §10, §11
  (PR-N / PR-O rows).
- PR-M commit `6442821` (stub being replaced).
- PR-L commit `<sha>` (aggregator landed).

---

## §11 Expected test delta

Predicted: **607 → ~614 passed**, 7 skipped unchanged.

- −2 tests deleted (`test_compute_ship_metrics_stub.py`'s two tests)
- +7 tests added (`test_compute_ship_metrics.py` per §5)
- Net: **+5 tests**

If actual delta differs from +5, **stop** — either the fixture is
double-collecting or a test is skipping silently.

---

## §12 Expected LOC delta

| File | LOC delta |
|---|---|
| `docs/handoffs/PR-N.md` | +~430 (this file) |
| `scripts/compute_ship_metrics.py` | +180 / -48 = +132 net |
| `.github/workflows/ship-rule.yml` | +2 / -0 = +2 net (1 mode line + 1 timeout) |
| `tests/scripts/test_compute_ship_metrics_stub.py` | -76 |
| `tests/scripts/test_compute_ship_metrics.py` | +~150 |
| `tests/fixtures/test_sleeve/config.yaml` | +~20 |
| `tests/fixtures/test_sleeve/*.parquet` | binary (small) |
| `PROGRESS.md` | +~30 |
| `optionsr_logs/MASTER_LOG.md` | +~10 |
| **Total source/CI net** | **+208 net (code/CI/tests)** |

---

## §13 LOCKED design decisions (10) — do NOT re-litigate

1. **§13.1 CLI signature** matches phase8.md §9.1 verbatim (12 args; only
   `--sleeve` required). All defaults flow from
   `sleeves/{sleeve}/config.yaml` per §10.
2. **§13.2 Config bootstrap order**: argparse → derive default
   `--config` from `--sleeve` → load yaml → CLI args override yaml →
   yaml overrides hard-coded defaults.
3. **§13.3 `--labels-root` default**: `Path("data")`. Plumbed via CLI;
   `TrainingMatrix` has no `labels_root` field.
4. **§13.4 `--features-root` default**: `Path("data/_features")` per
   Phase-8 convention.
5. **§13.5 `--asof-start` / `--asof-end`**: auto-detect from features
   dataset min/max when not provided. CLI args override auto-detect.
6. **§13.6 `git_sha`**: `subprocess.check_output(["git","rev-parse","HEAD"])`
   with fallback to `os.environ["GITHUB_SHA"]`, then `"unknown"` with
   warning. 6-line snippet in §3.
7. **§13.7 Soft-mode scope**: DSR + cost ONLY. AUC, path-IC, Sharpe stay
   HARD even with `--mode soft`. Per `ship_metrics.py` L315-325.
8. **§13.8 `--strict` preserved under `--mode soft`**: exits 1 iff
   `ship_rule.passed == false` per §9.2. PR-O removes only `--mode soft`.
9. **§13.9 `parse_known_args` preserved**: unknown args silently
   dropped, exit 0. PR-N test asserts invariant carries forward.
10. **§13.10 `timeout-minutes: 60`** for ship-rule job. First-real-run
    safety ceiling; tighten in PR-O once observed runtime is known.
11. **§13.11 Model factory discovery** (added mid-implementation):
    `scripts/compute_ship_metrics.py` holds a hard-coded
    `SLEEVE_MODEL_FACTORIES: dict[str, Callable[[], BaseEstimator]]`
    keyed by sleeve name. Each value is a zero-arg constructor
    returning an sklearn-compatible estimator — mirrors the
    `tests/sleeves/S_FLOW_meta/test_integration.py:243-246` pattern
    (`def _factory() -> SFlowMetaModel: return SFlowMetaModel()`).
    Sole entry for Phase 8 PoC is `"S_FLOW_meta": SFlowMetaModel`.
    Convention-based importlib discovery is **deferred to phase-9**
    (out of PR-N scope; PR-M.md locked sleeve `__init__.py` so adding
    a `MODEL_FACTORY` export there is out of scope here too).
    `_resolve_model_factory(sleeve)` raises `SystemExit` with the
    known-sleeves list on unknown name (CLI-friendly error, not a
    Python traceback).

---

## §14 Post-merge rituals (binding per phase8.md §11)

Run these IMMEDIATELY after PR-N squash lands on main. Not optional.

### Ritual 1 — open SOFT-MODE-tracking issue

```bash
DUE_DATE=$(date -v+7d +%Y-%m-%d)   # macOS BSD date
gh issue create \
  --title "Phase-8 soft-mode flip pending — PR-O due $DUE_DATE" \
  --assignee CharlesC63 \
  --label phase-8,soft-mode \
  --body "## Context

PR-N landed soft-mode ship-rule CI (\`--mode soft\` in ship-rule.yml).
Per phase8.md §11, soft mode must be flipped to hard within 7 days
via PR-O. This issue closes when PR-O merges.

## PR-O scope (single PR, narrow)

1. \`.github/workflows/ship-rule.yml\`: remove \`--mode soft \\\` line
   (revert PR-N's one-line addition).
2. \`optionsr_logs/MASTER_LOG.md\`: delete \`## SOFT MODE ACTIVE\` section.
3. \`docs/handoffs/PR-O.md\`: drafted before opening the PR.

## Acceptance

- ship-rule CI passes against S_FLOW_meta in hard mode (cost_bps=5.0,
  dsr_threshold=0.95). If it doesn't, that's the first signal that
  S_FLOW_meta's PoC alpha doesn't survive hard thresholds — surface and
  discuss, do NOT widen soft mode.
- This issue auto-closes via \`closes #<this>\` in PR-O title.

## Refs

- phase8.md §11 (PR-O row).
- PR-N merge commit (will be filled in here at merge time).
- PR-N.md §14, §13.7, §13.8."
```

Capture the issue number from `gh issue create` output and insert it
into the MASTER_LOG section (already committed in §6) via a follow-up
`docs(progress): record SOFT-MODE issue #N` commit on main directly
(small, non-PR commit per Phase-8 precedent for log-only edits like
`cdb5a7d`).

### Ritual 2 — confirm MASTER_LOG section landed

```bash
grep -A 8 "## SOFT MODE ACTIVE" optionsr_logs/MASTER_LOG.md
```

Should print the 8-line section. If empty, the §6 commit didn't land —
investigate before continuing.

### Ritual 3 — set calendar reminder

User-side action; not automatable. Calendar event "PR-O — flip
soft→hard ship-rule" for PR-N merge date + 7 days. Ping by then.

---

## §15 Stop-before-push gates (carry-over user rule)

Before any of these commands, **show planned action and ask**:

- `git push`
- `gh pr create`
- `gh pr merge`
- `gh api -X DELETE …` (any destructive remote op)

Per persistent user instruction. No exceptions in PR-N.

---

## §16 If something goes sideways

- **CLI compile fails**: `compute_ship_metrics` signature has 8 keyword-only
  args (per recon of `ship_metrics.py` L220-330). Most common miss is
  forgetting `sleeve=`, `git_sha=`, or `labels_root=`. Cross-check §3 build
  order step 11.
- **ship-rule CI fails in soft mode**: don't widen soft mode. Diagnose. The
  spec is explicit (§13.7) that AUC/path-IC/Sharpe stay hard.
- **pytest count not 607 + ~7**: stop. Either fixture is double-collecting
  or a new test is silently skipping. Run `uv run pytest -v` and inspect.
- **ruff check . shows > 12 errors**: PR-N added a new lint error. Find and
  fix before pushing. The 12 pre-existing errors (5 B017, 5 RUF022, 1
  RUF043, 1 RUF046) are deferred to phase-9.
- **Venv corruption (mlfinpy / mat2 missing on import)**: rebuild —
  `rm -rf .venv && uv sync --extra dev && xattr -dr com.apple.quarantine .venv`.
  Apple Framework Python 3.14 shadow has bitten three Phase-8 sessions.

---

## §17 Source-of-truth precedence

If this handoff disagrees with `docs/design/phase8.md`, **phase8.md
wins**. Ping Charles before guessing. Specifically:

- phase8.md §8.2 — aggregator signature is the canonical contract.
- phase8.md §9.1 — CLI surface is the canonical contract.
- phase8.md §11 — PR-N / PR-O scope rows are binding.
- `src/optionsr/pipeline/ship_metrics.py` lines 220-330 — actual
  aggregator implementation (already merged via PR-L) is the runtime
  contract; if it diverges from §8.2, the code wins.

---

End of PR-N.md.
