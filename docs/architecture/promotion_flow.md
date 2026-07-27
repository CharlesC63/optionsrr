# Promotion flow — station ⑤ operator-approval bridge

P2.1 replaces autonomous paper self-promotion with an operator approval bridge. A gate-passed, Board-approved survivor is **held** by the research loop, packaged into a `promo/<strategy_key>` pull request, and enters `current_paper` only after the operator squash-merges that PR and runs the merged-manifest promotion command locally.

## 1. What the loop can and cannot do

The research loop never writes `models/registry.yaml` and never calls `scripts/promote.py` under any environment setting. Its only terminal is the held-promotion JSON at:

```text
optionsr_logs/research/held_promotions/<strategy_key>.json
```

If `RESEARCH_PROMOTION_BRIDGE=1` is set, the loop may also open the convenience PR described below. That environment variable gates only GitHub PR creation and reject polling; it is **not** a registry-write switch.

## 2. Promotion PR anatomy

The bridge creates branch `promo/<strategy_key>` from `main` in a temporary worktree, never by checking out the caller's worktree. It force-adds the local-only decision packet paths because `optionsr_logs/research/**` and `optionsr_logs/reports/**` are excluded locally until explicitly added.

Allowed files in a `promo/*` PR are exactly these path families:

```text
optionsr_logs/research/promotions/<strategy_key>/promotion_manifest.yaml
optionsr_logs/reports/promotion/<strategy_key>/A1.md
optionsr_logs/research/memos/<correlation_id>_promoted.md
optionsr_logs/research/held_promotions/<strategy_key>.json
optionsr_logs/research/auto_promo/AUTO-PROMO-<correlation_id>.md
```

The PR body inlines the full A1 report and summarizes `promotion_manifest.yaml`: strategy key, artifact URI, artifact sha256s, four metrics, lock reference, Board-votes digest, and correlation id. The CI check `promo_branch_guard` rejects any `promo/*` PR that touches anything outside the packet allowlist, including `models/registry.yaml`, `scripts/**`, `src/**`, or `.github/**`.

## 3. Operator approval path

1. Review the `promo/<strategy_key>` PR: read the inlined A1 report, the manifest summary, and any bundled memo/Board record.
2. Approve by using the GitHub **web UI** squash-merge button. This web-flow squash commit is the operator-identity artifact.
3. Verify the web-flow signature on the resulting squash commit:

```bash
git fetch origin main
git log --show-signature -1 origin/main
```

4. Update the local checkout to the approved `main` tip and run the merged-manifest promotion command:

```bash
git checkout main
git pull --ff-only origin main
PYTHONPATH=src .venv/bin/python scripts/promote.py --from-merged-manifest <strategy_key>
```

`promote.py` fetches `origin main`, requires `HEAD == origin/main`, reads `origin/main:optionsr_logs/research/promotions/<strategy_key>/promotion_manifest.yaml`, and verifies the local manifest bytes have the same sha256. This is content-based approval proof; it does not rely on ancestry, because squash-merge rewrites commit SHAs.

## 4. Registry PR after promote.py

The promotion command writes `models/registry.yaml` and creates a local commit with `X-Promoted-By: promote.py`. Because `main` is protected by the GitHub branch ruleset described below, push that registry commit on its own branch and open a second PR:

```bash
git checkout -b promo-registry/<strategy_key>
git push -u origin promo-registry/<strategy_key>
gh pr create \
  --base main \
  --head promo-registry/<strategy_key> \
  --title "promote(registry): current_paper.<strategy_key>" \
  --body "Registry write gated by the operator squash-merged promotion manifest."
```

The operator merges this registry PR after `registry_guard` and the other required checks pass. No protection bypass is part of the promotion flow.

## 5. Reject path

To reject a promotion, close the `promo/<strategy_key>` PR without merging and leave the reason in a PR comment. On the next `RESEARCH_PROMOTION_BRIDGE=1` cycle preflight, the bridge polls open bridge-state records; a closed-but-unmerged PR is marked `rejected` and appended to `optionsr_logs/research/retest_queue.md` with:

```text
verdict: OPERATOR-REJECTED
queued_by: promotion_bridge
human_condition: <last PR comment body>
```

The strategy is then parked for a future retest/rework path rather than silently re-promoted.

## 6. Main branch ruleset to verify

`main` is protected by a GitHub **branch ruleset**, not by the legacy/classic branch-protection API. Therefore `gh api repos/CharlesC63/optionsrr/branches/main/protection` can return `404 Branch not protected` even while `main` is protected by the ruleset. The expected source of truth is:

```bash
gh api repos/CharlesC63/optionsrr/rules/branches/main
```

Before Gate 4/5, verify that this returns the ACTIVE ruleset `main-protection` (id `16496621`) and that it enforces:

- `pull_request`
- `required_status_checks`
- `required_linear_history`
- `non_fast_forward`
- `deletion`

LOCK-041's "already enabled, 8 required checks" (`optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:46-47`) refers to this ruleset; the set has grown since (see below). Operator direct pushes may print "Bypassed rule violations" because the operator is on the ruleset bypass list; that bypass is an emergency/operator capability, not part of the promotion flow.

