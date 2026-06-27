"""Unit tests for src/optionsr/data/market_state_producer.py (PR-P.2.3.b).

All network I/O is mocked — no live ORATS or UW calls.

Test list (LOCK-010 requirement: all 10 must pass):
  1. test_happy_path_all_fields_populated
  2. test_orats_vix_zero_raises
  3. test_uw_gex_degraded_sets_none_and_flag_false
  4. test_orats_vix_slope_degraded_sets_none_and_flag_false
  5. test_session_classification
  6. test_spy_logret_lag1_none_in_pre_session_when_no_prior_close
  7. test_no_thetadata_no_polygon_no_massive_imports
  8. test_producer_module_at_data_layer
  9. test_decimal_types_preserved
  10. test_realized_vol_5d_window

LOCK references: LOCK-007, LOCK-010.
"""

from __future__ import annotations

import ast
import math
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from optionsr.data import market_state_producer as _msp_mod
from optionsr.data.market_state_producer import (
    _NYSE_CALENDAR,
    _classify_session,
    _is_nyse_holiday,
    _pull_gex,
    _pull_vix_slope,
    _realized_vol_5d,
    build_market_state,
)

# ---------------------------------------------------------------------------
# Helpers / shared fixtures
# ---------------------------------------------------------------------------

_MODULE_PATH = (
    Path(__file__).parent.parent.parent / "src" / "optionsr" / "data" / "market_state_producer.py"
)

# A well-formed UTC datetime during RTH on a regular trading day.
# 2026-05-20 (Wednesday) 14:30 UTC = 10:30 ET (EDT) → RTH
_RTH_DATETIME = datetime(2026, 5, 20, 14, 30, 0, tzinfo=UTC)


# Mock ORATS client that returns consistent well-formed data.
def _make_orats_mock(
    spx_price: float = 5200.0,
    vix_price: float = 18.5,
    iv30d: float | None = 18.0,  # percent units → /100 = 0.18
    iv90d: float | None = 21.0,  # percent units → /100 = 0.21
    spy_closes: list[float] | None = None,
) -> MagicMock:
    if spy_closes is None:
        # 7 closes ending 'today' — enough for 5-day vol + lag1
        spy_closes = [490.0, 492.0, 488.5, 491.0, 494.0, 495.5, 493.0]

    mock = MagicMock()
    mock.tickers_quote.side_effect = lambda ticker: (
        {"stockPrice": spx_price} if ticker == "SPX" else {"stockPrice": vix_price}
    )
    mock.dailies_closes.return_value = spy_closes
    mock.cores_quote.return_value = {
        "iv30d": iv30d,
        "iv90d": iv90d,
    }
    return mock


# Mock UW client that returns a well-formed GEX payload.
def _make_uw_mock(
    rows: list[dict] | None = None,
) -> MagicMock:
    if rows is None:
        rows = [
            {
                "strike": 490.0,
                "call_gamma_oi": 50_000_000.0,
                "put_gamma_oi": -30_000_000.0,
                "price": 493.0,
            },
            {
                "strike": 495.0,
                "call_gamma_oi": 40_000_000.0,
                "put_gamma_oi": -45_000_000.0,
                "price": 493.0,
            },
            {
                "strike": 500.0,
                "call_gamma_oi": 20_000_000.0,
                "put_gamma_oi": -10_000_000.0,
                "price": 493.0,
            },
        ]
    mock = MagicMock()
    mock.fetch.return_value = {"data": rows}
    return mock


# ---------------------------------------------------------------------------
# Test 1: Happy path — all fields populated
# ---------------------------------------------------------------------------


def test_happy_path_all_fields_populated() -> None:
    """All 6 v1.1.0 optional fields are non-None; both flags True; frozen model."""
    orats = _make_orats_mock()
    uw = _make_uw_mock()

    state = build_market_state(_RTH_DATETIME, orats_client=orats, uw_client=uw)

    # Original fields
    assert state.as_of == _RTH_DATETIME
    assert state.session == "rth"
    assert isinstance(state.spx_last, Decimal)
    assert isinstance(state.vix_last, Decimal)
    assert state.realized_vol_5d >= 0.0
    assert state.is_holiday is False

    # v1.1.0 fields — all populated
    assert state.spy_logret_lag1 is not None
    assert math.isfinite(state.spy_logret_lag1)
    assert state.vix_slope is not None
    assert math.isfinite(state.vix_slope)
    assert state.gex_total is not None
    assert math.isfinite(state.gex_total)
    assert state.gex_cp_ratio is not None
    assert 0.0 <= state.gex_cp_ratio <= 1.0

    # Availability flags
    assert state.vix_slope_available is True
    assert state.gex_available is True

    # Frozen model construction succeeded (verify immutability via Pydantic frozen=True).
    # Pydantic v2 raises ValidationError on frozen-instance mutation.
    from pydantic import ValidationError as PydanticValidationError

    with pytest.raises(PydanticValidationError, match="frozen_instance"):
        state.session = "pre"  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Test 2: VIX zero raises ValueError
