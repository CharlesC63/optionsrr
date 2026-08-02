"""10x (tenx) primary side model: the ``system_score`` (encoding, 2026-08-02).

``score_frame`` is the ``SYSTEM_SCORES`` registry contract
(``ScoreFrameFn(ticker, *, start, end) -> frame``): one row per trade_date
with ``system_score`` plus the named sub-components. The composition is the
operator's RULING 2 (2026-08-02, verbatim — PROGRESS SESSION-26 addendum
11: "for 10x the triggers are the green bars for long and red bars for
short and the direction of the arrows from holb and lohb") under the deck's
transition semantics (standing color is NOT a trigger, s.79/82) and the
operative alert predicates (originals §6:436-437):

    system_score = +1.0  on an into-green transition bar (``long and
                         !long[1]``, §6:436) whose most recent HolbLohb
                         arrow is a BUY arrow (holb_dir == +1, §7:452)
                 = -1.0  on an into-red transition bar (``short and
                         !short[1]``, §6:437) whose most recent HolbLohb
                         arrow is a SELL arrow (holb_dir == -1, §7:459)
                 =  0.0  otherwise (including every standing-color bar,
                         every yellow bar, and every bar before the first
                         arrow — a NaN holb_dir fails closed to 0)

The score is the ruling's conjunction encoded as a SIGNED INDICATOR
FUNCTION — the deck publishes NO composite magnitude, NO score bands, and
NO component weights for Setup #1 (extraction memo §2.3: only transition/
no-go/conviction semantics and unaudited rate claims), so any weighted
composition or magnitude would be an invented formula (LOCK-040 D6.1; the
monster_momo indicator-function precedent). Realized ``system_score``
values are exactly {-1.0, 0.0, +1.0}; the spec's pre-registered scalar
``trigger_threshold: 1`` with ``op ">="`` selects every LONG composite
trigger day and nothing else — 1 is the indicator function's own value, not
a tuned threshold. The -1 short side is encoded (the ruling names both
sides) but campaigning it (op "<=" -1) is its own family prereg — an
operator act (spec.yaml OPERATOR-PENDING item 4; the true_momentum
bear-side precedent). Reachability by construction: a decline to a fresh
21-bar low followed by a close above that low bar's high (buy arrow) and a
DI+/ADX>20 regime onset (into-green transition) scores +1.0 — pinned by the
mandatory constructive fixture in ``tests/sleeves/H2/test_tenx_components.py``.

The trigger is an EDGE condition by source (transitions, not levels —
contrast the monster_momo LEVEL scan): consecutive green bars do NOT re-fire
(s.79/82). The LOCK-031 one-row-per-(ticker, trade_date) dedup applies as
usual.

Bars and warmup: bars load through the lake-only ``sleeves/_bars.py`` seam
with a FIXED 730-calendar-day lookback extension before ``start`` — the
true_momentum/monster_momo siblings' constant (H3/true_momentum/
primary_model.py:63, H1/monster_momo/primary_model.py:84; sibling values
vary — squeeze_ultra/raf_full 365, weekly_wires 1100 — 730 chosen as the
larger recent-sibling precedent because of the latched HOLB/LOHB state
below). Binding converging inputs: the Wilder DMI/ADX(14) recursions, the
20-bar volume SMA, and the 21-bar rolling extremes — all converged well
inside 730 calendar days. The one UNBOUNDED input is the HolbLohb latch
state (``holb_dir`` carries the MOST RECENT arrow, however old; the
HOLB/LOHB levels latch at swing bars): if the most recent arrow predates
the 730-day reach of a request, that request sees ``holb_dir`` = NaN where
a longer view would see the old direction — and the score FAILS CLOSED to
0 (no trigger), never fabricates one. This left-edge sensitivity touches
the TRIGGER (unlike the monster_momo anchor-latch note, which was
confirmation-only) and is disclosed here honestly: a 21-bar swing-failure
study refreshes its arrows on the order of weeks-to-months in practice, so
the sensitivity binds only after a > 2-year arrow drought. Rows before
``start`` are trimmed; the extension reaches only PAST data — causality is
untouched — and is constant, so a campaign's scores do not depend on how
the runner chunks its requests beyond this documented fail-closed edge and
the sub-tolerance recursive-smoothing seed sensitivity shared by every
consumer of recursive averages.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Any

import numpy as np
import pandas as pd

from optionsr.sleeves._bars import load_daily_bars
from optionsr.sleeves.H2.tenx.features import FEATURE_COLUMNS, compute_features

__all__ = [
    "SCORE_COLUMNS",
    "WARMUP_CALENDAR_DAYS",
    "compose_score",
    "score_frame",
]

# Fixed lookback extension for indicator warmup — the true_momentum /
# monster_momo siblings' constant (H3/true_momentum/primary_model.py:63,
# H1/monster_momo/primary_model.py:84; sibling values vary — squeeze_ultra/
# raf_full 365, weekly_wires 1100); binding constraints here are the Wilder
# DMI/ADX(14) recursions + the latched HOLB/LOHB arrow state — see docstring.
WARMUP_CALENDAR_DAYS = 730

SCORE_COLUMNS: tuple[str, ...] = ("trade_date", "system_score", *FEATURE_COLUMNS)


def compose_score(features: pd.DataFrame) -> pd.Series:
    """+1 on into-green bars with a standing buy arrow, -1 on the red/sell
    mirror, 0 otherwise (the ruling's conjunction; see the module docstring).

    NaN-safe by construction: a NaN ``holb_dir`` (no arrow yet, or an arrow
    beyond the warmup reach) compares False against +/-1, so both sides fail
    closed to 0. Warmup rows carry ``into_green == into_red == 0`` (the
    twin's DMI/ADX predicates cannot fire on undefined inputs).
    """
    into_green = features["into_green"].astype(float).to_numpy()
    into_red = features["into_red"].astype(float).to_numpy()
    holb_dir = features["holb_dir"].astype(float).to_numpy()
    long_trig = (into_green == 1.0) & (holb_dir == 1.0)
    short_trig = (into_red == 1.0) & (holb_dir == -1.0)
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
    """Daily tenx ``system_score`` for one ticker over ``[start, end]``.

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
