"""Read-only loader for models/registry.yaml (LOCK-002 — promote.py is sole writer).

Extracted from ``agents/regime.py``'s private ``_load_registry_entry`` so that
any agent node can consume registry entries without duplicating the YAML-read
logic. LOCK-007: this module is in ``lib/`` and imports NOTHING from higher
layers (agents, sleeves, signals, indicators, validation, data).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml  # type: ignore[import-untyped]

_REPO_ROOT = Path(__file__).resolve().parents[3]
_REGISTRY_PATH = _REPO_ROOT / "models" / "registry.yaml"


def load_registry(path: Path | None = None) -> dict[str, Any]:
    """Return the full registry dict. Read-only per LOCK-002."""
    p = path or _REGISTRY_PATH
    with p.open() as fh:
        return yaml.safe_load(fh) or {}


def load_entry(slot: str, key: str, path: Path | None = None) -> dict[str, Any]:
    """Return a single registry entry; raise RuntimeError if absent or not a dict.

    Parameters
    ----------
    slot:
        Top-level slot in registry.yaml, e.g. ``"current_paper"``.
    key:
        Entry key within the slot, e.g. ``"regime_v0_1_0"``.
    path:
        Override the registry path (used in tests).

    Raises
    ------
    RuntimeError
        If ``slot`` or ``key`` is absent, or if the resolved value is not a dict.
    """
    registry = load_registry(path)
    try:
        entry = registry[slot][key]
    except (KeyError, TypeError) as exc:
        raise RuntimeError(
            f"models/registry.yaml missing {slot}.{key}"
        ) from exc
    if not isinstance(entry, dict):
        raise RuntimeError(
            f"models/registry.yaml entry {slot}.{key} not a dict; got {type(entry).__name__}"
        )
    return entry
