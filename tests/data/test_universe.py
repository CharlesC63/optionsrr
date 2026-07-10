"""Hermetic tests for the ``liquid_priced`` universe predicate (QuantArmyCharter §6.1).

No lake / S3: bars are injected through the ``bars_loader`` seam as a
``(trade_date, ticker)`` MultiIndex panel shaped like
``massive_bars_lake.load_raw_bars`` output (``close``/``volume`` columns).
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pandas as pd
import pytest

from optionsr.data.universe import liquid_priced

# Friday. The 20 trading days strictly before it are 2024-02-02 .. 2024-02-29.
ON = date(2024, 3, 1)
W = 20  # charter minimum — keeps fixtures small
PRIOR_DAYS = pd.bdate_range(end="2024-02-29", periods=W)


def _panel(rows: list[tuple[pd.Timestamp, str, float, float]]) -> pd.DataFrame:
    """Build a (trade_date, ticker) MultiIndex panel from (date, tk, close, volume)."""
    df = pd.DataFrame(rows, columns=["trade_date", "ticker", "close", "volume"])
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    return df.set_index(["trade_date", "ticker"]).sort_index()


def _ticker_rows(
    tk: str,
    *,
    prior_close: float,
    prior_volume: float,
    on_close: float | None,
    n_prior: int = W,
    days: pd.DatetimeIndex = PRIOR_DAYS,
) -> list[tuple[pd.Timestamp, str, float, float]]:
    rows = [(d, tk, prior_close, prior_volume) for d in days[-n_prior:]]
    if on_close is not None:
        rows.append((pd.Timestamp(ON), tk, on_close, prior_volume))
    return rows


def _loader_for(panel: pd.DataFrame, calls: list[dict[str, Any]]) -> Any:
    def loader(tickers: Any, *, start: date, end: date, **kw: Any) -> pd.DataFrame:
        calls.append({"tickers": list(tickers), "start": start, "end": end})
        return panel

    return loader


class TestPredicate:
    def test_qualifies_on_both_floors(self) -> None:
        # close 25 >= 10; dollar vol 25 * 1M = 25M >= 10M over the trailing 20d.
        panel = _panel(_ticker_rows("LIQ", prior_close=25.0, prior_volume=1_000_000, on_close=25.0))
        assert liquid_priced(["LIQ"], on_date=ON, w=W, bars_loader=_loader_for(panel, [])) == {
            "LIQ"
        }

    def test_fails_price_floor_on_last_close(self) -> None:
        # Trailing liquidity is rich but the LAST close before/on on_date is 9.99.
        panel = _panel(
            _ticker_rows("CHEAP", prior_close=25.0, prior_volume=10_000_000, on_close=9.99)
        )
        assert (
            liquid_priced(["CHEAP"], on_date=ON, w=W, bars_loader=_loader_for(panel, [])) == set()
        )

    def test_fails_dollar_volume_floor(self) -> None:
        # close 25 but 25 * 1000 = $25k mean dollar volume << $10M.
        panel = _panel(_ticker_rows("THIN", prior_close=25.0, prior_volume=1_000, on_close=25.0))
        assert liquid_priced(["THIN"], on_date=ON, w=W, bars_loader=_loader_for(panel, [])) == set()

    def test_short_history_not_qualified(self) -> None:
        # Only w-1 bars strictly before on_date -> excluded regardless of size.
        panel = _panel(
            _ticker_rows(
                "IPO", prior_close=50.0, prior_volume=10_000_000, on_close=50.0, n_prior=W - 1
            )
        )
        assert liquid_priced(["IPO"], on_date=ON, w=W, bars_loader=_loader_for(panel, [])) == set()

    def test_absent_ticker_not_qualified(self) -> None:
        panel = _panel(_ticker_rows("LIQ", prior_close=25.0, prior_volume=1_000_000, on_close=25.0))
        got = liquid_priced(["LIQ", "GHOST"], on_date=ON, w=W, bars_loader=_loader_for(panel, []))
        assert got == {"LIQ"}

    def test_on_date_bar_excluded_from_trailing_window(self) -> None:
        # Trailing 20d mean is $5M (< $10M); a monster bar ON on_date must not
        # rescue it — the window is [on_date - lookback, on_date - 1] (§6.1).
        rows = _ticker_rows("SPIKE", prior_close=25.0, prior_volume=200_000, on_close=25.0)
        rows[-1] = (pd.Timestamp(ON), "SPIKE", 25.0, 1_000_000_000)
        assert (
            liquid_priced(["SPIKE"], on_date=ON, w=W, bars_loader=_loader_for(_panel(rows), []))
            == set()
        )

    def test_last_close_used_when_on_date_has_no_bar(self) -> None:
        # on_date Saturday: last close is Friday's — predicate still evaluable.
        saturday = date(2024, 3, 2)
        panel = _panel(_ticker_rows("LIQ", prior_close=25.0, prior_volume=1_000_000, on_close=25.0))
        # Friday 2024-03-01 close counts as "last close on/before" Saturday; its
        # bar is also (correctly) INSIDE the trailing window for a Saturday as-of.
        assert liquid_priced(
            ["LIQ"], on_date=saturday, w=W, bars_loader=_loader_for(panel, [])
        ) == {"LIQ"}

    def test_boundaries_are_inclusive(self) -> None:
        # close exactly $10 and mean dollar vol exactly $10M both qualify (>=).
        panel = _panel(
            _ticker_rows("EDGE", prior_close=10.0, prior_volume=1_000_000, on_close=10.0)
        )
        assert liquid_priced(["EDGE"], on_date=ON, w=W, bars_loader=_loader_for(panel, [])) == {
            "EDGE"
        }


class TestSeamAndValidation:
    @pytest.mark.parametrize("bad_w", [19, 61, 0, -5])
    def test_w_outside_charter_range_raises(self, bad_w: int) -> None:
        def never(*a: Any, **k: Any) -> pd.DataFrame:
            raise AssertionError("loader must not run when w is invalid")

        with pytest.raises(ValueError, match=r"\[20, 60\]"):
            liquid_priced(["SPY"], on_date=ON, w=bad_w, bars_loader=never)

    @pytest.mark.parametrize("ok_w", [20, 21, 60])
    def test_w_charter_bounds_accepted(self, ok_w: int) -> None:
        got = liquid_priced(
            ["SPY"], on_date=ON, w=ok_w, bars_loader=_loader_for(pd.DataFrame(), [])
        )
        assert got == set()  # empty panel -> nothing qualifies, but no raise

    def test_empty_tickers_short_circuits_without_loader(self) -> None:
        def never(*a: Any, **k: Any) -> pd.DataFrame:
            raise AssertionError("loader must not run for an empty ticker set")

        assert liquid_priced([], on_date=ON, bars_loader=never) == set()

    def test_loader_receives_asof_window_and_uppercased_tickers(self) -> None:
        calls: list[dict[str, Any]] = []
        panel = _panel(_ticker_rows("LIQ", prior_close=25.0, prior_volume=1_000_000, on_close=25.0))
        liquid_priced(["liq", "LIQ"], on_date=ON, w=W, bars_loader=_loader_for(panel, calls))
        assert len(calls) == 1
        assert calls[0]["tickers"] == ["LIQ"]  # deduped + upper-cased
        assert calls[0]["end"] == ON
        # calendar lookback comfortably covers w trading days
        assert (ON - calls[0]["start"]).days >= 2 * W

    def test_custom_thresholds_respected(self) -> None:
        panel = _panel(_ticker_rows("MID", prior_close=8.0, prior_volume=100_000, on_close=8.0))
        loose = liquid_priced(
            ["MID"],
            on_date=ON,
            w=W,
            min_close=5.0,
            min_dollar_vol=500_000.0,
            bars_loader=_loader_for(panel, []),
        )
        strict = liquid_priced(["MID"], on_date=ON, w=W, bars_loader=_loader_for(panel, []))
        assert loose == {"MID"}
        assert strict == set()


# ---------------------------------------------------------------------------
# resolve_liquid_chain_universe (D-1 wide-universe resolver)
# ---------------------------------------------------------------------------


class _FakeManifestClient:
    def __init__(self, frame):
        import io as _io

        buf = _io.BytesIO()
        frame.to_parquet(buf, index=False)
        self._blob = buf.getvalue()

    def get_object(self, *, Bucket, Key):  # noqa: N803 - boto3 shape
        import io as _io

        return {"Body": _io.BytesIO(self._blob)}


def _manifest_fixture():
    return pd.DataFrame(
        {
            "ticker": ["BIGCO", "BIGCO", "MIDCO", "TINYCO"],
            "yyyy": [2024, 2024, 2024, 2024],
            "mm": [1, 2, 1, 1],
            "n_days": [21, 20, 21, 21],
            "n_rows": [90_000, 88_000, 40_000, 900],
        }
    )


def _bars_for(prices: dict[str, float]):
    days = pd.bdate_range(end="2024-05-31", periods=40)

    def _loader(tickers, *, start, end, **_kw):
        frames = []
        for tk in tickers:
            if tk not in prices:
                continue
            frames.append(
                pd.DataFrame(
                    {
                        "trade_date": days,
                        "ticker": tk,
                        "close": prices[tk],
                        "volume": 2_000_000.0,
                    }
                )
            )
        if not frames:
            return pd.DataFrame(columns=["close", "volume"]).set_index(
                pd.MultiIndex.from_arrays([[], []], names=["trade_date", "ticker"])
            )
        out = pd.concat(frames, ignore_index=True)
        return out.set_index(["trade_date", "ticker"]).sort_index()

    return _loader


def test_resolver_is_liquid_chain_only_no_roster_floor(tmp_path):
    # P0.4 / LOCK-048 D2: the proposal universe is exactly (chain-bearing AND
    # liquid_priced) — the retired 22-ETF floor is never unioned in.
    from optionsr.data import universe as u

    out = u.resolve_liquid_chain_universe(
        on_date=date(2024, 6, 3),
        cache_path=tmp_path / "cache.json",
        client_factory=lambda: _FakeManifestClient(_manifest_fixture()),
        bars_loader=_bars_for({"BIGCO": 50.0, "MIDCO": 5.0, "TINYCO": 100.0}),
    )
    assert "BIGCO" in out  # liquid: $50 close, $100M dollar-vol
    assert "MIDCO" not in out  # fails the $10 close floor
    assert out == {"BIGCO", "TINYCO"}  # manifest-derived only; no ETF appears


def test_resolver_caps_candidates_by_chain_size(tmp_path):
    from optionsr.data import universe as u

    seen: list[list[str]] = []

    def spy_loader(tickers, **kw):
        seen.append(list(tickers))
        return _bars_for({})(tickers, **kw)

    u.resolve_liquid_chain_universe(
        on_date=date(2024, 6, 3),
        max_candidates=2,
        cache_path=None,
        client_factory=lambda: _FakeManifestClient(_manifest_fixture()),
        bars_loader=spy_loader,
    )
    assert seen[0] == ["BIGCO", "MIDCO"]  # ranked by total n_rows; TINYCO dropped


def test_resolver_cache_round_trip(tmp_path):
    from optionsr.data import universe as u

    cache = tmp_path / "cache.json"
    calls = {"n": 0}

    def counting_factory():
        calls["n"] += 1
        return _FakeManifestClient(_manifest_fixture())

    kw = dict(
        on_date=date(2024, 6, 3),
        cache_path=cache,
        client_factory=counting_factory,
        bars_loader=_bars_for({"BIGCO": 50.0}),
    )
    first = u.resolve_liquid_chain_universe(**kw)
    second = u.resolve_liquid_chain_universe(**kw)
    assert first == second
    assert calls["n"] == 1  # second call served from cache


def test_resolver_fails_loud_on_unreadable_manifest(tmp_path):
    # P0.4: manifest read failure raises — no roster fallback that would
    # silently shrink the universe to the retired 22-ETF floor.
    import pytest

    from optionsr.data import universe as u
    from optionsr.data.orats_lake import StrikesUniverseManifestError

    def boom():
        raise RuntimeError("no creds")

    with pytest.raises(StrikesUniverseManifestError, match="manifest read failed"):
        u.resolve_liquid_chain_universe(
            on_date=date(2024, 6, 3), cache_path=None, client_factory=boom
        )


def test_resolver_fails_loud_on_empty_manifest(tmp_path):
    # An empty manifest over a transcoded lake is corrupt state, not "no
    # coverage" — it must raise, never resolve a universe.
    import pytest

    from optionsr.data import universe as u
    from optionsr.data.orats_lake import StrikesUniverseManifestError

    empty = _manifest_fixture().iloc[0:0]
    with pytest.raises(StrikesUniverseManifestError, match="EMPTY"):
        u.resolve_liquid_chain_universe(
            on_date=date(2024, 6, 3),
            cache_path=None,
            client_factory=lambda: _FakeManifestClient(empty),
        )
