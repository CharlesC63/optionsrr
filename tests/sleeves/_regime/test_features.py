"""Unit tests for ``optionsr.sleeves._regime.features``.

Synthetic parquet fixtures only — no live S3 reads.  Covers:

* the 6-vector LOCK-006 schema (strategy (b)) is emitted in order;
* the SPY-axis outer join keeps cores rows that GEX is missing;
* ``x1_spy_logret_lag1`` has no look-ahead;
* GEX availability flag x6 flips 1→0 on rows where the GEX parquet is
  missing, and x4/x5 are zero-imputed on those rows.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.sleeves._regime import features


def _make_fixture_parquets(tmp_path: Path) -> dict[str, str]:
    """Write the six minimal parquet fixtures and return their URIs."""
    dates = pd.date_range("2020-01-02", periods=20, freq="B")
    spy_close_proxy = np.linspace(300.0, 320.0, 20)

    cores = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "iv_pctile1y": np.linspace(0.2, 0.8, 20),
            "iv90d": np.linspace(0.15, 0.25, 20),
            "iv30d": np.linspace(0.12, 0.22, 20),
        }
    )

    # GEX is missing on the FIRST 5 rows (simulating ORATS coverage gap),
    # but ``spot_gamma_strike`` is supplied on every row so the x1 lag has
    # a clean spot series — the GEX-availability flag must still mark
    # those rows as x6=0.
    gex = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "gex_total": [np.nan] * 5 + list(np.linspace(1e8, 5e8, 15)),
            "gex_call": [np.nan] * 5 + list(np.linspace(2e9, 3e9, 15)),
            "gex_put": [np.nan] * 5 + list(np.linspace(-2e9, -3e9, 15)),
            "spot_gamma_strike": spy_close_proxy,
        }
    )

    vix_slope = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "vix_slope": np.linspace(-0.5, 0.5, 20),
            "vx1": np.linspace(15.0, 18.0, 20),
            "vx2": np.linspace(16.0, 19.0, 20),
        }
    )

    paths: dict[str, str] = {}
    for name, df in [
        ("spy_cores", cores),
        ("spy_gex", gex),
        ("spy_vix_slope", vix_slope),
    ]:
        p = tmp_path / f"{name}.parquet"
        df.to_parquet(p, index=False)
        paths[name] = str(p)
    # VIX side parquets are loaded best-effort; supply empty stubs.
    for name in ("vix_cores", "vix_gex", "vix_vix_slope"):
        df_vix = cores.assign(ticker="VIX").iloc[:0]
        p = tmp_path / f"{name}.parquet"
        df_vix.to_parquet(p, index=False)
        paths[name] = str(p)
    return paths


def test_feature_matrix_schema(tmp_path: Path) -> None:
    """6-vector emitted, in LOCK-006 column order."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)
    assert list(fm.df.columns) == list(features.FEATURE_COLUMNS)
    assert fm.spec_version == "v0.1.0"
    # x1 needs 2 prior bars with a valid spot proxy.  spot_gamma_strike is
    # populated on every row of the fixture, so x1 is NaN only for the
    # first 2 rows → dropna leaves 18 rows.
    assert len(fm.df) == 18


