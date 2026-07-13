"""Promotion manifest — the content contract between station ⑤ and promote.py.

P2.1 (RESEARCH_COMPLETE): the operator-approval bridge writes ONE
``promotion_manifest.yaml`` per survivor onto the ``promo/<key>`` branch; the
operator's squash-merge of that PR is the approval artifact; and
``scripts/promote.py --from-merged-manifest <key>`` re-reads the manifest FROM
``origin/main`` (``git show``), verifies its sha256 equals the local copy
being promoted, and only then writes the registry. The guard is CONTENT-based
(sha256 of the manifest bytes), not ancestry-based — squash-merge rewrites
SHAs, so ancestry proofs are neither necessary nor sound (red-team BLOCKER
fix, directive P2.1).

promote.py deliberately does NOT import this module (it stays standalone /
registry-lane); it reads the YAML with pinned field names. The parity between
this writer and promote.py's reader is enforced by
``tests/registry/test_promotion_manifest_parity.py``.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

#: Repo-relative directory the bridge writes manifests under; the merged-
#: manifest guard reads ``origin/main:<MANIFEST_RELDIR>/<key>/promotion_manifest.yaml``.
MANIFEST_RELDIR = "optionsr_logs/research/promotions"

#: The four ship-rule metric keys (values from GateOutcome.metrics; thresholds
#: live ONLY in lib/afml/gates.py — LOCK-027; this module never re-declares them).
FOUR_METRIC_KEYS: tuple[str, ...] = ("auc", "path_ic", "dsr", "net_sharpe")

#: Required top-level YAML fields (pinned; promote.py's reader mirrors this
#: list literally — parity-tested).
REQUIRED_FIELDS: tuple[str, ...] = (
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

SCHEMA_VERSION = "1"


class PromotionManifestError(ValueError):
    """Malformed or incomplete promotion manifest (fail-closed)."""


@dataclass(frozen=True)
class ManifestArtifact:
    """One bundled artifact: repo-relative path + sha256 of its bytes."""

    relpath: str
    sha256: str


@dataclass(frozen=True)
class PromotionManifest:
    key: str
    correlation_id: str
    created_at: str  # UTC ISO-8601
    lock_ref: str
    initiated_by: str
    metrics: Mapping[str, float]
    artifacts: tuple[ManifestArtifact, ...]
    board_votes_digest: str
    artifact_uri: str = ""  # the campaign artifact URI promote.py will register
    schema_version: str = SCHEMA_VERSION
    extra: Mapping[str, Any] = field(default_factory=dict)

    def manifest_relpath(self) -> str:
        return f"{MANIFEST_RELDIR}/{self.key}/promotion_manifest.yaml"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(Path(path).read_bytes())


def render_manifest(m: PromotionManifest) -> str:
    """Deterministic YAML (sorted keys) — byte-stable so sha256 comparison
    between the promo-branch copy and the squash-merged origin/main copy is
    meaningful."""
    missing = [k for k in FOUR_METRIC_KEYS if k not in m.metrics]
    if missing:
        raise PromotionManifestError(f"metrics missing required keys: {missing}")
    if not m.artifacts:
        raise PromotionManifestError("a promotion manifest must bundle >= 1 artifact")
    payload: dict[str, Any] = {
        "schema_version": m.schema_version,
        "key": m.key,
        "correlation_id": m.correlation_id,
        "created_at": m.created_at,
        "lock_ref": m.lock_ref,
        "initiated_by": m.initiated_by,
        "artifact_uri": m.artifact_uri,
        "metrics": {k: float(m.metrics[k]) for k in sorted(m.metrics)},
        "artifacts": [
            {"relpath": a.relpath, "sha256": a.sha256}
            for a in sorted(m.artifacts, key=lambda a: a.relpath)
        ],
        "board_votes_digest": m.board_votes_digest,
    }
    if m.extra:
        payload["extra"] = dict(sorted(m.extra.items()))
    return yaml.safe_dump(payload, sort_keys=True)


def parse_manifest(text: str) -> PromotionManifest:
    """Strict parse — every REQUIRED_FIELDS key present, four metrics present,
    every artifact row carrying relpath + 64-hex sha256. Fail-closed."""
    raw = yaml.safe_load(text)
    if not isinstance(raw, dict):
        raise PromotionManifestError("manifest root must be a mapping")
    missing = [k for k in REQUIRED_FIELDS if k not in raw]
    if missing:
        raise PromotionManifestError(f"manifest missing required fields: {missing}")
    if str(raw["schema_version"]) != SCHEMA_VERSION:
        raise PromotionManifestError(
            f"unsupported manifest schema_version {raw['schema_version']!r}"
        )
    metrics = raw["metrics"]
    if not isinstance(metrics, dict):
        raise PromotionManifestError("metrics must be a mapping")
    missing_metrics = [k for k in FOUR_METRIC_KEYS if k not in metrics]
    if missing_metrics:
        raise PromotionManifestError(f"metrics missing required keys: {missing_metrics}")
    artifacts_raw = raw["artifacts"]
    if not isinstance(artifacts_raw, list) or not artifacts_raw:
        raise PromotionManifestError("artifacts must be a non-empty list")
    artifacts = []
    for row in artifacts_raw:
        if not isinstance(row, dict) or "relpath" not in row or "sha256" not in row:
            raise PromotionManifestError(f"malformed artifact row: {row!r}")
        digest = str(row["sha256"])
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise PromotionManifestError(f"artifact sha256 not 64-hex: {row['relpath']}")
        artifacts.append(ManifestArtifact(relpath=str(row["relpath"]), sha256=digest))
    return PromotionManifest(
        key=str(raw["key"]),
        correlation_id=str(raw["correlation_id"]),
        created_at=str(raw["created_at"]),
        lock_ref=str(raw["lock_ref"]),
        initiated_by=str(raw["initiated_by"]),
        metrics={str(k): float(v) for k, v in metrics.items()},
        artifacts=tuple(artifacts),
        board_votes_digest=str(raw["board_votes_digest"]),
        artifact_uri=str(raw.get("artifact_uri", "")),
        extra=dict(raw.get("extra", {})),
    )


def build_manifest(
    *,
    key: str,
    correlation_id: str,
    lock_ref: str,
    initiated_by: str,
    metrics: Mapping[str, float],
    artifact_paths: Sequence[Path],
    repo_root: Path,
    board_votes_digest: str,
    artifact_uri: str = "",
    now: datetime,
    extra: Mapping[str, Any] | None = None,
) -> PromotionManifest:
    """Hash every bundled artifact file and assemble the manifest."""
    artifacts = tuple(
        ManifestArtifact(
            relpath=str(Path(p).resolve().relative_to(Path(repo_root).resolve())),
            sha256=sha256_file(p),
        )
        for p in artifact_paths
    )
    return PromotionManifest(
        key=key,
        correlation_id=correlation_id,
        created_at=now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        lock_ref=lock_ref,
        initiated_by=initiated_by,
        metrics=metrics,
        artifacts=artifacts,
        board_votes_digest=board_votes_digest,
        artifact_uri=artifact_uri,
        extra=dict(extra or {}),
    )
