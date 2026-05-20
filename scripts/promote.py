"""scripts/promote.py — sole legal writer for ``models/registry.yaml``.

S3 / artifact storage context
------------------------------
``s3://optionsrr-models/`` lives in AWS account 569016464204, region us-east-1.
It is assumed provisioned out-of-band; Terraform ships in a follow-up PR (see
``docs/infra/s3_bootstrap.md``).  AWS profile ``optionsrr`` must be configured
via ``aws configure --profile optionsrr`` with credentials Charles provides.
``promote.py`` does **not** upload artifacts — it only records the URI.  Both
``s3://`` and ``file://`` URIs are accepted so Stage 1 (Regime model build) can
fall back to a local artifact path if S3 is not yet available.

Usage
-----
    python scripts/promote.py \\
        --slot current_paper \\
        --key regime_v0_1_0 \\
        --artifact-uri s3://optionsrr-models/_regime/v0.1.0/model.joblib \\
        [--metrics-json path/to/metrics.json] \\
        [--lock-ref LOCK-006] \\
        [--artifact-sha256 hmm.pkl=74127b25...ba9bdf6] \\
        [--artifact-sha256 lightgbm.txt=f3a8ca13...afbbba4] \\
        [--force]

Slots
-----
current_paper   — paper-trading slot; default promotion target
current_live    — live slot; requires Board PASS + Charles approval upstream
cemetery        — retired / failed models

Registry guard
--------------
After writing ``models/registry.yaml`` the script creates a git commit whose
message carries the ``X-Promoted-By: promote.py`` trailer required by
``.github/workflows/registry_guard.yml`` (LOCK-002).

Atomic write guarantee
-----------------------
The script reads the current YAML, modifies the in-memory dict, then writes to
a temp file in the same directory and atomically replaces the original via
``os.replace``.  This means a crash mid-write never leaves a partially written
registry.

Duplicate-key policy
--------------------
Promoting a key that already exists in the same slot is rejected unless
``--force`` is passed.  ``--force`` overwrites the existing entry.

Ownership check
---------------
Before committing, the script inspects every commit on the current branch (vs
``origin/main``) that touches ``models/registry.yaml``.  If any commit that is
NOT authored by this script is found to have modified the file, the script
aborts — ``promote.py`` must own the only diff to that file on any given branch.

Artifact sha256 manifest
------------------------
``--artifact-sha256 <filename>=<sha256>`` is repeatable.  When supplied for
``current_paper`` or ``current_live`` slots (at least one is required), each
entry is written to the ``artifact_sha256:`` dict under the registry entry.
``<sha256>`` must be exactly 64 lowercase hex characters.  Filenames must not
contain ``/`` and must not be empty.  Duplicate filenames in a single invocation
are rejected.

Optional S3 re-verification (``--verify-artifacts``) is deferred:
TODO(PR-P.2.1.1): stream each S3 artifact through hashlib.sha256 and compare
against the supplied hash.  Design: boto3 ``get_object`` → chunked read (64 KiB)
→ hashlib update → compare digest.  Fail fast on first mismatch.

LOCK reference
--------------
LOCK-001 (three-group invariants — Infra owns registry write path)
LOCK-002 (``models/registry.yaml`` is the A→B firewall; only promote.py writes)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTRY_PATH = REPO_ROOT / "models" / "registry.yaml"
PROMOTIONS_LOG_DIR = REPO_ROOT / "optionsr_logs" / "promotions"

VALID_SLOTS = {"current_paper", "current_live", "cemetery"}

# Slots that require at least one --artifact-sha256 entry (LOCK-002).
SHA256_REQUIRED_SLOTS = {"current_paper", "current_live"}

# Exactly 64 lowercase hex characters.
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

# ---------------------------------------------------------------------------
# Registry I/O
# ---------------------------------------------------------------------------


def _load_registry() -> dict[str, Any]:
    """Read the current registry YAML.  Returns an empty skeleton if the file
    is missing or zero-length (bootstrap case)."""
    if not REGISTRY_PATH.exists() or REGISTRY_PATH.stat().st_size == 0:
        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
    with REGISTRY_PATH.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if data is None:
        return {"current_paper": {}, "current_live": {}, "cemetery": {}}
    if not isinstance(data, dict):
        raise ValueError(
            f"models/registry.yaml top-level must be a mapping, got {type(data).__name__}"
        )
    # Ensure all three slot keys exist
    for slot in VALID_SLOTS:
        data.setdefault(slot, {})
    return data


def _write_registry_atomic(data: dict[str, Any]) -> None:
    """Write *data* to ``models/registry.yaml`` atomically via a temp file."""
    REGISTRY_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=REGISTRY_PATH.parent, prefix=".registry_tmp_", suffix=".yaml"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            yaml.safe_dump(data, fh, default_flow_style=False, sort_keys=True)
        os.replace(tmp_path, REGISTRY_PATH)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ---------------------------------------------------------------------------
# Git helpers
# ---------------------------------------------------------------------------


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(REPO_ROOT), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def _branch_commits_touching_registry() -> list[str]:
    """Return SHAs of commits on the current branch (vs origin/main) that
    touched ``models/registry.yaml``.  Returns an empty list if origin/main
    is not reachable (fresh repo / no remote)."""
    result = _git(
        "log",
        "--format=%H",
        "origin/main..HEAD",
        "--",
        "models/registry.yaml",
        check=False,
    )
    if result.returncode != 0:
        # origin/main may not exist locally (fresh clone / no network) — skip check
        return []
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _commit_has_promote_trailer(sha: str) -> bool:
    """Return True if the commit message for *sha* carries the promote.py trailer."""
    result = _git("log", "-1", "--format=%B", sha)
    msg = result.stdout
    for line in msg.splitlines():
        stripped = line.strip()
        if stripped in (
            "Signed-off-by: promote.py",
            "X-Promoted-By: promote.py",
        ):
            return True
    return False


def _check_registry_ownership() -> None:
    """Abort if any commit on this branch already touched registry.yaml
    without the promote.py trailer — that would mean a foreign writer got in."""
    commits = _branch_commits_touching_registry()
    for sha in commits:
        if not _commit_has_promote_trailer(sha):
            print(
                f"ABORT: commit {sha[:12]} modified models/registry.yaml without "
                "an 'X-Promoted-By: promote.py' trailer. "
                "promote.py must be the sole writer on this branch (LOCK-002).",
                file=sys.stderr,
            )
            sys.exit(1)


def _git_commit_registry(key: str, slot: str) -> str:
    """Stage models/registry.yaml and commit with the required trailer.
    Returns the new commit SHA."""
    _git("add", str(REGISTRY_PATH.relative_to(REPO_ROOT)))
    msg = f"promote(registry): {slot}.{key} via scripts/promote.py (LOCK-002)"
    _git(
        "commit",
        "--trailer=X-Promoted-By: promote.py",
        "-m",
        msg,
    )
    # Extract the new SHA
    sha_result = _git("rev-parse", "HEAD")
    return sha_result.stdout.strip()


# ---------------------------------------------------------------------------
# Artifact sha256 validation
# ---------------------------------------------------------------------------


def _validate_artifact_sha256(raw_pairs: list[str]) -> dict[str, str]:
    """Parse and validate a list of ``<filename>=<sha256>`` strings.

    Rules:
    - Each pair must contain exactly one ``=``.
    - ``<filename>`` must be non-empty and must not contain ``/``.
    - ``<sha256>`` must be exactly 64 lowercase hex characters.
    - Duplicate filenames within a single invocation are rejected.

    Returns a dict ``{filename: sha256}`` on success.
    Calls ``sys.exit(1)`` on the first validation failure.
    """
    result: dict[str, str] = {}
    for pair in raw_pairs:
        if "=" not in pair:
            print(
                f"ABORT: --artifact-sha256 value {pair!r} must be in "
                "<filename>=<sha256> format.",
                file=sys.stderr,
            )
            sys.exit(1)
        filename, _, sha256 = pair.partition("=")
        if not filename:
            print(
                "ABORT: --artifact-sha256 filename must not be empty.",
                file=sys.stderr,
            )
            sys.exit(1)
        if "/" in filename:
            print(
                f"ABORT: --artifact-sha256 filename {filename!r} must not contain '/' "
                "(filenames only, no path traversal).",
                file=sys.stderr,
            )
            sys.exit(1)
        if not _SHA256_RE.match(sha256):
            print(
                f"ABORT: --artifact-sha256 hash for {filename!r} is not valid: "
                f"{sha256!r}. Must be exactly 64 lowercase hex characters.",
                file=sys.stderr,
            )
            sys.exit(1)
        if filename in result:
            print(
                f"ABORT: --artifact-sha256 filename {filename!r} appears more than once "
                "in this invocation.",
                file=sys.stderr,
            )
            sys.exit(1)
        result[filename] = sha256
    return result


# ---------------------------------------------------------------------------
# Promotion log
# ---------------------------------------------------------------------------


def _write_promotion_log(entry: dict[str, Any]) -> Path:
    PROMOTIONS_LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts = entry["promoted_at"].replace(":", "-").replace(".", "-")
    log_path = PROMOTIONS_LOG_DIR / f"{ts}.json"
    with log_path.open("w", encoding="utf-8") as fh:
        json.dump(entry, fh, indent=2)
    return log_path


# ---------------------------------------------------------------------------
# Core promotion logic
# ---------------------------------------------------------------------------


def promote(
    slot: str,
    key: str,
    artifact_uri: str,
    metrics: dict[str, float] | None,
    lock_ref: str,
    force: bool,
    artifact_sha256: dict[str, str] | None = None,
) -> None:
    """Perform the promotion end-to-end."""

    # 1. Validate slot
    if slot not in VALID_SLOTS:
        print(
            f"ABORT: unknown slot {slot!r}. Must be one of {sorted(VALID_SLOTS)}.", file=sys.stderr
        )
        sys.exit(1)

    # 2. Validate artifact URI scheme
    if not (artifact_uri.startswith("s3://") or artifact_uri.startswith("file://")):
        print(
            f"ABORT: artifact_uri must start with 's3://' or 'file://'. Got: {artifact_uri!r}",
            file=sys.stderr,
        )
        sys.exit(1)

    # 3. Require artifact_sha256 for paper/live slots (LOCK-002).
    if slot in SHA256_REQUIRED_SLOTS and not artifact_sha256:
        print(
            f"ABORT: --artifact-sha256 is required when slot is {slot!r}. "
            "Provide at least one --artifact-sha256 <filename>=<sha256> pair.",
            file=sys.stderr,
        )
        sys.exit(1)

    # 4. Check that no foreign commit already modified registry.yaml on this branch
    _check_registry_ownership()

    # 5. Load registry
    registry = _load_registry()

    # 6. Duplicate-key guard
    slot_data: dict[str, Any] = registry.setdefault(slot, {})
    if key in slot_data and not force:
        print(
            f"ABORT: key {key!r} already exists in slot {slot!r}. Use --force to overwrite.",
            file=sys.stderr,
        )
        sys.exit(1)

    # 7. Build the entry
    promoted_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    entry: dict[str, Any] = {
        "artifact_uri": artifact_uri,
        "lock_ref": lock_ref,
        "promoted_at": promoted_at,
    }
    if metrics is not None:
        entry["metrics"] = metrics
    if artifact_sha256:
        entry["artifact_sha256"] = artifact_sha256

    # 8. Write atomically
    slot_data[key] = entry
    registry[slot] = slot_data
    _write_registry_atomic(registry)
    print(f"Wrote {slot}.{key} to models/registry.yaml.")

    # 9. Git commit with trailer
    sha = _git_commit_registry(key, slot)
    print(f"Committed registry update: {sha[:12]}")

    # 10. Write promotion log
    log_entry: dict[str, Any] = {
        "slot": slot,
        "key": key,
        "artifact_uri": artifact_uri,
        "lock_ref": lock_ref,
        "promoted_at": promoted_at,
        "commit_sha": sha,
    }
    if metrics is not None:
        log_entry["metrics"] = metrics
    if artifact_sha256:
        log_entry["artifact_sha256"] = artifact_sha256
    log_path = _write_promotion_log(log_entry)
    print(f"Promotion log: {log_path.relative_to(REPO_ROOT)}")

    print(f"Done. {slot}.{key} recorded (LOCK-002, {lock_ref}).")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Sole legal writer for models/registry.yaml (LOCK-002). "
            "Emits an 'X-Promoted-By: promote.py' git trailer recognised by registry_guard.yml."
        )
    )
    parser.add_argument(
        "--slot",
        required=True,
        choices=sorted(VALID_SLOTS),
        help="Registry slot to promote into.",
    )
    parser.add_argument(
        "--key",
        required=True,
        help="Registry key, e.g. 'regime_v0_1_0'.",
    )
    parser.add_argument(
        "--artifact-uri",
        required=True,
        dest="artifact_uri",
        help="S3 or file:// URI of the primary artifact (model.joblib). "
        "promote.py does not upload; it only records the URI.",
    )
    parser.add_argument(
        "--metrics-json",
        dest="metrics_json",
        default=None,
        help="Path to a JSON file containing a flat dict of metric name → float.",
    )
    parser.add_argument(
        "--lock-ref",
        dest="lock_ref",
        default="LOCK-002",
        help="LOCK file that authorises this registry write (default: LOCK-002).",
    )
    parser.add_argument(
        "--artifact-sha256",
        dest="artifact_sha256_pairs",
        action="append",
        default=[],
        metavar="FILENAME=SHA256",
        help=(
            "Per-artifact sha256 hash in <filename>=<sha256> format (64 hex chars). "
            "Repeatable. Required for current_paper and current_live slots. "
            "Written to the artifact_sha256: block in the registry entry."
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Overwrite an existing key in the same slot.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    metrics: dict[str, float] | None = None
    if args.metrics_json is not None:
        metrics_path = Path(args.metrics_json)
        if not metrics_path.exists():
            print(f"ABORT: --metrics-json path does not exist: {metrics_path}", file=sys.stderr)
            return 1
        with metrics_path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if not isinstance(raw, dict):
            print("ABORT: --metrics-json must contain a JSON object.", file=sys.stderr)
            return 1
        metrics = {str(k): float(v) for k, v in raw.items()}

    artifact_sha256: dict[str, str] | None = None
    if args.artifact_sha256_pairs:
        artifact_sha256 = _validate_artifact_sha256(args.artifact_sha256_pairs)

    promote(
        slot=args.slot,
        key=args.key,
        artifact_uri=args.artifact_uri,
        metrics=metrics,
        lock_ref=args.lock_ref,
        force=args.force,
        artifact_sha256=artifact_sha256,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
