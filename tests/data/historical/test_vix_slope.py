"""Tests for src/optionsr/data/historical/vix_slope.py.

No API calls.  All input data is generated synthetically in-test.

Covers:
  - compute_vix_slope: preferred path (M1/M2 columns present).
  - compute_vix_slope: fallback path (M1/M2 absent, uses iv90d / iv30d).
  - Slope formula correctness with hand-computed expected values.
  - NaN propagation when VX1 == 0 or input is NaN.
  - Empty input returns empty DataFrame.
  - fetch_vix_slope: reads input cores parquet from local cache, writes
    output slope parquet.
  - fetch_vix_slope: output cache hit on second call.
  - Parquet schema round-trip (dtypes).

Hand-computed slope values for the 10-row synthetic dataset:

  trade_date | iv30d (VX1) | iv90d (VX2) | slope = (VX2-VX1)/VX1
  ----------   -----------   -----------   ----------------------
  2023-01-03 |  0.20       |  0.24        | (0.24-0.20)/0.20 =  0.20
  2023-01-04 |  0.22       |  0.25        | (0.25-0.22)/0.22 ≈  0.13636
  2023-01-05 |  0.18       |  0.20        | (0.20-0.18)/0.18 ≈  0.11111
  2023-01-06 |  0.30       |  0.28        | (0.28-0.30)/0.30 ≈ -0.06667  (backwardation)
  2023-01-09 |  0.25       |  0.30        | (0.30-0.25)/0.25 =  0.20
  2023-01-10 |  0.21       |  0.23        | (0.23-0.21)/0.21 ≈  0.09524
  2023-01-11 |  0.19       |  0.22        | (0.22-0.19)/0.19 ≈  0.15789
  2023-01-12 |  0.17       |  0.19        | (0.19-0.17)/0.17 ≈  0.11765
  2023-01-13 |  0.15       |  0.17        | (0.17-0.15)/0.15 ≈  0.13333
  2023-01-17 |  0.16       |  0.18        | (0.18-0.16)/0.16 =  0.12500
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Synthetic data helpers
# ---------------------------------------------------------------------------

_DATES = [
    "2023-01-03",
    "2023-01-04",
    "2023-01-05",
    "2023-01-06",
    "2023-01-09",
    "2023-01-10",
    "2023-01-11",
    "2023-01-12",
    "2023-01-13",
    "2023-01-17",
]
_IV30D = [0.20, 0.22, 0.18, 0.30, 0.25, 0.21, 0.19, 0.17, 0.15, 0.16]
_IV90D = [0.24, 0.25, 0.20, 0.28, 0.30, 0.23, 0.22, 0.19, 0.17, 0.18]

# Hand-computed expected slopes
_EXPECTED_SLOPES = [(iv90 - iv30) / iv30 for iv30, iv90 in zip(_IV30D, _IV90D, strict=False)]


def _make_cores_df(ticker: str = "VIX") -> pd.DataFrame:
    """Synthetic VIX cores DataFrame (10 rows, fallback columns iv30d / iv90d)."""
    return pd.DataFrame(
        {
            "trade_date": _DATES,
            "ticker": [ticker] * 10,
            "iv_pctile1y": [0.5] * 10,
            "iv90d": _IV90D,
            "iv30d": _IV30D,
        }
    )


def _make_cores_with_m1m2(ticker: str = "VIX") -> pd.DataFrame:
    """Synthetic cores DataFrame with preferred-path M1/M2 columns."""
    df = _make_cores_df(ticker)
    # Add M1/M2 columns with slightly different values to confirm preferred path is taken
    df["atmIvM1"] = [v + 0.01 for v in _IV30D]
    df["atmIvM2"] = [v + 0.02 for v in _IV90D]
    return df


def _write_cores_parquet(path: Path, ticker: str = "VIX") -> None:
    df = _make_cores_df(ticker)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


# ---------------------------------------------------------------------------
# Unit: compute_vix_slope
# ---------------------------------------------------------------------------


class TestComputeVixSlope:
    def test_fallback_path_formula(self):
        """Fallback path (iv30d/iv90d) produces correct slope values."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = _make_cores_df("VIX")
        result = compute_vix_slope(df_cores, "VIX")

        assert len(result) == 10
        for i, expected in enumerate(_EXPECTED_SLOPES):
            assert result.iloc[i]["vix_slope"] == pytest.approx(
                expected, rel=1e-5
            ), f"Row {i}: expected slope {expected:.5f}, got {result.iloc[i]['vix_slope']:.5f}"

    def test_fallback_path_vx1_vx2_columns(self):
        """vx1 == iv30d, vx2 == iv90d in fallback path."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = _make_cores_df("VIX")
        result = compute_vix_slope(df_cores, "VIX")

        for i in range(10):
            assert result.iloc[i]["vx1"] == pytest.approx(_IV30D[i])
            assert result.iloc[i]["vx2"] == pytest.approx(_IV90D[i])

    def test_preferred_path_uses_m1_m2_columns(self):
        """When atmIvM1/atmIvM2 columns are present, preferred path is taken."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = _make_cores_with_m1m2("VIX")
        result = compute_vix_slope(df_cores, "VIX")

        # Preferred path uses atmIvM1/atmIvM2 — values differ from the fallback
        # (fallback would use iv30d/iv90d).  Just confirm vx1 matches atmIvM1.
        for i in range(10):
            expected_vx1 = _IV30D[i] + 0.01  # atmIvM1 = iv30d + 0.01
            assert result.iloc[i]["vx1"] == pytest.approx(expected_vx1, rel=1e-6), (
                f"Row {i}: preferred path vx1 should be atmIvM1={expected_vx1}, "
                f"got {result.iloc[i]['vx1']}"
            )

    def test_preferred_path_slope_formula(self):
        """Preferred path slope = (vx2 - vx1) / vx1 using M1/M2 columns."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = _make_cores_with_m1m2("VIX")
        result = compute_vix_slope(df_cores, "VIX")

        for i in range(10):
            vx1 = _IV30D[i] + 0.01
            vx2 = _IV90D[i] + 0.02
            expected = (vx2 - vx1) / vx1
            assert result.iloc[i]["vix_slope"] == pytest.approx(expected, rel=1e-5)

    def test_backwardation_produces_negative_slope(self):
        """Row with iv30d > iv90d (backwardation) must have negative slope."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = _make_cores_df("VIX")
        result = compute_vix_slope(df_cores, "VIX")

        # Row 3 (index 3): iv30d=0.30, iv90d=0.28 → slope < 0
        assert result.iloc[3]["vix_slope"] < 0.0

    def test_zero_vx1_produces_nan_slope(self):
        """Division by zero when VX1==0 must yield NaN, not error."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df = pd.DataFrame(
            {
                "trade_date": ["2023-01-03"],
                "ticker": ["VIX"],
                "iv_pctile1y": [0.5],
                "iv90d": [0.20],
                "iv30d": [0.0],  # VX1 = 0 → slope undefined
            }
        )
        result = compute_vix_slope(df, "VIX")
        assert len(result) == 1
        assert pd.isna(result.iloc[0]["vix_slope"])

    def test_nan_input_propagates_to_slope(self):
        """NaN in iv30d or iv90d propagates to vix_slope."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df = pd.DataFrame(
            {
                "trade_date": ["2023-01-03", "2023-01-04"],
                "ticker": ["VIX", "VIX"],
                "iv_pctile1y": [0.5, 0.5],
                "iv90d": [float("nan"), 0.25],
                "iv30d": [0.20, float("nan")],
            }
        )
        result = compute_vix_slope(df, "VIX")
        assert pd.isna(result.iloc[0]["vix_slope"])
        assert pd.isna(result.iloc[1]["vix_slope"])

    def test_empty_input_returns_empty_df(self):
        from optionsr.data.historical.vix_slope import compute_vix_slope

        result = compute_vix_slope(pd.DataFrame(), "VIX")
        assert len(result) == 0
        assert set(result.columns) == {"trade_date", "ticker", "vix_slope", "vx1", "vx2"}

    def test_output_schema_columns(self):
        from optionsr.data.historical.vix_slope import compute_vix_slope

        result = compute_vix_slope(_make_cores_df("VIX"), "VIX")
        assert list(result.columns) == ["trade_date", "ticker", "vix_slope", "vx1", "vx2"]

    def test_output_schema_dtypes(self):
        from optionsr.data.historical.vix_slope import compute_vix_slope

        result = compute_vix_slope(_make_cores_df("VIX"), "VIX")
        assert result["vix_slope"].dtype == "float64"
        assert result["vx1"].dtype == "float64"
        assert result["vx2"].dtype == "float64"
        assert result["trade_date"].dtype == object
        assert result["ticker"].dtype == object

    def test_sorted_ascending_by_trade_date(self):
        from optionsr.data.historical.vix_slope import compute_vix_slope

        # Feed rows in reverse order
        df_cores = _make_cores_df("VIX").iloc[::-1].reset_index(drop=True)
        result = compute_vix_slope(df_cores, "VIX")
        dates = list(result["trade_date"])
        assert dates == sorted(dates)

    def test_missing_fallback_columns_raises(self):
        """If neither M1/M2 nor iv30d/iv90d present, ValueError is raised."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df = pd.DataFrame(
            {
                "trade_date": ["2023-01-03"],
                "ticker": ["VIX"],
                "iv_pctile1y": [0.5],
                # no iv30d, no iv90d, no M1/M2
            }
        )
        with pytest.raises(ValueError, match="required columns"):
            compute_vix_slope(df, "VIX")

    def test_specific_slope_values(self):
        """Spot-check two specific rows for exact slope values."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        result = compute_vix_slope(_make_cores_df("VIX"), "VIX")

        # Row 0: (0.24 - 0.20) / 0.20 = 0.20 exactly
        assert result.iloc[0]["vix_slope"] == pytest.approx(0.20, rel=1e-6)
        # Row 3: (0.28 - 0.30) / 0.30 = -0.06667 (backwardation)
        assert result.iloc[3]["vix_slope"] == pytest.approx(-0.06667, rel=1e-3)


