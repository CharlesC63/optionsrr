"""TrueMomentum component math vs hand-computed vectors (encoding, 2026-08-01).

The deck-literal bubble components (score tier, entry zone, Buy bubble) and
the conjunctive composition, pinned against hand-computed values — including
the deck-literal ``total_score == 95`` band gap (the deck prints "75-94" and
"> 95"; exactly 95 is in neither) — plus the MANDATORY reachability test: a
constructive fixture encoding a textbook Trend-Buy setup (Max Bull score
holding through a flat consolidation that lets the close converge into the
0.33-ATR zone around the 10 EMA) MUST cross the top grid cell (95). A score
that cannot reach its own grid is the #154 threshold-70 bug reborn; this
test makes it impossible.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H3.true_momentum.features import (
    buy_bubble,
    compute_features,
    score_tier,
    zone_credit,
)
from optionsr.sleeves.H3.true_momentum.primary_model import compose_score


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


# --- score_tier --------------------------------------------------------------
def test_score_tier_bands_and_the_deck_literal_95_gap() -> None:
    ts = _series([74.999, 75.0, 90.0, 94.999, 95.0, 95.001, 100.0, 110.0, -80.0, 0.0])
    out = score_tier(ts)
    # 75 inclusive (slide 94 ">= 75"); 95 EXCLUSIVE both ways — the deck
    # prints "75-94" and "> 95", so exactly 95 is in NEITHER band.
    assert out.tolist() == [0.0, 1.0, 1.0, 1.0, 0.0, 2.0, 2.0, 2.0, 0.0, 0.0]


def test_score_tier_nan_earns_no_tier() -> None:
    out = score_tier(pd.Series([np.nan, 100.0]))
    assert out.tolist() == [0.0, 2.0]


# --- zone_credit -------------------------------------------------------------
def test_zone_credit_tier2_is_the_033_atr_band_around_ema10() -> None:
    close = _series([100.0, 100.65, 100.67, 100.0])
    ema10 = _series([100.0, 100.0, 100.0, 100.0])
    ema20 = _series([99.0, 99.0, 99.0, 99.0])
    atr14 = _series([2.0, 2.0, 2.0, 2.0])
    tier = _series([2.0, 2.0, 2.0, 0.0])
    out = zone_credit(close, ema10, ema20, atr14, tier)
    # Band half-width 0.33 * 2.0 = 0.66 (boundary inclusive in the code;
    # pinned at safe margins to avoid binary-representation artifacts):
    # dist 0 -> in; dist 0.65 -> in; dist 0.67 -> out; tier 0 -> no credit
    # regardless of distance.
    assert out.tolist() == [1.0, 1.0, 0.0, 0.0]


def test_zone_credit_tier1_is_the_045_atr_band_around_ema20() -> None:
    close = _series([99.0, 99.89, 99.92, 100.0])
    ema10 = _series([102.0, 102.0, 102.0, 102.0])
    ema20 = _series([99.0, 99.0, 99.0, 99.0])
    atr14 = _series([2.0, 2.0, 2.0, 2.0])
    tier = _series([1.0, 1.0, 1.0, 1.0])
    out = zone_credit(close, ema10, ema20, atr14, tier)
    # Band half-width 0.45 * 2.0 = 0.90 (boundary inclusive in the code;
    # pinned at safe margins): dist 0 -> in; dist 0.89 -> in; dist 0.92 ->
    # out; dist 1.0 -> out. Tier 1 measures against the 20 EMA, never the
    # 10 EMA.
    assert out.tolist() == [1.0, 1.0, 0.0, 0.0]


def test_zone_credit_zero_without_a_scale() -> None:
    close = _series([100.0, 100.0])
    ema = _series([100.0, 100.0])
    tier = _series([2.0, 2.0])
    # NaN ATR (warmup) and zero ATR both earn 0 even at zero distance.
    assert zone_credit(close, ema, ema, pd.Series([np.nan, 0.0]), tier).tolist() == [0.0, 0.0]


# --- buy_bubble --------------------------------------------------------------
def test_buy_bubble_is_tier_and_zone() -> None:
    tier = _series([0.0, 1.0, 2.0, 2.0])
    zone = _series([1.0, 1.0, 0.0, 1.0])
    assert buy_bubble(tier, zone).tolist() == [0.0, 1.0, 0.0, 1.0]


# --- composition -------------------------------------------------------------
def test_compose_score_is_the_deck_literal_conjunction() -> None:
    feats = pd.DataFrame(
        {
            "buy_bubble": [1.0, 1.0, 0.0, 0.0],
            "total_score": [100.0, 80.0, 110.0, np.nan],
        }
    )
    score = compose_score(feats)
    # Bubble days carry the deck's own composite; everything else is 0 —
    # including a Max Bull day OUT of the zone (the bubble prints in the
    # zone or not at all, slides 94/96) and NaN warmup days.
    assert score.tolist() == [100.0, 80.0, 0.0, 0.0]


def test_bull_band_bubble_crosses_75_but_never_95() -> None:
    feats = pd.DataFrame({"buy_bubble": [1.0], "total_score": [90.0]})
    score = compose_score(feats)
    assert bool(score.iloc[0] >= 75.0)
    assert not bool(score.iloc[0] >= 95.0)


# --- the constructive textbook fixture (the MANDATORY reachability test) ----
def _textbook_bars() -> pd.DataFrame:
    """Decline -> base -> strong uptrend -> flat consolidation into the zone.

    120 bars gentle decline and 60 bars basing (the HiLo/TM cross events
    arm), 200 bars strong uptrend (the full composite reaches Max Bull:
    tm_part 35 + hilo 20 + ma_grid 35 + atr 5 + macd 5 = 100), then 16 flat
    bars at the last close — the 10 EMA converges from below and the close
    enters the 0.33-ATR zone while the score still prints 100: the deck's
    textbook "Trend Buy" (slide 94).
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, hi: float, lo: float) -> None:
        closes.append(c)
        highs.append(hi)
        lows.append(lo)

    for i in range(120):
        c = 130 * (0.999**i)
        add(c, c * 1.003, c * 0.997)
    base = closes[-1]
    for i in range(60):
        c = base * (1 + 0.002 * np.sin(i / 3))
        add(c, c * 1.003, c * 0.997)
    start = closes[-1]
    for i in range(200):
        c = start * (1.004**i)
        add(c, c * 1.002, c * 0.998)
    level = closes[-1]
    for _ in range(16):
        add(level, level * 1.002, level * 0.998)

    close = np.array(closes)
    idx = pd.date_range("2022-01-03", periods=len(closes), freq="B")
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


