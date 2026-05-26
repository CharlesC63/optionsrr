"""Tests for ``strategy_005_vrp_ic_index.massive_loader``.

Network access is forbidden in CI: every test wires either a stub
``client_factory`` (returns a fake that fails loud on unintended use)
or skips with ``@pytest.mark.s3``.
"""

from __future__ import annotations

import calendar
import datetime as dt
import io
from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from optionsr.ingest.massive.paths import MassivePartition
from optionsr.ingest.massive.schemas import SchemaValidationError
from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import (
    MassiveLoadError,
    _local_cache_path,
    load_massive_panel,
)

# --- Fixtures ----------------------------------------------------------------


def _ohlcv_row(trade_date: str, ticker: str, *, close: float = 100.0) -> dict[str, Any]:
    return {
        "trade_date": trade_date,
        "ticker": ticker,
        "open": close - 0.5,
        "high": close + 1.0,
        "low": close - 1.0,
        "close": close,
        "volume": 1_000_000,
        "vwap": close,
        "n_trades": 5_000,
    }


def _month_partition_df(ticker: str, year: int, month: int) -> pd.DataFrame:
    """Synthetic schema-valid partition: every business day in [first, last]."""
    _, last_day = calendar.monthrange(year, month)
    rows = []
    cur = dt.date(year, month, 1)
    while cur <= dt.date(year, month, last_day):
        if cur.weekday() < 5:
            rows.append(_ohlcv_row(cur.isoformat(), ticker))
        cur += dt.timedelta(days=1)
    return pd.DataFrame(rows)


class _FakeS3Body:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return self._payload


class _FakeS3Client:
    """Records every ``get_object`` call; raises 404 for unknown keys."""

    def __init__(self, store: dict[str, bytes]) -> None:
        self.store = store
        self.calls: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, Any]:
        self.calls.append(Key)
        if Key not in self.store:
            raise Exception(f"NoSuchKey: {Key}")
        return {"Body": _FakeS3Body(self.store[Key])}


def _df_to_parquet_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    df.to_parquet(buf, index=False)
    return buf.getvalue()


# --- Tests -------------------------------------------------------------------


def test_load_basic_single_ticker_single_month(tmp_path: Path) -> None:
    df = _month_partition_df("SPY", 2024, 1)
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    store = {part.s3_key("historical/massive"): _df_to_parquet_bytes(df)}
    client = _FakeS3Client(store)

    panel = load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        asset_class="equities",
        cache_dir=tmp_path,
        client_factory=lambda: client,
    )

    assert isinstance(panel.index, pd.MultiIndex)
    assert panel.index.names == ["trade_date", "ticker"]
    assert set(panel.columns) == {"open", "high", "low", "close", "volume", "vwap", "n_trades"}
    # Reindex onto every business day in the requested window.
    expected_bdates = pd.bdate_range(
        start=dt.date(2024, 1, 2), end=dt.date(2024, 1, 31)
    ).normalize()
    assert panel.index.get_level_values("trade_date").unique().sort_values().equals(expected_bdates)
    # Every cell within the partition window should be non-NaN.
    assert panel["close"].notna().all()


def test_cache_hit_short_circuits_s3(tmp_path: Path) -> None:
    """A primed cache file means the client is never touched."""

    def _exploding_factory():  # pragma: no cover — should never be called
        raise AssertionError("client_factory must not be called on full cache hit")

    df = _month_partition_df("SPY", 2024, 1)
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    cache_path = _local_cache_path(tmp_path, part)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(cache_path, index=False)

    panel = load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        asset_class="equities",
        cache_dir=tmp_path,
        client_factory=_exploding_factory,
    )
    assert not panel.empty


def test_cache_miss_pulls_then_writes(tmp_path: Path) -> None:
    df = _month_partition_df("SPY", 2024, 1)
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    store = {part.s3_key("historical/massive"): _df_to_parquet_bytes(df)}
    client = _FakeS3Client(store)

    load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        cache_dir=tmp_path,
        client_factory=lambda: client,
    )
    assert client.calls == [part.s3_key("historical/massive")]
    assert _local_cache_path(tmp_path, part).is_file()

    # Second call hits cache only — client gets no new calls.
    client2 = _FakeS3Client({})
    load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        cache_dir=tmp_path,
        client_factory=lambda: client2,
    )
    assert client2.calls == []


def test_schema_validation_failure_propagates(tmp_path: Path) -> None:
    bad = pd.DataFrame(
        [
            {
                # Missing required 'high' column → SchemaValidationError
                "trade_date": "2024-01-02",
                "ticker": "SPY",
                "open": 1.0,
                "low": 1.0,
                "close": 1.0,
                "volume": 1,
            }
        ]
    )
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    client = _FakeS3Client({part.s3_key("historical/massive"): _df_to_parquet_bytes(bad)})

    with pytest.raises(SchemaValidationError):
        load_massive_panel(
            ["SPY"],
            start=dt.date(2024, 1, 2),
            end=dt.date(2024, 1, 31),
            cache_dir=tmp_path,
            client_factory=lambda: client,
        )


