"""Quant Pivots — clean-room port of the thinkorswim "Quant Pivots" study.

Implemented strictly from the ThinkScript original
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` lines 188-338). DAILY
aggregation branch is canonical: the chart is drawn on DAILY bars while the
pivots are projected from WEEKLY (``analysisPeriod = WEEK``) aggregation.

``analysis_period`` is chartered as ``WEEK | MONTH | QUARTER``
(PR-IND-GAPS-040 item 1, LOCK-034 D9): the Weekly Wires system trades monthly
and quarterly L1/L2 levels too ("monthly levels -> weekly chart + weekly
21 EMA; quarterly -> monthly chart"). ``WEEK`` remains the canonical default —
its output is regression-pinned byte-identical at generation (with a 1e-12 CI
tolerance for cross-platform float kernels) in
``tests/indicators/tos/test_quant_pivots.py``. MONTH and QUARTER apply the
SAME completed-prior-periods leak-free statistics below to calendar-month /
calendar-quarter grouping (no formula change; the grouping key is the only
thing that varies). ``YEAR`` exists in the grouping helper for engineering
completeness but is not a chartered period.

What the study does
-------------------
For each analysis period (a *week*, here) it projects horizontal pivot levels
off the **current period's OPEN**, scaled by rolling statistics of how far prior
completed periods ran *up from their open to their high* and *down from their
open to their low*::

    up      = 100 * (periodHigh[1] - periodOpen[1]) / periodClose[1]
    down    = 100 * |periodOpen[1] - periodLow[1]|  / periodClose[1]
    aveUp   = Average(up,   calculationPeriod)        # SMA over 30 weeks
    upSD    = StDev(up,     calculationPeriod) * k     # k = H2L2_StandardDeviations
    aveDown = Average(down, calculationPeriod)
    downSD  = StDev(down,   calculationPeriod) * k

    H1 = O + (aveUp           / 100) * O
    H2 = O + ((aveUp + upSD)   / 100) * O
    L1 = O - (aveDown          / 100) * O
    L2 = O - ((aveDown + downSD)/ 100) * O

where ``O = periodOpen`` is the OPEN of the *current* (in-progress) week.

Leak-freedom
------------
``up`` / ``down`` are built from the ``[1]`` (one-period-prior) weekly bar, so
the most recent term entering the 30-period ``Average`` / ``StDev`` references
the most-recently **completed** week — never the in-progress one. The current
``periodOpen`` is known on the first daily bar of the week. Therefore every
level published on day ``t`` depends only on bars ``0..t``: causal.

Resampling is done with a causal weekly grouping (ISO ``year-week``), and the
weekly statistics are mapped back onto every daily bar of the week they apply
to. The 30-week ``StDev`` reproduces ThinkScript ``StDev`` = **population**
standard deviation (``ddof = 0``).

Sub-parts (all exposed in ``metadata`` as daily-indexed numeric Series)
----------------------------------------------------------------------
period_open : current week's open, broadcast to each daily bar.
ave_up      : SMA(up, 30) — mean % up-run of the prior 30 completed weeks.
up_sd       : StDev(up, 30) * k — scaled population SD of the up-run %.
ave_down    : SMA(down, 30).
down_sd     : StDev(down, 30) * k.
h1, h2      : upper pivots (resistance).
l1, l2      : lower pivots (support).
above_h2    : 1.0 where the daily close > H2 (TOS ``ScanH2``), else 0.0.
below_l2    : 1.0 where the daily close < L2 (TOS ``ScanL2``), else 0.0.

Additional sub-parts the original computes (also exposed):
above_h1, below_l1 : 1.0 where daily close >, < H1 / L1 (TOS ``ScanH1``/``ScanL1``).
period_count       : running count of completed-or-current weeks (TOS ``periodCount``).
insufficient_data  : 1.0 while ``period_count < calculationPeriod`` (warm-up flag).

``values`` (the primary series) is a per-daily-bar position relative to the
band: ``+2`` close>H2, ``+1`` close>H1, ``-1`` close<L1, ``-2`` close<L2,
``0`` inside — a compact summary of the four TOS scan plots.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult

__all__ = ["QuantPivots", "QuantPivotsParams"]


@dataclass(frozen=True)
class QuantPivotsParams:
    """Canonical DAILY-bar / WEEKLY-pivot parameters.

    Attributes:
        analysis_period: Aggregation period for the pivots — ``"WEEK"`` |
            ``"MONTH"`` | ``"QUARTER"`` (chartered set, PR-IND-GAPS-040).
            ``"WEEK"`` is the canonical DAILY branch (daily bars, weekly
            pivots; regression-pinned default). MONTH / QUARTER serve the
            Weekly Wires monthly/quarterly L1/L2 levels with the same
            leak-free completed-prior-periods statistics.
        averaging_period: Rolling window (in *periods*) for the up/down stats.
            TOS ``averagingPeriod`` = 30 for sub-quarter periods.
        h2l2_standard_deviations: Multiplier ``k`` on the StDev term for the
            H2 / L2 outer bands. TOS ``H2L2_StandardDeviations`` = 1.0.
    """

    analysis_period: str = "WEEK"
    averaging_period: int = 30
    h2l2_standard_deviations: float = 1.0


def _period_key(index: pd.DatetimeIndex, analysis_period: str) -> pd.Index:
    """Causal grouping key mapping each daily bar to its analysis period.

    WEEK uses ISO (year, week) so that the week boundary is fixed and known in
    advance — no look-ahead. MONTH and QUARTER use calendar-month /
    calendar-quarter keys (boundaries equally fixed and known in advance —
    chartered periods, PR-IND-GAPS-040); YEAR is retained for engineering
    completeness only. The key is *monotonic-compatible*: equal-and-adjacent
    for bars in the same period, and strictly later for a later period, so a
    plain ``factorize`` of the contiguous runs yields the correct period
    ordinal.
    """
    ap = analysis_period.upper()
    if ap == "WEEK":
        iso = index.isocalendar()
        # iso.year/week are aligned to `index`; combine into a single sortable key.
        return pd.Index(iso["year"].to_numpy() * 100 + iso["week"].to_numpy())
    if ap == "MONTH":
        return pd.Index(index.year.to_numpy() * 100 + index.month.to_numpy())
    if ap == "QUARTER":
        return pd.Index(index.year.to_numpy() * 10 + index.quarter.to_numpy())
    if ap == "YEAR":
        return pd.Index(index.year.to_numpy())
    raise ValueError(f"Unsupported analysis_period: {analysis_period!r}")


class QuantPivots(Indicator):
    """thinkorswim "Quant Pivots" — weekly pivot projection on daily bars."""

    name = "Quant Pivots"

    def __init__(self, params: QuantPivotsParams | None = None) -> None:
        self.params = params or QuantPivotsParams()

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        p = self.params
        n = int(p.averaging_period)
        k = float(p.h2l2_standard_deviations)

        if not isinstance(df.index, pd.DatetimeIndex):
            raise ValueError(
                "QuantPivots requires a DatetimeIndex (daily bars) to resample "
                f"into {p.analysis_period} periods; got {type(df.index).__name__}."
            )

        idx = df.index
        # --- causal daily->weekly aggregation ---------------------------------
        # Contiguous runs of equal period-keys define each period. factorize on
        # the *run boundaries* yields the period ordinal (0,1,2,...) in time
        # order — robust even if the raw key is non-contiguous (e.g. ISO week 1
        # spanning a year boundary is handled by the year*100 packing above).
        key = _period_key(idx, p.analysis_period).to_numpy()
        # New period whenever the key changes vs the previous daily bar.
        new_period = np.empty(len(key), dtype=bool)
        new_period[0] = True
        new_period[1:] = key[1:] != key[:-1]
        period_id = np.cumsum(new_period) - 1  # 0-based ordinal per daily bar
        n_periods = int(period_id[-1]) + 1 if len(period_id) else 0

        close = df["close"].to_numpy(dtype=float)
        open_ = df["open"].to_numpy(dtype=float)
        high = df["high"].to_numpy(dtype=float)
        low = df["low"].to_numpy(dtype=float)

        # Per-period OHLC of the completed period: open = first bar's open,
        # close = last bar's close, high = max high, low = min low.
        per_open = np.full(n_periods, np.nan)
        per_close = np.full(n_periods, np.nan)
        per_high = np.full(n_periods, np.nan)
        per_low = np.full(n_periods, np.nan)
        for j in range(len(period_id)):
            pid = period_id[j]
            if new_period[j]:
                per_open[pid] = open_[j]
                per_high[pid] = high[j]
                per_low[pid] = low[j]
            else:
                per_high[pid] = max(per_high[pid], high[j])
                per_low[pid] = min(per_low[pid], low[j])
            per_close[pid] = close[j]

        # --- per-period up/down %, mirroring the ThinkScript [1] offsets ------
        # up[w]   = 100 * (periodHigh[w-1] - periodOpen[w-1]) / periodClose[w-1]
        # down[w] = 100 * |periodOpen[w-1] - periodLow[w-1]| / periodClose[w-1]
        # i.e. the run statistic attributed to week w is computed from week w-1
        # (the most-recently completed week), which is what makes the levels
        # for the in-progress week leak-free.
        per_up = np.full(n_periods, np.nan)
        per_down = np.full(n_periods, np.nan)
        if n_periods >= 2:
            ph_prev = per_high[:-1]
            po_prev = per_open[:-1]
            pl_prev = per_low[:-1]
            pc_prev = per_close[:-1]
            with np.errstate(divide="ignore", invalid="ignore"):
                per_up[1:] = 100.0 * (ph_prev - po_prev) / pc_prev
                per_down[1:] = 100.0 * np.abs(po_prev - pl_prev) / pc_prev

        # --- rolling SMA / population StDev over the prior `n` periods --------
        # TOS Average == SMA (NaN until `n` terms); StDev == population SD.
        up_ser = pd.Series(per_up)
        down_ser = pd.Series(per_down)
        ave_up_w = up_ser.rolling(n, min_periods=n).mean()
        ave_down_w = down_ser.rolling(n, min_periods=n).mean()
        up_sd_w = up_ser.rolling(n, min_periods=n).std(ddof=0) * k
        down_sd_w = down_ser.rolling(n, min_periods=n).std(ddof=0) * k

        ave_up_w = ave_up_w.to_numpy()
        ave_down_w = ave_down_w.to_numpy()
        up_sd_w = up_sd_w.to_numpy()
        down_sd_w = down_sd_w.to_numpy()

        # --- pivot levels off the CURRENT period's open -----------------------
        o = per_open
        h1_w = o + (ave_up_w / 100.0) * o
        h2_w = o + ((ave_up_w + up_sd_w) / 100.0) * o
        l1_w = o - (ave_down_w / 100.0) * o
        l2_w = o - ((ave_down_w + down_sd_w) / 100.0) * o

        # running count of analysis periods (TOS periodCount): 1-based ordinal.
        per_count = np.arange(1, n_periods + 1, dtype=float)

        # --- broadcast weekly series back onto every daily bar ----------------
        def _bcast(weekly: np.ndarray) -> pd.Series:
            return pd.Series(weekly[period_id], index=idx)

        period_open = _bcast(o)
        ave_up = _bcast(ave_up_w)
        up_sd = _bcast(up_sd_w)
        ave_down = _bcast(ave_down_w)
        down_sd = _bcast(down_sd_w)
        h1 = _bcast(h1_w)
        h2 = _bcast(h2_w)
        l1 = _bcast(l1_w)
        l2 = _bcast(l2_w)
        period_count = _bcast(per_count)
        insufficient = (period_count < float(n)).astype(float)

        close_s = df["close"].astype(float)
        above_h1 = (close_s > h1).astype(float)
        above_h2 = (close_s > h2).astype(float)
        below_l1 = (close_s < l1).astype(float)
        below_l2 = (close_s < l2).astype(float)

        # Where a level is NaN (warm-up), the comparison is False -> 0.0; force
        # the band-position series to NaN during warm-up so it reads as "unknown".
        position = pd.Series(0.0, index=idx)
        position = position.where(~(close_s > h1), 1.0)
        position = position.where(~(close_s > h2), 2.0)
        position = position.where(~(close_s < l1), -1.0)
        position = position.where(~(close_s < l2), -2.0)
        position = position.mask(h1.isna(), np.nan)

        metadata = {
            "period_open": period_open,
            "ave_up": ave_up,
            "up_sd": up_sd,
            "ave_down": ave_down,
            "down_sd": down_sd,
            "h1": h1,
            "h2": h2,
            "l1": l1,
            "l2": l2,
            "above_h1": above_h1,
            "above_h2": above_h2,
            "below_l1": below_l1,
            "below_l2": below_l2,
            "period_count": period_count,
            "insufficient_data": insufficient,
        }

        return IndicatorResult(
            name=self.name,
            values=position,
            metadata=metadata,
            params={
                "analysis_period": p.analysis_period,
                "averaging_period": n,
                "h2l2_standard_deviations": k,
            },
        )
