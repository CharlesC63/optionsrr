"""Unit tests for :func:`optionsr.io.per_ticker_writer.write_per_ticker`.

Coverage (handoff PR-E test plan):
  * Path-layout correctness.
  * Idempotent overwrite (same key, different value -> file contains the
    new value, no duplicates).
  * Atomic write (no ``.tmp`` left behind on success; ``.tmp`` cleaned
    on simulated mid-write failure).
  * Reading back round-trips the value.
  * Multiple as_of on the same date -> distinct ``part-{HHMMSS}.parquet``.
  * Cross-ticker isolation.
  * tz-aware contract (naive datetime raises).
  * UTC-based partition date (writer in PST does not split a single UTC
    instant across two partitions).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo

import pyarrow.parquet as pq
import pytest

from optionsr.io import per_ticker_writer as writer_module
from optionsr.io import write_per_ticker


def _read_value(path: Path) -> float:
    # ParquetFile reads a single file without hive-partition dataset
    # discovery (which would mis-merge the in-file ``ticker`` string
    # column against the partition's dictionary-encoded ``ticker``).
    table = pq.ParquetFile(path).read()
    return float(table.column("value")[0].as_py())


def _read_columns(path: Path) -> dict[str, object]:
    table = pq.ParquetFile(path).read()
    return {name: table.column(name)[0].as_py() for name in table.column_names}


# ---------------------------------------------------------------------------
# Path layout
# ---------------------------------------------------------------------------


def test_writes_at_expected_layout(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=0.5833,
        root=tmp_path,
    )
    expected = (
        tmp_path / "S_FLOW" / "f8" / "ticker=SPY" / "asof_date=2026-05-18" / "part-143000.parquet"
    )
    assert path == expected
    assert path.is_file()


def test_uppercases_ticker_in_partition(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="spy",
        as_of=as_of,
        value=0.0,
        root=tmp_path,
    )
    assert "ticker=SPY" in str(path)


def test_root_is_created_if_missing(tmp_path: Path) -> None:
    nested = tmp_path / "does" / "not" / "exist"
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=1.0,
        root=nested,
    )
    assert path.is_file()


# ---------------------------------------------------------------------------
# Round-trip
# ---------------------------------------------------------------------------


def test_reading_back_round_trips_value(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f9",
        ticker="SPY",
        as_of=as_of,
        value=6.2031e-6,
        root=tmp_path,
    )
    assert _read_value(path) == pytest.approx(6.2031e-6, rel=1e-12)


def test_reading_back_round_trips_columns(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 15, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=0.5,
        root=tmp_path,
    )
    cols = _read_columns(path)
    assert cols["sleeve"] == "S_FLOW"
    assert cols["feature"] == "f8"
    assert cols["ticker"] == "SPY"
    assert cols["value"] == pytest.approx(0.5)
    # as_of comes back as a tz-aware UTC datetime.
    asof_back = cols["as_of"]
    assert isinstance(asof_back, dt.datetime)
    assert asof_back.tzinfo is not None
    assert asof_back == as_of


# ---------------------------------------------------------------------------
# tz-aware contract
# ---------------------------------------------------------------------------


def test_naive_datetime_raises(tmp_path: Path) -> None:
    naive = dt.datetime(2026, 5, 18, 14, 30, 0)
    with pytest.raises(ValueError, match="tz-aware"):
        write_per_ticker(
            sleeve="S_FLOW",
            feature="f8",
            ticker="SPY",
            as_of=naive,
            value=0.0,
            root=tmp_path,
        )


def test_local_tz_normalised_to_utc_partition(tmp_path: Path) -> None:
    """A caller in US/Eastern writes the same UTC instant to the same partition."""
    east = ZoneInfo("America/New_York")
    # 2026-05-18 10:30 America/New_York == 2026-05-18 14:30 UTC.
    local_view = dt.datetime(2026, 5, 18, 10, 30, 0, tzinfo=east)
    utc_view = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    p_local = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=local_view,
        value=42.0,
        root=tmp_path,
    )
    p_utc = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=utc_view,
        value=43.0,
        root=tmp_path,
    )
    # Same partition, same filename - second write overwrites the first.
    assert p_local == p_utc
    assert _read_value(p_local) == pytest.approx(43.0)


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------


def test_idempotent_overwrite_replaces_value(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    p1 = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=1.0,
        root=tmp_path,
    )
    p2 = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=2.0,
        root=tmp_path,
    )
    assert p1 == p2
    # Only one file in the partition directory.
    partition = p1.parent
    parquets = sorted(partition.glob("*.parquet"))
    assert parquets == [p1]
    assert _read_value(p1) == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# Distinct as_of on same date -> distinct part files
# ---------------------------------------------------------------------------


def test_different_asof_same_date_creates_two_parts(tmp_path: Path) -> None:
    a1 = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    a2 = dt.datetime(2026, 5, 18, 14, 30, 15, tzinfo=dt.UTC)
    p1 = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=a1,
        value=0.1,
        root=tmp_path,
    )
    p2 = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=a2,
        value=0.2,
        root=tmp_path,
    )
    assert p1 != p2
    assert p1.parent == p2.parent
    assert {p.name for p in p1.parent.glob("*.parquet")} == {
        "part-143000.parquet",
        "part-143015.parquet",
    }


# ---------------------------------------------------------------------------
# Cross-ticker isolation
# ---------------------------------------------------------------------------


def test_cross_ticker_isolation(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    p_spy = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=0.5,
        root=tmp_path,
    )
    p_qqq = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="QQQ",
        as_of=as_of,
        value=-0.3,
        root=tmp_path,
    )
    assert p_spy != p_qqq
    assert p_spy.is_file()
    assert p_qqq.is_file()
    assert _read_value(p_spy) == pytest.approx(0.5)
    assert _read_value(p_qqq) == pytest.approx(-0.3)
    # SPY directory has no QQQ file.
    spy_partition = p_spy.parent.parent  # ticker=SPY/
    qqq_partition = p_qqq.parent.parent
    assert spy_partition != qqq_partition


# ---------------------------------------------------------------------------
# Atomicity
# ---------------------------------------------------------------------------


def test_no_tmp_leftover_on_success(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    path = write_per_ticker(
        sleeve="S_FLOW",
        feature="f8",
        ticker="SPY",
        as_of=as_of,
        value=0.0,
        root=tmp_path,
    )
    tmp_siblings = list(path.parent.glob("*.tmp"))
    assert tmp_siblings == []


def test_tmp_cleaned_on_write_failure(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate a mid-write failure; the ``.tmp`` must not survive."""
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    real_write = writer_module.pq.write_table

    def boom(table, where, **kwargs):  # type: ignore[no-untyped-def]
        # Create a partial .tmp file then raise, mimicking a torn write.
        real_write(table, where, **kwargs)
        raise RuntimeError("disk full")

    monkeypatch.setattr(writer_module.pq, "write_table", boom)

    with pytest.raises(RuntimeError, match="disk full"):
        write_per_ticker(
            sleeve="S_FLOW",
            feature="f8",
            ticker="SPY",
            as_of=as_of,
            value=99.0,
            root=tmp_path,
        )

    partition_dir = tmp_path / "S_FLOW" / "f8" / "ticker=SPY" / "asof_date=2026-05-18"
    assert list(partition_dir.glob("*.tmp")) == []
    assert list(partition_dir.glob("*.parquet")) == []


# ---------------------------------------------------------------------------
# Argument validation
# ---------------------------------------------------------------------------


def test_empty_sleeve_raises(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    with pytest.raises(ValueError, match="sleeve"):
        write_per_ticker(
            sleeve="",
            feature="f8",
            ticker="SPY",
            as_of=as_of,
            value=0.0,
            root=tmp_path,
        )


def test_empty_feature_raises(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    with pytest.raises(ValueError, match="feature"):
        write_per_ticker(
            sleeve="S_FLOW",
            feature="",
            ticker="SPY",
            as_of=as_of,
            value=0.0,
            root=tmp_path,
        )


def test_empty_ticker_raises(tmp_path: Path) -> None:
    as_of = dt.datetime(2026, 5, 18, 14, 30, 0, tzinfo=dt.UTC)
    with pytest.raises(ValueError, match="ticker"):
        write_per_ticker(
            sleeve="S_FLOW",
            feature="f8",
            ticker="",
            as_of=as_of,
            value=0.0,
            root=tmp_path,
        )