def test_empty_result_raises(tmp_path: Path) -> None:
    """All partitions missing → MassiveLoadError, not silent empty frame."""
    client = _FakeS3Client({})  # nothing exists

    with pytest.raises(MassiveLoadError, match="empty panel"):
        load_massive_panel(
            ["SPY"],
            start=dt.date(2024, 1, 2),
            end=dt.date(2024, 1, 31),
            cache_dir=tmp_path,
            client_factory=lambda: client,
        )


def test_missing_partition_nans_not_raises(tmp_path: Path) -> None:
    """One ticker missing for a window → its cells are NaN; other tickers OK."""
    spy_df = _month_partition_df("SPY", 2024, 1)
    part_spy = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    # QQQ partition simply not in the store → 404 → NaN-fill.
    client = _FakeS3Client({part_spy.s3_key("historical/massive"): _df_to_parquet_bytes(spy_df)})

    panel = load_massive_panel(
        ["SPY", "QQQ"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        cache_dir=tmp_path,
        client_factory=lambda: client,
    )
    spy_slice = panel.xs("SPY", level="ticker")
    qqq_slice = panel.xs("QQQ", level="ticker")
    assert spy_slice["close"].notna().all()
    assert qqq_slice["close"].isna().all()


def test_reindex_fills_intra_window_gaps(tmp_path: Path) -> None:
    """A partition with sparse rows surfaces missing dates as NaN cells."""
    sparse = pd.DataFrame(
        [
            _ohlcv_row("2024-01-02", "SPY"),
            _ohlcv_row("2024-01-04", "SPY"),  # 01-03 deliberately skipped
        ]
    )
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    client = _FakeS3Client({part.s3_key("historical/massive"): _df_to_parquet_bytes(sparse)})

    panel = load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 5),
        cache_dir=tmp_path,
        client_factory=lambda: client,
    )
    closes = panel.xs("SPY", level="ticker")["close"]
    assert pd.notna(closes.loc[pd.Timestamp("2024-01-02")])
    assert pd.isna(closes.loc[pd.Timestamp("2024-01-03")])
    assert pd.notna(closes.loc[pd.Timestamp("2024-01-04")])


def test_multi_month_window_concatenates(tmp_path: Path) -> None:
    """Two adjacent month partitions are stitched + filtered to [start, end]."""
    jan = _month_partition_df("SPY", 2024, 1)
    feb = _month_partition_df("SPY", 2024, 2)
    part_jan = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    part_feb = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=2)
    client = _FakeS3Client(
        {
            part_jan.s3_key("historical/massive"): _df_to_parquet_bytes(jan),
            part_feb.s3_key("historical/massive"): _df_to_parquet_bytes(feb),
        }
    )
    panel = load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 15),
        end=dt.date(2024, 2, 15),
        cache_dir=tmp_path,
        client_factory=lambda: client,
    )
    dates = panel.index.get_level_values("trade_date")
    assert dates.min() >= pd.Timestamp("2024-01-15")
    assert dates.max() <= pd.Timestamp("2024-02-15")
    assert panel["close"].notna().sum() > 10


def test_no_cache_disables_write(tmp_path: Path) -> None:
    df = _month_partition_df("SPY", 2024, 1)
    part = MassivePartition(asset_class="equities", ticker="SPY", year=2024, month=1)
    client = _FakeS3Client({part.s3_key("historical/massive"): _df_to_parquet_bytes(df)})
    load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        cache_dir=None,
        client_factory=lambda: client,
    )
    # Nothing got written under tmp_path because cache_dir=None.
    assert not any(tmp_path.rglob("*.parquet"))


def test_bad_date_range_raises() -> None:
    with pytest.raises(ValueError, match="must be <="):
        load_massive_panel(["SPY"], start=dt.date(2024, 2, 1), end=dt.date(2024, 1, 1))


def test_empty_ticker_list_raises() -> None:
    with pytest.raises(ValueError, match="empty"):
        load_massive_panel([], start=dt.date(2024, 1, 1), end=dt.date(2024, 1, 31))


# --- Integration (S3-live; skipped by default) -------------------------------


@pytest.mark.s3
@pytest.mark.skipif(
    not __import__("os").environ.get("OPTIONSRR_S3_TESTS"),
    reason="set OPTIONSRR_S3_TESTS=1 to run; needs real AWS creds",
)
def test_live_s3_pull_one_partition(tmp_path: Path) -> None:  # pragma: no cover
    """Real S3 read of one (ticker, month) — requires AWS creds."""
    panel = load_massive_panel(
        ["SPY"],
        start=dt.date(2024, 1, 2),
        end=dt.date(2024, 1, 31),
        cache_dir=tmp_path,
    )
    assert not panel.empty
    assert panel["close"].notna().sum() > 0
