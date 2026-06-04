"""Tests for the causal Harmonic Patterns rebuild (``tsp.harmonic_patterns``).

The local lake has no ``$SPX`` 5-min data, so the staged BEAR Three-Drives golden
(Entry 7597.27 · SL 7599.64 · AD/XA 1.754 · R:R 4.42 · T1 7586.80 · T2 7580.33 ·
T4 7569.86) is reproduced **constructively**: ``_zigzag_ohlcv`` builds a synthetic
frame whose swing pivots realise the pattern at chosen prices, and the rebuild is
asserted to recover entry/SL/targets/ratio within a documented tolerance. The
XABCD detector is exercised on hand-solved Gartley / Bat / Butterfly / Crab
fixtures, and every sub-part is checked for truncation invariance (causality).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tsp._common import causal_pivots
from optionsr.indicators.tsp.harmonic_patterns import PATTERN_CODE, HarmonicPatterns

GAP = 7
START = 6
EPS = 0.02
TAIL = 7


def _zigzag_ohlcv(
    anchors: list[tuple[float, str]],
    *,
    gap: int = GAP,
    start: int = START,
    eps: float = EPS,
    tail: int = TAIL,
    lead_delta: float = 15.0,
    tail_delta: float = 15.0,
) -> tuple[pd.DataFrame, list[int]]:
    """Build an OHLCV frame whose ONLY causal pivots are the given anchors.

    ``anchors`` is an alternating list of ``(price, 'H'|'L')``. Pivot ``i`` sits at
    bar ``start + i*gap``; the price path is piecewise-linear through the anchors
    (with a rising/falling lead-in and tail), ``high = path + eps`` / ``low = path
    - eps`` except at an ``H`` anchor (``high = price``) / ``L`` anchor
    (``low = price``). Steep segments (slope >> eps) guarantee each turn is the
    sole local extreme, so ``causal_pivots(5, 1)`` recovers exactly these anchors.
    Returns ``(df, pivot_bars)``.
    """
    n_anchor = len(anchors)
    pivot_bars = [start + i * gap for i in range(n_anchor)]
    n = pivot_bars[-1] + tail + 1

    path = np.empty(n, dtype=float)
    # Lead-in: rise to a first 'H', fall to a first 'L'.
    first_price, first_kind = anchors[0]
    lead_price = first_price - lead_delta if first_kind == "H" else first_price + lead_delta
    for t in range(start + 1):
        path[t] = lead_price + (first_price - lead_price) * (t / start)
    # Between anchors.
    for i in range(n_anchor - 1):
        b0, b1 = pivot_bars[i], pivot_bars[i + 1]
        p0, p1 = anchors[i][0], anchors[i + 1][0]
        for t in range(b0, b1 + 1):
            path[t] = p0 + (p1 - p0) * ((t - b0) / (b1 - b0))
    # Tail: continue away from the last anchor.
    last_price, last_kind = anchors[-1]
    tail_target = last_price - tail_delta if last_kind == "H" else last_price + tail_delta
    last_bar = pivot_bars[-1]
    for t in range(last_bar, n):
        path[t] = last_price + (tail_target - last_price) * ((t - last_bar) / (n - 1 - last_bar))

    high = path + eps
    low = path - eps
    for (price, kind), bar in zip(anchors, pivot_bars, strict=True):
        if kind == "H":
            high[bar] = price
        else:
            low[bar] = price

    idx = pd.date_range("2026-01-01", periods=n, freq="D")
    df = pd.DataFrame(
        {
            "open": path,
            "high": high,
            "low": low,
            "close": path,
            "volume": np.full(n, 1_000_000.0),
        },
        index=idx,
    )
    return df, pivot_bars


def _assert_pivots(
    df: pd.DataFrame, anchors: list[tuple[float, str]], pivot_bars: list[int]
) -> None:
    """Sanity: the fixture yields EXACTLY the intended alternating pivots."""
    ev = causal_pivots(df["high"], df["low"], left=5, right=1)
    exp_high = [b for (p, k), b in zip(anchors, pivot_bars, strict=True) if k == "H"]
    exp_low = [b for (p, k), b in zip(anchors, pivot_bars, strict=True) if k == "L"]
    assert ev.high_bar.tolist() == exp_high, (ev.high_bar.tolist(), exp_high)
    assert ev.low_bar.tolist() == exp_low, (ev.low_bar.tolist(), exp_low)


class TestThreeDrivesGolden:
    def test_bear_three_drives_reproduces_staged_golden(self) -> None:
        # X(H)=7569.86, A(L)=7554.23 -> AD/XA=1.754; B(H)=7585, C(L)=7575,
        # D(H)=7597.27. Reproduces Entry/SL/T1/T2/T4 + ratio + R:R.
        anchors = [
            (7569.86, "H"),
            (7554.23, "L"),
            (7585.00, "H"),
            (7575.00, "L"),
            (7597.27, "H"),
        ]
        df, pivot_bars = _zigzag_ohlcv(anchors)
        _assert_pivots(df, anchors, pivot_bars)

        res = HarmonicPatterns().compute(df)
        last = df.index[-1]
        assert res.values.loc[last] == PATTERN_CODE["Three Drives"]
        m = res.metadata
        assert m["pattern_dir"].loc[last] == -1.0  # bear
        assert m["entry"].loc[last] == pytest.approx(7597.27, abs=0.01)
        assert m["sl"].loc[last] == pytest.approx(7599.64, abs=0.05)
        assert m["t1"].loc[last] == pytest.approx(7586.80, abs=0.05)
        assert m["t2"].loc[last] == pytest.approx(7580.33, abs=0.05)
        assert m["t4"].loc[last] == pytest.approx(7569.86, abs=0.05)
        # T3 documented-approximate: golden 7575.94 vs canonical 0.786 -> 7575.73.
        assert m["t3"].loc[last] == pytest.approx(7575.73, abs=0.25)
        assert m["ad_xa_ratio"].loc[last] == pytest.approx(1.754, abs=0.01)
        assert m["rr"].loc[last] == pytest.approx(4.42, abs=0.05)

    def test_bull_three_drives_detected(self) -> None:
        # Descending drive lows X(L) > B(L) > D(L); A,C interleaved highs.
        anchors = [
            (100.0, "L"),
            (112.0, "H"),
            (92.0, "L"),
            (104.0, "H"),
            (84.0, "L"),
        ]
        df, pivot_bars = _zigzag_ohlcv(anchors)
        _assert_pivots(df, anchors, pivot_bars)
        res = HarmonicPatterns().compute(df)
        last = df.index[-1]
        assert res.values.loc[last] == PATTERN_CODE["Three Drives"]
        assert res.metadata["pattern_dir"].loc[last] == 1.0  # bull
        assert res.metadata["entry"].loc[last] == pytest.approx(84.0, abs=0.01)


class TestXabcdDetection:
    """Hand-solved XABCD fixtures (conventional AD/XA = |A-D|/|X-A|)."""

    def _detect(self, anchors: list[tuple[float, str]]) -> tuple[float, dict]:
        df, pivot_bars = _zigzag_ohlcv(anchors)
        _assert_pivots(df, anchors, pivot_bars)
        res = HarmonicPatterns().compute(df)
        last = df.index[-1]
        return float(res.values.loc[last]), res.metadata

    def test_bullish_gartley(self) -> None:
        # XA=10; AB/XA=0.618; BC/AB=0.5; AD/XA=0.786; CD/BC=1.544.
        anchors = [(100.0, "L"), (110.0, "H"), (103.82, "L"), (106.91, "H"), (102.14, "L")]
        code, m = self._detect(anchors)
        assert code == PATTERN_CODE["Gartley"]
        last = m["pattern_dir"].index[-1]
        assert m["pattern_dir"].loc[last] == 1.0
        assert m["ad_xa_ratio"].loc[last] == pytest.approx(0.786, abs=0.01)

    def test_bullish_bat(self) -> None:
        # AB/XA=0.45; AD/XA=0.886; BC/AB=0.778; CD/BC=2.245.
        anchors = [(100.0, "L"), (110.0, "H"), (105.5, "L"), (109.0, "H"), (101.14, "L")]
        code, m = self._detect(anchors)
        assert code == PATTERN_CODE["Bat"]
        last = m["ad_xa_ratio"].index[-1]
        assert m["ad_xa_ratio"].loc[last] == pytest.approx(0.886, abs=0.01)

    def test_bullish_butterfly(self) -> None:
        # AB/XA=0.786; AD/XA=1.41 (extension past X); CD/BC=2.588.
        anchors = [(100.0, "L"), (110.0, "H"), (102.14, "L"), (106.07, "H"), (95.90, "L")]
        code, m = self._detect(anchors)
        assert code == PATTERN_CODE["Butterfly"]

    def test_bullish_crab(self) -> None:
        # AB/XA=0.5; AD/XA=1.618 (deep extension); CD/BC in band.
        anchors = [(100.0, "L"), (110.0, "H"), (105.0, "L"), (109.6, "H"), (93.82, "L")]
        code, m = self._detect(anchors)
        assert code == PATTERN_CODE["Crab"]


class TestCausality:
    def test_pattern_published_only_from_confirmation_bar(self) -> None:
        anchors = [
            (7569.86, "H"),
            (7554.23, "L"),
            (7585.00, "H"),
            (7575.00, "L"),
            (7597.27, "H"),
        ]
        df, pivot_bars = _zigzag_ohlcv(anchors)
        res = HarmonicPatterns().compute(df)
        d_bar = pivot_bars[-1]
        codes = res.values.to_numpy()
        # Nothing before the D confirmation bar (d_bar + pivot_right=1).
        assert (codes[: d_bar + 1] == 0).all()
        assert codes[d_bar + 1] == PATTERN_CODE["Three Drives"]
        # Latched forward unchanged.
        assert (codes[d_bar + 1 :] == PATTERN_CODE["Three Drives"]).all()

    def test_truncation_invariance_all_subparts(self) -> None:
        # Random alternating zigzag; every sub-part at t must be identical whether
        # computed on df[:t+1] or the full frame (no look-ahead).
        rng = np.random.default_rng(20260604)
        n = 360
        close = 100 + np.cumsum(rng.normal(0, 1.2, n))
        high = close + rng.uniform(0.4, 1.8, n)
        low = close - rng.uniform(0.4, 1.8, n)
        df = pd.DataFrame(
            {
                "open": close,
                "high": high,
                "low": low,
                "close": close,
                "volume": rng.integers(8e5, 3e6, n).astype(float),
            },
            index=pd.date_range("2025-01-01", periods=n, freq="D"),
        )
        full = HarmonicPatterns().compute(df)
        full_parts = {"pattern_code": full.values, **full.metadata}
        for t in (200, 280, 330, 359):
            ts = df.index[t]
            trunc = HarmonicPatterns().compute(df.iloc[: t + 1])
            trunc_parts = {"pattern_code": trunc.values, **trunc.metadata}
            for name, series in full_parts.items():
                fv = series.loc[ts]
                tv = trunc_parts[name].loc[ts]
                if pd.isna(fv) and pd.isna(tv):
                    continue
                assert not (pd.isna(fv) ^ pd.isna(tv)), f"{name}@{t}: NaN mismatch"
                assert float(fv) == pytest.approx(float(tv), abs=1e-9), f"{name}@{t} look-ahead"


def test_no_arg_constructible_on_900_bar_daily_frame() -> None:
    rng = np.random.default_rng(7)
    n = 900
    close = 100 + np.cumsum(rng.normal(0, 1.0, n))
    df = pd.DataFrame(
        {
            "open": close,
            "high": close + rng.uniform(0.3, 1.6, n),
            "low": close - rng.uniform(0.3, 1.6, n),
            "close": close,
            "volume": rng.integers(8e5, 3e6, n).astype(float),
        },
        index=pd.date_range("2021-01-01", periods=n, freq="B"),
    )
    res = HarmonicPatterns().compute(df)
    assert res.values.name == "pattern_code"
    # 12 numeric sub-parts: pattern_code + 11 projection fields.
    assert len(res.metadata) == 12
    assert "pattern_code" in res.metadata and "ad_xa_ratio" in res.metadata
