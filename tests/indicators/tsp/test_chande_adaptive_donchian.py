"""Tests for the clean-room Chande Adaptive Donchian (``tsp`` layer).

Coverage:

1. **Constructive goldens** — synthetic OHLCV frames whose adaptive length,
   trailing HH/LL band, and breakout flags are hand-computed, so the formula is
   checked against KNOWN answers (not a re-run of the implementation).
2. **Bounds + monotonic vol->length mapping** — ``channel_length`` always sits
   in ``[min_channel, max_channel]``; higher volatility yields a shorter or
   equal channel.
3. **Band identity** — ``upper`` / ``lower`` equal the trailing highest-high /
   lowest-low over the per-bar selected length (hand-checked on specific bars).
4. **Breakout flags** fire exactly when price clears the prior bar's band.
5. **Truncation-invariance** — every numeric sub-part at bar ``t`` computed on
   ``df[:t+1]`` equals the value computed on the full frame, across several cut
   points. This is the causality gate.

DOCUMENTED-ONLY goldens: the NVDA 15-min channel readings ``223.640 / 214.580``
from ORIGINALS_trendspider.md section 8 reference a ticker/timeframe NOT in the
local data lake (SPY only). They are recorded in the module docstring and are
deliberately NOT asserted here; the executable goldens below are constructive.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tsp.chande_adaptive_donchian import (
    ChandeAdaptiveDonchian,
    ChandeDonchianParams,
)


def _frame(highs, lows, closes, opens=None, volumes=None) -> pd.DataFrame:
    n = len(closes)
    idx = pd.date_range("2024-01-01", periods=n, freq="D")
    if opens is None:
        opens = closes
    if volumes is None:
        volumes = [1_000.0] * n
    return pd.DataFrame(
        {
            "open": np.asarray(opens, dtype=float),
            "high": np.asarray(highs, dtype=float),
            "low": np.asarray(lows, dtype=float),
            "close": np.asarray(closes, dtype=float),
            "volume": np.asarray(volumes, dtype=float),
        },
        index=idx,
    )


def _synthetic_ohlcv(n: int, seed: int = 7) -> pd.DataFrame:
    """A reproducible random-walk OHLCV frame with varying volatility."""
    rng = np.random.default_rng(seed)
    steps = rng.normal(0.0, 1.0, size=n)
    # Inject a calm regime then a volatile regime so vol_rank exercises its range.
    steps[: n // 2] *= 0.3
    steps[n // 2 :] *= 2.5
    close = 100.0 + np.cumsum(steps)
    spread = rng.uniform(0.2, 1.2, size=n)
    high = close + spread
    low = close - spread
    open_ = close - rng.normal(0.0, 0.3, size=n)
    vol = rng.uniform(1_000.0, 5_000.0, size=n)
    idx = pd.date_range("2022-01-03", periods=n, freq="D")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": vol},
        index=idx,
    )


# --------------------------------------------------------------------------- #
# 1. Constructive golden — flat-vol frame => max_channel length, exact HH/LL    #
# --------------------------------------------------------------------------- #


def test_constant_close_picks_min_channel_and_exact_band() -> None:
    """Constant close => zero log returns => zero rolling stdev (exact).

    With ``close`` literally flat, every 1-bar log return is exactly 0.0, so the
    rolling population stdev is exactly 0.0 and the trailing percentile rank is
    1.0 (``0 <= 0`` for every window value). length = round(max - 1*(max-min)) =
    min_channel. The band is then the trailing HH/LL over exactly ``min_channel``
    bars (here a varying H/L envelope around the flat close), hand-checked.
    """
    params = ChandeDonchianParams(
        min_channel=3, max_channel=6, min_offset=2, max_offset=4, vol_rank_lookback=4
    )
    n = 20
    close = [100.0] * n
    # Triangular-wave H/L envelope so the trailing HH/LL is non-trivial.
    high = [100.0 + 1.0 + (t % 5) * 0.5 for t in range(n)]
    low = [100.0 - 1.0 - (t % 3) * 0.5 for t in range(n)]
    df = _frame(high, low, close)

    res = ChandeAdaptiveDonchian(params).compute(df)
    length = res.metadata["channel_length"].to_numpy()
    rank = res.metadata["vol_rank"].to_numpy()

    # vol is exactly 0 wherever defined => rank == 1.0 exactly => length == min.
    defined = ~np.isnan(rank)
    assert np.all(rank[defined] == 1.0)
    assert np.all(length[defined] == params.min_channel)

    # Hand-check the band on the last bar: trailing min_channel=3 window.
    t = n - 1
    ln = int(length[t])
    expected_upper = max(high[t - ln + 1 : t + 1])
    expected_lower = min(low[t - ln + 1 : t + 1])
    assert res.metadata["upper_channel"].iloc[t] == expected_upper
    assert res.metadata["lower_channel"].iloc[t] == expected_lower
    assert res.values.iloc[t] == (expected_upper + expected_lower) / 2.0


# --------------------------------------------------------------------------- #
# 2. Constructive golden — band equals trailing HH/LL over the chosen length    #
# --------------------------------------------------------------------------- #


def test_band_equals_trailing_highest_lowest_for_selected_length() -> None:
    df = _synthetic_ohlcv(400, seed=3)
    params = ChandeDonchianParams()
    res = ChandeAdaptiveDonchian(params).compute(df)

    high = df["high"].to_numpy()
    low = df["low"].to_numpy()
    length = res.metadata["channel_length"].to_numpy().astype(int)
    upper = res.metadata["upper_channel"].to_numpy()
    lower = res.metadata["lower_channel"].to_numpy()

    # Check a spread of bars: band == trailing HH/LL over exactly length[t] bars.
    for t in (50, 120, 199, 250, 399):
        ln = length[t]
        start = max(0, t - ln + 1)
        assert upper[t] == high[start : t + 1].max()
        assert lower[t] == low[start : t + 1].min()
        # length is bounded
        assert params.min_channel <= ln <= params.max_channel


# --------------------------------------------------------------------------- #
# 3. channel_length bounds + vol->length monotonicity                           #
# --------------------------------------------------------------------------- #


def test_channel_length_within_bounds_always() -> None:
    df = _synthetic_ohlcv(500, seed=11)
    params = ChandeDonchianParams()
    res = ChandeAdaptiveDonchian(params).compute(df)
    length = res.metadata["channel_length"].to_numpy()
    assert np.all(length >= params.min_channel)
    assert np.all(length <= params.max_channel)
    # length must be integer-valued (stored as float series)
    assert np.allclose(length, np.rint(length))


def test_vol_rank_in_unit_interval_and_higher_vol_shorter_channel() -> None:
    df = _synthetic_ohlcv(500, seed=11)
    params = ChandeDonchianParams()
    res = ChandeAdaptiveDonchian(params).compute(df)
    rank = res.metadata["vol_rank"].to_numpy()
    length = res.metadata["channel_length"].to_numpy()

    defined = ~np.isnan(rank)
    assert np.all(rank[defined] >= 0.0)
    assert np.all(rank[defined] <= 1.0)

    # The mapping length = round(max - rank*(max-min)) is monotone non-increasing
    # in rank: a strictly higher rank can never yield a longer channel.
    rdef = rank[defined]
    ldef = length[defined]
    order = np.argsort(rdef, kind="stable")
    sorted_len = ldef[order]
    # non-increasing as rank increases (allow ties from rounding)
    assert np.all(np.diff(sorted_len) <= 0)


# --------------------------------------------------------------------------- #
# 4. Breakout flags fire vs the prior bar's band                               #
# --------------------------------------------------------------------------- #


def test_breakout_flags_fire_on_clearing_prior_band() -> None:
    # Construct a clean breakout: a long flat shelf, then a bar that gaps above.
    # min_channel small so warm-up is short.
    params = ChandeDonchianParams(
        min_channel=2, max_channel=4, min_offset=1, max_offset=2, vol_rank_lookback=3
    )
    # shelf of identical bars, then a spike up at the end.
    base = 50.0
    highs = [base + 0.5] * 10 + [base + 5.0]
    lows = [base - 0.5] * 10 + [base + 3.0]
    closes = [base] * 10 + [base + 4.0]
    df = _frame(highs, lows, closes)

    res = ChandeAdaptiveDonchian(params).compute(df)
    chad_up = res.metadata["chad_up"].to_numpy()
    upper = res.metadata["upper_channel"].to_numpy()

    last = len(closes) - 1
    # Prior upper band is the shelf high; the spike clears it => chad_up == 1.
    assert highs[last] > upper[last - 1]
    assert chad_up[last] == 1.0
    # No spurious up-breakout on the flat shelf (high never exceeds prior upper).
    assert np.all(chad_up[1:last] == 0.0)


def test_breakdown_flag_fires_on_clearing_prior_lower_band() -> None:
    params = ChandeDonchianParams(
        min_channel=2, max_channel=4, min_offset=1, max_offset=2, vol_rank_lookback=3
    )
    base = 50.0
    highs = [base + 0.5] * 10 + [base - 3.0]
    lows = [base - 0.5] * 10 + [base - 5.0]
    closes = [base] * 10 + [base - 4.0]
    df = _frame(highs, lows, closes)

    res = ChandeAdaptiveDonchian(params).compute(df)
    chad_down = res.metadata["chad_down"].to_numpy()
    lower = res.metadata["lower_channel"].to_numpy()

    last = len(closes) - 1
    assert lows[last] < lower[last - 1]
    assert chad_down[last] == 1.0
    assert np.all(chad_down[1:last] == 0.0)


def test_paint_toggles_suppress_flags() -> None:
    base = 50.0
    highs = [base + 0.5] * 10 + [base + 5.0]
    lows = [base - 0.5] * 10 + [base + 3.0]
    closes = [base] * 10 + [base + 4.0]
    df = _frame(highs, lows, closes)

    on = ChandeAdaptiveDonchian(
        ChandeDonchianParams(min_channel=2, max_channel=4, vol_rank_lookback=3)
    ).compute(df)
    off = ChandeAdaptiveDonchian(
        ChandeDonchianParams(min_channel=2, max_channel=4, vol_rank_lookback=3, paint_long=0)
    ).compute(df)

    assert on.metadata["chad_up"].to_numpy().sum() >= 1.0
    assert off.metadata["chad_up"].to_numpy().sum() == 0.0


# --------------------------------------------------------------------------- #
# 5. No-arg construction + generic 900-bar daily frame (package suite contract) #
# --------------------------------------------------------------------------- #


def test_no_arg_constructible_and_runs_on_900_bar_daily_frame() -> None:
    df = _synthetic_ohlcv(900, seed=42)
    res = ChandeAdaptiveDonchian().compute(df)  # ground-truth defaults
    assert res.params["min_channel"] == 10
    assert res.params["max_channel"] == 30
    assert len(res.values) == 900
    for key in (
        "upper_channel",
        "lower_channel",
        "mid_channel",
        "channel_length",
        "vol_rank",
        "offset",
        "chad_up",
        "chad_down",
    ):
        assert key in res.metadata
        assert len(res.metadata[key]) == 900
        # all sub-parts are numeric float series
        assert res.metadata[key].dtype.kind == "f"


# --------------------------------------------------------------------------- #
# 6. CAUSALITY GATE — truncation invariance over every numeric sub-part         #
# --------------------------------------------------------------------------- #


def test_truncation_invariance_all_subparts() -> None:
    df = _synthetic_ohlcv(600, seed=99)
    ind = ChandeAdaptiveDonchian()
    full = ind.compute(df)

    subparts = [
        "upper_channel",
        "lower_channel",
        "mid_channel",
        "channel_length",
        "vol_rank",
        "offset",
        "chad_up",
        "chad_down",
    ]

    for cut in (40, 99, 180, 333, 470, 599):
        truncated = ind.compute(df.iloc[: cut + 1])
        for key in subparts:
            full_val = full.metadata[key].iloc[cut]
            trunc_val = truncated.metadata[key].iloc[cut]
            if np.isnan(full_val) and np.isnan(trunc_val):
                continue
            assert full_val == trunc_val, (
                f"{key} at bar {cut} changed under truncation: "
                f"full={full_val} truncated={trunc_val}"
            )
        # primary values series too
        fv = full.values.iloc[cut]
        tv = truncated.values.iloc[cut]
        assert (np.isnan(fv) and np.isnan(tv)) or fv == tv
