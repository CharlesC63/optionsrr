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
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml

__all__ = [
    "aggregate",
    "family_count_including",
    "increment_manifest",
    "load_aggregation_rule",
    "read_manifest",
]

# LOCK-035 Option A default: the conservative cumulative configuration count.
# The string lives here only as the missing/invalid-config FAIL-SAFE; the
# operative value ships in config/generated_multiplicity.yaml (the schedule the
# Board ratifies). This is a methodology selector, not a gate threshold literal.
_DEFAULT_AGGREGATION = "cumulative_configurations"
_KNOWN_AGGREGATIONS = frozenset({"cumulative_configurations", "cumulative_campaigns"})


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


def family_count_including(path: Path, grid_size: int, *, config_path: Path | None = None) -> int:
    """The generated-family trial count INCLUDING the current campaign.

    Reads the on-disk count of PREVIOUSLY adjudicated generated campaigns,
    aggregates per the config rule, and adds the current campaign's contribution
    (its ``grid_size`` under ``cumulative_configurations``; 1 under
    ``cumulative_campaigns``). The manifest on disk is NOT mutated here — that is
    what guarantees the increment (after the gate) cannot double-count the
    current cycle. This is the loop's read-before-gate value.
    """
    if grid_size < 1:
        raise ValueError(f"grid_size must be >= 1, got {grid_size!r}")
    rule = load_aggregation_rule(config_path)
    count_before = aggregate(read_manifest(path), rule)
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
