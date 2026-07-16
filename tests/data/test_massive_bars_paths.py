"""Path/partition helpers for the Massive bars lake."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from optionsr.ingest.massive_bars.paths import (
    LAKE_FLOOR,
    BarPartition,
    corpactions_relkey,
    is_equity_lake_ticker,
    iter_years,
    manifest_relkey,
    parse_lake_uri,
    safe_ticker,
)


def test_bar_partition_key_layout() -> None:
    # LOCK-045 §4.1/§4.4: flat massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet.
    part = BarPartition("NVDA", 2024)
    assert part.relative_dir() == "massive-stocks/by-ticker/NVDA"
    assert part.parquet_filename() == "2024.parquet"
    assert part.s3_key("") == "massive-stocks/by-ticker/NVDA/2024.parquet"
    assert part.s3_key("root") == "root/massive-stocks/by-ticker/NVDA/2024.parquet"
    assert part.local_path(Path("/lake")) == Path(
        "/lake/massive-stocks/by-ticker/NVDA/2024.parquet"
    )


def test_bar_partition_never_emits_legacy_shape() -> None:
    # Hard rule #7 / §3.7: the legacy bars/{TICKER}/year=YYYY/{TICKER}_bars_YYYY
    # shape must never be produced again. Guard both Hive segment and prefix.
    for prefix_base in ("", "root", "/lake/"):
        key = BarPartition("BRK.B", 2016).s3_key(prefix_base)
        assert "year=" not in key
        assert "_bars_" not in key
        assert not key.lstrip("/").startswith("bars/")
        assert key.endswith("massive-stocks/by-ticker/BRK.B/2016.parquet")


def test_safe_ticker_preserves_dot_guards_slash() -> None:
    assert safe_ticker("brk.b") == "BRK.B"  # dot preserved, upper-cased
    assert safe_ticker("a/b") == "A-B"  # path separator neutralised


def test_is_equity_lake_ticker_truth_table() -> None:
    # D-1 ingest contract (P15_RUN2_TRIAGE.md, 2026-07-15): a verbatim SIP
    # ticker is ingestible iff it carries NO lowercase char. Lowercase marker
    # chars denote preferred ('p'), rights ('r'), and sibling share classes.
    for kept in ("CPK", "BRK.B", "T", "AAPL", "TFINP", "ABR/PD", "PLMR"):
        assert is_equity_lake_ticker(kept), kept
    for excluded in ("CpK", "PLMr", "aaciu", "TFINp", "BCpC"):
        assert not is_equity_lake_ticker(excluded), excluded


def test_corpactions_relkey() -> None:
    assert corpactions_relkey("splits") == "massive-stocks/corpactions/splits.parquet"
    assert (
        corpactions_relkey("dividends", "root")
        == "root/massive-stocks/corpactions/dividends.parquet"
    )


def test_manifest_relkey() -> None:
    # LOCK-045 §4.1/§4.4: lake-relative manifest key, prefix_base honoured.
    assert manifest_relkey() == "_manifests/massive-stocks.sha256"
    assert manifest_relkey("root") == "root/_manifests/massive-stocks.sha256"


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
