"""Tests for cli.py verify --strict-non-nan flag (PR-P.0.8).

No live AWS calls.  All parquets are written to local file:// paths.

Covers:
  - test_strict_non_nan_passes_on_good_parquet: good parquet passes.
  - test_strict_non_nan_fails_on_all_nan_column: all-NaN column fails exit 1.
  - test_default_mode_still_passes_on_all_nan_column: backwards compat
    (strict_non_nan=False does NOT fail on all-NaN).
  - test_strict_non_nan_vix_slope: vix_slope column all-NaN fails.
  - test_strict_non_nan_orats_gex_real: gex_total all-NaN fails.
  - test_strict_non_nan_partial_nan_passes: partial NaN in a column passes
    (only 100% NaN triggers failure).
  - Regression: vix_slope surfaces real values when cores parquet has
    non-NaN iv30d / iv90d.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Helpers: write synthetic parquets for each source type
# ---------------------------------------------------------------------------

START = date(2023, 1, 3)
END = date(2023, 1, 6)
START_STR = START.isoformat()
END_STR = END.isoformat()


def _write_orats_good(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    """Write a good orats parquet with all required columns non-NaN."""
    path = (
        base
        / "historical"
        / ticker
        / f"orats_cores_summaries_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "close": [380.0 + i for i in range(rows)],
            "iv30d": [0.21 + 0.001 * i for i in range(rows)],
            "iv90d": [0.23 + 0.001 * i for i in range(rows)],
            "iv_pctile1y": [0.72 - 0.01 * i for i in range(rows)],
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_orats_all_nan_close(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    """Write an orats parquet where close is 100% NaN (simulates old bug)."""
    path = (
        base
        / "historical"
        / ticker
        / f"orats_cores_summaries_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "close": [np.nan] * rows,      # all NaN — the old bug
            "iv30d": [np.nan] * rows,
            "iv90d": [np.nan] * rows,
            "iv_pctile1y": [np.nan] * rows,
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_orats_partial_nan(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    """Write an orats parquet where close is partially NaN (only first row)."""
    path = (
        base
        / "historical"
        / ticker
        / f"orats_cores_summaries_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    closes = [np.nan] + [380.0 + i for i in range(rows - 1)]
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "close": closes,
            "iv30d": [0.21] * rows,
            "iv90d": [0.23] * rows,
            "iv_pctile1y": [0.72] * rows,
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_gex_good(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    path = (
        base
        / "historical"
        / ticker
        / f"orats_gex_real_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "gex_total": [1e9 + i * 1e7 for i in range(rows)],
            "gex_call": [6e8 + i * 1e7 for i in range(rows)],
            "gex_put": [-4e8 + i * 1e6 for i in range(rows)],
            "spot_gamma_strike": [380.0 + i for i in range(rows)],
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_gex_all_nan_gex_total(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    path = (
        base
        / "historical"
        / ticker
        / f"orats_gex_real_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "gex_total": [np.nan] * rows,
            "gex_call": [np.nan] * rows,
            "gex_put": [np.nan] * rows,
            "spot_gamma_strike": [380.0 + i for i in range(rows)],
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_vix_slope_good(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    path = (
        base
        / "historical"
        / ticker
        / f"vix_slope_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "vix_slope": [0.11 + 0.01 * i for i in range(rows)],
            "vx1": [0.21] * rows,
            "vx2": [0.23] * rows,
        }
    )
    df.to_parquet(path, index=False)
    return path


def _write_vix_slope_all_nan(base: Path, ticker: str = "SPY", rows: int = 4) -> Path:
    path = (
        base
        / "historical"
        / ticker
        / f"vix_slope_{START_STR}_{END_STR}.parquet"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(
        {
            "trade_date": [f"2023-01-0{i + 3}" for i in range(rows)],
            "ticker": [ticker] * rows,
            "vix_slope": [np.nan] * rows,
            "vx1": [0.21] * rows,
            "vx2": [0.23] * rows,
        }
    )
    df.to_parquet(path, index=False)
    return path


# ---------------------------------------------------------------------------
# Helper: run cmd_verify with local prefix
# ---------------------------------------------------------------------------


def _run_verify(
    tmp_path: Path,
    sources: list[str],
    *,
    strict_non_nan: bool = False,
    tickers: list[str] | None = None,
) -> int:
    from optionsr.data.historical.cli import cmd_verify

    resolved_tickers = tickers if tickers is not None else ["SPY"]
    resolved_strict = strict_non_nan

    class FakeArgs:
        pass

    args = FakeArgs()
    args.s3_prefix = f"file://{tmp_path}"  # type: ignore[attr-defined]
    args.start = START_STR  # type: ignore[attr-defined]
    args.end = END_STR  # type: ignore[attr-defined]
    args.tickers = resolved_tickers  # type: ignore[attr-defined]
    args.source = sources  # type: ignore[attr-defined]
    args.verbose = False  # type: ignore[attr-defined]
    args.strict_non_nan = resolved_strict  # type: ignore[attr-defined]

    return cmd_verify(args)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestStrictNonNan:
    def test_strict_non_nan_passes_on_good_parquet(self, tmp_path):
        """A parquet with real values passes --strict-non-nan."""
        _write_orats_good(tmp_path)
        rc = _run_verify(tmp_path, ["orats"], strict_non_nan=True)
        assert rc == 0

    def test_strict_non_nan_fails_on_all_nan_column(self, tmp_path):
        """A parquet where close is 100% NaN fails with exit 1."""
        _write_orats_all_nan_close(tmp_path)
        rc = _run_verify(tmp_path, ["orats"], strict_non_nan=True)
        assert rc == 1

    def test_default_mode_still_passes_on_all_nan_column(self, tmp_path):
        """Without --strict-non-nan, all-NaN columns don't fail verify (backwards compat)."""
        _write_orats_all_nan_close(tmp_path)
        rc = _run_verify(tmp_path, ["orats"], strict_non_nan=False)
        # Default verify only checks column presence + schema, not NaN content.
        assert rc == 0

    def test_strict_non_nan_partial_nan_passes(self, tmp_path):
        """Partial NaN (not 100%) must not trigger strict failure."""
        _write_orats_partial_nan(tmp_path)
        rc = _run_verify(tmp_path, ["orats"], strict_non_nan=True)
        assert rc == 0

    def test_strict_non_nan_vix_slope_fails(self, tmp_path):
        """vix_slope all-NaN column fails strict verify."""
        _write_vix_slope_all_nan(tmp_path)
        rc = _run_verify(tmp_path, ["vix_slope"], strict_non_nan=True)
        assert rc == 1

    def test_strict_non_nan_vix_slope_passes_good(self, tmp_path):
        """vix_slope with real values passes strict verify."""
        _write_vix_slope_good(tmp_path)
        rc = _run_verify(tmp_path, ["vix_slope"], strict_non_nan=True)
        assert rc == 0

    def test_strict_non_nan_orats_gex_real_fails(self, tmp_path):
        """orats_gex_real with gex_total all-NaN fails strict verify."""
        _write_gex_all_nan_gex_total(tmp_path)
        rc = _run_verify(tmp_path, ["orats_gex_real"], strict_non_nan=True)
        assert rc == 1

    def test_strict_non_nan_orats_gex_real_passes(self, tmp_path):
        """orats_gex_real with real values passes strict verify."""
        _write_gex_good(tmp_path)
        rc = _run_verify(tmp_path, ["orats_gex_real"], strict_non_nan=True)
        assert rc == 0