def test_x1_no_lookahead(tmp_path: Path) -> None:
    """``x1[t] = log(close_{t-1} / close_{t-2})`` strictly — no future leak."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    # Reconstruct expected from the spot_gamma_strike fixture (proxy spot).
    # The fixture's GEX-row spot is 5..19 of the 0..19 array, but x1
    # references the same merged-frame spot column.  Easiest: read the
    # underlying parquet and replay the lag.
    spy_gex = pd.read_parquet(uris["spy_gex"])
    spy_gex["trade_date"] = pd.to_datetime(spy_gex["trade_date"])
    spy_gex = spy_gex.sort_values("trade_date").set_index("trade_date")

    # Build the expected x1 by hand from the FULL SPY axis spot proxy
    # (note: rows 0-4 have NaN GEX, so spot_gamma_strike is NaN there;
    # rows 5..19 carry the proxy spot).
    full_dates = pd.date_range("2020-01-02", periods=20, freq="B")
    spot = pd.Series(index=full_dates, dtype="float64")
    spot.loc[spy_gex.index] = spy_gex["spot_gamma_strike"].values
    log_ret = np.log(spot / spot.shift(1))
    expected_x1 = log_ret.shift(1)

    # The features module sets trade_date as the index; align by date.
    common = fm.df.index.intersection(expected_x1.index)
    assert len(common) > 0
    np.testing.assert_allclose(
        fm.df.loc[common, "x1_spy_logret_lag1"].values,
        expected_x1.loc[common].values,
        equal_nan=True,
    )


def test_gex_availability_flag(tmp_path: Path) -> None:
    """x6 is 1 where GEX is real, 0 where zero-imputed."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    # First few rows of the output should have x6 == 0 (GEX missing for
    # rows 0..4 of the 20-row fixture; after dropping the first 2 x1-NaN
    # rows the leading 3 emitted rows should be x6==0).
    leading = fm.df.head(3)["x6_gex_available"].values
    np.testing.assert_array_equal(leading, np.zeros_like(leading))

    # And those same rows should have zero-imputed x4/x5.
    leading_x4 = fm.df.head(3)["x4_spy_gex_total"].values
    leading_x5 = fm.df.head(3)["x5_spy_gex_cp_ratio"].values
    np.testing.assert_array_equal(leading_x4, np.zeros_like(leading_x4))
    np.testing.assert_array_equal(leading_x5, np.zeros_like(leading_x5))

    # Tail rows (post-coverage-gap) should have x6 == 1 and real x4.
    tail_x6 = fm.df.tail(3)["x6_gex_available"].values
    tail_x4 = fm.df.tail(3)["x4_spy_gex_total"].values
    np.testing.assert_array_equal(tail_x6, np.ones_like(tail_x6))
    assert (tail_x4 != 0).all()


def test_5vector_mode_omits_x6(tmp_path: Path) -> None:
    """``include_availability_flag=False`` emits the strict 5-vector."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=False)
    assert list(fm.df.columns) == list(features.FEATURE_COLUMNS[:5])
    assert "x6_gex_available" not in fm.df.columns


def test_gex_cp_ratio_clipped(tmp_path: Path) -> None:
    """Ratio is clipped to [0, 20] — defensive against early-history blow-ups."""
    uris = _make_fixture_parquets(tmp_path)
    # Patch the GEX parquet to inject a blow-up row (tiny |put| → huge ratio).
    df = pd.read_parquet(uris["spy_gex"])
    df.loc[df.index[-1], "gex_call"] = 1e12
    df.loc[df.index[-1], "gex_put"] = -1e6
    df.to_parquet(uris["spy_gex"], index=False)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)
    assert fm.df["x5_spy_gex_cp_ratio"].max() <= 20.0


def test_resolve_uris_format() -> None:
    """URIs match the published S3 layout (sanity-check the prefix builder)."""
    out = features._resolve_uris(
        bucket="optionsrr-data-569016464204",
        prefix="historical",
        window="2010-01-01_2026-05-01",
    )
    assert (
        out["spy_gex"]
        == "s3://optionsrr-data-569016464204/historical/SPY/orats_gex_real_2010-01-01_2026-05-01.parquet"
    )
    assert out["vix_vix_slope"].endswith("VIX/vix_slope_2010-01-01_2026-05-01.parquet")


def test_compute_x1_explicit_series() -> None:
    """Direct unit test on the x1 helper: lag-1 of log returns."""
    close = pd.Series([100.0, 101.0, 99.0, 102.0, 105.0])
    out = features._compute_x1_lagged_logret(close)
    # x1[t] = log(close[t-1] / close[t-2])
    expected = pd.Series(
        [
            np.nan,
            np.nan,
            np.log(101.0 / 100.0),
            np.log(99.0 / 101.0),
            np.log(102.0 / 99.0),
        ]
    )
    pd.testing.assert_series_equal(out, expected, check_names=False)


@pytest.mark.parametrize("col", features.FEATURE_COLUMNS)
def test_feature_columns_unique(col: str) -> None:
    """Defensive: ensure each feature name is unique across the schema."""
    assert features.FEATURE_COLUMNS.count(col) == 1