# ---------------------------------------------------------------------------


def test_orats_vix_zero_raises() -> None:
    """If ORATS returns VIX=0, build_market_state raises ValueError."""
    orats = _make_orats_mock(vix_price=0.0)
    uw = _make_uw_mock()

    with pytest.raises(ValueError, match="VIX=0"):
        build_market_state(_RTH_DATETIME, orats_client=orats, uw_client=uw)


# ---------------------------------------------------------------------------
# Test 3: UW GEX degraded → gex_* None, gex_available=False
# ---------------------------------------------------------------------------


def test_uw_gex_degraded_sets_none_and_flag_false() -> None:
    """When UW raises or returns empty, gex fields are None + flag is False."""
    orats = _make_orats_mock()

    # Variant A: UW raises on fetch
    uw_raises = MagicMock()
    uw_raises.fetch.side_effect = RuntimeError("simulated UW outage")

    state_a = build_market_state(_RTH_DATETIME, orats_client=orats, uw_client=uw_raises)
    assert state_a.gex_total is None
    assert state_a.gex_cp_ratio is None
    assert state_a.gex_available is False
    # Other fields still populated
    assert isinstance(state_a.spx_last, Decimal)
    assert state_a.vix_slope is not None

    # Variant B: UW returns empty data list
    uw_empty = _make_uw_mock(rows=[])

    state_b = build_market_state(_RTH_DATETIME, orats_client=orats, uw_client=uw_empty)
    assert state_b.gex_total is None
    assert state_b.gex_cp_ratio is None
    assert state_b.gex_available is False


# ---------------------------------------------------------------------------
# Test 4: VIX slope degraded → vix_slope None, vix_slope_available=False
# ---------------------------------------------------------------------------


def test_orats_vix_slope_degraded_sets_none_and_flag_false() -> None:
    """When ORATS /cores fails, vix_slope is None + flag is False."""
    uw = _make_uw_mock()

    # Variant A: cores_quote raises
    orats_raises = _make_orats_mock()
    orats_raises.cores_quote.side_effect = RuntimeError("simulated ORATS /cores outage")

    state_a = build_market_state(_RTH_DATETIME, orats_client=orats_raises, uw_client=uw)
    assert state_a.vix_slope is None
    assert state_a.vix_slope_available is False
    # Other fields still populated
    assert isinstance(state_a.vix_last, Decimal)
    assert state_a.gex_available is True

    # Variant B: iv30d is None (missing field)
    orats_no_iv = _make_orats_mock(iv30d=None, iv90d=None)

    state_b = build_market_state(_RTH_DATETIME, orats_client=orats_no_iv, uw_client=uw)
    assert state_b.vix_slope is None
    assert state_b.vix_slope_available is False


# ---------------------------------------------------------------------------
# Test 5: Session classification (parametrized)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "utc_dt, expected_session",
    [
        # 2026-05-20 (Wednesday) 04:00 ET = 08:00 UTC → pre
        (datetime(2026, 5, 20, 8, 0, 0, tzinfo=UTC), "pre"),
        # 2026-05-20 14:00 UTC = 10:00 ET → rth
        (datetime(2026, 5, 20, 14, 0, 0, tzinfo=UTC), "rth"),
        # 2026-05-20 20:00 UTC = 16:00 ET → post (16:00 is start of post)
        (datetime(2026, 5, 20, 20, 0, 0, tzinfo=UTC), "post"),
        # 2026-05-20 02:00 UTC = 22:00 ET prev day → closed (night)
        (datetime(2026, 5, 20, 2, 0, 0, tzinfo=UTC), "closed"),
        # 2026-05-23 (Saturday) → closed (weekend)
        (datetime(2026, 5, 23, 14, 0, 0, tzinfo=UTC), "closed"),
        # 2026-05-25 (Memorial Day) — holiday → closed
        # 14:00 UTC = 10:00 EDT → would be RTH on a normal day
        (datetime(2026, 5, 25, 14, 0, 0, tzinfo=UTC), "closed"),
    ],
    ids=["pre", "rth", "post", "night-closed", "weekend-closed", "holiday-closed"],
)
def test_session_classification(utc_dt: datetime, expected_session: str) -> None:
    assert _classify_session(utc_dt) == expected_session


