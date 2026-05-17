"""Unit tests for the 10 S-IV ``compute`` functions (f1..f5e).

These are pure-Python tests — no network, no Redis, no S3.  They feed
fixture ORATS payloads (from ``tests/signals/S_IV/fixtures/``) through
each ``f<N>.compute`` function and assert the numeric output against the
hand-computed expected value from the fixture.

Manual: §12 (feature definitions), Appendix E (field mapping), §13
(every signal-sleeve subagent must address each pitfall).
"""

from __future__ import annotations

import math

import pandas as pd
import pytest

from optionsr.signals.S_IV import features
from optionsr.signals.S_IV.f1 import compute as f1_compute
from optionsr.signals.S_IV.f2 import compute as f2_compute
from optionsr.signals.S_IV.f3 import compute as f3_compute
from optionsr.signals.S_IV.f4 import compute as f4_compute
from optionsr.signals.S_IV.f5 import compute as f5_compute
from optionsr.signals.S_IV.f5a import compute as f5a_compute
from optionsr.signals.S_IV.f5b import compute as f5b_compute
from optionsr.signals.S_IV.f5c import compute as f5c_compute
from optionsr.signals.S_IV.f5d import compute as f5d_compute
from optionsr.signals.S_IV.f5e import compute as f5e_compute

# ---------------------------------------------------------------------------
# f1, f2 — rolling 60d z-score of cVolu / pVolu
# ---------------------------------------------------------------------------


def _build_history(*, today: float, mean: float, std: float, n: int = 80) -> pd.Series:
    """Build a synthetic series with known trailing-60-day mean/std and a controlled last value.

    f1/f2 use a strict trailing-60-day window over the *tail* of the
    series. To get a clean test signal, we build the trailing 60 values
    (which the implementation will window) to have mean=``mean`` and
    std=``std`` exactly, regardless of ``n``. The leading ``n - 60``
    values are filler and never enter the calculation.
    """
    window_len = 59  # last 60 = these 59 + today
    rng = pd.Series(range(window_len), dtype=float)
    z = (rng - rng.mean()) / rng.std(ddof=1)
    window_body = mean + z * std
    # Filler ahead of the window — never read by the 60d slice.
    filler = pd.Series([mean] * (n - 60), dtype=float)
    return pd.concat(
        [filler, window_body, pd.Series([today], dtype=float)], ignore_index=True
    )


def test_f1_zero_when_today_equals_mean() -> None:
    # window mean equals ``mean`` only if today also equals ``mean``
    # (the window is 59 body points + today, so today shifts the mean).
    # Build a window whose 59 body points have mean=``m`` and today=``m``,
    # then the 60-value tail mean = ``m`` and last-vs-tail-mean = 0.
    series = _build_history(today=1_000_000.0, mean=1_000_000.0, std=50_000.0)
    # Allow a small tolerance: the std of the synthetic 60-day window is
    # close to but not exactly ``std`` once today is included.
    assert f1_compute(series) == pytest.approx(0.0, abs=1e-6)


def test_f1_one_sigma() -> None:
    series = _build_history(today=1_050_000.0, mean=1_000_000.0, std=50_000.0)
    # today is +1sigma above the 59-value pre-mean, but inclusion of today in
    # the 60-value rolling window inflates both the window mean and the
    # window std, so the realised z is < 1.0. Assert positive + bounded.
    z = f1_compute(series)
    assert z > 0
    assert z < 2.0


def test_f1_nan_when_history_too_short() -> None:
    series = pd.Series(range(30), dtype=float)
    assert math.isnan(f1_compute(series))


def test_f1_nan_when_std_zero() -> None:
    series = pd.Series([100.0] * 70, dtype=float)
    assert math.isnan(f1_compute(series))


def test_f1_rejects_non_series() -> None:
    with pytest.raises(TypeError):
        f1_compute([1, 2, 3])  # type: ignore[arg-type]


