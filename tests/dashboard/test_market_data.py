"""market_data agent: cache-only bar + IV loading, graceful no-data."""

from __future__ import annotations

import pytest

from optionsr.dashboard.backend.agents import market_data
from tests.dashboard.conftest import END_2024, START_2024


def test_cache_only_stub_raises_nosuchkey() -> None:
    client = market_data.no_network_client_factory()
    with pytest.raises(market_data.CacheOnlyMissError) as excinfo:
        client.get_object(Bucket="any", Key="any")
    # Both lake loaders classify this shape as partition-absent.
    assert "NoSuchKey" in str(excinfo.value)
    assert excinfo.value.response["Error"]["Code"] == "NoSuchKey"


def test_load_bar_histories_from_monthly_cache(cache_root) -> None:
    histories = market_data.load_bar_histories(
        ["AAA", "SPY"], start=START_2024, end=END_2024, cache_root=cache_root
    )
    assert set(histories) == {"AAA", "SPY"}
    aaa = histories["AAA"]
    assert aaa.source == "massive:adjusted"
    assert list(aaa.frame.columns) == market_data.OHLCV_COLUMNS
    assert aaa.frame.index.is_monotonic_increasing
    assert len(aaa.frame) == 90
    assert aaa.last_close > 0


def test_missing_ticker_is_omitted_not_fetched(cache_root) -> None:
    histories = market_data.load_bar_histories(
        ["AAA", "ZZZ"], start=START_2024, end=END_2024, cache_root=cache_root
    )
    assert "AAA" in histories
    assert "ZZZ" not in histories  # renders upstream as a no-data row


def test_massive_lake_fallback(cache_root) -> None:
    histories = market_data.load_bar_histories(
        ["LKE"], start=START_2024, end=END_2024, cache_root=cache_root
    )
    assert set(histories) == {"LKE"}
    assert histories["LKE"].source == "massive_lake:raw"
    assert len(histories["LKE"].frame) == 90


def test_empty_cache_root_yields_nothing(tmp_path) -> None:
    histories = market_data.load_bar_histories(
        ["AAA"], start=START_2024, end=END_2024, cache_root=tmp_path / "nope"
    )
    assert histories == {}


def test_iv_metrics_rank_and_percentile(cache_root) -> None:
    cores_root = cache_root / "orats" / "hist-eod-cores"
    cards = market_data.load_iv_metrics(["AAA", "ZZZ"], cores_root=cores_root)
    assert set(cards) == {"AAA"}
    card = cards["AAA"]
    # Fixture: iv30d ramps 20.5 -> 30.0 over 20 days; latest is the max.
    assert card.iv_rank_1y == 100.0
    assert card.iv_pctile_1y == 70.0  # 50 + 20 on the last day
    assert card.iv30d == 30.0
    assert card.asof is not None and card.asof.isoformat() == "2024-05-20"


def test_iv_metrics_memoised_by_latest_file(cache_root) -> None:
    cores_root = cache_root / "orats" / "hist-eod-cores"
    first = market_data.load_iv_metrics(["AAA"], cores_root=cores_root)["AAA"]
    again = market_data.load_iv_metrics(["AAA"], cores_root=cores_root)["AAA"]
    assert first == again


def test_iv_rank_needs_history(tmp_path) -> None:
    from tests.dashboard.conftest import write_cores_cache

    root = tmp_path / "cores"
    write_cores_cache(root, "ONE", [("2024-05-01", 25.0, 40.0)])
    card = market_data.load_iv_metrics(["ONE"], cores_root=root)["ONE"]
    assert card.iv_rank_1y is None  # < 20 sessions of history
    assert card.iv_pctile_1y == 40.0
