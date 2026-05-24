"""LOCK-020 S-SKEW indicator tests (memo §LOCK-010)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.s_skew import SSkewIndicator


def _make_df(n: int = 80, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "dlt25Iv30d": rng.uniform(0.08, 0.14, size=n),
            "dlt75Iv30d": rng.uniform(0.08, 0.14, size=n),
        }
    )


def test_smoke_returns_indicator_result_with_both_series() -> None:
    df = _make_df()
    result = SSkewIndicator().compute(df)
    assert isinstance(result, IndicatorResult)
    assert result.name == "s_skew"
    assert isinstance(result.metadata["skew_25d_spread"], pd.Series)
    assert isinstance(result.metadata["skew_zscore"], pd.Series)
    assert len(result.metadata["skew_25d_spread"]) == len(df)
    assert len(result.metadata["skew_zscore"]) == len(df)


def test_skew_25d_spread_hand_computed() -> None:
    df = pd.DataFrame(
        {
            "dlt25Iv30d": [0.10, 0.12, 0.09],
            "dlt75Iv30d": [0.08, 0.14, 0.11],
        }
    )
    result = SSkewIndicator().compute(df)
    expected = pd.Series([0.02, -0.02, -0.02], name="skew_25d_spread")
    pd.testing.assert_series_equal(result.metadata["skew_25d_spread"], expected)


def test_skew_zscore_hand_computed_short_window() -> None:
    # spreads: [1,2,3,4,5] (scaled 0.01)
    df = pd.DataFrame(
        {
            "dlt25Iv30d": [0.11, 0.12, 0.13, 0.14, 0.15],
            "dlt75Iv30d": [0.10, 0.10, 0.10, 0.10, 0.10],
        }
    )
    result = SSkewIndicator(zscore_window=5, min_periods=3).compute(df)
    z = result.metadata["skew_zscore"]
    # spreads = [0.01, 0.02, 0.03, 0.04, 0.05]
    # at index 2: window=[0.01,0.02,0.03], mean=0.02, std(ddof=0)=sqrt(2/3)*0.01 ~ 0.008165
    # z = (0.03 - 0.02) / 0.008165 ≈ 1.2247
    assert pd.isna(z.iloc[0])
    assert pd.isna(z.iloc[1])
    assert z.iloc[2] == pytest.approx(1.2247, rel=1e-3)
    assert z.iloc[4] == pytest.approx(1.4142, rel=1e-3)


def test_sign_dlt25_greater_yields_positive_spread() -> None:
    df = pd.DataFrame({"dlt25Iv30d": [0.15], "dlt75Iv30d": [0.10]})
    result = SSkewIndicator().compute(df)
    assert result.metadata["skew_25d_spread"].iloc[0] == pytest.approx(0.05)


def test_sign_dlt75_greater_yields_negative_spread() -> None:
    df = pd.DataFrame({"dlt25Iv30d": [0.10], "dlt75Iv30d": [0.15]})
    result = SSkewIndicator().compute(df)
    assert result.metadata["skew_25d_spread"].iloc[0] == pytest.approx(-0.05)


def test_nan_propagation() -> None:
    df = _make_df(n=30)
    df.loc[10, "dlt25Iv30d"] = np.nan
    df.loc[15, "dlt75Iv30d"] = np.nan
    result = SSkewIndicator().compute(df)
    assert pd.isna(result.metadata["skew_25d_spread"].iloc[10])
    assert pd.isna(result.metadata["skew_25d_spread"].iloc[15])


def test_missing_dlt25_raises() -> None:
    df = pd.DataFrame({"dlt75Iv30d": [0.10]})
    with pytest.raises(KeyError, match="dlt25Iv30d"):
        SSkewIndicator().compute(df)


def test_missing_dlt75_raises() -> None:
    df = pd.DataFrame({"dlt25Iv30d": [0.10]})
    with pytest.raises(KeyError, match="dlt75Iv30d"):
        SSkewIndicator().compute(df)


def test_missing_both_lists_both() -> None:
    df = pd.DataFrame({"other": [1.0]})
    with pytest.raises(KeyError) as exc_info:
        SSkewIndicator().compute(df)
    msg = str(exc_info.value)
    assert "dlt25Iv30d" in msg and "dlt75Iv30d" in msg


def test_empty_dataframe() -> None:
    df = pd.DataFrame({"dlt25Iv30d": [], "dlt75Iv30d": []}, dtype="float64")
    result = SSkewIndicator().compute(df)
    assert len(result.metadata["skew_25d_spread"]) == 0
    assert len(result.metadata["skew_zscore"]) == 0


def test_min_periods_leading_nans() -> None:
    df = _make_df(n=10)
    result = SSkewIndicator(zscore_window=5, min_periods=4).compute(df)
    z = result.metadata["skew_zscore"]
    assert pd.isna(z.iloc[0])
    assert pd.isna(z.iloc[1])
    assert pd.isna(z.iloc[2])


def test_custom_zscore_window_respected() -> None:
    df = _make_df(n=200, seed=3)
    res_short = SSkewIndicator(zscore_window=10, min_periods=5).compute(df)
    res_long = SSkewIndicator(zscore_window=100, min_periods=20).compute(df)
    assert not res_short.metadata["skew_zscore"].equals(res_long.metadata["skew_zscore"])
    assert res_short.params["zscore_window"] == 10
    assert res_long.params["zscore_window"] == 100


def test_output_series_names() -> None:
    df = _make_df()
    result = SSkewIndicator().compute(df)
    assert result.metadata["skew_25d_spread"].name == "skew_25d_spread"
    assert result.metadata["skew_zscore"].name == "skew_zscore"


def test_indicator_name_attribute() -> None:
    assert SSkewIndicator.name == "s_skew"
    assert SSkewIndicator().name == "s_skew"


def test_pr_q4_fix_probe_parity() -> None:
    """PR-Q.4-fix probe 2026-05-24 SPY 2024-07-15: dlt25Iv30d=0.10485,
    dlt75Iv30d=0.12285 → skew_25d_spread ≈ -0.018.
    """
    df = pd.DataFrame({"dlt25Iv30d": [0.10485], "dlt75Iv30d": [0.12285]})
    result = SSkewIndicator().compute(df)
    assert result.metadata["skew_25d_spread"].iloc[0] == pytest.approx(-0.018, abs=1e-4)


def test_input_dataframe_not_mutated() -> None:
    df = _make_df(n=20)
    snapshot = df.copy(deep=True)
    SSkewIndicator().compute(df)
    pd.testing.assert_frame_equal(df, snapshot)
