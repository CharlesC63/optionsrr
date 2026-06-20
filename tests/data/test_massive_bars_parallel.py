"""Parallel ingest writes — correctness equals the serial path (PR-BARS-LAKE-WRITE-PERF).

The parallelism must be invisible to correctness: merge-on-write stays the
default, byte-for-byte output matches the serial path, a worker error fails the
run loudly (never swallowed into an absent partition), and a year whose write
fails leaves NO done-marker. All hermetic.
"""

from __future__ import annotations

import gzip
import io
import threading
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from optionsr.data.massive_bars_lake import load_raw_bars
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import ingest_bars

DAY_PREFIX = "us_stocks_sip/day_aggs_v1"


# --- fake Massive source (gzipped day CSVs) ----------------------------------


def _csv_gz(rows: list[dict[str, object]]) -> bytes:
    df = pd.DataFrame(rows)[
        ["ticker", "volume", "open", "close", "high", "low", "window_start", "transactions"]
    ]
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb") as gz:
        gz.write(df.to_csv(index=False).encode())
    return buf.getvalue()


def _row(ticker: str, c: float) -> dict[str, object]:
    return {
        "ticker": ticker,
        "volume": 1000.5,
        "open": c,
        "close": c,
        "high": c + 1,
        "low": c - 1,
        "window_start": 1_700_000_000_000_000_000,
        "transactions": 7,
    }


def _day_key(d: str) -> str:
    y, m, _ = d.split("-")
    return f"{DAY_PREFIX}/{y}/{m}/{d}.csv.gz"


class _FakePaginator:
    def __init__(self, keys: list[str]) -> None:
        self._keys = keys

    def paginate(self, *, Bucket: str, Prefix: str):  # noqa: N803
        yield {"Contents": [{"Key": k} for k in self._keys if k.startswith(Prefix)]}


class _FakeSource:
    def __init__(self, days: dict[str, bytes]) -> None:
        self._days = days

    def get_paginator(self, _name: str) -> _FakePaginator:
        return _FakePaginator(sorted(self._days))

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        return {"Body": io.BytesIO(self._days[Key])}


def _multi_ticker_days(tickers: list[str], dates: list[str]) -> dict[str, bytes]:
    """One day-file per date, each carrying every ticker (deterministic prices)."""
    days: dict[str, bytes] = {}
    for d in dates:
        rows = [_row(t, 100.0 + i + len(d)) for i, t in enumerate(tickers)]
        days[_day_key(d)] = _csv_gz(rows)
    return days


def _partition_bytes(root: Path) -> dict[str, bytes]:
    base = root / "bars"
    if not base.exists():
        return {}
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(base.rglob("*.parquet"))}


# --- determinism: workers=1 vs workers=N produce byte-identical lakes ---------


def test_parallel_is_byte_identical_to_serial(tmp_path: Path) -> None:
    cfg = load_config()
    tickers = [f"TK{i:02d}" for i in range(12)]
    dates = ["2023-03-01", "2023-06-01", "2023-09-01", "2024-02-01", "2024-05-01"]
    days = _multi_ticker_days(tickers, dates)

    serial_root, parallel_root = tmp_path / "serial", tmp_path / "parallel"
    for root, workers in ((serial_root, 1), (parallel_root, 8)):
        ingest_bars(
            cfg=cfg,
            start=date(2023, 1, 1),
            end=date(2024, 12, 31),
            lake_uri=f"file://{root}",
            source_client=_FakeSource(days),
            dest_client=None,
            force=True,
            max_workers=workers,
        )

    serial_b, parallel_b = _partition_bytes(serial_root), _partition_bytes(parallel_root)
    assert serial_b  # non-empty
    assert set(serial_b) == set(parallel_b)  # same partitions
    for key in serial_b:
        assert serial_b[key] == parallel_b[key], f"byte mismatch at {key}"


# --- parallel merge-on-write stays idempotent --------------------------------


