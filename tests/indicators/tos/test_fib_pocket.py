"""Hand-vector tests for the FibPocket retracement engine (monster_momo encoding).

The two ratios (0.50 / 0.618) are the Monster MOMO deck's pinned pocket bounds
(slides 83-85; deck sha256 ca6aa71a92996143347baf05c24d399651c463d21a57ddc171c
bf79e0b3011fc, class 2025-06-07). The deck never publishes a swing-detection
algorithm for the pocket anchor (the slides draw the retracement by hand), so
the anchor is INJECTABLE via the pure :func:`compute_pocket` seam and the
indicator's default anchor — the ``SwingLevels`` clean-room twin, the repo's
only operative swing-detection port (originals §10) — is an OPERATOR-PENDING
parameterization, exercised here at reduced lookbacks for tractable fixtures.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.fib_pocket import (
    FibPocket,
    FibPocketParams,
    compute_pocket,
)
from optionsr.indicators.tos.swing_levels import SwingLevels, SwingLevelsParams


def _frame(close, *, high=None, low=None, volume=None, open_=None) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    n = len(close)
    if high is None:
        high = close
    if low is None:
        low = close
    if volume is None:
        volume = np.full(n, 1_000.0)
    if open_ is None:
        open_ = close
    return pd.DataFrame(
        {
            "open": np.asarray(open_, dtype=float),
            "high": np.asarray(high, dtype=float),
            "low": np.asarray(low, dtype=float),
            "close": close,
            "volume": np.asarray(volume, dtype=float),
        }
    )


def _series(values) -> pd.Series:
    return pd.Series(np.asarray(values, dtype=float))


def _pocket(
    *,
    anchor_high,
    anchor_low,
    bars_since_high,
    bars_since_low,
    high,
    low,
    close,
):
    return compute_pocket(
        anchor_high=_series(anchor_high),
        anchor_low=_series(anchor_low),
        bars_since_high=_series(bars_since_high),
        bars_since_low=_series(bars_since_low),
        high=_series(high),
        low=_series(low),
        close=_series(close),
    )


# ---------------------------------------------------------------------------
# Deck-pinned constants + surface
# ---------------------------------------------------------------------------


def test_default_params_pin_the_deck_ratios_and_operative_swing_lookbacks():
    p = FibPocketParams()
    # Deck slides 83-85: the 50-61.8% pocket. ONLY these two numbers are
    # deck-pinned; the anchor parameterization is OPERATOR-PENDING.
    assert p.ratio_near == 0.50
    assert p.ratio_far == 0.618
    # Default anchor = the SwingLevels twin at its canonical operative params
    # (originals §10 SwingLevels(100, 100)) — an existing repo value, not a
    # deck value.
    assert p.look_forward == 100
    assert p.look_backward == 100


def test_metadata_surface_and_shapes():
    df = _frame(np.linspace(100, 130, 60))
    res = FibPocket().compute(df)
    assert res.name == "Fib Pocket"
    expected = {
        "anchor_high",
        "anchor_low",
        "bull_leg",
        "bear_leg",
        "pocket_upper_bull",
        "pocket_lower_bull",
        "pocket_upper_bear",
        "pocket_lower_bear",
        "in_pocket_bull",
        "close_in_pocket_bull",
        "in_pocket_bear",
        "close_in_pocket_bear",
    }
    assert set(res.metadata) == expected
    for key, s in res.metadata.items():
        assert isinstance(s, pd.Series), key
        assert len(s) == len(df), key
        assert s.index.equals(df.index), key
    assert res.values.dtype == np.int8
    assert set(np.unique(res.values.to_numpy())).issubset({-1, 0, 1})
    assert res.params["ratio_near"] == 0.50
    assert res.params["ratio_far"] == 0.618


# ---------------------------------------------------------------------------
# Pure-seam hand vectors (injected anchors)
# ---------------------------------------------------------------------------


def test_bull_pocket_levels_hand_computed():
    # Up-leg 100 -> 110 (range 10): 50% level = 105.0, 61.8% level = 103.82.
    out = _pocket(
        anchor_high=[110.0],
        anchor_low=[100.0],
        bars_since_high=[2.0],
        bars_since_low=[50.0],
        high=[104.5],
        low=[104.0],
        close=[104.2],
    )
    assert np.isclose(out["pocket_upper_bull"].iloc[0], 105.0)
    assert np.isclose(out["pocket_lower_bull"].iloc[0], 110.0 - 0.618 * 10.0)
    # Swing high more recent than swing low -> the last leg was UP.
    assert out["bull_leg"].iloc[0] == 1.0
    assert out["bear_leg"].iloc[0] == 0.0
    # 104.2 sits inside [103.82, 105.0]: both membership flavors fire.
    assert out["in_pocket_bull"].iloc[0] == 1.0
    assert out["close_in_pocket_bull"].iloc[0] == 1.0
    assert out["in_pocket_bear"].iloc[0] == 0.0
    assert out["signal"].iloc[0] == 1


def test_bear_pocket_levels_hand_computed_mirror():
    # Down-leg 110 -> 100: retracement UP into [105.0, 106.18].
    out = _pocket(
        anchor_high=[110.0],
        anchor_low=[100.0],
        bars_since_high=[50.0],
        bars_since_low=[2.0],
        high=[105.6],
        low=[105.1],
        close=[105.5],
    )
    assert np.isclose(out["pocket_lower_bear"].iloc[0], 105.0)
    assert np.isclose(out["pocket_upper_bear"].iloc[0], 100.0 + 0.618 * 10.0)
    assert out["bear_leg"].iloc[0] == 1.0
    assert out["bull_leg"].iloc[0] == 0.0
    assert out["in_pocket_bear"].iloc[0] == 1.0
    assert out["close_in_pocket_bear"].iloc[0] == 1.0
    assert out["signal"].iloc[0] == -1


def test_pocket_bounds_are_inclusive_at_safe_margins():
    # Range 10 bull pocket = [103.82, 105.0]. Closes at 103.83 / 104.99 are
    # in; 103.81 / 105.01 are out (margins avoid binary-representation
    # artifacts, per the layer's boundary-pin convention).
    closes = [103.83, 104.99, 103.81, 105.01]
    out = _pocket(
        anchor_high=[110.0] * 4,
        anchor_low=[100.0] * 4,
        bars_since_high=[1.0] * 4,
        bars_since_low=[9.0] * 4,
        high=closes,
        low=closes,
        close=closes,
    )
    assert out["close_in_pocket_bull"].tolist() == [1.0, 1.0, 0.0, 0.0]


def test_bar_overlap_membership_differs_from_close_membership():
    # The bar's LOW dips into the pocket but the CLOSE recovers above it:
    # the overlap flavor fires, the close flavor does not (the operator picks
    # which flavor arms GBTS — both are exposed, neither is privileged).
    out = _pocket(
        anchor_high=[110.0],
        anchor_low=[100.0],
        bars_since_high=[1.0],
        bars_since_low=[9.0],
        high=[107.0],
        low=[104.5],
        close=[106.5],
    )
    assert out["in_pocket_bull"].iloc[0] == 1.0
    assert out["close_in_pocket_bull"].iloc[0] == 0.0
    assert out["signal"].iloc[0] == 1


def test_leg_direction_gates_membership():
    # Identical geometry, but the swing LOW is the more recent pivot: the
    # last leg was DOWN, so a bar inside the bull pocket prices does NOT
    # fire the bull flags.
    out = _pocket(
        anchor_high=[110.0],
        anchor_low=[100.0],
        bars_since_high=[9.0],
        bars_since_low=[1.0],
        high=[104.5],
        low=[104.0],
        close=[104.2],
    )
    assert out["bull_leg"].iloc[0] == 0.0
    assert out["in_pocket_bull"].iloc[0] == 0.0
    assert out["close_in_pocket_bull"].iloc[0] == 0.0


def test_equal_recency_is_neither_leg():
    # Both pivots confirmed on the same bar: direction undecidable -> no leg,
    # no membership (strict < on both sides; nothing invented).
    out = _pocket(
        anchor_high=[110.0],
        anchor_low=[100.0],
        bars_since_high=[3.0],
        bars_since_low=[3.0],
        high=[104.2],
        low=[104.2],
        close=[104.2],
    )
    assert out["bull_leg"].iloc[0] == 0.0
    assert out["bear_leg"].iloc[0] == 0.0
    assert out["signal"].iloc[0] == 0


def test_inverted_anchors_are_invalid_geometry():
    # A latched swing_high BELOW the latched swing_low (possible across
    # epochs) is not a retracement leg: no flags, either direction.
    out = _pocket(
        anchor_high=[100.0],
        anchor_low=[110.0],
        bars_since_high=[1.0],
        bars_since_low=[9.0],
        high=[105.0],
        low=[105.0],
        close=[105.0],
    )
    assert out["bull_leg"].iloc[0] == 0.0
    assert out["bear_leg"].iloc[0] == 0.0
    assert out["in_pocket_bull"].iloc[0] == 0.0
    assert out["in_pocket_bear"].iloc[0] == 0.0


def test_nan_anchors_yield_nan_pockets_and_no_membership():
    out = _pocket(
        anchor_high=[np.nan, 110.0],
        anchor_low=[100.0, np.nan],
        bars_since_high=[np.nan, 1.0],
        bars_since_low=[5.0, np.nan],
        high=[104.0, 104.0],
        low=[104.0, 104.0],
        close=[104.0, 104.0],
    )
    assert out["pocket_upper_bull"].isna().all()
    assert out["pocket_lower_bear"].isna().all()
    assert (out["bull_leg"] == 0.0).all()
    assert (out["bear_leg"] == 0.0).all()
    assert (out["in_pocket_bull"] == 0.0).all()
    assert (out["signal"] == 0).all()


def test_zero_range_anchors_have_no_leg():
    # anchor_high == anchor_low: a zero-height "swing" is not a leg (rng > 0
    # is required; geometric validity, not an invented threshold).
    out = _pocket(
        anchor_high=[100.0],
        anchor_low=[100.0],
        bars_since_high=[1.0],
        bars_since_low=[9.0],
        high=[100.0],
        low=[100.0],
        close=[100.0],
    )
    assert out["bull_leg"].iloc[0] == 0.0
    assert out["in_pocket_bull"].iloc[0] == 0.0


# ---------------------------------------------------------------------------
# Indicator integration: SwingLevels-anchored (reduced lookbacks)
# ---------------------------------------------------------------------------


def _vee_frame() -> pd.DataFrame:
    """Down-leg to a clear swing low, up-leg to a clear swing high, pullback.

    With SwingLevels(5, 5): the low at bar 20 (90.0) and the high at bar 40
    (110.0) are strict extremes of their 5-bar forward windows and ties-or-
    beat their 5-bar backward windows -> pivots at 20 and 40, confirmed at 25
    and 45. From bar 45 the latched anchors are (110.0, 90.0): bull pocket =
    [110 - 0.618*20, 110 - 0.5*20] = [97.64, 100.0]. The pullback closes
    reach the pocket's 50% boundary exactly at bar 50 (close 100.0).
    """
    closes = []
    for i in range(21):  # 0..20 decline 100.0 -> 90.0
        closes.append(100.0 - 0.5 * i)
    for i in range(1, 21):  # 21..40 rise to 110.0
        closes.append(90.0 + 1.0 * i)
    for i in range(1, 13):  # 41..52 pullback 110 -> 98 (into the pocket)
        closes.append(110.0 - 1.0 * i)
    for _ in range(8):  # 53..60 hold inside the pocket
        closes.append(98.0)
    return _frame(np.asarray(closes))


def test_swing_levels_anchored_pocket_end_to_end():
    df = _vee_frame()
    params = FibPocketParams(look_forward=5, look_backward=5)
    res = FibPocket(params).compute(df)

    sw = SwingLevels(SwingLevelsParams(look_forward=5, look_backward=5)).compute(df)
    # The indicator's anchors ARE the causal SwingLevels latched levels.
    pd.testing.assert_series_equal(
        res.metadata["anchor_high"], sw.metadata["swing_high"], check_names=False
    )
    pd.testing.assert_series_equal(
        res.metadata["anchor_low"], sw.metadata["swing_low"], check_names=False
    )

    # After the swing-high confirmation (bar 45) the up-leg is the most
    # recent structure -> bull_leg, with the hand-computed pocket levels.
    assert sw.metadata["swing_high"].iloc[45] == 110.0
    assert sw.metadata["swing_low"].iloc[45] == 90.0
    assert res.metadata["bull_leg"].iloc[45] == 1.0
    assert np.isclose(res.metadata["pocket_upper_bull"].iloc[45], 100.0)
    assert np.isclose(res.metadata["pocket_lower_bull"].iloc[45], 110.0 - 0.618 * 20.0)

    # The pullback closes into [97.64, 100.0]: bar 49 (close 101.0) is still
    # above the pocket; bar 50 lands EXACTLY on the 50% level (100.0 —
    # boundary inclusive); bars 51+ sit inside.
    assert res.metadata["close_in_pocket_bull"].iloc[49] == 0.0
    assert res.metadata["close_in_pocket_bull"].iloc[50] == 1.0
    assert res.metadata["close_in_pocket_bull"].iloc[51] == 1.0
    assert res.metadata["close_in_pocket_bull"].iloc[55] == 1.0
    assert res.values.iloc[55] == 1

    # Before any confirmation nothing is latched -> no membership anywhere.
    assert (res.metadata["in_pocket_bull"].iloc[:25] == 0.0).all()


def test_causal_prefix_invariance():
    df = _vee_frame()
    params = FibPocketParams(look_forward=5, look_backward=5)
    full = FibPocket(params).compute(df)
    cut = 50
    prefix = FibPocket(params).compute(df.iloc[:cut])
    for key in full.metadata:
        a = full.metadata[key].iloc[:cut].to_numpy()
        b = prefix.metadata[key].to_numpy()
        np.testing.assert_allclose(a, b, equal_nan=True, err_msg=key)
    np.testing.assert_array_equal(full.values.iloc[:cut].to_numpy(), prefix.values.to_numpy())