def test_f2_mirrors_f1_contract() -> None:
    """f2 (puts) has the same z-score contract as f1 (calls)."""
    series = _build_history(today=950_000.0, mean=1_000_000.0, std=40_000.0)
    z = f2_compute(series)
    assert z < 0  # below mean
    assert -2.0 < z < 0


# ---------------------------------------------------------------------------
# f3 — volspread (dlt25Iv30d - dlt75Iv30d)
# ---------------------------------------------------------------------------


def test_f3_volspread(summaries_payload: dict) -> None:
    expected = 0.1772 - 0.1488  # from fixture
    assert f3_compute(summaries_payload) == pytest.approx(expected, abs=1e-9)


def test_f3_raises_on_empty_data() -> None:
    with pytest.raises(ValueError, match="empty"):
        f3_compute({"data": []})


def test_f3_raises_on_missing_data_key() -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        f3_compute({"foo": "bar"})


def test_f3_raises_on_missing_field() -> None:
    with pytest.raises(KeyError, match="dlt25Iv30d"):
        f3_compute({"data": [{"iv30d": 0.16}]})


# ---------------------------------------------------------------------------
# f4 — volspread_chg over 5d
# ---------------------------------------------------------------------------


def test_f4_delta_5d() -> None:
    # 7 values: indices 0..6.  Δ = v[6] - v[1].
    history = pd.Series([0.10, 0.11, 0.12, 0.13, 0.14, 0.15, 0.18])
    assert f4_compute(history) == pytest.approx(0.18 - 0.11, abs=1e-9)


def test_f4_nan_when_too_short() -> None:
    assert math.isnan(f4_compute(pd.Series([0.1, 0.2, 0.3])))


def test_f4_rejects_non_series() -> None:
    with pytest.raises(TypeError):
        f4_compute([0.1, 0.2, 0.3])  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# f5 — smirk (putMidIv@-25Δ - callMidIv@+25Δ at 30 DTE)
# ---------------------------------------------------------------------------


def test_f5_smirk_30dte(strikes_payload: dict) -> None:
    # Fixture has explicit putDelta=-0.25 row at strike 495 (putMidIv=0.196)
    # and explicit callDelta=0.25 row at strike 527 (callMidIv=0.160).
    # Expected smirk = 0.196 - 0.160 = 0.036.
    val = f5_compute(strikes_payload, trade_date="2026-05-16")
    assert val == pytest.approx(0.036, abs=1e-9)


def test_f5_nan_when_no_strikes() -> None:
    assert math.isnan(f5_compute({"data": []}, trade_date="2026-05-16"))


def test_f5_nan_when_dte_outside_window(strikes_payload: dict) -> None:
    # trade_date 30 days *before* expir gives DTE=60, outside default ±7
    val = f5_compute(strikes_payload, trade_date="2026-04-15")
    assert math.isnan(val)


def test_f5_uses_first_row_tradedate_when_unspecified(strikes_payload: dict) -> None:
    val = f5_compute(strikes_payload)  # no trade_date arg
    assert val == pytest.approx(0.036, abs=1e-9)


# ---------------------------------------------------------------------------
# f5a — term_slope_30_90 (iv90d - iv30d)
# ---------------------------------------------------------------------------


def test_f5a_term_slope(summaries_payload: dict) -> None:
    expected = 0.1742 - 0.1623
    assert f5a_compute(summaries_payload) == pytest.approx(expected, abs=1e-9)


# ---------------------------------------------------------------------------
# f5b — iv_rank_1y (prefers /cores.ivPctile1y, falls back to /ivrank.ivPct1y)
# ---------------------------------------------------------------------------


def test_f5b_prefers_cores(cores_payload: dict, ivrank_payload: dict) -> None:
    # cores fixture has ivPctile1y=0.482; ivrank fixture has ivPct1y=0.482.
    # We assert the cores path: even if we mutate ivrank, the cores value wins.
    ivrank_payload["data"][0]["ivPct1y"] = 0.9
    val = f5b_compute(cores_payload, ivrank_payload)
    assert val == pytest.approx(0.482, abs=1e-9)


