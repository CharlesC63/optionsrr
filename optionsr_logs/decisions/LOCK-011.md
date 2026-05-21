# LOCK-011 · `optionsr_logs/trial_manifest.json` trial counter — sole legal writer is `scripts/log_trial.py`
Date: 2026-05-21
Status: ACTIVE

## Decision

`optionsr_logs/trial_manifest.json` is the authoritative, append-only trial
counter for OptionsRR.  Every sleeve backtest that passes preflight MUST
increment `N` exactly once via `scripts/log_trial.py --increment` before
writing the ship-run JSON.  `N` feeds the DSR (Deflated Sharpe Ratio) formula
in `src/optionsr/lib/afml/dsr.py`; without an honest `N` the multi-testing
penalty is invalid and any DSR gate comparison is corrupted.

**Canonical path:** `optionsr_logs/trial_manifest.json`

This path is authoritative.  The Phase 9 Lead-A kickoff prompt §"N (trial
counter)" referenced `data/trial_manifest.txt` as a candidate path; that
reference is superseded by Manual §5 line 906 (`optionsr_logs/trial_manifest.json`).
No doc amend is required for the Manual; the kickoff prompt's wording was
advisory only.

**Writers.** `scripts/log_trial.py` is the **only** allowed writer.  No human,
no Quant subagent, no Devs subagent, and no runtime node may edit this file
directly.  CI workflow `trial_manifest_guard.yml` rejects any commit that
modifies `optionsr_logs/trial_manifest.json` without an
`X-Trial-Logged-By: log_trial.py` trailer on every commit that touches it.

This mirrors LOCK-002 (`scripts/promote.py` is the sole legal writer for
`models/registry.yaml`).

**Readers.** Any party may read the manifest to inspect `N` or the history
array; `--read` and `--history` flags do not require special authorization.

## Schema

```json
{
  "n": <int>,
  "history": [
    {
      "n": <int>,
      "ts": "<ISO-8601 UTC>",
      "git_commit": "<40-char SHA or 'unknown'>",
      "caller": "<argv[0] basename or 'unknown'>"
    }
  ]
}
```

- `n` is the current trial count (non-negative integer).
- `history` is append-only; entries are never deleted or reordered.
- `n` is strictly monotonic: each increment produces `n_new = n_old + 1`.
- No `--decrement` and no `--set` operation exists.  If a trial is aborted
  post-increment the `N` slot is consumed (analogous to a burned ISBN); the
  history record is left in place as an audit trail.

## Atomic-increment semantics

`scripts/log_trial.py --increment` performs:
1. Acquire advisory `fcntl.flock(LOCK_EX)` on `<manifest>.lock`.
2. Read current manifest (initialise to `{"n": 0, "history": []}` if absent).
3. Compute `new_n = current_n + 1`.
4. Append history record `{n, ts, git_commit, caller}`.
5. Write to a tempfile in the same directory (`os.mkstemp`).
6. `os.replace(tmp, manifest)` — atomic on POSIX.
7. Release lock; delete `.lock` file.

A crash between steps 5 and 6 leaves a `.trial_manifest_tmp_*.json` stray in
`optionsr_logs/`; it is safe to delete.  `N` is never partially written.

## First-call behaviour

`--read`, `--increment`, and `--history` all initialise the manifest to
`{"n": 0, "history": []}` if the file is absent.  For the canonical repo,
the manifest is pre-committed at `n=0` alongside this LOCK file (PR-Q.0.1),
so the first-call init path is only exercised in test environments.

## Evidence

- LOCK-002 (sole-legal-writer pattern for `models/registry.yaml` via
  `scripts/promote.py`; this LOCK mirrors that pattern).
- LOCK-001 §"Devs Infra allow-list" (`scripts/` family, parallel to
  `scripts/promote.py`).
- `OptionsRR_CLAUDE_MANUAL.md` §5 line 906 (canonical manifest path).
- Phase 9 preflight blocker 1: `scripts/log_trial.py` absent → DSR invalid
  for Sleeve A; surfaced in PR #51 squash `2e5c94e`.

## Conditions (revoke if X happens)

Revoke only if the trial-counting mechanism is replaced by a database or
external service — in which case the replacement must itself be referenced in a
successor LOCK.  The principle — that every trial increment is auditable and
that `N` is monotonic — must survive any successor mechanism.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