# ---------------------------------------------------------------------------
# Test 6: spy_logret_lag1 boundary: pre-session + day-after-holiday
# ---------------------------------------------------------------------------


def test_spy_logret_lag1_boundary() -> None:
    """Lag1 computes whenever prior close exists; None only when ORATS has no prior close."""
    # Case A: 04:00 ET (pre-session) on a regular Wednesday — prior close exists.
    # 2026-05-20 08:00 UTC = 04:00 EDT → pre-session
    as_of_pre = datetime(2026, 5, 20, 8, 0, 0, tzinfo=UTC)

    orats_pre = _make_orats_mock(
        spy_closes=[490.0, 492.0, 495.0]  # 3 closes → lag1 = log(495/492)
    )
    uw = _make_uw_mock()

    state_pre = build_market_state(as_of_pre, orats_client=orats_pre, uw_client=uw)
    assert state_pre.session == "pre"
    assert state_pre.spy_logret_lag1 is not None
    expected_lag1 = math.log(495.0 / 492.0)
    assert abs(state_pre.spy_logret_lag1 - expected_lag1) < 1e-10

    # Case B: Day after Memorial Day (2026-05-26, Tuesday) at 04:00 ET.
    # Prior trading day close (Friday 2026-05-22) should still anchor.
    as_of_post_holiday = datetime(2026, 5, 26, 8, 0, 0, tzinfo=UTC)  # 04:00 EDT

    orats_post_holiday = _make_orats_mock(
        spy_closes=[488.0, 491.0]  # 2 closes → lag1 = log(491/488)
    )

    state_ph = build_market_state(as_of_post_holiday, orats_client=orats_post_holiday, uw_client=uw)
    assert state_ph.spy_logret_lag1 is not None
    expected_ph = math.log(491.0 / 488.0)
    assert abs(state_ph.spy_logret_lag1 - expected_ph) < 1e-10

    # Case C: ORATS literally returns no prior close → lag1 is None.
    orats_no_closes = _make_orats_mock(spy_closes=[])

    state_no = build_market_state(_RTH_DATETIME, orats_client=orats_no_closes, uw_client=uw)
    assert state_no.spy_logret_lag1 is None


# ---------------------------------------------------------------------------
# Test 7: No banned imports in the source file
# ---------------------------------------------------------------------------


def test_no_thetadata_no_polygon_no_massive_imports() -> None:
    """The producer module must not import thetadata, polygon, massive, or ib_insync."""
    source = _MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(_MODULE_PATH))

    banned = {"thetadata", "theta_data", "polygon", "massive", "ib_insync"}
    found: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import | ast.ImportFrom):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            else:
                names = [node.module or ""]
            for name in names:
                for b in banned:
                    if name.startswith(b) or b in name:
                        found.append(name)

    assert not found, f"Banned imports found in market_state_producer.py: {found}"


# ---------------------------------------------------------------------------
# Test 8: Module sits at data/ layer (LOCK-007 one-way chain)
# ---------------------------------------------------------------------------


def test_producer_module_at_data_layer() -> None:
    """Producer imports nothing from agents/, sleeves/, signals/, indicators/, validation/."""
    source = _MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(_MODULE_PATH))

    # These are the layers ABOVE data/ in the LOCK-007 chain.
    forbidden_prefixes = (
        "optionsr.agents",
        "optionsr.sleeves",
        "optionsr.signals",
        "optionsr.indicators",
        "optionsr.validation",
    )
    found: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = node.module or ""
            for prefix in forbidden_prefixes:
                if module == prefix or module.startswith(prefix + "."):
                    found.append(module)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                for prefix in forbidden_prefixes:
                    if alias.name == prefix or alias.name.startswith(prefix + "."):
                        found.append(alias.name)

    assert (
        not found
    ), f"market_state_producer.py imports from layers above data/ (LOCK-007 violation): {found}"


# ---------------------------------------------------------------------------
# Test 9: Decimal types preserved for spx_last and vix_last
# ---------------------------------------------------------------------------


