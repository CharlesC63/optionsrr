"""scripts/promote.py — sole legal writer for ``models/registry.yaml``.

S3 / artifact storage context
------------------------------
``s3://optionsrr-models-569016464204/`` lives in AWS account 569016464204, region us-east-1.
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
        --artifact-uri s3://optionsrr-models-569016464204/_regime/v0.1.0/model.joblib \\
        [--metrics-json path/to/metrics.json] \\
        [--lock-ref LOCK-006] \\
        [--artifact-sha256 hmm.pkl=74127b25...ba9bdf6] \\
        [--artifact-sha256 lightgbm.txt=f3a8ca13...afbbba4] \\
        [--force]

    # Narrow field-update (amend mode) — only modifies the fields supplied:
    python scripts/promote.py \\
        --slot current_paper \\
        --key regime_v0_1_0 \\
        --amend \\
        --artifact-sha256 hmm.pkl=74127b25...ba9bdf6 \\
        --artifact-sha256 lightgbm.txt=f3a8ca13...afbbba4

    # Merged-manifest promotion (LOCK-030 amendment 001) — loop survivors enter
    # current_paper ONLY via the operator's squash-merged promotion manifest:
    python scripts/promote.py --from-merged-manifest EDGE-042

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

In amend mode a second trailer ``X-Promote-Mode: amend`` is added so future
audits can distinguish amend commits from full-write commits in
``git log --format=%(trailers)``.

Atomic write guarantee
-----------------------
The script reads the current YAML, modifies the in-memory dict, then writes to
a temp file in the same directory and atomically replaces the original via
``os.replace``.  This means a crash mid-write never leaves a partially written
registry.

Duplicate-key policy
--------------------
Promoting a key that already exists in the same slot is rejected unless
``--force`` or ``--amend`` is passed.  ``--force`` overwrites the existing entry
in full.  ``--amend`` preserves every field not explicitly supplied on the CLI
(see Field-preservation semantics below).

``--force`` and ``--amend`` are mutually exclusive.

Field-preservation semantics under ``--amend``
----------------------------------------------
+------------------+----------------------------+------------------------------+
| Field            | If supplied on CLI         | If NOT supplied on CLI       |
+------------------+----------------------------+------------------------------+
| artifact_uri     | overwrite                  | preserve existing value      |
| lock_ref         | overwrite                  | preserve existing value      |
| metrics          | overwrite entire dict      | preserve existing dict       |
| artifact_sha256  | merge: add/update keys,    | preserve existing dict       |
|                  | do NOT remove missing keys |                              |
| promoted_at      | ALWAYS preserve (immutable)| preserve                     |
| any other field  | preserve                   | preserve                     |
+------------------+----------------------------+------------------------------+

Ownership check
---------------
Before committing, the script inspects every commit on the current branch (vs
``origin/main``) that touches ``models/registry.yaml``.  If any commit that is
NOT authored by this script is found to have modified the file, the script
aborts — ``promote.py`` must own the only diff to that file on any given branch.

Artifact sha256 manifest
------------------------
``--artifact-sha256 <filename>=<sha256>`` is repeatable.  When supplied for
``current_paper`` or ``current_live`` slots (at least one is required for
full-write mode), each entry is written to the ``artifact_sha256:`` dict under
the registry entry.  In ``--amend`` mode sha256 entries are merged (existing
keys not mentioned are preserved).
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
import hashlib
import json
import math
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

# Per-fold metrics legally storable in registry entries.
# New entries require explicit Lead-Infra review — no silent additions.
ALLOWED_PER_FOLD_METRICS: frozenset[str] = frozenset(
    {
        "agreement_pct_by_fold",
    }
)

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


def _git_commit_registry(key: str, slot: str, mode: str = "create") -> str:
    """Stage models/registry.yaml and commit with the required trailers.

    *mode* controls which trailers are added:
    - ``"create"`` (default): only ``X-Promoted-By: promote.py``
    - ``"force"``: only ``X-Promoted-By: promote.py``
    - ``"amend"``: ``X-Promoted-By: promote.py`` + ``X-Promote-Mode: amend``

    Returns the new commit SHA.
    """
    _git("add", str(REGISTRY_PATH.relative_to(REPO_ROOT)))
    msg = f"promote(registry): {slot}.{key} via scripts/promote.py (LOCK-002)"

    git_args = [
        "-c",
        "commit.gpgSign=false",
        "commit",
        "--trailer=X-Promoted-By: promote.py",
    ]
    if mode == "amend":
        git_args.append("--trailer=X-Promote-Mode: amend")
    git_args += ["-m", msg]

    _git(*git_args)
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


def _write_amend_log(
    slot: str,
    key: str,
    fields_updated: list[str],
    fields_preserved: list[str],
    prior_entry: dict[str, Any],
    new_entry: dict[str, Any],
    cli_args: list[str],
    per_fold_metrics_keys_updated: list[str] | None = None,
) -> Path:
    """Write a dedicated amend-mode promotion log.

    Filename pattern: ``<UTC-iso>_<slot>_<key>_amend.json``
    """
    PROMOTIONS_LOG_DIR.mkdir(parents=True, exist_ok=True)
    ts_raw = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    ts_safe = ts_raw.replace(":", "-")

    prior_yaml = yaml.safe_dump(prior_entry, default_flow_style=False, sort_keys=True)
    new_yaml = yaml.safe_dump(new_entry, default_flow_style=False, sort_keys=True)
    prior_sha = hashlib.sha256(prior_yaml.encode()).hexdigest()
    new_sha = hashlib.sha256(new_yaml.encode()).hexdigest()

    log_entry: dict[str, Any] = {
        "mode": "amend",
        "slot": slot,
        "key": key,
        "fields_updated": sorted(fields_updated),
        "fields_preserved": sorted(fields_preserved),
        "prior_entry_sha256": prior_sha,
        "new_entry_sha256": new_sha,
        "cli_args": cli_args,
    }
    if per_fold_metrics_keys_updated is not None:
        log_entry["per_fold_metrics_keys_updated"] = sorted(per_fold_metrics_keys_updated)

    log_path = PROMOTIONS_LOG_DIR / f"{ts_safe}_{slot}_{key}_amend.json"
    with log_path.open("w", encoding="utf-8") as fh:
        json.dump(log_entry, fh, indent=2)
    return log_path


# ---------------------------------------------------------------------------
# Entry loader helper
# ---------------------------------------------------------------------------


def _load_existing_entry(registry: dict[str, Any], slot: str, key: str) -> dict[str, Any] | None:
    """Return the existing entry at ``registry[slot][key]``, or ``None`` if absent."""
    slot_data: dict[str, Any] = registry.get(slot, {})
    return slot_data.get(key, None)


# ---------------------------------------------------------------------------
# Core promotion logic
# ---------------------------------------------------------------------------


class LoopLivePromotionRejected(RuntimeError):  # noqa: N818
    """Raised when a ``current_live`` promotion lacks an explicit human grant (LOCK-030).

    ``current_live`` (real capital) is human-gated and **fails closed**: it is
    rejected for ANY initiator -- the autonomous research loop, any future
    autonomous initiator, or an unspecified caller -- unless ``initiated_by`` is
    an explicit human grant (see ``_LIVE_GRANT_INITIATORS``). The loop hardcodes
    ``initiated_by="research_loop"`` and so can NEVER reach ``current_live``;
    there is no flag/arg/env that bypasses this. Live entry additionally requires
    a future live-risk LOCK + human Opus signatures + operator merge.
    """


# ALLOWLIST (fail closed): only an explicit human grant may reach current_live.
# Any other initiator -- including None (unspecified) and any autonomous name --
# is rejected. A human promoting to live must pass --initiated-by human.
_LIVE_GRANT_INITIATORS = frozenset({"human"})


class LoopPaperPromotionRejected(RuntimeError):  # noqa: N818
    """Raised when a loop-initiated ``current_paper`` promotion lacks the
    merged-manifest proof (LOCK-030 amendment 001).

    The operator's squash-merge of the ``promo/<key>`` PR is the paper-entry
    approval artifact. ``--from-merged-manifest <key>`` verifies it — CONTENT
    based: sha256 of the manifest bytes on ``origin/main`` must equal the local
    copy (squash-merge rewrites SHAs, so ancestry proofs are never used) — and
    passes the proof through. Without that proof, ``slot="current_paper"`` +
    ``initiated_by="research_loop"`` fails closed BEFORE any registry/git side
    effect, mirroring :class:`LoopLivePromotionRejected`. Human-initiated paper
    promotions (``initiated_by="human"``) remain manifest-free.
    """


def promote(
    slot: str,
    key: str,
    artifact_uri: str,
    metrics: dict[str, float] | None,
    lock_ref: str,
    force: bool,
    artifact_sha256: dict[str, str] | None = None,
    per_fold_metrics: dict[str, list[float]] | None = None,
    initiated_by: str | None = None,
    promoted_by: str | None = None,
    merged_manifest_proof: dict[str, str] | None = None,
) -> None:
    """Perform a full (create or force-overwrite) promotion end-to-end.

    ``merged_manifest_proof`` is the verified merged-manifest evidence
    (``{"relpath": ..., "sha256": ...}``) produced ONLY by
    ``promote_from_merged_manifest`` (LOCK-030 amendment 001). It is REQUIRED
    for ``slot="current_paper"`` + ``initiated_by="research_loop"``.
    """

    # 1. Validate slot
    if slot not in VALID_SLOTS:
        print(
            f"ABORT: unknown slot {slot!r}. Must be one of {sorted(VALID_SLOTS)}.", file=sys.stderr
        )
        sys.exit(1)

    # 1b. current_live fails closed (LOCK-030): rejected for ANY initiator unless
    #     an explicit human grant is supplied. This fires BEFORE any registry/git
    #     side effect. The loop passes initiated_by="research_loop" (never a grant),
    #     so it can never reach current_live; an unspecified caller (None) is also
    #     rejected. A human promoting to live must pass --initiated-by human.
    if slot == "current_live" and initiated_by not in _LIVE_GRANT_INITIATORS:
        raise LoopLivePromotionRejected(
            f"current_live requires an explicit human grant "
            f"(initiated_by in {sorted(_LIVE_GRANT_INITIATORS)}); got initiated_by={initiated_by!r}. "
            "Live capital is human-gated: future live-risk LOCK + human Opus signatures + "
            "operator merge. No autonomous initiator may reach current_live. LOCK-030."
        )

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

    # 3b. Loop-initiated current_paper requires the merged-manifest proof
    #     (LOCK-030 amendment 001): the loop may no longer self-promote to
    #     paper. Only promote_from_merged_manifest supplies the proof (the
    #     verified relpath + sha256 of the origin/main manifest bytes — the
    #     operator's squash-merge is the approval artifact). Raised BEFORE any
    #     git/registry side effect (side effects begin at step 4's git access).
    #     Kept after the no-side-effect arg checks (steps 1-3) so their
    #     fail-fast behaviour is unchanged. Human-initiated paper
    #     (initiated_by="human") stays manifest-free.
    if slot == "current_paper" and initiated_by == "research_loop":
        if (
            not merged_manifest_proof
            or not merged_manifest_proof.get("relpath")
            or not merged_manifest_proof.get("sha256")
        ):
            raise LoopPaperPromotionRejected(
                "current_paper with initiated_by='research_loop' requires the "
                "merged-manifest proof (operator squash-merge of the promo/<key> PR — "
                "LOCK-030 amendment 001); got "
                f"merged_manifest_proof={merged_manifest_proof!r}. After the operator "
                f"merges the promotion PR, run: scripts/promote.py "
                f"--from-merged-manifest {key}"
            )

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

    # 7. Build the entry (full overwrite — force or fresh create)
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
    if per_fold_metrics:
        entry["per_fold_metrics"] = per_fold_metrics
    if initiated_by:
        entry["initiated_by"] = initiated_by
    if promoted_by:
        entry["promoted_by"] = promoted_by
    if merged_manifest_proof:
        # Provenance: the operator-approved manifest this write was gated on.
        entry["merged_manifest"] = {
            "relpath": merged_manifest_proof["relpath"],
            "sha256": merged_manifest_proof["sha256"],
        }

    # 8. Write atomically
    slot_data[key] = entry
    registry[slot] = slot_data
    _write_registry_atomic(registry)
    print(f"Wrote {slot}.{key} to models/registry.yaml.")

    # 9. Git commit with trailer
    mode = "force" if force else "create"
    sha = _git_commit_registry(key, slot, mode=mode)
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
    if per_fold_metrics:
        log_entry["per_fold_metrics"] = per_fold_metrics
    if merged_manifest_proof:
        log_entry["merged_manifest"] = dict(entry["merged_manifest"])
    log_path = _write_promotion_log(log_entry)
    print(f"Promotion log: {log_path.relative_to(REPO_ROOT)}")

    print(f"Done. {slot}.{key} recorded (LOCK-002, {lock_ref}).")


def amend(
    slot: str,
    key: str,
    artifact_uri: str | None,
    metrics: dict[str, float] | None,
    lock_ref: str | None,
    artifact_sha256: dict[str, str] | None,
    cli_args: list[str],
    per_fold_metrics: dict[str, list[float]] | None = None,
) -> None:
    """Perform a narrow field-update (amend) on an existing registry entry.

    Only the fields explicitly supplied on the CLI are modified.  Every other
    field — including ``promoted_at`` — is preserved byte-for-byte.

    ``artifact_sha256`` is merged: new keys are added, existing keys are updated,
    and keys not mentioned in this invocation are left untouched.

    ``per_fold_metrics`` is merged the same way: supplied keys overwrite existing
    same-named keys; keys not mentioned are preserved.
    """

    # 1. Validate slot
    if slot not in VALID_SLOTS:
        print(
            f"ABORT: unknown slot {slot!r}. Must be one of {sorted(VALID_SLOTS)}.", file=sys.stderr
        )
        sys.exit(1)

    # 2. Validate artifact URI scheme if supplied
    if artifact_uri is not None and not (
        artifact_uri.startswith("s3://") or artifact_uri.startswith("file://")
    ):
        print(
            f"ABORT: artifact_uri must start with 's3://' or 'file://'. Got: {artifact_uri!r}",
            file=sys.stderr,
        )
        sys.exit(1)

    # 3. Check that no foreign commit already modified registry.yaml on this branch
    _check_registry_ownership()

    # 4. Load registry
    registry = _load_registry()

    # 5. Require the entry to already exist
    existing = _load_existing_entry(registry, slot, key)
    if existing is None:
        print(
            f"error: --amend requires existing entry at {slot}.{key}; none found",
            file=sys.stderr,
        )
        sys.exit(1)

    # 6. Build the amended entry, tracking which fields change
    prior_entry: dict[str, Any] = dict(existing)
    new_entry: dict[str, Any] = dict(existing)
    fields_updated: list[str] = []
    fields_preserved: list[str] = list(existing.keys())

    if artifact_uri is not None:
        new_entry["artifact_uri"] = artifact_uri
        fields_updated.append("artifact_uri")
        if "artifact_uri" in fields_preserved:
            fields_preserved.remove("artifact_uri")

    if lock_ref is not None:
        new_entry["lock_ref"] = lock_ref
        fields_updated.append("lock_ref")
        if "lock_ref" in fields_preserved:
            fields_preserved.remove("lock_ref")

    if metrics is not None:
        new_entry["metrics"] = metrics
        fields_updated.append("metrics")
        if "metrics" in fields_preserved:
            fields_preserved.remove("metrics")

    if artifact_sha256 is not None:
        # Merge semantics: update/add supplied keys, leave others untouched.
        existing_sha256: dict[str, str] = dict(existing.get("artifact_sha256") or {})
        existing_sha256.update(artifact_sha256)
        new_entry["artifact_sha256"] = existing_sha256
        fields_updated.append("artifact_sha256")
        if "artifact_sha256" in fields_preserved:
            fields_preserved.remove("artifact_sha256")

    if per_fold_metrics is not None:
        # Merge semantics: update/add supplied keys, leave others untouched.
        existing_pfm: dict[str, list[float]] = dict(existing.get("per_fold_metrics") or {})
        existing_pfm.update(per_fold_metrics)
        new_entry["per_fold_metrics"] = existing_pfm
        fields_updated.append("per_fold_metrics")
        if "per_fold_metrics" in fields_preserved:
            fields_preserved.remove("per_fold_metrics")

    # promoted_at is ALWAYS preserved — remove from updated if someone tried to supply it.
    # (No CLI argument maps to promoted_at, so this is a belt-and-suspenders guard.)
    if "promoted_at" not in fields_preserved and "promoted_at" not in fields_updated:
        fields_preserved.append("promoted_at")

    # 7. Write atomically
    registry[slot][key] = new_entry
    _write_registry_atomic(registry)
    print(f"Amended {slot}.{key} in models/registry.yaml.")

    # 8. Git commit with trailer
    sha = _git_commit_registry(key, slot, mode="amend")
    print(f"Committed registry update: {sha[:12]}")

    # 9. Write amend promotion log
    pfm_keys_updated = sorted(per_fold_metrics.keys()) if per_fold_metrics is not None else None
    log_path = _write_amend_log(
        slot=slot,
        key=key,
        fields_updated=fields_updated,
        fields_preserved=fields_preserved,
        prior_entry=prior_entry,
        new_entry=new_entry,
        cli_args=cli_args,
        per_fold_metrics_keys_updated=pfm_keys_updated,
    )
    print(f"Amend log: {log_path.relative_to(REPO_ROOT)}")

    print(f"Done. {slot}.{key} amended (LOCK-002).")


# ---------------------------------------------------------------------------
# Merged-manifest guard (LOCK-030 amendment 001 — operator squash-merge)
# ---------------------------------------------------------------------------
#
# Pinned mirrors of ``src/optionsr/agents/research/promotion_manifest.py``.
# promote.py deliberately does NOT import optionsr.* (it stays standalone on
# the registry lane); writer/reader parity is enforced by
# ``tests/registry/test_promotion_manifest_parity.py``. Any change here MUST
# land with the matching promotion_manifest.py change in the same PR.

MANIFEST_RELDIR = "optionsr_logs/research/promotions"
MANIFEST_SCHEMA_VERSION = "1"
MANIFEST_REQUIRED_FIELDS: tuple[str, ...] = (
    "schema_version",
    "key",
    "correlation_id",
    "created_at",
    "lock_ref",
    "initiated_by",
    "metrics",
    "artifacts",
    "board_votes_digest",
)
MANIFEST_FOUR_METRIC_KEYS: tuple[str, ...] = ("auc", "path_ic", "dsr", "net_sharpe")


def _assert_manifest_metrics_clear_ship_rule(metrics: dict[str, object], *, key: str) -> None:
    """Refuse a promotion whose submitted metrics do not clear the ship rule.

    Until this existed, NOTHING on the promotion path compared a metric to a
    threshold. ``missing_metrics`` above checks key PRESENCE only, and the caller
    then casts the values straight through to ``promote()`` unevaluated — so a
    manifest carrying ``auc=0.41 / dsr=0.02 / net_sharpe=-1.2`` was accepted and
    written into ``models/registry.yaml``. LOCK-002 makes a green ship rule a
    lifecycle CONDITION of entering ``current_paper``; this is the first code
    anywhere that enforces it.

    The thresholds are IMPORTED from :mod:`optionsr.lib.afml.gates`, never
    re-declared here: LOCK-027 §7 forbids any module outside ``lib/afml/`` from
    hand-rolling an advancement verdict, and the constants must have exactly one
    source. The comparisons mirror ``stage_b_gate`` leg-for-leg, including the
    strict ``>`` on sharpe/DSR versus ``>=`` on AUC/path-IC.

    ALL FOUR must be finite. This deliberately does NOT reproduce ``gates.py``'s
    ``na_edge`` waiver, and the distinction matters: in ``gates.py`` the waiver is
    derived from the EDGE ARRAY — ``na_edge = _constant_edge(edge)`` at :449,
    i.e. from whether the trigger actually emits a constant value — not from a
    metric being NaN. A manifest carries no edge array, so the only way to infer
    the waiver here would be from the submitted metric itself. That would let any
    promotion write ``auc: .nan`` / ``path_ic: .nan`` and clear two of the four
    legs for ANY edge, with the waiver controlled by the very file being
    validated. A gate whose exemption is set by its own input is not a gate.

    So a non-finite value in any of the four is a FAILURE here. If a genuine
    constant-edge promotion ever needs the LOCK-027 N/A-by-design waiver at this
    boundary, it must arrive as an explicit, justified field in
    ``PromotionManifest.REQUIRED_FIELDS`` — which is a manifest-schema change and
    therefore an operator/LOCK decision, not something this function may infer.

    NOTE what this does NOT do: it validates SUBMITTED numbers and never
    recomputes them. ``PromotionManifest.REQUIRED_FIELDS`` carries no commit sha
    or data version, so nothing binds these metrics to the code that produced
    them. A fabricated manifest passes. This closes the honest-failure path — a
    real pipeline emitting a real failing number — which is the autonomous loop's
    actual failure mode. It does not raise the cost of fabrication at all.
    """
    from optionsr.lib.afml.gates import (
        SHIP_AUC_MIN,
        SHIP_DSR_MIN,
        SHIP_PATH_IC_MIN,
        SHIP_SHARPE_MIN,
    )

    def _f(name: str) -> float:
        try:
            return float(metrics[name])  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return float("nan")

    auc, path_ic = _f("auc"), _f("path_ic")
    dsr, net_sharpe = _f("dsr"), _f("net_sharpe")

    failures: list[str] = []
    # Every leg requires a FINITE value — see the docstring on why the na_edge
    # waiver is deliberately not inferable here.
    # Strict '>' legs — gates.py:524-525.
    if not (math.isfinite(net_sharpe) and net_sharpe > SHIP_SHARPE_MIN):
        failures.append(f"net_sharpe {net_sharpe!r} not > {SHIP_SHARPE_MIN}")
    if not (math.isfinite(dsr) and dsr > SHIP_DSR_MIN):
        failures.append(f"dsr {dsr!r} not > {SHIP_DSR_MIN}")
    # Inclusive '>=' legs — gates.py:526-527.
    if not (math.isfinite(auc) and auc >= SHIP_AUC_MIN):
        failures.append(f"auc {auc!r} not >= {SHIP_AUC_MIN}")
    if not (math.isfinite(path_ic) and path_ic >= SHIP_PATH_IC_MIN):
        failures.append(f"path_ic {path_ic!r} not >= {SHIP_PATH_IC_MIN}")

    if failures:
        print(
            f"ABORT: manifest {key!r} does not clear the four-metric ship rule "
            f"(LOCK-002 / LOCK-027 constants from lib/afml/gates.py):",
            file=sys.stderr,
        )
        for f in failures:
            print(f"  - {f}", file=sys.stderr)
        print(
            "  This validates SUBMITTED metrics; it does not recompute them.",
            file=sys.stderr,
        )
        sys.exit(1)


def _manifest_relpath(key: str) -> str:
    return f"{MANIFEST_RELDIR}/{key}/promotion_manifest.yaml"


def _verify_merged_manifest(key: str) -> tuple[str, bytes, str]:
    """Run the CONTENT-based merged-manifest guard (LOCK-030 amendment 001 A1.1e).

    All steps fail closed, before any registry side effect:
      (a) ``git fetch origin main`` — an unreachable origin aborts, never skips;
      (b) ``HEAD == origin/main`` — the registry write happens exactly at the
          operator-approved tree, never on a stale or ahead checkout;
      (c) the manifest EXISTS on ``origin/main`` (``git show``) — the operator's
          squash-merge is the approval artifact; absence means the promotion PR
          was never merged;
      (d) sha256(local manifest bytes) == sha256(origin/main manifest bytes) —
          CONTENT equality, never ancestry (squash-merge rewrites SHAs).

    Returns ``(relpath, merged_manifest_bytes, sha256_hex)``.
    """
    relpath = _manifest_relpath(key)

    # (a) Fetch so origin/main reflects the remote NOW (check=True semantics).
    try:
        _git("fetch", "origin", "main")
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        print(
            f"ABORT: 'git fetch origin main' failed (rc={exc.returncode}): {stderr}. "
            "The merged-manifest guard requires a reachable origin — no registry "
            "write without a fresh origin/main.",
            file=sys.stderr,
        )
        sys.exit(1)

    # (b) HEAD must equal origin/main.
    head = _git("rev-parse", "HEAD").stdout.strip()
    origin_main = _git("rev-parse", "origin/main").stdout.strip()
    if head != origin_main:
        print(
            f"ABORT: HEAD ({head[:12]}) != origin/main ({origin_main[:12]}). "
            "The merged-manifest promotion must run at the operator-approved tree. "
            "Fix: git checkout main && git pull --ff-only origin main, then re-run "
            f"scripts/promote.py --from-merged-manifest {key}",
            file=sys.stderr,
        )
        sys.exit(1)

    # (c) Read the manifest from the MERGED tree — raw bytes (content hashing),
    #     so no text-mode newline translation can perturb the digest.
    show = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "show", f"origin/main:{relpath}"],
        capture_output=True,
        check=False,
    )
    if show.returncode != 0:
        print(
            f"ABORT: {relpath} not found on origin/main — the promotion PR for "
            f"{key!r} is not merged (not merged = not approved; LOCK-030 "
            "amendment 001). No registry write.",
            file=sys.stderr,
        )
        sys.exit(1)
    merged_bytes = show.stdout

    # (d) The local copy must be byte-identical (sha256) to the merged copy.
    local_path = REPO_ROOT / relpath
    if not local_path.is_file():
        print(
            f"ABORT: local manifest missing at {relpath} — cannot prove the local "
            "checkout carries the operator-approved manifest content.",
            file=sys.stderr,
        )
        sys.exit(1)
    merged_sha = hashlib.sha256(merged_bytes).hexdigest()
    local_sha = hashlib.sha256(local_path.read_bytes()).hexdigest()
    if local_sha != merged_sha:
        print(
            f"ABORT: sha256 mismatch for {relpath}: local {local_sha} != "
            f"origin/main {merged_sha}. The local manifest is not the "
            "operator-approved content (the guard is CONTENT-based, never "
            "ancestry). No registry write.",
            file=sys.stderr,
        )
        sys.exit(1)
    return relpath, merged_bytes, merged_sha


def _parse_merged_manifest(key: str, manifest_bytes: bytes) -> dict[str, Any]:
    """Strict fail-closed parse of the merged manifest with PINNED field names
    (mirrors ``promotion_manifest.REQUIRED_FIELDS`` / ``FOUR_METRIC_KEYS`` —
    parity-tested; plain YAML, no optionsr import)."""
    raw = yaml.safe_load(manifest_bytes.decode("utf-8"))
    if not isinstance(raw, dict):
        print("ABORT: promotion manifest root must be a mapping.", file=sys.stderr)
        sys.exit(1)
    missing = [k for k in MANIFEST_REQUIRED_FIELDS if k not in raw]
    if missing:
        print(
            f"ABORT: promotion manifest missing required fields: {missing}.",
            file=sys.stderr,
        )
        sys.exit(1)
    if str(raw["schema_version"]) != MANIFEST_SCHEMA_VERSION:
        print(
            f"ABORT: unsupported manifest schema_version {raw['schema_version']!r} "
            f"(this reader pins {MANIFEST_SCHEMA_VERSION!r}).",
            file=sys.stderr,
        )
        sys.exit(1)
    if str(raw["key"]) != key:
        print(
            f"ABORT: manifest key {raw['key']!r} != requested key {key!r}.",
            file=sys.stderr,
        )
        sys.exit(1)
    metrics = raw["metrics"]
    if not isinstance(metrics, dict):
        print("ABORT: manifest metrics must be a mapping.", file=sys.stderr)
        sys.exit(1)
    missing_metrics = [k for k in MANIFEST_FOUR_METRIC_KEYS if k not in metrics]
    if missing_metrics:
        print(
            f"ABORT: manifest metrics missing required keys: {missing_metrics}.",
            file=sys.stderr,
        )
        sys.exit(1)
    # Presence is not enough — the values must actually clear the ship rule.
    _assert_manifest_metrics_clear_ship_rule(metrics, key=key)
    artifacts = raw["artifacts"]
    if not isinstance(artifacts, list) or not artifacts:
        print("ABORT: manifest artifacts must be a non-empty list.", file=sys.stderr)
        sys.exit(1)
    for row in artifacts:
        if not isinstance(row, dict) or "relpath" not in row or "sha256" not in row:
            print(f"ABORT: malformed manifest artifact row: {row!r}.", file=sys.stderr)
            sys.exit(1)
    return raw


def promote_from_merged_manifest(key: str) -> int:
    """``--from-merged-manifest``: the ONLY entry path for loop-initiated paper
    promotions (LOCK-030 amendment 001). Verifies the operator squash-merge
    (content-based), sources every promotion field from the merged manifest,
    then proceeds through the EXISTING ``promote()`` validation chain."""
    relpath, merged_bytes, merged_sha = _verify_merged_manifest(key)
    manifest = _parse_merged_manifest(key, merged_bytes)

    # Manifest artifacts -> --artifact-sha256 semantics (basename=sha256),
    # through the SAME validator as the CLI path (64-hex, no '/', duplicate
    # basenames rejected).
    pairs = [f"{Path(str(row['relpath'])).name}={row['sha256']}" for row in manifest["artifacts"]]
    artifact_sha256 = _validate_artifact_sha256(pairs)

    metrics = {k: float(manifest["metrics"][k]) for k in MANIFEST_FOUR_METRIC_KEYS}
    proof = {"relpath": relpath, "sha256": merged_sha}
    try:
        promote(
            slot="current_paper",
            key=key,
            artifact_uri=str(manifest.get("artifact_uri", "")),
            metrics=metrics,
            lock_ref=str(manifest["lock_ref"]),
            force=False,
            artifact_sha256=artifact_sha256,
            initiated_by=str(manifest["initiated_by"]),
            promoted_by=str(manifest["correlation_id"]),
            merged_manifest_proof=proof,
        )
    except (LoopLivePromotionRejected, LoopPaperPromotionRejected) as exc:
        print(f"ABORT: {exc}", file=sys.stderr)
        return 1

    # The registry commit rides its OWN PR (registry_guard verifies the
    # X-Promoted-By trailer; main is branch-protected — never push it directly).
    print("Next steps (registry-PR flow under branch protection):")
    print(f"  git checkout -b promo-registry/{key}")
    print(f"  git push -u origin promo-registry/{key}")
    print(
        f"  gh pr create --base main --head promo-registry/{key} "
        f'--title "promote(registry): current_paper.{key} (merged-manifest, '
        f'LOCK-030 amendment 001)" '
        f'--body "Registry write for {key} gated on the operator squash-merge; '
        f'manifest sha256 {merged_sha}."'
    )
    return 0


# ---------------------------------------------------------------------------
# claude_models config block (PR-FABLE5-FULLAUDIT-037)
# ---------------------------------------------------------------------------

# Required keys for every role entry in the claude_models block.
_CLAUDE_MODEL_ROLE_KEYS = frozenset({"primary", "fallback", "feature_flag", "feature_flag_default"})


def _validate_claude_models_block(block: Any) -> dict[str, Any]:
    """Validate the claude_models block shape; sys.exit(1) on the first failure."""
    if not isinstance(block, dict) or not block:
        print("ABORT: claude_models config must be a non-empty mapping.", file=sys.stderr)
        sys.exit(1)
    for name, entry in block.items():
        if name == "pricing":
            if not isinstance(entry, dict):
                print("ABORT: claude_models.pricing must be a mapping.", file=sys.stderr)
                sys.exit(1)
            for model, rates in entry.items():
                if not isinstance(rates, dict) or not {
                    "input_usd_per_mtok",
                    "output_usd_per_mtok",
                } <= set(rates):
                    print(
                        f"ABORT: pricing entry {model!r} must declare "
                        "input_usd_per_mtok and output_usd_per_mtok.",
                        file=sys.stderr,
                    )
                    sys.exit(1)
            continue
        if not isinstance(entry, dict) or not _CLAUDE_MODEL_ROLE_KEYS <= set(entry):
            print(
                f"ABORT: claude_models role {name!r} must declare keys "
                f"{sorted(_CLAUDE_MODEL_ROLE_KEYS)}.",
                file=sys.stderr,
            )
            sys.exit(1)
    return block


def set_claude_models(config_path: Path) -> None:
    """Write the ``claude_models`` block into the registry (sole-writer path).

    Reads the block from *config_path* (YAML), validates its shape, writes the
    registry atomically, and commits with the ``X-Promoted-By: promote.py``
    trailer required by ``registry_guard.yml`` (LOCK-002). Model-routing config
    only -- never touches the current_paper / current_live / cemetery slots.
    """
    if not config_path.is_file():
        print(f"ABORT: --set-claude-models path does not exist: {config_path}", file=sys.stderr)
        sys.exit(1)
    with config_path.open("r", encoding="utf-8") as fh:
        block = yaml.safe_load(fh)
    block = _validate_claude_models_block(block)

    _check_registry_ownership()
    registry = _load_registry()
    registry["claude_models"] = block
    _write_registry_atomic(registry)
    print("Wrote claude_models block to models/registry.yaml.")

    _git("add", str(REGISTRY_PATH.relative_to(REPO_ROOT)))
    msg = "promote(registry): claude_models routing config via scripts/promote.py (LOCK-002)"
    _git(
        "commit",
        "--trailer=X-Promoted-By: promote.py",
        "--trailer=X-Promote-Mode: claude-models",
        "-m",
        msg,
    )
    sha = _git("rev-parse", "HEAD").stdout.strip()
    print(f"Committed registry update: {sha[:12]}")

    log_path = _write_promotion_log(
        {
            "mode": "claude-models",
            "slot": "claude_models",
            "key": "claude_models",
            "roles": sorted(k for k in block if k != "pricing"),
            "promoted_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "commit_sha": sha,
            "source_config": str(config_path),
        }
    )
    print(f"Promotion log: {log_path.relative_to(REPO_ROOT)}")
    print("Done. claude_models recorded (LOCK-002).")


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
        required=False,
        default=None,
        choices=sorted(VALID_SLOTS),
        help="Registry slot to promote into. Required unless --set-claude-models.",
    )
    parser.add_argument(
        "--key",
        required=False,
        default=None,
        help="Registry key, e.g. 'regime_v0_1_0'. Required unless --set-claude-models.",
    )
    parser.add_argument(
        "--set-claude-models",
        dest="set_claude_models",
        default=None,
        metavar="YAML_PATH",
        help=(
            "Write the claude_models routing block (roles -> primary/fallback/"
            "feature_flag + pricing) into models/registry.yaml from a YAML config "
            "file. Mutually exclusive with the slot/key promotion flow. The write "
            "carries the same X-Promoted-By trailer (LOCK-002)."
        ),
    )
    parser.add_argument(
        "--artifact-uri",
        required=False,
        default=None,
        dest="artifact_uri",
        help="S3 or file:// URI of the primary artifact (model.joblib). "
        "promote.py does not upload; it only records the URI. "
        "Required in create/force mode; optional in --amend mode.",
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
        default=None,
        help="LOCK file that authorises this registry write. "
        "Defaults to LOCK-002 in create/force mode. Optional in --amend mode.",
    )
    parser.add_argument(
        "--artifact-sha256",
        dest="artifact_sha256_pairs",
        action="append",
        default=[],
        metavar="FILENAME=SHA256",
        help=(
            "Per-artifact sha256 hash in <filename>=<sha256> format (64 hex chars). "
            "Repeatable. Required for current_paper and current_live slots in "
            "create/force mode. In --amend mode sha256 keys are merged (existing "
            "keys not mentioned are preserved)."
        ),
    )
    parser.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Overwrite an existing key in the same slot (full overwrite).",
    )
    parser.add_argument(
        "--amend",
        action="store_true",
        default=False,
        help=(
            "Update an existing entry. Mutually exclusive with --force. "
            "Only the fields explicitly supplied on the CLI are modified; every "
            "other field (including promoted_at) is preserved. "
            "artifact_sha256 entries are merged rather than replaced. "
            "At least one of --artifact-uri / --lock-ref / --metrics-json / "
            "--artifact-sha256 / --per-fold-metrics must be supplied. The entry "
            "at <slot>.<key> must already exist; aborts with non-zero exit if not."
        ),
    )
    parser.add_argument(
        "--per-fold-metrics",
        dest="per_fold_metrics_pairs",
        action="append",
        default=[],
        metavar="KEY=JSON_LIST",
        help=(
            "Per-fold metric in <key>=<json_list> format, where <json_list> is "
            "a JSON-encoded array of floats (e.g. agreement_pct_by_fold='[0.72,0.81,0.68,0.79]'). "
            "Repeatable. Key must be in ALLOWED_PER_FOLD_METRICS (see promote.py source). "
            "In --amend mode, supplied keys overwrite existing same-named keys; "
            "keys not mentioned are preserved. In create/force mode, missing keys "
            "default to absent (the field is optional, not required)."
        ),
    )
    parser.add_argument(
        "--initiated-by",
        dest="initiated_by",
        default=None,
        help=(
            "Caller identity for provenance (LOCK-030). current_live fails closed: "
            "it is rejected for ANY initiator unless --initiated-by human (an "
            "explicit human grant). The loop passes 'research_loop' and can only "
            "reach current_paper."
        ),
    )
    parser.add_argument(
        "--promoted-by",
        dest="promoted_by",
        default=None,
        help="Provenance reference recorded in the registry entry (e.g. an auto-promotion record id).",
    )
    parser.add_argument(
        "--from-merged-manifest",
        dest="from_merged_manifest",
        default=None,
        metavar="KEY",
        help=(
            "Promote a loop survivor into current_paper from its operator-approved "
            "promotion manifest (LOCK-030 amendment 001). Fetches origin, requires "
            "HEAD == origin/main, reads optionsr_logs/research/promotions/<KEY>/"
            "promotion_manifest.yaml from origin/main (absence = not merged = abort), "
            "and requires the local copy's sha256 to equal the merged copy's "
            "(content equality, never ancestry). Every promotion field is sourced "
            "from the manifest; mutually exclusive with --slot/--key/--force/--amend/"
            "--set-claude-models and all field flags."
        ),
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)

    # --from-merged-manifest: loop-survivor paper promotion gated on the operator
    # squash-merge (LOCK-030 amendment 001). Every field is sourced from the
    # merged manifest — no CLI flag may override it (fail closed).
    if args.from_merged_manifest is not None:
        conflicting = (
            args.slot
            or args.key
            or args.force
            or args.amend
            or args.set_claude_models
            or args.artifact_uri
            or args.metrics_json
            or args.lock_ref
            or args.artifact_sha256_pairs
            or args.per_fold_metrics_pairs
            or args.initiated_by
            or args.promoted_by
        )
        if conflicting:
            print(
                "error: --from-merged-manifest sources every field from the merged "
                "manifest; it is mutually exclusive with --slot/--key/--force/"
                "--amend/--set-claude-models and all field flags.",
                file=sys.stderr,
            )
            return 1
        return promote_from_merged_manifest(args.from_merged_manifest)

    # --set-claude-models: standalone config-block mode (PR-FABLE5-FULLAUDIT-037)
    if args.set_claude_models is not None:
        if args.slot or args.key or args.force or args.amend:
            print(
                "error: --set-claude-models is mutually exclusive with "
                "--slot/--key/--force/--amend",
                file=sys.stderr,
            )
            return 1
        set_claude_models(Path(args.set_claude_models))
        return 0

    if not args.slot or not args.key:
        print("error: --slot and --key are required (unless --set-claude-models)", file=sys.stderr)
        return 1

    # --force / --amend mutual exclusion
    if args.force and args.amend:
        print(
            "error: --force and --amend are mutually exclusive",
            file=sys.stderr,
        )
        return 1

    # --amend: at least one field flag required
    field_flags_supplied = bool(
        args.artifact_uri
        or args.metrics_json
        or args.lock_ref
        or args.artifact_sha256_pairs
        or args.per_fold_metrics_pairs  # NEW
    )
    if args.amend and not field_flags_supplied:
        print(
            "error: --amend requires at least one of "
            "--artifact-uri / --lock-ref / --metrics-json / --artifact-sha256 / --per-fold-metrics",
            file=sys.stderr,
        )
        return 1

    # Parse metrics (shared by both modes)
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

    # Parse sha256 pairs (shared by both modes)
    artifact_sha256: dict[str, str] | None = None
    if args.artifact_sha256_pairs:
        artifact_sha256 = _validate_artifact_sha256(args.artifact_sha256_pairs)

    # Parse per-fold metrics pairs (shared by both modes)
    per_fold_metrics: dict[str, list[float]] | None = None
    if args.per_fold_metrics_pairs:
        per_fold_metrics = {}
        for pair in args.per_fold_metrics_pairs:
            if "=" not in pair:
                print(
                    f"ABORT: --per-fold-metrics expects KEY=JSON_LIST format, got: {pair!r}",
                    file=sys.stderr,
                )
                return 1
            key_pfm, raw_pfm = pair.split("=", 1)
            key_pfm = key_pfm.strip()
            if key_pfm not in ALLOWED_PER_FOLD_METRICS:
                print(
                    f"ABORT: --per-fold-metrics key {key_pfm!r} not in ALLOWED_PER_FOLD_METRICS. "
                    f"Allowed: {sorted(ALLOWED_PER_FOLD_METRICS)}. "
                    "Adding a new key requires a Lead-Infra PR amending the allow-list.",
                    file=sys.stderr,
                )
                return 1
            try:
                parsed_pfm = json.loads(raw_pfm)
            except json.JSONDecodeError as exc:
                print(
                    f"ABORT: --per-fold-metrics value for {key_pfm!r} is not valid JSON: {exc}",
                    file=sys.stderr,
                )
                return 1
            if not isinstance(parsed_pfm, list) or not all(
                isinstance(v, int | float) for v in parsed_pfm
            ):
                print(
                    f"ABORT: --per-fold-metrics value for {key_pfm!r} must be a JSON array of numbers.",
                    file=sys.stderr,
                )
                return 1
            if not parsed_pfm:
                print(
                    f"ABORT: --per-fold-metrics value for {key_pfm!r} must be non-empty.",
                    file=sys.stderr,
                )
                return 1
            per_fold_metrics[key_pfm] = [float(v) for v in parsed_pfm]

    if args.amend:
        amend(
            slot=args.slot,
            key=args.key,
            artifact_uri=args.artifact_uri,
            metrics=metrics,
            lock_ref=args.lock_ref,
            artifact_sha256=artifact_sha256,
            per_fold_metrics=per_fold_metrics,
            cli_args=sys.argv if argv is None else list(argv),
        )
    else:
        # Full-write path (create or force)
        artifact_uri: str = args.artifact_uri or ""
        if not artifact_uri:
            print(
                "ABORT: --artifact-uri is required in create/force mode.",
                file=sys.stderr,
            )
            return 1
        lock_ref: str = args.lock_ref or "LOCK-002"
        try:
            promote(
                slot=args.slot,
                key=args.key,
                artifact_uri=artifact_uri,
                metrics=metrics,
                lock_ref=lock_ref,
                force=args.force,
                artifact_sha256=artifact_sha256,
                per_fold_metrics=per_fold_metrics,
                initiated_by=args.initiated_by,
                promoted_by=args.promoted_by,
            )
        except (LoopLivePromotionRejected, LoopPaperPromotionRejected) as exc:
            print(f"ABORT: {exc}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
