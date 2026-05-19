"""Partition writer for triple-barrier labels (PR-I, Phase 8).

Sibling to :mod:`optionsr.io.per_ticker_writer`.  The existing per-ticker
writer emits a 5-column single-scalar row matching the feature-store
schema (``sleeve, feature, ticker, as_of, value``).  phase8.md §3.2's
labels schema is **10 columns** per row; the feature writer cannot
produce it.  This module ships a separate writer with a multi-row
input and the §3.2 schema baked into a pinned ``pyarrow.Schema``.

Partition layout (locked in PR-I.md §13.4 — labels go under a leading
``_labels`` segment so they're outside the feature-store
``{sleeve}/{feature}/...`` glob)::

    {root}/_labels/{label_name}/ticker={TICKER}/asof_date={YYYY-MM-DD}/part-000000.parquet

One Parquet file per ``(label_name, ticker, asof_date)`` partition.  The
filename is fixed at ``part-000000.parquet`` (whole-day-partition
convention — re-runs overwrite atomically via ``.tmp`` rename, same
pattern as ``write_per_ticker``).
"""

from __future__ import annotations

import datetime as dt
import os
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

__all__ = ["LABELS_SCHEMA", "LABELS_COLUMNS", "write_labels_partition"]


# Order matters: PR-J's stitch reader will project these columns by name,
# but a stable column order keeps row-group statistics aligned across
# files and makes pyarrow's dataset auto-discovery deterministic.
LABELS_COLUMNS: tuple[str, ...] = (
    "ticker",
    "as_of",
    "t1",
    "label",
    "pt_touch",
    "sl_touch",
    "meta_ret",
    "sigma_t",
    "h_seconds",
    "label_name",
)

LABELS_SCHEMA: pa.Schema = pa.schema(
    [
        ("ticker", pa.string()),
        ("as_of", pa.timestamp("ns", tz="UTC")),
        ("t1", pa.timestamp("ns", tz="UTC")),
        ("label", pa.int8()),
        ("pt_touch", pa.float64()),
        ("sl_touch", pa.float64()),
        ("meta_ret", pa.float64()),
        ("sigma_t", pa.float64()),
        ("h_seconds", pa.int64()),
        ("label_name", pa.string()),
    ]
)


def _require_nonempty(value: str, name: str) -> None:
    if not value or not isinstance(value, str):
        raise ValueError(f"{name} must be a non-empty str; got {value!r}")


def _require_utc_series(series: pd.Series, name: str) -> None:
    """Reject naive or non-UTC timestamp series at the writer boundary."""
    if not pd.api.types.is_datetime64_any_dtype(series):
        raise ValueError(f"{name} must be a datetime64 series; got dtype={series.dtype}")
    tz = getattr(series.dt, "tz", None)
    if tz is None:
        raise ValueError(f"{name} must be tz-aware UTC; got naive series")
    # pandas accepts tz=dt.UTC, tz=ZoneInfo('UTC'), or pytz.UTC — normalise
    # by comparing the UTC offset on a fixed reference timestamp.
    offset = pd.Timestamp("2024-01-01", tz=tz).utcoffset()
    if offset != dt.timedelta(0):
        raise ValueError(f"{name} must be UTC; got tz={tz!r}")


def write_labels_partition(
    *,
    label_name: str,
    ticker: str,
    asof_date: dt.date,
    rows: pd.DataFrame,
    root: Path,
) -> Path:
    """Persist a multi-row labels DataFrame to one Parquet file.

    Args:
        label_name: Partition name describing the barrier configuration
            (e.g. ``"tb_h30m_tp1.5sigma_sl1.0sigma"``).  Callers
            synthesise this — the writer does not.
        ticker:    Underlying ticker; uppercased in the partition key.
        asof_date: UTC date for the partition (one file per day).
        rows:      DataFrame matching ``LABELS_SCHEMA``.  Must contain
            tz-aware UTC ``as_of`` and ``t1`` columns; other columns are
            cast to the pinned ``pyarrow`` types on write.
        root:      Base directory for the labels store.  Created if
            absent.

    Returns:
        Absolute path of the written ``.parquet`` file.

    Raises:
        ValueError: on empty identifiers, naive/non-UTC timestamps in
            ``rows``, missing columns, or empty ``rows``.
    """
    _require_nonempty(label_name, "label_name")
    _require_nonempty(ticker, "ticker")
    if not isinstance(asof_date, dt.date) or isinstance(asof_date, dt.datetime):
        raise ValueError(f"asof_date must be a datetime.date (not datetime); got {asof_date!r}")
    if not isinstance(rows, pd.DataFrame):
        raise TypeError(f"rows must be a pandas DataFrame; got {type(rows)!r}")
    if rows.empty:
        raise ValueError("rows is empty; refusing to write an empty labels partition")

    missing = [c for c in LABELS_COLUMNS if c not in rows.columns]
    if missing:
        raise ValueError(f"rows is missing required columns: {missing}")

    _require_utc_series(rows["as_of"], "rows['as_of']")
    _require_utc_series(rows["t1"], "rows['t1']")

    # Project + reorder to the canonical column order, then cast to the
    # pinned pyarrow types.  This is the single line that fixes the §3.2
    # schema contract for every downstream reader.
    ordered = rows.loc[:, list(LABELS_COLUMNS)]
    table = pa.Table.from_pandas(ordered, schema=LABELS_SCHEMA, preserve_index=False)

    ticker_u = ticker.upper()
    asof_str = asof_date.strftime("%Y-%m-%d")
    partition_dir = (
        Path(root) / "_labels" / label_name / f"ticker={ticker_u}" / f"asof_date={asof_str}"
    )
    partition_dir.mkdir(parents=True, exist_ok=True)

    final_path = partition_dir / "part-000000.parquet"
    tmp_path = partition_dir / "part-000000.parquet.tmp"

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