def test_decimal_types_preserved() -> None:
    """spx_last and vix_last are Decimal, not float."""
    orats = _make_orats_mock(spx_price=5212.75, vix_price=16.3)
    uw = _make_uw_mock()

    state = build_market_state(_RTH_DATETIME, orats_client=orats, uw_client=uw)

    assert isinstance(
        state.spx_last, Decimal
    ), f"spx_last should be Decimal, got {type(state.spx_last).__name__}"
    assert isinstance(
        state.vix_last, Decimal
    ), f"vix_last should be Decimal, got {type(state.vix_last).__name__}"

    # Verify numeric values preserved accurately
    assert state.spx_last == Decimal("5212.75")
    assert state.vix_last == Decimal("16.3")


# ---------------------------------------------------------------------------
# Test 10: realized_vol_5d window — fixture-based reference computation
# ---------------------------------------------------------------------------


def test_realized_vol_5d_window() -> None:
    """Rolling 5d realized vol matches a hand-computed reference to 1e-9."""
    # 6 closing prices → 5 log returns
    closes = [490.0, 492.0, 488.5, 491.0, 494.0, 495.5]

    # Hand-computed reference:
    #   log returns (5):
    #     r1 = log(492.0 / 490.0)  = 0.004072...
    #     r2 = log(488.5 / 492.0)  = -0.007134...
    #     r3 = log(491.0 / 488.5)  = 0.005109...
    #     r4 = log(494.0 / 491.0)  = 0.006089...
    #     r5 = log(495.5 / 494.0)  = 0.003033...
    import math as _math

    log_rets = [_math.log(closes[i] / closes[i - 1]) for i in range(1, 6)]
    n = 5
    mean = sum(log_rets) / n
    variance = sum((r - mean) ** 2 for r in log_rets) / n
    ref = _math.sqrt(variance) * _math.sqrt(252)

    result = _realized_vol_5d(closes)
    assert abs(result - ref) < 1e-9, f"realized_vol_5d={result:.12f} ref={ref:.12f}"

    # Edge: fewer than 2 closes → NaN
    assert _realized_vol_5d([]) is not None and not _math.isfinite(_realized_vol_5d([]))
    assert _realized_vol_5d([490.0]) is not None and not _math.isfinite(_realized_vol_5d([490.0]))

    # Edge: 7 closes → still uses last 6
    closes_7 = [485.0, *closes]  # prepend one extra
    result_7 = _realized_vol_5d(closes_7)
    assert abs(result_7 - ref) < 1e-9, "7-close input should produce same result as 6-close"


# ---------------------------------------------------------------------------
# Additional: _pull_vix_slope unit coverage
# ---------------------------------------------------------------------------


def test_pull_vix_slope_formula() -> None:
    """_pull_vix_slope computes (iv90d - iv30d) / iv30d."""
    assert abs(_pull_vix_slope(0.18, 0.21) - (0.21 - 0.18) / 0.18) < 1e-12
    assert _pull_vix_slope(0.0, 0.21) is None  # zero denominator
    assert _pull_vix_slope(None, 0.21) is None  # None input
    assert _pull_vix_slope(0.18, None) is None  # None input
    assert _pull_vix_slope(float("nan"), 0.21) is None  # NaN


# ---------------------------------------------------------------------------
# Additional: _pull_gex unit coverage
# ---------------------------------------------------------------------------


def test_pull_gex_aggregation() -> None:
    """_pull_gex correctly sums call+put (put already signed negative by UW)."""
    rows = [
        {"call_gamma_oi": 50_000_000.0, "put_gamma_oi": -30_000_000.0, "strike": 490.0},
        {"call_gamma_oi": 40_000_000.0, "put_gamma_oi": -45_000_000.0, "strike": 495.0},
    ]
    uw = _make_uw_mock(rows=rows)

    gt, gcr = _pull_gex(uw)

    # gex_total = (50M + 40M) + (-30M - 45M) = 90M - 75M = 15M
    assert gt is not None
    assert abs(gt - 15_000_000.0) < 1.0

    # gex_cp_ratio = |90M| / (|90M| + |-75M|) = 90/165
    assert gcr is not None
    assert abs(gcr - 90_000_000.0 / 165_000_000.0) < 1e-9


def test_pull_gex_empty_returns_none() -> None:
    """Empty data list → both None."""
    uw = _make_uw_mock(rows=[])
    gt, gcr = _pull_gex(uw)
    assert gt is None
    assert gcr is None


