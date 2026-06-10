"""Squeeze-Ultra primary side model: the composed ``system_score`` (PR-SYS-SQUEEZE-043).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The score is the
pre-registered weighted composite

    system_score = 100 * (0.40 * squeeze_context
                          + 0.30 * trend_alignment
                          + 0.30 * entry_zone)

implemented exactly as specified (LOCK-034 D2; the spec.yaml threshold of 70
is pre-registered, NOT tuned — crossing ``>`` 70 requires meaningful credit
on all three components, since a fresh release alone with full trend credit
sums to exactly 70).

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with a FIXED 365-calendar-day lookback extension before ``start`` so the
trailing indicator recursions (EMA/SMA/StDev(21), TTM histogram, ATR(14))
are converged inside the requested window; rows before ``start`` are then
trimmed. The extension reaches only PAST data — causality is untouched —
and is constant, so a campaign's scores do not depend on how the runner
chunks its requests beyond the (documented, sub-tolerance) recursive-EMA
seed sensitivity shared by every consumer of recursive EMAs.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H3.squeeze_ultra.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "WEIGHTS",
    "compose_score",
    "score_frame",
]

# Pre-registered component weights (sum to 1.0; the handoff's formula).
WEIGHTS: dict[str, float] = {
    "squeeze_context": 0.40,
    "trend_alignment": 0.30,
    "entry_zone": 0.30,
}
_SCORE_SCALE = 100.0

# Fixed lookback extension for indicator warmup (longest recursion is the
# 21-bar window family; ~250 trading days is comfortably converged).
WARMUP_CALENDAR_DAYS = 365

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """``100 * (0.40*c1 + 0.30*c2 + 0.30*c3)`` over a compute_features frame."""
    score = sum(weight * features[component].astype(float) for component, weight in WEIGHTS.items())
    return (_SCORE_SCALE * score).rename("system_score")


def _empty_score_frame() -> pd.DataFrame:
    return pd.DataFrame({col: [] for col in SCORE_COLUMNS})


def score_frame(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    bars_loader: Callable[..., Any] | None = None,
) -> pd.DataFrame:
    """Daily Squeeze-Ultra ``system_score`` for one ticker over ``[start, end]``.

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
