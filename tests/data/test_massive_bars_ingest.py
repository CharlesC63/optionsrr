"""Ingest round-trips a known day: row count, schema, float volume, date-from-key.

Hermetic — a fake Massive source client serves gzipped day CSVs; the lake is a
local ``file://`` root; the reader reads it back.
"""

from __future__ import annotations

import gzip
import io
from datetime import date
from pathlib import Path

import pandas as pd

from optionsr.data.massive_bars_lake import load_raw_bars
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import ingest_bars

DAY_PREFIX = "us_stocks_sip/day_aggs_v1"

# Massive flat-file header/column order (recon 2026-06-17). window_start here is a
# DELIBERATELY WRONG epoch (2000-01-01) to prove the bar date comes from the KEY.
_WRONG_WS = 946684800000000000  # 2000-01-01T00:00:00Z in ns


def _csv_gz(rows: list[dict[str, object]]) -> bytes:
    df = pd.DataFrame(rows)[
        ["ticker", "volume", "open", "close", "high", "low", "window_start", "transactions"]
    ]
    raw = df.to_csv(index=False).encode()
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(raw)
    return buf.getvalue()


class _FakePaginator:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def paginate(self, *, Bucket: str, Prefix: str):  # noqa: N803 (boto3 kwarg name)
        yield {"Contents": [{"Key": k} for k in self._keys if k.startswith(Prefix)]}


class _FakeSource:
    """Minimal stand-in for the Massive vendor S3 client."""

    def __init__(self, days: dict[str, bytes]) -> None:
        self._days = days

    def get_paginator(self, _name: str) -> _FakePaginator:
        return _FakePaginator(sorted(self._days))

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        return {"Body": io.BytesIO(self._days[Key])}


def _day_key(d: str) -> str:
    y, m, _ = d.split("-")
    return f"{DAY_PREFIX}/{y}/{m}/{d}.csv.gz"


def _day_rows(d1: str, d2: str) -> dict[str, bytes]:
    day1 = _csv_gz(
        [
            # NOTE the fractional volume — must survive as float, never truncated.
            {
                "ticker": "NVDA",
                "volume": 210000.5,
                "open": 1190.0,
                "close": 1200.0,
                "high": 1210.0,
                "low": 1185.0,
                "window_start": _WRONG_WS,
                "transactions": 4000,
            },
            {
                "ticker": "AAPL",
                "volume": 5000000.25,
                "open": 190.0,
                "close": 192.0,
                "high": 193.0,
                "low": 189.0,
                "window_start": _WRONG_WS,
                "transactions": 9000,
            },
        ]
    )
    day2 = _csv_gz(
        [
            {
                "ticker": "NVDA",
                "volume": 220000.75,
                "open": 1205.0,
                "close": 1209.0,
                "high": 1215.0,
                "low": 1200.0,
                "window_start": _WRONG_WS,
                "transactions": 4100,
            },
            {
                "ticker": "AAPL",
                "volume": 5100000.0,
                "open": 192.0,
                "close": 191.0,
                "high": 194.0,
                "low": 190.0,
                "window_start": _WRONG_WS,
                "transactions": 9100,
            },
        ]
    )
    return {_day_key(d1): day1, _day_key(d2): day2}


def test_ingest_roundtrip_rows_schema_floatvolume_datefromkey(tmp_path: Path) -> None:
    cfg = load_config()
    lake = f"file://{tmp_path}"
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))

    report = ingest_bars(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=lake,
        source_client=source,
        dest_client=None,
        universe=None,
        force=True,
    )
    assert report.day_files == 2
    assert report.partitions_written == 2  # NVDA, AAPL (year 2024)
    assert report.rows_written == 4

    panel = load_raw_bars(
        ["NVDA", "AAPL"],
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=lake,
        cache_dir=None,
    )
    assert len(panel) == 4
    assert set(panel.index.get_level_values("ticker")) == {"NVDA", "AAPL"}
    # Float volume preserved exactly (not truncated to int).
    assert str(panel["volume"].dtype) == "float64"
    nvda = panel.xs("NVDA", level="ticker").sort_index()
    assert nvda["volume"].iloc[0] == 210000.5
    # Date came from the KEY, not the (deliberately-wrong 2000-01-01) window_start.
    dates = sorted(panel.index.get_level_values("trade_date").unique())
    assert [d.date() for d in dates] == [date(2024, 6, 6), date(2024, 6, 7)]


