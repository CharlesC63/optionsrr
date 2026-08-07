"""Squeeze-anticipation primary side model: the ``system_score`` (2026-08-07).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The composition is the
OPERATOR TESTIMONY (2026-08-07, verbatim — PROGRESS SESSION-26 addendum 40:
"there are squeeze dots but if there is a bullish setup but the momentum is
going down the raf pro with ready and buy arrow would allow me to enter the
position. the squeeze ofcourse didnt fire and the opposite applies for
bearish"; "Arrow already present at trigger.") as AMENDED by addendum 40a
(verbatim: "the bullish regime read (any of: 8>13>21 stack /
higher-timeframe RAF /higher timer frame MomentumReversal arrow /higher
time frame HolbLohb buy arrow), and the RAF ready+buy or HiLo Elite arrow
already present. Bearish mirror. NaN"):

    system_score = +1.0  on bars INSIDE compression (``squeeze_on``) whose
                         momentum histogram is FALLING (adverse to the
                         long — the discount), whose DAILY regime read is
                         BULL (the encoded 8>13>21 stack leg of the 40a
                         OR-gate; the three HTF legs are OPERATOR-PENDING
                         and omitting OR-legs only tightens the trigger),
                         and whose entry permission is ALREADY PRESENT:
                         RAF Ready (``sc >= 1``) with the carried RAF
                         arrow a BUY, or a carried HiLoElite BUY arrow
                 = -1.0  on the bearish mirror (dots ON, histogram RISING,
                         bear stack, RAF ready+sell or HiLoElite sell
                         arrow)
                 =  0.0  otherwise (a released/never-compressed bar, an
                         aligned-momentum bar, a mixed stack, a
                         permission-less bar, and every NaN input — NaN
                         compares False, so both sides fail closed; the
                         40a testimony's own closing word is "NaN")

The score is the taught conjunction encoded as a SIGNED INDICATOR FUNCTION
— the testimony publishes NO composite magnitude, NO score bands, and NO
component weights, so any weighted composition or magnitude would be an
invented formula (LOCK-040 D6.1; the tenx/monster_momo indicator-function
precedent — contrast H3/squeeze_ultra, whose weighted composite had a
pre-registered handoff formula; this system has none). Realized
``system_score`` values are exactly {-1.0, 0.0, +1.0}; the spec's
pre-registered scalar ``trigger_threshold: 1`` with ``op ">="`` selects
every LONG anticipation day and nothing else — 1 is the indicator
function's own value, not a tuned threshold. The -1 bearish mirror is
encoded (the testimony names both sides: "Both sides, daily charts.") but
campaigning it (op "<=" -1) is its own family prereg — an operator act
(spec.yaml OPERATOR-PENDING list; the tenx short-side precedent).

The trigger is a LEVEL condition (state-based — the score holds on every
bar where ALL taught conditions hold, the monster_momo scan convention):
the testimony's "Arrow already present at trigger" describes standing
states at the entry bar, not a one-shot event, so consecutive qualifying
bars each fire and the LOCK-031 one-row-per-(ticker, trade_date) dedup
applies as usual. A one-shot-per-episode edge variant is the flagged
alternative (spec.yaml OPERATOR-CONFIRM item — an episode-start convention
would itself need ruling). The long and short conjunctions are mutually
exclusive by construction (``regime_bull``/``regime_bear`` and
``hist_falling``/``hist_rising`` are exclusive pairs). Reachability by
construction: an uptrend into a tight consolidation — squeeze forming,
histogram decaying while the stack stays bull, the RAF buy-side ready
counter armed with a buy arrow on the wobble turn-up — scores +1.0 while
the dots are still on, and the breakout (squeeze fire) closes the window —
pinned by the mandatory constructive fixture in
``tests/sleeves/H2/test_squeeze_anticipation_components.py``.

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with a FIXED 730-calendar-day lookback extension before ``start`` — the
true_momentum/monster_momo/tenx siblings' constant
(H3/true_momentum/primary_model.py:63, H1/monster_momo/primary_model.py:84,
H2/tenx/primary_model.py:104; sibling values vary — squeeze_ultra/raf_full
365, weekly_wires 1100 — 730 chosen as the larger recent-sibling precedent
because of HiLoElite's deep recursions and the latched arrow state below).
Binding converging inputs: HiLoElite's 99-bar stochastic with the 50-bar
FullD EMA, the 28-bar RAF TEMA/stochastic set, and the 21-bar squeeze
windows — all converged well inside 730 calendar days. The UNBOUNDED inputs
are the carried arrow states (``raf_arrow_dir`` / ``hilo_arrow_dir`` carry
the MOST RECENT arrow, however old) and HiLoElite's sticky ``thrust``: if
the most recent arrow predates the 730-day reach of a request, that request
sees NaN where a longer view would see the old direction — and the score
FAILS CLOSED to 0 (no trigger), never fabricates one. This left-edge
sensitivity touches the TRIGGER (the tenx disclosure shape) and is
disclosed honestly: both arrow families refresh on the order of
weeks-to-months in practice, so the sensitivity binds only after a
multi-year arrow drought. Rows before ``start`` are trimmed; the extension
reaches only PAST data — causality is untouched — and is constant, so a
campaign's scores do not depend on how the runner chunks its requests
beyond this documented fail-closed edge and the sub-tolerance
recursive-smoothing seed sensitivity shared by every consumer of recursive
averages.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H2.squeeze_anticipation.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "compose_score",
    "score_frame",
]

# Fixed lookback extension for indicator warmup — the true_momentum /
# monster_momo / tenx siblings' constant (H3/true_momentum/
# primary_model.py:63, H1/monster_momo/primary_model.py:84,
# H2/tenx/primary_model.py:104; sibling values vary — squeeze_ultra/
# raf_full 365, weekly_wires 1100); binding constraints here are
# HiLoElite's 99-bar stochastic + 50-bar FullD EMA recursions and the
# carried arrow/thrust latch states — see docstring. NEVER a new number
# (LOCK-040 D6.1).
WARMUP_CALENDAR_DAYS = 730

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """+1 inside compression with adverse-falling momentum, a bull daily
    regime read, and standing long permission (RAF ready+buy arrow or
    HiLoElite buy arrow); -1 on the bearish mirror; 0 otherwise (the
    taught conjunction, addenda 40/40a — see the module docstring).

    NaN-safe by construction: every predicate is a ``==`` comparison on
    float arrays, and NaN compares False — a NaN ``raf_arrow_dir`` /
    ``hilo_arrow_dir`` (no arrow yet, or an arrow beyond the warmup
    reach), a NaN histogram flag, or a NaN in any other consumed column
    fails closed to 0 (addendum 40a: "NaN"). The score itself is never
    NaN.
    """
    squeeze_on = features["squeeze_on"].astype(float).to_numpy()
    hist_falling = features["hist_falling"].astype(float).to_numpy()
    hist_rising = features["hist_rising"].astype(float).to_numpy()
    regime_bull = features["regime_bull"].astype(float).to_numpy()
    regime_bear = features["regime_bear"].astype(float).to_numpy()
    raf_ready_buy = features["raf_ready_buy"].astype(float).to_numpy()
    raf_ready_sell = features["raf_ready_sell"].astype(float).to_numpy()
    raf_arrow_dir = features["raf_arrow_dir"].astype(float).to_numpy()
    hilo_arrow_dir = features["hilo_arrow_dir"].astype(float).to_numpy()

    permission_long = ((raf_ready_buy == 1.0) & (raf_arrow_dir == 1.0)) | (hilo_arrow_dir == 1.0)
    permission_short = ((raf_ready_sell == 1.0) & (raf_arrow_dir == -1.0)) | (
        hilo_arrow_dir == -1.0
    )
    long_trig = (squeeze_on == 1.0) & (hist_falling == 1.0) & (regime_bull == 1.0) & permission_long
    short_trig = (
        (squeeze_on == 1.0) & (hist_rising == 1.0) & (regime_bear == 1.0) & permission_short
    )
    values = np.where(long_trig, 1.0, np.where(short_trig, -1.0, 0.0))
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
    """Daily squeeze-anticipation ``system_score`` for one ticker over
    ``[start, end]``.

    Lake-only and causal: bars come from ``load_daily_bars`` (cache miss ->
    empty frame -> the runner blocks honestly; no vendor calls). The warmup
    extension loads PAST bars before ``start`` purely so the trailing
    recursions/latches are converged; the returned frame is trimmed to the
    request. ``bars_loader`` is the hermetic-test seam (``(ticker, start,
    end) -> bars frame``); production resolves to :func:`load_daily_bars`.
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
