"""Generated-family trial manifest (PR-GATE-GLOBAL-MULTIPLICITY / LOCK-035).

A persistent counter of adjudicated **generated-edge** campaigns and the
configuration count (grid size) each one tested. It is **deliberately separate**
from the global ``optionsr_logs/trial_manifest.json`` (LOCK-011, written only by
``scripts/log_trial.py``): the generative-discovery family (PR-HYP-GEN-049) is
cleanly scoped here so curated-human trials never inflate it and the generated
family's cumulative multiple-testing surface can deflate the gate honestly.

The cumulative count this module aggregates is the ``n_study`` FLOOR the loop
applies to a generated campaign's gate (LOCK-035 Option A). The aggregation rule
is a config constant (``config/generated_multiplicity.yaml``), never a code
literal (LOCK-027 §7).

Lifecycle (the loop owns the ordering):

* **read-before-gate** — :func:`family_count_including` reads the on-disk count
  of PREVIOUSLY adjudicated generated campaigns and adds the current campaign's
  contribution WITHOUT mutating disk, so the current cycle's gate deflates
  against a family count that includes itself;
* **increment-after-gate** — :func:`increment_manifest` appends the current
  campaign's configuration count once the gate has adjudicated it, mirroring the
  global trial manifest's after-gate position so the NEXT generated campaign
  sees this one (and never double-counts the current one).

Inert until 049 marks edges ``generated``: with no generated campaign
adjudicated, the manifest file is never created, :func:`read_manifest` returns
zeros, and the loop never reads or writes it — so every current (non-generated)
edge gates byte-identically.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

__all__ = [
    "GeneratedManifestResetError",
    "aggregate",
    "check_not_regressed",
    "committed_high_water",
    "family_count_including",
    "increment_manifest",
    "load_aggregation_rule",
    "load_vacations",
    "read_manifest",
]

# LOCK-035 Option A default: the conservative cumulative configuration count.
# The string lives here only as the missing/invalid-config FAIL-SAFE; the
# operative value ships in config/generated_multiplicity.yaml (the schedule the
# Board ratifies). This is a methodology selector, not a gate threshold literal.
_DEFAULT_AGGREGATION = "cumulative_configurations"
_KNOWN_AGGREGATIONS = frozenset({"cumulative_configurations", "cumulative_campaigns"})

# PR-GEN-MANIFEST-DURABILITY (LOCK-036): the durable refs that witness the
# generated-family counter's committed high-water mark. ``research-evidence`` is
# updated by scripts/log_generated_trial.py after every increment and SURVIVES a
# ``git reset --hard`` (reset only moves HEAD/its branch, not named refs), so the
# high-water mark can be recovered even when HEAD + the working-tree file have
# both been rewound — the canonical reset signature. Mirrors LOCK-011's
# log_trial.py regression belt.
_DURABLE_REFS = ("HEAD", "refs/heads/research-evidence", "origin/research-evidence")


class GeneratedManifestResetError(RuntimeError):
    """The working-tree generated-family counter has regressed below the committed
    high-water mark — a ``git reset --hard``, fresh clone, or working-tree drift.

    Raised by :func:`check_not_regressed` (read-before-gate). The count is a
    MONOTONIC, non-decreasing high-water mark (LOCK-036): a value below the
    committed mark means the n_study floor would silently COLLAPSE and generated
    edges would be UNDER-deflated, weakening the false-discovery protection. The
    loop translates this into a CRITICAL anomaly and HALTS rather than gating
    against an under-deflated n_study — a reset weakens nothing silently.
    """


def _zero_manifest() -> dict[str, Any]:
    return {"n_campaigns": 0, "n_configurations": 0, "history": []}


def _default_config_path() -> Path:
    # src/optionsr/agents/research/generated_manifest.py -> repo root is parents[4].
    return Path(__file__).resolve().parents[4] / "config" / "generated_multiplicity.yaml"


def load_aggregation_rule(config_path: Path | None = None) -> str:
    """Return the generated-family aggregation rule from config (LOCK-035).

    Fail-safe: a missing / unreadable / malformed file or an unrecognised rule
    falls back to the conservative default ``cumulative_configurations`` (never
    raises), mirroring the data_coverage registry's missing-file fail-safe. A
    present, valid file is authoritative.
    """
    path = Path(config_path) if config_path is not None else _default_config_path()
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return _DEFAULT_AGGREGATION
    if not isinstance(raw, dict):
        return _DEFAULT_AGGREGATION
    rule = raw.get("aggregation", _DEFAULT_AGGREGATION)
    if rule not in _KNOWN_AGGREGATIONS:
        return _DEFAULT_AGGREGATION
    return str(rule)


def load_vacations(config_path: Path | None = None) -> dict[str, int]:
    """Ratified trial-vacation totals (LOCK-052) to subtract at gate-read time.

    Reads the ``vacations:`` list from the multiplicity config. A vacation is a
    LOCK-ratified ruling that specific adjudicated generated campaigns were run
    on data later found absent/unready (recorded in config/data_coverage.yaml),
    so their trials do not represent honest tests of the confirmatory window.
    The on-disk manifest and its monotonic high-water guard (LOCK-036) are
    UNTOUCHED — a vacation is an aggregation-time subtraction, never a rewind
    of the record ("the counter of trials cannot be turned back"; the record
    stands, the statistical input is corrected).

    Fail-safe direction: a missing/unreadable file, a malformed list, or a
    malformed entry (missing ``edge_id``/``authority``, non-int or negative
    counts) contributes NOTHING — an invalid vacation can never lower the
    deflation.
    """
    path = Path(config_path) if config_path is not None else _default_config_path()
    totals = {"n_configurations": 0, "n_campaigns": 0}
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return totals
    if not isinstance(raw, dict):
        return totals
    entries = raw.get("vacations")
    if not isinstance(entries, list):
        return totals
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if not isinstance(entry.get("edge_id"), str) or not isinstance(entry.get("authority"), str):
            continue
        n_cfg = entry.get("n_configurations")
        n_camp = entry.get("n_campaigns")
        if not isinstance(n_cfg, int) or not isinstance(n_camp, int):
            continue
        if isinstance(n_cfg, bool) or isinstance(n_camp, bool) or n_cfg < 0 or n_camp < 0:
            continue
        totals["n_configurations"] += n_cfg
        totals["n_campaigns"] += n_camp
    return totals


def read_manifest(path: Path) -> dict[str, Any]:
    """Read the generated-family manifest.

    A MISSING file is the legitimate "no generated campaign adjudicated yet"
    state and returns zeros (the file is not created here — only
    :func:`increment_manifest` writes). A present-but-corrupt/malformed file is
    an operational anomaly that would silently UNDER-deflate the family, so it
    raises ``ValueError`` rather than masking the count — honest failure over a
    too-low multiplicity floor.
    """
    p = Path(path)
    if not p.is_file():
        return _zero_manifest()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"generated trial manifest {p} is unreadable/corrupt: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"generated trial manifest {p}: top-level must be a JSON object")
    data.setdefault("n_campaigns", 0)
    data.setdefault("n_configurations", 0)
    data.setdefault("history", [])
    return data


def aggregate(manifest: dict[str, Any], rule: str) -> int:
    """Map a manifest to a single family count per the aggregation ``rule``.

    ``cumulative_configurations`` (default) -> the summed grid sizes; any other
    (i.e. ``cumulative_campaigns``) -> the campaign count.
    """
    if rule == "cumulative_campaigns":
        return int(manifest.get("n_campaigns", 0))
    return int(manifest.get("n_configurations", 0))


def _counters_from_ref(repo_root: Path, ref: str, relpath: str) -> dict[str, int] | None:
    """Return ``{n_campaigns, n_configurations}`` from the manifest committed on
    *ref*, or ``None`` if git is unavailable, the ref/file is absent, or the blob
    cannot be parsed. Best-effort and never raises (mirrors log_trial.py)."""
    try:
        result = subprocess.run(
            ["git", "-C", str(repo_root), "show", f"{ref}:{relpath}"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode != 0:
            return None
        data = json.loads(result.stdout)
        if isinstance(data, dict):
            return {
                "n_campaigns": int(data.get("n_campaigns", 0)),
                "n_configurations": int(data.get("n_configurations", 0)),
            }
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError, TypeError):
        pass
    return None


def committed_high_water(path: Path, *, repo_root: Path) -> dict[str, int] | None:
    """The committed high-water mark of the generated-family counters.

    Returns the element-wise MAX of ``n_campaigns`` and ``n_configurations``
    across all durable refs (:data:`_DURABLE_REFS`), or ``None`` if no durable ref
    carries a parseable manifest (git unavailable, fresh repo, manifest never
    committed). Taking the max across refs means a ``git reset --hard`` — which
    rewinds HEAD but not ``refs/heads/research-evidence`` — cannot hide a counted
    increment. Mirrors LOCK-011's ``_committed_manifest_n``.
    """
    root = Path(repo_root)
    try:
        relpath = str(Path(path).resolve().relative_to(root.resolve()))
    except ValueError:
        return None  # manifest is not under repo_root -> cannot map it to a ref
    best: dict[str, int] | None = None
    for ref in _DURABLE_REFS:
        counters = _counters_from_ref(root, ref, relpath)
        if counters is None:
            continue
        if best is None:
            best = counters
        else:
            best = {
                "n_campaigns": max(best["n_campaigns"], counters["n_campaigns"]),
                "n_configurations": max(best["n_configurations"], counters["n_configurations"]),
            }
    return best


def check_not_regressed(path: Path, *, repo_root: Path) -> None:
    """Fail-closed monotonic guard (LOCK-036). Read-before-gate.

    Raises :class:`GeneratedManifestResetError` if EITHER working-tree counter is
    below the committed high-water mark — the signature of a ``git reset --hard``,
    a fresh clone that dropped the working-tree edits, or any drift that would
    silently LOWER the n_study floor. Graceful tolerances (proceed, no raise):

    * git unavailable / no durable ref carries the manifest (``committed_high_water``
      returns ``None``) — the legitimate pre-first-commit state;
    * the manifest is missing on disk (zeros) AND no committed mark exists.

    A present-but-corrupt manifest still raises via :func:`read_manifest` (honest
    failure over a too-low floor). The committed mark is treated as authoritative:
    the loop must NOT proceed with the stale working-tree value.
    """
    high_water = committed_high_water(path, repo_root=repo_root)
    if high_water is None:
        return  # no durable witness -> nothing to regress against (tolerate)
    working = read_manifest(path)  # raises on corrupt; zeros on legitimately-missing
    wt_campaigns = int(working.get("n_campaigns", 0))
    wt_configurations = int(working.get("n_configurations", 0))
    if (
        wt_configurations < high_water["n_configurations"]
        or wt_campaigns < high_water["n_campaigns"]
    ):
        raise GeneratedManifestResetError(
            f"generated-family counter regressed: working-tree "
            f"(campaigns={wt_campaigns}, configurations={wt_configurations}) is below the "
            f"committed high-water mark (campaigns={high_water['n_campaigns']}, "
            f"configurations={high_water['n_configurations']}). The n_study floor would "
            f"collapse and generated edges would be UNDER-deflated. Fail-closed (LOCK-036). "
            f"Reconcile by restoring the manifest from the evidence ref:\n"
            f"  git show research-evidence:{Path(path).name} > {path}"
        )


def family_count_including(
    path: Path,
    grid_size: int,
    *,
    config_path: Path | None = None,
    repo_root: Path | None = None,
) -> int:
    """The generated-family trial count INCLUDING the current campaign.

    Reads the on-disk count of PREVIOUSLY adjudicated generated campaigns,
    aggregates per the config rule, and adds the current campaign's contribution
    (its ``grid_size`` under ``cumulative_configurations``; 1 under
    ``cumulative_campaigns``). The manifest on disk is NOT mutated here — that is
    what guarantees the increment (after the gate) cannot double-count the
    current cycle. This is the loop's read-before-gate value.

    When ``repo_root`` is given (production), the fail-closed monotonic guard
    (:func:`check_not_regressed`, LOCK-036) runs FIRST: a working-tree counter
    below the committed high-water mark raises :class:`GeneratedManifestResetError`
    before any count is returned. ``repo_root=None`` (hermetic unit callers) skips
    the git check entirely and is byte-identical to the pre-LOCK-036 behaviour.
    """
    if grid_size < 1:
        raise ValueError(f"grid_size must be >= 1, got {grid_size!r}")
    if repo_root is not None:
        check_not_regressed(path, repo_root=repo_root)
    rule = load_aggregation_rule(config_path)
    count_before = aggregate(read_manifest(path), rule)
    # LOCK-052: subtract LOCK-ratified vacations (campaigns adjudicated on
    # absent/unready data) at gate-read only. The raw manifest — and therefore
    # the LOCK-036 monotonic guard above — never sees this subtraction.
    vacated = load_vacations(config_path)
    key = "n_configurations" if rule == "cumulative_configurations" else "n_campaigns"
    count_before = max(0, count_before - vacated[key])
    current = grid_size if rule == "cumulative_configurations" else 1
    return count_before + current


def increment_manifest(
    path: Path,
    *,
    grid_size: int,
    now: datetime,
    edge_id: str = "",
    correlation_id: str = "",
    git_commit: str = "",
    config_path: Path | None = None,
) -> int:
    """Append the current generated campaign's configuration count; return the
    new cumulative family count (aggregated per the config rule).

    Atomic (tempfile + ``os.replace``). Called AFTER the gate adjudicates, so the
    family count the gate saw for THIS cycle excluded this on-disk entry (it was
    added synthetically by :func:`family_count_including`); the NEXT generated
    campaign reads it from disk.
    """
    if grid_size < 1:
        raise ValueError(f"grid_size must be >= 1, got {grid_size!r}")
    p = Path(path)
    manifest = read_manifest(p)
    n_campaigns = int(manifest["n_campaigns"]) + 1
    n_configurations = int(manifest["n_configurations"]) + int(grid_size)
    history = list(manifest["history"])
    history.append(
        {
            "n_campaigns": n_campaigns,
            "n_configurations": n_configurations,
            "grid_size": int(grid_size),
            "edge_id": edge_id,
            "correlation_id": correlation_id,
            "ts": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "git_commit": git_commit,
        }
    )
    new_data: dict[str, Any] = {
        "n_campaigns": n_campaigns,
        "n_configurations": n_configurations,
        "history": history,
    }
    _write_atomic(p, new_data)
    return aggregate(new_data, load_aggregation_rule(config_path))


def _write_atomic(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".generated_trial_tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