def test_ingest_clamps_below_floor(tmp_path: Path) -> None:
    cfg = load_config()
    # Window entirely below the 2016-06-20 floor -> no source reads, empty report.
    report = ingest_bars(
        cfg=cfg,
        start=date(2010, 1, 1),
        end=date(2010, 1, 31),
        lake_uri=f"file://{tmp_path}",
        source_client=_FakeSource({}),
        dest_client=None,
        force=True,
    )
    assert report.day_files == 0
    assert report.partitions_written == 0


def _row(ticker: str, c: float) -> dict[str, object]:
    return {
        "ticker": ticker,
        "volume": 1000.0,
        "open": c,
        "close": c,
        "high": c,
        "low": c,
        "window_start": _WRONG_WS,
        "transactions": 1,
    }


def test_full_backfill_merges_smoke_truncated_year(tmp_path: Path) -> None:
    # REGRESSION (review critical #2): a budget-truncated smoke run must NOT
    # freeze a partial prior-year partition against a later full backfill.
    cfg = load_config()
    lake = f"file://{tmp_path}"
    days = {
        _day_key("2023-03-01"): _csv_gz([_row("NVDA", 100.0)]),
        _day_key("2023-09-03"): _csv_gz([_row("NVDA", 110.0)]),
        _day_key("2024-02-01"): _csv_gz([_row("NVDA", 120.0)]),  # 2024 = end year
    }
    source = _FakeSource(days)

    # RUN1 smoke: budget=1 -> only the first 2023 day lands; no done-marker.
    ingest_bars(
        cfg=cfg,
        start=date(2023, 1, 1),
        end=date(2024, 12, 31),
        lake_uri=lake,
        source_client=source,
        dest_client=None,
        force=False,
        max_day_files=1,
    )
    p1 = load_raw_bars(
        ["NVDA"], start=date(2023, 1, 1), end=date(2023, 12, 31), lake_uri=lake, cache_dir=None
    )
    assert len(p1) == 1  # truncated

    # RUN2 full: 2023 re-listed and MERGED to both days, not existence-skipped.
    ingest_bars(
        cfg=cfg,
        start=date(2023, 1, 1),
        end=date(2024, 12, 31),
        lake_uri=lake,
        source_client=source,
        dest_client=None,
        force=False,
    )
    p2 = load_raw_bars(
        ["NVDA"], start=date(2023, 1, 1), end=date(2023, 12, 31), lake_uri=lake, cache_dir=None
    )
    assert len(p2) == 2  # both 2023 days present after the full backfill


def test_year_boundary_topup_preserves_tail(tmp_path: Path) -> None:
    # REGRESSION (review critical #1): the prior year's late-December tail must
    # survive once the calendar rolls into the next year.
    cfg = load_config()
    lake = f"file://{tmp_path}"
    days = {
        _day_key("2024-12-10"): _csv_gz([_row("NVDA", 100.0)]),
        _day_key("2024-12-30"): _csv_gz([_row("NVDA", 101.0)]),
        _day_key("2025-01-06"): _csv_gz([_row("NVDA", 102.0)]),
    }
    source = _FakeSource(days)

    # RUN1: end 2024-12-15 -> only Dec-10 (2024 is the end-year, no done-marker).
    ingest_bars(
        cfg=cfg,
        start=date(2024, 12, 1),
        end=date(2024, 12, 15),
        lake_uri=lake,
        source_client=source,
        dest_client=None,
    )
    # RUN2: cross the boundary -> Dec-30 must be merged into the 2024 partition.
    ingest_bars(
        cfg=cfg,
        start=date(2024, 12, 1),
        end=date(2025, 1, 10),
        lake_uri=lake,
        source_client=source,
        dest_client=None,
    )

    p = load_raw_bars(
        ["NVDA"], start=date(2024, 1, 1), end=date(2024, 12, 31), lake_uri=lake, cache_dir=None
    )
    got = {d.date() for d in p.index.get_level_values("trade_date")}
    assert date(2024, 12, 30) in got  # the tail (dropped pre-fix) is preserved
    assert date(2024, 12, 10) in got
