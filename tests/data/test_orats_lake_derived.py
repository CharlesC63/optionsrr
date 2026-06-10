"""Hermetic tests for the monies_forecast read-time derived columns.

Covers ``orats_lake._derive_monies_forecast`` / ``_interp_atm_forecast_to_20``
(PR-EDGE-01-derived-columns): the ATM-50 forecast interpolated to 20 DTE, the
``iv_fcst_ratio = summaries.iv_30d_smv / forecast`` join, its trailing-252d
percentile, and the no-ATM WARN path. The recursive ``load_iv("summaries", ...)``
call is monkeypatched so these stay network/lake-free.
"""

from __future__ import annotations

import logging

import pandas as pd
import pytest

from optionsr.data import orats_lake
from optionsr.data.orats_lake import _derive_monies_forecast, _interp_atm_forecast_to_20

_D = "2024-04-01"


def _summaries(rows: list[tuple[str, float]]) -> pd.DataFrame:
    """A summaries frame with (trade_date, iv_30d_smv) pairs."""
    return pd.DataFrame(
        {"trade_date": [d for d, _ in rows], "ticker": "SPY", "iv_30d_smv": [v for _, v in rows]}
    )


def _patch_summaries(monkeypatch: pytest.MonkeyPatch, frame: pd.DataFrame) -> None:
    """Make the internal load_iv('summaries', ...) return `frame`, others empty."""

    def _loader(ticker, dataset, *, start, end, **kwargs):
        return frame.copy() if dataset == "summaries" else pd.DataFrame()

    monkeypatch.setattr(orats_lake, "load_iv", _loader)


def _derive(df: pd.DataFrame) -> pd.DataFrame:
    return _derive_monies_forecast(
        df,
        "SPY",
        pd.Timestamp(_D).date(),
        pd.Timestamp(_D).date(),
        out_uri=orats_lake.LAKE_OUT,
        cache_dir=None,
        client_factory=lambda: None,
    )


# --- _interp_atm_forecast_to_20 (the DTE interpolation primitive) ---------
def test_interp_exact_hit() -> None:
    g = pd.DataFrame({"tenor_days": [10, 20, 30], "iv_forecast": [0.10, 0.15, 0.20]})
    assert _interp_atm_forecast_to_20(g) == pytest.approx(0.15)


def test_interp_brackets_to_20() -> None:
    # 18 and 25 bracket 20 -> linear in DTE.
    g = pd.DataFrame({"tenor_days": [18, 25], "iv_forecast": [0.140, 0.160]})
    expected = 0.140 + (20 - 18) / (25 - 18) * (0.160 - 0.140)
    assert _interp_atm_forecast_to_20(g) == pytest.approx(expected)


def test_interp_nearest_within_window_then_nan() -> None:
    # Only a tenor 8 days away (<=10) -> nearest; only one 180 days away -> NaN.
    near = pd.DataFrame({"tenor_days": [28], "iv_forecast": [0.17]})
    assert _interp_atm_forecast_to_20(near) == pytest.approx(0.17)
    far = pd.DataFrame({"tenor_days": [200], "iv_forecast": [0.30]})
    assert pd.isna(_interp_atm_forecast_to_20(far))


# --- _derive_monies_forecast (ratio + broadcast + pctile + warn) ----------
def test_iv_fcst_ratio_basic(monkeypatch: pytest.MonkeyPatch) -> None:
    # One date: ATM (moneyness==50) at tenors 18 & 25 bracketing 20, plus wing rows
    # that must be ignored for the forecast but still receive the broadcast scalar.
    df = pd.DataFrame(
        [
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.140,
            },
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.160,
            },
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 0.0,
                "iv_forecast": 0.099,
            },
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 100.0,
                "iv_forecast": 0.299,
            },
        ]
    )
    _patch_summaries(monkeypatch, _summaries([(_D, 0.20)]))
    out = _derive(df)

    iv20 = 0.140 + (20 - 18) / (25 - 18) * (0.160 - 0.140)
    expected = 0.20 / iv20
    assert "iv_fcst_ratio" in out.columns
    # Every row of the date carries the same broadcast scalar (incl. the wing rows).
    assert len(out) == 4
    assert out["iv_fcst_ratio"].to_numpy() == pytest.approx([expected] * 4, abs=1e-9)


def test_iv_fcst_ratio_no_atm(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # ATM rows exist but their only tenor (200) is >10d from 20 -> no usable forecast.
    df = pd.DataFrame(
        [
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 200,
                "moneyness": 50.0,
                "iv_forecast": 0.18,
            }
        ]
    )
    _patch_summaries(monkeypatch, _summaries([(_D, 0.20)]))
    with caplog.at_level(logging.WARNING):
        out = _derive(df)
    assert out["iv_fcst_ratio"].isna().all()
    assert "orats_lake.iv_fcst_ratio.no_atm" in caplog.text


def test_iv_fcst_ratio_no_summaries(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # Valid ATM forecast but summaries window empty -> NaN + no_implied WARN.
    df = pd.DataFrame(
        [
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.140,
            },
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.160,
            },
        ]
    )
    _patch_summaries(monkeypatch, pd.DataFrame())
    with caplog.at_level(logging.WARNING):
        out = _derive(df)
    assert out["iv_fcst_ratio"].isna().all()
    assert "orats_lake.iv_fcst_ratio.no_implied" in caplog.text


