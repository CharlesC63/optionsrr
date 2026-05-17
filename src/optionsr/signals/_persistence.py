"""Per-ticker persistence helper for signal sleeves (Phase 7).

Resolves Phase 6 deviation (i): math primitives in ``optionsr.lib.afml.*``
MUST NOT write to disk. Signal sleeves call ``find_min_d`` (pure compute,
returns ``d``) and then call ``write_frac_diff_d`` here to persist the
result to ``feature_registry/per_ticker/<ticker>.yaml``.

This module lives under ``optionsr.signals`` (NOT under ``lib/``) because
disk I/O is a sleeve responsibility, not a math-primitive responsibility.
The layered-import contract (LOCK-007) holds:

    agents -> sleeves -> signals -> indicators -> validation -> data -> lib

so signals MAY import from optionsr.lib.* but the reverse is forbidden.

Public API:
    write_frac_diff_d  — append/overwrite a single frac_diff entry
    read_per_ticker    — read the full per_ticker YAML for a ticker

Both are pure on the ``per_ticker_dir`` argument, so unit tests can pass
``tmp_path``.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypedDict

import yaml

__all__ = ["FracDiffEntryDict", "FitWindowDict", "read_per_ticker", "write_frac_diff_d"]


class FitWindowDict(TypedDict):
    start: str
    end: str
    n_obs: int


class FracDiffEntryDict(TypedDict, total=False):
    d: float
    adf_threshold: float
    adf_pvalue: float
    series_label: str
    fit_window: FitWindowDict
    fit_timestamp: str
    mlfinpy_thresh: float
    notes: str | None


def _per_ticker_path(per_ticker_dir: Path, ticker: str) -> Path:
    return per_ticker_dir / f"{ticker}.yaml"


def read_per_ticker(per_ticker_dir: Path, ticker: str) -> dict[str, Any]:
    """Read the full per_ticker YAML for a ticker.

    Raises:
        FileNotFoundError: if the file does not exist.
        ValueError: if YAML is malformed.
    """
    path = _per_ticker_path(per_ticker_dir, ticker)
    if not path.exists():
        raise FileNotFoundError(f"no per_ticker file for {ticker!r} at {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: top-level YAML must be a mapping")
    return data


def write_frac_diff_d(
    per_ticker_dir: Path,
    ticker: str,
    feature_id: str,
    entry: FracDiffEntryDict,
    *,
    universe_version: str | None = None,
) -> Path:
    """Append or overwrite a ``frac_diff`` entry for one (ticker, feature_id).

    Idempotent: re-running with the same arguments overwrites the prior
    entry and bumps ``last_updated`` to ``datetime.now(timezone.utc)``.
    Other keys in ``frac_diff``, plus ``calibration`` and ``regime_tags``,
    are preserved.

    Args:
        per_ticker_dir: ``feature_registry/per_ticker/`` (or tmp_path for tests).
        ticker: One of the universe tickers (validated downstream by the linter).
        feature_id: One of the cards in ``feature_registry/cards/``.
        entry: A dict matching ``FracDiffEntryDict`` (validated by the linter
            after write).
        universe_version: If provided, overwrites the file's ``universe_version``
            field. If None, the existing value is preserved (or a placeholder
            inserted if the file is freshly created — though the standard flow
            seeds files via PR-A1 with the version already set).

    Returns:
        The path to the per_ticker file.

    Raises:
        FileNotFoundError: if the per_ticker file doesn't exist. This helper
            does NOT create new files — seeding is a one-time PR-A1 task.
        ValueError: if the YAML is malformed or the required top-level keys
            are missing.
    """
    path = _per_ticker_path(per_ticker_dir, ticker)
    if not path.exists():
        raise FileNotFoundError(
            f"refusing to create per_ticker file for {ticker!r} on the fly. "
            f"Seed all universe tickers via PR-A1 first."
        )

    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: top-level YAML must be a mapping")

    # Required top-level keys; if missing, the file was hand-edited badly.
    for required in ("ticker", "universe_version", "last_updated"):
        if required not in data:
            raise ValueError(f"{path.name}: missing required top-level key {required!r}")

    if data["ticker"] != ticker:
        raise ValueError(
            f"{path.name}: file's ticker {data['ticker']!r} does not match argument {ticker!r}"
        )

    if universe_version is not None:
        data["universe_version"] = universe_version

    frac_diff = data.setdefault("frac_diff", {})
    if not isinstance(frac_diff, dict):
        raise ValueError(f"{path.name}: frac_diff must be a mapping")

    # The entry dict is dumped as-is; the linter on the next CI run validates
    # the full schema (extra='forbid', ADF passes, d-bounds, etc.).
    frac_diff[feature_id] = dict(entry)

    data["last_updated"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with path.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(data, fh, sort_keys=False, default_flow_style=False)

    return path
