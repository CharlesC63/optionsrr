"""Golden-vector tests for the clean-room RVOL-by-time indicator (`st` layer).

Ground truth: ``docs/indicators/originals/ORIGINALS_simplertrading.md`` §7 (the
unnamed cumulative-session-volume-vs-same-time-average upload) + its clean-room
note, pinned by the PR-Rotation-Instruments Lead prompt
(``optionsr_logs/handoffs/PR-Rotation-Instruments_Lead_prompt.md`` item 7):

* ``cum_vol`` — per-session cumulative volume anchored at 09:30 ET.
* ``avg_cum_vol_prior`` — expanding mean over PRIOR sessions only at the same
  minute-of-day (today strictly excluded from its own average).
* ``pct_of_ave`` = 100·CV/avg - 100; ``above_ref`` = pct > referencePercentage
  (strict ``>``, per the script's ``percentOfAve > referencePercentage``).
* First session of history → NaN / insufficient, never fabricated.
* Volume must come from a traded instrument (SPY) — zero-volume series raise
  (the I:SPX / study-1 MomentumContinuation lesson).

Fixtures follow the ``tests/data/test_intraday.py`` precedent (ET wall-clock
minute bars, tz-aware, stored UTC) with deterministic per-session volumes so
every expectation below is hand-computed:

* full 30-min RTH session 09:30-16:00 ET = 13 bars, bar k at 09:30 + 30·k min;
* constant per-bar volume ``v`` in a session → CV at bar k = ``v·(k+1)``;
* sessions with volumes 100 / 300 / 200 give avg₂ = 100·(k+1) (pct = +200) and
  avg₃ = 200·(k+1) (pct = 0) — exact, closed-form.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.st.rvol_by_time import RvolByTime, RvolByTimeParams

SUBPARTS = (
    "cum_vol",
    "avg_cum_vol_prior",
    "pct_of_ave",
    "above_ref",
)

FULL_BARS = 13  # 09:30-16:00 ET at 30m, inclusive="left"
HALF_BARS = 7  # 09:30-13:00 ET at 30m (half-day close)


def _session(date: str, vol: float, end: str = "16:00", res_min: int = 30) -> pd.DataFrame:
    """One ET RTH session of constant-volume bars (tz-aware, stored UTC)."""
    start = pd.Timestamp(f"{date} 09:30", tz="America/New_York")
    stop = pd.Timestamp(f"{date} {end}", tz="America/New_York")
    ts = pd.date_range(start, stop, freq=f"{res_min}min", inclusive="left").tz_convert("UTC")
    n = len(ts)
    px = np.linspace(500.0, 501.0, n)
    return pd.DataFrame(
        {
            "open": px,
            "high": px + 0.5,
            "low": px - 0.5,
            "close": px,
            "volume": np.full(n, float(vol)),
        },
        index=ts,
    )


def _three_full_sessions() -> pd.DataFrame:
    """Sessions 2026-06-01/02/03 (Mon-Wed), volumes 100 / 300 / 200."""
    return pd.concat(
        [
            _session("2026-06-01", 100.0),
            _session("2026-06-02", 300.0),
            _session("2026-06-03", 200.0),
        ]
    )


def _half_day_middle() -> pd.DataFrame:
    """Session 2 is a half day (13:00 ET close, 7 bars); 1 and 3 are full."""
    return pd.concat(
        [
            _session("2026-06-01", 100.0),
            _session("2026-06-02", 300.0, end="13:00"),
            _session("2026-06-03", 200.0),
        ]
    )


# --- contract / structure ----------------------------------------------------


def test_returns_indicator_result_with_all_subparts():
    res = RvolByTime().compute(_three_full_sessions())
    assert isinstance(res, IndicatorResult)
    assert res.name == "RVOL by Time"
    for key in SUBPARTS:
        assert key in res.metadata, f"missing sub-part {key}"
        s = res.metadata[key]
        assert isinstance(s, pd.Series), f"{key} is not a Series"
        assert len(s) == len(res.values)
        assert s.index.equals(res.values.index)
        assert np.issubdtype(s.to_numpy().dtype, np.number), f"{key} not numeric"


def test_values_is_pct_of_ave():
    res = RvolByTime().compute(_three_full_sessions())
    pd.testing.assert_series_equal(res.values, res.metadata["pct_of_ave"], check_names=False)


def test_params_recorded():
    res = RvolByTime().compute(_three_full_sessions())
    assert res.params["reference_time_et"] == 930
    assert res.params["reference_percentage"] == 100.0
    assert res.params["window_sessions"] is None


def test_requires_datetime_index():
    df = _three_full_sessions().reset_index(drop=True)
    with pytest.raises(TypeError, match="DatetimeIndex"):
        RvolByTime().compute(df)


# --- SPY-volume guard (the I:SPX lesson) -------------------------------------


def test_zero_volume_series_raises():
    df = _three_full_sessions()
    df = df.assign(volume=0.0)
    with pytest.raises(ValueError, match="zero"):
        RvolByTime().compute(df)


# --- cum_vol: per-session cumulative volume anchored 09:30 ET ----------------


def test_cum_vol_resets_each_session_hand_computed():
    res = RvolByTime().compute(_three_full_sessions())
    cv = res.metadata["cum_vol"].to_numpy()
    k = np.arange(FULL_BARS, dtype=float)
    np.testing.assert_allclose(cv[:FULL_BARS], 100.0 * (k + 1))
    np.testing.assert_allclose(cv[FULL_BARS : 2 * FULL_BARS], 300.0 * (k + 1))
    np.testing.assert_allclose(cv[2 * FULL_BARS :], 200.0 * (k + 1))


def test_premarket_bars_are_nan_and_excluded_from_cum_vol():
    # A 09:00 ET bar (before the 09:30 anchor) on session 2: all sub-parts NaN
    # on that bar, and its volume must NOT leak into session 2's CV.
    pre = _session("2026-06-02", 9999.0, res_min=30).iloc[:1]  # one 09:30 bar...
    pre.index = pre.index - pd.Timedelta(minutes=30)  # ...moved to 09:00 ET
    df = pd.concat([_session("2026-06-01", 100.0), pre, _session("2026-06-02", 300.0)])
    res = RvolByTime().compute(df)
    at_pre = res.metadata["cum_vol"].index.get_loc(pre.index[0])
    for key in SUBPARTS:
        assert np.isnan(res.metadata[key].iloc[at_pre]), f"{key} not NaN premarket"
    # Session 2 CV unchanged by the premarket volume: still 300·(k+1).
    cv2 = res.metadata["cum_vol"].to_numpy()[FULL_BARS + 1 :]
    np.testing.assert_allclose(cv2, 300.0 * (np.arange(FULL_BARS) + 1.0))


# --- first session: NaN, never fabricated ------------------------------------


def test_first_session_average_is_nan_never_fabricated():
    res = RvolByTime().compute(_three_full_sessions())
    for key in ("avg_cum_vol_prior", "pct_of_ave", "above_ref"):
        assert (
            res.metadata[key].iloc[:FULL_BARS].isna().all()
        ), f"{key} fabricated a value on the first session of history"
    # cum_vol itself IS defined on the first session (it needs no history).
    assert res.metadata["cum_vol"].iloc[:FULL_BARS].notna().all()


# --- prior-sessions-only expanding mean (hand-computed) ----------------------


def test_second_session_average_is_first_session_cv():
    res = RvolByTime().compute(_three_full_sessions())
    k = np.arange(FULL_BARS, dtype=float)
    avg2 = res.metadata["avg_cum_vol_prior"].to_numpy()[FULL_BARS : 2 * FULL_BARS]
    np.testing.assert_allclose(avg2, 100.0 * (k + 1))
    # pct = 100·(300(k+1))/(100(k+1)) - 100 = +200 on every bar.
    pct2 = res.metadata["pct_of_ave"].to_numpy()[FULL_BARS : 2 * FULL_BARS]
    np.testing.assert_allclose(pct2, np.full(FULL_BARS, 200.0))
    above2 = res.metadata["above_ref"].to_numpy()[FULL_BARS : 2 * FULL_BARS]
    np.testing.assert_allclose(above2, np.ones(FULL_BARS))


def test_third_session_average_is_expanding_mean_of_prior_two():
    res = RvolByTime().compute(_three_full_sessions())
    k = np.arange(FULL_BARS, dtype=float)
    # mean(100(k+1), 300(k+1)) = 200(k+1); CV₃ = 200(k+1) -> pct = 0 exactly.
    avg3 = res.metadata["avg_cum_vol_prior"].to_numpy()[2 * FULL_BARS :]
    np.testing.assert_allclose(avg3, 200.0 * (k + 1))
    pct3 = res.metadata["pct_of_ave"].to_numpy()[2 * FULL_BARS :]
    np.testing.assert_allclose(pct3, np.zeros(FULL_BARS))
    above3 = res.metadata["above_ref"].to_numpy()[2 * FULL_BARS :]
    np.testing.assert_allclose(above3, np.zeros(FULL_BARS))


def test_todays_volume_never_enters_its_own_average():
    """THE pin (Lead prompt): today is strictly excluded from its own average."""
    base = _three_full_sessions()
    boosted = base.copy()
    # Scale session 3's volume 10x: 200 -> 2000 per bar.
    boosted.iloc[2 * FULL_BARS :, boosted.columns.get_loc("volume")] = 2000.0
    res_a = RvolByTime().compute(base)
    res_b = RvolByTime().compute(boosted)
    # Session 3's own average is untouched by session 3's volume...
    np.testing.assert_allclose(
        res_a.metadata["avg_cum_vol_prior"].to_numpy()[2 * FULL_BARS :],
        res_b.metadata["avg_cum_vol_prior"].to_numpy()[2 * FULL_BARS :],
    )
    # ...while its pct moves: 100·2000(k+1)/(200(k+1)) - 100 = +900.
    np.testing.assert_allclose(
        res_b.metadata["pct_of_ave"].to_numpy()[2 * FULL_BARS :],
        np.full(FULL_BARS, 900.0),
    )
    # Sessions 1-2 are bitwise unaffected (nothing reads forward).
    for key in SUBPARTS:
        np.testing.assert_allclose(
            res_a.metadata[key].to_numpy()[: 2 * FULL_BARS],
            res_b.metadata[key].to_numpy()[: 2 * FULL_BARS],
            equal_nan=True,
        )


# --- half-day handling (same-minute matching, fewer minutes) -----------------


def test_half_day_afternoon_minutes_average_over_sessions_that_have_them():
    res = RvolByTime().compute(_half_day_middle())
    k = np.arange(FULL_BARS, dtype=float)
    s3 = slice(FULL_BARS + HALF_BARS, None)
    avg3 = res.metadata["avg_cum_vol_prior"].to_numpy()[s3]
    pct3 = res.metadata["pct_of_ave"].to_numpy()[s3]
    # Morning minutes (k < 7): both priors have the minute -> avg = 200(k+1).
    np.testing.assert_allclose(avg3[:HALF_BARS], 200.0 * (k[:HALF_BARS] + 1))
    np.testing.assert_allclose(pct3[:HALF_BARS], np.zeros(HALF_BARS))
    # Afternoon minutes (k >= 7): only session 1 has them -> avg = 100(k+1),
    # pct = 100·200(k+1)/(100(k+1)) - 100 = +100 exactly.
    np.testing.assert_allclose(avg3[HALF_BARS:], 100.0 * (k[HALF_BARS:] + 1))
    np.testing.assert_allclose(pct3[HALF_BARS:], np.full(FULL_BARS - HALF_BARS, 100.0))


def test_above_ref_is_strictly_greater_than_reference():
    # The half-day afternoon pins pct at exactly +100: the script's gate is
    # `percentOfAve > referencePercentage` (strict), so above_ref must be 0.
    res = RvolByTime().compute(_half_day_middle())
    above3 = res.metadata["above_ref"].to_numpy()[FULL_BARS + HALF_BARS :]
    np.testing.assert_allclose(above3[HALF_BARS:], np.zeros(FULL_BARS - HALF_BARS))


# --- window_sessions: traced optional rolling variant ------------------------


def test_window_sessions_rolls_over_last_n_prior_sessions():
    df = pd.concat(
        [
            _session("2026-06-01", 100.0),
            _session("2026-06-02", 300.0),
            _session("2026-06-03", 200.0),
            _session("2026-06-04", 400.0),
        ]
    )
    s4 = slice(3 * FULL_BARS, None)
    # Expanding (default): avg₄ = mean(100,300,200)(k+1) = 200(k+1) -> pct=100.
    exp = RvolByTime().compute(df)
    np.testing.assert_allclose(exp.metadata["pct_of_ave"].to_numpy()[s4], np.full(FULL_BARS, 100.0))
    # Rolling last-2 prior sessions: avg₄ = mean(300,200)(k+1) = 250(k+1)
    # -> pct = 100·400/250 - 100 = +60.
    roll = RvolByTime(RvolByTimeParams(window_sessions=2)).compute(df)
    np.testing.assert_allclose(roll.metadata["pct_of_ave"].to_numpy()[s4], np.full(FULL_BARS, 60.0))
    assert roll.params["window_sessions"] == 2


# --- timezone handling -------------------------------------------------------


def test_tz_naive_index_is_treated_as_et_wall_clock():
    aware = _three_full_sessions()
    naive = aware.copy()
    naive.index = aware.index.tz_convert("America/New_York").tz_localize(None)
    res_a = RvolByTime().compute(aware)
    res_n = RvolByTime().compute(naive)
    for key in SUBPARTS:
        np.testing.assert_allclose(
            res_a.metadata[key].to_numpy(),
            res_n.metadata[key].to_numpy(),
            equal_nan=True,
        )


# --- causality / no look-ahead -----------------------------------------------


def test_causal_prefix_stability():
    # Value at bar t must not change when future bars are appended/truncated —
    # cut mid-session-3 so the truncated frame ends on a partial session.
    df = _three_full_sessions()
    cut = 2 * FULL_BARS + 5
    full = RvolByTime().compute(df)
    trunc = RvolByTime().compute(df.iloc[:cut])
    for key in SUBPARTS:
        np.testing.assert_allclose(
            full.metadata[key].iloc[:cut].to_numpy(),
            trunc.metadata[key].to_numpy(),
            equal_nan=True,
            err_msg=f"non-causal {key}",
        )
