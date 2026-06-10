"""Price Channels — plainly-named layupSAT channel toolkit (NOT a TOS port).

There is **no ThinkScript source** for this instrument: the layupSAT lesson
deck specifies the Layups system's toolkit as rolling **21-day and 252-day
price channels plus channel-%** (where price sits inside the channel), and no
script was uploaded with it. This module is therefore a **plainly-named
equivalent built from the deck's stated rules** (canonical spec from the
operator deck) — it is documented as such and never claimed as a clone.
Operator-authorized roster addition under LOCK-034 D9; decision record
``optionsr_logs/decisions/PRICE_CHANNELS_INDICATOR_2026-06-10.md`` (closes
import-audit Gap 4, 2026-06-09).

What it computes
----------------
For each window ``N`` in ``windows`` (default ``(21, 252)``, in **bars** —
trading days on the canonical DAILY branch), strictly causal trailing
statistics over bars ``t-N+1 .. t`` (the current bar included, the standard
rolling-extremes channel):

* ``upper_N`` — rolling ``N``-bar maximum of ``high``.
* ``lower_N`` — rolling ``N``-bar minimum of ``low``.
* ``mid_N``   — channel midpoint ``(upper_N + lower_N) / 2``.
* ``pct_N``   — **channel-%**: position of ``close`` inside the channel,
  ``100 * (close - lower_N) / (upper_N - lower_N)``, bounded ``0..100``
  (the current bar is inside its own window, so ``lower <= close <= upper``).
  A degenerate flat channel (``upper == lower``, every traded price equal)
  is published as ``50.0`` — price sits exactly at the (collapsed) midpoint;
  a NaN ``close`` stays NaN even over a flat window.

``values`` (the primary series) is the channel-% of the FIRST window in
``windows`` — ``pct_21`` on defaults, the Layups short-channel trigger surface.

Sub-parts: 8 metadata series on defaults (4 per window) + ``values`` = **9**.

Leak-freedom
------------
Trailing windows only (``pandas.Series.rolling`` with ``min_periods = N``);
warm-up bars (fewer than ``N`` bars of history) are NaN. Every sub-part is
truncation-invariant — proven in ``tests/indicators/test_price_channels.py``
by the same probe the ``tos``/``tsp`` layers use.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult

__all__ = ["PriceChannels", "PriceChannelsParams"]


@dataclass(frozen=True)
class PriceChannelsParams:
    """Canonical DAILY parameters — layupSAT channel windows, in bars.

    Attributes:
        windows: Rolling channel lengths. The layupSAT deck's system runs on
            the 21-day (≈ one trading month) and 252-day (≈ one trading year)
            channels; both are parameterized here. The FIRST window is the
            primary one (its channel-% becomes ``values``).
    """

    windows: tuple[int, ...] = (21, 252)


class PriceChannels(Indicator):
    """Rolling N-bar high/low channels, midpoint, and channel-% (layupSAT)."""

    name = "Price Channels"

    def __init__(self, params: PriceChannelsParams | None = None) -> None:
        self.params = params or PriceChannelsParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        windows = tuple(self.params.windows)
        if not windows:
            raise ValueError("PriceChannels requires at least one window.")
        if any((not isinstance(n, int)) or n < 1 for n in windows):
            raise ValueError(f"PriceChannels windows must be positive ints; got {windows!r}.")
        if len(set(windows)) != len(windows):
            raise ValueError(f"PriceChannels windows must be unique; got {windows!r}.")

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        metadata: dict[str, pd.Series] = {}
        for n in windows:
            upper = high.rolling(n, min_periods=n).max()
            lower = low.rolling(n, min_periods=n).min()
            mid = (upper + lower) / 2.0
            width = upper - lower
            pct = 100.0 * (close - lower) / width
            # flat channel (every traded price equal over the window): close
            # sits exactly at the collapsed midpoint -> 50, not 0/0 = NaN.
            # A NaN close stays NaN even over a flat window.
            pct = pct.mask((width == 0.0) & close.notna(), 50.0)
            metadata[f"upper_{n}"] = upper
            metadata[f"lower_{n}"] = lower
            metadata[f"mid_{n}"] = mid
            metadata[f"pct_{n}"] = pct

        return IndicatorResult(
            name=self.name,
            values=metadata[f"pct_{windows[0]}"],
            metadata=metadata,
            params={"windows": windows},
        )
