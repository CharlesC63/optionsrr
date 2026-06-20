"""Path/partition helpers for the Massive bars lake."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from optionsr.ingest.massive_bars.paths import (
    LAKE_FLOOR,
    BarPartition,
    corpactions_relkey,
    iter_years,
    parse_lake_uri,
    safe_ticker,
)


def test_bar_partition_key_layout() -> None:
    part = BarPartition("NVDA", 2024)
    assert part.relative_dir() == "bars/NVDA/year=2024"
    assert part.parquet_filename() == "NVDA_bars_2024.parquet"
    assert part.s3_key("") == "bars/NVDA/year=2024/NVDA_bars_2024.parquet"
    assert part.s3_key("root") == "root/bars/NVDA/year=2024/NVDA_bars_2024.parquet"
    assert part.local_path(Path("/lake")) == Path(
        "/lake/bars/NVDA/year=2024/NVDA_bars_2024.parquet"
    )


def test_safe_ticker_preserves_dot_guards_slash() -> None:
    assert safe_ticker("brk.b") == "BRK.B"  # dot preserved, upper-cased
    assert safe_ticker("a/b") == "A-B"  # path separator neutralised


def test_corpactions_relkey() -> None:
    assert corpactions_relkey("splits") == "corpactions/splits.parquet"
    assert corpactions_relkey("dividends", "root") == "root/corpactions/dividends.parquet"


def test_iter_years_inclusive() -> None:
    assert iter_years(date(2016, 6, 20), date(2018, 3, 1)) == [2016, 2017, 2018]
    assert iter_years(date(2020, 1, 1), date(2019, 1, 1)) == []


def test_parse_lake_uri() -> None:
    assert parse_lake_uri("s3://my-bucket/pref") == (True, "my-bucket", "pref", None)
    is_s3, bucket, prefix, local = parse_lake_uri("file:///tmp/lake")
    assert (is_s3, bucket, prefix) == (False, "", "")
    assert local == Path("/tmp/lake")


def test_floor_is_recon_date() -> None:
    assert LAKE_FLOOR == date(2016, 6, 20)
