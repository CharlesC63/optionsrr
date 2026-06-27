## Summary

This PR restores the M0.3 CI baseline by addressing the three independent root causes identified on `main` at `ba6e973`:

1. **RC-1 — lock manifest gap:** `LOCK-038_folded_into_LOCK-040.md` exists under `optionsr_logs/decisions/` but was missing from `lock_manifest.txt`.
2. **RC-2 — `config/universe.yaml` hash drift:** the working bytes drifted from the LOCK-009 SHA256 pin.
3. **RC-3 — CLAUDE.md ↔ guild allowlist drift:** CLAUDE.md was missing the `## Guild allow/deny` section and required backtick-quoted path globs mirrored by `.claude/guild_allowlists.yaml`.

## RC-1 — lock manifest gap

Exact line for the operator to append to `optionsr_logs/decisions/lock_manifest.txt`:

```text
ea61d9878dc9f87550e59c3ee3c21e468def6693b0e2084604f6dbf7100538ee  LOCK-038_folded_into_LOCK-040.md
```

Lead deliverable for review: `tmp/lock_manifest_patch.txt` contains the same one-line sha256sum-format entry. Per write-scope rules, Lead did not write under `optionsr_logs/decisions/**`.

## RC-2 — universe drift decision

Branch A. The drift was non-substantive for universe membership, so this PR restores the LOCK-009-pinned bytes for `config/universe.yaml`.

Diff summary from `tmp/universe_drift.diff`:

```diff
-# Owner: Lead-Platform (Devs Guild)
+# Owner: operator (LOCK-040 authority: operator)
```

Ticker summary from `tmp/universe_drift_analysis.md`:

- Added tickers: 0
- Removed tickers: 0
- Reordered tickers: 0
- Pinned ticker count: 113
- Drifted ticker count: 113
- Whitespace/newline-only differences: none detected

The restored file hashes to the LOCK-009 expected SHA256:

```text
71b269818da540590fd9b3147d3fce6b41876b6a3740c336503aad28067783e1  config/universe.yaml
```

## RC-3 — guild allowlist mirror

CLAUDE.md now includes `## Guild allow/deny` immediately after `## Authority & write_scope`, with the required allow/deny globs as exact backtick-quoted tokens:

- Quant guilds: `src/optionsr/sleeves/**`, `src/optionsr/signals/**`, `src/optionsr/indicators/**`, `feature_registry/**`, `notebooks/research/**`; deny `src/optionsr/agents/**`, `infra/**`, `models/registry.yaml`
- Platform: `src/optionsr/contracts.py`, `src/optionsr/lib/**`
- Infra: `infra/**`, `models/registry.yaml`
- Runtime: `src/optionsr/agents/**`

`.claude/guild_allowlists.yaml` was verified to already contain the required globs under the corresponding guild keys and to carry the audited platform carve-out `src/optionsr/agents/swarm/**` under `lead-platform.carveouts` only.

## Protected-path confirmation

- No LOCK file was modified by Lead.
- No `.github/workflows/*.yml` file was modified.
- No file under `optionsr_logs/decisions/**` was modified by Lead; the manifest append is operator-scoped and represented by `tmp/lock_manifest_patch.txt`.

## Validation

Local checks run by Lead (workflow logic executed against the branch):

```text
lock_integrity (manifest + LOCK-038 patch line appended): GREEN
universe_lock  (config/universe.yaml + config/universe_v2.yaml): GREEN
guild_hook     (bash tests/hooks/test_guild_check.sh): GREEN (5 passed)
guild_hook     (pytest swarm guild-check + allowlist drift): GREEN (23 passed)
pytest         (full suite, no -k/-m filters): 3628 passed, 16 skipped, 2 xfailed, 0 failed
per_ticker_guard (real per_ticker_lint.py — runs because RC-2 touches universe.yaml): GREEN (113 files)
```

Previously-green workflows confirmed unaffected by this PR's two changed files
(`CLAUDE.md`, `config/universe.yaml`):

- `per_ticker_guard` runs its real linter on `config/universe.yaml` changes and passes (113 per-ticker files validated; no `feature_registry/per_ticker/*.yaml` touched, so the LOCK-013 frac_diff trailer sub-check is skipped).
- `quant_write_scope` skips: branch `pr-ci-baseline-001` is not a `quant/<id>` branch.
- `contract-compat` no-ops: `src/optionsr/contracts.py` / `stable.py` untouched.
- `evidence_chain`, `import_linter`, `secret_scan`, `registry_guard`, `generated_trial_manifest_guard`, `ship-rule` are not sensitive to the two changed files.

### Note on local pytest environment (does not affect CI)

On this macOS workstation, the uv-managed CPython honors the `UF_HIDDEN`
filesystem flag that uv sets on `.venv/.../site-packages/*.pth`, so its
`site.py` skips the editable `optionsr` `.pth` and subprocess-spawning tests
(`tests/scripts/test_compute_ship_metrics.py`) see `ModuleNotFoundError:
optionsr`. This is macOS-only: on Linux CI runners `st_flags` is `0`, the
`.pth` is honored, and the package imports normally. With the flag cleared
(mirroring Linux) the full suite passes `3628 passed, 16 skipped, 2 xfailed,
0 failed`. No source/test change is required or in scope.
