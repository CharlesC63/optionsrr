"""Path/partition helpers for the Massive indices lake."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from optionsr.ingest.massive_indices.paths import (
    LAKE_FLOOR,
    IndexPartition,
    iter_days,
    iter_years,
    manifest_relkey,
    parse_lake_uri,
    safe_symbol,
)


def test_index_partition_key_layout_preserves_caret() -> None:
    part = IndexPartition("^VIX", 2024)
    assert part.relative_dir() == "massive-indices/by-symbol/^VIX"
    assert part.parquet_filename() == "2024.parquet"
    assert part.s3_key() == "massive-indices/by-symbol/^VIX/2024.parquet"
    assert part.s3_key("root") == "root/massive-indices/by-symbol/^VIX/2024.parquet"
    assert part.local_path(Path("/lake")) == Path(
        "/lake/massive-indices/by-symbol/^VIX/2024.parquet"
    )


def test_index_partition_never_emits_legacy_or_hive_shape() -> None:
    for prefix_base in ("", "root", "/lake/"):
        key = IndexPartition("^SPX", 2016).s3_key(prefix_base)
        assert "%5E" not in key
        assert "year=" not in key
        assert "_indices_" not in key
        assert "historical/massive" not in key
        assert key.endswith("massive-indices/by-symbol/^SPX/2016.parquet")


def test_safe_symbol_preserves_caret_and_guards_slash() -> None:
    assert safe_symbol("^vix") == "^VIX"
    assert safe_symbol("^a/b") == "^A-B"


def test_manifest_relkey() -> None:
    assert manifest_relkey() == "_manifests/massive-indices.sha256"
    assert manifest_relkey("root") == "root/_manifests/massive-indices.sha256"


def test_iter_years_and_days_inclusive() -> None:
    assert iter_years(date(2016, 6, 20), date(2018, 3, 1)) == [2016, 2017, 2018]
    assert iter_years(date(2020, 1, 1), date(2019, 1, 1)) == []
    assert iter_days(date(2024, 1, 1), date(2024, 1, 3)) == [
        date(2024, 1, 1),
        date(2024, 1, 2),
        date(2024, 1, 3),
    ]


def test_parse_lake_uri() -> None:
    assert parse_lake_uri("s3://my-bucket/pref") == (True, "my-bucket", "pref", None)
    is_s3, bucket, prefix, local = parse_lake_uri("file:///tmp/lake")
    assert (is_s3, bucket, prefix) == (False, "", "")
    assert local == Path("/tmp/lake")


def test_floor_is_recon_date() -> None:
    assert LAKE_FLOOR == date(2016, 6, 20)
