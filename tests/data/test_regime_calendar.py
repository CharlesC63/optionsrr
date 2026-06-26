"""Tests for ``optionsr.data.regime_calendar`` (LOCK-046).

The expected opex dates below were hand-checked against a calendar across the
2023-2027 window (monthly opex = 3rd Friday; quarterly opex = 3rd Friday of
Mar/Jun/Sep/Dec). Cases deliberately cover: opex Friday itself, the day after
opex, the Monday of opex week, an ISO-week boundary (Sunday), and month/year
rollovers for both the monthly and quarterly series.
"""

from __future__ import annotations

from datetime import date

import pytest

from optionsr.contracts import RegimeCalendar
from optionsr.data.regime_calendar import (
    build_calendar,
    days_to_next_opex,
    is_opex_week,
    next_monthly_opex,
    next_quarterly_opex,
)

# (as_of, next_monthly, next_quarterly, days_to_next_opex, is_opex_week)
_TABLE: list[tuple[date, date, date, int, bool]] = [
    # ISO-week boundary: Sun 2023-01-15 is in the week *before* Fri 2023-01-20.
    (date(2023, 1, 15), date(2023, 1, 20), date(2023, 3, 17), 5, False),
    # Opex Friday that is also a quarterly opex (June).
    (date(2023, 6, 16), date(2023, 6, 16), date(2023, 6, 16), 0, True),
    # March quarterly opex Friday.
    (date(2024, 3, 15), date(2024, 3, 15), date(2024, 3, 15), 0, True),
    # Day after March opex (Saturday) — rolls monthly to April, quarterly to June.
    (date(2024, 3, 16), date(2024, 4, 19), date(2024, 6, 21), 34, False),
    # Thursday before August opex Friday.
    (date(2024, 8, 15), date(2024, 8, 16), date(2024, 9, 20), 1, True),
    # December opex Friday (also quarterly).
    (date(2024, 12, 20), date(2024, 12, 20), date(2024, 12, 20), 0, True),
    # Day after December opex — rolls monthly + quarterly into the next year.
    (date(2024, 12, 21), date(2025, 1, 17), date(2025, 3, 21), 27, False),
    # Monday of April 2025 opex week.
    (date(2025, 4, 14), date(2025, 4, 18), date(2025, 6, 20), 4, True),
    # Friday after June 2026 opex (Jun 19) — rolls to July; quarterly to September.
    (date(2026, 6, 26), date(2026, 7, 17), date(2026, 9, 18), 21, False),
    # Year-end rollover into 2027.
    (date(2026, 12, 31), date(2027, 1, 15), date(2027, 3, 19), 15, False),
]


@pytest.mark.parametrize(
    ("as_of", "exp_monthly", "exp_quarterly", "exp_days", "exp_opex_week"),
    _TABLE,
    ids=[t[0].isoformat() for t in _TABLE],
)
def test_opex_table(
    as_of: date,
    exp_monthly: date,
    exp_quarterly: date,
    exp_days: int,
    exp_opex_week: bool,
) -> None:
    assert next_monthly_opex(as_of) == exp_monthly
    assert next_quarterly_opex(as_of) == exp_quarterly
    assert days_to_next_opex(as_of) == exp_days
    assert is_opex_week(as_of) is exp_opex_week


def test_monthly_opex_is_always_a_friday() -> None:
    for year in range(2023, 2028):
        for month in range(1, 13):
            opex = next_monthly_opex(date(year, month, 1))
            assert opex.weekday() == 4  # Friday
            assert 15 <= opex.day <= 21  # 3rd Friday lands in this range


def test_quarterly_opex_is_quarterly_month_friday() -> None:
    for year in range(2023, 2028):
        opex = next_quarterly_opex(date(year, 1, 1))
        assert opex.month in (3, 6, 9, 12)
        assert opex.weekday() == 4


def test_next_opex_is_on_or_after_as_of() -> None:
    for year in (2024, 2025, 2026):
        for month in range(1, 13):
            for day in (1, 10, 17, 28):
                as_of = date(year, month, day)
                assert next_monthly_opex(as_of) >= as_of
                assert next_quarterly_opex(as_of) >= as_of


def test_build_calendar_matches_helpers() -> None:
    as_of = date(2025, 4, 14)
    cal = build_calendar(as_of)
    assert isinstance(cal, RegimeCalendar)
    assert cal.as_of == as_of
    assert cal.next_opex == next_monthly_opex(as_of)
    assert cal.next_quarterly_opex == next_quarterly_opex(as_of)
    assert cal.days_to_next_opex == days_to_next_opex(as_of)
    assert cal.is_opex_week == is_opex_week(as_of)
