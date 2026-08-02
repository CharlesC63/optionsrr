"""TrueMomentum component math vs hand-computed vectors + the operative reference.

The bubble components encode the OPERATIVE ThinkScript
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` section 11, lines
1339-1366 — it outranks slide prose): low-anchored zone membership
(:1347-1348), OVERLAPPING pullback bands with ``>= 95`` inclusive and
``< 100`` (:1351-1352 — a score of exactly 95 is in BOTH bands), and the
``cond and !cond[1]`` edge gate (:1355-1356 — a bubble prints only on the
FIRST bar of its condition). Pinned here against hand-computed vectors, the
MANDATORY constructive-reachability fixture, and a DIRECTLY-TRANSCRIBED
reference implementation of the original predicates over the demanding
900-bar fixture — the encoding's new-bubble day-set must equal the
original's exactly. A score that cannot reach its own grid is the #154
threshold-70 bug reborn; the reachability test makes it impossible.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos._primitives import atr
from optionsr.indicators.tos.true_momentum_score import TrueMomentumScore
from optionsr.sleeves.H3.true_momentum.features import (
    bull_pullback,
    buy_bubble,
    compute_features,
    first_bar,
    max_bull_pullback,
    near_zone,
)
from optionsr.sleeves.H3.true_momentum.primary_model import compose_score
from tests.sleeves.H3.test_true_momentum_truncation import _deterministic_ohlcv


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


# --- band conditions (:1351-1352) --------------------------------------------
def test_max_bull_pullback_bound_is_inclusive_95() -> None:
    ts = _series([94.999, 95.0, 100.0, 110.0, 74.0, -95.0])
    in_zone = _series([1.0] * 6)
    out = max_bull_pullback(ts, in_zone)
    # :1351 "totalScore >= 95" — INCLUSIVE (the slide-prose "> 95" label is
    # contradicted by the operative code).
    assert out.tolist() == [0.0, 1.0, 1.0, 1.0, 0.0, 0.0]


def test_bull_pullback_band_is_75_inclusive_to_100_exclusive() -> None:
    ts = _series([74.999, 75.0, 90.0, 95.0, 99.999, 100.0, 110.0])
    in_zone = _series([1.0] * 7)
    out = bull_pullback(ts, in_zone)
    # :1352 ">= 75 and < 100" — the slide-prose "75-94" label is contradicted
    # by the operative code's "< 100".
    assert out.tolist() == [0.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0]


def test_score_95_is_in_both_bands() -> None:
    # The operative bands OVERLAP (:1351-1352): exactly 95, in both zones,
    # satisfies MaxBullPullback AND BullPullback. (The old encoding's
    # slide-derived "neither band" gap at 95 is dead.)
    ts = _series([95.0])
    assert max_bull_pullback(ts, _series([1.0])).tolist() == [1.0]
    assert bull_pullback(ts, _series([1.0])).tolist() == [1.0]


def test_band_conditions_require_their_zone() -> None:
    ts = _series([100.0, 90.0])
    assert max_bull_pullback(ts, _series([0.0, 0.0])).tolist() == [0.0, 0.0]
    assert bull_pullback(ts, _series([0.0, 0.0])).tolist() == [0.0, 0.0]


def test_nan_score_satisfies_no_band() -> None:
    ts = pd.Series([np.nan, 100.0])
    zone = _series([1.0, 1.0])
    assert max_bull_pullback(ts, zone).tolist() == [0.0, 1.0]
    assert bull_pullback(pd.Series([np.nan, 90.0]), zone).tolist() == [0.0, 1.0]


# --- zone membership (:1347-1348, LOW-anchored) ------------------------------
def test_near_zone_is_low_anchored_033_atr_band() -> None:
    low = _series([100.0, 100.65, 100.67, 99.35])
    ema10 = _series([100.0, 100.0, 100.0, 100.0])
    atr14 = _series([2.0, 2.0, 2.0, 2.0])
    out = near_zone(low, ema10, atr14, 0.33)
    # :1347 "AbsValue(low - EMA10) <= atrVal * 0.33": half-width 0.66,
    # boundary inclusive, symmetric (pinned at safe margins to avoid
    # binary-representation artifacts): dist 0 -> in; 0.65 -> in; 0.67 ->
    # out; -0.65 -> in.
    assert out.tolist() == [1.0, 1.0, 0.0, 1.0]


def test_near_zone_045_band_and_low_not_close() -> None:
    # The anchor is the bar's LOW (:1348) — a close far outside the band with
    # the low inside is IN the zone (and vice versa the membership ignores
    # close entirely; the function never sees it).
    low = _series([99.11, 99.09])
    ema20 = _series([100.0, 100.0])
    atr14 = _series([2.0, 2.0])
    out = near_zone(low, ema20, atr14, 0.45)
    # Half-width 0.45 * 2.0 = 0.90: dist 0.89 -> in; 0.91 -> out.
    assert out.tolist() == [1.0, 0.0]


def test_near_zone_nan_compares_false_and_zero_atr_is_literal() -> None:
    # NaN ATR / NaN EMA (warmup) satisfy nothing (ThinkScript's undefined
    # compares false). A zero ATR follows the operative literal "<=": only an
    # exact low == ema tag is in the zone (degenerate flat-bar case).
    low = _series([100.0, 100.0, 100.0, 100.1])
    ema = pd.Series([100.0, np.nan, 100.0, 100.0])
    atr14 = pd.Series([np.nan, 2.0, 0.0, 0.0])
    out = near_zone(low, ema, atr14, 0.33)
    assert out.tolist() == [0.0, 0.0, 1.0, 0.0]


# --- edge gate (:1355-1356) --------------------------------------------------
def test_first_bar_fires_only_on_the_condition_edge() -> None:
    cond = _series([0.0, 1.0, 1.0, 0.0, 1.0, 1.0])
    # "cond and !cond[1]": continuation bars print nothing; each new run
    # fires exactly once.
    assert first_bar(cond).tolist() == [0.0, 1.0, 0.0, 0.0, 1.0, 0.0]


def test_first_bar_can_fire_on_the_first_row() -> None:
    # ThinkScript's undefined history reads false — a condition true on the
    # very first bar is a new bubble.
    assert first_bar(_series([1.0, 1.0, 0.0])).tolist() == [1.0, 0.0, 0.0]


def test_buy_bubble_is_the_or_of_the_two_new_bubbles() -> None:
    new_max = _series([0.0, 1.0, 0.0, 0.0])
    new_bull = _series([0.0, 0.0, 0.0, 1.0])
    # AddChartBubble prints for newMaxBullPB or newBullPB (:1368-1374) —
    # PER-BAND edges, OR'd after (edge(A)|edge(B), not edge(A|B)).
    assert buy_bubble(new_max, new_bull).tolist() == [0.0, 1.0, 0.0, 1.0]


# --- composition -------------------------------------------------------------
def test_compose_score_pays_only_on_new_bubble_days() -> None:
    feats = pd.DataFrame(
        {
            "buy_bubble": [1.0, 1.0, 0.0, 0.0],
            "total_score": [100.0, 80.0, 110.0, np.nan],
        }
    )
    score = compose_score(feats)
    # New-bubble days carry the deck's own composite; everything else is 0 —
    # including continuation days still inside the condition and NaN warmup
    # days.
    assert score.tolist() == [100.0, 80.0, 0.0, 0.0]


def test_bull_band_bubble_crosses_75() -> None:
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
    bars at the last close — the 10 EMA converges from below until the LOW
    enters the 0.33-ATR zone while the score still prints 100: the deck's
    textbook "Trend Buy", firing ONCE on the first in-zone bar (:1355).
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

    # The uptrend sustains the deck's Max Bull composite while the low is
    # still extended; the flat consolidation walks the low-to-EMA10 distance
    # down through 0.33 ATR — the MaxBullPullback condition holds for the
    # last nine sessions and the bubble fires ONCE, on its first bar,
    # scoring the full 100 (>= both pre-registered cells: the grid is
    # reachable).
    cond_days = feats.index[feats["max_bull_pullback"] == 1.0].tolist()
    assert cond_days == list(range(387, 396))
    bubble_days = feats.index[feats["buy_bubble"] == 1.0].tolist()
    assert bubble_days == [387]
    assert feats.loc[387, "system_score"] == 100.0
    assert feats.loc[387, "system_score"] >= 95.0

    # Continuation days (the condition still true, no NEW bubble) score 0 —
    # the operative edge gate (:1355-1356).
    continuation = feats.loc[(feats["max_bull_pullback"] == 1.0) & (feats.index != 387)]
    assert len(continuation) == 8
    assert set(continuation["system_score"].tolist()) == {0.0}
    assert set(continuation["buy_bubble"].tolist()) == {0.0}

    # Before the zone converges the SAME Max-Bull-score days are out of zone
    # and score 0 — out-of-zone extension never triggers.
    extended = feats.loc[(feats["total_score"] >= 95.0) & (feats["max_bull_pullback"] == 0.0)]
    assert len(extended) > 0
    assert set(extended["system_score"].tolist()) == {0.0}

    # Every non-bubble day scores exactly 0; realized values stay within the
    # twin's construction range.
    assert set(feats.loc[feats["buy_bubble"] == 0.0, "system_score"]) == {0.0}
    assert float(feats["system_score"].max()) <= 110.0
    assert float(feats["total_score"].max()) <= 110.0
    for col in ("buy_bubble", "max_bull_pullback", "bull_pullback", "near10_bull", "near20_bull"):
        assert set(np.unique(feats[col])) <= {0.0, 1.0}


# --- the original-predicate reference (fidelity oracle) ----------------------
def _original_reference_new_bubbles(bars: pd.DataFrame) -> pd.Series:
    """DIRECT transcription of ORIGINALS_thinkscript.md:1341-1356 (bull side).

    Deliberately written from the operative ThinkScript, NOT from the
    encoding's helpers — an independent oracle for the predicate shapes
    (the twin supplies totalScore/EMA10/EMA20 exactly as the study's own
    upper block does)::

        input ATRLength = 14; input ATRMult10 = 0.33; input ATRMult20 = 0.45;
        def atrVal = ATR(length = ATRLength);
        def near10_bull = AbsValue(low - EMA10) <= atrVal * ATRMult10;
        def near20_bull = AbsValue(low - EMA20) <= atrVal * ATRMult20;
        def MaxBullPullback = totalScore >= 95 and near10_bull;
        def BullPullback    = totalScore >= 75 and totalScore < 100 and near20_bull;
        def newMaxBullPB    = MaxBullPullback and !MaxBullPullback[1];
        def newBullPB       = BullPullback    and !BullPullback[1];
    """
    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])
    meta = TrueMomentumScore().compute(df).metadata
    ts = meta["total_score"].astype(float)
    ema10 = meta["ma_ema10"].astype(float)
    ema20 = meta["ma_ema20"].astype(float)
    atr_val = atr(df["high"], df["close"], df["low"], 14).astype(float)

    near10_bull = ((df["low"] - ema10).abs() <= atr_val * 0.33).fillna(False)
    near20_bull = ((df["low"] - ema20).abs() <= atr_val * 0.45).fillna(False)
    max_bull_pb = (ts >= 95) & near10_bull
    bull_pb = (ts >= 75) & (ts < 100) & near20_bull
    new_max = max_bull_pb & ~max_bull_pb.shift(1, fill_value=False)
    new_bull = bull_pb & ~bull_pb.shift(1, fill_value=False)
    return new_max | new_bull


def test_encoding_day_set_equals_the_original_reference() -> None:
    """The encoding's new-bubble day-set == the original's, bar for bar.

    Run over the demanding 900-bar deterministic fixture (two uptrend/
    pullback episodes, a drawdown, chop — the truncation suite's frame): the
    adversarial review measured 7 original new-bubble days there against the
    pre-fix encoding's 10 level-trigger days; the fixed encoding must match
    the original exactly.
    """
    bars = _deterministic_ohlcv()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    ref = _original_reference_new_bubbles(bars)
    ref_days = list(np.flatnonzero(ref.to_numpy()))
    enc_days = feats.index[feats["buy_bubble"] == 1.0].tolist()
    assert (
        enc_days == ref_days
    ), f"encoding new-bubble days {enc_days} != original reference {ref_days}"

    # Pinned anatomy (regression guard): 29 condition-days collapse to 7
    # new-bubble days under the operative edge gate — 2 Max-Bull-band
    # episodes, 5 Bull-band episodes.
    assert ref_days == [387, 553, 764, 796, 827, 858, 890]
    assert int(feats["max_bull_pullback"].sum()) == 18
    assert int(feats["bull_pullback"].sum()) == 11
    either = (feats["max_bull_pullback"] == 1.0) | (feats["bull_pullback"] == 1.0)
    assert int(either.sum()) == 29
    assert feats.loc[feats["buy_bubble"] == 1.0, "system_score"].tolist() == [
        100.0,
        100.0,
        80.0,
        80.0,
        90.0,
        80.0,
        90.0,
    ]


def test_empty_bars_yield_empty_features() -> None:
    empty = pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    feats = compute_features(empty)
    assert len(feats) == 0
    assert list(feats.columns) == [
        "trade_date",
        "buy_bubble",
        "max_bull_pullback",
        "bull_pullback",
        "near10_bull",
        "near20_bull",
        "total_score",
    ]
