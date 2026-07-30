"""radar agent: row assembly, RS percentile, 52-week range, regime tag."""

from __future__ import annotations

from optionsr.dashboard.backend.agents.market_data import BarHistory
from optionsr.dashboard.backend.agents.radar import (
    build_rows,
    compute_pivot_proximity,
    compute_range_position,
    compute_regime_tag,
    compute_rs_percentiles,
)
from optionsr.dashboard.models.cards import IvCard, TechnicalCard
from optionsr.indicators.tos import QuantPivots
from tests.dashboard.conftest import make_ohlcv


def _history(ticker: str, *, seed: int, trend: float, n: int = 300) -> BarHistory:
    return BarHistory(
        ticker=ticker,
        frame=make_ohlcv(n, seed=seed, trend=trend),
        source="massive:adjusted",
    )


def test_rs_percentile_orders_by_strength() -> None:
    histories = {
        "SPY": _history("SPY", seed=1, trend=10.0),
        "STRONG": _history("STRONG", seed=2, trend=40.0),
        "WEAK": _history("WEAK", seed=3, trend=-20.0),
    }
    rs = compute_rs_percentiles(histories, benchmark="SPY")
    assert set(rs) == {"SPY", "STRONG", "WEAK"}
    assert all(0.0 <= v <= 100.0 for v in rs.values())
    assert rs["STRONG"] > rs["SPY"] > rs["WEAK"]


def test_rs_percentile_empty_without_benchmark() -> None:
    histories = {"AAA": _history("AAA", seed=2, trend=10.0)}
    assert compute_rs_percentiles(histories, benchmark="SPY") == {}


def test_rs_percentile_excludes_stale_and_truncates_fresh() -> None:
    spy = _history("SPY", seed=1, trend=10.0)
    bench_last = spy.frame.index[-1]
    # STALE: last bar ~3 months before the benchmark's -> excluded.
    stale = BarHistory(
        ticker="STALE",
        frame=_history("X", seed=2, trend=10.0).frame.iloc[:-60],
        source="massive:adjusted",
    )
    # FRESH: extends past the benchmark -> truncated to the benchmark's last bar.
    fresh = BarHistory(
        ticker="FRESH",
        frame=make_ohlcv(330, seed=3, trend=40.0),
        source="massive_lake:raw",
    )
    assert fresh.frame.index[-1] > bench_last
    rs = compute_rs_percentiles({"SPY": spy, "STALE": stale, "FRESH": fresh}, benchmark="SPY")
    assert "STALE" not in rs
    assert {"SPY", "FRESH"} <= set(rs)


def test_range_position_bounds() -> None:
    up = make_ohlcv(300, seed=5, trend=30.0)
    down = make_ohlcv(300, seed=6, trend=-30.0)
    up_pos = compute_range_position(up)
    down_pos = compute_range_position(down)
    assert up_pos is not None and 0.0 <= up_pos <= 100.0
    assert down_pos is not None and 0.0 <= down_pos <= 100.0
    assert up_pos > 80.0  # uptrend closes near the top of its channel
    assert down_pos < 20.0
    assert compute_range_position(up.iloc[:10]) is None  # < MIN_RANGE_BARS


def test_pivot_proximity_pins_to_indicator_levels() -> None:
    frame = make_ohlcv(300, seed=5, trend=30.0)  # 300 bdays ~ 60 ISO weeks > warmup
    prox = compute_pivot_proximity(frame)
    assert prox is not None
    result = QuantPivots().compute(frame)
    close = float(frame["close"].iloc[-1])
    levels = [float(result.metadata[key].iloc[-1]) for key in ("h1", "h2", "l1", "l2")]
    nearest = min(levels, key=lambda level: abs(close - level))
    assert prox == round((close - nearest) / close, 4)
    # Signed ratio, not a bucket: within (-1, 1) and non-integral in general.
    assert -1.0 < prox < 1.0


def test_pivot_proximity_none_on_warmup_and_bad_index() -> None:
    # 90 business days ~ 18 ISO weeks < the ~31 completed weeks the levels need.
    assert compute_pivot_proximity(make_ohlcv(90, seed=5)) is None
    # QuantPivots needs a DatetimeIndex to resample daily bars into weeks.
    assert compute_pivot_proximity(make_ohlcv(300, seed=5).reset_index(drop=True)) is None


def test_regime_tags() -> None:
    assert compute_regime_tag(make_ohlcv(300, seed=7, trend=40.0)) == "bull"
    assert compute_regime_tag(make_ohlcv(300, seed=8, trend=-40.0)) == "bear"
    assert compute_regime_tag(make_ohlcv(100, seed=9)) == "unknown"  # < 200 bars


def test_build_rows_full_and_no_data() -> None:
    universe = ["AAA", "SPY", "ZZZ"]
    histories = {
        "AAA": _history("AAA", seed=2, trend=25.0),
        "SPY": _history("SPY", seed=1, trend=10.0),
    }
    technicals = {
        "AAA": TechnicalCard(
            squeeze_type=2,
            squeeze_label="mid",
            ideal_squeeze=True,
            tm_score=88.0,
            tm_label="Bull",
            raf_stage="aim_long",
            channel_pct_21=88.44,
        ),
        "SPY": TechnicalCard(),
    }
    ivs = {"AAA": IvCard(iv_rank_1y=61.0, iv_pctile_1y=72.0)}
    rows = {r.ticker: r for r in build_rows(universe, histories, technicals, ivs, benchmark="SPY")}
    assert set(rows) == set(universe)

    aaa = rows["AAA"]
    assert aaa.no_data is False
    assert aaa.squeeze_type == 2 and aaa.ideal_squeeze is True
    assert aaa.tm_score == 88.0 and aaa.tm_label == "Bull"
    assert aaa.iv_rank_1y == 61.0 and aaa.iv_pctile_1y == 72.0
    assert aaa.rs_pctile is not None and aaa.range_52w_pct is not None
    assert aaa.raf_stage == "aim_long"
    assert aaa.channel_pct_21 == 88.4  # rounded to 1dp on the row
    assert aaa.pivot_prox_week is not None  # 300-bar history clears the WEEK warmup
    assert aaa.regime in {"bull", "bear", "mixed", "unknown"}
    assert aaa.last_bar is not None and aaa.close is not None

    zzz = rows["ZZZ"]
    assert zzz.no_data is True
    assert zzz.close is None and zzz.squeeze_type is None and zzz.rs_pctile is None
    assert zzz.raf_stage is None and zzz.channel_pct_21 is None and zzz.pivot_prox_week is None
