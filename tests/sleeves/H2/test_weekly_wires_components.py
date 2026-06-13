"""Weekly-Wires score-component pins (PR-SYS-WIRES-046).

Hand-vector pins for the three pre-registered components plus the MANDATORY
reachability test from the handoff: a constructive fixture encoding a
textbook deck setup (above the weekly 21 EMA, first touch of an untested
weekly L2 within 0.3 ATR) MUST score >= 75 — above the top grid cell. A
score that cannot reach its own grid is the #154 threshold-70 bug reborn;
this test makes it impossible. The same fixture proves the three components
are simultaneously satisfiable on one bar (the #156 anti-correlation lesson).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.quant_pivots import QuantPivots
from optionsr.sleeves.H2.weekly_wires.features import (
    compute_features,
    first_test,
    level_proximity,
    level_touch,
    prior_period_tests,
    trend_qual,
)
from optionsr.sleeves.H2.weekly_wires.primary_model import compose_score


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


def test_trend_qual_mapping() -> None:
    close = _series([101.0, 99.0, 100.0])
    ema_w = _series([100.0, 100.0, 100.0])
    # Strictly above pays; below and exactly-at do not.
    assert trend_qual(close, ema_w).tolist() == [1.0, 0.0, 0.0]


def test_level_proximity_hand_vector() -> None:
    level = _series([100.0] * 6)
    atr14 = _series([2.0] * 6)
    lows = _series([100.0, 101.0, 102.0, 103.0, 99.6, 99.4])
    out = level_proximity(lows, level, atr14)
    # dist 0 -> 1.0; dist 1.0 (= ATR/2) -> 0.5; dist 2.0 (= ATR) -> 0.0; beyond -> 0.
    # 0.4 under the level (<= 0.25*ATR = 0.5) is still a test -> 1 - 0.4/2 = 0.8;
    # 0.6 under (> 0.25*ATR) is a BROKEN level -> 0.
    assert out.tolist() == pytest.approx([1.0, 0.5, 0.0, 0.0, 0.8, 0.0], abs=1e-12)


def test_level_proximity_zero_without_scale_or_level() -> None:
    lows = _series([100.0, 100.0, 100.0])
    level = pd.Series([100.0, 100.0, np.nan])
    atr14 = pd.Series([np.nan, 0.0, 2.0])
    # NaN ATR (warmup), zero ATR, and an unpublished (NaN) level all earn 0.
    assert level_proximity(lows, level, atr14).tolist() == [0.0, 0.0, 0.0]


def test_level_touch_predicate() -> None:
    level = pd.Series([100.0, 100.0, 100.0, 100.0, np.nan, 100.0])
    atr14 = pd.Series([2.0, 2.0, 2.0, np.nan, 2.0, 0.0])
    lows = _series([101.0, 101.1, 99.0, 100.0, 100.0, 100.0])
    out = level_touch(lows, level, atr14)
    # within 0.5*ATR = 1.0 inclusive; 1.1 away is no touch; under the level
    # still touches; NaN ATR / NaN level / zero ATR never touch.
    assert out.tolist() == [True, False, True, False, False, False]


def test_prior_period_tests_resets_each_period() -> None:
    touched = pd.Series([True, True, False, True, False, True])
    period_key = np.array([1, 1, 1, 2, 2, 2])
    out = prior_period_tests(touched, period_key)
    # Counts PRIOR touches within the period only; resets at the boundary.
    assert out.tolist() == [0.0, 1.0, 2.0, 0.0, 1.0, 1.0]


def test_first_test_ordinals() -> None:
    touched = pd.Series([True, True, True, False, True])
    prior = pd.Series([0.0, 1.0, 2.0, 0.0, np.nan])
    out = first_test(touched, prior)
    # 1.0 first touch, 0.5 second, 0 beyond; no touch -> 0 even when the
    # level is untested; NaN prior (no level) -> 0 through both paths.
    assert out.tolist() == [1.0, 0.5, 0.0, 0.0, 0.0]


def test_compose_score_weights_and_boundaries() -> None:
    features = pd.DataFrame(
        {
            "trend_qual": [0.0, 1.0, 0.5],
            "level_proximity": [1.0, 1.0, 0.5],
            "first_test": [1.0, 1.0, 0.5],
        }
    )
    score = compose_score(features)
    # Weights 0.30/0.45/0.25 x 100. A perfect level test WITHOUT the trend
    # qualifier sums to exactly 70 and does NOT cross ">" (the top grid
    # cell); half-credit everywhere is exactly 50 (the bottom cell), same
    # boundary semantics.
    assert score.tolist() == pytest.approx([70.0, 100.0, 50.0], abs=1e-12)
    assert not bool(score.iloc[0] > 70.0)
    assert not bool(score.iloc[2] > 50.0)


# --- the constructive textbook fixture (the MANDATORY reachability test) ----


def _textbook_bars() -> pd.DataFrame:
    """40 weeks of gentle uptrend + one crafted textbook test day.

    The crafted final bar opens a new ISO week (so its weekly L2 is known
    from that open + the 30 completed prior weeks — causal), holds above the
    weekly 21 EMA, and dips its session low to 0.25 * ATR above the weekly
    L2 published for that day: a first touch of an untested level within
    0.3 ATR — the deck's textbook setup.
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    for i in range(200):  # 40 ISO weeks of business days
        c = 100.0 + 0.12 * i
        closes.append(c)
        highs.append(c + 0.5)
        lows.append(c - 0.5)

    idx = pd.date_range("2023-01-02", periods=201, freq="B")

    def frame(
        n: int, last_low: float | None = None, last_high: float | None = None
    ) -> pd.DataFrame:
        close = np.array(closes[:n])
        high = np.array(highs[:n]) if last_high is None else np.r_[highs[: n - 1], last_high]
        low = np.array(lows[:n]) if last_low is None else np.r_[lows[: n - 1], last_low]
        return pd.DataFrame(
            {
                "trade_date": [d.date() for d in idx[:n]],
                "open": np.r_[close[0], close[:-1]],
                "high": high,
                "low": low,
                "close": close,
                "volume": 1e6,
            }
        )

    # Provisional final bar (low = open) just to read the crafted day's
    # published weekly L2 — the level depends on the week's open and the 30
    # completed prior weeks, never on the day's own low, so this is the same
    # information a trader has at the open.
    closes.append(closes[-1])  # crafted day closes flat at the trend top
    highs.append(closes[-1] + 0.5)
    provisional = frame(201, last_low=closes[-1])
    df = provisional[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in provisional["trade_date"]])
    l2 = QuantPivots().compute(df).metadata["l2"].iloc[-1]
    assert np.isfinite(l2), "fixture must have 30+ completed weeks so L2 is published"

    # Yesterday's ATR is the available scale at the open; the crafted dip
    # widens the day's true range, so dist/ATR(today) only shrinks below 0.25.
    from optionsr.indicators.tos._primitives import atr

    atr_prev = atr(df["high"][:-1], df["close"][:-1], df["low"][:-1], 14).iloc[-1]
    crafted_low = float(l2) + 0.25 * float(atr_prev)
    return frame(201, last_low=crafted_low)