def test_empty_frame_gets_typed_columns() -> None:
    out = _derive_monies_forecast(
        pd.DataFrame(columns=["trade_date", "ticker", "tenor_days", "moneyness", "iv_forecast"]),
        "SPY",
        pd.Timestamp(_D).date(),
        pd.Timestamp(_D).date(),
        out_uri=orats_lake.LAKE_OUT,
        cache_dir=None,
        client_factory=lambda: None,
    )
    assert "iv_fcst_ratio" in out.columns
    assert "iv_fcst_ratio_pctile_1y" in out.columns
    assert len(out) == 0


# ---------------------------------------------------------------------------
# LOOP-HARDEN-039 Item 4: coverage tripwire tests (S3-V5)
# ---------------------------------------------------------------------------


def _derive_window(df: pd.DataFrame, start_str: str, end_str: str) -> pd.DataFrame:
    """Call _derive_monies_forecast with an explicit start/end window."""
    return _derive_monies_forecast(
        df,
        "SPY",
        pd.Timestamp(start_str).date(),
        pd.Timestamp(end_str).date(),
        out_uri=orats_lake.LAKE_OUT,
        cache_dir=None,
        client_factory=lambda: None,
    )


def test_summaries_lag_warning_and_attr(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When summaries ends before requested end: warning fired, attr set to summaries max."""
    # Forecast frame: two dates (2024-04-01 and 2024-05-01).
    forecast_end = "2024-05-01"
    summaries_end = "2024-04-01"  # summaries lags by one month

    df = pd.DataFrame(
        [
            {
                "trade_date": "2024-04-01",
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.14,
            },
            {
                "trade_date": "2024-04-01",
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.16,
            },
            {
                "trade_date": "2024-05-01",
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.14,
            },
            {
                "trade_date": "2024-05-01",
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.16,
            },
        ]
    )
    # Summaries only covers 2024-04-01, not 2024-05-01.
    _patch_summaries(monkeypatch, _summaries([("2024-04-01", 0.20)]))

    with caplog.at_level(logging.WARNING):
        out = _derive_window(df, "2024-04-01", forecast_end)

    assert "orats_lake.iv_fcst_ratio.coverage_truncated" in caplog.text
    # attr must be set to the summaries max date
    assert "iv_fcst_ratio_coverage_end" in out.attrs
    assert out.attrs["iv_fcst_ratio_coverage_end"] == summaries_end
    # May row has NaN ratio (summaries lag); April row has a value
    apr_rows = out[out["trade_date"] == "2024-04-01"]
    may_rows = out[out["trade_date"] == "2024-05-01"]
    assert apr_rows["iv_fcst_ratio"].notna().all()
    assert may_rows["iv_fcst_ratio"].isna().all()


def test_full_coverage_no_warning_attr_set(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    """When summaries covers the full window: no summaries_lag warning; attr equals end."""
    end_str = "2024-04-01"
    df = pd.DataFrame(
        [
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.14,
            },
            {
                "trade_date": _D,
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.16,
            },
        ]
    )
    # Summaries covers through end_str exactly.
    _patch_summaries(monkeypatch, _summaries([(end_str, 0.20)]))

    with caplog.at_level(logging.WARNING):
        out = _derive_window(df, _D, end_str)

    assert "orats_lake.iv_fcst_ratio.coverage_truncated" not in caplog.text
    # attr is still set (to the summaries max = end)
    assert out.attrs.get("iv_fcst_ratio_coverage_end") == end_str


def test_iv_fcst_ratio_pctile_1y(monkeypatch: pytest.MonkeyPatch) -> None:
    # 300 trading days of ratios in [0.8, 1.5) with a unique global max on the last day.
    dates = pd.bdate_range("2023-01-02", periods=300).strftime("%Y-%m-%d").tolist()
    rng = __import__("random").Random(7)
    ratios = [round(0.8 + 0.7 * rng.random(), 6) for _ in range(300)]
    ratios[-1] = 1.6  # unique max -> its trailing-window rank must be 100
    # Hold the ATM forecast constant at 0.10 (tenors 18 & 25 both 0.10 -> interp 0.10),
    # so iv_fcst_ratio == iv_30d_smv / 0.10; set iv_30d_smv = ratio * 0.10 to hit the target.
    rows = []
    for d in dates:
        rows.append(
            {
                "trade_date": d,
                "ticker": "SPY",
                "tenor_days": 18,
                "moneyness": 50.0,
                "iv_forecast": 0.10,
            }
        )
        rows.append(
            {
                "trade_date": d,
                "ticker": "SPY",
                "tenor_days": 25,
                "moneyness": 50.0,
                "iv_forecast": 0.10,
            }
        )
    df = pd.DataFrame(rows)
    _patch_summaries(
        monkeypatch, _summaries([(d, r * 0.10) for d, r in zip(dates, ratios, strict=True)])
    )

    out = _derive_monies_forecast(
        df,
        "SPY",
        pd.Timestamp(dates[0]).date(),
        pd.Timestamp(dates[-1]).date(),
        out_uri=orats_lake.LAKE_OUT,
        cache_dir=None,
        client_factory=lambda: None,
    )
    pct = out.drop_duplicates("trade_date").sort_values("trade_date")["iv_fcst_ratio_pctile_1y"]
    nonnull = pct.dropna()
    assert len(nonnull) > 0
    assert (nonnull >= 0).all() and (nonnull <= 100).all()
    # The last day holds the unique global max -> top of its trailing window.
    assert pct.iloc[-1] == pytest.approx(100.0)
    # The warm-up (min_periods=63) leaves the first 62 days NaN.
    assert pct.iloc[:62].isna().all()
