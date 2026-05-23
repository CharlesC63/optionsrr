"""Tests for per-source query-mode dispatch in fetch_month (PR-Q.2.5).

Covers:
  1. Each source dispatches to the correct query_mode (schema registry check).
  2. per_day mode: Jan 2024 issues exactly 21 HTTP GETs (business-day count).
  3. per_day mode: empty responses on some days produce a smaller-but-valid DataFrame.
  4. ticker_only mode: single GET issued; output sliced to month bounds.
  5. range mode regression: dailies still issues a single comma-range query.
  6. 302 follow: mocked redirect on strikes resolves — client must have follow_redirects.
  7. ThreadPoolExecutor parallelism cap: concurrent requests never exceed PER_DAY_WORKERS=8.

No live AWS, no live ORATS.
"""

from __future__ import annotations

import threading
from datetime import date
from typing import Any, ClassVar
from unittest.mock import MagicMock, patch

import pandas as pd

from optionsr.ingest.orats.pullers import (
    PER_DAY_WORKERS,
    _business_days,
    fetch_month,
)
from optionsr.ingest.orats.schemas import RAW_SOURCES, get_schema

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_response(data: list[dict]) -> dict:
    """Return a minimal ORATS-style payload dict."""
    return {"data": data}


def _cores_row(trade_date: str) -> dict:
    return {
        "tradeDate": trade_date,
        "ticker": "SPY",
        "iv30d": 21.5,
        "iv60d": 22.0,
        "iv90d": 22.5,
        "ivPctile1y": 55.0,
        "skew30d": -0.05,
    }


def _dailies_row(trade_date: str) -> dict:
    return {
        "tradeDate": trade_date,
        "ticker": "SPY",
        "openPx": 400.0,
        "hiPx": 402.0,
        "loPx": 398.0,
        "clsPx": 401.0,
        "stockVolume": 80_000_000,
    }


def _divs_row(ex_date: str) -> dict:
    # PR-Q.2.7: field names corrected to match live ORATS v1 response.
    # exDate (string), divAmt (float).
    return {"exDate": ex_date, "ticker": "SPY", "divAmt": 1.45}


def _earnings_row(report_date: str) -> dict:
    # PR-Q.2.7: field names corrected to match live ORATS response.
    # earnDate (string), anncTod (int: 1=AM/BMO, 3=PM/AMC, 0=Unspecified).
    return {"earnDate": report_date, "ticker": "AAPL", "anncTod": 1}


# ---------------------------------------------------------------------------
# Test 1 — Dispatch table: each source maps to the correct query_mode
# ---------------------------------------------------------------------------


class TestQueryModeDispatchTable:
    """Verify all 11 raw sources carry the expected query_mode."""

    _EXPECTED: ClassVar[dict[str, str]] = {
        "dailies": "range",
        "cores": "per_day",
        "strikes": "per_day",
        "summaries": "per_day",
        "monies_implied": "per_day",
        "monies_forecast": "per_day",
        "hvs": "per_day",
        "ivrank": "per_day",
        "divs": "ticker_only",
        "earnings": "ticker_only",
        "splits": "ticker_only",
    }

    def test_all_raw_sources_have_expected_query_mode(self) -> None:
        for source in RAW_SOURCES:
            schema = get_schema(source)
            expected = self._EXPECTED[source]
            assert schema.query_mode == expected, (
                f"source={source!r}: expected query_mode={expected!r}, "
                f"got {schema.query_mode!r}"
            )

    def test_derived_sources_default_range(self) -> None:
        # Derived sources are never fetched; their query_mode is irrelevant
        # but must be a valid Literal value.
        for src in ("gex_real", "vix_slope"):
            schema = get_schema(src)
            assert schema.query_mode in ("range", "per_day", "ticker_only")

    def test_ticker_only_sources_are_sparse(self) -> None:
        for source in ("divs", "earnings", "splits"):
            schema = get_schema(source)
            assert schema.sparse is True
            assert schema.query_mode == "ticker_only"


# ---------------------------------------------------------------------------
# Test 2 — per_day mode: Jan 2024 issues exactly 21 business-day GETs
# ---------------------------------------------------------------------------


