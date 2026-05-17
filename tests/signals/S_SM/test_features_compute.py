"""Unit tests for S-SM feature compute function (f13).

No network. All payloads come from the JSON fixture under
``tests/signals/S_SM/fixtures/`` or are constructed inline.
"""

from __future__ import annotations

import datetime as dt
import math

import pytest

from optionsr.signals.S_SM._common import (
    F_DOLLARS,
    F_REPORTED_DATE,
    F_SIGN,
    F_TICKER,
    STOCK_ACT_LAG_DAYS,
    apply_stock_act_lag,
    extract_rows,
    normalise_as_of,
    parse_amount_dollars,
    rows_to_frame,
    select_top_leaders,
    sign_from_txn_type,
)
from optionsr.signals.S_SM.f13 import compute as f13_compute

# ---------------------------------------------------------------------------
# extract_rows + rows_to_frame
# ---------------------------------------------------------------------------


def test_extract_rows_missing_data_raises() -> None:
    with pytest.raises(ValueError, match="missing 'data' key"):
        extract_rows({})


def test_extract_rows_wrong_type_raises() -> None:
    with pytest.raises(ValueError, match="must be a list"):
        extract_rows({"data": "nope"})


def test_rows_to_frame_empty_data_returns_empty_frame() -> None:
    frame = rows_to_frame({"data": []})
    assert frame.empty
    # Canonical columns still present.
    assert {F_TICKER, F_REPORTED_DATE, F_SIGN, F_DOLLARS}.issubset(frame.columns)


def test_rows_to_frame_drops_null_ticker_rows(congress_payload: dict) -> None:
    frame = rows_to_frame(congress_payload)
    # Fixture has 10 rows but one has ticker=None - dropped.
    assert len(frame) == 9
    assert frame[F_TICKER].notna().all()


def test_rows_to_frame_uppercases_tickers() -> None:
    payload = {
        "data": [
            {
                "ticker": "spy",
                "reported_date": "2026-03-25",
                "transaction_date": "2026-03-10",
                "transaction_type": "Purchase",
                "amount": "$50,000",
                "member_name": "X",
            }
        ]
    }
    frame = rows_to_frame(payload)
    assert frame[F_TICKER].iloc[0] == "SPY"


def test_rows_to_frame_handles_alias_columns() -> None:
    """UW has used multiple aliases for the same field across schema versions."""
    payload = {
        "data": [
            {
                "symbol": "AAPL",  # alias for ticker
                "filed_at": "2026-03-25",  # alias for reported_date
                "txn_date": "2026-03-10",  # alias for transaction_date
                "type": "Purchase",  # alias for transaction_type
                "amounts": "$1,001 - $15,000",  # alias for amount
                "politician": "Smith, John",  # alias for member_name
            }
        ]
    }
    frame = rows_to_frame(payload)
    assert frame[F_TICKER].iloc[0] == "AAPL"
    assert frame[F_SIGN].iloc[0] == 1


# ---------------------------------------------------------------------------
# sign_from_txn_type
# ---------------------------------------------------------------------------


def test_sign_from_txn_type_purchase_is_plus_one() -> None:
    assert sign_from_txn_type("Purchase") == 1
    assert sign_from_txn_type("purchase") == 1


def test_sign_from_txn_type_sale_is_minus_one() -> None:
    assert sign_from_txn_type("Sale") == -1
    assert sign_from_txn_type("Sale (Partial)") == -1
    assert sign_from_txn_type("Sale (Full)") == -1


def test_sign_from_txn_type_other_is_zero() -> None:
    assert sign_from_txn_type("Exchange") == 0
    assert sign_from_txn_type("Receive") == 0
    assert sign_from_txn_type("") == 0
    assert sign_from_txn_type(None) == 0


# ---------------------------------------------------------------------------
# parse_amount_dollars
# ---------------------------------------------------------------------------


def test_parse_amount_range_midpoint() -> None:
    assert parse_amount_dollars("$1,001 - $15,000") == 8000.5


def test_parse_amount_single_value() -> None:
    assert parse_amount_dollars("$50,000") == 50000.0


def test_parse_amount_numeric_passthrough() -> None:
    assert parse_amount_dollars(50_000) == 50000.0
    assert parse_amount_dollars(50_000.5) == 50000.5


