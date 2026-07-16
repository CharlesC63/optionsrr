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
import pytest

from optionsr.data.massive_bars_lake import load_raw_bars
from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.ingest import (
    ingest_bars,
    ingest_corporate_actions,
    write_manifest,
)
from optionsr.ingest.massive_bars.paths import (
    BarPartition,
    corpactions_relkey,
    manifest_relkey,
)

DAY_PREFIX = "massive/us_stocks_sip/day_aggs_v1"  # P1.1: the own-bucket mirror prefix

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


def test_download_day_frame_drops_marker_rows_before_upper() -> None:
    # D-1 ingest contract (P15_RUN2_TRIAGE.md, 2026-07-15): lowercase-marker
    # instruments (CpK pref, PLMr rights, aaciu unit) are dropped from the
    # day frame BEFORE the uppercase fold — otherwise .upper() lands them on
    # real common tickers' by-ticker keys (CpK -> CPK = Chesapeake Utilities).
    from optionsr.ingest.massive_bars import source as src

    body = _csv_gz(
        [
            _row("CPK", 117.0),  # the common — kept
            _row("CpK", 25.0),  # Citigroup pref K — dropped
            _row("PLMr", 1.0),  # rights — dropped
            _row("aaciu", 10.0),  # unit notation — dropped
            _row("BRK.B", 400.0),  # dot class share — kept
        ]
    )
    key = _day_key("2023-06-06")
    frame = src.download_day_frame(_FakeSource({key: body}), "bucket", key)
    assert sorted(frame["ticker"]) == ["BRK.B", "CPK"]
    # The kept common's bar is intact — not the preferred's $25 bar.
    assert float(frame.loc[frame["ticker"] == "CPK", "close"].iloc[0]) == 117.0
    assert str(frame["volume"].dtype) == "float64"


def test_ingest_excludes_marker_instruments_from_partitions(tmp_path: Path) -> None:
    # End-to-end D-1: a day where BOTH CPK (common, $117) and CpK (pref, $25)
    # trade must produce a CPK/2023 partition with ONLY the common's bar —
    # pre-fix, keep='last' interleaved the two instruments in one series.
    cfg = load_config()
    lake = f"file://{tmp_path}"
    days = {
        _day_key("2023-06-06"): _csv_gz([_row("CPK", 117.0), _row("CpK", 25.0)]),
        _day_key("2023-06-07"): _csv_gz([_row("CpK", 25.5)]),  # marker-only session
    }
    report = ingest_bars(
        cfg=cfg,
        start=date(2023, 6, 1),
        end=date(2023, 6, 30),
        lake_uri=lake,
        source_client=_FakeSource(days),
        dest_client=None,
        force=True,
    )
    assert report.rows_written == 1  # the common bar only
    panel = load_raw_bars(
        ["CPK"], start=date(2023, 6, 1), end=date(2023, 6, 30), lake_uri=lake, cache_dir=None
    )
    assert len(panel) == 1
    assert float(panel["close"].iloc[0]) == 117.0  # never the preferred's $25
    got_dates = {d.date() for d in panel.index.get_level_values("trade_date")}
    assert got_dates == {date(2023, 6, 6)}  # the marker-only session wrote nothing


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


# --- Path A (K42) + new partition shape via moto -----------------------------


def _fake_div_fetch(_api_key, kind, **_kw):
    # One row per kind so both corpactions Parquet objects are materialised.
    if kind == "splits":
        return [
            {
                "id": "s1",
                "ticker": "NVDA",
                "execution_date": "2024-06-10",
                "split_from": 1,
                "split_to": 10,
            }
        ]
    return [
        {
            "id": "d1",
            "ticker": "NVDA",
            "ex_dividend_date": "2024-06-11",
            "cash_amount": 0.10,
            "currency": "USD",
            "dividend_type": "CD",
            "frequency": 4,
            "pay_date": "2024-06-13",
            "record_date": "2024-06-12",
        }
    ]


@pytest.fixture
def aws(monkeypatch):
    boto3 = pytest.importorskip("boto3")
    moto = pytest.importorskip("moto")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("AWS_SECURITY_TOKEN", "testing")
    monkeypatch.setenv("AWS_SESSION_TOKEN", "testing")
    with moto.mock_aws():
        s3 = boto3.client("s3", region_name="us-east-1")
        s3.create_bucket(Bucket=load_config().bucket)
        yield s3


def test_bars_putobject_sets_intelligent_tiering_storage_class(aws) -> None:
    # Hard rule #7 / §3.7: every destination bars PutObject sets Path A storage
    # class at write time; read it back via head_object.
    s3 = aws
    cfg = load_config()
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))
    ingest_bars(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=cfg.lake_uri,
        source_client=source,
        dest_client=s3,
        universe=None,
        force=True,
        storage_class=cfg.storage_class,
    )
    key = BarPartition("NVDA", 2024).s3_key("")
    assert key == "massive-stocks/by-ticker/NVDA/2024.parquet"  # new flat shape
    head = s3.head_object(Bucket=cfg.bucket, Key=key)
    assert head["StorageClass"] == "INTELLIGENT_TIERING"


