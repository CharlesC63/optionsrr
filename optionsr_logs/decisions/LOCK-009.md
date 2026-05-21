# LOCK-009 · `config/universe.yaml` pinned by SHA256; mutation requires explicit re-lock PR
Date: 2026-05-18
Status: ACTIVE

## Decision

The 113-ticker trading universe at `config/universe.yaml` is the canonical source
of truth for every signal-eligibility decision in OptionsRR. Any change to its
content — adding a ticker, removing a ticker, editing a bucket, bumping
`schema_version` or `version` — is a material decision that must be audited.

To enforce this, `config/universe.yaml` is hashed with SHA256 and pinned in this
LOCK file:

    d1c5317d71600871d6c7986536568d22ee36ff0e66dfbf67ff6cd57777b34062  config/universe.yaml

A new CI check `universe_lock` (in `.github/workflows/universe_lock.yml`) runs
on every PR to `main` and every push to `main`. The check fails if the SHA256
of the working copy of `config/universe.yaml` does not match the hash recorded
above.

## Mutation procedure

To legally change `config/universe.yaml`, a PR MUST in the same commit-range:

1. Edit `config/universe.yaml`.
2. Bump `version` and `last_updated` inside the YAML.
3. Compute the new SHA256:

       shasum -a 256 config/universe.yaml

4. Update this LOCK-009.md to record the new hash.
5. Update `optionsr_logs/decisions/lock_manifest.txt` so the hash of the
   modified LOCK-009.md is correct (`lock_integrity` will otherwise fail).

The PR description MUST justify the universe change (e.g. "added new IPO XYZ
after 30-day liquidity check") and tag the Lead-Platform reviewer. There is no
automation that can mutate `config/universe.yaml` — the operation is
human-only.

## Evidence

- `config/universe.yaml` header comment now references LOCK-009 directly
  (amended in PR-Q.0.5 — previously said "NOT YET locked").
- Universe drift is a known silent contributor to look-ahead bias and
  survivorship bias in walk-forward backtests; pinning it removes an entire
  class of "we silently dropped DDOG between fold-3 and fold-4" failures.
- Mirrors the LOCK-002 pattern used for `models/registry.yaml`
  (`registry_guard` only allows writes signed by `scripts/promote.py`).

## Conditions (revoke if X happens)

Revoke only if the universe definition is moved out of YAML into a database
(in which case the check would be reformulated against a DB row checksum, not
removed). The principle — that adding or removing a ticker requires an
explicit, auditable PR — must survive any successor mechanism.

## Signatures

- Auditor: Charles Lyding
- Tester:  Charles Lyding
- Risk:    Charles Lyding
