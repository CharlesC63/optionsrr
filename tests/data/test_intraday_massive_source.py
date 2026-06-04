"""Tests for Massive-store source routing in ``load_intraday`` (0DTE data expansion).

Hermetic: synthetic month-partitioned Massive stores and UW caches are written to
tmp dirs; no network. Pins the auto/massive/uw routing, the Massive-preferred-then-
UW-fallback behaviour, index-ticker handling (Massive serves I:SPX; the UW path
still raises), and the multi-month store concat + dedup.
"""

from __future__ import annotations

import pandas as pd
import pytest

from optionsr.data.intraday import (
    IntradayUnavailableError,
    load_intraday,
    load_massive_store,
    massive_store_dir,
)


def _bars(start: str, n: int, base: float = 750.0) -> pd.DataFrame:
    ts = pd.date_range(start, periods=n, freq="1min", tz="UTC")
    return pd.DataFrame(
        {
            "timestamp": ts,
            "open": base,
            "high": base + 1,
            "low": base - 1,
            "close": base,
            "volume": 1000.0,
            "vwap": base,
            "n_trades": 5,
        }
    )


def _write_massive(root, ticker: str, res: str, year: int, month: int, df: pd.DataFrame) -> None:
    d = massive_store_dir(ticker, res, root) / f"yyyy={year}" / f"mm={month:02d}"
    d.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(d.with_suffix(".parquet"), index=False)


def _write_uw(cache_dir, ticker: str, res: str, df: pd.DataFrame) -> None:
    # Mirror the UW cache layout: <cache>/<TICKER>/<res>.parquet with a 'market' col.
    p = cache_dir / ticker.upper() / f"{res}.parquet"
    p.parent.mkdir(parents=True, exist_ok=True)
    out = df.copy()
    out["market"] = "regular"
    out.to_parquet(p, index=False)


# RTH bar inside 09:30-16:00 ET == 14:30 UTC (winter) — use a clearly-RTH UTC time.
_RTH = "2026-04-01 14:30:00"


class TestSourceRouting:
    def test_auto_prefers_massive(self, tmp_path):
        mroot = tmp_path / "massive"
        croot = tmp_path / "uw"
        _write_massive(mroot, "SPY", "1m", 2026, 4, _bars(_RTH, 30, base=111.0))
        _write_uw(croot, "SPY", "1m", _bars(_RTH, 30, base=999.0))
        df = load_intraday(
            "SPY", "1m", source="auto", cache_dir=croot, massive_cache_dir=mroot, rth_only=False
        )
        assert (df["close"] == 111.0).all()  # Massive store won

    def test_auto_falls_back_to_uw(self, tmp_path):
        mroot = tmp_path / "massive"  # empty
        croot = tmp_path / "uw"
        _write_uw(croot, "SPY", "5m", _bars(_RTH, 10, base=222.0))
        df = load_intraday(
            "SPY", "5m", source="auto", cache_dir=croot, massive_cache_dir=mroot, rth_only=False
        )
        assert (df["close"] == 222.0).all()

    def test_massive_only_raises_when_absent(self, tmp_path):
        with pytest.raises(IntradayUnavailableError, match="no Massive intraday store"):
            load_intraday("SPY", "1m", source="massive", massive_cache_dir=tmp_path / "none")

    def test_uw_only_ignores_massive_store(self, tmp_path):
        mroot = tmp_path / "massive"
        croot = tmp_path / "uw"
        _write_massive(mroot, "SPY", "1m", 2026, 4, _bars(_RTH, 5))
        with pytest.raises(IntradayUnavailableError, match="no intraday cache"):
            load_intraday("SPY", "1m", source="uw", cache_dir=croot, massive_cache_dir=mroot)

    def test_bad_source_raises(self, tmp_path):
        with pytest.raises(ValueError, match="source must be"):
            load_intraday("SPY", "1m", source="polygon")


class TestIndexTicker:
    def test_ispx_served_from_massive(self, tmp_path):
        mroot = tmp_path / "massive"
        _write_massive(mroot, "I:SPX", "1m", 2026, 4, _bars(_RTH, 20, base=5300.0))
        df = load_intraday("I:SPX", "1m", source="auto", massive_cache_dir=mroot, rth_only=False)
        assert len(df) == 20 and (df["close"] == 5300.0).all()

    def test_index_on_uw_path_raises(self, tmp_path):
        with pytest.raises(IntradayUnavailableError, match="not available on the UW path"):
            load_intraday("SPX", "5m", source="uw", cache_dir=tmp_path)


class TestMultiMonthStore:
    def test_concat_and_dedup_across_months(self, tmp_path):
        mroot = tmp_path / "massive"
        _write_massive(mroot, "SPY", "1m", 2026, 4, _bars("2026-04-30 14:30:00", 5, base=10.0))
        # Next month overlaps the last bar's timestamp with a different value.
        nxt = _bars("2026-04-30 14:34:00", 5, base=20.0)  # 14:34 overlaps prior's last bar
        _write_massive(mroot, "SPY", "1m", 2026, 5, nxt)
        store = load_massive_store("SPY", "1m", mroot)
        assert store["timestamp"].is_monotonic_increasing
        assert int(store["timestamp"].duplicated().sum()) == 0  # dedup collapsed the overlap

    def test_missing_store_returns_none(self, tmp_path):
        assert load_massive_store("NOPE", "1m", tmp_path) is None
