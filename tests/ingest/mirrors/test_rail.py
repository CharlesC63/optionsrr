"""R9' publication-time rail — reader-level enforcement tests (LOCK-048 am-002 A2).

The load-bearing property, proven here: a row published AFTER t can never
appear in a feature frame built as-of t, no matter how it enters (pit_filter,
pit_join, MirrorReader.load, security-master snapshot selection). All hermetic:
synthetic frames + tmp_path local mirrors; no network, no bucket.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
import pytest

from optionsr.ingest.mirrors.lake import MirrorPartition
from optionsr.ingest.mirrors.rail import (
    MirrorReader,
    PublicationTimeRailError,
    as_of_to_utc,
    pit_filter,
    pit_join,
    require_rail,
    select_pit_snapshot,
)

UTC = "UTC"


def _cboe_frame(rows: list[tuple[str, str, float]]) -> pd.DataFrame:
    """(event_date, published_at iso-UTC, close) -> a valid cboe_index frame."""
    frame = pd.DataFrame(
        {
            "event_date": [r[0] for r in rows],
            "published_at": pd.to_datetime([r[1] for r in rows], utc=True, format="ISO8601").astype(
                "datetime64[us, UTC]"
            ),
            "index_symbol": "VIX",
            "open": float("nan"),
            "high": float("nan"),
            "low": float("nan"),
            "close": [r[2] for r in rows],
        }
    )
    return frame


# --------------------------------------------------------------------------
# as_of normalisation pin
# --------------------------------------------------------------------------


def test_plain_date_pins_to_2359_59_us_eastern() -> None:
    got = as_of_to_utc(dt.date(2024, 1, 15))
    # 2024-01-15 is EST (UTC-5): 23:59:59 ET == 04:59:59 UTC next day.
    assert got == pd.Timestamp("2024-01-16 04:59:59", tz=UTC)


def test_naive_timestamp_is_refused() -> None:
    with pytest.raises(PublicationTimeRailError, match="naive"):
        as_of_to_utc(pd.Timestamp("2024-01-15 16:00:00"))
    with pytest.raises(PublicationTimeRailError, match="naive"):
        as_of_to_utc(dt.datetime(2024, 1, 15, 16, 0, 0))


def test_tz_aware_timestamp_used_exactly() -> None:
    ts = pd.Timestamp("2024-01-15 16:00:00", tz="America/New_York")
    assert as_of_to_utc(ts) == pd.Timestamp("2024-01-15 21:00:00", tz=UTC)


# --------------------------------------------------------------------------
# The core leak-block: published_at > t rows can never survive
# --------------------------------------------------------------------------


def test_row_published_after_t_cannot_leak_into_feature_frame() -> None:
    # Two rows for the SAME event_date: the real EOD print (published same
    # evening) and a restated value published the NEXT day. As-of t = the
    # event day, only the first is visible.
    mirror = _cboe_frame(
        [
            ("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5),  # 23:00 ET on the 15th
            ("2024-01-15", "2024-01-16 15:00:00+00:00", 99.9),  # next-day restatement
        ]
    )
    visible = pit_filter(mirror, dt.date(2024, 1, 15), source="cboe_index")
    assert visible["close"].tolist() == [13.5]

    features = pd.DataFrame({"event_date": ["2024-01-15"]})
    joined = pit_join(
        features,
        mirror,
        on="event_date",
        as_of=dt.date(2024, 1, 15),
        source="cboe_index",
    )
    assert len(joined) == 1
    assert joined["close"].tolist() == [13.5]  # 99.9 blocked by the rail
    # And at t+1 the restatement becomes visible.
    joined_next = pit_join(
        features,
        mirror,
        on="event_date",
        as_of=dt.date(2024, 1, 16),
        source="cboe_index",
    )
    assert sorted(joined_next["close"].tolist()) == [13.5, 99.9]


def test_edge_exactly_at_t_is_admitted_and_one_microsecond_after_is_not() -> None:
    cutoff = as_of_to_utc(dt.date(2024, 1, 15))
    mirror = _cboe_frame(
        [
            ("2024-01-15", str(cutoff), 1.0),
            ("2024-01-15", str(cutoff + pd.Timedelta(microseconds=1)), 2.0),
        ]
    )
    visible = pit_filter(mirror, dt.date(2024, 1, 15), source="cboe_index")
    assert visible["close"].tolist() == [1.0]


def test_missing_rail_columns_hard_error() -> None:
    frame = pd.DataFrame({"event_date": ["2024-01-15"], "close": [13.5]})
    with pytest.raises(PublicationTimeRailError, match="published_at"):
        pit_filter(frame, dt.date(2024, 1, 15))
    with pytest.raises(PublicationTimeRailError):
        require_rail(pd.DataFrame({"published_at": []}), "x")


def test_null_published_at_hard_error_never_kept() -> None:
    frame = _cboe_frame([("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5)])
    frame.loc[0, "published_at"] = pd.NaT
    with pytest.raises(PublicationTimeRailError, match="null published_at"):
        pit_filter(frame, dt.date(2024, 12, 31), source="cboe_index")


def test_naive_published_at_column_refused() -> None:
    frame = _cboe_frame([("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5)])
    frame["published_at"] = frame["published_at"].dt.tz_localize(None)
    with pytest.raises(PublicationTimeRailError, match="tz-aware"):
        pit_filter(frame, dt.date(2024, 12, 31), source="cboe_index")


def test_pit_join_refuses_widening_joins() -> None:
    mirror = _cboe_frame([("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5)])
    with pytest.raises(PublicationTimeRailError, match="left"):
        pit_join(
            pd.DataFrame({"event_date": ["2024-01-15"]}),
            mirror,
            on="event_date",
            as_of=dt.date(2024, 1, 15),
            how="outer",
        )


# --------------------------------------------------------------------------
# PIT snapshot selection
# --------------------------------------------------------------------------


def test_select_pit_snapshot_latest_on_or_before_t() -> None:
    dates = ["2026-01-05", "2026-03-02", "2026-07-01"]
    assert select_pit_snapshot(dates, dt.date(2026, 2, 15)) == "2026-01-05"
    assert select_pit_snapshot(dates, dt.date(2026, 3, 2)) == "2026-03-02"
    assert select_pit_snapshot(dates, dt.date(2026, 12, 31)) == "2026-07-01"
    assert select_pit_snapshot(dates, dt.date(2025, 12, 31)) is None


# --------------------------------------------------------------------------
# MirrorReader end-to-end on a tmp local mirror
# --------------------------------------------------------------------------


def _write_partition(root: Path, source: str, label: str, frame: pd.DataFrame) -> None:
    path = MirrorPartition(source=source, label=label).local_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)


def test_reader_load_applies_rail_across_partitions(tmp_path: Path) -> None:
    jan = _cboe_frame([("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5)])
    feb = _cboe_frame([("2024-02-15", "2024-02-16 04:00:00+00:00", 14.5)])
    _write_partition(tmp_path, "cboe_index", "2024-01", jan)
    _write_partition(tmp_path, "cboe_index", "2024-02", feb)

    reader = MirrorReader(root=tmp_path)
    at_jan = reader.load("cboe_index", dt.date(2024, 1, 31))
    assert at_jan["close"].tolist() == [13.5]  # February row invisible
    at_feb = reader.load("cboe_index", dt.date(2024, 2, 28))
    assert sorted(at_feb["close"].tolist()) == [13.5, 14.5]


def test_reader_requires_as_of_there_is_no_unfiltered_load(tmp_path: Path) -> None:
    jan = _cboe_frame([("2024-01-15", "2024-01-16 04:00:00+00:00", 13.5)])
    _write_partition(tmp_path, "cboe_index", "2024-01", jan)
    reader = MirrorReader(root=tmp_path)
    with pytest.raises(TypeError):
        reader.load("cboe_index")  # type: ignore[call-arg]


def _master_snapshot(snapshot_date: str, shares: float, published: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "event_date": [snapshot_date],
            "published_at": pd.to_datetime([published], utc=True).astype("datetime64[us, UTC]"),
            "snapshot_date": [snapshot_date],
            "cik": [320193],
            "ticker": ["AAPL"],
            "company_name": ["Apple Inc."],
            "sic": ["3571"],
            "sic_description": ["Electronic Computers"],
            "shares_outstanding": [shares],
            "shares_asof": ["2025-12-31"],
            "shares_filed": ["2026-01-30"],
        }
    )


def test_security_master_pit_snapshot_selection(tmp_path: Path) -> None:
    _write_partition(
        tmp_path,
        "sec_master",
        "2026-02-01",
        _master_snapshot("2026-02-01", 15.0e9, "2026-02-01 20:00:00+00:00"),
    )
    _write_partition(
        tmp_path,
        "sec_master",
        "2026-05-01",
        _master_snapshot("2026-05-01", 14.8e9, "2026-05-01 20:00:00+00:00"),
    )
    reader = MirrorReader(root=tmp_path)
    mid = reader.load_security_master(dt.date(2026, 3, 15))
    assert mid["shares_outstanding"].tolist() == [15.0e9]  # the May snapshot is invisible
    late = reader.load_security_master(dt.date(2026, 6, 1))
    assert late["shares_outstanding"].tolist() == [14.8e9]
    with pytest.raises(PublicationTimeRailError, match="future snapshot"):
        reader.load_security_master(dt.date(2026, 1, 1))


def test_security_master_row_rail_still_applies_on_top(tmp_path: Path) -> None:
    # Snapshot LABELED 2026-02-01 but published 2026-02-03 (late upload):
    # as-of 2026-02-01 the snapshot date matches, yet the rows are not
    # knowable — the row-level rail must drop them.
    _write_partition(
        tmp_path,
        "sec_master",
        "2026-02-01",
        _master_snapshot("2026-02-01", 15.0e9, "2026-02-03 20:00:00+00:00"),
    )
    reader = MirrorReader(root=tmp_path)
    got = reader.load_security_master(dt.date(2026, 2, 1))
    assert len(got) == 0
