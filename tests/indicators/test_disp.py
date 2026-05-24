"""LOCK-022 DISP indicator tests (memo §LOCK-009)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.disp import DISPIndicator


def _panel(n_dates: int = 60, tickers: list[str] | None = None, seed: int = 0) -> pd.DataFrame:
    tickers = tickers or ["SPY", "QQQ", "IWM", "DIA", "XLK"]
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n_dates, freq="B").strftime("%Y-%m-%d")
    rows = []
    for d in dates:
        for t in tickers:
            rows.append(
                {"trade_date": d, "ticker": t, "atm_iv_30d": float(rng.uniform(0.10, 0.30))}
            )
    return pd.DataFrame(rows)


def test_smoke_returns_indicator_result_with_all_three_series() -> None:
    df = _panel()
    result = DISPIndicator().compute(df)
    assert isinstance(result, IndicatorResult)
    assert result.name == "disp"
    for k in ("disp_raw", "disp_zscore", "disp_pctile"):
        assert isinstance(result.metadata[k], pd.Series), k


def test_disp_raw_hand_computed_cross_sectional_std() -> None:
    df = pd.DataFrame(
        [
            {"trade_date": "2024-01-02", "ticker": "A", "atm_iv_30d": 0.10},
            {"trade_date": "2024-01-02", "ticker": "B", "atm_iv_30d": 0.20},
            {"trade_date": "2024-01-02", "ticker": "C", "atm_iv_30d": 0.30},
            {"trade_date": "2024-01-02", "ticker": "D", "atm_iv_30d": 0.40},
            {"trade_date": "2024-01-02", "ticker": "E", "atm_iv_30d": 0.50},
        ]
    )
    result = DISPIndicator(min_constituents=5).compute(df)
    # std(ddof=0) of [0.1,0.2,0.3,0.4,0.5] = sqrt(0.02) ≈ 0.14142
    assert result.metadata["disp_raw"].iloc[0] == pytest.approx(np.sqrt(0.02), rel=1e-6)


def test_disp_zscore_hand_computed_short_window() -> None:
    # Build 5 dates where cross-sectional std rises linearly: 0.01, 0.02, ...
    rows = []
    bases = [0.10, 0.20, 0.30, 0.40, 0.50]  # std-source spread per date
    for di, base in enumerate(bases):
        date = f"2024-01-{di + 2:02d}"
        for t in ["A", "B", "C", "D", "E"]:
            # std(ddof=0) of an arithmetic seq scales with base/2; just use linear ramp.
            offset = {"A": 0.0, "B": base, "C": 2 * base, "D": 3 * base, "E": 4 * base}[t]
            rows.append({"trade_date": date, "ticker": t, "atm_iv_30d": 0.10 + offset})
    df = pd.DataFrame(rows)
    result = DISPIndicator(zscore_window=5, min_periods_z=3, min_constituents=5).compute(df)
    z = result.metadata["disp_zscore"]
    assert pd.isna(z.iloc[0])
    assert pd.isna(z.iloc[1])
    # Last entry is the max of the linearly-increasing series -> positive z
    assert z.iloc[-1] > 0


def test_disp_pctile_hand_computed() -> None:
    """A strictly-increasing disp_raw makes the last percentile rank == 1.0.

    Built by widening the cross-section linearly each day: every ticker's
    distance from the mean grows with ``di``, so the cross-sectional std
    rises monotonically.
    """
    rows = []
    for di in range(70):
        date = pd.Timestamp("2024-01-01") + pd.tseries.offsets.BDay(di)
        d = date.strftime("%Y-%m-%d")
        # Multiplier widens each day: cross-section std scales with `di + 1`.
        for ti, t in enumerate("ABCDE"):
            rows.append(
                {
                    "trade_date": d,
                    "ticker": t,
                    "atm_iv_30d": 0.20 + ti * 0.01 * (di + 1),
                }
            )
    df = pd.DataFrame(rows)
    result = DISPIndicator(pctile_window=20, min_periods_p=10, min_constituents=5).compute(df)
    last_pct = result.metadata["disp_pctile"].iloc[-1]
    assert last_pct == pytest.approx(1.0, abs=1e-9)


def test_constituents_filter_respected() -> None:
    df = _panel(tickers=["SPY", "QQQ", "JUNK1", "JUNK2", "JUNK3"])
    result = DISPIndicator(constituents=["SPY", "QQQ"], min_constituents=2).compute(df)
    # disp_raw must reflect std over only SPY+QQQ — same as filtering by hand.
    expected = (
        df[df["ticker"].isin(["SPY", "QQQ"])]
        .groupby("trade_date")["atm_iv_30d"]
        .std(ddof=0)
        .sort_index()
    )
    pd.testing.assert_series_equal(
        result.metadata["disp_raw"].rename(None),
        expected.rename(None),
        check_names=False,
    )


def test_constituents_filter_drops_unknown_tickers_silently() -> None:
    df = _panel(tickers=["SPY", "QQQ", "IWM"])
    DISPIndicator(constituents=["SPY", "QQQ", "DOESNOTEXIST"], min_constituents=2).compute(df)


def test_min_constituents_floor_masks_to_nan() -> None:
    df = pd.DataFrame(
        [
            {"trade_date": "2024-01-02", "ticker": "A", "atm_iv_30d": 0.10},
            {"trade_date": "2024-01-02", "ticker": "B", "atm_iv_30d": 0.20},
        ]
    )
    result = DISPIndicator(min_constituents=5).compute(df)
    assert pd.isna(result.metadata["disp_raw"].iloc[0])


def test_missing_required_column_raises() -> None:
    df = pd.DataFrame({"trade_date": ["2024-01-02"], "ticker": ["SPY"], "other": [0.1]})
    with pytest.raises(KeyError, match="atm_iv_30d"):
        DISPIndicator().compute(df)


def test_flat_df_auto_promoted_to_multiindex() -> None:
    df = _panel()
    assert not isinstance(df.index, pd.MultiIndex)
    DISPIndicator(min_constituents=2).compute(df)  # no exception


def test_multiindex_input_accepted() -> None:
    df = _panel().set_index(["trade_date", "ticker"]).sort_index()
    assert isinstance(df.index, pd.MultiIndex)
    DISPIndicator(min_constituents=2).compute(df)  # no exception


def test_bad_input_shape_raises_value_error() -> None:
    df = pd.DataFrame({"atm_iv_30d": [0.1, 0.2]})  # no trade_date / ticker
    with pytest.raises(ValueError, match="trade_date.*ticker"):
        DISPIndicator().compute(df)


def test_empty_dataframe_returns_empty_series() -> None:
    df = pd.DataFrame({"trade_date": [], "ticker": [], "atm_iv_30d": []}, dtype="object")
    df["atm_iv_30d"] = df["atm_iv_30d"].astype("float64")
    result = DISPIndicator(min_constituents=1).compute(df)
    assert len(result.metadata["disp_raw"]) == 0
    assert len(result.metadata["disp_zscore"]) == 0


def test_nan_treated_as_missing_not_zero() -> None:
    # 5 tickers, but one is NaN — count drops to 4, below default
    # min_constituents=5, so disp_raw at that date is NaN.
    df = pd.DataFrame(
        [
            {"trade_date": "2024-01-02", "ticker": t, "atm_iv_30d": v}
            for t, v in [("A", 0.1), ("B", 0.2), ("C", 0.3), ("D", 0.4), ("E", np.nan)]
        ]
    )
    result = DISPIndicator(min_constituents=5).compute(df)
    assert pd.isna(result.metadata["disp_raw"].iloc[0])


def test_all_constant_cross_section_yields_zero() -> None:
    df = pd.DataFrame(
        [{"trade_date": "2024-01-02", "ticker": t, "atm_iv_30d": 0.20} for t in "ABCDE"]
    )
    result = DISPIndicator(min_constituents=5).compute(df)
    assert result.metadata["disp_raw"].iloc[0] == pytest.approx(0.0)


def test_single_ticker_post_filter_yields_nan() -> None:
    df = _panel(tickers=["SPY", "QQQ", "IWM"])
    result = DISPIndicator(constituents=["SPY"], min_constituents=5).compute(df)
    assert result.metadata["disp_raw"].isna().all()


def test_name_attribute_and_output_series_names() -> None:
    assert DISPIndicator.name == "disp"
    df = _panel()
    result = DISPIndicator(min_constituents=2).compute(df)
    assert result.metadata["disp_raw"].name == "disp_raw"
    assert result.metadata["disp_zscore"].name == "disp_zscore"
    assert result.metadata["disp_pctile"].name == "disp_pctile"
