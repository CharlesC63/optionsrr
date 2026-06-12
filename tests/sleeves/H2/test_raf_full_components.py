"""RAF-full component math vs hand-computed vectors (PR-SYS-RAF-047).

The pre-registered formula's three components and the weighted composition,
pinned against hand-computed values — including the MANDATORY reachability
test (the #156 lesson made law): the deck's own textbook extreme-exhaustion
setup MUST score above the largest grid cell, and its three components MUST
be simultaneously satisfiable on the SAME bar (they co-occur by construction
in the deck's own checklist).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.sleeves.H2.raf_full.features import (
    compute_features,
    exhaustion_sequence,
    no_squeeze,
    oscillator_depth,
)
from optionsr.sleeves.H2.raf_full.primary_model import compose_score


def _series(values: list[float]) -> pd.Series:
    return pd.Series(values, dtype=float)


def _int_series(values: list[int]) -> pd.Series:
    return pd.Series(values, dtype="int64")


# --- exhaustion_sequence ------------------------------------------------------
def test_ready_alone_pays_point_four_and_latches_five_sessions() -> None:
    # Ready (sc == 1) at index 1 latches through index 5 (a 5-session window
    # including the state day), then expires at index 6.
    sc = _series([0, 1, 0, 0, 0, 0, 0])
    none = _int_series([0] * 7)
    out = exhaustion_sequence(sc, none, none)
    assert out.tolist() == [0.0, 0.4, 0.4, 0.4, 0.4, 0.4, 0.0]


def test_ladder_stacks_ready_aim_arrow() -> None:
    # sc escalates 1 -> 2 (Ready then Aim, the original's SC==1 / SC>1), the
    # buy arrow (major_buy) lands at index 4: 0.4 -> 0.7 -> 1.0.
    sc = _series([1, 2, 2, 0, 0])
    arrow = _int_series([0, 0, 0, 0, 1])
    none = _int_series([0] * 5)
    out = exhaustion_sequence(sc, arrow, none)
    assert out.tolist() == [0.4, 0.7, 0.7, 0.7, 1.0]


def test_ready_four_sessions_before_the_arrow_still_counts() -> None:
    # The deck: "Aim will repeat while the pattern is intact". Ready+Aim at
    # indices 0-1, sc resets (a strong bounce pops the mid oscillator
    # positive), the arrow lands four sessions after the Ready — full credit.
    sc = _series([1, 2, 0, 0, 0])
    arrow = _int_series([0, 0, 0, 0, 1])
    none = _int_series([0] * 5)
    out = exhaustion_sequence(sc, arrow, none)
    assert out.iloc[4] == 1.0


def test_fire_plus_three_counts_as_the_arrow() -> None:
    sc = _series([1, 2, 2, 2, 2])
    fire = _int_series([0, 0, 3, 0, 0])
    none = _int_series([0] * 5)
    out = exhaustion_sequence(sc, none, fire)
    assert out.iloc[2] == 1.0


def test_arrow_without_ready_or_aim_pays_nothing() -> None:
    # A bare Fisher turn-up with no exhaustion count is not the deck's setup.
    sc = _series([0, 0, 0, 0, 0])
    arrow = _int_series([0, 0, 1, 0, 0])
    none = _int_series([0] * 5)
    out = exhaustion_sequence(sc, arrow, none)
    assert out.tolist() == [0.0] * 5


def test_sell_side_counts_pay_nothing_long_only_v1() -> None:
    # Negative sc (the sell-side Ready/Aim mirror) earns no long-side credit.
    sc = _series([-1, -2, -2, -2, -2])
    none = _int_series([0] * 5)
    out = exhaustion_sequence(sc, none, none)
    assert out.tolist() == [0.0] * 5


# --- oscillator_depth ---------------------------------------------------------
def test_oscillator_depth_hand_vector() -> None:
    f3 = _series([-1.0, -1.2, -1.8, -2.4, -3.0, np.nan, 0.5])
    out = oscillator_depth(f3)
    # 0 above -1.2; 0.5 exactly at -1.2; linear to 1.0 at -2.4; capped below;
    # NaN warmup earns nothing.
    assert out.tolist() == pytest.approx([0.0, 0.5, 0.75, 1.0, 1.0, 0.0, 0.0], abs=1e-12)


# --- no_squeeze ---------------------------------------------------------------
def test_no_squeeze_mapping_covers_both_deck_clauses() -> None:
    # "no squeeze" (established zero) and "a squeeze will just be ending"
    # (type > 0 yesterday, 0 today — index 4) are the same condition today.
    st = _series([0, 1, 2, 3, 0, 0])
    out = no_squeeze(st)
    assert out.tolist() == [1.0, 0.0, 0.0, 0.0, 1.0, 1.0]


# --- composition --------------------------------------------------------------
def test_compose_score_weights_and_boundary() -> None:
    feats = pd.DataFrame(
        {
            "exhaustion_sequence": [0.7, 1.0, 0.5, 1.0],
            "oscillator_depth": [0.5, 0.5, 0.5, 1.0],
            "no_squeeze": [1.0, 0.0, 0.5, 1.0],
        }
    )
    score = compose_score(feats)
    assert score.tolist() == pytest.approx([70.0, 65.0, 50.0, 100.0], abs=1e-12)
    # The spec's pre-registered boundary: Ready+Aim without the arrow at an
    # exactly-threshold oscillator with no squeeze is EXACTLY 70 — no cross.
    assert not bool(score.iloc[0] > 70.0)


# --- the MANDATORY reachability test (the #156 lesson, made law) --------------
def test_textbook_deck_setup_reaches_the_grid() -> None:
    """A constructive textbook fixture MUST score >= 75 (> max grid cell).

    The deck's extreme-exhaustion BUY checklist, encoded literally: a fresh
    Ready (sc 1) escalating to Aim (sc 2) with the buy arrow today, the
    oscillator at f3 = -2.0, and squeeze_type 0 throughout (extreme
    exhaustion comes with extreme — already expanded — volatility). A score
    that cannot reach its own grid is the threshold-70 bug reborn; this test
    makes it impossible.
    """
    sc = _series([0, 1, 1, 2, 2])
    major_buy = _int_series([0, 0, 0, 0, 1])  # the arrow, today
    fire = _int_series([0] * 5)
    f3 = _series([-1.0, -1.4, -1.7, -1.9, -2.0])
    squeeze_type = _series([0.0] * 5)

    feats = pd.DataFrame(
        {
            "exhaustion_sequence": exhaustion_sequence(sc, major_buy, fire),
            "oscillator_depth": oscillator_depth(f3),
            "no_squeeze": no_squeeze(squeeze_type),
        }
    )
    score = compose_score(feats)

    # The components are simultaneously satisfiable ON THE SAME BAR — they
    # co-occur by construction in the deck's own checklist (assert it, the
    # squeeze anti-correlation failure mode is structurally absent here).
    today = feats.iloc[-1]
    assert today["exhaustion_sequence"] == 1.0
    assert today["oscillator_depth"] == pytest.approx(0.5 + 0.5 * 0.8 / 1.2, abs=1e-12)
    assert today["no_squeeze"] == 1.0

    # 100 * (0.50*1.0 + 0.30*0.8333... + 0.20*1.0) = 95.0 >= 75 > grid max 70.
    assert score.iloc[-1] == pytest.approx(95.0, abs=1e-9)
    assert score.iloc[-1] >= 75.0


# --- integration on engineered exhaustion bars --------------------------------
def _exhaustion_bars() -> pd.DataFrame:
    """Deterministic uptrend -> capitulation -> bounce-counted exhaustion bars.

    40 uptrend bars (indicator warmup at the highs), then a hard persistent
    decline whose expanded ranges keep the squeeze off, interrupted by two
    2-bar bounces (each pops the fast stochastic over the mid one below zero
    -> the sc counter steps 1 then 2: Ready then Aim), a final flush driving
    the Fisher f3 deep, and a 3-bar recovery whose turn-up prints the
    MajorBuy arrow while f3 is still far below -1.2.
    """
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, rng: float) -> None:
        closes.append(c)
        highs.append(c + rng)
        lows.append(c - rng)

    c = 100.0
    for _ in range(40):  # calm uptrend (tight ranges)
        c += 0.30
        add(c, 0.25)
    for _ in range(18):  # capitulation leg 1 (wide ranges, squeeze off)
        c -= 1.20
        add(c, 1.10)
    for _ in range(2):  # bounce A -> sc: 0 -> 1 (Ready) + first Fisher turn
        c += 2.00
        add(c, 0.90)
    for _ in range(6):  # decline resumes (k1v back under k2v, both oversold)
        c -= 1.00
        add(c, 1.05)
    for _ in range(2):  # bounce B -> sc: 1 -> 2 (Aim) + arrow -> FIRE +3
        c += 2.00
        add(c, 0.90)
    for _ in range(5):  # final flush (f3 deepens again)
        c -= 1.30
        add(c, 1.15)
    for _ in range(3):  # recovery turn -> another MajorBuy arrow
        c += 1.00
        add(c, 0.95)
    for _ in range(10):  # drift (the latch window plays out)
        c += 0.10
        add(c, 0.60)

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


def test_engineered_exhaustion_produces_the_documented_pattern() -> None:
    bars = _exhaustion_bars()
    feats = compute_features(bars)
    feats["system_score"] = compose_score(feats)

    # The bounce-counted decline escalates the ladder: Ready and Aim both
    # engage (sc reaches 2), and the recovery prints the arrow -> full credit
    # somewhere in the sequence.
    assert (feats["sc"] >= 1).any()
    assert (feats["sc"] >= 2).any()
    assert (feats["exhaustion_sequence"] == 1.0).any()

    # The flush drives the oscillator past the deck's -1.2 line.
    assert (feats["f3"] <= -1.2).any()

    # The full-credit day co-occurs with depth + no-squeeze: the textbook
    # anatomy crosses the LARGEST grid cell through the REAL indicator
    # pipeline (bar-level reachability, beyond the constructive fixture).
    crossing = feats.loc[feats["system_score"] > 70.0]
    assert len(crossing) >= 1
    assert (crossing["exhaustion_sequence"] == 1.0).any()
    # ...and no day crosses 70 on depth + no-squeeze alone: without at least
    # Ready+Aim (0.7) the other two components top out at exactly 70 (the
    # pre-registered boundary), so every crossing carries the escalation.
    assert (crossing["exhaustion_sequence"] >= 0.7).all()

    # Every component stays in [0, 1] everywhere.
    for col in ("exhaustion_sequence", "oscillator_depth", "no_squeeze"):
        assert float(feats[col].min()) >= 0.0
        assert float(feats[col].max()) <= 1.0
    assert float(feats["system_score"].max()) <= 100.0
