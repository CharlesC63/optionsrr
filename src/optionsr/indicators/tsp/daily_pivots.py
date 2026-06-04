"""Daily Pivots — clean-room canonical floor-trader pivots (TrendSpider "Daily Pivot Breakout").

Ground truth: ``docs/indicators/originals/ORIGINALS_trendspider.md`` section 10
(the inventory row at line ~26 and the store link at line ~132). That entry is a
**store link only — no params, no on-screen formula, no golden values were
captured** ("link only, no params"; classed *B-flagged: canonical daily pivots;
params unconfirmed"). There is therefore NO verbatim spec to mirror here, unlike
KDE / Gann / Harmonic. We implement the **canonical floor-trader (classic
5-point) daily pivot set** — the near-universal default behind any tool literally
named "Daily Pivot" — and FLAG the choice as unconfirmed in
:attr:`DailyPivotsParams.method` and in ``params['unconfirmed']``.

FLAGGED (UNCONFIRMED) DESIGN CHOICES
------------------------------------
* ``method='floor'`` — classic floor-trader pivots. The vendor tool might use a
  Woodie / Camarilla / Fibonacci / DeMark variant; the operator upload does not
  say. Only ``'floor'`` is implemented; any other value raises (no silent
  fallback, no fabricated variant). This is recorded verbatim in
  ``params['unconfirmed']``.
* No breakout-trigger logic is rebuilt. The store entry is a "Breakout Strategy
  Indicator"; its entry/exit rules are proprietary and were not captured. We
  emit only the canonical, deterministic **levels** (P, R1-R3, S1-S3). The
  breakout overlay, if ever needed, is a separate flagged component — never
  guessed here.

THE FORMULA (classic floor-trader, from a prior COMPLETED session's H/L/C)
--------------------------------------------------------------------------
::

    P  = (H + L + C) / 3
    R1 = 2P - L          S1 = 2P - H
    R2 = P + (H - L)     S2 = P - (H - L)
    R3 = H + 2(P - L)    S3 = L - 2(H - P)

implemented once in :func:`optionsr.indicators.tsp._common.floor_pivots` and
reused verbatim here.

CAUSALITY (truncation-invariant by construction)
------------------------------------------------
The H/L/C inputs come from :func:`optionsr.indicators.tsp._common.prior_session_hlc`,
which returns the aggregate (max high, min low, last close) of the most recent
**completed** session ``D-1`` for every bar in session ``D``:

* On a **daily** frame each bar is its own session, so the prior session is
  simply the prior bar — the levels at bar ``t`` use only ``bar t-1`` (constant
  for that single bar, "updates each new bar from the prior bar").
* On an **intraday** frame (multiple bars per calendar day) every bar of day
  ``D`` sees the *same* prior-day aggregate H/L/C, so the levels are **constant
  within the day** and step only at the first bar of a new session.

A completed prior session is fully in the past, so no level at bar ``t`` depends
on any bar ``> t``: appending future bars never changes ``value[t]``. Levels
never repaint — they are flat across a session and re-stamp at each new session
open from the just-completed session. The first session has no prior session and
is therefore all-NaN (no fabricated seed).

Sub-parts exposed in ``metadata`` (all numeric, daily/intraday-indexed Series):

* ``pivot_p`` — the central pivot P (also the primary ``values``).
* ``r1`` / ``r2`` / ``r3`` — resistance levels.
* ``s1`` / ``s2`` / ``s3`` — support levels.
* ``prior_high`` / ``prior_low`` / ``prior_close`` — the prior completed
  session's aggregate H/L/C the levels were built from (diagnostic).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tsp._common import floor_pivots, prior_session_hlc


@dataclass(frozen=True)
class DailyPivotsParams:
    """Parameters for :class:`DailyPivots`.

    Attributes:
        method: Pivot variant. Only ``'floor'`` (classic floor-trader 5-point)
            is implemented. **FLAGGED UNCONFIRMED**: the TrendSpider "Daily Pivot
            Breakout" store entry shipped no param string, so the variant the
            vendor uses is unknown; ``'floor'`` is the canonical default. Any
            other value raises rather than silently substituting a guess.
    """

    method: str = "floor"


class DailyPivots(Indicator):
    """Canonical floor-trader daily pivots (clean-room of TS "Daily Pivot Breakout").

    For every bar, levels are computed from the prior **completed** session's
    aggregate high/low/close via :func:`floor_pivots`. Constant within a session,
    re-stamped at each new session open — never repaints, no look-ahead. On a
    daily frame "session" == "bar", so the prior session is the prior bar.

    No-arg constructible with ground-truth-flagged defaults (``method='floor'``)
    and runs on a generic daily ``DatetimeIndex`` OHLCV frame, as the package
    truncation suite requires.
    """

    name = "Daily Pivots"

    def __init__(self, params: DailyPivotsParams | None = None) -> None:
        self.params = params or DailyPivotsParams()
        if self.params.method != "floor":
            raise ValueError(
                f"DailyPivots only implements method='floor' (canonical, unconfirmed); "
                f"got method={self.params.method!r}. No other variant is rebuilt — "
                "the vendor param string was not captured (section 10, link only)."
            )

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        if not isinstance(df.index, pd.DatetimeIndex):
            raise TypeError("DailyPivots requires a DatetimeIndex (session boundaries).")

        idx = df.index
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        # Prior COMPLETED session H/L/C (prior bar on a daily frame; prior
        # calendar day's aggregate on an intraday frame). Causal: never reads
        # bars > t.
        ph, pl, pc = prior_session_hlc(high, low, close)

        # Elementwise canonical floor-trader pivots. NaN where there is no prior
        # session (first session) — no fabricated seed.
        piv = floor_pivots(ph, pl, pc)

        def _s(name: str, arr: np.ndarray | float) -> pd.Series:
            return pd.Series(np.asarray(arr, dtype=float), index=idx, name=name)

        pivot_p = _s("pivot_p", piv["P"])
        r1 = _s("r1", piv["R1"])
        r2 = _s("r2", piv["R2"])
        r3 = _s("r3", piv["R3"])
        s1 = _s("s1", piv["S1"])
        s2 = _s("s2", piv["S2"])
        s3 = _s("s3", piv["S3"])

        metadata = {
            "pivot_p": pivot_p,
            "r1": r1,
            "r2": r2,
            "r3": r3,
            "s1": s1,
            "s2": s2,
            "s3": s3,
            "prior_high": _s("prior_high", ph),
            "prior_low": _s("prior_low", pl),
            "prior_close": _s("prior_close", pc),
        }

        return IndicatorResult(
            name=self.name,
            values=pivot_p,
            metadata=metadata,
            params={
                "method": self.params.method,
                "unconfirmed": (
                    "section 10 'Daily Pivot Breakout' is a store link only — no "
                    "params/goldens captured; method='floor' (classic floor-trader "
                    "5-point) is the canonical default and is FLAGGED unconfirmed. "
                    "Breakout entry/exit logic not rebuilt (proprietary)."
                ),
                "causal_deviation": (
                    "levels from prior COMPLETED session H/L/C (prior_session_hlc); "
                    "constant within a session, re-stamped at each new session open; "
                    "no look-ahead, never repaints"
                ),
            },
        )
