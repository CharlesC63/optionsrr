"""SPX 0DTE pricing-approximation (PR-0DTE-Data-Foundation, instrument only).

Black-Scholes reprice of any SPX 0DTE leg / vertical / fly / condor at any
intraday timestamp, off a **frozen prior-EOD ORATS smile**, with the time-to-
expiry decaying intraday and cash settlement at the 4:00 PM ET close.

SPXW are **PM-settled** 0DTE options: they expire and cash-settle on the
underlying's 4:00 PM ET print, NOT the next-morning SET (that is the AM-settled
monthly SPX). Terminal value here is therefore the intrinsic against the 4:00 PM
spot.

==================================  LIMITATIONS  ==============================
This is a deliberate APPROXIMATION, not a market model. It exists so that
backtesting can begin on data that exists today (EOD ORATS), and so the live
forward-capture (``scripts/zero_dte/capture_spx.py``) has something to be
measured AGAINST. Known, intentional errors — do NOT "tune" them away here:

* **Frozen-smile assumption.** The IV smile is taken from the PRIOR EOD ORATS
  snapshot and held CONSTANT through the session. Real 0DTE IV moves violently
  intraday (open ramp, lunchtime crush, into-the-close vol). On vol-spike /
  vol-crush days this mis-prices, sometimes badly — quantifying that error vs the
  Task-1 captured real mids is the explicit deliverable of the *next* PR.
* **No intraday IV term/skew dynamics, no jumps, no early-exercise** (European
  cash-settled, so no early exercise is correct), **no dividend/borrow** beyond
  the rate, **no microstructure** (this returns a theoretical mid, not a
  fillable bid/ask).
* **Rate** is a single continuously-compounded short rate (from ORATS cores),
  flat across the day.

The pricer's accuracy is an empirical question answered by
``scripts/zero_dte/validate_pricer.py`` once captured chains accrue — it is NOT
asserted here.
=============================================================================
"""

from __future__ import annotations

import dataclasses
import datetime as dt
import math

import numpy as np

__all__ = [
    "ET_CLOSE_TIME",
    "Leg",
    "Smile",
    "bs_price",
    "intrinsic",
    "price_structure",
    "settle_structure",
    "year_fraction_to_close",
]

# SPXW PM settlement: 4:00 PM America/New_York.
ET_CLOSE_TIME = dt.time(16, 0)
_YEAR_SECONDS = 365.0 * 24.0 * 3600.0


# --- Black-Scholes core ------------------------------------------------------


