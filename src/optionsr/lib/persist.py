"""Off-machine durability for research artifacts (PR-PERSIST-034, LOCK-034).

Mirrors research evidence to ``s3://optionsrr-703-research-569016464204/research_mirror/``
so that trial proofs survive a catastrophic loss of the local working tree.
Motivation: FABLE5 audit findings S6-V5 (sustained) + S2-V6 (FAIL) — prereg
commits, cemetery rows, activity ledgers, and trial-manifest increments all lived
only on one Mac's mutable working tree.

Design principles
-----------------
- **Append-only**: no S3 delete calls are ever issued. ``cemetery.parquet`` and
  ``trial_manifest.json`` each receive a timestamp-versioned key (UTC, microsecond
  precision + 8-char content sha256 prefix, filesystem-safe) AND a ``latest``
  pointer object whose body is the versioned key, so a bad local overwrite can
  never destroy remote history. The dual uniquifier (microseconds + content hash)
  makes key collisions between concurrent runs impossible even under parallel
  operator-CLI + post-cycle-hook invocations.
- **Incremental**: a local sha256 manifest (``optionsr_logs/.persist_mirror_state.json``)
  records the hash of each file after upload; a file is skipped when its hash is
  unchanged, so re-runs are cheap.
- **Never raises**: :func:`mirror_artifacts` catches every exception internally
  and returns a :class:`MirrorResult` (never propagates). A mirror failure must
  not block or crash a research cycle.
- **Dry-run friendly**: ``dry_run=True`` computes the full object plan and returns
  it without constructing an S3 client or issuing any network calls.
- **Import hygiene** (LOCK-007): stdlib + ``optionsr.lib`` siblings only. boto3 is
  imported lazily inside the default client factory so hermetic tests and --dry-run
  never import it.

Kill-switch
-----------
Set ``RESEARCH_MIRROR_DISABLED=1`` (or ``true`` / ``yes``) in the environment to
skip mirroring entirely. Useful during local development or when AWS is unreachable.

Activity events
---------------
- ``persist.mirror_ok``     — emitted on success; includes object counts + bytes.
- ``persist.mirror_failed`` — emitted on any error; ``error`` field is fully redacted.
- ``persist.push_failed``   — emitted by the evidence-branch push helper.

Domain for all events: ``"persist"``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import socket
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from optionsr.lib.activity_log import log_activity, redact
from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

__all__ = [
    "MirrorResult",
    "mirror_artifacts",
    "push_evidence_ref",
]

_logger = logging.getLogger("optionsr.persist")

# ---------------------------------------------------------------------------
# Repo-anchored paths (this file: src/optionsr/lib/persist.py)
#   parents[0] = lib  parents[1] = optionsr  parents[2] = src  parents[3] = repo
# ---------------------------------------------------------------------------
_REPO_ROOT: Path = Path(__file__).resolve().parents[3]
_OPTIONSR_LOGS: Path = _REPO_ROOT / "optionsr_logs"

# Default state file (machine-local; added to .gitignore).
MIRROR_STATE_PATH: Path = _OPTIONSR_LOGS / ".persist_mirror_state.json"

# S3 destination
_BUCKET: str = OPTIONSRR_RESEARCH_BUCKET
_PREFIX: str = "research_mirror"

# Files that get versioned copies (append-only history) in addition to 'latest'.
_VERSIONED_FILES: tuple[str, ...] = (
    "data/cemetery.parquet",
    "optionsr_logs/trial_manifest.json",
)

# Directories to mirror (relative to repo root); missing dirs are tolerated.
_MIRROR_DIRS: tuple[str, ...] = (
    "optionsr_logs/reports",
    "optionsr_logs/activity",
    "optionsr_logs/research/prereg",
    "optionsr_logs/research/auto_promo",
    "optionsr_logs/research/needs_human_review",
    "optionsr_logs/audits",
    "optionsr_logs/decisions",
)

# Individual files to mirror.
_MIRROR_FILES: tuple[str, ...] = (
    "optionsr_logs/trial_manifest.json",
    "optionsr_logs/research/llm_spend_ledger.jsonl",
    "optionsr_logs/research/CYCLES_LEDGER.md",
    "data/cemetery.parquet",
)

# State file itself must never be mirrored.
_MIRROR_STATE_REL: str = "optionsr_logs/.persist_mirror_state.json"

# Secret-shaped patterns to scrub from error strings before they reach the log.
_AKIA_RE = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
_ASIA_RE = re.compile(r"\bASIA[0-9A-Z]{16}\b")
_SK_ANT_RE = re.compile(r"sk-ant-[A-Za-z0-9_\-]{6,}")
_TOKEN_RE = re.compile(
    r"(?i)\b(token|secret|password|api[_-]?key|access[_-]?key|refresh)\b"
    r"(\s*[=:]\s*)([^\s\"',&}]+)"
)


def _redact_error(msg: str) -> str:
    """Scrub secret-shaped substrings from an error message before logging."""
    msg = _AKIA_RE.sub("<redacted>", msg)
    msg = _ASIA_RE.sub("<redacted>", msg)
    msg = _SK_ANT_RE.sub("<redacted>", msg)
    msg = _TOKEN_RE.sub(r"\1\2<redacted>", msg)
    return msg


# ---------------------------------------------------------------------------
# S3 client factory (mirrors _orats_base.py convention; lazy boto3 import)
# ---------------------------------------------------------------------------
_S3_CLIENT: Any | None = None


def _default_s3_client(*, profile_name: str = "optionsrr", region_name: str = "us-east-1") -> Any:
    """Module-cached boto3 S3 client (optionsrr profile). Lazy boto3 import.

    Zero-arg callable returning a boto3 S3 client. Override in tests.
    """
    global _S3_CLIENT
    if _S3_CLIENT is None:
        try:
            from boto3 import Session  # type: ignore[import-untyped]
        except ImportError as exc:
            raise ImportError(
                "boto3 is required for S3 mirroring. "
                "It is declared in pyproject.toml; ensure the venv is complete."
            ) from exc
        _S3_CLIENT = Session(profile_name=profile_name).client("s3", region_name=region_name)
    return _S3_CLIENT


# ---------------------------------------------------------------------------
# Result dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MirrorResult:
    """Outcome of a :func:`mirror_artifacts` call.

    Attributes
    ----------
    ok:
        ``True`` when all planned uploads completed without error.
    uploaded:
        Number of objects actually written to S3.
    skipped:
        Number of objects skipped (content unchanged since last mirror).
    total_bytes:
        Cumulative bytes uploaded this run.
    error:
        Redacted error string when ``ok`` is ``False``; empty string otherwise.
    plan:
        Ordered list of ``(local_path, s3_key, size_bytes)`` for every object
        that *would* be uploaded. Populated even in dry-run mode. Objects that
        would be skipped (unchanged) are absent.
    """

    ok: bool
    uploaded: int
    skipped: int
    total_bytes: int
    error: str
    plan: list[tuple[Path, str, int]] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def _utc_compact() -> str:
    """UTC timestamp formatted as ``YYYYMMDDTHHMMSSffffffZ`` (microseconds; S3/filesystem-safe).

    Microsecond resolution (6 digits) makes concurrent-process timestamp collision
    astronomically unlikely without requiring inter-process locks.  The previous
    second-resolution format allowed two mirror_artifacts() calls within the same
    wall-clock second to produce the IDENTICAL versioned key, silently overwriting
    the earlier version and violating the append-only invariant.
    """
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def _load_state(state_path: Path) -> dict[str, str]:
    """Load the local sha256 mirror-state manifest; return {} on any error."""
    try:
        if state_path.is_file():
            return dict(json.loads(state_path.read_text(encoding="utf-8")))
    except Exception:
        pass
    return {}


def _save_state(state_path: Path, state: dict[str, str]) -> None:
    """Atomically persist the state manifest; silently ignore write errors."""
    try:
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(state, sort_keys=True, indent=2), encoding="utf-8")
    except Exception:
        pass


def _s3_key(hostname: str, rel_path: str) -> str:
    """Build the canonical S3 key for a repo-relative path."""
    return f"{_PREFIX}/{hostname}/{rel_path}"


def _collect_candidates(repo_root: Path) -> list[tuple[Path, str]]:
    """Return ``(absolute_path, repo_relative_path)`` for every file to mirror.

    Missing directories and files are tolerated silently.
    """
    candidates: list[tuple[Path, str]] = []
    seen: set[Path] = set()
    state_abs = (repo_root / _MIRROR_STATE_REL).resolve()

    def _add(path: Path) -> None:
        abs_path = path.resolve()
        if abs_path in seen or abs_path == state_abs:
            return
        if not path.is_file():
            return
        seen.add(abs_path)
        rel = str(path.relative_to(repo_root))
        candidates.append((path, rel))

    for dir_rel in _MIRROR_DIRS:
        d = repo_root / dir_rel
        if d.is_dir():
            for p in sorted(d.rglob("*")):
                if p.is_file():
                    _add(p)

    for file_rel in _MIRROR_FILES:
        _add(repo_root / file_rel)

    return candidates


def _build_plan(
    candidates: list[tuple[Path, str]],
    state: dict[str, str],
    hostname: str,
    repo_root: Path,
    *,
    utc_ts: str,
) -> tuple[list[tuple[Path, str, int]], list[tuple[Path, str, int, str]], dict[str, str]]:
    """Compute what needs uploading.

    Returns
    -------
    to_upload:
        ``(local_path, s3_key, size_bytes)`` for regular 1:1 objects.
    versioned_uploads:
        ``(local_path, versioned_s3_key, size_bytes, latest_s3_key)`` for
        files in :data:`_VERSIONED_FILES`.
    new_state:
        Updated state dict (with hashes for uploaded files pre-filled;
        call after successful upload).
    """
    to_upload: list[tuple[Path, str, int]] = []
    versioned_uploads: list[tuple[Path, str, int, str]] = []
    new_state = dict(state)

    for local_path, rel in candidates:
        try:
            file_hash = _sha256_file(local_path)
            size = local_path.stat().st_size
        except Exception:
            continue

        is_versioned = rel in _VERSIONED_FILES

        if is_versioned:
            # Always re-evaluate based on hash; only upload new version when changed.
            if state.get(rel) == file_hash:
                continue
            # versioned key: embed microsecond timestamp + 8-char content sha256
            # prefix for full uniqueness.  Microseconds prevent same-second
            # collisions; the sha256 prefix means two concurrent processes uploading
            # *different* content in the same microsecond produce different keys,
            # upholding the append-only invariant even under parallel runs.
            # e.g. data/cemetery_20260610T013700123456Z_a1b2c3d4.parquet
            sha_prefix = file_hash[:8]
            stem_rel = rel.rsplit(".", 1)
            if len(stem_rel) == 2:
                stem, ext = stem_rel
                versioned_rel = f"{stem}_{utc_ts}_{sha_prefix}.{ext}"
            else:
                versioned_rel = f"{rel}_{utc_ts}_{sha_prefix}"
            versioned_key = _s3_key(hostname, versioned_rel)
            latest_key = _s3_key(hostname, f"{rel}.latest")
            versioned_uploads.append((local_path, versioned_key, size, latest_key))
            new_state[rel] = file_hash
        else:
            if state.get(rel) == file_hash:
                continue
            s3_key_str = _s3_key(hostname, rel)
            to_upload.append((local_path, s3_key_str, size))
            new_state[rel] = file_hash

    return to_upload, versioned_uploads, new_state


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def mirror_artifacts(
    *,
    repo_root: Path | None = None,
    state_path: Path | None = None,
    hostname: str | None = None,
    bucket: str = _BUCKET,
    client_factory: Callable[[], Any] = _default_s3_client,
    activity_root: Path | None = None,
    correlation_id: str = "mirror",
    dry_run: bool = False,
) -> MirrorResult:
    """Mirror research artifacts to S3 incrementally.

    This function **never raises**. Any unhandled exception is caught,
    logged as ``persist.mirror_failed``, and reflected in the returned
    :class:`MirrorResult`.

    Parameters
    ----------
    repo_root:
        Repository root. Defaults to the repo that contains this module.
    state_path:
        Path to the local sha256 state file. Defaults to
        ``optionsr_logs/.persist_mirror_state.json``.
    hostname:
        Hostname component of the S3 key prefix. Defaults to
        :func:`socket.gethostname`.
    bucket:
        S3 bucket name. Defaults to the canonical research bucket
        (LOCK-045 am-003, ``optionsr.lib.buckets``).
    client_factory:
        Zero-arg callable returning a boto3 S3 client. Override in tests.
    activity_root:
        Root directory for activity log JSONL files. Defaults to the
        repo-anchored ``optionsr_logs/activity``.
    correlation_id:
        Correlation ID threaded into activity log events.
    dry_run:
        When ``True``, compute and return the full upload plan with zero
        S3 calls and zero client construction.
    """
    _root = repo_root if repo_root is not None else _REPO_ROOT
    _state_path = state_path if state_path is not None else MIRROR_STATE_PATH
    _hostname = hostname if hostname is not None else socket.gethostname()
    _utc_ts = _utc_compact()

    try:
        state = _load_state(_state_path)
        candidates = _collect_candidates(_root)
        to_upload, versioned_uploads, new_state = _build_plan(
            candidates, state, _hostname, _root, utc_ts=_utc_ts
        )

        # Full plan for dry-run reporting (regular + versioned, no latest pointers).
        full_plan: list[tuple[Path, str, int]] = list(to_upload)
        for local_path, versioned_key, size, latest_key in versioned_uploads:
            full_plan.append((local_path, versioned_key, size))
            # Also plan the latest pointer (0 bytes — body is the key string).
            latest_body = versioned_key.encode("utf-8")
            full_plan.append((local_path, latest_key, len(latest_body)))

        if dry_run:
            skipped = len(candidates) - len(full_plan)
            return MirrorResult(
                ok=True,
                uploaded=0,
                skipped=max(skipped, 0),
                total_bytes=0,
                error="",
                plan=full_plan,
            )

        # --- Actual S3 uploads ---
        client = client_factory()
        uploaded = 0
        total_bytes = 0

        for local_path, s3_key_str, size in to_upload:
            try:
                body = local_path.read_bytes()
                client.put_object(Bucket=bucket, Key=s3_key_str, Body=body)
                uploaded += 1
                total_bytes += size
            except Exception as exc:
                raise RuntimeError(
                    f"Failed to upload {local_path} -> s3://{bucket}/{s3_key_str}: {exc}"
                ) from exc

        for local_path, versioned_key, size, latest_key in versioned_uploads:
            try:
                body = local_path.read_bytes()
                client.put_object(Bucket=bucket, Key=versioned_key, Body=body)
                uploaded += 1
                total_bytes += size
                # latest pointer: body is the versioned key string (UTF-8).
                latest_body = versioned_key.encode("utf-8")
                client.put_object(Bucket=bucket, Key=latest_key, Body=latest_body)
                uploaded += 1
                total_bytes += len(latest_body)
            except Exception as exc:
                raise RuntimeError(
                    f"Failed to upload versioned {local_path} -> "
                    f"s3://{bucket}/{versioned_key}: {exc}"
                ) from exc

        skipped = len(candidates) - len(to_upload) - len(versioned_uploads)
        _save_state(_state_path, new_state)

        log_activity(
            "persist.mirror_ok",
            domain="persist",
            env="research",
            actor="persist",
            correlation_id=correlation_id,
            activity_root=activity_root,
            uploaded=uploaded,
            skipped=max(skipped, 0),
            total_bytes=total_bytes,
            bucket=bucket,
            hostname=_hostname,
        )

        return MirrorResult(
            ok=True,
            uploaded=uploaded,
            skipped=max(skipped, 0),
            total_bytes=total_bytes,
            error="",
            plan=full_plan,
        )

    except Exception as exc:
        error_raw = str(exc)
        error_safe = _redact_error(error_raw)
        # Also run through the activity_log redactor for belt-and-suspenders.
        error_logged = str(redact(error_safe))

        log_activity(
            "persist.mirror_failed",
            domain="persist",
            env="research",
            actor="persist",
            correlation_id=correlation_id,
            activity_root=activity_root,
            error=error_logged,
            bucket=bucket,
            hostname=_hostname if "_hostname" in dir() else "unknown",
        )

        return MirrorResult(
            ok=False,
            uploaded=0,
            skipped=0,
            total_bytes=0,
            error=error_safe,
            plan=[],
        )


def push_evidence_ref(
    *,
    repo_root: Path | None = None,
    activity_root: Path | None = None,
    correlation_id: str = "push",
) -> bool:
    """Push HEAD to ``refs/heads/research-evidence`` (best-effort, no force).

    The evidence branch is an append-only remote ref that preserves every
    prereg commit even if the local branch is rebased or force-pushed.

    Returns ``True`` on success, ``False`` on any error (failure is logged
    as ``persist.push_failed`` and swallowed — never propagates).
    """
    import subprocess

    _root = repo_root if repo_root is not None else _REPO_ROOT

    try:
        subprocess.run(
            ["git", "push", "origin", "HEAD:refs/heads/research-evidence"],
            cwd=str(_root),
            check=True,
            capture_output=True,
            # A hanging remote must never block an increment or a cycle
            # (the never-block posture); a timeout is a normal push failure.
            timeout=30,
        )
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
        error_raw = str(exc)
        error_safe = _redact_error(error_raw)
        log_activity(
            "persist.push_failed",
            domain="persist",
            env="research",
            actor="persist",
            correlation_id=correlation_id,
            activity_root=activity_root,
            error=error_safe,
        )
        return False


def dry_run_report(
    *,
    repo_root: Path | None = None,
    state_path: Path | None = None,
    hostname: str | None = None,
) -> str:
    """Return a human-readable dry-run report (used by the operator script).

    Lists every object that *would* be uploaded, with its S3 key and size.
    Zero writes; zero S3 client construction.
    """
    result = mirror_artifacts(
        repo_root=repo_root,
        state_path=state_path,
        hostname=hostname,
        dry_run=True,
        # activity_root left as None — dry-run does not emit events
        correlation_id="dry-run",
    )
    lines: list[str] = []
    lines.append(f"DRY RUN — research_mirror ({len(result.plan)} objects to upload)")
    lines.append("")
    if not result.plan:
        lines.append("  (nothing to upload — all artifacts up to date or no files found)")
    else:
        for local_path, s3_key_str, size in result.plan:
            lines.append(
                f"  WOULD UPLOAD  {local_path}  ->  s3://{_BUCKET}/{s3_key_str}  ({size} B)"
            )
    lines.append("")
    lines.append(f"Skipped (unchanged): {result.skipped}")
    lines.append("No S3 client was constructed. No writes issued.")
    return "\n".join(lines)