def test_corpactions_putobject_sets_intelligent_tiering_storage_class(aws) -> None:
    s3 = aws
    cfg = load_config()
    ingest_corporate_actions(
        cfg=cfg,
        api_key="x",
        lake_uri=cfg.lake_uri,
        dest_client=s3,
        rest_fetch=_fake_div_fetch,
        storage_class=cfg.storage_class,
    )
    for kind in ("splits", "dividends"):
        head = s3.head_object(Bucket=cfg.bucket, Key=corpactions_relkey(kind, ""))
        assert head["StorageClass"] == "INTELLIGENT_TIERING", kind


def test_legacy_key_shape_never_written_to_s3(aws) -> None:
    # Hard rule #7: no year=YYYY Hive segment and no {TICKER}_bars_ prefix on any
    # object the writer produces.
    s3 = aws
    cfg = load_config()
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))
    ingest_bars(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=cfg.lake_uri,
        source_client=source,
        dest_client=s3,
        force=True,
        storage_class=cfg.storage_class,
    )
    keys = [o["Key"] for o in s3.list_objects_v2(Bucket=cfg.bucket).get("Contents", []) or []]
    assert keys, "expected at least one written object"
    for k in keys:
        assert "year=" not in k
        assert "_bars_" not in k
        assert not k.startswith("bars/")


def test_incremental_rerun_is_a_noop(aws) -> None:
    # Hard rule #8: re-running on an up-to-date lake writes nothing (HeadObject /
    # content compare before write). RUN2 reports zero partitions_written.
    s3 = aws
    cfg = load_config()
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))
    kw = dict(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=cfg.lake_uri,
        source_client=source,
        dest_client=s3,
        force=True,
        storage_class=cfg.storage_class,
    )
    r1 = ingest_bars(**kw)
    assert r1.partitions_written == 2 and r1.partitions_unchanged == 0
    etag_before = s3.head_object(Bucket=cfg.bucket, Key=BarPartition("NVDA", 2024).s3_key(""))[
        "ETag"
    ]

    r2 = ingest_bars(**kw)
    assert r2.partitions_written == 0  # nothing re-written
    assert r2.partitions_unchanged == 2
    etag_after = s3.head_object(Bucket=cfg.bucket, Key=BarPartition("NVDA", 2024).s3_key(""))[
        "ETag"
    ]
    assert etag_before == etag_after  # object untouched


def test_manifest_two_space_sorted_format_and_standard_tier(aws) -> None:
    # Hard rule #10 / §3.7: manifest is <64-hex>␣␣<key>, sorted; the manifest
    # object itself stays in the default (Standard) tier, not Path A.
    s3 = aws
    cfg = load_config()
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))
    ingest_bars(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=cfg.lake_uri,
        source_client=source,
        dest_client=s3,
        force=True,
        storage_class=cfg.storage_class,
    )
    n = write_manifest(cfg=cfg, lake_uri=cfg.lake_uri, dest_client=s3)
    assert n == 2  # NVDA + AAPL, one 2024 partition each

    body = s3.get_object(Bucket=cfg.bucket, Key=manifest_relkey(""))["Body"].read().decode()
    lines = body.splitlines()
    assert len(lines) == 2
    for line in lines:
        digest, _, key = line.partition("  ")
        assert len(digest) == 64 and all(c in "0123456789abcdef" for c in digest)
        assert "  " in line and "   " not in line  # exactly two spaces
        assert key.startswith("massive-stocks/by-ticker/")
    assert lines == sorted(lines, key=lambda ln: ln.split("  ", 1)[1])  # lexicographic

    head = s3.head_object(Bucket=cfg.bucket, Key=manifest_relkey(""))
    assert head.get("StorageClass") in (None, "STANDARD")


def test_manifest_only_rebuild_matches_ingest_manifest(aws) -> None:
    # The --manifest-only path (write_manifest over existing objects) reproduces
    # the same manifest bytes the post-ingest refresh produced.
    s3 = aws
    cfg = load_config()
    source = _FakeSource(_day_rows("2024-06-06", "2024-06-07"))
    ingest_bars(
        cfg=cfg,
        start=date(2024, 6, 1),
        end=date(2024, 6, 30),
        lake_uri=cfg.lake_uri,
        source_client=source,
        dest_client=s3,
        force=True,
        storage_class=cfg.storage_class,
    )
    write_manifest(cfg=cfg, lake_uri=cfg.lake_uri, dest_client=s3)
    first = s3.get_object(Bucket=cfg.bucket, Key=manifest_relkey(""))["Body"].read()
    write_manifest(cfg=cfg, lake_uri=cfg.lake_uri, dest_client=s3)  # rebuild
    second = s3.get_object(Bucket=cfg.bucket, Key=manifest_relkey(""))["Body"].read()
    assert first == second