# ---------------------------------------------------------------------------
# Integration: fetch_vix_slope with local file:// cache
# ---------------------------------------------------------------------------


class TestFetchVixSlopeLocal:
    def test_fetch_reads_cores_and_writes_slope(self, tmp_path):
        """fetch_vix_slope reads input parquet and writes output slope parquet."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        start = date(2023, 1, 1)
        end = date(2023, 1, 31)
        ticker = "VIX"
        out_uri = f"file://{tmp_path}"

        # Write input cores parquet
        in_path = (
            tmp_path
            / "historical"
            / ticker
            / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_cores_parquet(in_path, ticker)

        result = fetch_vix_slope(ticker, start, end, out_uri=out_uri)

        assert len(result) == 10
        assert list(result.columns) == ["trade_date", "ticker", "vix_slope", "vx1", "vx2"]
        assert result["vix_slope"].dtype == "float64"

    def test_output_cache_written(self, tmp_path):
        """Output slope parquet is written to the expected path."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        start = date(2023, 1, 1)
        end = date(2023, 1, 31)
        ticker = "VIX"
        out_uri = f"file://{tmp_path}"

        in_path = (
            tmp_path
            / "historical"
            / ticker
            / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_cores_parquet(in_path, ticker)

        fetch_vix_slope(ticker, start, end, out_uri=out_uri)

        out_path = (
            tmp_path
            / "historical"
            / ticker
            / f"vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        assert out_path.exists()
        df2 = pd.read_parquet(out_path)
        assert "vix_slope" in df2.columns

    def test_cache_hit_on_second_call(self, tmp_path):
        """Second call returns from output cache without re-reading input."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        start = date(2023, 1, 1)
        end = date(2023, 1, 31)
        ticker = "VIX"
        out_uri = f"file://{tmp_path}"

        in_path = (
            tmp_path
            / "historical"
            / ticker
            / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_cores_parquet(in_path, ticker)

        df1 = fetch_vix_slope(ticker, start, end, out_uri=out_uri)
        # Delete input parquet — second call must succeed from output cache
        in_path.unlink()
        df2 = fetch_vix_slope(ticker, start, end, out_uri=out_uri)

        assert len(df1) == len(df2)
        assert list(df1.columns) == list(df2.columns)

    def test_force_refresh_recomputes(self, tmp_path):
        """force_refresh=True recomputes even when output cache exists."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        start = date(2023, 1, 1)
        end = date(2023, 1, 31)
        ticker = "VIX"
        out_uri = f"file://{tmp_path}"

        in_path = (
            tmp_path
            / "historical"
            / ticker
            / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_cores_parquet(in_path, ticker)

        fetch_vix_slope(ticker, start, end, out_uri=out_uri)
        # Input still present — force_refresh must succeed without error
        df = fetch_vix_slope(ticker, start, end, out_uri=out_uri, force_refresh=True)
        assert len(df) == 10

    def test_missing_input_raises_file_not_found(self, tmp_path):
        """fetch_vix_slope raises FileNotFoundError when input parquet is absent."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        with pytest.raises(FileNotFoundError, match="orats_cores_summaries"):
            fetch_vix_slope(
                "VIX",
                date(2023, 1, 1),
                date(2023, 1, 31),
                out_uri=f"file://{tmp_path}",
            )

    def test_parquet_schema_round_trip(self, tmp_path):
        """Output parquet dtype round-trip: float64 for numeric columns."""
        from optionsr.data.historical.vix_slope import fetch_vix_slope

        start = date(2023, 1, 1)
        end = date(2023, 1, 31)
        ticker = "VIX"
        out_uri = f"file://{tmp_path}"

        in_path = (
            tmp_path
            / "historical"
            / ticker
            / f"orats_cores_summaries_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        _write_cores_parquet(in_path, ticker)
        fetch_vix_slope(ticker, start, end, out_uri=out_uri)

        out_path = (
            tmp_path
            / "historical"
            / ticker
            / f"vix_slope_{start.isoformat()}_{end.isoformat()}.parquet"
        )
        df = pd.read_parquet(out_path)
        assert df["vix_slope"].dtype == "float64"
        assert df["vx1"].dtype == "float64"
        assert df["vx2"].dtype == "float64"
        assert df["trade_date"].dtype == object
        assert df["ticker"].dtype == object