# ---------------------------------------------------------------------------
# Regression: vix_slope surfaces real values from cores parquet
# ---------------------------------------------------------------------------


class TestVixSlopeRegression:
    def test_vix_slope_surfaces_real_values_from_cores_parquet(self, tmp_path):
        """compute_vix_slope returns non-NaN vix_slope when cores has iv30d / iv90d.

        This is the regression test for the all-NaN symptom: if orats_cores.py
        returns real iv30d / iv90d, vix_slope must also be real.
        """
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = pd.DataFrame(
            {
                "trade_date": ["2023-01-03", "2023-01-04", "2023-01-05"],
                "ticker": ["SPY", "SPY", "SPY"],
                "close": [380.35, 383.76, 379.12],
                "iv30d": [0.2105, 0.2071, 0.2080],
                "iv90d": [0.2341, 0.2298, 0.2310],
                "iv_pctile1y": [0.72, 0.68, 0.71],
            }
        )

        result = compute_vix_slope(df_cores, "SPY")

        assert list(result.columns) == ["trade_date", "ticker", "vix_slope", "vx1", "vx2"]
        assert len(result) == 3
        assert result["vix_slope"].notna().all(), (
            "vix_slope must be non-NaN when iv30d / iv90d are populated"
        )
        # Sanity: slope = (iv90d - iv30d) / iv30d (ratio form)
        expected_slope_row0 = (0.2341 - 0.2105) / 0.2105
        assert result["vix_slope"].iloc[0] == pytest.approx(expected_slope_row0, rel=1e-4)

    def test_vix_slope_nan_when_cores_all_nan(self, tmp_path):
        """When cores iv30d is all-NaN, vix_slope is also all-NaN (expected degradation)."""
        from optionsr.data.historical.vix_slope import compute_vix_slope

        df_cores = pd.DataFrame(
            {
                "trade_date": ["2023-01-03", "2023-01-04"],
                "ticker": ["SPY", "SPY"],
                "close": [380.35, 383.76],
                "iv30d": [np.nan, np.nan],
                "iv90d": [np.nan, np.nan],
                "iv_pctile1y": [np.nan, np.nan],
            }
        )

        result = compute_vix_slope(df_cores, "SPY")
        # Degradation: slope NaN when both iv30d and iv90d are NaN
        assert result["vix_slope"].isna().all()