def _norm_cdf(x: float) -> float:
    """Standard normal CDF via ``math.erf`` (no scipy dependency)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def intrinsic(spot: float, strike: float, is_call: bool) -> float:
    """Option intrinsic value = cash-settlement payoff at expiry."""
    return max(spot - strike, 0.0) if is_call else max(strike - spot, 0.0)


def bs_price(
    spot: float,
    strike: float,
    t_years: float,
    rate: float,
    sigma: float,
    is_call: bool,
) -> float:
    """Black-Scholes price of a European option (no dividend yield).

    Args:
        spot: Underlying price.
        strike: Strike.
        t_years: Time to expiry in years. ``<= 0`` returns the intrinsic
            (terminal-payoff convergence).
        rate: Continuously-compounded risk-free rate (decimal).
        sigma: Volatility (decimal, e.g. 0.15 for 15%). ``<= 0`` returns the
            discounted intrinsic of the forward (the zero-vol limit).
        is_call: True for a call, False for a put.

    Returns:
        Theoretical option price (same units as ``spot``).
    """
    if t_years <= 0.0:
        return intrinsic(spot, strike, is_call)
    if sigma <= 0.0:
        # Zero-vol limit: discounted intrinsic of the forward.
        fwd = spot * math.exp(rate * t_years)
        return math.exp(-rate * t_years) * intrinsic(fwd, strike, is_call)
    sqrt_t = math.sqrt(t_years)
    d1 = (math.log(spot / strike) + (rate + 0.5 * sigma * sigma) * t_years) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    disc = math.exp(-rate * t_years)
    if is_call:
        return spot * _norm_cdf(d1) - strike * disc * _norm_cdf(d2)
    return strike * disc * _norm_cdf(-d2) - spot * _norm_cdf(-d1)


# --- frozen smile ------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Smile:
    """A frozen IV smile from a prior-EOD ORATS snapshot: IV(strike).

    Held CONSTANT through the session (see module LIMITATIONS). IV is
    interpolated linearly in strike between the provided knots and held FLAT
    beyond the wings (no extrapolated blow-ups). Strikes must be sorted
    ascending; IVs are decimals (0.15 == 15%).
    """

    strikes: np.ndarray
    ivs: np.ndarray
    as_of: dt.date | None = None
    source: str = "ORATS hist/strikes (prior EOD)"

    def __post_init__(self) -> None:
        s = np.asarray(self.strikes, dtype=float)
        v = np.asarray(self.ivs, dtype=float)
        if s.ndim != 1 or s.shape != v.shape:
            raise ValueError("strikes and ivs must be 1-D arrays of equal length")
        if len(s) < 1:
            raise ValueError("smile needs at least one (strike, iv) knot")
        if np.any(np.diff(s) <= 0):
            raise ValueError("strikes must be strictly ascending")
        if np.any(v <= 0):
            raise ValueError("ivs must be positive decimals (0.15 == 15%)")
        object.__setattr__(self, "strikes", s)
        object.__setattr__(self, "ivs", v)

    def iv_at(self, strike: float) -> float:
        """Frozen IV at ``strike`` — linear in strike, flat past the wings."""
        return float(np.interp(strike, self.strikes, self.ivs))

    @classmethod
    def from_chain(
        cls,
        strikes: np.ndarray | list[float],
        ivs: np.ndarray | list[float],
        **kw: object,
    ) -> Smile:
        """Build from a (possibly unsorted, possibly NaN) ORATS chain slice."""
        s = np.asarray(strikes, dtype=float)
        v = np.asarray(ivs, dtype=float)
        ok = np.isfinite(s) & np.isfinite(v) & (v > 0)
        s, v = s[ok], v[ok]
        order = np.argsort(s)
        s, v = s[order], v[order]
        # collapse any duplicate strikes (keep the mean IV) to keep strictly-asc.
        uniq, idx = np.unique(s, return_inverse=True)
        if len(uniq) != len(s):
            vm = np.array([v[idx == i].mean() for i in range(len(uniq))])
            s, v = uniq, vm
        return cls(strikes=s, ivs=v, **kw)  # type: ignore[arg-type]


# --- structures --------------------------------------------------------------


@dataclasses.dataclass(frozen=True)
class Leg:
    """One option leg. ``qty`` is signed: +1 long, -1 short."""

    strike: float
    is_call: bool
    qty: float = 1.0


def year_fraction_to_close(
    now: dt.datetime,
    expiry_date: dt.date,
    close_time: dt.time = ET_CLOSE_TIME,
) -> float:
    """Year-fraction from ``now`` to the 4:00 PM ET cash settlement of ``expiry_date``.

    Both ``now`` and the close are interpreted in the SAME wall-clock convention
    (caller passes ET-naive datetimes). Returns ``0.0`` once the close has passed
    (terminal payoff). Uses a 365-day actual/actual year — close enough for an
    intraday 0DTE decay approximation.
    """
    close_dt = dt.datetime.combine(expiry_date, close_time)
    secs = (close_dt - now).total_seconds()
    return max(secs, 0.0) / _YEAR_SECONDS


def price_structure(
    legs: list[Leg],
    spot: float,
    now: dt.datetime,
    expiry_date: dt.date,
    smile: Smile,
    rate: float,
    close_time: dt.time = ET_CLOSE_TIME,
) -> float:
    """Theoretical mid of a multi-leg SPX 0DTE structure at intraday ``now``.

    Each leg is priced with the FROZEN smile IV at its own strike and the shared
    time-to-close. As ``now`` → the 4:00 PM close, every leg converges to its
    intrinsic, so the structure value converges to its cash settlement.
    """
    t = year_fraction_to_close(now, expiry_date, close_time)
    total = 0.0
    for leg in legs:
        iv = smile.iv_at(leg.strike)
        total += leg.qty * bs_price(spot, leg.strike, t, rate, iv, leg.is_call)
    return total


def settle_structure(legs: list[Leg], spot_close: float) -> float:
    """Cash settlement of the structure against the 4:00 PM ET ``spot_close``."""
    return sum(leg.qty * intrinsic(spot_close, leg.strike, leg.is_call) for leg in legs)
