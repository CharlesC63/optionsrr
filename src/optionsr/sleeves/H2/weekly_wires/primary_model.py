"""Weekly-Wires primary side model: the composed ``system_score`` (PR-SYS-WIRES-046).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The score is the
pre-registered weighted composite

    system_score = 100 * (0.30 * trend_qual
                          + 0.45 * level_proximity
                          + 0.25 * first_test)

implemented exactly as specified (LOCK-034 D2; the spec.yaml grid
``[50..70]`` is pre-registered, NOT tuned). Reachability is guaranteed by
construction — the #154 threshold-70 lesson: a textbook deck setup (above
the weekly 21 EMA, first touch of an untested weekly L2 within 0.3 ATR)
scores >= 86.5, above every grid cell, while a perfect level test WITHOUT
the trend qualifier sums to exactly 70 and does not cross ``>``.

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with a FIXED 1100-calendar-day lookback extension before ``start`` —
~36 months, sized for the slowest input: monthly QuantPivots publishes its
L1/L2 only after 30 COMPLETED months (plus the in-progress one), while the
weekly levels need ~31 weeks and the weekly-EMA/ATR recursions converge far
earlier. Rows before ``start`` are then trimmed. The extension reaches only
PAST data — causality is untouched — and is constant, so a campaign's
scores do not depend on how the runner chunks its requests beyond the
(documented, sub-tolerance) recursive-EMA seed sensitivity shared by every
consumer of recursive EMAs. Days whose lake history is still inside the
monthly warmup simply have no monthly-level candidates (the weekly streams
flow; the diagnostics carry NaN).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H2.weekly_wires.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "WEIGHTS",
    "compose_score",
    "score_frame",
]

# Pre-registered component weights (sum to 1.0; the handoff's formula).
WEIGHTS: dict[str, float] = {
    "trend_qual": 0.30,
    "level_proximity": 0.45,
    "first_test": 0.25,
}
_SCORE_SCALE = 100.0

# Fixed lookback extension for indicator warmup (the monthly QuantPivots
# 30-completed-months window is the binding constraint; see module docstring).
WARMUP_CALENDAR_DAYS = 1100

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """``100 * (0.30*c1 + 0.45*c2 + 0.25*c3)`` over a compute_features frame."""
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
    """Daily Weekly-Wires ``system_score`` for one ticker over ``[start, end]``.

    Lake-only and causal: bars come from ``load_daily_bars`` (cache miss ->
    empty frame -> the runner blocks honestly; no vendor calls). The warmup
    extension loads PAST bars before ``start`` purely so the trailing
    recursions are converged and the completed-period level statistics are
    populated; the returned frame is trimmed to the request. ``bars_loader``
    is the hermetic-test seam (``(ticker, start, end) -> bars frame``);
    production resolves to :func:`load_daily_bars`.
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
