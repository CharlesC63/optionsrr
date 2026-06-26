"""Deterministic options-expiry (opex) calendar helpers (LOCK-046).

Pure functions — no I/O, no global state. Each helper is a deterministic
function of a single ``as_of`` trade date, so the EOD regime feature surface
(``agents/regime_features.py``) can stamp calendar context onto every snapshot
without any external dependency.

Conventions (v1):

* **Monthly opex** = the 3rd Friday of the calendar month.
* **Quarterly opex** = the 3rd Friday of March / June / September / December.
* "Next" opex for an ``as_of`` is the earliest qualifying 3rd Friday ``f`` with
  ``f >= as_of`` (so on opex Friday itself, ``days_to_next_opex == 0``).
* ``is_opex_week`` is true iff ``as_of`` shares an ISO week (Mon-Sun) with its
  ``next_opex`` — matching the ``RegimeCalendar.is_opex_week`` field contract.

NOTE: the M1.5 expiry-calendar service will subsume this module. The
``RegimeCalendar`` contract it produces is stable across that subsumption — only
the implementation swaps (LOCK-046 §6).
"""

from __future__ import annotations

from datetime import date, timedelta

from optionsr.contracts import RegimeCalendar

__all__ = [
    "build_calendar",
    "days_to_next_opex",
    "is_opex_week",
    "next_monthly_opex",
    "next_quarterly_opex",
]

#: Calendar months that carry a quarterly opex (3rd Friday).
_QUARTERLY_MONTHS: tuple[int, ...] = (3, 6, 9, 12)


def _third_friday(year: int, month: int) -> date:
    """Return the 3rd Friday of ``(year, month)``."""
    first = date(year, month, 1)
    # date.weekday(): Monday == 0 ... Sunday == 6; Friday == 4.
    days_to_first_friday = (4 - first.weekday()) % 7
    return first + timedelta(days=days_to_first_friday + 14)


def _next_month(year: int, month: int) -> tuple[int, int]:
    """Return ``(year, month)`` of the month after ``(year, month)``."""
    return (year + 1, 1) if month == 12 else (year, month + 1)


def next_monthly_opex(as_of: date) -> date:
    """Earliest monthly opex (3rd Friday) ``f`` with ``f >= as_of``."""
    this_month = _third_friday(as_of.year, as_of.month)
    if this_month >= as_of:
        return this_month
    year, month = _next_month(as_of.year, as_of.month)
    return _third_friday(year, month)


def next_quarterly_opex(as_of: date) -> date:
    """Earliest quarterly opex (3rd Friday of Mar/Jun/Sep/Dec) ``f`` with ``f >= as_of``."""
    candidates = sorted(
        _third_friday(year, month)
        for year in (as_of.year, as_of.year + 1)
        for month in _QUARTERLY_MONTHS
    )
    for friday in candidates:
        if friday >= as_of:
            return friday
    # The two-year candidate window always contains a future quarterly opex.
    raise AssertionError("no quarterly opex found within the 2-year window")  # pragma: no cover


def days_to_next_opex(as_of: date) -> int:
    """Calendar days from ``as_of`` to ``next_monthly_opex(as_of)`` (0 on opex Friday)."""
    return (next_monthly_opex(as_of) - as_of).days


def is_opex_week(as_of: date) -> bool:
    """True iff ``as_of`` shares an ISO week (Mon-Sun) with its ``next_monthly_opex``."""
    opex = next_monthly_opex(as_of)
    a = as_of.isocalendar()
    o = opex.isocalendar()
    return (a.year, a.week) == (o.year, o.week)


def build_calendar(as_of: date) -> RegimeCalendar:
    """Assemble the deterministic ``RegimeCalendar`` for ``as_of``."""
    return RegimeCalendar(
        as_of=as_of,
        next_opex=next_monthly_opex(as_of),
        next_quarterly_opex=next_quarterly_opex(as_of),
        days_to_next_opex=days_to_next_opex(as_of),
        is_opex_week=is_opex_week(as_of),
    )
