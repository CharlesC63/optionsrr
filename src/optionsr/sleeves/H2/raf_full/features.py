"""RAF-full score components (pre-registered; PR-SYS-RAF-047).

The three components below are the handoff's pre-registered formula —
implemented plainly, NOT tuned against backtest results (the prereg
discipline; the gate decides whether the deck's edge claims survive).
Each component is daily, per ticker, in ``[0, 1]``, long side only (v1):

1. ``exhaustion_sequence`` (weight 0.50) — the deck's escalation ladder over
   the ``ReadyAimFire`` buy-side states: Ready present 0.4; Ready+Aim 0.7;
   Ready+Aim+buy-arrow 1.0. The states map to the ACTUAL sub-parts (the
   ThinkScript original, originals file lines 112-186): Ready = the
   recursive counter ``sc == 1`` (so buy-side present is ``sc >= 1``), Aim =
   ``sc > 1`` (the AIM vertical-line/cloud condition), buy arrow = the
   ``major_buy`` Fisher turn-up (the MajorBuy ARROW_UP plot) or ``fire ==
   +3``. Each state LATCHES within a 5-session window — a Ready four
   sessions before the arrow still counts (the deck: "Aim will repeat while
   the pattern is intact") — because ``sc`` resets to 0 the moment the mid
   oscillator pops positive, which is exactly what a strong arrow-day bounce
   does.
2. ``oscillator_depth`` (weight 0.30) — 0 if the oscillator is above -1.2;
   linear from -1.2 -> 0.5 to -2.4 -> 1.0, capped at 1.0 below -2.4. The
   oscillator is ``f3`` (the Fisher "Major" line) — the same sub-part the
   ``OverboughtOversold = 1.2`` parameter governs (the deck's "oscillator
   oversold <= -1.2" checklist line).
3. ``no_squeeze`` (weight 0.20) — ``SqueezeUltra.squeeze_type == 0`` today
   -> 1.0, else 0. The deck: "extreme exhaustion comes with extreme
   volatility — there will be no squeeze, or a squeeze will just be ending";
   a squeeze ending (type > 0 yesterday, 0 today) satisfies ``type == 0``
   today by construction, so the enumerated clause needs no extra branch
   (pinned by tests/sleeves/H2/test_raf_full_components.py).

Causality: every input series is a sub-part of the truncation-invariant
indicator layer (``ReadyAimFire``, ``SqueezeUltra``) and every transform
here is a trailing forward pass (trailing rolling-window maxima, elementwise
maps). The composed ``system_score`` is held to the same layer-wide
truncation-invariance bar by ``tests/sleeves/H2/test_raf_full_truncation.py``
(planted-look-ahead self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.ready_aim_fire import ReadyAimFire
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra

__all__ = [
    "AIM_CREDIT",
    "DEPTH_FULL_AT",
    "FEATURE_COLUMNS",
    "FULL_CREDIT",
    "LATCH_SESSIONS",
    "OVERSOLD",
    "READY_CREDIT",
    "compute_features",
    "exhaustion_sequence",
    "no_squeeze",
    "oscillator_depth",
]

# Pre-registered constants (the deck's numbers; see the module docstring).
LATCH_SESSIONS = 5  # a Ready four sessions before the arrow still counts
OVERSOLD = 1.2  # the indicator's OverboughtOversold default (deck checklist)
DEPTH_FULL_AT = 2.4  # full depth credit at/below f3 = -2.4
READY_CREDIT = 0.4
AIM_CREDIT = 0.7
FULL_CREDIT = 1.0

# Component + diagnostic columns compute_features returns (besides trade_date).
FEATURE_COLUMNS: tuple[str, ...] = (
    "exhaustion_sequence",
    "oscillator_depth",
    "no_squeeze",
    "sc",
    "f3",
    "squeeze_type",
)


def _latched(state: pd.Series) -> pd.Series:
    """True where the boolean state held on any of the last 5 sessions.

    A trailing ``rolling(LATCH_SESSIONS).max()`` — strictly past+present bars,
    so the latch is causal by construction.
    """
    return state.astype(float).rolling(LATCH_SESSIONS, min_periods=1).max() > 0.0


def exhaustion_sequence(sc: pd.Series, major_buy: pd.Series, fire: pd.Series) -> pd.Series:
    """Component 1 (weight 0.50): the deck's escalation ladder, in [0, 1].

    Ready (``sc >= 1``), Aim (``sc > 1``), and the buy arrow
    (``major_buy == 1`` or ``fire == +3``) each latch for
    :data:`LATCH_SESSIONS` sessions; the ladder pays 0.4 / 0.7 / 1.0 as the
    latched states stack (Ready -> Ready+Aim -> Ready+Aim+arrow).
    """
    ready = _latched(sc >= 1)
    aim = _latched(sc > 1)
    arrow = _latched((major_buy == 1) | (fire == 3))
    values = np.where(
        ready & aim & arrow,
        FULL_CREDIT,
        np.where(ready & aim, AIM_CREDIT, np.where(ready, READY_CREDIT, 0.0)),
    )
    return pd.Series(values, index=sc.index, name="exhaustion_sequence")


def oscillator_depth(f3: pd.Series) -> pd.Series:
    """Component 2 (weight 0.30): oversold depth of the Fisher ``f3``, in [0, 1].

    0 above -:data:`OVERSOLD`; 0.5 exactly at -1.2; linear to 1.0 at -2.4;
    capped at 1.0 below. NaN ``f3`` (warmup) earns no credit.
    """
    f = f3.astype(float)
    depth = 0.5 + 0.5 * ((-f) - OVERSOLD) / (DEPTH_FULL_AT - OVERSOLD)
    out = depth.clip(upper=1.0).where(f <= -OVERSOLD, other=0.0)
    return out.fillna(0.0).rename("oscillator_depth")


def no_squeeze(squeeze_type: pd.Series) -> pd.Series:
    """Component 3 (weight 0.20): 1.0 when no squeeze is present today, else 0.

    The deck's enumerated "or a squeeze will just be ending" (type > 0
    yesterday, 0 today) satisfies ``squeeze_type == 0`` today by
    construction — same set, no extra branch.
    """
    values = np.where(squeeze_type.astype(float) == 0.0, 1.0, 0.0)
    return pd.Series(values, index=squeeze_type.index, name="no_squeeze")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The three pre-registered components from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` +
    OHLCV, ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    raf = ReadyAimFire().compute(df).metadata  # DAILY params (ProLength=28, OB=1.2)
    squeeze = SqueezeUltra().compute(df).metadata  # DAILY params (Length=21)

    sc = raf["sc"]
    f3 = raf["f3"]
    squeeze_type = squeeze["squeeze_type"]
    c1 = exhaustion_sequence(sc, raf["major_buy"], raf["fire"])
    c2 = oscillator_depth(f3)
    c3 = no_squeeze(squeeze_type)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "exhaustion_sequence": c1.to_numpy(),
            "oscillator_depth": c2.to_numpy(),
            "no_squeeze": c3.to_numpy(),
            "sc": sc.astype(float).to_numpy(),
            "f3": f3.astype(float).to_numpy(),
            "squeeze_type": squeeze_type.astype(float).to_numpy(),
        }
    )