The canonical machine-readable export is [`docs/architecture/rulesets/main-protection.json`](rulesets/main-protection.json), drift-checked against the live ruleset by `scripts/ci/check_ruleset_drift.py`; its invariants are pinned by `tests/scripts/test_ruleset_drift.py`, which is also where the per-check account of what the required set does and does not gate lives. As committed, that export lists these **20** contexts:

  - `autonomy_test_label_guard`
  - `check write_scope against charter`
  - `contract-compat`
  - `generated_trial_manifest_guard`
  - `guild_hook`
  - `import_linter`
  - `lint-doctrine-numbering`
  - `lint-doctrine-promotion`
  - `lock-ledger-disk-sync`
  - `lock-ratification-completeness`
  - `lock_integrity`
  - `lock_manifest_history`
  - `per_ticker_guard`
  - `promo_branch_guard`
  - `pytest`
  - `registry_guard`
  - `secret_scan`
  - `ship-rule`
  - `trial_manifest_guard`
  - `universe_lock`

Two naming notes. `check write_scope against charter` is the **job** name (`.github/workflows/quant_write_scope.yml:14`), not the workflow name `quant-write-scope` at `:1`; GitHub reports the job name as the status context, so the workflow name would never match. Listing it in the required set is what discharges LOCK-041 §D3 (`optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md:94-98`), which enumerates the required PR check set and names `quant-write-scope` as the quant-specific addition. `promo_branch_guard` is **not** LOCK-041's item — `grep -n promo_branch_guard optionsr_logs/decisions/LOCK-041_quant_worktree_infra.md` returns nothing. It belongs to LOCK-030 amendment 001 A1(c) (`optionsr_logs/decisions/LOCK-030_amendment_001_operator_squash_merge_promotion.md:24-27`, and the workflow header at `.github/workflows/promo_branch_guard.yml:3` cites the same source). An earlier revision of this document credited `promo_branch_guard` to LOCK-041; that was wrong and is corrected here.

Do **not** enable or rely on classic branch protection for this repo.

**Reconciliation rule (amended).** The previous wording required every ruleset edit to be "reconciled into `main-protection.json` in the same PR/LOCK". That is not literally satisfiable: the live ruleset is changed by an out-of-band `PUT` to the GitHub API, and no PR can contain an API mutation, so the doc/export edit and the live edit can never be the same atomic act. The satisfiable form:

1. Perform the live `PUT` **before** merging the PR that updates the export. This ordering is deliberate. PUT-first leaves the repo *understating* the perimeter (the doc claims fewer checks than are enforced) — a conservative error. Merge-first leaves it *overstating* (the doc claims checks that are not enforced) — manufactured assurance, which is the worse failure.
2. Regenerate and review: `python scripts/ci/check_ruleset_drift.py --write`, then inspect the diff.
3. Immediately after the merge, `python scripts/ci/check_ruleset_drift.py` must return exit `0`. A non-zero exit is unreconciled drift and must be closed before any further merge.

**Status when the 20-context export was written (2026-07-27).** The widening is not yet live. `gh api repos/CharlesC63/optionsrr/rulesets/16496621` returned the 9 contexts `contract-compat`, `import_linter`, `lock_integrity`, `per_ticker_guard`, `promo_branch_guard`, `pytest`, `registry_guard`, `ship-rule`, `universe_lock`, with `updated_at` `2026-07-13T01:22:47.941-04:00`. All 9 are a subset of the 20 above; the other 11 are the additions the operator must `PUT` **before** this change merges, per step 1. Until that PUT lands, `python scripts/ci/check_ruleset_drift.py` exits `1`, and the only content of the diff it prints is those 11 added contexts — the expected consequence of the PUT-first ordering, not a defect.

Step 3 is an operator action, not CI: `grep -rn check_ruleset_drift .github/` returns nothing, so no workflow runs the drift check. The reason it is not a required PR check is stated in the script itself (`scripts/ci/check_ruleset_drift.py:12-14`): reading a ruleset needs an admin-scoped token the default CI `GITHUB_TOKEN` lacks, so a blocking check would fail closed on every PR for lack of scope.

Other rule facts to preserve when editing the ruleset (do not weaken them): `strict_required_status_checks_policy: true` (branches must be up to date before merge — this is why the registry PR in §4 must be rebased on the approved `main`), `allowed_merge_methods: [squash, rebase]`, and the Admin `RepositoryRole` bypass actor (`bypass_mode: always`) that produces the operator's "Bypassed rule violations" message. The loop credential must never hold that bypass.

Do not export a merge-capable operator token to headless agents.

The loop credential should be scoped to creating/updating non-main refs and opening PRs only. The existing swarm launcher credential firewall is the precedent: `src/optionsr/agents/swarm/launcher.py:161-183` strips merge-capable token variables and isolates `GH_CONFIG_DIR`, allowing only a deliberately supplied low-scope token.

## 7. Operational notes

- `optionsr_logs/build_2026_07_10/iv_surface_validation.json` is unrelated v2 evidence and must not be swept into a promotion PR.
- `optionsr_logs/decisions/**` remains operator-only; staged governance drafts stay under `_staging/` until the operator hand-commits them.
- `P21_BUILD_AGENT_SPECS.js` is a spec document, not an executable script.
