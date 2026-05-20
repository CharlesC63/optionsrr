# PR-O — Flip ship-rule CI from SOFT to HARD mode

**Branch:** `feat/phase8-ship-rule-hard`
**Closes:** #28 (soft-mode tracker, due 2026-05-26)
**Deadline:** 2026-05-26 (binding per `docs/design/phase8.md` §11)
**Effort:** ~10 min. Three small edits.

## Scope

Three changes, one PR:

1. `.github/workflows/ship-rule.yml` — remove `--mode soft` from the `compute_ship_metrics.py` invocation (line ~82). The default mode is hard.
2. `optionsr_logs/MASTER_LOG.md` — delete the entire `## SOFT MODE ACTIVE` section that was backfilled in commit `1beac4c`.
3. PR title must contain `closes #28` so the soft-mode tracker auto-closes on merge.

## Step-by-step

```bash
cd /Users/charleslyding/Documents/Projects/optionsrr
git checkout main
git pull origin main
git checkout -b feat/phase8-ship-rule-hard
```

### Edit 1 — ship-rule.yml

Find the line in `.github/workflows/ship-rule.yml` that invokes `compute_ship_metrics.py` with `--mode soft`. Remove the `--mode soft` argument so it falls through to default hard mode. Example diff:

```yaml
# Before:
- run: python scripts/compute_ship_metrics.py --sleeve "$SLEEVE" --mode soft

# After:
- run: python scripts/compute_ship_metrics.py --sleeve "$SLEEVE"
```

(If the script requires `--mode` explicitly, use `--mode hard` instead. Verify by running `python scripts/compute_ship_metrics.py --help` first.)

### Edit 2 — MASTER_LOG.md

Delete the whole `## SOFT MODE ACTIVE` section (the one backfilled in `1beac4c`). It runs roughly 10 lines starting with the `## SOFT MODE ACTIVE` heading and ending at the next `---` separator. Do not replace it with anything — PR-O's history line is added by the post-merge ritual below.

### Edit 3 — verify locally

```bash
# Run the full test suite — must stay green
pytest -x

# Run the ship-rule script against a sleeve that has feature data, to confirm
# hard-mode thresholds activate. Pick any wired sleeve from config/.
python scripts/compute_ship_metrics.py --sleeve S_FLOW_meta || echo "expected: hard-mode thresholds apply"

# Confirm no leftover soft-mode references
grep -rn "mode soft\|SOFT MODE ACTIVE" .github/ optionsr_logs/ scripts/ docs/ || echo "clean"
```

## Commit + push

```bash
git add -A
git diff --cached --stat
git commit -m "feat(phase8): PR-O — flip ship-rule CI to HARD mode (closes #28)

- Remove --mode soft from .github/workflows/ship-rule.yml
- Delete SOFT MODE ACTIVE section from optionsr_logs/MASTER_LOG.md
- Ship-rule now enforces full thresholds: AUC >= 0.55, path-IC >= 0.04, DSR > 0.95, post-cost Sharpe > 1.0

Closes #28 (soft-mode flip tracker).
Per docs/design/phase8.md §11 binding obligation; deadline 2026-05-26."

git push -u origin feat/phase8-ship-rule-hard
```

**No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` lines anywhere.**

## Open PR

```bash
gh pr create \
  --title "PR-O — flip ship-rule CI to HARD mode (closes #28)" \
  --body "$(cat <<'EOF'
## Summary

Flips ship-rule CI gate from soft to hard mode, per the binding 7-day obligation set in PR-N.

## Changes

1. `.github/workflows/ship-rule.yml` — removed `--mode soft` (defaults to hard)
2. `optionsr_logs/MASTER_LOG.md` — deleted `## SOFT MODE ACTIVE` section (backfilled in 1beac4c)

## Verification

- pytest: 612 passed, 7 skipped (no regressions)
- `grep -rn "mode soft\|SOFT MODE ACTIVE"` returns empty
- Ship-rule CI now enforces all four metrics: AUC ≥ 0.55, path-IC ≥ 0.04, DSR > 0.95, post-cost Sharpe > 1.0

## References

- LOCK-007 (ship-rule four-metric gate)
- docs/design/phase8.md §11 (soft-mode bring-up + 7-day deadline)
- Issue #28 (closed by this PR)

Closes #28.
EOF
)"
```

Wait for all 8 required checks to go green. Then squash-merge (do not pre-confirm — wait for user "merge it").

## Post-merge ritual (after squash lands on main)

```bash
git checkout main
git pull origin main
git branch -d feat/phase8-ship-rule-hard
git push origin --delete feat/phase8-ship-rule-hard

# Verify #28 closed automatically by the closes-#28 in the PR title
gh issue view 28 --json state -q .state   # expect: CLOSED
```

Append one line to `optionsr_logs/MASTER_LOG.md` under the existing PR-N entry (no new section):

```
2026-05-XX | PR-O squash <sha> | ship-rule flipped from soft to hard | issue #28 closed
```

Commit directly to main:

```bash
git add optionsr_logs/MASTER_LOG.md
git commit -m "docs(master-log): record PR-O hard-mode flip"
git push origin main
```

## Done when

- Squash commit on main contains both file edits
- All 8 required CI checks green on the merged PR
- Issue #28 is CLOSED
- `feat/phase8-ship-rule-hard` deleted local + origin
- MASTER_LOG has the one-line PR-O entry
- `grep -rn "mode soft\|SOFT MODE ACTIVE"` returns empty across the repo

Report back with the squash SHA and we move to Phase 8 Regime Agent.
