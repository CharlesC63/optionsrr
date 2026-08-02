"""TrueMomentum primary side model: the composed ``system_score`` (encoding, 2026-08-01).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The composition is the
deck's OWN automated trigger per the operative ThinkScript
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` section 11):

    system_score = total_score  on NEW-Buy-bubble days (newMaxBullPB or
                                newBullPB, :1355-1356 — the FIRST bar of a
                                pullback condition; continuation days pay 0)
                 = 0            otherwise

There are NO component weights — the bubble prints on the condition edge or
not at all, so a weighted sum would be an invented formula; the score's
magnitude on trigger days is the deck's own printed composite (the
``TrueMomentumScore`` twin's ``totalScore``). This is a deliberate,
documented deviation from the three earlier systems' weighted-sum shape —
their weights came from a pre-registered handoff formula; TrueMomentum's
study publishes the trigger itself. Reachability by construction: the first
bar a textbook Max Bull setup (``total_score >= 95``, :1351) pulls back into
the 0.33-ATR low-to-EMA10 zone scores its own ``total_score`` — at or above
the top grid cell (95); a Bull-band bubble edge (``75 <= total_score < 100``
in the 0.45-ATR low-to-EMA20 zone, :1352) always crosses the 75 cell.
Realized ``system_score`` values are {0} union [75, 110] (the twin's part
maxima sum to 110; multiples of 5 by construction).

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with a FIXED 730-calendar-day lookback extension before ``start``, sized for
the slowest inputs: the SMA200 leg of the MA grid (exact after 200 trading
days), the weekly-cadence TM signal EMA(21) (~104 completed ISO weeks in the
extension leaves a < 1e-4 seed residual), and the HiLo stochastics (the
K99/D3 primary read against the OB/OS ladder, and the K20/D50 reference
cycle). Rows before ``start`` are then trimmed. The extension reaches
only PAST data — causality is untouched — and is constant, so a campaign's
scores do not depend on how the runner chunks its requests beyond the
(documented, sub-tolerance) recursive-EMA seed sensitivity shared by every
consumer of recursive EMAs.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H3.true_momentum.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "compose_score",
    "score_frame",
]

# Fixed lookback extension for indicator warmup (SMA200 + weekly-cadence
# EMA(21) + the HiLo K99/D3 ladder / K20/D50 cycle stochastics are the
# binding constraints; see docstring).
WARMUP_CALENDAR_DAYS = 730

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """``total_score`` on NEW-Buy-bubble days, 0 otherwise (operative edge trigger).

    ``buy_bubble == 1`` marks the FIRST bar of a pullback condition
    (:1355-1356) and already implies ``total_score >= 75`` (both band
    predicates), so the score is non-negative by construction; continuation
    days and NaN ``total_score`` rows (warmup) carry ``buy_bubble == 0`` and
    score 0.
    """
    bubble = features["buy_bubble"].astype(float).to_numpy()
    ts = features["total_score"].astype(float).to_numpy()
    values = np.where(bubble == 1.0, np.maximum(ts, 0.0), 0.0)
    return pd.Series(values, index=features.index, name="system_score")


def _empty_score_frame() -> pd.DataFrame:
    return pd.DataFrame({col: [] for col in SCORE_COLUMNS})


def score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> pd.DataFrame:
    """Daily TrueMomentum ``system_score`` for one ticker over ``[start, end]``.

    Lake-only and causal: bars come from ``load_daily_bars`` (cache miss ->
    empty frame -> the runner blocks honestly; no vendor calls). The warmup
    extension loads PAST bars before ``start`` purely so the trailing
    recursions are converged; the returned frame is trimmed to the request.
    ``bars_loader`` is the hermetic-test seam (``(ticker, start, end) ->
    bars frame``); production resolves to :func:`load_daily_bars`.
    """
    loader = bars_loader or load_daily_bars
    bars = loader(ticker, start - dt.timedelta(days=WARMUP_CALENDAR_DAYS), end)
    if bars is None or len(bars) == 0:
        return _empty_score_frame()

    features = compute_features(bars)
    features["system_score"] = compose_score(features)

    in_window = features["trade_date"].map(lambda d: start <= d <= end)
    out = features.loc[in_window, list(SCORE_COLUMNS)].reset_index(drop=True)
    return out if len(out) else _empty_score_frame()
