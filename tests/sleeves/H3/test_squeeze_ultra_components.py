"""Squeeze-Ultra component math vs hand-computed vectors (PR-SYS-SQUEEZE-043).

The pre-registered formula's three components and the weighted composition,
pinned against hand-computed values — including the spec's boundary note
(release + full trend = exactly 70, which does NOT cross ``>``) and the
clip where compression and a recent release overlap.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.sleeves.H3.squeeze_ultra.features import (
    compute_features,
    entry_zone,
    release_decay,
    squeeze_context,
    trend_alignment,
)
from optionsr.sleeves.H3.squeeze_ultra.primary_model import compose_score


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


# --- release_decay -----------------------------------------------------------
def test_release_decay_hand_vector() -> None:
    # Drop to 0 from 3 with positive histogram at index 3: 1.0 then -0.1/day,
    # reaching 0.0 exactly at day 10 (index 13) and staying 0 after.
    st = _series([2, 2, 3] + [0] * 15)
    hist = _series([1.0] * 18)
    out = release_decay(st, hist)
    expected = [0.0, 0.0, 0.0] + [1.0, 0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1] + [0.0] * 5
    assert out.tolist() == pytest.approx(expected, abs=1e-12)


def test_release_decay_requires_drop_from_two_or_more() -> None:
    # 1 -> 0 is not a release (the ladder must drop from >= 2).
    st = _series([3, 2, 1, 0, 0, 0])
    hist = _series([1.0] * 6)
    assert release_decay(st, hist).tolist() == [0.0] * 6


def test_release_decay_requires_positive_histogram() -> None:
    st = _series([3, 3, 0, 0])
    bearish = _series([1.0, 1.0, -0.5, 1.0])
    assert release_decay(st, bearish).tolist() == [0.0] * 4
    # NaN histogram (warmup) never registers a release either.
    nan_hist = _series([np.nan] * 4)
    assert release_decay(st, nan_hist).tolist() == [0.0] * 4


def test_release_decay_restarts_on_a_new_release() -> None:
    # Release at index 1, then a new squeeze (2) and a second release at
    # index 5 restart the decay at 1.0.
    st = _series([3, 0, 0, 2, 2, 0, 0])
    hist = _series([1.0] * 7)
    out = release_decay(st, hist)
    assert out.tolist() == pytest.approx([0.0, 1.0, 0.9, 0.8, 0.7, 1.0, 0.9], abs=1e-12)


# --- squeeze_context ---------------------------------------------------------
def test_squeeze_context_compression_ladder() -> None:
    st = _series([0, 1, 2, 3])
    hist = _series([0.0] * 4)
    out = squeeze_context(st, hist)
    assert out.tolist() == pytest.approx([0.0, 0.25 / 3, 0.5 / 3, 0.25], abs=1e-12)


def test_squeeze_context_clips_overlap_to_one() -> None:
    # Release at index 1 (1.0), then a fresh type-3 squeeze at index 2 while
    # the decay is still 0.9: 0.25 + 0.9 = 1.15 clips to 1.0.
    st = _series([2, 0, 3])
    hist = _series([1.0, 1.0, 1.0])
    out = squeeze_context(st, hist)
    assert out.tolist() == pytest.approx([0.5 / 3, 1.0, 1.0], abs=1e-12)


# --- trend_alignment ---------------------------------------------------------
def test_trend_alignment_mapping() -> None:
    bull = pd.Series([1, 1, 0, 0], dtype="int64")
    rising = pd.Series([1, 0, 1, 0], dtype="int64")
    out = trend_alignment(bull, rising)
    assert out.tolist() == [1.0, 0.5, 0.0, 0.0]


# --- entry_zone --------------------------------------------------------------
def test_entry_zone_hand_vector() -> None:
    close = _series([100.0, 103.0, 101.0, 100.0, 100.0])
    ema13 = _series([100.0, 100.0, 100.0, 100.0, 100.0])
    atr14 = _series([2.0, 2.0, 2.0, np.nan, 0.0])
    out = entry_zone(close, ema13, atr14)
    # |Δ|=0 -> 1.0; |Δ|=3=1.5*ATR -> 0.0; |Δ|=1 -> 1 - 1/3; NaN/zero ATR -> 0.
    assert out.tolist() == pytest.approx([1.0, 0.0, 1.0 - 1.0 / 3.0, 0.0, 0.0], abs=1e-12)


# --- composition -------------------------------------------------------------
def test_compose_score_weights_and_boundary() -> None:
    feats = pd.DataFrame(
        {
            "squeeze_context": [1.0, 1.0, 0.25, 1.0],
            "trend_alignment": [1.0, 1.0, 0.5, 1.0],
            "entry_zone": [0.0, 0.1, 0.5, 1.0],
        }
    )
    score = compose_score(feats)
    assert score.tolist() == pytest.approx([70.0, 73.0, 40.0, 100.0], abs=1e-12)
    # The spec's pre-registered boundary: a fresh release with full trend
    # credit but zero entry-zone credit is EXACTLY 70 and does not cross ">".
    assert not bool(score.iloc[0] > 70.0)


# --- integration on engineered release bars ----------------------------------
def _release_bars() -> pd.DataFrame:
    """Deterministic compression -> bullish release -> ride-the-zone bars.

    60 uptrend bars (the stack forms), 40 tight compression bars (the squeeze
    ladder engages), one +3.5 jump bar (squeeze_type drops >=2 -> 0 with
    histogram > 0 — a bullish release), then 14 bars choreographed to ride
    just above EMA8 (alignment holds while the close converges to the zone).
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, hi: float, lo: float) -> None:
        closes.append(c)
        highs.append(hi)
        lows.append(lo)

    for i in range(60):
        c = 100 + 0.3 * i
        add(c, c + 0.15, c - 0.15)
    for i in range(40):
        c = 118 + (0.04 if i % 2 else -0.04)
        add(c, c + 0.08, c - 0.08)
    add(121.5, 121.7, 117.9)  # the release bar
    alpha8 = 2.0 / 9.0
    e8 = closes[0]
    for c in closes[1:]:
        e8 = e8 + alpha8 * (c - e8)
    for _ in range(14):
        nxt = round(e8 + 0.30, 4)
        add(nxt, nxt + 0.6, nxt - 0.6)
        e8 = e8 + alpha8 * (nxt - e8)

    close = np.array(closes)
    idx = pd.date_range("2023-01-02", periods=len(closes), freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": np.array(highs),
            "low": np.array(lows),
            "close": close,
            "volume": 1e6,
        }
    )


def test_engineered_release_produces_the_documented_pattern() -> None:
    bars = _release_bars()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    # The compression segment engages the ladder and the jump releases it.
    assert (feats["squeeze_type"].iloc[80:100] >= 2).any()
    release_day = feats.index[feats["release_decay"] == 1.0]
    assert len(release_day) == 1 and int(release_day[0]) == 100

    # Release day scores EXACTLY 70 (zone credit 0 at the jump) — no cross.
    assert feats["system_score"].iloc[100] == pytest.approx(70.0, abs=1e-9)

    # The four ride-the-zone sessions after the release cross 70 (decay still
    # fresh + full trend + growing zone credit), then the decay wins.
    crossing = feats.index[feats["system_score"] > 70.0].tolist()
    assert crossing == [101, 102, 103, 104]

    # Every component stays in [0, 1] everywhere.
    for col in ("squeeze_context", "trend_alignment", "entry_zone", "release_decay"):
        assert float(feats[col].min()) >= 0.0
        assert float(feats[col].max()) <= 1.0
    assert float(feats["system_score"].max()) <= 100.0
