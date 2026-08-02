"""Monster-MOMO component math vs hand vectors + the operative reference.

The trigger encodes the OPERATIVE ThinkScript
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` §4, lines 340-376 —
it outranks slide prose): ``BuyScan = buy`` (:374) with ``buy = PH <=
signalWindow and volume > VA and Diff >= 0`` (:361), composed as an
INDICATOR FUNCTION (the deck publishes no composite magnitude — see
``primary_model.py``). Pinned here against hand-computed vectors, the
MANDATORY constructive-reachability fixture, a DIRECTLY-TRANSCRIBED
reference implementation of the original bull-side predicates over the
demanding 900-bar fixture (the encoding's fired-day set must equal the
original's exactly), and twin-fidelity checks for every confirmation
column. A score that cannot reach its own threshold is the #154
threshold-70 bug reborn; the reachability test makes it impossible.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.indicators.tos.fib_pocket import FibPocket
from optionsr.indicators.tos.momentum_continuation import MomentumContinuation
from optionsr.indicators.tos.momentum_reversal import MomentumReversal
from optionsr.indicators.tos.mov_avg_exponential import (
    MovAvgExponential,
    MovAvgExponentialParams,
)
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H1.monster_momo.features import (
    EMA_ENTRY_LENGTH,
    EMA_TRAIL_LENGTH,
    FEATURE_COLUMNS,
    bars_since_last,
    compute_features,
)
from optionsr.sleeves.H1.monster_momo.primary_model import compose_score
from tests.sleeves.H1.test_monster_momo_truncation import _deterministic_ohlcv

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H1/monster_momo/spec.yaml"


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


# --- composition: the indicator function -------------------------------------
def test_compose_score_is_the_scan_indicator_function() -> None:
    feats = pd.DataFrame({"mc_buy": [1.0, 0.0, 1.0, 0.0]})
    score = compose_score(feats)
    # 1.0 on BuyScan days, 0.0 otherwise — no magnitude exists in the source
    # (LOCK-040 D6.1: inventing one would be an LLM-chosen formula).
    assert score.tolist() == [1.0, 0.0, 1.0, 0.0]
    assert score.notna().all()


def test_confirmation_features_never_move_the_score() -> None:
    # LOCK-034 D2: confirmation features are meta-labeler surface, never
    # triggers — the score is a function of mc_buy ALONE.
    feats = pd.DataFrame(
        {
            "mc_buy": [0.0, 0.0],
            "grey": [1.0, 0.0],
            "in_pocket_bull": [1.0, 1.0],
            "squeeze_type": [3.0, 3.0],
            "ema8_above_rising": [1.0, 1.0],
            "mr_signal": [1.0, -1.0],
        }
    )
    assert compose_score(feats).tolist() == [0.0, 0.0]


# --- bars_since_mc_buy (the slide-68 recency counter) ------------------------
def test_bars_since_last_hand_vector() -> None:
    out = bars_since_last(_series([0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0]))
    # NaN before the first flag; 0.0 ON a flag bar; +1 per bar after; a new
    # flag restarts the count. No window constant is applied here — the
    # slide-68 conjunction cutoff is OPERATOR-PENDING (spec header item 5).
    assert out.iloc[:2].isna().all()
    assert out.iloc[2:].tolist() == [0.0, 1.0, 2.0, 0.0, 1.0]


# --- the constructive breakout fixture (the MANDATORY reachability test) -----
def _breakout_bars() -> pd.DataFrame:
    """Flat low-vol base, then a final-bar up-jump on 100x volume.

    The jump pierces the 20-bar/2-sigma upper band (PH == 1 <= 5), lifts the
    MACD histogram non-negative, and the volume spike clears the 50-bar
    average — the operative ``buy`` conjunction (:361) on its textbook bar.
    """
    n = 60
    base = 100 + 0.3 * np.sin(np.arange(n) * 0.6)
    close = base.copy()
    close[-1] = close[-1] + 8.0
    volume = np.full(n, 1_000.0)
    volume[-1] = 100_000.0
    idx = pd.date_range("2022-01-03", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": close,
            "low": close,
            "close": close,
            "volume": volume,
        }
    )


def test_constructive_breakout_reaches_the_threshold() -> None:
    """REACHABILITY (mandatory): the textbook bar crosses the scalar threshold."""
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.trigger_threshold == 1.0 and spec.trigger_op == ">="

    bars = _breakout_bars()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    i = len(bars) - 1
    assert feats.loc[i, "mc_buy"] == 1.0
    assert feats.loc[i, "system_score"] == 1.0
    assert feats.loc[i, "system_score"] >= spec.trigger_threshold
    # The flat base never fires: the threshold day is the constructed bar.
    assert set(feats.loc[: i - 1, "system_score"]) == {0.0}
    # Composition point (the b7c2499 pattern): the same breakout bar closes
    # above a rising EMA8 — the operator-confirmed mechanical-entry
    # conjunction is observable on the feature surface (spec header item 6).
    assert feats.loc[i, "ema8_above_rising"] == 1.0
    assert feats.loc[i, "bars_since_mc_buy"] == 0.0


# --- the original-predicate reference (fidelity oracle) ----------------------
def _original_reference_buy_scan(bars: pd.DataFrame) -> pd.Series:
    """DIRECT transcription of ORIGINALS_thinkscript.md §4:350-374 (bull side).

    Deliberately written from the operative ThinkScript, NOT from the
    encoding's twin — an independent oracle for the scan shape::

        input signalWindow = 5;  input useVolume = yes;
        def sDev      = StDev(close, 20);            # population
        def ML        = Average(close, 20);
        def UpperBand = ML + 2.0 * sDev;
        def PH   = if high >= UpperBand then 1 else PH[1] + 1;
        def VA   = Average(volume, 50);
        def Value = ExpAverage(close, 12) - ExpAverage(close, 26);
        def Avg   = ExpAverage(Value, 9);
        def Diff  = Value - Avg;
        def buy  = PH <= signalWindow and volume > VA and Diff >= 0;
        plot BuyScan = buy;                          # :374
    """
    close = bars["close"].astype(float).reset_index(drop=True)
    high = bars["high"].astype(float).reset_index(drop=True)
    volume = bars["volume"].astype(float).reset_index(drop=True)
    n = len(close)

    sdev = close.rolling(20, min_periods=20).std(ddof=0)
    ml = close.rolling(20, min_periods=20).mean()
    upper = ml + 2.0 * sdev

    ph = np.empty(n, dtype=float)
    prev = 0.0
    for i in range(n):
        touched = bool(np.isfinite(upper.iloc[i]) and high.iloc[i] >= upper.iloc[i])
        ph[i] = 1.0 if touched else prev + 1.0
        prev = ph[i]

    va = volume.rolling(50, min_periods=50).mean()
    value = (
        close.ewm(span=12, adjust=False, min_periods=1).mean()
        - close.ewm(span=26, adjust=False, min_periods=1).mean()
    )
    avg = value.ewm(span=9, adjust=False, min_periods=1).mean()
    diff = value - avg

    buy = (ph <= 5.0) & (volume > va).fillna(False) & (diff >= 0.0).fillna(False)
    return pd.Series(buy.to_numpy(), dtype=bool)


def test_scan_day_set_equals_the_original_reference() -> None:
    """The encoding's fired-day set == the original's, bar for bar.

    Over the demanding 900-bar deterministic fixture (swing structure +
    pocket hold + two volume-spiked thrusts): the operative scan fires on
    every thrust day of both episodes — a LEVEL condition, deliberately NOT
    edge-gated (no edge gate exists in §4; contrast the TM bubble's
    cond-and-!cond[1]) — and nowhere else.
    """
    bars = _deterministic_ohlcv()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    ref = _original_reference_buy_scan(bars)
    ref_days = list(np.flatnonzero(ref.to_numpy()))
    enc_days = feats.index[feats["mc_buy"] == 1.0].tolist()
    assert enc_days == ref_days, f"encoding scan days {enc_days} != original {ref_days}"

    # Pinned anatomy (regression guard): the two 8-day thrusts, nothing else.
    assert ref_days == list(range(560, 568)) + list(range(720, 728))
    assert feats.loc[feats["system_score"] == 1.0].index.tolist() == ref_days
    assert set(np.unique(feats["system_score"])) == {0.0, 1.0}


# --- twin fidelity for every confirmation column -----------------------------
def test_feature_columns_match_the_twin_outputs() -> None:
    bars = _deterministic_ohlcv().iloc[:450].reset_index(drop=True)
    feats = compute_features(bars)

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    mc = MomentumContinuation().compute(df).metadata
    mr = MomentumReversal().compute(df)
    squeeze = SqueezeUltra().compute(df).metadata
    pocket = FibPocket().compute(df).metadata
    ema8 = MovAvgExponential(MovAvgExponentialParams(length=EMA_ENTRY_LENGTH)).compute(df).metadata
    ema21 = MovAvgExponential(MovAvgExponentialParams(length=EMA_TRAIL_LENGTH)).compute(df).metadata

    def close_to(col: str, twin: pd.Series) -> None:
        np.testing.assert_allclose(
            feats[col].to_numpy(),
            twin.astype(float).to_numpy(),
            equal_nan=True,
            err_msg=col,
        )

    close_to("mc_buy", mc["buy"])
    close_to("mc_sell", mc["sell"])
    close_to("mc_both_fired", mc["both_fired"])
    close_to("grey", mc["grey"])
    close_to("in_pocket_bull", pocket["in_pocket_bull"])
    close_to("close_in_pocket_bull", pocket["close_in_pocket_bull"])
    close_to("squeeze_type", squeeze["squeeze_type"])
    close_to("ema8_above_rising", ema8["above_rising"])
    close_to("close_above_ema21", ema21["above"])
    close_to("mr_signal", mr.values)
    close_to("ema8_gt_ema21", (ema8["ema"] > ema21["ema"]).astype(float))
    close_to("bars_since_mc_buy", bars_since_last(mc["buy"].astype(float)))


def test_deck_constants_are_the_published_values() -> None:
    # LOCK-040 D6.1: both EMA lengths are deck values, reproduced — 8 is the
    # operator-confirmed entry-filter constant (b7c2499 /
    # docs/sleeves/catalog.md:47, already the MovAvgExponential default);
    # 21 is the deck's trailing/exit EMA (slides 18-19, 67, 80).
    assert EMA_ENTRY_LENGTH == 8
    assert EMA_TRAIL_LENGTH == 21
    assert MovAvgExponentialParams().length == EMA_ENTRY_LENGTH


def test_empty_bars_yield_empty_features() -> None:
    empty = pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    feats = compute_features(empty)
    assert len(feats) == 0
    assert list(feats.columns) == ["trade_date", *FEATURE_COLUMNS]
