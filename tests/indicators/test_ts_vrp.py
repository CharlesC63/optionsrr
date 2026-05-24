"""Tests for LOCK-019 TS-VRP indicator (post schema-resolution: persisted snake_case columns)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.ts_vrp import TSVRPIndicator


def _make_df(n: int = 80, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    return pd.DataFrame(
        {
            "atm_iv_30d": rng.uniform(0.10, 0.40, size=n),
            "atm_iv_60d": rng.uniform(0.10, 0.40, size=n),
            "iv_30d_smv": rng.uniform(0.10, 0.40, size=n),
            "hv_30d": rng.uniform(0.05, 0.30, size=n),
        }
    )


def test_smoke_returns_indicator_result_with_both_series() -> None:
    df = _make_df()
    result = TSVRPIndicator().compute(df)
    assert isinstance(result, IndicatorResult)
    assert result.name == "ts_vrp"
    assert isinstance(result.metadata["ts_vrp_ratio"], pd.Series)
    assert isinstance(result.metadata["vrp_adj_zscore"], pd.Series)
    assert len(result.metadata["ts_vrp_ratio"]) == len(df)
    assert len(result.metadata["vrp_adj_zscore"]) == len(df)


def test_ts_vrp_ratio_hand_computed() -> None:
    df = pd.DataFrame(
        {
            "atm_iv_30d": [0.20, 0.30, 0.15],
            "atm_iv_60d": [0.10, 0.20, 0.30],
            "iv_30d_smv": [0.2, 0.2, 0.2],
            "hv_30d": [0.1, 0.1, 0.1],
        }
    )
    result = TSVRPIndicator().compute(df)
    expected = pd.Series([2.0, 1.5, 0.5], name="ts_vrp_ratio")
    pd.testing.assert_series_equal(result.metadata["ts_vrp_ratio"], expected)


def test_vrp_adj_zscore_hand_computed_short_window() -> None:
    df = pd.DataFrame(
        {
            "atm_iv_30d": [0.1] * 5,
            "atm_iv_60d": [0.1] * 5,
            "iv_30d_smv": [0.10, 0.20, 0.30, 0.40, 0.50],
            "hv_30d": [0.10, 0.10, 0.10, 0.10, 0.10],
        }
    )
    result = TSVRPIndicator(zscore_window=5, min_periods=3).compute(df)
    z = result.metadata["vrp_adj_zscore"]
    # ratios are [1, 2, 3, 4, 5]
    # at index 2: window=[1,2,3], mean=2, std(ddof=0)=sqrt(2/3) ~ 0.8165
    # z = (3 - 2) / 0.8165 = 1.2247
    assert pd.isna(z.iloc[0])
    assert pd.isna(z.iloc[1])
    assert z.iloc[2] == pytest.approx(1.2247, rel=1e-3)
    # at index 4: window=[1,2,3,4,5], mean=3, std=sqrt(2)~1.4142
    # z = (5-3)/1.4142 = 1.4142
    assert z.iloc[4] == pytest.approx(1.4142, rel=1e-3)


def test_zero_in_atm_iv_60d_yields_nan() -> None:
    df = _make_df(n=30)
    df.loc[5, "atm_iv_60d"] = 0.0
    result = TSVRPIndicator().compute(df)
    assert pd.isna(result.metadata["ts_vrp_ratio"].iloc[5])


def test_negative_in_atm_iv_60d_yields_nan() -> None:
    df = _make_df(n=30)
    df.loc[7, "atm_iv_60d"] = -0.05
    result = TSVRPIndicator().compute(df)
    assert pd.isna(result.metadata["ts_vrp_ratio"].iloc[7])


def test_zero_in_hv_30d_yields_nan() -> None:
    df = _make_df(n=80)
    df.loc[40, "hv_30d"] = 0.0
    result = TSVRPIndicator().compute(df)
    assert pd.isna(result.metadata["vrp_adj_zscore"].iloc[40])


def test_nan_input_propagates_to_output() -> None:
    df = _make_df(n=30)
    df.loc[10, "atm_iv_30d"] = np.nan
    result = TSVRPIndicator().compute(df)
    assert pd.isna(result.metadata["ts_vrp_ratio"].iloc[10])


def test_missing_column_raises_key_error() -> None:
    df = pd.DataFrame(
        {
            "atm_iv_30d": [0.2],
            "atm_iv_60d": [0.1],
            "iv_30d_smv": [0.2],
            # hv_30d intentionally absent
        }
    )
    with pytest.raises(KeyError, match="hv_30d"):
        TSVRPIndicator().compute(df)


def test_empty_dataframe_returns_empty_series() -> None:
    df = pd.DataFrame(
        {"atm_iv_30d": [], "atm_iv_60d": [], "iv_30d_smv": [], "hv_30d": []},
        dtype="float64",
    )
    result = TSVRPIndicator().compute(df)
    assert len(result.metadata["ts_vrp_ratio"]) == 0
    assert len(result.metadata["vrp_adj_zscore"]) == 0


def test_min_periods_unsatisfied_yields_leading_nans() -> None:
    df = _make_df(n=10)
    result = TSVRPIndicator(zscore_window=5, min_periods=4).compute(df)
    z = result.metadata["vrp_adj_zscore"]
    assert pd.isna(z.iloc[0])
    assert pd.isna(z.iloc[1])
    assert pd.isna(z.iloc[2])


def test_custom_zscore_window_respected() -> None:
    df = _make_df(n=200, seed=1)
    res_short = TSVRPIndicator(zscore_window=10, min_periods=5).compute(df)
    res_long = TSVRPIndicator(zscore_window=100, min_periods=20).compute(df)
    assert not res_short.metadata["vrp_adj_zscore"].equals(res_long.metadata["vrp_adj_zscore"])
    assert res_short.params["zscore_window"] == 10
    assert res_long.params["zscore_window"] == 100


def test_output_series_names_match_feature_slots() -> None:
    df = _make_df()
    result = TSVRPIndicator().compute(df)
    assert result.metadata["ts_vrp_ratio"].name == "ts_vrp_ratio"
    assert result.metadata["vrp_adj_zscore"].name == "vrp_adj_zscore"


def test_constant_ratio_yields_nan_or_zero_zscore() -> None:
    n = 80
    df = pd.DataFrame(
        {
            "atm_iv_30d": [0.2] * n,
            "atm_iv_60d": [0.1] * n,
            "iv_30d_smv": [0.2] * n,
            "hv_30d": [0.1] * n,
        }
    )
    result = TSVRPIndicator(zscore_window=20, min_periods=10).compute(df)
    z = result.metadata["vrp_adj_zscore"]
    last = z.iloc[-1]
    assert pd.isna(last) or last == 0.0


def test_indicator_name_attribute() -> None:
    assert TSVRPIndicator.name == "ts_vrp"
    assert TSVRPIndicator().name == "ts_vrp"


def test_input_dataframe_not_mutated() -> None:
    df = _make_df(n=20)
    snapshot = df.copy(deep=True)
    TSVRPIndicator().compute(df)
    pd.testing.assert_frame_equal(df, snapshot)


def test_required_columns_match_persisted_schema() -> None:
    """Drift test: every column in REQUIRED_COLUMNS must appear in the
    persisted schema artifact. If someone renames an ingest column without
    updating the indicator, this catches it cheaply."""
    artifact = Path(__file__).resolve().parents[1] / "data" / "orats_cores_schema.txt"
    text = artifact.read_text()
    for col in TSVRPIndicator.REQUIRED_COLUMNS:
        assert col in text, (
            f"TSVRPIndicator.REQUIRED_COLUMNS contains {col!r} but it is not "
            f"mentioned in {artifact} — schema drift?"
        )
