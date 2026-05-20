"""Unit tests for ``optionsr.sleeves._regime.features``.

Synthetic parquet fixtures only — no live S3 reads.  Covers:

* the 7-vector LOCK-006 schema (strategy (b) for both IV and GEX) is emitted
  in deterministic column order;
* the SPY-axis outer join keeps cores rows that GEX is missing;
* x1 is sourced from the real ``close`` column (PR-P.0.8) — not the
  ``spot_gamma_strike`` proxy;
* ``x1_spy_logret_lag1`` has no look-ahead;
* GEX availability flag x6 flips 1→0 on rows where the GEX parquet is
  missing, and x4/x5 are zero-imputed on those rows;
* IV availability flag x7 flips 1→0 on rows where ``iv30d`` is NaN, and
  x2/x3 are zero-imputed on those rows.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.sleeves._regime import features


def _make_fixture_parquets(tmp_path: Path) -> dict[str, str]:
    """Write the six minimal parquet fixtures and return their URIs.

    Layout (post-PR-P.0.8 schema):

    * cores has dense ``close`` for all 20 rows.  ``iv30d`` / ``iv90d`` /
      ``iv_pctile1y`` are NaN for the first 3 rows (simulating the pre-2012
      coverage gap), real for rows 3..19.
    * gex has real values for rows 5..19 and NaN for rows 0..4 (simulating
      the early-history GEX gap).
    * vix_slope has real values for rows 3..19 and NaN for rows 0..2
      (mirrors the IV gap downstream).
    """
    dates = pd.date_range("2020-01-02", periods=20, freq="B")
    spy_close = np.linspace(300.0, 320.0, 20)

    cores = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "close": spy_close,
            "iv_pctile1y": [np.nan] * 3 + list(np.linspace(0.2, 0.8, 17)),
            "iv90d": [np.nan] * 3 + list(np.linspace(0.15, 0.25, 17)),
            "iv30d": [np.nan] * 3 + list(np.linspace(0.12, 0.22, 17)),
        }
    )

    # GEX is missing on the FIRST 5 rows (simulating ORATS coverage gap).
    gex = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "gex_total": [np.nan] * 5 + list(np.linspace(1e8, 5e8, 15)),
            "gex_call": [np.nan] * 5 + list(np.linspace(2e9, 3e9, 15)),
            "gex_put": [np.nan] * 5 + list(np.linspace(-2e9, -3e9, 15)),
            "spot_gamma_strike": spy_close,
        }
    )

    vix_slope = pd.DataFrame(
        {
            "trade_date": dates.strftime("%Y-%m-%d"),
            "ticker": "SPY",
            "vix_slope": [np.nan] * 3 + list(np.linspace(-0.5, 0.5, 17)),
            "vx1": [np.nan] * 3 + list(np.linspace(15.0, 18.0, 17)),
            "vx2": [np.nan] * 3 + list(np.linspace(16.0, 19.0, 17)),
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
    """7-vector emitted, in LOCK-006 column order."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)
    assert list(fm.df.columns) == list(features.FEATURE_COLUMNS)
    assert len(features.FEATURE_COLUMNS) == 7
    assert fm.spec_version == "v0.1.0"
    # x1 needs 2 prior bars with a valid spot.  ``close`` is dense on every
    # fixture row, so x1 is NaN only for rows 0 and 1 → dropna leaves 18.
    assert len(fm.df) == 18


