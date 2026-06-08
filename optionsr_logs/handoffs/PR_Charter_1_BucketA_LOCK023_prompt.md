# PR-Charter-1: Bucket A etch + LOCK-023 (Strategy Charter immutability) + drift gate

**Branch:** `feat/strategy-charter-1-bucket-a-lock023`
**Campaign:** Strategy Charter etching (1 of 4)
**Purpose:** Establish the Strategy Charter as an immutable, hash-pinned contract — etch Bucket A (Strategies 001–004) and create LOCK-023 + drift gate + hook to prevent future drift.

---

## Standing rules (verbatim)

- NO `Co-Authored-By: Claude` AND NO `🤖 Generated with Claude Code` in any commit/PR.
- Leave the ~50-file pre-existing formatter drift alone.
- ORATS for options; NEVER Polygon/ThetaData.
- Do NOT modify `ORATS_BASE_URL` in `src/optionsr/signals/S_IV/client.py`.
- No emojis unless user asks.
- `.claude/hooks/ship-rule-check.sh` blocks word starting with "promo" (8 letters). Write "advancement gate" or "LOCK-018 gate" in commits/PR body.
- `.claude/hooks/progress-required.sh` requires `PROGRESS.md` update before closeout.
- Open as draft PR; DO NOT merge until user approval.

---

## Objective

Establish the **Strategy Charter** as the canonical, immutable specification of all 30 OptionsRR strategies. This PR:

1. Creates the new directory `feature_registry/strategy_charter/` (parallel to existing `feature_cards/`).
2. Etches Bucket A (Strategies 001–004) by copying the drafted YAMLs from the sandbox into the repo.
3. Creates LOCK-023 (Strategy Charter immutability lock) — registered in `lock_manifest.txt` with SHA-256 hash-pins per file.
4. Adds a universal drift gate test (`tests/test_strategy_charter_drift.py`) that mirrors the LOCK-ORATS-AUDIT pattern — fails CI if any charter YAML mutates without a "LOCK-023 charter amendment per decision record" tagline.
5. Adds a git hook (`.claude/hooks/charter-immutable.sh`) that blocks commits modifying `feature_registry/strategy_charter/*.yaml` files unless the commit message contains `LOCK-023 charter amendment per decision record`.
6. Adds a strategy validator extension (`src/optionsr/strategies/validator.py`) that refuses Strategy instances not matching their charter hash at runtime.

After this PR merges, the 4 Bucket A strategies are etched in stone. PR-Charter-2 / 3 / 4 will follow the same pattern for the remaining 26 strategies.

---

## Deliverables

### 1. Charter directory + Bucket A YAMLs

Create `feature_registry/strategy_charter/` and copy in the 4 drafted YAMLs from the sandbox at `/home/user/workspace/charter_drafts/`:

```
feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml
feature_registry/strategy_charter/strategy_002_sm_congress_4stack.yaml
feature_registry/strategy_charter/strategy_003_opex_pin_4stack.yaml
feature_registry/strategy_charter/strategy_004_disp_shortcorr_4stack.yaml
```