class TestPerDayCallCount:
    def test_jan_2024_issues_23_gets(self) -> None:
        """Jan 2024 has 23 weekdays (Jan 1=Mon … Jan 31=Wed).
        fetch_month must issue exactly 23 GETs for a per_day source."""
        calls: list[str] = []

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            calls.append(params.get("tradeDate", ""))
            return _make_response([_cores_row(params["tradeDate"])])

        mock_client = MagicMock()

        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("cores", "SPY", 2024, 1, token="tok", http_client=mock_client)

        # Jan 2024: 1 Jan (Mon) through 31 Jan (Wed); 23 weekdays.
        assert len(calls) == 23, f"Expected 23 GETs, got {len(calls)}"
        # All calls must be single dates, not comma-ranges.
        for call_date in calls:
            assert "," not in call_date, f"Got range query on per_day source: {call_date}"
        assert len(df) == 23

    def test_business_days_iterator_skips_weekends(self) -> None:
        days = list(_business_days(date(2024, 1, 1), date(2024, 1, 7)))
        weekday_nums = [d.weekday() for d in days]
        assert all(w < 5 for w in weekday_nums)
        # Mon 1, Tue 2, Wed 3, Thu 4, Fri 5 — 5 days
        assert len(days) == 5


# ---------------------------------------------------------------------------
# Test 3 — per_day mode: empty days produce smaller-but-valid DataFrame
# ---------------------------------------------------------------------------


