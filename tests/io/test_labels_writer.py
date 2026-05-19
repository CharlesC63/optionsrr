"""Tests for :mod:`optionsr.io.labels_writer` (PR-I).

Three anchors per Charles' lock for PR-I §13.4:

i.   Round-trip a 5-event table; reader sees all 10 columns + types
     matching phase8.md §3.2 exactly.
ii.  Atomic-rename — no ``.tmp`` leftover on success; ``.tmp`` cleaned
     on simulated write failure.
iii. Ticker uppercase + asof_date format embedded in partition path.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import pytest

from optionsr.io import labels_writer
from optionsr.io.labels_writer import (
    LABELS_COLUMNS,
    LABELS_SCHEMA,
    write_labels_partition,
)

UTC = dt.UTC


def _five_event_rows() -> pd.DataFrame:
    base = pd.Timestamp("2024-01-15T14:30:00Z")
    horizon = pd.Timedelta(minutes=30)
    return pd.DataFrame(
        {
            "ticker": ["AAPL"] * 5,
            "as_of": [base + pd.Timedelta(minutes=i) for i in range(5)],
            "t1": [base + horizon + pd.Timedelta(minutes=i) for i in range(5)],
            "label": [1, -1, 0, 1, 0],
            "pt_touch": [0.012, float("nan"), float("nan"), 0.018, float("nan")],
            "sl_touch": [float("nan"), -0.011, float("nan"), float("nan"), float("nan")],
            "meta_ret": [0.012, -0.011, 0.000, 0.018, -0.001],
            "sigma_t": [0.01, 0.01, 0.01, 0.01, 0.01],
            "h_seconds": [1800] * 5,
            "label_name": ["tb_h30m_tp1.5sigma_sl1.0sigma"] * 5,
        }
    )


# --- (i) Round-trip ----------------------------------------------------------


def test_labels_writer_round_trip_matches_phase8_3_2_schema(tmp_path: Path):
    rows = _five_event_rows()
    written = write_labels_partition(
        label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
        ticker="AAPL",
        asof_date=dt.date(2024, 1, 15),
        rows=rows,
        root=tmp_path,
    )
    assert written.exists()

    table = pq.ParquetFile(written).read()
    # Column set and order match the §3.2 schema.
    assert tuple(table.column_names) == LABELS_COLUMNS
    # Every type matches the pinned schema (compare field-by-field so the
    # failure message names the offending column).
    for field in LABELS_SCHEMA:
        assert table.schema.field(field.name).type == field.type, (
            f"type drift on {field.name}: "
            f"got {table.schema.field(field.name).type}, "
            f"want {field.type}"
        )
    # Round-trip preserves values (compare as pandas so NaN-handling works).
    rt = table.to_pandas()
    pd.testing.assert_frame_equal(
        rt.reset_index(drop=True),
        rows.loc[:, list(LABELS_COLUMNS)].reset_index(drop=True),
        check_dtype=False,  # int8/int64 width shifts are fine at the read seam
    )


# --- (ii) Atomic-rename -------------------------------------------------------


def test_labels_writer_no_tmp_leftover_on_success(tmp_path: Path):
    write_labels_partition(
        label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
        ticker="AAPL",
        asof_date=dt.date(2024, 1, 15),
        rows=_five_event_rows(),
        root=tmp_path,
    )
    assert not list(tmp_path.rglob("*.tmp"))


def test_labels_writer_tmp_cleaned_on_write_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    real_replace = labels_writer.os.replace

    def boom(src, dst):
        # Touch the .tmp first so the cleanup branch has something to remove.
        Path(src).touch(exist_ok=True)
        raise OSError("simulated rename failure")

    monkeypatch.setattr(labels_writer.os, "replace", boom)

    with pytest.raises(OSError, match="simulated rename failure"):
        write_labels_partition(
            label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
            ticker="AAPL",
            asof_date=dt.date(2024, 1, 15),
            rows=_five_event_rows(),
            root=tmp_path,
        )

    assert not list(tmp_path.rglob("*.tmp")), "labels writer must clean its .tmp on failure"
    # Restore (autouse cleanup by monkeypatch fixture would also do it).
    monkeypatch.setattr(labels_writer.os, "replace", real_replace)


# --- (iii) Partition path -----------------------------------------------------


def test_labels_writer_partition_path_uppercases_ticker_and_formats_date(
    tmp_path: Path,
):
    written = write_labels_partition(
        label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
        ticker="aapl",  # deliberately lowercase
        asof_date=dt.date(2024, 1, 15),
        rows=_five_event_rows(),
        root=tmp_path,
    )
    rel = written.relative_to(tmp_path)
    assert rel == Path(
        "_labels/tb_h30m_tp1.5sigma_sl1.0sigma"
        "/ticker=AAPL/asof_date=2024-01-15/part-000000.parquet"
    ), f"unexpected partition path: {rel}"


# --- Guard tests (bonus, cheap) ----------------------------------------------


def test_labels_writer_rejects_empty_rows(tmp_path: Path):
    with pytest.raises(ValueError, match="empty"):
        write_labels_partition(
            label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
            ticker="AAPL",
            asof_date=dt.date(2024, 1, 15),
            rows=_five_event_rows().iloc[0:0],
            root=tmp_path,
        )


def test_labels_writer_rejects_naive_as_of(tmp_path: Path):
    rows = _five_event_rows()
    rows["as_of"] = rows["as_of"].dt.tz_localize(None)
    with pytest.raises(ValueError, match="tz-aware UTC"):
        write_labels_partition(
            label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
            ticker="AAPL",
            asof_date=dt.date(2024, 1, 15),
            rows=rows,
            root=tmp_path,
        )


def test_labels_writer_rejects_missing_columns(tmp_path: Path):
    rows = _five_event_rows().drop(columns=["sigma_t"])
    with pytest.raises(ValueError, match="missing required columns"):
        write_labels_partition(
            label_name="tb_h30m_tp1.5sigma_sl1.0sigma",
            ticker="AAPL",
            asof_date=dt.date(2024, 1, 15),
            rows=rows,
            root=tmp_path,
        )