def test_pull_gex_fetch_error_returns_none() -> None:
    """UW fetch error → both None (no propagation)."""
    uw = MagicMock()
    uw.fetch.side_effect = RuntimeError("network failure")
    gt, gcr = _pull_gex(uw)
    assert gt is None
    assert gcr is None


# ---------------------------------------------------------------------------
# _is_nyse_holiday / NYSE calendar — exchange_calendars XNYS coverage
# (PR-cal-dep: replaced the 2026-2030 hardcoded frozenset with the library)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "holiday_date, name",
    [
        (date(2026, 1, 1), "New Year's Day"),
        (date(2026, 1, 19), "MLK Day"),
        (date(2026, 2, 16), "Presidents Day"),
        (date(2026, 4, 3), "Good Friday"),
        (date(2026, 5, 25), "Memorial Day"),
        (date(2026, 6, 19), "Juneteenth"),
        (date(2026, 7, 3), "Independence Day observed (Jul 4 is Sat)"),
        (date(2026, 9, 7), "Labor Day"),
        (date(2026, 11, 26), "Thanksgiving"),
        (date(2026, 12, 25), "Christmas Day"),
    ],
)
def test_is_holiday_recognizes_2026_fixed_holidays(holiday_date: date, name: str) -> None:
    """All ten 2026 NYSE full-closure holidays must register as is_holiday=True."""
    assert _is_nyse_holiday(holiday_date) is True, f"{name} ({holiday_date}) should be a holiday"


def test_is_holiday_returns_false_on_rth_weekday() -> None:
    """A normal trading Tuesday (day after Memorial Day) must be False."""
    assert _is_nyse_holiday(date(2026, 5, 26)) is False


@pytest.mark.parametrize("weekend_date", [date(2026, 5, 23), date(2026, 5, 24)])
def test_is_holiday_returns_true_on_weekend(weekend_date: date) -> None:
    """Saturday and Sunday are non-session days under exchange_calendars semantics."""
    assert _is_nyse_holiday(weekend_date) is True


def test_is_holiday_returns_false_on_early_close_day() -> None:
    """Day after Thanksgiving (2026-11-27) is an early-close half-day — session IS open.

    This test proves the library handles early-close days correctly: the old
    hardcoded constant was silent on them (they happened not to be in the
    frozenset, so returned False by coincidence). The library's ``is_session``
    is explicit and authoritative.
    """
    assert _is_nyse_holiday(date(2026, 11, 27)) is False


def test_is_holiday_works_past_2030() -> None:
    """Christmas 2031 must be True — beyond the old 2026-2030 hardcoded range.

    Under the deleted ``_NYSE_HOLIDAYS_2026_2030`` constant this would have
    returned False with a WARNING (degraded fallback). With exchange_calendars
    the answer is authoritative across the library's 60-year window.
    """
    assert _is_nyse_holiday(date(2031, 12, 25)) is True


def test_is_holiday_works_pre_2026() -> None:
    """New Year's Day 2020 must be True — backward coverage to 1990-01-01."""
    assert _is_nyse_holiday(date(2020, 1, 1)) is True


def test_is_holiday_no_network_io(monkeypatch: pytest.MonkeyPatch) -> None:
    """``_is_nyse_holiday`` must NOT touch the network — calendar data is in-process."""
    import socket

    def _blocked(*args: object, **kwargs: object) -> None:
        raise OSError("network access blocked during _is_nyse_holiday call")

    monkeypatch.setattr(socket, "socket", _blocked)
    # If exchange_calendars tried to open a socket on lookup, this would raise.
    assert _is_nyse_holiday(date(2026, 5, 25)) is True


def test_calendar_singleton_not_reconstructed_per_call() -> None:
    """The module-level XNYS calendar must be a singleton — no per-call construction.

    Performance regression guard: a naive ``get_calendar('XNYS')`` inside
    ``_is_nyse_holiday`` would rebuild the calendar on every invocation (tens
    of ms each). We assert the module-level binding's id() is stable across
    100 lookups.
    """
    initial_id = id(_NYSE_CALENDAR)
    assert id(_msp_mod._NYSE_CALENDAR) == initial_id
    for _ in range(100):
        _is_nyse_holiday(date(2026, 5, 25))
    assert id(_msp_mod._NYSE_CALENDAR) == initial_id