def test_parse_amount_none_or_empty_is_nan() -> None:
    assert math.isnan(parse_amount_dollars(None))
    assert math.isnan(parse_amount_dollars(""))
    assert math.isnan(parse_amount_dollars("   "))


def test_parse_amount_unparseable_is_nan() -> None:
    assert math.isnan(parse_amount_dollars("undisclosed"))


# ---------------------------------------------------------------------------
# apply_stock_act_lag
# ---------------------------------------------------------------------------


def test_apply_stock_act_lag_drops_recent_filings(congress_payload: dict) -> None:
    frame = rows_to_frame(congress_payload)
    as_of = dt.date(2026, 5, 16)
    lagged = apply_stock_act_lag(frame, as_of=as_of)
    cutoff = as_of - dt.timedelta(days=STOCK_ACT_LAG_DAYS)
    assert (lagged[F_REPORTED_DATE] <= cutoff).all()
    # Two rows in the fixture are within the lag window.
    assert len(lagged) == len(frame) - 2


def test_apply_stock_act_lag_drops_missing_reported_date() -> None:
    payload = {
        "data": [
            {
                "ticker": "SPY",
                # no reported_date
                "transaction_date": "2026-03-10",
                "transaction_type": "Purchase",
                "amount": "$50,000",
                "member_name": "X",
            }
        ]
    }
    frame = rows_to_frame(payload)
    lagged = apply_stock_act_lag(frame, as_of=dt.date(2026, 5, 16))
    assert lagged.empty


def test_apply_stock_act_lag_empty_frame_is_noop() -> None:
    frame = rows_to_frame({"data": []})
    lagged = apply_stock_act_lag(frame, as_of=dt.date(2026, 5, 16))
    assert lagged.empty


# ---------------------------------------------------------------------------
# select_top_leaders
# ---------------------------------------------------------------------------


def test_select_top_leaders_keeps_only_top_n() -> None:
    payload = {
        "data": [
            {
                "ticker": "SPY",
                "reported_date": "2026-03-25",
                "transaction_date": "2026-03-10",
                "transaction_type": "Purchase",
                "amount": "$50,000",
                "member_name": name,
            }
            for name in (["A"] * 5 + ["B"] * 3 + ["C"] * 1)
        ]
    }
    frame = rows_to_frame(payload)
    top = select_top_leaders(frame, top_n=2)
    assert set(top["member_name"].unique()) == {"A", "B"}


def test_select_top_leaders_empty_frame_is_noop() -> None:
    frame = rows_to_frame({"data": []})
    top = select_top_leaders(frame, top_n=10)
    assert top.empty


# ---------------------------------------------------------------------------
# normalise_as_of
# ---------------------------------------------------------------------------


def test_normalise_as_of_accepts_date() -> None:
    d = dt.date(2026, 5, 16)
    assert normalise_as_of(d) == d


def test_normalise_as_of_accepts_datetime() -> None:
    assert normalise_as_of(dt.datetime(2026, 5, 16, 14, 30)) == dt.date(2026, 5, 16)


def test_normalise_as_of_accepts_iso_string() -> None:
    assert normalise_as_of("2026-05-16") == dt.date(2026, 5, 16)


# ---------------------------------------------------------------------------
# f13 - congress_leader_signal
# ---------------------------------------------------------------------------


def test_f13_returns_expected_signed_dollar_sum(congress_payload: dict) -> None:
    """End-to-end against the hand-computed fixture value.

    Fixture rows that survive the 45-day lag filter and the 90+45 day
    window for SPY are:
        * Pelosi Purchase 2026-03-25 (mid 175,000.5)  -> +175,000.5
        * Pelosi Purchase 2026-03-20 (mid 75,000.5)   ->  +75,000.5
        * Tuberville Sale 2026-03-05 (mid 32,500.5)   ->  -32,500.5
        * Greene Purchase 2026-02-01 (mid 32,500.5)   ->  +32,500.5
        * Greene Sale     2026-02-10 (mid 32,500.5)   ->  -32,500.5
    Net = +217,500.50.
    """
    val = f13_compute(
        congress_payload,
        ticker="SPY",
        as_of=dt.date(2026, 5, 16),
    )
    assert math.isclose(val, 217_500.50, abs_tol=1e-6)


