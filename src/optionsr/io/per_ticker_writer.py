"""Per-ticker Parquet writer for signal-sleeve scalar outputs (PR-E).

This is the first per-ticker writer in the codebase.  It establishes the
on-disk layout the Phase-8 stitching layer will read back, and the
``per_ticker_guard`` CI re-runs each ``as_of`` and asserts the value is
bit-identical (idempotent overwrite, not append).

Layout::

    {root}/{sleeve}/{feature}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-{HHMMSS}.parquet

The unique key is ``(sleeve, feature, ticker, as_of)`` at one-second
resolution.  Two different ``as_of`` values that land on the same UTC
date produce two distinct ``part-{HHMMSS}.parquet`` files in the same
``asof_date=...`` directory.  Two writes at the same ``as_of`` (to the
second) OVERWRITE - the guard expects bit-identical recomputation.

Concurrency
-----------
Writes go to ``<final>.tmp`` first; the final filename is created via
``os.replace`` for an atomic rename on POSIX.  If anything raises
before the replace, the ``.tmp`` is cleaned up in the ``except``
branch.

Timezone
--------
``as_of`` must be tz-aware.  ``ValueError`` is raised on naive input -
silent UTC promotion would mis-partition data written by callers in
different local zones for the same UTC instant.  Partition date and
filename HHMMSS are derived from ``as_of.astimezone(UTC)``.

LOCK-007: lives in ``optionsr.io``, importable by ``signals.*``;
imports nothing from ``signals`` / ``sleeves`` / ``agents``.
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

__all__ = ["write_per_ticker"]


def _require_nonempty(value: str, name: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{name} must be a non-empty string; got {value!r}")
    return value


def _require_tz_aware(t: dt.datetime, name: str) -> dt.datetime:
    if t.tzinfo is None or t.tzinfo.utcoffset(t) is None:
        raise ValueError(f"{name} must be tz-aware; got naive datetime {t!r}")
    return t.astimezone(dt.UTC)


def write_per_ticker(
    *,
    sleeve: str,
    feature: str,
    ticker: str,
    as_of: dt.datetime,
    value: float,
    root: Path,
) -> Path:
    """Persist a single ``value`` to the per-ticker Parquet store.

    Args:
        sleeve:  Signal sleeve identifier, e.g. ``"S_FLOW"``.  Becomes
            the first partition level.
        feature: Feature identifier, e.g. ``"f8"`` or
            ``"aggressive_flow"``.  Second partition level.
        ticker:  Underlying ticker; uppercased in the partition key.
        as_of:   tz-aware datetime; partition date and filename HHMMSS
            are taken from its UTC view.
        value:   Scalar feature value.  Stored as ``float64`` even if
            the caller passes ``int`` or ``numpy.float32``.
        root:    Base directory for the Parquet store.  Created if
            absent.

    Returns:
        The absolute path of the written ``.parquet`` file.

    Raises:
        ValueError: if any of ``sleeve``, ``feature``, ``ticker`` is
            empty, or if ``as_of`` is naive.
    """
    _require_nonempty(sleeve, "sleeve")
    _require_nonempty(feature, "feature")
    _require_nonempty(ticker, "ticker")
    as_of_utc = _require_tz_aware(as_of, "as_of")

    asof_date = as_of_utc.strftime("%Y-%m-%d")
    asof_hms = as_of_utc.strftime("%H%M%S")
    ticker_u = ticker.upper()

    partition_dir = Path(root) / sleeve / feature / f"ticker={ticker_u}" / f"asof_date={asof_date}"
    partition_dir.mkdir(parents=True, exist_ok=True)

    final_path = partition_dir / f"part-{asof_hms}.parquet"
    tmp_path = partition_dir / f"part-{asof_hms}.parquet.tmp"

    table = pa.table(
        {
            "sleeve": pa.array([sleeve], type=pa.string()),
            "feature": pa.array([feature], type=pa.string()),
            "ticker": pa.array([ticker_u], type=pa.string()),
            "as_of": pa.array([as_of_utc], type=pa.timestamp("ns", tz="UTC")),
            "value": pa.array([float(value)], type=pa.float64()),
        }
    )

    try:
        pq.write_table(table, tmp_path)
        os.replace(tmp_path, final_path)
    except Exception:
        try:
            tmp_path.unlink()
        except FileNotFoundError:
            pass
        raise

    return final_path