def test_parallel_run_is_idempotent(tmp_path: Path) -> None:
    cfg = load_config()
    tickers = ["AAA", "BBB", "CCC"]
    days = _multi_ticker_days(tickers, ["2024-02-01", "2024-03-01"])
    lake = f"file://{tmp_path}"

    def run() -> int:
        return ingest_bars(
            cfg=cfg,
            start=date(2024, 1, 1),
            end=date(2024, 12, 31),
            lake_uri=lake,
            source_client=_FakeSource(days),
            dest_client=None,
            force=True,
            max_workers=6,
        ).rows_written

    run()
    run()  # second parallel pass merges — no duplicate dates, no growth
    panel = load_raw_bars(
        tickers, start=date(2024, 1, 1), end=date(2024, 12, 31), lake_uri=lake, cache_dir=None
    )
    assert len(panel) == len(tickers) * 2  # 3 tickers x 2 dates, deduped
    per = panel.xs("AAA", level="ticker")
    assert per.index.is_unique


# --- fake S3 for error / done-marker concurrency tests -----------------------


class _FakeS3Error(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.response = {"Error": {"Code": code}}


class _FakeS3:
    """Thread-safe in-memory S3 stand-in; optionally fails puts for one ticker."""

    def __init__(self, fail_on_ticker: str | None = None) -> None:
        self.store: dict[str, bytes] = {}
        self._fail = fail_on_ticker
        self._lock = threading.Lock()

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        with self._lock:
            if Key in self.store:
                return {"Body": io.BytesIO(self.store[Key])}
        raise _FakeS3Error("NoSuchKey")

    def head_object(self, *, Bucket: str, Key: str):  # noqa: N803
        with self._lock:
            if Key in self.store:
                return {}
        raise _FakeS3Error("404")

    def put_object(self, *, Bucket: str, Key: str, Body: bytes):  # noqa: N803
        if self._fail and f"/{self._fail}/" in Key:
            raise _FakeS3Error("InternalError")  # non-404 -> must propagate
        with self._lock:
            self.store[Key] = Body


def _days_two_years() -> dict[str, bytes]:
    return _multi_ticker_days(["GOOD", "BAD"], ["2017-06-01", "2017-09-01", "2018-02-01"])


def test_non_404_error_propagates_under_concurrency(tmp_path: Path) -> None:
    cfg = load_config()
    fake = _FakeS3(fail_on_ticker="BAD")
    with pytest.raises(_FakeS3Error):
        ingest_bars(
            cfg=cfg,
            start=date(2017, 1, 1),
            end=date(2018, 12, 31),
            lake_uri="s3://fake-bucket",
            source_client=_FakeSource(_days_two_years()),
            dest_client=fake,
            dest_client_factory=lambda: fake,
            force=True,
            max_workers=4,
        )


def test_failed_year_leaves_no_done_marker(tmp_path: Path) -> None:
    cfg = load_config()
    fake = _FakeS3(fail_on_ticker="BAD")
    # 2017 is a whole, non-end year -> a done-marker WOULD be written on success.
    with pytest.raises(_FakeS3Error):
        ingest_bars(
            cfg=cfg,
            start=date(2017, 1, 1),
            end=date(2018, 12, 31),
            lake_uri="s3://fake-bucket",
            source_client=_FakeSource(_days_two_years()),
            dest_client=fake,
            dest_client_factory=lambda: fake,
            force=True,
            max_workers=4,
        )
    assert not any(
        "year=2017.done" in k for k in fake.store
    ), "partial year was wrongly marked done"


def test_fresh_skips_merge_read(tmp_path: Path) -> None:
    # merge_existing=False must NOT read existing partitions (the --fresh path).
    cfg = load_config()

    class _NoReadS3(_FakeS3):
        def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
            raise AssertionError("merge_existing=False must not GET existing partitions")

    fake = _NoReadS3()
    rep = ingest_bars(
        cfg=cfg,
        start=date(2024, 1, 1),
        end=date(2024, 12, 31),
        lake_uri="s3://fake-bucket",
        source_client=_FakeSource(_multi_ticker_days(["X"], ["2024-02-01"])),
        dest_client=fake,
        dest_client_factory=lambda: fake,
        force=True,
        max_workers=3,
        merge_existing=False,
    )
    assert rep.partitions_written == 1
    assert any("/X/year=2024/" in k for k in fake.store)