def test_x1_uses_close_not_proxy(tmp_path: Path) -> None:
    """x1 is sourced from the real ``close`` column (PR-P.0.8)."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    # Replay x1 from the cores ``close`` column.  Because cores is the
    # spine of the merged frame, x1 should be derivable from
    # close[t-1]/close[t-2] with no NaN on any output row.
    spy_cores = pd.read_parquet(uris["spy_cores"])
    spy_cores["trade_date"] = pd.to_datetime(spy_cores["trade_date"])
    spy_cores = spy_cores.sort_values("trade_date").reset_index(drop=True)
    expected_x1 = np.log(
        spy_cores["close"] / spy_cores["close"].shift(1)
    ).shift(1)
    expected_x1.index = spy_cores["trade_date"]

    common = fm.df.index.intersection(expected_x1.index)
    np.testing.assert_allclose(
        fm.df.loc[common, "x1_spy_logret_lag1"].values,
        expected_x1.loc[common].values,
        equal_nan=False,  # close is dense → x1 must be dense on emitted rows
        rtol=1e-10,
    )


def test_x1_no_lookahead(tmp_path: Path) -> None:
    """``x1[t] = log(close_{t-1} / close_{t-2})`` strictly — no future leak."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    spy_cores = pd.read_parquet(uris["spy_cores"])
    spy_cores["trade_date"] = pd.to_datetime(spy_cores["trade_date"])
    spy_cores = spy_cores.sort_values("trade_date").reset_index(drop=True)

    # Probe a specific bar: pick the 5th emitted row (corresponds to row 6
    # of the merged frame after dropping the first 2 x1-NaN rows; pick by
    # date for robustness).
    probe_date = fm.df.index[5]
    expected = np.log(
        spy_cores.loc[spy_cores["trade_date"] == probe_date, "close"].iloc[0]
        / spy_cores.loc[
            spy_cores["trade_date"]
            == fm.df.index[4],
            "close",
        ].iloc[0]
    )
    # The actual cell at probe_date uses close[probe_date-1B] / close[probe_date-2B];
    # rebuild the offsets directly.
    pos = spy_cores.index[spy_cores["trade_date"] == probe_date][0]
    expected_no_leak = float(
        np.log(spy_cores.loc[pos - 1, "close"] / spy_cores.loc[pos - 2, "close"])
    )
    np.testing.assert_allclose(
        fm.df.loc[probe_date, "x1_spy_logret_lag1"], expected_no_leak, rtol=1e-10
    )
    # And explicitly: future close[t] must NOT influence x1[t].  Mutate
    # spy_cores close[t] (row at probe_date) in-place and rerun — x1 at
    # probe_date should be unchanged.
    del expected  # silence unused

    # Mutate one parquet row then re-derive: the probe-bar x1 must NOT
    # change because x1 only looks at t-1 and t-2.
    df_mut = spy_cores.copy()
    df_mut.loc[pos, "close"] *= 2.0  # poison current-bar close
    df_mut["trade_date"] = df_mut["trade_date"].dt.strftime("%Y-%m-%d")
    df_mut.to_parquet(uris["spy_cores"], index=False)
    fm2 = features.build_feature_matrix(uris=uris, include_availability_flag=True)
    np.testing.assert_allclose(
        fm2.df.loc[probe_date, "x1_spy_logret_lag1"], expected_no_leak, rtol=1e-10
    )


def test_gex_availability_flag(tmp_path: Path) -> None:
    """x6 is 1 where GEX is real, 0 where zero-imputed."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    # GEX is missing for rows 0..4 of the 20-row fixture; after dropping
    # the first 2 x1-NaN rows the leading 3 emitted rows should be x6==0.
    leading = fm.df.head(3)["x6_gex_available"].values
    np.testing.assert_array_equal(leading, np.zeros_like(leading))

    # Those same rows must have zero-imputed x4/x5.
    leading_x4 = fm.df.head(3)["x4_spy_gex_total"].values
    leading_x5 = fm.df.head(3)["x5_spy_gex_cp_ratio"].values
    np.testing.assert_array_equal(leading_x4, np.zeros_like(leading_x4))
    np.testing.assert_array_equal(leading_x5, np.zeros_like(leading_x5))

    # Tail rows (post-coverage-gap) should have x6 == 1 and real x4.
    tail_x6 = fm.df.tail(3)["x6_gex_available"].values
    tail_x4 = fm.df.tail(3)["x4_spy_gex_total"].values
    np.testing.assert_array_equal(tail_x6, np.ones_like(tail_x6))
    assert (tail_x4 != 0).all()


def test_iv_availability_flag(tmp_path: Path) -> None:
    """x7 is 1 where ``iv30d`` is real, 0 where zero-imputed (PR-P.1)."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=True)

    # IV is NaN for rows 0..2 of the cores fixture; after dropping the
    # first 2 x1-NaN rows the emitted leading row (only 1, since rows 0,1
    # are x1-NaN and row 2 is the first emitted) should be x7==0.
    leading_x7 = fm.df.head(1)["x7_iv_available"].values
    np.testing.assert_array_equal(leading_x7, np.zeros_like(leading_x7))

    # That leading row must have zero-imputed x2/x3.
    leading_x2 = fm.df.head(1)["x2_spy_atm30iv"].values
    leading_x3 = fm.df.head(1)["x3_spy_vix_slope"].values
    np.testing.assert_array_equal(leading_x2, np.zeros_like(leading_x2))
    np.testing.assert_array_equal(leading_x3, np.zeros_like(leading_x3))

    # Tail rows (post-IV-gap) should have x7 == 1 and real x2.
    tail_x7 = fm.df.tail(3)["x7_iv_available"].values
    tail_x2 = fm.df.tail(3)["x2_spy_atm30iv"].values
    np.testing.assert_array_equal(tail_x7, np.ones_like(tail_x7))
    assert (tail_x2 != 0).all()


def test_5vector_mode_omits_flags(tmp_path: Path) -> None:
    """``include_availability_flag=False`` emits the strict 5-vector."""
    uris = _make_fixture_parquets(tmp_path)
    fm = features.build_feature_matrix(uris=uris, include_availability_flag=False)
    assert list(fm.df.columns) == list(features.FEATURE_COLUMNS[:5])
    assert "x6_gex_available" not in fm.df.columns
    assert "x7_iv_available" not in fm.df.columns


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
