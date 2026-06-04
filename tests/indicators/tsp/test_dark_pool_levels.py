"""Constructive + as-of-invariance tests for :mod:`...tsp.dark_pool_levels`.

The MobyTick top-30 SPY golden in the ground truth references a dark-pool tape
that is NOT in the local lake (the lake holds only SPY OHLCV; the 0DTE capture
store has no dark-pool table). It is therefore a DOCUMENTED reference, recorded in
the module docstring. These executable tests are CONSTRUCTIVE: they build
synthetic prints with KNOWN sizes/dates and assert the window filter, the min-size
filter, the size-descending ranking, and the top-N truncation are exactly right,
plus an as-of invariance gate (the data-display analogue of OHLCV
truncation-invariance). No test touches the network or a UW token.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tsp.dark_pool_levels import (
    DarkPoolLevels,
    DarkPoolParams,
    _normalize_uw_darkpool_payload,
    dark_pool_levels_from_uw,
)


def _prints(rows: list[tuple[float, int, str]]) -> pd.DataFrame:
    """Build a normalised print frame from (price, size, 'YYYY-MM-DD') tuples."""
    return pd.DataFrame(
        {
            "price": [r[0] for r in rows],
            "size": [r[1] for r in rows],
            "timestamp": pd.to_datetime([r[2] for r in rows]),
        }
    )


class TestRankingAndFilters:
    def test_top_n_ranking_is_size_descending(self) -> None:
        # Five qualifying prints; n_prints=3 -> the three LARGEST by shares, in
        # descending order, with 1-based ranks.
        df = _prints(
            [
                (500.0, 100_000, "2026-06-01"),
                (501.0, 300_000, "2026-06-01"),
                (502.0, 200_000, "2026-06-02"),
                (503.0, 500_000, "2026-06-02"),
                (504.0, 400_000, "2026-06-03"),
            ]
        )
        params = DarkPoolParams(window_days=30, n_prints=3, min_share_size=50_000)
        res = DarkPoolLevels(params).compute(df, as_of=pd.Timestamp("2026-06-03"))
        levels = res.metadata["levels"]

        assert levels["rank"].tolist() == [1, 2, 3]
        assert levels["size"].tolist() == [500_000, 400_000, 300_000]
        assert levels["price"].tolist() == [503.0, 504.0, 501.0]
        # values is the level_price series indexed by rank.
        assert res.values.index.tolist() == [1, 2, 3]
        assert res.values.tolist() == [503.0, 504.0, 501.0]
        # level_size / level_rank mirror.
        assert res.metadata["level_size"].tolist() == [500_000.0, 400_000.0, 300_000.0]
        assert res.metadata["level_rank"].tolist() == [1.0, 2.0, 3.0]
        assert res.params["n_kept"] == 3

    def test_min_share_size_filter_drops_small_prints(self) -> None:
        # Two prints below 50k are dropped; only the 60k and 80k survive.
        df = _prints(
            [
                (500.0, 10_000, "2026-06-02"),
                (501.0, 49_999, "2026-06-02"),
                (502.0, 60_000, "2026-06-02"),
                (503.0, 80_000, "2026-06-03"),
            ]
        )
        res = DarkPoolLevels(DarkPoolParams(min_share_size=50_000)).compute(
            df, as_of=pd.Timestamp("2026-06-03")
        )
        levels = res.metadata["levels"]
        assert levels["size"].tolist() == [80_000, 60_000]
        assert levels["price"].tolist() == [503.0, 502.0]
        # Exactly-at-threshold prints are kept (>= comparison).
        edge = _prints([(500.0, 50_000, "2026-06-03")])
        res_edge = DarkPoolLevels(DarkPoolParams(min_share_size=50_000)).compute(
            edge, as_of=pd.Timestamp("2026-06-03")
        )
        assert res_edge.metadata["levels"]["size"].tolist() == [50_000]

    def test_window_filter_excludes_out_of_range_prints(self) -> None:
        # window_days=30, as_of=2026-06-30 -> keep [2026-05-31, 2026-06-30].
        df = _prints(
            [
                (400.0, 900_000, "2026-05-15"),  # before window -> excluded
                (401.0, 800_000, "2026-05-31"),  # exactly lower bound -> kept
                (402.0, 700_000, "2026-06-15"),  # inside -> kept
                (403.0, 600_000, "2026-06-30"),  # exactly as_of -> kept
                (404.0, 999_999, "2026-07-01"),  # after as_of -> excluded
            ]
        )
        res = DarkPoolLevels(DarkPoolParams(window_days=30, n_prints=30)).compute(
            df, as_of=pd.Timestamp("2026-06-30")
        )
        sizes = res.metadata["levels"]["size"].tolist()
        # The 900k (too old) and 999_999 (future) prints must be absent despite
        # being the largest.
        assert 900_000 not in sizes
        assert 999_999 not in sizes
        assert sizes == [800_000, 700_000, 600_000]

    def test_date_column_is_normalized_to_print_day(self) -> None:
        df = _prints([(500.0, 100_000, "2026-06-03 14:32:11")])
        # Build with an explicit intraday timestamp.
        df.loc[0, "timestamp"] = pd.Timestamp("2026-06-03 14:32:11")
        res = DarkPoolLevels(DarkPoolParams()).compute(df, as_of=pd.Timestamp("2026-06-03 16:00"))
        assert res.metadata["levels"]["date"].iloc[0] == pd.Timestamp("2026-06-03")

    def test_empty_after_filters_yields_empty_levels(self) -> None:
        df = _prints([(500.0, 10_000, "2026-06-03")])  # below min size
        res = DarkPoolLevels(DarkPoolParams(min_share_size=50_000)).compute(
            df, as_of=pd.Timestamp("2026-06-03")
        )
        assert res.metadata["levels"].empty
        assert res.values.empty
        assert res.params["n_kept"] == 0


class TestValidationAndParams:
    def test_missing_columns_raise(self) -> None:
        bad = pd.DataFrame({"price": [1.0], "size": [100_000]})  # no timestamp
        with pytest.raises(ValueError, match="missing required columns"):
            DarkPoolLevels().compute(bad, as_of=pd.Timestamp("2026-06-03"))

    def test_unsupported_sort_rejected(self) -> None:
        with pytest.raises(ValueError, match="unsupported sort"):
            DarkPoolLevels(DarkPoolParams(sort="price_largest"))

    def test_default_params_match_ground_truth(self) -> None:
        p = DarkPoolParams()
        assert p.window_days == 30
        assert p.n_prints == 30
        assert p.min_share_size == 50_000
        assert p.sort == "shares_largest"

    def test_bad_construction_params_raise(self) -> None:
        with pytest.raises(ValueError, match="window_days"):
            DarkPoolLevels(DarkPoolParams(window_days=0))
        with pytest.raises(ValueError, match="n_prints"):
            DarkPoolLevels(DarkPoolParams(n_prints=0))
        with pytest.raises(ValueError, match="min_share_size"):
            DarkPoolLevels(DarkPoolParams(min_share_size=-1))


class TestAsOfInvariance:
    """The data-display analogue of OHLCV truncation-invariance.

    Output computed at cutoff T must use only prints timestamped <= T; appending
    later-timestamped prints (or any print outside the window) must not change the
    as_of=T output.
    """

    def test_appending_future_prints_does_not_change_t_output(self) -> None:
        rng = np.random.default_rng(11)
        n = 400
        base = pd.Timestamp("2026-04-01")
        ts = [base + pd.Timedelta(hours=int(h)) for h in np.sort(rng.integers(0, 24 * 70, n))]
        df = pd.DataFrame(
            {
                "price": 500.0 + rng.normal(0, 5, n),
                "size": rng.integers(40_000, 1_000_000, n),
                "timestamp": pd.to_datetime(ts),
            }
        )
        params = DarkPoolParams(window_days=30, n_prints=30, min_share_size=50_000)
        dpl = DarkPoolLevels(params)

        # Several cut points. At each cutoff T, compare the full-frame result to
        # the result computed on only the prints <= T.
        for cut_frac in (0.4, 0.6, 0.8):
            as_of = df["timestamp"].iloc[int(n * cut_frac)]
            full = dpl.compute(df, as_of=as_of)
            truncated = dpl.compute(df[df["timestamp"] <= as_of].copy(), as_of=as_of)

            pd.testing.assert_frame_equal(full.metadata["levels"], truncated.metadata["levels"])
            pd.testing.assert_series_equal(full.values, truncated.values)

    def test_print_after_cutoff_is_invisible_even_if_largest(self) -> None:
        df = _prints(
            [
                (500.0, 100_000, "2026-06-01"),
                (501.0, 200_000, "2026-06-02"),
            ]
        )
        as_of = pd.Timestamp("2026-06-02")
        before = DarkPoolLevels(DarkPoolParams()).compute(df, as_of=as_of)

        # Append a HUGE later print; the as_of=2026-06-02 output is unchanged.
        df2 = pd.concat([df, _prints([(999.0, 9_000_000, "2026-06-03")])], ignore_index=True)
        after = DarkPoolLevels(DarkPoolParams()).compute(df2, as_of=as_of)

        pd.testing.assert_frame_equal(before.metadata["levels"], after.metadata["levels"])
        assert 9_000_000 not in after.metadata["levels"]["size"].tolist()


class TestUwAdapter:
    def test_normalize_payload_maps_uw_fields(self) -> None:
        payload = {
            "data": [
                {"executed_at": "2026-06-03T14:00:00Z", "price": "500.12", "size": 100_000},
                {
                    "executed_at": "2026-06-03T15:00:00Z",
                    "price": "501.50",
                    "size": 250_000,
                    "premium": "125375000",
                },
            ]
        }
        out = _normalize_uw_darkpool_payload(payload)
        assert list(out["price"]) == [500.12, 501.50]
        assert list(out["size"]) == [100_000, 250_000]
        assert "notional" in out.columns
        # And the normalised frame feeds compute() directly.
        res = DarkPoolLevels(DarkPoolParams(min_share_size=50_000)).compute(
            out, as_of=pd.Timestamp("2026-06-03 16:00", tz="UTC")
        )
        assert res.metadata["levels"]["size"].tolist() == [250_000, 100_000]

    def test_normalize_fails_loud_on_empty_data(self) -> None:
        with pytest.raises(ValueError, match="empty"):
            _normalize_uw_darkpool_payload({"data": []})

    def test_normalize_fails_loud_on_missing_data_key(self) -> None:
        with pytest.raises(ValueError, match="missing 'data'"):
            _normalize_uw_darkpool_payload({"results": []})

    def test_normalize_fails_loud_on_missing_fields(self) -> None:
        with pytest.raises(ValueError, match="missing fields"):
            _normalize_uw_darkpool_payload({"data": [{"price": "1.0", "size": 100}]})

    def test_adapter_uses_injected_client_and_does_not_fabricate(self) -> None:
        # A fake client returns a known payload; the adapter must NOT touch the
        # network or invent prices. Proves the wiring without a live token.
        captured: dict[str, object] = {}

        class _FakeClient:
            def fetch(self, endpoint: str, *, ticker: str, cache_ttl: int) -> dict[str, object]:
                captured["endpoint"] = endpoint
                captured["ticker"] = ticker
                captured["cache_ttl"] = cache_ttl
                return {
                    "data": [
                        {"executed_at": "2026-06-03T14:00:00Z", "price": "500.0", "size": 80_000},
                        {"executed_at": "2026-06-03T15:00:00Z", "price": "501.0", "size": 120_000},
                    ]
                }

            def close(self) -> None:  # pragma: no cover - not called (injected)
                raise AssertionError("injected client must not be closed by adapter")

        res = dark_pool_levels_from_uw(
            "SPY",
            client=_FakeClient(),  # type: ignore[arg-type]
            as_of=pd.Timestamp("2026-06-03 16:00", tz="UTC"),
        )
        assert captured["endpoint"] == "/api/darkpool/{ticker}"
        assert captured["ticker"] == "SPY"
        assert captured["cache_ttl"] == 0  # point-in-time display: no stale cache
        assert res.metadata["levels"]["size"].tolist() == [120_000, 80_000]

    def test_adapter_fails_loud_on_empty_uw_data(self) -> None:
        class _EmptyClient:
            def fetch(self, endpoint: str, *, ticker: str, cache_ttl: int) -> dict[str, object]:
                return {"data": []}

            def close(self) -> None:  # pragma: no cover
                pass

        with pytest.raises(ValueError, match="empty"):
            dark_pool_levels_from_uw(
                "SPY",
                client=_EmptyClient(),  # type: ignore[arg-type]
                as_of=pd.Timestamp("2026-06-03", tz="UTC"),
            )


def test_module_import_is_token_free() -> None:
    """Importing the module must not require a UW token or hit the network."""
    import importlib

    mod = importlib.import_module("optionsr.indicators.tsp.dark_pool_levels")
    assert hasattr(mod, "DarkPoolLevels")
    assert hasattr(mod, "dark_pool_levels_from_uw")
