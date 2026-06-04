"""Tests for the clean-room causal Gann Swing (``tsp.gann_swing``).

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 5
(Swing Type 2-Bar / Outside Bar Logic Continuation; documented golden swing-line
value 7553.650 on ``$SPX`` 5-minute).

DATA REALITY: the 7553.650 figure is an intraday ``$SPX`` 5-minute value that is
NOT reproducible from the local data lake (SPY only). It is preserved as a
DOCUMENTED reference in the module docstring. The tests below are CONSTRUCTIVE:
a hand-built zig-zag whose turns are known by construction pins the formula
exactly, and a synthetic OHLCV frame proves truncation-invariance.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tsp.gann_swing import GannSwing, GannSwingParams


def _ohlcv(
    highs: tuple[float, ...] | list[float], lows: tuple[float, ...] | list[float]
) -> pd.DataFrame:
    """Build a minimal OHLCV frame with a daily DatetimeIndex.

    ``open``/``close`` are filled from the lows so the frame is valid OHLCV; the
    Gann swing depends only on ``high``/``low``.
    """
    n = len(highs)
    return pd.DataFrame(
        {
            "open": lows,
            "high": highs,
            "low": lows,
            "close": lows,
            "volume": [1.0] * n,
        },
        index=pd.date_range("2024-01-01", periods=n, freq="D"),
    )


class TestGroundTruthDefaults:
    def test_default_params_are_two_bar_continuation(self) -> None:
        p = GannSwingParams()
        assert p.swing_bars == 2
        assert p.outside_bar_logic == "continuation"

    def test_no_arg_constructible(self) -> None:
        # The package truncation suite constructs bar indicators with Cls().
        ind = GannSwing()
        assert ind.name == "Gann Swing"
        assert ind.params.swing_bars == 2


class TestZigZagGolden:
    """Hand-built zig-zag with KNOWN turns; exact-checked sub-parts.

    Bars (high, low) — designed so a 2-bar Gann swing turns at bars 2, 5, 8::

        i:  H   L
        0: 10   9
        1:  9   8   (lower low)
        2:  8   7   (lower low) -> 2 consecutive LL -> turn DOWN at bar 2
        3:  7   6   (lower low; down continues)
        4:  8   7   (higher high vs bar 3)
        5:  9   8   (higher high vs bar 4) -> 2 consecutive HH -> turn UP at bar 5
        6: 10   9   (higher high; up continues)
        7:  9   8   (lower low vs bar 6)
        8:  8   7   (lower low vs bar 7) -> 2 consecutive LL -> turn DOWN at bar 8
    """

    HIGHS = (10.0, 9.0, 8.0, 7.0, 8.0, 9.0, 10.0, 9.0, 8.0)
    LOWS = (9.0, 8.0, 7.0, 6.0, 7.0, 8.0, 9.0, 8.0, 7.0)

    def _result(self) -> object:
        return GannSwing().compute(_ohlcv(self.HIGHS, self.LOWS))

    def test_direction_flips_on_correct_bars(self) -> None:
        r = self._result()
        # +1 seeded; DOWN from bar 2; UP from bar 5; DOWN from bar 8.
        assert r.metadata["swing_direction"].tolist() == [
            1.0,
            1.0,
            -1.0,
            -1.0,
            -1.0,
            1.0,
            1.0,
            1.0,
            -1.0,
        ]

    def test_turn_markers_on_correct_bars(self) -> None:
        r = self._result()
        assert r.metadata["swing_turn_down"].tolist() == [
            0.0,
            0.0,
            1.0,
            0.0,
            0.0,
            0.0,
            0.0,
            0.0,
            1.0,
        ]
        assert r.metadata["swing_turn_up"].tolist() == [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]

    def test_swing_line_tracks_active_extreme(self) -> None:
        r = self._result()
        # Up: swing high level. Down: swing low level. A turn UP starts a fresh
        # up-leg whose high seeds at the turn bar's high (9 at bar 5 -> 10 at 6).
        assert r.values.tolist() == [10.0, 10.0, 7.0, 6.0, 6.0, 9.0, 10.0, 10.0, 7.0]
        # primary values mirror the swing_line metadata series exactly.
        assert r.values.tolist() == r.metadata["swing_line"].tolist()

    def test_swing_high_and_low_levels(self) -> None:
        r = self._result()
        assert r.metadata["swing_high_level"].tolist() == [
            10.0,
            10.0,
            10.0,
            10.0,
            10.0,
            9.0,
            10.0,
            10.0,
            10.0,
        ]
        assert r.metadata["swing_low_level"].tolist() == [
            9.0,
            9.0,
            7.0,
            6.0,
            6.0,
            6.0,
            6.0,
            6.0,
            7.0,
        ]

    def test_bars_since_turn_counts_correctly(self) -> None:
        r = self._result()
        # 0 on every turn bar (and at the seed bar 0); +1 per bar between turns.
        assert r.metadata["bars_since_turn"].tolist() == [
            0.0,
            1.0,
            0.0,
            1.0,
            2.0,
            0.0,
            1.0,
            2.0,
            0.0,
        ]

    def test_params_recorded(self) -> None:
        r = self._result()
        assert r.params["swing_bars"] == 2
        assert r.params["outside_bar_logic"] == "continuation"
        assert "causal_deviation" in r.params


class TestOutsideBarLogic:
    """An outside bar that ALSO completes a 2-bar higher-high run.

    The market is in a DOWN swing; bar 4 is an outside bar
    (``high[4] > high[3]`` AND ``low[4] < low[3]``) whose contrary leg completes a
    2-bar higher-high run over bars 3,4. Under ``'continuation'`` this must NOT
    flip the swing; under ``'reversal'`` it does.

        i:  H   L
        0: 20  15
        1: 19  14   (lower low)
        2: 18  13   (lower low) -> turn DOWN at bar 2
        3: 19  14   (higher high vs bar 2; NOT outside)
        4: 20  12   (higher high vs bar 3 AND lower low vs bar 3 -> OUTSIDE;
                      bars 3,4 form a 2-bar higher-high run)
        5: 19  11   (lower low; down continues)
        6: 18  10   (lower low)
    """

    HIGHS = (20.0, 19.0, 18.0, 19.0, 20.0, 19.0, 18.0)
    LOWS = (15.0, 14.0, 13.0, 14.0, 12.0, 11.0, 10.0)

    def test_bar4_is_an_outside_bar(self) -> None:
        # Sanity: confirm the fixture genuinely contains the engulfing bar.
        assert self.HIGHS[4] > self.HIGHS[3]
        assert self.LOWS[4] < self.LOWS[3]

    def test_continuation_does_not_flip_on_outside_bar(self) -> None:
        r = GannSwing(GannSwingParams(swing_bars=2, outside_bar_logic="continuation")).compute(
            _ohlcv(self.HIGHS, self.LOWS)
        )
        # Stays DOWN through bar 4 (no spurious up-turn) and beyond.
        assert r.metadata["swing_direction"].tolist() == [1.0, 1.0, -1.0, -1.0, -1.0, -1.0, -1.0]
        assert r.metadata["swing_turn_up"].tolist() == [0.0] * 7
        # Swing line keeps tracking the descending low through the outside bar.
        assert r.values.tolist() == [20.0, 20.0, 13.0, 13.0, 12.0, 11.0, 10.0]

    def test_reversal_flips_on_outside_bar(self) -> None:
        r = GannSwing(GannSwingParams(swing_bars=2, outside_bar_logic="reversal")).compute(
            _ohlcv(self.HIGHS, self.LOWS)
        )
        # Documented alternative: the outside bar's contrary leg completes the
        # up-turn at bar 4, which then immediately reverses down at bar 5.
        assert r.metadata["swing_direction"].tolist() == [1.0, 1.0, -1.0, -1.0, 1.0, -1.0, -1.0]
        assert r.metadata["swing_turn_up"].iloc[4] == 1.0


class TestGeneralSwingBars:
    def test_three_bar_needs_three_consecutive_lower_lows(self) -> None:
        # With swing_bars=3, two lower lows are NOT enough to flip; three are.
        # Start up; bars 1,2 are lower lows (insufficient), bar 3 completes 3 LL.
        highs = [10.0, 9.0, 8.0, 7.0, 6.0]
        lows = [9.0, 8.0, 7.0, 6.0, 5.0]
        r = GannSwing(GannSwingParams(swing_bars=3)).compute(_ohlcv(highs, lows))
        d = r.metadata["swing_direction"].tolist()
        # No flip at bar 2 (only 2 LL); flip DOWN first at bar 3 (3 LL: 1,2,3).
        assert d[2] == 1.0
        assert d[3] == -1.0
        assert r.metadata["swing_turn_down"].iloc[3] == 1.0


class TestTruncationInvariance:
    """Self-contained look-ahead gate: every sub-part is truncation-invariant.

    Build a ~480-bar synthetic OHLCV frame and assert that for several cut points
    ``t`` the value of every numeric sub-part computed on ``df[:t+1]`` equals the
    value at ``t`` computed on the full frame. Appending future bars can never
    change a past value if the indicator is causal.
    """

    SUBPARTS = (
        "swing_line",
        "swing_direction",
        "bars_since_turn",
        "swing_high_level",
        "swing_low_level",
        "swing_turn_up",
        "swing_turn_down",
    )

    @staticmethod
    def _synthetic(n: int = 480, seed: int = 7) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        # Random walk close with intrabar high/low spread; guarantees plenty of
        # zig-zag turns and several genuine outside bars.
        steps = rng.normal(0.0, 1.0, size=n).cumsum()
        base = 100.0 + steps
        spread = rng.uniform(0.5, 2.5, size=n)
        high = base + spread
        low = base - spread
        open_ = base + rng.uniform(-0.5, 0.5, size=n)
        close = base + rng.uniform(-0.5, 0.5, size=n)
        return pd.DataFrame(
            {
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": rng.uniform(1e3, 1e5, size=n),
            },
            index=pd.date_range("2022-01-03", periods=n, freq="B"),
        )

    def test_all_subparts_truncation_invariant(self) -> None:
        df = self._synthetic()
        full = GannSwing().compute(df)
        n = len(df)
        cut_points = [3, 17, 60, 121, 250, 333, n - 5, n - 1]

        for t in cut_points:
            trunc = GannSwing().compute(df.iloc[: t + 1])
            for key in self.SUBPARTS:
                full_val = full.metadata[key].iloc[t]
                trunc_val = trunc.metadata[key].iloc[t]
                assert np.allclose(full_val, trunc_val, equal_nan=True), (
                    f"sub-part {key!r} not truncation-invariant at t={t}: "
                    f"full={full_val} trunc={trunc_val}"
                )

    def test_full_prefix_series_match(self) -> None:
        # Stronger: the ENTIRE prefix series from a truncated compute equals the
        # corresponding head of the full-frame series, for every sub-part.
        df = self._synthetic(n=300, seed=11)
        full = GannSwing().compute(df)
        for t in (40, 150, 299):
            trunc = GannSwing().compute(df.iloc[: t + 1])
            for key in self.SUBPARTS:
                f = full.metadata[key].iloc[: t + 1].to_numpy()
                g = trunc.metadata[key].to_numpy()
                assert np.allclose(f, g, equal_nan=True), f"prefix mismatch in {key!r} at cut t={t}"


class TestGenericFrameRuns:
    def test_runs_on_900_bar_daily_frame(self) -> None:
        # Mirrors how the package-wide truncation suite exercises bar indicators.
        rng = np.random.default_rng(3)
        n = 900
        base = 50.0 + rng.normal(0.0, 0.5, size=n).cumsum()
        df = pd.DataFrame(
            {
                "open": base,
                "high": base + rng.uniform(0.1, 1.0, size=n),
                "low": base - rng.uniform(0.1, 1.0, size=n),
                "close": base,
                "volume": rng.uniform(1e3, 1e6, size=n),
            },
            index=pd.date_range("2020-01-01", periods=n, freq="D"),
        )
        r = GannSwing().compute(df)
        assert len(r.values) == n
        # Direction is always +/-1 (never NaN) after the seed.
        assert set(np.unique(r.metadata["swing_direction"].to_numpy())) <= {-1.0, 1.0}
        # Turn markers are strictly 0/1.
        for key in ("swing_turn_up", "swing_turn_down"):
            vals = set(np.unique(r.metadata[key].to_numpy()))
            assert vals <= {0.0, 1.0}