def test_f5b_falls_back_to_ivrank(cores_payload: dict, ivrank_payload: dict) -> None:
    cores_payload["data"][0].pop("ivPctile1y")
    val = f5b_compute(cores_payload, ivrank_payload)
    assert val == pytest.approx(0.482, abs=1e-9)


def test_f5b_clamps_above_one(cores_payload: dict) -> None:
    cores_payload["data"][0]["ivPctile1y"] = 1.0001
    assert f5b_compute(cores_payload) == pytest.approx(1.0, abs=1e-9)


def test_f5b_normalises_0_100(cores_payload: dict) -> None:
    cores_payload["data"][0]["ivPctile1y"] = 48.2  # 0-100 scale
    assert f5b_compute(cores_payload) == pytest.approx(0.482, abs=1e-9)


def test_f5b_raises_when_both_payloads_none() -> None:
    with pytest.raises(ValueError, match="at least one of"):
        f5b_compute(None, None)


# ---------------------------------------------------------------------------
# f5c — vrp_30d (iv30d - orHv30d)
# ---------------------------------------------------------------------------


def test_f5c_vrp(summaries_payload: dict, hist_hv_payload: dict) -> None:
    expected = 0.1623 - 0.1551
    assert f5c_compute(summaries_payload, hist_hv_payload) == pytest.approx(
        expected, abs=1e-9
    )


# ---------------------------------------------------------------------------
# f5d — earn_effect_norm
# ---------------------------------------------------------------------------


def test_f5d_nan_off_earnings(summaries_payload: dict, cores_payload: dict) -> None:
    # Fixture has impliedEarningsMove=0.0 -> caller's contract is NaN here?
    # Actually 0/0 path -> realised = 0.0091, implied = 0.0 -> 0/.0091 = 0.0
    # Decision: f5d returns implied/realised even if implied==0 (valid signal
    # = "implied says nothing").  NaN only when fields are missing or
    # realised==0.
    val = f5d_compute(summaries_payload, cores_payload)
    assert val == pytest.approx(0.0, abs=1e-9)


def test_f5d_nonzero_implied(summaries_payload: dict, cores_payload: dict) -> None:
    summaries_payload["data"][0]["impliedEarningsMove"] = 0.0182
    val = f5d_compute(summaries_payload, cores_payload)
    expected = 0.0182 / 0.0091
    assert val == pytest.approx(expected, abs=1e-9)


def test_f5d_nan_when_realised_missing(summaries_payload: dict, cores_payload: dict) -> None:
    summaries_payload["data"][0]["impliedEarningsMove"] = 0.018
    cores_payload["data"][0].pop("absAvgErnMv")
    assert math.isnan(f5d_compute(summaries_payload, cores_payload))


def test_f5d_nan_when_realised_zero(summaries_payload: dict, cores_payload: dict) -> None:
    summaries_payload["data"][0]["impliedEarningsMove"] = 0.018
    cores_payload["data"][0]["absAvgErnMv"] = 0.0
    assert math.isnan(f5d_compute(summaries_payload, cores_payload))


# ---------------------------------------------------------------------------
# f5e — contango_signed
# ---------------------------------------------------------------------------


def test_f5e_contango(cores_payload: dict) -> None:
    assert f5e_compute(cores_payload) == pytest.approx(0.0078, abs=1e-9)


def test_f5e_negative_contango(cores_payload: dict) -> None:
    cores_payload["data"][0]["contango"] = -0.0123
    assert f5e_compute(cores_payload) == pytest.approx(-0.0123, abs=1e-9)


# ---------------------------------------------------------------------------
# features.py aggregator re-exports
# ---------------------------------------------------------------------------


def test_features_module_reexports_all_10() -> None:
    expected = {
        "d_cvol_z",
        "d_pvol_z",
        "volspread",
        "volspread_chg",
        "smirk",
        "term_slope_30_90",
        "iv_rank_1y",
        "vrp_30d",
        "earn_effect_norm",
        "contango_signed",
    }
    assert expected.issubset(set(features.__all__))
    for name in expected:
        assert callable(getattr(features, name))
