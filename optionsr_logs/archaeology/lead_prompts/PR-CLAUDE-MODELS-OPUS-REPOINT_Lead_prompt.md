# PR-CLAUDE-MODELS-OPUS-REPOINT — Lead handoff

**Guild:** Devs / Infra (model-routing config; `models/registry.yaml` is written ONLY by
`scripts/promote.py` — LOCK-002 / LOCK-032).
**Effort:** ~15 min. One source-config edit → sole-writer registry regen → verify → PR.
**Do NOT self-merge.** Open the PR, report CI, stop. The operator merges.

---

## Why

Fable 5 (`claude-fable-5`) has been **decommissioned**. `config/claude_models.yaml` and the
mirrored `claude_models` block in `models/registry.yaml` still pin `primary: claude-fable-5`
for all three research-loop LLM roles — `hypothesis_agent`, `board_reviewer`, `audit_agent`.

Blast radius (from `src/optionsr/agents/research/auth.py:active_model`):
- `audit_agent` has `feature_flag_default: true`, so it resolves to the **dead model today**.
- `hypothesis_agent` / `board_reviewer` default OFF → they currently fall back to
  `claude-opus-4-8` (safe) — **but the instant `FABLE5_HYPOTHESIS=1` (generative mode) or
  `FABLE5_BOARD=1` is set, the first LLM call hard-fails**, because the fallback path is scoped
  to *safeguard-class 4xx* responses, not a model-not-found error.

Fix: repoint all three `primary` values to `claude-opus-4-8` (already the declared `fallback`).
This is literally "back to Opus" and is the prerequisite for ever turning on generative mode (049).

---

## Ground truth first (do not skip)

1. `git fetch origin && git log -1 --oneline origin/main`
2. Confirm still pinned: `git show origin/main:config/claude_models.yaml | grep -n 'primary:'`
   → expect **3× `claude-fable-5`**. If they already read `claude-opus-4-8`, STOP and report
   "already fixed" — make no PR.

## Step 0 — clear any stale worktree from a prior attempt (idempotent)

A previous attempt may have left an isolated `fix-claude-models-opus` worktree/branch + lock files.
Clear them (safe no-ops if absent; touches nothing else):

```bash
rm -f .git/worktrees/fix-claude-models-opus/HEAD.lock \
      .git/worktrees/fix-claude-models-opus/locked \
      .git/refs/heads/fix/claude-models-opus.lock 2>/dev/null || true
git worktree remove --force worktrees/fix-claude-models-opus 2>/dev/null || true
git branch -D fix/claude-models-opus 2>/dev/null || true
git worktree prune
```

## Scope — exact changes, nothing else

1. Branch off origin/main:
   ```bash
   git checkout -b fix/claude-models-opus origin/main
   ```
2. Edit `config/claude_models.yaml` — change the three `  primary: claude-fable-5` lines (under
   `hypothesis_agent`, `board_reviewer`, `audit_agent`) to `  primary: claude-opus-4-8`. Leave
   **everything else byte-identical**: `fallback`, `adaptive_reasoning`, `max_tokens_output`,
   `timeout_seconds`, `feature_flag`, `feature_flag_default`, and the entire `pricing:` block
   (the dormant `claude-fable-5` pricing key **stays** — removing it is out of scope).
   ```bash
   sed -i '' 's/^  primary: claude-fable-5$/  primary: claude-opus-4-8/' config/claude_models.yaml
   grep -n 'primary:' config/claude_models.yaml      # expect 3× claude-opus-4-8
   ```
3. Commit the source config:
   ```bash
   git add config/claude_models.yaml
   git commit -m "config(models): repoint claude_models primaries Fable 5 → Opus 4.8 (decommissioned)"
   ```
4. Regenerate the registry via the SOLE WRITER (LOCK-002 — never hand-edit `models/registry.yaml`):
   ```bash
   python scripts/promote.py --set-claude-models config/claude_models.yaml
   ```
   This rewrites the registry `claude_models` block and makes its own commit carrying the
   `X-Promoted-By: promote.py` trailer that `registry_guard.yml` requires. (It also emits an
   untracked promotion-log JSON under `optionsr_logs/promotions/` — expected; not part of the diff.)

## Verify

- `grep -n 'primary:' models/registry.yaml` → all three roles now `claude-opus-4-8`.
- `git diff --stat origin/main` → **exactly two committed files**: `config/claude_models.yaml`
  and `models/registry.yaml`. Nothing else.
- Routing tests stay green (they build their own inline fixtures, so the real-config change
  must not affect them):
  ```bash
  pytest tests/agents/research/test_auth_resolve_model.py \
         tests/agents/research/test_fable5_safeguard_fallback.py -q
  ```
- Sanity: `active_model("audit_agent", environ={})` now resolves to `claude-opus-4-8` with no
  flag flips.

## PROGRESS.md (Stop hook will block otherwise)

Append a short dated section: the three primaries repointed Fable 5 → Opus 4.8, registry
regenerated via `promote.py` (LOCK-002), rationale = Fable 5 decommissioned, and that the
feature flags, flag names, fallbacks, and pricing key were left untouched.

## Open the PR — do not merge

```bash
git push -u origin fix/claude-models-opus
gh pr create --fill   # or a short body: "LOCK-002 sole-writer regen; Fable 5 decommissioned → Opus 4.8"
```
Report the PR number and CI status. Operator merges.

## Guardrails / out of scope

- Do **NOT** rename the feature flags `FABLE5_HYPOTHESIS` / `FABLE5_BOARD` / `FABLE5_AUDIT` —
  they are env-var names read generically by `auth.py` and asserted by tests; renaming breaks
  code. (A cosmetic rename is a separate, later decision.)
- Do **NOT** hand-edit `models/registry.yaml` — `promote.py` is the only legal writer.
- Do **NOT** edit historical docs, logs, decision records, or handoffs that mention Fable 5 —
  those are immutable history.
- Do **NOT** flip any feature flag on, touch `optionsr_logs/trial_manifest.json`, or bundle the
  separate Charter-v2 spec lags (`.claude/agents/lead-a|b|c.md` v1 sleeve names, the
  `contracts.py` "IBKR account identifier" string). Those are a different handoff.
