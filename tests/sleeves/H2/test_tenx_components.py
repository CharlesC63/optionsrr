"""tenx component math vs hand vectors + the operative reference.

The trigger encodes THE RULING (2026-08-02, verbatim — PROGRESS SESSION-26
addendum 11: "for 10x the triggers are the green bars for long and red bars
for short and the direction of the arrows from holb and lohb") under the
OPERATIVE ThinkScript (``docs/indicators/originals/ORIGINALS_thinkscript.md``
§6 "10x Bar" lines 410-442 and §7 "HOLB LOHB V2" lines 444-471 — they
outrank slide prose): the transition predicates are the studies' own alerts
(``long and !long[1]`` §6:436 / ``short and !short[1]`` §6:437) and the
arrow predicates are the §7 counters (buy §7:452 / sell §7:459), composed as
a SIGNED INDICATOR FUNCTION (the deck publishes no composite magnitude — see
``primary_model.py``). Pinned here against hand-computed vectors, the
MANDATORY constructive-reachability fixture (both polarities), a
DIRECTLY-TRANSCRIBED reference implementation of the §6 transition + §7
arrow predicates over the demanding 900-bar fixture (the encoding's
fired-day sets must equal the original's exactly, per polarity), and
twin-fidelity checks for every confirmation column. A score that cannot
reach its own threshold is the #154 threshold-70 bug reborn; the
reachability test makes it impossible.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.indicators.tos._primitives import adx as wilder_adx
from optionsr.indicators.tos._primitives import minus_di as wilder_minus_di
from optionsr.indicators.tos._primitives import plus_di as wilder_plus_di
from optionsr.indicators.tos.holb_lohb import HolbLohb
from optionsr.indicators.tos.ten_x_bars import TenXBars, TenXBarsParams
from optionsr.sleeves._spec import load_system_spec
from optionsr.sleeves.H2.tenx.features import (
    FEATURE_COLUMNS,
    bars_since_last,
    compute_features,
)
from optionsr.sleeves.H2.tenx.primary_model import compose_score
from tests.sleeves.H2.test_tenx_truncation import _deterministic_ohlcv

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SLEEVE_SPEC = _REPO_ROOT / "src/optionsr/sleeves/H2/tenx/spec.yaml"


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


# --- composition: the ruling's signed conjunction ----------------------------
def test_compose_score_is_the_ruling_conjunction() -> None:
    feats = pd.DataFrame(
        {
            #                trig+   veto    trig-   veto    none    NaN-dir
            "into_green": [1.0, 1.0, 0.0, 0.0, 0.0, 1.0],
            "into_red": [0.0, 0.0, 1.0, 1.0, 0.0, 0.0],
            "holb_dir": [1.0, -1.0, -1.0, 1.0, 1.0, np.nan],
        }
    )
    score = compose_score(feats)
    # +1 only on into-green WITH a standing buy arrow; -1 only on into-red
    # WITH a standing sell arrow; disagreement vetoes; NaN (no arrow yet)
    # fails closed to 0 — no magnitude exists in the source (LOCK-040 D6.1).
    assert score.tolist() == [1.0, 0.0, -1.0, 0.0, 0.0, 0.0]
    assert score.notna().all()


def test_confirmation_features_never_move_the_score() -> None:
    # LOCK-034 D2: confirmation features are meta-labeler surface, never
    # triggers — the score is a function of the transition + arrow-direction
    # columns ALONE. Standing color (tenx_long) without a transition does
    # NOT fire (s.79/82: "a chart with 20 green bars already is NOT a buy").
    feats = pd.DataFrame(
        {
            "into_green": [0.0, 0.0],
            "into_red": [0.0, 0.0],
            "holb_dir": [1.0, -1.0],
            "tenx_long": [1.0, 0.0],
            "tenx_short": [0.0, 1.0],
            "tenx_color": [1.0, -1.0],
            "pdot": [1.0, 1.0],
            "conviction_dot": [1.0, 1.0],
            "yellow_state": [0.0, 0.0],
        }
    )
    assert compose_score(feats).tolist() == [0.0, 0.0]


# --- bars_since_holb_arrow (the operator-pending recency counter) ------------
def test_bars_since_last_hand_vector() -> None:
    out = bars_since_last(_series([0.0, 0.0, 1.0, 0.0, 0.0, 1.0, 0.0]))
    # NaN before the first flag; 0.0 ON a flag bar; +1 per bar after; a new
    # flag restarts the count. No window constant is applied here — the
    # arrow-recency cutoff is OPERATOR-PENDING (spec header item 2).
    assert out.iloc[:2].isna().all()
    assert out.iloc[2:].tolist() == [0.0, 1.0, 2.0, 0.0, 1.0]


# --- the constructive fixture (the MANDATORY reachability test) --------------
def _v_bottom_bars(n: int = 80) -> pd.DataFrame:
    """Tight chop, decline to a fresh 21-bar low, V-rally on 100x volume.

    The decline closes below the LOHB of the chop's high bar (sell arrow at
    40) and turns the bars red (into-red at 41 -> the SHORT composite); the
    rally closes above the HOLB of the V-bottom bar (buy arrow at 60) and
    turns the bars green (into-green at 64 -> the LONG composite) — the
    ruling's conjunction on its textbook bars, both polarities.
    """
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    for i in range(40):  # tight chop
        add(100.0 * (1 + 0.0005 * np.sin(i / 1.5)), 1_000.0)
    for _ in range(20):  # decline to a fresh 21-bar low
        add(closes[-1] * 0.994, 1_000.0)
    while len(closes) < n:  # V-rally on 100x volume
        add(closes[-1] * 1.012, 100_000.0)

    close = np.array(closes[:n])
    vol = np.array(vols[:n])
    idx = pd.date_range("2022-01-03", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": close * 1.003,
            "low": close * 0.997,
            "close": close,
            "volume": vol,
        }
    )


def test_constructive_v_bottom_reaches_the_threshold() -> None:
    """REACHABILITY (mandatory): the textbook bars cross the scalar threshold."""
    spec = load_system_spec(_SLEEVE_SPEC)
    assert spec.trigger_threshold == 1.0 and spec.trigger_op == ">="

    bars = _v_bottom_bars()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    # LONG composite: buy arrow at 60 (close above the V-bottom's HOLB),
    # into-green at 64 -> the trigger day crosses the threshold.
    assert feats.loc[60, "holb_arrow"] == 1.0
    assert feats.loc[64, "into_green"] == 1.0
    assert feats.loc[64, "holb_dir"] == 1.0
    assert feats.loc[64, "system_score"] == 1.0
    assert feats.loc[64, "system_score"] >= spec.trigger_threshold
    # The conviction dot rides the trigger bar (100x volume thrust) as a D2
    # confirmation feature — observable, never required by the score.
    assert feats.loc[64, "pdot"] == 1.0
    assert feats.loc[64, "conviction_dot"] == 1.0
    assert feats.loc[64, "yellow_state"] == 0.0
    assert feats.loc[64, "bars_since_holb_arrow"] == 4.0

    # SHORT composite mirror in the same fixture: sell arrow at 40 (close
    # below the chop-high's LOHB), into-red at 41 -> score -1 (encoded per
    # the ruling; NOT selected by the v1 ">= 1" campaign threshold —
    # spec header item 4).
    assert feats.loc[40, "holb_arrow"] == -1.0
    assert feats.loc[41, "into_red"] == 1.0
    assert feats.loc[41, "system_score"] == -1.0

    # Exactly one +1 day and one -1 day; every other bar is 0 (standing
    # colors never re-fire — the transition semantics, s.79/82).
    assert feats.index[feats["system_score"] == 1.0].tolist() == [64]
    assert feats.index[feats["system_score"] == -1.0].tolist() == [41]


# --- the original-predicate reference (fidelity oracle) ----------------------
def _original_reference_composite(bars: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    """DIRECT transcription of §6:421-439 + §7:447-459 trigger predicates.

    Deliberately written from the operative ThinkScript, NOT from the
    encoding's feature module — an independent oracle for the composite
    shape. §6 (the color states and their alert transitions; DMI/ADX are
    the TOS built-ins, consumed via the layer's shared Wilder primitives —
    their fidelity is the indicator suite's pin)::

        def long  = DIp > DIm and ADX > ADXThreshold;          # :421
        def short = DIm > DIp and ADX > ADXThreshold;          # :422
        alert(... long and !long[1], "10x Green Alert" ...);   # :436
        alert(... short and !short[1], "10x Red Alert" ...);   # :437

    §7 (the recursive latches/counters; lookback = 21)::

        def lowBar = low == Lowest(low, lookback);
        def HOLB = if lowBar then high else HOLB[1];           # :450
        def closedAboveHOLB = if lowBar then 0
            else if close > HOLB then closedAboveHOLB[1]+1
            else closedAboveHOLB[1];                           # :451
        plot buy = closedAboveHOLB == 1 and closedAboveHOLB[1] == 0;  # :452
        (sell mirror :457-459)

    Composite per THE RULING: transition AND the most recent arrow's
    direction (same-bar arrows count; buy precedence on a both-fired bar,
    the twin's documented convention).

    Returns ``(long_days, short_days)`` boolean Series.
    """
    high = bars["high"].astype(float).reset_index(drop=True)
    low = bars["low"].astype(float).reset_index(drop=True)
    close = bars["close"].astype(float).reset_index(drop=True)
    n = len(close)

    # §6 color states over the shared Wilder built-ins (DMIlength=14,
    # ADXThreshold=20 — the input defaults, §6:414-415).
    adx = wilder_adx(high, close, low, 14).reset_index(drop=True)
    dip = wilder_plus_di(high, close, low, 14).reset_index(drop=True)
    dim = wilder_minus_di(high, close, low, 14).reset_index(drop=True)
    long_state = np.zeros(n, dtype=bool)
    short_state = np.zeros(n, dtype=bool)
    for i in range(n):
        if np.isfinite(adx.iloc[i]) and np.isfinite(dip.iloc[i]) and np.isfinite(dim.iloc[i]):
            long_state[i] = dip.iloc[i] > dim.iloc[i] and adx.iloc[i] > 20.0
            short_state[i] = dim.iloc[i] > dip.iloc[i] and adx.iloc[i] > 20.0

    into_green = np.zeros(n, dtype=bool)
    into_red = np.zeros(n, dtype=bool)
    for i in range(n):
        prev_long = long_state[i - 1] if i > 0 else False
        prev_short = short_state[i - 1] if i > 0 else False
        into_green[i] = long_state[i] and not prev_long
        into_red[i] = short_state[i] and not prev_short

    # §7 recursive latches/counters (lookback = 21, §7:447).
    lowest21 = low.rolling(21, min_periods=1).min()
    highest21 = high.rolling(21, min_periods=1).max()
    holb = np.nan
    lohb = np.nan
    above = 0.0
    below = 0.0
    buy = np.zeros(n, dtype=bool)
    sell = np.zeros(n, dtype=bool)
    for i in range(n):
        low_bar = low.iloc[i] == lowest21.iloc[i]
        high_bar = high.iloc[i] == highest21.iloc[i]
        holb = high.iloc[i] if low_bar else holb
        lohb = low.iloc[i] if high_bar else lohb
        prev_above, prev_below = above, below
        if low_bar:
            above = 0.0
        elif np.isfinite(holb) and close.iloc[i] > holb:
            above = prev_above + 1.0
        if high_bar:
            below = 0.0
        elif np.isfinite(lohb) and close.iloc[i] < lohb:
            below = prev_below + 1.0
        buy[i] = above == 1.0 and prev_above == 0.0
        sell[i] = below == 1.0 and prev_below == 0.0

    # The ruling's composite: most-recent-arrow direction (buy precedence on
    # a both-fired bar), carried forward, conjoined with the transition.
    direction = 0.0
    long_days = np.zeros(n, dtype=bool)
    short_days = np.zeros(n, dtype=bool)
    for i in range(n):
        if buy[i]:
            direction = 1.0
        elif sell[i]:
            direction = -1.0
        long_days[i] = into_green[i] and direction == 1.0
        short_days[i] = into_red[i] and direction == -1.0
    return pd.Series(long_days), pd.Series(short_days)


def test_composite_day_sets_equal_the_original_reference() -> None:
    """The encoding's fired-day sets == the original's, bar for bar, per polarity.

    Over the demanding 900-bar deterministic fixture (yellow chop, two
    V-rallies, a rollover, vetoed transitions, a same-bar arrow): the
    composite fires on exactly the transition-with-agreement bars — an EDGE
    condition by source (transitions, s.79/82 — contrast the monster_momo
    LEVEL scan) — and nowhere else.
    """
    bars = _deterministic_ohlcv()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    ref_long, ref_short = _original_reference_composite(bars)
    ref_long_days = list(np.flatnonzero(ref_long.to_numpy()))
    ref_short_days = list(np.flatnonzero(ref_short.to_numpy()))
    enc_long_days = feats.index[feats["system_score"] == 1.0].tolist()
    enc_short_days = feats.index[feats["system_score"] == -1.0].tolist()
    assert enc_long_days == ref_long_days, f"long days {enc_long_days} != {ref_long_days}"
    assert enc_short_days == ref_short_days, f"short days {enc_short_days} != {ref_short_days}"

    # Pinned anatomy (regression guard): the two rally transitions long, the
    # first-decline and same-bar-rollover transitions short, nothing else.
    assert ref_long_days == [205, 538]
    assert ref_short_days == [121, 420]
    assert set(np.unique(feats["system_score"])) == {-1.0, 0.0, 1.0}


# --- twin fidelity for every column ------------------------------------------
def test_feature_columns_match_the_twin_outputs() -> None:
    bars = _deterministic_ohlcv().iloc[:450].reset_index(drop=True)
    feats = compute_features(bars)

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    tenx = TenXBars().compute(df).metadata
    holb = HolbLohb().compute(df)

    def close_to(col: str, twin: pd.Series) -> None:
        np.testing.assert_allclose(
            feats[col].to_numpy(),
            twin.astype(float).to_numpy(),
            equal_nan=True,
            err_msg=col,
        )

    long_state = tenx["long"].astype(float)
    short_state = tenx["short"].astype(float)
    close_to("tenx_color", tenx["color"])
    close_to("tenx_long", long_state)
    close_to("tenx_short", short_state)
    close_to("yellow_state", (tenx["color"].astype(float) == 0.0).astype(float))
    close_to("pdot", tenx["pdot"])
    close_to("volume_pct", tenx["volume_pct"])
    close_to("adx", tenx["adx"])
    close_to(
        "conviction_dot",
        tenx["pdot"].astype(float) * ((long_state == 1.0) | (short_state == 1.0)).astype(float),
    )
    close_to("holb_arrow", holb.values.astype(float))
    close_to(
        "into_green",
        ((long_state == 1.0) & (long_state.shift(1).fillna(0.0) == 0.0)).astype(float),
    )
    close_to(
        "into_red",
        ((short_state == 1.0) & (short_state.shift(1).fillna(0.0) == 0.0)).astype(float),
    )
    close_to("holb_dir", holb.values.astype(float).replace(0.0, np.nan).ffill())
    close_to(
        "bars_since_holb_arrow",
        bars_since_last((holb.values.astype(float) != 0.0).astype(float)),
    )


def test_constants_are_the_operative_study_defaults() -> None:
    # LOCK-040 D6.1: every parameter is the operative twins' canonical DAILY
    # default (§6:414-417 + :427-429; §7:447), reproduced — the sleeve adds
    # NO constants of its own (features.py passes both twins their defaults).
    p = TenXBarsParams()
    assert p.dmi_length == 14
    assert p.adx_threshold == 20.0
    assert p.volume_averaging_length == 20
    assert p.volume_percent_threshold == 50.0  # the deck-pinned conviction dot
    assert p.show_volume_strength_on_yellow is False
    from optionsr.indicators.tos.holb_lohb import HolbLohbParams

    assert HolbLohbParams().lookback == 21


def test_empty_bars_yield_empty_features() -> None:
    empty = pd.DataFrame({c: [] for c in ("trade_date", "open", "high", "low", "close", "volume")})
    feats = compute_features(empty)
    assert len(feats) == 0
    assert list(feats.columns) == ["trade_date", *FEATURE_COLUMNS]
