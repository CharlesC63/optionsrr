"""Option symbology for SPX/SPXW/SPY/XSP (LOCK-028).

Two symbol encodings are produced for every option:

- **OCC** (the 21-char OSI symbol) -- used in orders. Layout::

      RRRRRR YYMMDD C/P SSSSSSSS
      |----| |----| |-| |------|
      root   expiry  rt  strike

  root is left-justified and space-padded to 6 chars; strike is
  ``int(round(strike * 1000))`` zero-padded to 8 digits.

- **DXLink** streamer symbol -- used to subscribe to quotes. Layout::

      . ROOT YYMMDD C/P STRIKE

  leading ``.``; strike is a minimal decimal (integers bare, fractional
  strips trailing zeros); root is not padded.

Root selection for SPX: the AM-settled 3rd-Friday monthly lists under ``SPX``;
all weeklies / end-of-month / daily-0DTE contracts (PM-settled) list under
``SPXW``. A given 3rd-Friday date can list under *both* roots (AM monthly under
SPX, PM weekly under SPXW), so date alone cannot fully disambiguate; pass an
explicit root when you need the PM contract on a 3rd Friday. SPY and XSP use
their own single roots.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

__all__ = [
    "OptionParts",
    "dxlink_strike",
    "dxlink_symbol",
    "is_occ21",
    "is_third_friday",
    "occ21_to_alpaca",
    "occ_strike",
    "occ_symbol",
    "parse_occ",
    "resolve_symbols",
    "spx_root",
]

_RIGHTS = ("C", "P")


@dataclass(frozen=True)
class OptionParts:
    """Decoded option identity."""

    root: str
    expiration: date
    right: str  # "C" or "P"
    strike: Decimal


def _norm_right(right: str) -> str:
    r = right.upper()
    if r in ("C", "CALL"):
        return "C"
    if r in ("P", "PUT"):
        return "P"
    raise ValueError(f"right must be C/P (or call/put), got {right!r}")


def _as_decimal(strike: Decimal | int | float | str) -> Decimal:
    # Route through str() so float inputs do not carry binary artifacts.
    return Decimal(str(strike))


def occ_strike(strike: Decimal | int | float | str) -> str:
    """Encode a strike as the 8-digit OCC strike field (price * 1000).

    Fails loud (rather than silently rounding/overflowing) if the strike is not
    exactly representable in 1/1000 increments or does not fit 8 digits.
    """
    scaled = _as_decimal(strike) * 1000
    if scaled != scaled.to_integral_value():
        raise ValueError(f"strike {strike!r} is not representable in OCC 1/1000 increments")
    mills = int(scaled)
    if not 0 <= mills <= 99999999:
        raise ValueError(f"strike {strike!r} out of OCC 8-digit range")
    return f"{mills:08d}"


def dxlink_strike(strike: Decimal | int | float | str) -> str:
    """Encode a strike for a DXLink symbol: minimal decimal, no padding.

    Integer strikes render bare (``5000``); fractional strikes strip trailing
    zeros (``5.50`` -> ``5.5``).
    """
    d = _as_decimal(strike)
    s = f"{d:f}"  # fixed-point: never scientific notation
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def occ_symbol(
    root: str,
    expiration: date,
    right: str,
    strike: Decimal | int | float | str,
) -> str:
    """Build the 21-char OCC option symbol."""
    r = _norm_right(right)
    if not root or len(root) > 6:
        raise ValueError(f"root must be 1-6 chars, got {root!r}")
    sym = f"{root:<6}{expiration:%y%m%d}{r}{occ_strike(strike)}"
    if len(sym) != 21:
        raise ValueError(f"constructed OCC symbol is not 21 chars: {sym!r} ({len(sym)})")
    return sym


def parse_occ(occ: str) -> OptionParts:
    """Decode a 21-char OCC option symbol back into its parts."""
    if len(occ) != 21:
        raise ValueError(f"OCC symbol must be 21 chars, got {len(occ)}: {occ!r}")
    root = occ[0:6].rstrip()
    yymmdd = occ[6:12]
    right = occ[12]
    strike_field = occ[13:21]
    if right not in _RIGHTS:
        raise ValueError(f"OCC right field must be C/P, got {right!r}")
    if not (yymmdd.isdigit() and strike_field.isdigit()):
        raise ValueError(f"OCC symbol has non-numeric date/strike: {occ!r}")
    expiration = date(2000 + int(yymmdd[0:2]), int(yymmdd[2:4]), int(yymmdd[4:6]))
    strike = Decimal(int(strike_field)) / 1000
    return OptionParts(root=root, expiration=expiration, right=right, strike=strike)


def dxlink_symbol(
    root: str,
    expiration: date,
    right: str,
    strike: Decimal | int | float | str,
) -> str:
    """Build the DXLink streamer symbol (leading '.')."""
    r = _norm_right(right)
    return f".{root}{expiration:%y%m%d}{r}{dxlink_strike(strike)}"


def is_occ21(symbol: str) -> bool:
    """True iff ``symbol`` is a well-formed 21-char OCC option symbol.

    A non-raising predicate (unlike :func:`parse_occ`): equity tickers (e.g.
    ``"AAPL"``) and malformed strings return ``False`` rather than raising, so
    callers can branch equity-vs-option without exception handling.
    """
    if len(symbol) != 21:
        return False
    yymmdd, right, strike_field = symbol[6:12], symbol[12], symbol[13:21]
    return right in _RIGHTS and yymmdd.isdigit() and strike_field.isdigit()


def occ21_to_alpaca(occ: str) -> str:
    """Convert a 21-char OCC/OSI symbol to Alpaca's compact contract symbol.

    Alpaca's options API keys contracts by the OSI symbol with the underlying
    root **left-unpadded** (it diverges from the 6-char space-padded OCC-21
    field used in orders): ``"AAPL  250117C00150000"`` -> ``"AAPL250117C00150000"``.
    The date / right / strike fields are byte-identical; only the root padding is
    stripped. Round-trips with :func:`parse_occ` (which ``rstrip``\\ s the root).
    """
    if not is_occ21(occ):
        raise ValueError(f"not a 21-char OCC symbol: {occ!r}")
    return occ[0:6].rstrip() + occ[6:]


def is_third_friday(d: date) -> bool:
    """True iff ``d`` is the third Friday of its month."""
    return d.weekday() == 4 and 15 <= d.day <= 21


def spx_root(expiration: date) -> str:
    """Heuristic SPX root by expiration: 'SPX' on a 3rd Friday, else 'SPXW'.

    Note: a 3rd-Friday date can carry a PM-settled SPXW contract too; pass an
    explicit ``root`` to ``resolve_symbols`` when you need the PM/weekly leg on
    a 3rd Friday (e.g. a 0DTE that happens to fall on monthly expiration).
    """
    return "SPX" if is_third_friday(expiration) else "SPXW"


def resolve_symbols(
    underlying: str,
    expiration: date,
    right: str,
    strike: Decimal | int | float | str,
    *,
    root: str | None = None,
) -> tuple[str, str]:
    """Resolve ``(underlying, expiry, right, strike)`` to ``(occ, dxlink)``.

    ``root`` overrides automatic root selection. For ``underlying == "SPX"``
    without an override, the root is chosen by :func:`spx_root`. All other
    underlyings (SPY, XSP, ...) use the underlying as the root.
    """
    if root is None:
        root = spx_root(expiration) if underlying.upper() == "SPX" else underlying.upper()
    return (
        occ_symbol(root, expiration, right, strike),
        dxlink_symbol(root, expiration, right, strike),
    )