class TestPerDayPartialData:
    def test_empty_responses_on_some_days_dropped(self) -> None:
        """Simulates a weekend / holiday response (empty data) for some days.

        The function must still return a valid DataFrame for the days that
        did have data.
        """
        # Return rows only for the first business day, empty for the rest.
        first_day: list[str] = []

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            d = params.get("tradeDate", "")
            if not first_day:
                first_day.append(d)
                return _make_response([_cores_row(d)])
            return _make_response([])  # no-data for all other days

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("cores", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert len(df) == 1
        assert df.iloc[0]["trade_date"] == first_day[0]

    def test_all_empty_days_returns_empty_dataframe(self) -> None:
        """All days return empty — should return empty (sparse-safe) DataFrame."""

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            return _make_response([])

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("cores", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert isinstance(df, pd.DataFrame)
        # Empty frame is acceptable for per_day (e.g., holiday-heavy month).
        assert len(df) == 0


# ---------------------------------------------------------------------------
# Test 4 — ticker_only mode: single GET; output sliced to month bounds
# ---------------------------------------------------------------------------


class TestTickerOnlyMode:
    def test_single_get_issued(self) -> None:
        """divs/earnings/splits must issue exactly one GET with no tradeDate."""
        calls: list[dict] = []

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            calls.append(dict(params))
            # Return two dividend events spanning three months.
            return _make_response(
                [
                    _divs_row("2024-01-15"),
                    _divs_row("2024-02-20"),
                    _divs_row("2024-03-18"),
                ]
            )

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("divs", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert len(calls) == 1, f"Expected 1 GET, got {len(calls)}"
        assert "tradeDate" not in calls[0], "ticker_only must not send tradeDate param"
        # Slice to Jan 2024: only the 2024-01-15 row should survive.
        assert len(df) == 1
        assert df.iloc[0]["ex_date"] == "2024-01-15"

    def test_ticker_only_empty_month_returns_empty(self) -> None:
        """Month with no dividend events returns empty DataFrame."""

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            return _make_response([_divs_row("2024-06-15")])

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("divs", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 0


# ---------------------------------------------------------------------------
# Test 5 — range mode regression: dailies issues a single comma-range query
# ---------------------------------------------------------------------------


class TestRangeModeRegression:
    def test_dailies_issues_single_range_query(self) -> None:
        """Regression: dailies must still use a comma-range tradeDate."""
        calls: list[dict] = []

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            calls.append(dict(params))
            return _make_response([_dailies_row("2024-01-02")])

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            fetch_month("dailies", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert len(calls) == 1, f"dailies must issue exactly 1 GET, got {len(calls)}"
        trade_date = calls[0]["tradeDate"]
        assert "," in trade_date, f"dailies must send comma-range, got {trade_date!r}"
        assert trade_date == "2024-01-01,2024-01-31"


# ---------------------------------------------------------------------------
# Test 6 — 302 follow: fallback client is built with follow_redirects=True
# ---------------------------------------------------------------------------


class TestRedirectFollow:
    def test_fallback_client_has_follow_redirects(self) -> None:
        """When no http_client is provided, the short-lived client must have
        follow_redirects=True so strikes 302→presigned-S3 redirects work."""
        import httpx

        created_clients: list[httpx.Client] = []
        original_init = httpx.Client.__init__

        def capturing_init(self: httpx.Client, **kwargs: Any) -> None:
            created_clients.append(self)
            original_init(self, **kwargs)

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            return _make_response([_cores_row(params.get("tradeDate", "2024-01-02"))])

        with (
            patch("httpx.Client.__init__", capturing_init),
            patch(
                "optionsr.ingest.orats.pullers._get_with_retry",
                side_effect=fake_get_with_retry,
            ),
        ):
            fetch_month("cores", "SPY", 2024, 1, token="tok")

        # At least one client must have been constructed; verify follow_redirects.
        assert len(created_clients) >= 1
        for client in created_clients:
            assert (
                client.follow_redirects is True
            ), "httpx.Client must have follow_redirects=True for strikes redirect support"

    def test_shared_client_passed_through(self) -> None:
        """When http_client is provided it is passed straight to _get_with_retry."""
        received_clients: list[Any] = []

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            received_clients.append(http)
            return _make_response([_dailies_row("2024-01-02")])

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            fetch_month("dailies", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert all(c is mock_client for c in received_clients)


# ---------------------------------------------------------------------------
# Test 7 — Concurrency cap: per-day fan-out never exceeds PER_DAY_WORKERS
# ---------------------------------------------------------------------------


class TestConcurrencyCapPerDay:
    def test_concurrent_requests_never_exceed_per_day_workers(self) -> None:
        """Track peak simultaneous in-flight requests using a counter protected
        by a lock.  Peak must never exceed PER_DAY_WORKERS=8."""
        import time

        counter_lock = threading.Lock()
        peak: list[int] = [0]
        active: list[int] = [0]

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            with counter_lock:
                active[0] += 1
                if active[0] > peak[0]:
                    peak[0] = active[0]
            try:
                time.sleep(0.005)  # hold the slot to encourage overlap
                return _make_response([_cores_row(params.get("tradeDate", "2024-01-02"))])
            finally:
                with counter_lock:
                    active[0] -= 1

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("cores", "SPY", 2024, 1, token="tok", http_client=mock_client)

        assert (
            peak[0] <= PER_DAY_WORKERS
        ), f"Peak concurrent={peak[0]} exceeded PER_DAY_WORKERS={PER_DAY_WORKERS}"
        # Jan 2024 has 23 business days; all should return data.
        assert len(df) == 23


# ---------------------------------------------------------------------------
# Test 8 — Regression: per_day holiday 404 does not stub the whole month
# ---------------------------------------------------------------------------


class TestPerDayHoliday404Resilience:
    def test_per_day_holiday_404_does_not_stub_month(self) -> None:
        """A single-day 404 (e.g. New Year's Day) must not abort the month.

        Regression for PR-Q.2.5 where OratsHistHTTPError from a holiday 404
        propagated out of the ThreadPoolExecutor and classified the entire
        (ticker, month) as stub (ok=0 stub=4 observed live on Jan 2024).

        Setup:
          - 2024-01-01 (Mon, New Year's Day)  → _get_with_retry raises
                                                OratsHistHTTPError (404)
          - 2024-01-02 (Tue)                  → 200 OK, one valid row
          - 2024-01-03 (Wed)                  → 200 OK, one valid row
          - All other Jan 2024 business days  → 200 OK, empty data list

        Expected: non-empty DataFrame with exactly 2 rows; no exception.
        """
        from optionsr.data.historical._orats_base import OratsHistHTTPError

        holiday = "2024-01-01"
        good_days = {"2024-01-02", "2024-01-03"}

        def fake_get_with_retry(http: Any, endpoint: str, params: dict, **kwargs: Any) -> dict:
            d = params.get("tradeDate", "")
            if d == holiday:
                raise OratsHistHTTPError(f"ORATS {endpoint} returned HTTP 404: Not Found")
            if d in good_days:
                return _make_response([_cores_row(d)])
            return _make_response([])

        mock_client = MagicMock()
        with patch(
            "optionsr.ingest.orats.pullers._get_with_retry",
            side_effect=fake_get_with_retry,
        ):
            df = fetch_month("cores", "SPY", 2024, 1, token="tok", http_client=mock_client)

        # Must not raise — no exception propagated.
        assert isinstance(df, pd.DataFrame)
        # Exactly the two good days must be present; holiday silently skipped.
        assert len(df) == 2, f"Expected 2 rows (holiday skipped), got {len(df)}"
        trade_dates = set(df["trade_date"].tolist())
        assert trade_dates == good_days, f"Expected trade_dates={good_days}, got {trade_dates}"