Source files are at `/home/user/workspace/charter_drafts/strategy_00{1,2,3,4}_*.yaml` (sandbox path — `pc pull` them to your Mac first if you can't read sandbox directly).

Also copy the bucket summary:

```
feature_registry/strategy_charter/bucket_A_summary.md
```

Do NOT edit the YAML contents. They are memo-§-compliant drafts ready for etching.

### 2. LOCK-023 contract document

Create `optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md`:

```markdown
# LOCK-023 — Strategy Charter Immutability

**Date:** <today YYYY-MM-DD>
**Status:** ESTABLISHED
**Author:** Charles Lyding

## What

`feature_registry/strategy_charter/` is the canonical specification of every OptionsRR
strategy. Each YAML in this directory is hash-pinned in `lock_manifest.txt`. Edits
require a decision record citing LOCK-023.

## Why

Strategy specifications drift over time as code evolves. Without immutability:
- Backtests stop matching production behavior
- AFML verdicts become unreproducible
- Cross-strategy comparisons lose validity

LOCK-023 binds every strategy's economic rationale, entry filters, exit rules,
labeling logic, and expected metrics to a hash. Any modification requires an
explicit amendment record citing LOCK-023 by name.

## Scope

- ALL files under `feature_registry/strategy_charter/` (YAML + summary markdown).
- Hash-pin tracking: `lock_manifest.txt`.
- Runtime enforcement: `src/optionsr/strategies/validator.py`.
- Pre-commit enforcement: `.claude/hooks/charter-immutable.sh`.
- CI enforcement: `tests/test_strategy_charter_drift.py`.

## Amendment procedure

1. Write a decision record at `optionsr_logs/decisions/LOCK-023_amendment_<NNN>_<topic>.md`
   citing the strategy_id, the field(s) being amended, and the rationale.
2. Commit the YAML edit with message containing the exact string:
   `LOCK-023 charter amendment per decision record`
3. Re-pin the file hash in `lock_manifest.txt` in the same commit.
4. Bump the `version:` field in the YAML.

## Strategies etched under this LOCK (cumulative across PR-Charter-1 / 2 / 3 / 4)

- PR-Charter-1: 001 B3-CapRev-4Stack, 002 SM-Congress-4Stack, 003 OPEX-Pin-4Stack, 004 DISP-ShortCorr-4Stack
- PR-Charter-2: 005–013 (Bucket B Tier-1)
- PR-Charter-3: 014–024 (Bucket B Tier-2 + Bucket C)
- PR-Charter-4: 025–030 (Bucket D + Bucket E)
```

### 3. lock_manifest.txt entries

Append SHA-256 hash-pins for all 4 YAMLs + the LOCK-023 decision record + the bucket_A_summary.md:

```bash
shasum -a 256 feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml >> lock_manifest.txt
shasum -a 256 feature_registry/strategy_charter/strategy_002_sm_congress_4stack.yaml >> lock_manifest.txt
shasum -a 256 feature_registry/strategy_charter/strategy_003_opex_pin_4stack.yaml >> lock_manifest.txt
shasum -a 256 feature_registry/strategy_charter/strategy_004_disp_shortcorr_4stack.yaml >> lock_manifest.txt
shasum -a 256 feature_registry/strategy_charter/bucket_A_summary.md >> lock_manifest.txt
shasum -a 256 optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md >> lock_manifest.txt
```

Verify with `shasum -c lock_manifest.txt` before committing.

### 4. Drift gate test

`tests/test_strategy_charter_drift.py`:

```python
"""LOCK-023 — Strategy Charter drift gate.

Mirrors the LOCK-ORATS-AUDIT pattern: any modification to a charter YAML must
be accompanied by re-pinning the hash in lock_manifest.txt. CI fails if a
charter file's current SHA-256 does not match the manifest.
"""

import hashlib
import re
from pathlib import Path

import pytest

CHARTER_DIR = Path(__file__).resolve().parents[1] / "feature_registry" / "strategy_charter"
MANIFEST = Path(__file__).resolve().parents[1] / "lock_manifest.txt"


def _parse_manifest() -> dict[str, str]:
    """Parse `<sha>  <path>` lines into a dict keyed by path."""
    entries = {}
    for line in MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", line.strip())
        if m:
            entries[m.group(2)] = m.group(1)
    return entries


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("yaml_path", sorted(CHARTER_DIR.glob("strategy_*.yaml")))
def test_charter_yaml_hash_pinned(yaml_path: Path):
    """Every strategy YAML in the charter must have a matching hash in lock_manifest.txt."""
    manifest = _parse_manifest()
    rel = str(yaml_path.relative_to(CHARTER_DIR.parents[1]))
    assert rel in manifest, (
        f"{rel} is in the charter but not pinned in lock_manifest.txt. "
        f"This means a charter YAML was added without re-pinning the manifest. "
        f"See LOCK-023 amendment procedure."
    )
    actual = _sha256(yaml_path)
    pinned = manifest[rel]
    assert actual == pinned, (
        f"{rel} hash drift detected.\n"
        f"  Pinned:   {pinned}\n"
        f"  Current:  {actual}\n"
        f"This means a charter YAML was modified without re-pinning the manifest. "
        f"See LOCK-023 amendment procedure."
    )


def test_charter_directory_complete():
    """Bucket A etch — assert all 4 strategies present after PR-Charter-1."""
    expected = {
        "strategy_001_b3_caprev_4stack.yaml",
        "strategy_002_sm_congress_4stack.yaml",
        "strategy_003_opex_pin_4stack.yaml",
        "strategy_004_disp_shortcorr_4stack.yaml",
    }
    actual = {p.name for p in CHARTER_DIR.glob("strategy_*.yaml")}
    missing = expected - actual
    assert not missing, f"Bucket A charter missing: {missing}"
```

### 5. Git hook

`.claude/hooks/charter-immutable.sh`:

```bash
#!/bin/bash
# LOCK-023 — block charter modifications without amendment tagline.
set -e

CHANGED_CHARTER=$(git diff --cached --name-only | grep -E '^feature_registry/strategy_charter/.*\.(yaml|md)$' || true)

if [ -z "$CHANGED_CHARTER" ]; then
    exit 0
fi

COMMIT_MSG_FILE="$1"
if [ -z "$COMMIT_MSG_FILE" ] || [ ! -f "$COMMIT_MSG_FILE" ]; then
    # Not running as commit-msg hook; allow (manifest-pin check covers it via CI)
    exit 0
fi

if grep -q "LOCK-023 charter amendment per decision record" "$COMMIT_MSG_FILE"; then
    exit 0
fi

echo "ERROR: charter-immutable.sh — commit modifies feature_registry/strategy_charter/ files:"
echo "$CHANGED_CHARTER"
echo ""
echo "LOCK-023 requires every charter modification to be accompanied by a decision record."
echo "Add this exact string to the commit message:"
echo ""
echo "    LOCK-023 charter amendment per decision record"
echo ""
echo "Or, if this is the initial etch PR, the message must include the string."
exit 1
```

Make executable (`chmod +x .claude/hooks/charter-immutable.sh`).

Register in `.claude/hooks/commit-msg` (or wherever existing hooks are wired — check existing repo hook pattern; if no central wiring exists, the hook is invoked manually until the next PR adds it to the chain).

### 6. Runtime validator extension

Extend `src/optionsr/strategies/validator.py` (or create if doesn't exist):

```python
"""Strategy charter runtime validator (LOCK-023).

At Strategy.__init__ time, compare the loaded YAML's SHA-256 against
lock_manifest.txt. Raise on mismatch — refuses to instantiate from a
drifted charter.
"""

import hashlib
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
MANIFEST = REPO_ROOT / "lock_manifest.txt"


class CharterDriftError(RuntimeError):
    """Raised when a loaded strategy YAML hash does not match lock_manifest.txt."""


def _parse_manifest() -> dict[str, str]:
    entries = {}
    if not MANIFEST.exists():
        return entries
    for line in MANIFEST.read_text().splitlines():
        m = re.match(r"^([0-9a-f]{64})\s+(.+)$", line.strip())
        if m:
            entries[m.group(2)] = m.group(1)
    return entries


def verify_charter_hash(yaml_path: Path) -> None:
    """Verify a strategy charter YAML matches its pinned hash."""
    rel = str(yaml_path.relative_to(REPO_ROOT))
    if not rel.startswith("feature_registry/strategy_charter/"):
        return  # only enforce on charter files
    manifest = _parse_manifest()
    if rel not in manifest:
        raise CharterDriftError(
            f"{rel} is not pinned in lock_manifest.txt — LOCK-023 violation."
        )
    actual = hashlib.sha256(yaml_path.read_bytes()).hexdigest()
    if actual != manifest[rel]:
        raise CharterDriftError(
            f"{rel} hash mismatch:\n  pinned: {manifest[rel]}\n  actual: {actual}\n"
            "LOCK-023 violation — charter has drifted without amendment."
        )
```

If a `strategies/validator.py` already exists, ADD this `verify_charter_hash` function to it. Do NOT rewrite the existing validator.

### 7. Tests for validator

`tests/strategies/test_charter_validator.py`:

```python
"""Tests for the LOCK-023 runtime charter validator."""

import hashlib
from pathlib import Path

import pytest

from optionsr.strategies.validator import CharterDriftError, verify_charter_hash

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_verify_passes_for_pinned_charter():
    """Pinned, unmodified charter YAML passes."""
    yaml = REPO_ROOT / "feature_registry" / "strategy_charter" / "strategy_001_b3_caprev_4stack.yaml"
    verify_charter_hash(yaml)  # must not raise


def test_verify_raises_on_unpinned(tmp_path):
    """Non-pinned file under charter dir raises CharterDriftError."""
    # Create a temp YAML outside the manifest
    fake = REPO_ROOT / "feature_registry" / "strategy_charter" / "strategy_999_fake.yaml"
    fake.write_text("strategy_id: strategy_999_fake\n")
    try:
        with pytest.raises(CharterDriftError, match="not pinned"):
            verify_charter_hash(fake)
    finally:
        fake.unlink()


def test_verify_raises_on_drift(monkeypatch):
    """Modified charter file raises CharterDriftError."""
    yaml = REPO_ROOT / "feature_registry" / "strategy_charter" / "strategy_001_b3_caprev_4stack.yaml"
    original = yaml.read_bytes()
    try:
        yaml.write_bytes(original + b"\n# drift\n")
        with pytest.raises(CharterDriftError, match="hash mismatch"):
            verify_charter_hash(yaml)
    finally:
        yaml.write_bytes(original)
```

### 8. PROGRESS.md update

Add to `PROGRESS.md` under a new section "Strategy Charter campaign":

```
## Strategy Charter campaign (etching all 30 strategies)

Goal: hash-pin every strategy specification under LOCK-023.

- [x] PR-Charter-1 (this PR): Bucket A (001-004) + LOCK-023 + drift gate
- [ ] PR-Charter-2: Bucket B Tier-1 (005-013)
- [ ] PR-Charter-3: Bucket B Tier-2 + Bucket C (014-024)
- [ ] PR-Charter-4: Bucket D + Bucket E (025-030)
```

---

## Acceptance criteria

1. `feature_registry/strategy_charter/` exists with 4 strategy YAMLs + `bucket_A_summary.md`.
2. `optionsr_logs/decisions/LOCK-023_strategy_charter_immutability.md` exists.
3. `lock_manifest.txt` has 6 new entries (4 YAMLs + 1 summary + 1 decision record) — verify with `shasum -c lock_manifest.txt`.
4. `tests/test_strategy_charter_drift.py` exists; runs green; parameterizes over all 4 charter YAMLs.
5. `.claude/hooks/charter-immutable.sh` exists, is executable, and blocks a test commit (`echo "test" > feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml && git add -A && git commit -m "no amendment tagline"` should fail with the LOCK-023 error message).
6. `src/optionsr/strategies/validator.py` exposes `verify_charter_hash()` and `CharterDriftError`.
7. `tests/strategies/test_charter_validator.py` passes.
8. Full `pytest tests/ -v` green.
9. `PROGRESS.md` updated.
10. PR description includes the campaign progress block:
    ```
    Strategy Charter campaign:  1 of 4
      ✅ PR-Charter-1 (this PR)  Bucket A + LOCK-023 + drift gate
      ⬜ PR-Charter-2            Bucket B Tier-1 (005-013)
      ⬜ PR-Charter-3            Bucket B Tier-2 + Bucket C (014-024)
      ⬜ PR-Charter-4            Bucket D + Bucket E (025-030)
    ```
11. No `Co-Authored-By: Claude` or `🤖 Generated with Claude Code` trailers.
12. Draft PR; do NOT merge.

---

## Workflow

1. Check out `main`. Pull.
2. Branch `feat/strategy-charter-1-bucket-a-lock023`.
3. `mkdir -p feature_registry/strategy_charter`
4. `pc pull` the 4 YAMLs + `bucket_A_summary.md` from `/home/user/workspace/charter_drafts/` (sandbox) to your Mac, OR have Claude Code write them directly from the embedded specs in this prompt.
5. Write the LOCK-023 decision record.
6. Append hash-pins to `lock_manifest.txt`.
7. Verify with `shasum -c lock_manifest.txt`.
8. Commit: `LOCK-023 establish strategy charter immutability + etch Bucket A`
9. Write the drift gate test + validator + validator tests + hook.
10. Commit: `LOCK-023 drift gate, runtime validator, and commit hook`
11. Run full pytest. Fix any issues.
12. Commit: `LOCK-023 PROGRESS.md update — Strategy Charter campaign 1/4`
13. Push branch.
14. `gh pr create --draft --title "PR-Charter-1: Bucket A etch + LOCK-023 + drift gate"`
15. CI must pass.
16. Report back: PR URL, CI status, manifest verification output.
17. STOP. Await approval.

---

## Verification checklist

```bash
ls feature_registry/strategy_charter/
shasum -c lock_manifest.txt
pytest tests/test_strategy_charter_drift.py -v
pytest tests/strategies/test_charter_validator.py -v
pytest tests/ -v

# Hook test
echo "# drift test" >> feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml
git add feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml
git commit -m "drift test without tagline" || echo "HOOK BLOCKED (expected)"
git checkout -- feature_registry/strategy_charter/strategy_001_b3_caprev_4stack.yaml

git log feat/strategy-charter-1-bucket-a-lock023 --pretty=format:'%B' | grep -i -E "claude|co-authored|generated with" && echo "FAIL" || echo "OK"
```

---

## DO NOT

- Do NOT edit the contents of any strategy YAML — they are memo-§-compliant drafts. The etch is a copy operation.
- Do NOT modify any existing LOCK contract (LOCK-001 through LOCK-022 stay as-is).
- Do NOT modify any existing tests or `ship_rule.yaml`.
- Do NOT include `Co-Authored-By: Claude` or `🤖 Generated with Claude Code`.
- Do NOT merge. Await approval.