def test_f13_zero_when_no_qualifying_trades(congress_payload: dict) -> None:
    """A ticker with no leader trades returns 0.0, not NaN."""
    val = f13_compute(
        congress_payload,
        ticker="NVDA",
        as_of=dt.date(2026, 5, 16),
    )
    assert val == 0.0


def test_f13_enforces_45_day_lag(congress_payload: dict) -> None:
    """An as_of that puts every trade inside the 45-day lag window returns 0.

    Fixture's earliest SPY ``reported_date`` is ``2025-12-01``.  With
    ``as_of=2025-12-15`` the cutoff is ``2025-10-31``; every SPY trade in
    the fixture has ``reported_date > cutoff`` and is therefore dropped by
    the STOCK Act lag guard.  The signal must collapse to ``0.0``.
    """
    val = f13_compute(
        congress_payload,
        ticker="SPY",
        as_of=dt.date(2025, 12, 15),
    )
    assert val == 0.0


def test_f13_window_filter() -> None:
    """Trades older than ``window_days + lag_days`` before as_of are dropped."""
    payload = {
        "data": [
            {
                "ticker": "SPY",
                "reported_date": "2025-01-01",  # very old
                "transaction_date": "2024-12-15",
                "transaction_type": "Purchase",
                "amount": "$100,000",
                "member_name": "X",
            }
        ]
    }
    val = f13_compute(
        payload,
        ticker="SPY",
        as_of=dt.date(2026, 5, 16),
    )
    assert val == 0.0


def test_f13_empty_payload_returns_zero() -> None:
    val = f13_compute(
        {"data": []},
        ticker="SPY",
        as_of=dt.date(2026, 5, 16),
    )
    assert val == 0.0


def test_f13_accepts_string_as_of(congress_payload: dict) -> None:
    """Caller can pass an ISO date string for ``as_of``."""
    val = f13_compute(
        congress_payload,
        ticker="SPY",
        as_of="2026-05-16",
    )
    assert math.isclose(val, 217_500.50, abs_tol=1e-6)


def test_f13_ticker_is_case_insensitive(congress_payload: dict) -> None:
    val_upper = f13_compute(
        congress_payload, ticker="SPY", as_of=dt.date(2026, 5, 16)
    )
    val_lower = f13_compute(
        congress_payload, ticker="spy", as_of=dt.date(2026, 5, 16)
    )
    assert val_upper == val_lower


def test_f13_top_n_one_keeps_only_top_member(congress_payload: dict) -> None:
    """With top_n=1, only the single most-active member contributes.

    In the fixture's lag-filtered SPY universe, Pelosi has 2 SPY
    trades (most), so f13 with top_n=1 should equal her contributions
    only: +175,000.5 + +75,000.5 = +250,001.0.

    NOTE: select_top_leaders ranks by count across the entire
    lag-filtered, window-filtered frame BEFORE the ticker filter is
    applied, so a member trading heavily in non-SPY tickers could
    edge out a SPY-only trader.  In our fixture Pelosi has more
    total qualifying trades than anyone else regardless, so the
    expected value is hers.
    """
    val = f13_compute(
        congress_payload,
        ticker="SPY",
        as_of=dt.date(2026, 5, 16),
        top_n=1,
    )
    assert math.isclose(val, 250_001.0, abs_tol=1e-6)


def test_f13_pitfall_3_is_hard_guarded(congress_payload: dict) -> None:
    """Lowering lag_days to 0 (intentional misuse) lets recent trades through.

    This test documents that the 45-day floor is enforced inside
    compute via the default ``lag_days=45``.  A caller who overrides
    it to 0 takes responsibility for pitfall #3 themselves - the
    sleeve emits whatever they ask for, but the strategy layer is
    where confirmation-only discipline lives.
    """
    val_default = f13_compute(
        congress_payload, ticker="SPY", as_of=dt.date(2026, 5, 16)
    )
    val_no_lag = f13_compute(
        congress_payload, ticker="SPY", as_of=dt.date(2026, 5, 16), lag_days=0
    )
    # Without lag, the two within-window trades (Pelosi Purchase $75k mid
    # and Tuberville Sale $32,500.5 mid) get added: +75,000.5 - 32,500.5
    # = +42,500.0 over the default value.
    assert math.isclose(
        val_no_lag - val_default, 42_500.0, abs_tol=1e-6
    )