def test_textbook_trend_buy_reaches_the_grid() -> None:
    """REACHABILITY (mandatory): the textbook setup crosses BOTH grid cells."""
    bars = _textbook_bars()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    # The uptrend sustains the deck's Max Bull composite (tier 2) while the
    # close is still extended; the flat consolidation walks the distance to
    # the 10 EMA down through 0.33 ATR — the bubble fires on the last four
    # sessions, each scoring the full 100.
    bubble_days = feats.index[feats["buy_bubble"] == 1.0].tolist()
    assert bubble_days == [392, 393, 394, 395]
    fired = feats.loc[feats["buy_bubble"] == 1.0, "system_score"]
    assert fired.tolist() == [100.0, 100.0, 100.0, 100.0]
    # >= both pre-registered cells (75 and 95) — the grid is reachable.
    assert bool((fired >= 95.0).all())

    # Before the zone converges the SAME Max Bull days score 0 — out-of-zone
    # extension never triggers (the deck: the bubble prints in the zone).
    extended = feats.loc[(feats["score_tier"] == 2.0) & (feats["buy_bubble"] == 0.0)]
    assert len(extended) > 0
    assert set(extended["system_score"].tolist()) == {0.0}

    # Every non-bubble day scores exactly 0; realized scores stay within the
    # twin's construction range.
    assert set(feats.loc[feats["buy_bubble"] == 0.0, "system_score"]) == {0.0}
    assert float(feats["system_score"].max()) <= 110.0
    assert float(feats["total_score"].max()) <= 110.0
    for col in ("buy_bubble", "zone_credit"):
        assert set(np.unique(feats[col])) <= {0.0, 1.0}
    assert set(np.unique(feats["score_tier"])) <= {0.0, 1.0, 2.0}


def test_empty_bars_yield_empty_features() -> None:
    empty = pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    feats = compute_features(empty)
    assert len(feats) == 0
    assert list(feats.columns) == [
        "trade_date",
        "buy_bubble",
        "score_tier",
        "zone_credit",
        "total_score",
        "zone_dist_atr",
    ]
