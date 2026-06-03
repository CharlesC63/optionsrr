"""Hand-computed golden-vector tests for the clean-room Quant Pivots study.

The ThinkScript original projects WEEKLY pivots onto DAILY bars off the current
week's OPEN, scaled by rolling stats of how far the *prior completed weeks* ran
up (open->high) and down (open->low). Each sub-part is exercised with a
structural invariant and/or a hand-checked value, plus warm-up / NaN handling
and a causality (no-look-ahead) check.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators.tos.quant_pivots import QuantPivots, QuantPivotsParams

# --- synthetic data ----------------------------------------------------------


def _weekday_index(n_weeks: int, start: str = "2021-01-04") -> pd.DatetimeIndex:
    """`n_weeks` × 5 business days starting on a Monday (2021-01-04 is a Mon)."""
    days = pd.bdate_range(start=start, periods=n_weeks * 5, freq="C")
    return pd.DatetimeIndex(days)


def _build_df(week_specs) -> pd.DataFrame:
    """Build a daily OHLCV frame from per-week (open, high, low, close) tuples.

    Within a week the daily bars are constructed so the weekly aggregate equals
    the requested (open, high, low, close): bar0.open = O and is the lowest
    open; the high/low are placed on interior bars; bar4.close = C.
    """
    idx = _weekday_index(len(week_specs))
    o_col, h_col, l_col, c_col, v_col = [], [], [], [], []
    for wo, wh, wl, wc in week_specs:
        # 5 daily bars; keep highs/lows bounded by the weekly H/L.
        opens = [wo, wc, wc, wc, wc]
        highs = [wo, wh, wc, wc, wc]
        lows = [wo, wc, wl, wc, wc]
        closes = [wc, wc, wc, wc, wc]
        # ensure each bar's high>=low and bounds hold
        for i in range(5):
            hi = max(highs[i], opens[i], closes[i])
            lo = min(lows[i], opens[i], closes[i])
            o_col.append(opens[i])
            h_col.append(hi)
            l_col.append(lo)
            c_col.append(closes[i])
            v_col.append(1000.0)
    return pd.DataFrame(
        {"open": o_col, "high": h_col, "low": l_col, "close": c_col, "volume": v_col},
        index=idx,
    )


# A 4-week deterministic series. Per week (O, H, L, C):
#   wk0: O=100 H=110 L=95  C=105
#   wk1: O=105 H=120 L=100 C=110
#   wk2: O=110 H=130 L=104 C=120
#   wk3: O=120 H=140 L=110 C=130
WEEK_SPECS = [
    (100.0, 110.0, 95.0, 105.0),
    (105.0, 120.0, 100.0, 110.0),
    (110.0, 130.0, 104.0, 120.0),
    (120.0, 140.0, 110.0, 130.0),
]


def _hand_up_down(specs):
    """up[w]/down[w] = stats of week w-1; week 0 -> NaN (no prior)."""
    up = [np.nan]
    down = [np.nan]
    for i in range(1, len(specs)):
        po, ph, pl, pc = specs[i - 1]
        up.append(100.0 * (ph - po) / pc)
        down.append(100.0 * abs(po - pl) / pc)
    return np.array(up), np.array(down)


# --- weekly aggregation correctness ------------------------------------------


def test_weekly_open_broadcast_equals_each_weeks_open():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df)
    po = res.metadata["period_open"]
    # every daily bar of a week carries that week's open
    for w, spec in enumerate(WEEK_SPECS):
        block = po.iloc[w * 5 : (w + 1) * 5]
        assert (block == spec[0]).all()


def test_period_count_is_1_based_week_ordinal():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots().compute(df)
    pc = res.metadata["period_count"]
    assert list(pc.iloc[[0, 5, 10, 15]]) == [1.0, 2.0, 3.0, 4.0]
    # constant within a week
    assert (pc.iloc[0:5] == 1.0).all()


# --- up/down + rolling stats hand-check (averaging_period = 2) ----------------


def test_ave_up_down_and_sd_hand_computed():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df)
    up, down = _hand_up_down(WEEK_SPECS)

    # SMA over the prior 2 weekly `up`/`down` terms; NaN until 2 terms exist.
    # up = [nan, up1, up2, up3]; ave_up at week w = mean(up[w-1], up[w]).
    # First defined at week 2 (needs up1 & up2).
    ave_up_w2 = (up[1] + up[2]) / 2.0
    ave_up_w3 = (up[2] + up[3]) / 2.0
    sd_up_w2 = np.std([up[1], up[2]], ddof=0)  # population SD, k=1
    sd_up_w3 = np.std([up[2], up[3]], ddof=0)

    au = res.metadata["ave_up"]
    su = res.metadata["up_sd"]
    # weeks 0,1 are warm-up -> NaN
    assert au.iloc[0:10].isna().all()
    assert au.iloc[10] == pytest.approx(ave_up_w2)
    assert au.iloc[15] == pytest.approx(ave_up_w3)
    assert su.iloc[10] == pytest.approx(sd_up_w2)
    assert su.iloc[15] == pytest.approx(sd_up_w3)

    ave_down_w2 = (down[1] + down[2]) / 2.0
    sd_down_w2 = np.std([down[1], down[2]], ddof=0)
    ad = res.metadata["ave_down"]
    sd = res.metadata["down_sd"]
    assert ad.iloc[10] == pytest.approx(ave_down_w2)
    assert sd.iloc[10] == pytest.approx(sd_down_w2)


def test_pivot_levels_hand_computed():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df)
    up, down = _hand_up_down(WEEK_SPECS)

    # week 2: O = 110
    o = WEEK_SPECS[2][0]
    ave_up = (up[1] + up[2]) / 2.0
    up_sd = np.std([up[1], up[2]], ddof=0)
    ave_down = (down[1] + down[2]) / 2.0
    down_sd = np.std([down[1], down[2]], ddof=0)

    h1 = o + (ave_up / 100.0) * o
    h2 = o + ((ave_up + up_sd) / 100.0) * o
    l1 = o - (ave_down / 100.0) * o
    l2 = o - ((ave_down + down_sd) / 100.0) * o

    assert res.metadata["h1"].iloc[10] == pytest.approx(h1)
    assert res.metadata["h2"].iloc[10] == pytest.approx(h2)
    assert res.metadata["l1"].iloc[10] == pytest.approx(l1)
    assert res.metadata["l2"].iloc[10] == pytest.approx(l2)
    # H2 >= H1 >= O >= L1 >= L2 (sd term is non-negative)
    assert h2 >= h1 >= o >= l1 >= l2


# --- scan flags / band position ----------------------------------------------


def test_above_below_flags_and_position():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df)
    close = df["close"]
    h1 = res.metadata["h1"]
    h2 = res.metadata["h2"]
    l1 = res.metadata["l1"]
    l2 = res.metadata["l2"]

    # flags must equal the raw comparisons (0/1 floats)
    np.testing.assert_array_equal(
        res.metadata["above_h2"].to_numpy(), (close > h2).astype(float).to_numpy()
    )
    np.testing.assert_array_equal(
        res.metadata["below_l2"].to_numpy(), (close < l2).astype(float).to_numpy()
    )
    np.testing.assert_array_equal(
        res.metadata["above_h1"].to_numpy(), (close > h1).astype(float).to_numpy()
    )
    np.testing.assert_array_equal(
        res.metadata["below_l1"].to_numpy(), (close < l1).astype(float).to_numpy()
    )

    # position: +2 if >H2, else +1 if >H1, -1 if <L1, -2 if <L2, else 0; NaN warm-up
    pos = res.values
    valid = h1.notna()
    expected = pd.Series(0.0, index=df.index)
    expected = expected.where(~(close > h1), 1.0)
    expected = expected.where(~(close > h2), 2.0)
    expected = expected.where(~(close < l1), -1.0)
    expected = expected.where(~(close < l2), -2.0)
    expected = expected.mask(h1.isna(), np.nan)
    pd.testing.assert_series_equal(pos[valid], expected[valid], check_names=False)
    assert pos[~valid].isna().all()


# --- shape / dtype / warm-up -------------------------------------------------


def test_shapes_dtypes_and_index_alignment():
    df = _build_df(WEEK_SPECS)
    res = QuantPivots().compute(df)
    assert res.name == "Quant Pivots"
    for name, s in res.metadata.items():
        assert isinstance(s, pd.Series), name
        assert len(s) == len(df), name
        assert s.index.equals(df.index), name
        assert pd.api.types.is_numeric_dtype(s), name
    assert isinstance(res.values, pd.Series)
    assert len(res.values) == len(df)


def test_warmup_levels_are_nan_until_averaging_period_weeks():
    df = _build_df(WEEK_SPECS)
    n = 3
    res = QuantPivots(QuantPivotsParams(averaging_period=n)).compute(df)
    # need n completed prior `up` terms; first defined `up` is week1, so the
    # rolling-n window is full only at week ordinal n -> daily bar n*5.
    h1 = res.metadata["h1"]
    assert h1.iloc[: n * 5].isna().all()
    assert h1.iloc[n * 5 :].notna().all()
    # insufficient_data flag is 1.0 during warm-up, 0.0 after
    ins = res.metadata["insufficient_data"]
    assert (ins.iloc[: (n - 1) * 5] == 1.0).all()


# --- causality / no look-ahead -----------------------------------------------


def test_causal_truncation_does_not_change_past_values():
    """Levels on bar t must be identical whether or not future bars exist."""
    df = _build_df(WEEK_SPECS)
    res_full = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df)
    # truncate to the first 3 weeks (15 bars) and recompute
    res_trunc = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(df.iloc[:15])
    for name in ("period_open", "ave_up", "up_sd", "h1", "h2", "l1", "l2"):
        a = res_full.metadata[name].iloc[:15]
        b = res_trunc.metadata[name]
        pd.testing.assert_series_equal(a, b, check_names=False)


def test_in_progress_week_uses_only_completed_prior_weeks():
    """The current week's levels do not depend on its own (future) H/L/C.

    Perturbing the high/low/close of the LAST week must leave that week's
    published pivot levels unchanged (they come from prior completed weeks),
    while changing an EARLIER week's stats does move later levels.
    """
    base = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(_build_df(WEEK_SPECS))

    # mutate only the last week's H/L/C (week 3)
    specs_last = [s for s in WEEK_SPECS]
    o, _, _, _ = specs_last[3]
    specs_last[3] = (o, 999.0, 1.0, 555.0)
    mutated = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(_build_df(specs_last))

    # week-3 levels (bars 15..19) unchanged: they derive from weeks 1..2 stats.
    for name in ("h1", "h2", "l1", "l2"):
        pd.testing.assert_series_equal(
            base.metadata[name].iloc[15:20],
            mutated.metadata[name].iloc[15:20],
            check_names=False,
        )

    # but mutating an EARLIER week (week 1) must move week-3 levels.
    specs_early = [s for s in WEEK_SPECS]
    o1, _, _, _ = specs_early[1]
    specs_early[1] = (o1, 200.0, 50.0, 130.0)
    moved = QuantPivots(QuantPivotsParams(averaging_period=2)).compute(_build_df(specs_early))
    assert not np.allclose(
        base.metadata["h2"].iloc[15:20].to_numpy(),
        moved.metadata["h2"].iloc[15:20].to_numpy(),
    )


def test_requires_datetime_index():
    df = _build_df(WEEK_SPECS).reset_index(drop=True)
    with pytest.raises(ValueError, match="DatetimeIndex"):
        QuantPivots().compute(df)


def test_missing_columns_raise():
    df = _build_df(WEEK_SPECS).drop(columns=["volume"])
    with pytest.raises(ValueError, match="missing required OHLCV"):
        QuantPivots().compute(df)
