"""Monster-MOMO primary side model: the ``system_score`` (encoding, 2026-08-02).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The composition is the
deck's OWN daily swing-lane scan per the operative ThinkScript
(``docs/indicators/originals/ORIGINALS_thinkscript.md`` §4):

    system_score = 1.0  on daily MomentumContinuation BuyScan days
                        (``plot BuyScan = buy``, §4:374; ``buy`` = recent
                        upper-band pierce AND volume above its 50-bar
                        average AND non-negative MACD histogram, §4:361)
                 = 0.0  otherwise

The score is the deck's own trigger encoded as an INDICATOR FUNCTION — the
Monster MOMO deck publishes no composite magnitude, no score bands, and no
component weights (extraction memo §2.6: "daily MC 'rare'; scan-day counts
are the only rates given"), so any weighted composition or magnitude would
be an invented formula (LOCK-040 D6.1). This follows the true_momentum
precedent of refusing to invent weights, one step further: where TM's study
printed its own composite magnitude, MOMO's scan prints only fire/no-fire.
Realized ``system_score`` values are exactly {0.0, 1.0}; the spec's
pre-registered scalar ``trigger_threshold: 1`` with ``op ">="`` selects
every scan-fire day and nothing else — 1 is the indicator function's own
value, not a tuned threshold. Reachability by construction: any bar whose
high pierces the 20-bar/2-sigma upper Bollinger band (within the 5-bar
window) on above-average volume with a non-negative MACD histogram scores
1.0 — pinned by the mandatory constructive fixture in
``tests/sleeves/H1/test_monster_momo_components.py``.

Unlike the TM edge-gated bubble, the operative scan is a LEVEL condition:
consecutive qualifying days each fire (the deck re-runs the scan daily).
The LOCK-031 one-row-per-(ticker, trade_date) dedup applies as usual; no
edge gate exists in the source and none is invented here.

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with the FIXED 730-calendar-day lookback extension before ``start`` — the
true_momentum sibling's constant (H3/true_momentum/primary_model.py:63;
sibling values vary — squeeze_ultra/raf_full 365, weekly_wires 1100 — 730
chosen as the largest-warmup sibling precedent covering the
SwingLevels(100,100) anchors) — sized here for the slowest inputs: the
FibPocket confirmation-feature anchors (SwingLevels(100,100): a pivot
needs up to ~200 trading days of structure before its first latch), the
50-bar volume SMA and MACD(12,26,9) EMAs of the trigger itself, and the
squeeze/EMA-stack features. Rows before ``start`` are then trimmed. The extension reaches only
PAST data — causality is untouched — and is constant, so a campaign's scores
do not depend on how the runner chunks its requests beyond the (documented,
sub-tolerance) recursive-EMA seed sensitivity shared by every consumer of
recursive EMAs, plus a discrete anchor-latch sensitivity on the pocket
confirmation columns when the most recent confirmed pivot predates the
warmup horizon (the SwingLevels latch is discrete — a pivot older than one
request's 730-day reach but inside another's flips ``in_pocket_*`` /
``bull_leg`` at the same bar 0<->1; confirmation features only, never
triggers, per D2 — ``system_score`` itself IS chunk-independent to
sub-tolerance: ``mc_buy``'s longest lookback is the 50-bar volume SMA plus
EMA convergence).
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H1.monster_momo.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "compose_score",
    "score_frame",
]

# Fixed lookback extension for indicator warmup — the true_momentum sibling's
# constant (H3/true_momentum/primary_model.py:63; sibling values vary —
# squeeze_ultra/raf_full 365, weekly_wires 1100 — 730 chosen as the
# largest-warmup sibling precedent covering the SwingLevels(100,100)
# anchors); binding constraints here are the SwingLevels(100,100) pocket
# anchors + the 50-bar volume SMA — see docstring.
WARMUP_CALENDAR_DAYS = 730

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """1.0 on daily MC BuyScan days, 0.0 otherwise (the deck's own scan).

    ``mc_buy`` is already the operative boolean (warmup/NaN rows carry 0.0 —
    the twin's band/volume/MACD predicates cannot fire on undefined inputs),
    so the score is its float identity; see the module docstring for why no
    magnitude exists.
    """
    values = np.where(features["mc_buy"].astype(float).to_numpy() == 1.0, 1.0, 0.0)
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
    """Daily Monster-MOMO ``system_score`` for one ticker over ``[start, end]``.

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
