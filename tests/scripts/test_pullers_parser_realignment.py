"""Tests for PR-Q.2.7 — ORATS parser field-name realignment.

Each test feeds a synthetic input that mirrors the REAL field names returned
by the live ORATS API (confirmed by probe on 2026-05-22) and asserts that the
parser's output DataFrame has the expected columns with non-NaN values.

Sources covered:
  1. strikes  — Greek names, bid/ask suffix, skip condition
  2. hvs       — orHv* family; hv_180d/hv_360d nullable
  3. ivrank    — ivRank1y / ivPct1y (1-year window)
  4. summaries — plain iv30d/iv60d/iv90d; no term_slope
  5. monies_implied   — wide→long MELT; tenor_days computed
  6. monies_forecast  — wide→long MELT; iv_forecast column
  7. cores     — slope → skew_30d; atmIvM1 fallback
  8. earnings  — earnDate / anncTod integer code → am_pm string
  9. splits    — splitDate / divisor → ratio_num=1.0 / ratio_den
 10. divs      — exDate / divAmt; _V1_SOURCES / _endpoint_url helper

Also covers:
  11. empty-response reclassification: rows=[] → status="stub" via
      _process_partition_inner in backfill_orats.py.

No live AWS, no live ORATS.
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

import pandas as pd
import pytest

from optionsr.ingest.orats.pullers import (
    _V1_SOURCES,
    _endpoint_url,
    _parse_cores,
    _parse_divs,
    _parse_earnings,
    _parse_hvs,
    _parse_ivrank,
    _parse_monies_forecast,
    _parse_monies_implied,
    _parse_splits,
    _parse_strikes,
    _parse_summaries,
)

# ---------------------------------------------------------------------------
# 1. strikes
# ---------------------------------------------------------------------------


class TestParseStrikes:
    """Parser realignment for /hist/strikes (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        """Minimal first-row shape matching the probe output."""
        return {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "expirDate": "2024-02-16",
            "strike": 475.0,
            "stockPrice": 476.23,
            # Bid/ask: correct suffix is BidPrice/AskPrice (not Bid/Ask).
            "callBidPrice": 4.80,
            "callAskPrice": 4.90,
            "putBidPrice": 3.50,
            "putAskPrice": 3.60,
            "callMidIv": 0.1782,
            "putMidIv": 0.1790,
            "callOpenInterest": 1200,
            "putOpenInterest": 850,
            "callVolume": 200,
            "putVolume": 150,
            # delta is per-side
            "callDelta": 0.52,
            "putDelta": -0.48,
            # gamma/theta/vega are SHARED (one value per strike row)
            "gamma": 0.012,
            "theta": -0.055,
            "vega": 0.21,
        }

    def test_emits_two_rows_per_strike(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        assert len(df) == 2
        assert set(df["option_type"]) == {"C", "P"}

    def test_bid_ask_not_nan(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        assert df["bid"].notna().all(), "bid must not be NaN"
        assert df["ask"].notna().all(), "ask must not be NaN"

    def test_call_bid_is_call_bid_price(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        call_row = df[df["option_type"] == "C"].iloc[0]
        assert call_row["bid"] == pytest.approx(4.80)
        assert call_row["ask"] == pytest.approx(4.90)

    def test_put_bid_is_put_bid_price(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        put_row = df[df["option_type"] == "P"].iloc[0]
        assert put_row["bid"] == pytest.approx(3.50)
        assert put_row["ask"] == pytest.approx(3.60)

    def test_shared_greeks_on_both_sides(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        # gamma/theta/vega should be identical for C and P (shared value).
        assert df.loc[df["option_type"] == "C", "gamma"].iloc[0] == pytest.approx(0.012)
        assert df.loc[df["option_type"] == "P", "gamma"].iloc[0] == pytest.approx(0.012)
        assert df.loc[df["option_type"] == "C", "theta"].iloc[0] == pytest.approx(-0.055)
        assert df.loc[df["option_type"] == "P", "theta"].iloc[0] == pytest.approx(-0.055)

    def test_per_side_delta(self) -> None:
        df = _parse_strikes([self._row()], "SPY")
        call_delta = df.loc[df["option_type"] == "C", "delta"].iloc[0]
        put_delta = df.loc[df["option_type"] == "P", "delta"].iloc[0]
        assert call_delta == pytest.approx(0.52)
        assert put_delta == pytest.approx(-0.48)

    def test_skip_when_mid_iv_null_and_oi_zero_and_vol_zero(self) -> None:
        row = self._row()
        # Zero out one side's OI/volume and null its midIv.
        row["putMidIv"] = None
        row["putOpenInterest"] = 0
        row["putVolume"] = 0
        df = _parse_strikes([row], "SPY")
        # Only the call side should be emitted.
        assert len(df) == 1
        assert df.iloc[0]["option_type"] == "C"

    def test_keep_zero_bid_if_mid_iv_present(self) -> None:
        """A side with 0 bid/ask but valid mid_iv must NOT be skipped."""
        row = self._row()
        row["putBidPrice"] = 0.0
        row["putAskPrice"] = 0.0
        # mid_iv is still non-null → should NOT skip
        df = _parse_strikes([row], "SPY")
        assert len(df) == 2

    def test_empty_rows_returns_empty_dataframe(self) -> None:
        df = _parse_strikes([], "SPY")
        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0


# ---------------------------------------------------------------------------
# 2. hvs
# ---------------------------------------------------------------------------


class TestParseHvs:
    """Parser realignment for /hist/hvs (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        """Minimal probe first-row shape — orHv* family, no hv180d/365d."""
        return {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "orHv5d": 0.122,
            "orHv10d": 0.135,
            "orHv20d": 0.148,
            "orHv30d": 0.155,
            "orHv60d": 0.162,
            "orHv90d": 0.168,
            # orHv180d / orHv365d absent on current token plan → will be NaN.
        }

    def test_core_six_columns_non_nan(self) -> None:
        df = _parse_hvs([self._row()], "SPY")
        for col in ("hv_5d", "hv_10d", "hv_20d", "hv_30d", "hv_60d", "hv_90d"):
            assert df[col].notna().all(), f"{col} must not be NaN"

    def test_hv_5d_value(self) -> None:
        df = _parse_hvs([self._row()], "SPY")
        assert df.iloc[0]["hv_5d"] == pytest.approx(0.122)

    def test_hv_30d_value(self) -> None:
        df = _parse_hvs([self._row()], "SPY")
        assert df.iloc[0]["hv_30d"] == pytest.approx(0.155)

    def test_hv_180d_nullable_when_absent(self) -> None:
        """hv_180d must be present as a column but NaN when orHv180d absent."""
        df = _parse_hvs([self._row()], "SPY")
        assert "hv_180d" in df.columns
        assert math.isnan(df.iloc[0]["hv_180d"])

    def test_hv_360d_nullable_when_absent(self) -> None:
        """hv_360d must be present as a column but NaN when orHv365d absent."""
        df = _parse_hvs([self._row()], "SPY")
        assert "hv_360d" in df.columns
        assert math.isnan(df.iloc[0]["hv_360d"])

    def test_hv_360d_populated_when_or_hv365d_present(self) -> None:
        """orHv365d (not orHv360d) maps to hv_360d."""
        row = self._row()
        row["orHv365d"] = 0.175
        df = _parse_hvs([row], "SPY")
        assert df.iloc[0]["hv_360d"] == pytest.approx(0.175)

    def test_hv_180d_populated_when_or_hv180d_present(self) -> None:
        row = self._row()
        row["orHv180d"] = 0.172
        df = _parse_hvs([row], "SPY")
        assert df.iloc[0]["hv_180d"] == pytest.approx(0.172)


# ---------------------------------------------------------------------------
# 3. ivrank
# ---------------------------------------------------------------------------


class TestParseIvrank:
    """Parser realignment for /hist/ivrank (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        return {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "iv": 0.165,
            "ivRank1m": 42.0,
            "ivPct1m": 40.0,
            "ivRank1y": 58.0,
            "ivPct1y": 61.0,
        }

    def test_iv_rank_uses_1y_window(self) -> None:
        df = _parse_ivrank([self._row()], "SPY")
        assert df.iloc[0]["iv_rank"] == pytest.approx(58.0)

    def test_iv_pct_uses_1y_window(self) -> None:
        df = _parse_ivrank([self._row()], "SPY")
        assert df.iloc[0]["iv_pct"] == pytest.approx(61.0)

    def test_bare_ivrank_not_used(self) -> None:
        """Bare 'ivRank' key (missing window suffix) must NOT be mapped."""
        row = self._row()
        row["ivRank"] = 99.0  # old broken field — should be ignored
        df = _parse_ivrank([row], "SPY")
        # Parser should still use ivRank1y=58.0, not the bogus 99.
        assert df.iloc[0]["iv_rank"] == pytest.approx(58.0)

    def test_non_nan_values(self) -> None:
        df = _parse_ivrank([self._row()], "SPY")
        assert df["iv_rank"].notna().all()
        assert df["iv_pct"].notna().all()


# ---------------------------------------------------------------------------
# 4. summaries
# ---------------------------------------------------------------------------


class TestParseSummaries:
    """Parser realignment for /hist/summaries (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        """Probe first-row shape — plain iv30d, no Smv suffix, no termSlope."""
        return {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "iv10d": 0.148,
            "iv20d": 0.157,
            "iv30d": 0.162,
            "iv60d": 0.170,
            "iv90d": 0.174,
            "iv6m": 0.180,
            "iv1y": 0.182,
            "contango": 0.0078,
            "skewing": -0.0284,
        }

    def test_iv_30d_uses_plain_field(self) -> None:
        df = _parse_summaries([self._row()], "SPY")
        assert df.iloc[0]["iv_30d_smv"] == pytest.approx(0.162)

    def test_iv_60d_uses_plain_field(self) -> None:
        df = _parse_summaries([self._row()], "SPY")
        assert df.iloc[0]["iv_60d_smv"] == pytest.approx(0.170)

    def test_iv_90d_uses_plain_field(self) -> None:
        df = _parse_summaries([self._row()], "SPY")
        assert df.iloc[0]["iv_90d_smv"] == pytest.approx(0.174)

    def test_no_term_slope_column(self) -> None:
        """term_slope must NOT appear in the output DataFrame."""
        df = _parse_summaries([self._row()], "SPY")
        assert "term_slope" not in df.columns

    def test_iv30d_smv_ignored_when_present(self) -> None:
        """If old iv30dSmv key appears (forward-compat), plain iv30d wins."""
        row = self._row()
        row["iv30dSmv"] = 9.999  # should not be used
        df = _parse_summaries([row], "SPY")
        # Parser reads iv30d directly, so value must be from iv30d.
        assert df.iloc[0]["iv_30d_smv"] == pytest.approx(0.162)

    def test_non_nan_values(self) -> None:
        df = _parse_summaries([self._row()], "SPY")
        for col in ("iv_30d_smv", "iv_60d_smv", "iv_90d_smv"):
            assert df[col].notna().all()


# ---------------------------------------------------------------------------
# 5. monies_implied
# ---------------------------------------------------------------------------


class TestParseMoniesImplied:
    """Parser realignment for /hist/monies/implied (PR-Q.2.7)."""

    def _row(
        self, trade_date: str = "2024-01-02", expir_date: str = "2024-02-16"
    ) -> dict[str, Any]:
        """Wide-format probe row with vol100..vol0 ladder."""
        row: dict[str, Any] = {
            "ticker": "SPY",
            "tradeDate": trade_date,
            "expirDate": expir_date,
            "stockPrice": 476.23,
            "riskFreeRate": 0.053,
            "mwVol": 0.165,
        }
        # Fill vol columns (21 steps from 100 to 0 in steps of 5).
        for m in range(100, -5, -5):
            row[f"vol{m}"] = 0.15 + (100 - m) * 0.001
        return row

    def test_melt_produces_21_rows_per_wide_row(self) -> None:
        df = _parse_monies_implied([self._row()], "SPY")
        assert len(df) == 21, f"Expected 21 long rows, got {len(df)}"

    def test_tenor_days_computed(self) -> None:
        df = _parse_monies_implied([self._row()], "SPY")
        expected = (date(2024, 2, 16) - date(2024, 1, 2)).days
        assert (df["tenor_days"] == expected).all()

    def test_moneyness_values(self) -> None:
        df = _parse_monies_implied([self._row()], "SPY")
        expected_moneyness = set(float(m) for m in range(0, 105, 5))
        assert set(df["moneyness"]) == expected_moneyness

    def test_iv_non_nan(self) -> None:
        df = _parse_monies_implied([self._row()], "SPY")
        assert df["iv"].notna().all()

    def test_negative_tenor_skipped(self) -> None:
        """Row where expirDate < tradeDate must be dropped."""
        row = self._row(trade_date="2024-02-20", expir_date="2024-01-15")
        df = _parse_monies_implied([row], "SPY")
        assert len(df) == 0

    def test_bad_date_row_skipped(self) -> None:
        row = self._row()
        row["tradeDate"] = "not-a-date"
        df = _parse_monies_implied([row], "SPY")
        assert len(df) == 0

    def test_multiple_expiries_produce_21_rows_each(self) -> None:
        rows = [
            self._row(expir_date="2024-02-16"),
            self._row(expir_date="2024-03-15"),
        ]
        df = _parse_monies_implied(rows, "SPY")
        assert len(df) == 42


# ---------------------------------------------------------------------------
# 6. monies_forecast
# ---------------------------------------------------------------------------


class TestParseMoniesForecast:
    """Parser realignment for /hist/monies/forecast (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        row: dict[str, Any] = {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "expirDate": "2024-02-16",
            "stockPrice": 476.23,
        }
        for m in range(100, -5, -5):
            row[f"vol{m}"] = 0.14 + (100 - m) * 0.001
        return row

    def test_melt_produces_21_rows(self) -> None:
        df = _parse_monies_forecast([self._row()], "SPY")
        assert len(df) == 21

    def test_iv_forecast_column_not_iv(self) -> None:
        df = _parse_monies_forecast([self._row()], "SPY")
        assert "iv_forecast" in df.columns
        assert "iv" not in df.columns

    def test_iv_forecast_non_nan(self) -> None:
        df = _parse_monies_forecast([self._row()], "SPY")
        assert df["iv_forecast"].notna().all()

    def test_tenor_days_computed(self) -> None:
        df = _parse_monies_forecast([self._row()], "SPY")
        expected = (date(2024, 2, 16) - date(2024, 1, 2)).days
        assert (df["tenor_days"] == expected).all()


# ---------------------------------------------------------------------------
# 7. cores
# ---------------------------------------------------------------------------


class TestParseCores:
    """Parser realignment for /hist/cores (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        return {
            "ticker": "SPY",
            "tradeDate": "2024-01-02",
            "iv30d": 21.5,
            "iv60d": 22.0,
            "iv90d": 22.5,
            "ivPctile1y": 0.55,
            "slope": -0.048,  # confirmed field name from probe
        }

    def test_skew_30d_uses_slope(self) -> None:
        df = _parse_cores([self._row()], "SPY")
        assert df.iloc[0]["skew_30d"] == pytest.approx(-0.048)

    def test_old_skew30d_key_not_used(self) -> None:
        """skew30d key must NOT be mapped; parser reads slope directly."""
        row = self._row()
        row["skew30d"] = -9.99  # bogus — parser must not read this
        df = _parse_cores([row], "SPY")
        assert df.iloc[0]["skew_30d"] == pytest.approx(-0.048)

    def test_atm_iv_fallback_to_atm_iv_m1(self) -> None:
        """When iv30d absent, atm_iv_30d falls back to atmIvM1."""
        row = self._row()
        del row["iv30d"]
        row["atmIvM1"] = 21.8
        df = _parse_cores([row], "SPY")
        assert df.iloc[0]["atm_iv_30d"] == pytest.approx(21.8)

    def test_non_nan_values(self) -> None:
        df = _parse_cores([self._row()], "SPY")
        for col in ("atm_iv_30d", "atm_iv_60d", "atm_iv_90d", "iv_pctile_1y", "skew_30d"):
            assert not math.isnan(df.iloc[0][col]), f"{col} must not be NaN"


# ---------------------------------------------------------------------------
# 8. earnings
# ---------------------------------------------------------------------------


class TestParseEarnings:
    """Parser realignment for /hist/earnings (PR-Q.2.7)."""

    def _row(self, annc_tod: int = 1) -> dict[str, Any]:
        return {
            "ticker": "AAPL",
            "earnDate": "2024-01-25",
            "anncTod": annc_tod,
        }

    def test_report_date_from_earn_date(self) -> None:
        df = _parse_earnings([self._row()], "AAPL")
        assert df.iloc[0]["report_date"] == "2024-01-25"

    def test_annc_tod_1_maps_to_am(self) -> None:
        df = _parse_earnings([self._row(annc_tod=1)], "AAPL")
        assert df.iloc[0]["am_pm"] == "AM"

    def test_annc_tod_2_maps_to_mid(self) -> None:
        df = _parse_earnings([self._row(annc_tod=2)], "AAPL")
        assert df.iloc[0]["am_pm"] == "MID"

    def test_annc_tod_3_maps_to_pm(self) -> None:
        df = _parse_earnings([self._row(annc_tod=3)], "AAPL")
        assert df.iloc[0]["am_pm"] == "PM"

    def test_annc_tod_0_maps_to_unspecified(self) -> None:
        df = _parse_earnings([self._row(annc_tod=0)], "AAPL")
        assert df.iloc[0]["am_pm"] == "Unspecified"

    def test_annc_tod_none_maps_to_unspecified(self) -> None:
        row = self._row()
        row["anncTod"] = None
        df = _parse_earnings([row], "AAPL")
        assert df.iloc[0]["am_pm"] == "Unspecified"

    def test_old_announce_date_not_mapped(self) -> None:
        """announceDate key must NOT produce report_date; earnDate is canonical."""
        row = self._row()
        row["announceDate"] = "1999-01-01"  # old broken key
        df = _parse_earnings([row], "AAPL")
        assert df.iloc[0]["report_date"] == "2024-01-25"


# ---------------------------------------------------------------------------
# 9. splits
# ---------------------------------------------------------------------------


class TestParseSplits:
    """Parser realignment for /hist/splits (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        return {
            "ticker": "AAPL",
            "splitDate": "2020-08-31",
            "divisor": 0.25,  # 4-for-1 split
        }

    def test_ex_date_from_split_date(self) -> None:
        df = _parse_splits([self._row()], "AAPL")
        assert df.iloc[0]["ex_date"] == "2020-08-31"

    def test_ratio_num_always_1(self) -> None:
        df = _parse_splits([self._row()], "AAPL")
        assert df.iloc[0]["ratio_num"] == pytest.approx(1.0)

    def test_ratio_den_from_divisor(self) -> None:
        df = _parse_splits([self._row()], "AAPL")
        assert df.iloc[0]["ratio_den"] == pytest.approx(0.25)

    def test_zero_divisor_skipped(self) -> None:
        row = self._row()
        row["divisor"] = 0.0
        df = _parse_splits([row], "AAPL")
        assert len(df) == 0

    def test_old_ratio_num_not_mapped(self) -> None:
        """ratioNum key (old broken field) must NOT be used."""
        row = self._row()
        row["ratioNum"] = 9.0  # bogus
        df = _parse_splits([row], "AAPL")
        assert df.iloc[0]["ratio_num"] == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# 10. divs — URL override helper
# ---------------------------------------------------------------------------


class TestParseDivs:
    """Parser realignment for /data/hist/divs v1 (PR-Q.2.7)."""

    def _row(self) -> dict[str, Any]:
        return {
            "ticker": "SPY",
            "exDate": "2024-01-19",
            "divAmt": 1.7175,
            "divFreq": "quarterly",
            "declaredDate": "2024-01-11",
        }

    def test_ex_date_from_ex_date(self) -> None:
        df = _parse_divs([self._row()], "SPY")
        assert df.iloc[0]["ex_date"] == "2024-01-19"

    def test_dividend_from_div_amt(self) -> None:
        df = _parse_divs([self._row()], "SPY")
        assert df.iloc[0]["dividend"] == pytest.approx(1.7175)

    def test_old_dividend_key_not_mapped(self) -> None:
        """Old 'dividend' key (wrong field name) must NOT be used."""
        row = self._row()
        row["dividend"] = 9.99  # bogus — old broken field
        # divAmt must win.
        df = _parse_divs([row], "SPY")
        assert df.iloc[0]["dividend"] == pytest.approx(1.7175)


class TestEndpointUrl:
    """_V1_SOURCES / _endpoint_url helper (PR-Q.2.7)."""

    def test_divs_in_v1_sources(self) -> None:
        assert "divs" in _V1_SOURCES

    def test_divs_gets_absolute_v1_url(self) -> None:
        url, is_abs = _endpoint_url("divs", "hist/divs")
        assert is_abs is True
        assert url.startswith("https://api.orats.io/data/")
        assert "hist/divs" in url

    def test_cores_gets_relative_path(self) -> None:
        url, is_abs = _endpoint_url("cores", "hist/cores")
        assert is_abs is False
        assert url == "hist/cores"

    def test_strikes_gets_relative_path(self) -> None:
        url, is_abs = _endpoint_url("strikes", "hist/strikes")
        assert is_abs is False

    def test_divs_url_not_datav2(self) -> None:
        """divs URL must NOT contain datav2 — that path returns 403."""
        url, _ = _endpoint_url("divs", "hist/divs")
        assert "datav2" not in url


# ---------------------------------------------------------------------------
# 11. Empty-response reclassification
# ---------------------------------------------------------------------------


class TestEmptyResponseReclassification:
    """rows=[] → status='stub', not 'fail' (PR-Q.2.7)."""

    def test_empty_cores_response_is_stub(self) -> None:
        """fetch_month returning an empty DataFrame must be classified stub."""
        # Build a minimal WriteContext (local fs, no S3).
        import tempfile
        from pathlib import Path

        from optionsr.ingest.orats.paths import MonthPartition
        from scripts.backfill_orats import (
            RateLimiter,
            WriteContext,
            _process_partition_inner,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            ctx = WriteContext(
                is_s3=False,
                bucket="",
                prefix_base="",
                local_base=Path(tmpdir),
                s3_client=None,
            )

            part = MonthPartition(ticker="XLC", source="cores", year=2016, month=5)

            def empty_fetch(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
                return pd.DataFrame()

            limiter = RateLimiter(rps=0)
            t0 = 0.0

            result = _process_partition_inner(ctx, part, empty_fetch, limiter, t0)

        assert result.status == "stub", f"Expected stub, got {result.status!r}"
        assert result.rows == 0

    def test_empty_strikes_response_is_stub(self) -> None:
        """Empty DataFrame from a non-sparse source must be stub (not fail)."""
        import tempfile
        from pathlib import Path

        from optionsr.ingest.orats.paths import MonthPartition
        from scripts.backfill_orats import (
            RateLimiter,
            WriteContext,
            _process_partition_inner,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            ctx = WriteContext(
                is_s3=False,
                bucket="",
                prefix_base="",
                local_base=Path(tmpdir),
                s3_client=None,
            )
            part = MonthPartition(ticker="XLC", source="strikes", year=2016, month=5)

            def empty_fetch(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
                return pd.DataFrame()

            limiter = RateLimiter(rps=0)
            result = _process_partition_inner(ctx, part, empty_fetch, limiter, 0.0)

        assert result.status == "stub"
        assert result.rows == 0

    def test_empty_stub_reason_message(self) -> None:
        """Stub result must carry an informative error/reason string."""
        import tempfile
        from pathlib import Path

        from optionsr.ingest.orats.paths import MonthPartition
        from scripts.backfill_orats import (
            RateLimiter,
            WriteContext,
            _process_partition_inner,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            ctx = WriteContext(
                is_s3=False,
                bucket="",
                prefix_base="",
                local_base=Path(tmpdir),
                s3_client=None,
            )
            part = MonthPartition(ticker="XLC", source="cores", year=2016, month=5)

            def empty_fetch(source: str, ticker: str, year: int, month: int) -> pd.DataFrame:
                return pd.DataFrame()

            limiter = RateLimiter(rps=0)
            result = _process_partition_inner(ctx, part, empty_fetch, limiter, 0.0)

        assert result.error is not None
        assert "empty response" in result.error.lower()