def test_textbook_deck_setup_reaches_the_grid() -> None:
    """REACHABILITY (mandatory): the textbook setup scores >= 75 > max grid cell."""
    bars = _textbook_bars()
    features = compute_features(bars)
    score = compose_score(features)
    last = features.iloc[-1]

    # The three components are simultaneously satisfiable on ONE bar — the
    # #156 structural-anti-correlation lesson, asserted directly.
    assert last["trend_qual"] == 1.0
    assert last["level_proximity"] >= 0.7
    assert last["first_test"] == 1.0

    final_score = float(score.iloc[-1])
    assert final_score >= 75.0, (
        f"textbook deck setup scored {final_score:.2f} < 75 — the score cannot "
        "reach its own grid (the #154 threshold-70 bug reborn)"
    )
    assert final_score > 70.0  # crosses the top pre-registered cell

    # Bounded composition: every component in [0, 1], score in [0, 100].
    for col in ("trend_qual", "level_proximity", "first_test"):
        assert float(features[col].min()) >= 0.0
        assert float(features[col].max()) <= 1.0
    assert float(score.max()) <= 100.0
    assert float(score.min()) >= 0.0


def test_compute_features_empty_in_empty_out() -> None:
    out = compute_features(
        pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    )
    assert len(out) == 0
    assert list(out.columns) == [
        "trade_date",
        "trend_qual",
        "level_proximity",
        "first_test",
        "weekly_ema_21",
        "nearest_level",
        "prior_tests",
    ]
