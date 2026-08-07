"""Squeeze-anticipation components (operative-source encoding, 2026-08-07).

The components below encode the OPERATOR TESTIMONY for system #8 "squeeze
anticipation" (2026-08-07, recorded VERBATIM — PROGRESS SESSION-26 addendum
40): (1) "I used to trade setups with the squeeze ultra with raf pro arrow
or hilo elite arrow as confirmation"; (2) trigger: "there are squeeze dots
but if there is a bullish setup but the momentum is going down the raf pro
with ready and buy arrow would allow me to enter the position. the squeeze
ofcourse didnt fire and the opposite applies for bearish"; (3) "Arrow
already present at trigger."; (4) "Both sides, daily charts."; (5) "long
calls/puts, debit spreads/ credit spreads and exit on signal fade."; (6)
"larger timeframe direction but more importantly stacked ema or stacked ema
8 > 13 > 21 or larger time frame ready aim fire or momentum reversal arrow
or lohb arrow" — as AMENDED by addendum 40a (verbatim): "the bullish regime
read (any of: 8>13>21 stack / higher-timeframe RAF /higher timer frame
MomentumReversal arrow /higher time frame HolbLohb buy arrow), and the RAF
ready+buy or HiLo Elite arrow already present. Bearish mirror. NaN".
Implemented plainly, NOT tuned against backtest results (the prereg
discipline; the gate decides whether the taught edge survives). Every
parameter is a component twin's canonical DAILY default or a recorded
operator decision, REPRODUCED — nothing is LLM-chosen (LOCK-040 D6.1). The
sleeve introduces NO numeric constants of its own (pinned by
``tests/sleeves/H2/test_squeeze_anticipation_components.py``).

OPERATIVE SOURCES (provenance hierarchy): the operator's testimony above is
the taught source (the RULING-2 pattern: operator practice outranks deck
prose); the component semantics come from the clean-room twins —
``SqueezeUltra`` (ORIGINALS_thinkscript.md lines 27-110; DAILY Length=21),
``ReadyAimFire`` (lines 112-186; DAILY ProLength=28, OB=1.2),
``HiLoElite`` (lines 1419-2142; DAILY P1=99/P2=3/P3=3, DAY OB/OS table),
and ``EmaFibStack`` (canonical spec — no TOS original; the ``zone_8_13_21``
ribbon is the operator's recorded 2026-06-09 preset decision, LOCK-034 D9 /
PR-IND-GAPS-040). The RAF Ready/arrow sub-part mapping is the
raf_full-established reading (``sleeves/H2/raf_full/features.py``: Ready =
``sc >= 1`` buy-side, arrow = ``major_buy == 1`` or ``fire == 3``; sell
mirror).

HTF HONESTY (addendum 40a): the three HIGHER-TIMEFRAME regime legs
(higher-TF RAF, higher-TF MomentumReversal arrow, higher-TF HolbLohb buy
arrow) are NOT ENCODED — the twins have no completed-period
higher-timeframe branch (ReadyAimFire / MomentumReversal / HolbLohb are
DAILY-canonical only; HiLoElite's ``> DAY`` branch is explicitly skipped),
and running DAILY-parameterized twins on sleeve-side weekly resamples would
silently use the wrong parameter branch AND invent untested aggregation
machinery — the originals' documented HTF look-ahead hazard. The regime
read is an OR-gate, so omitting pending legs only makes the trigger
STRICTER, never look-ahead. The completed-week pattern a future HTF build
must follow exists in ``indicators/tos/_primitives.py`` (``weekly_ema`` /
``tm_weekly_cadence``) and ``QuantPivots``. The legs are OPERATOR-PENDING
(spec.yaml header); the DAILY MomentumReversal / HolbLohb twins are NOT
consumed here at all — a daily stand-in for a taught higher-TF leg would be
exactly the faked leg the task forbids.

Trigger components (all consumed by ``primary_model.compose_score``):

* ``squeeze_on`` — "there are squeeze dots ... the squeeze ofcourse didnt
  fire": compression is PRESENT, ``squeeze_type >= 1`` (Bollinger inside
  the widest Keltner-style band — the parameterless reading; the twin's
  own ``is_ideal`` uses the specific level ``== 2``, which is the flagged
  alternative, spec header OPERATOR-CONFIRM). "Didn't fire" is implied by
  the dots still being ON — a fire/release is the transition to 0 (exposed
  as ``squeeze_released`` on the confirmation surface; the anticipation
  window CLOSES there).
* ``hist_falling`` / ``hist_rising`` — "the momentum is going down": the
  TTM momentum histogram declining bar-over-bar (``histogram <
  histogram.shift(1)``; NaN-safe False). The SLOPE reading is encoded
  because TOS paints the histogram BY SLOPE (rising/falling color), which
  is what a chart-reading operator calls "going down"; the sign reading
  (``histogram < 0``) is the flagged alternative (spec header
  OPERATOR-CONFIRM — the raw ``histogram`` column is exposed so either
  reading is auditable downstream). For a LONG the falling histogram is
  the ADVERSE leg (the discount); the bearish mirror uses ``hist_rising``.
* ``regime_bull`` / ``regime_bear`` — the encoded DAILY leg of the
  addendum-40a regime OR-gate: the 8>13>21 stack via
  ``EmaFibStack(zone_8_13_21).bull_aligned`` / ``bear_aligned`` (strict
  ladder INCLUDING close at the top/bottom — the preset's canonical
  reading, per the task's interpretation-under-test). The testimony's bare
  inequality "8 > 13 > 21" WITHOUT close is SqueezeUltra's own
  ``is_bullish`` — exposed as ``squeeze_is_bullish`` on the confirmation
  surface as the flagged alternative encoding (spec header
  OPERATOR-CONFIRM).
* ``raf_ready_buy`` / ``raf_ready_sell`` — "the raf pro with ready":
  the Ready state AT the bar, ``sc >= 1`` buy-side / ``sc <= -1``
  sell-side (the raf_full-established sub-part mapping).
* ``raf_arrow_dir`` — "and buy arrow ... Arrow already present at
  trigger": the direction of the MOST RECENT ReadyAimFire arrow at or
  before the bar (+1 = ``major_buy == 1`` or ``fire == 3``; -1 =
  ``major_sell == 1`` or ``fire == -3``; the raf_full mapping), carried
  forward PARAMETERLESSLY (the tenx ``holb_dir`` precedent: the testimony
  names presence, not a recency window — a window would be an invented
  number; the raw ``bars_since_raf_arrow`` counter is exposed so an
  operator-set cutoff can be applied downstream without re-encoding). NaN
  before the first arrow — no permission is possible, the score fails
  closed to 0.
* ``hilo_arrow_dir`` — "or hilo elite arrow": the carried direction of the
  most recent HiLoElite arrow event (+1 = ``any_buy``, -1 = ``any_sell``;
  buy precedence on a degenerate both-fired bar — the HolbLohb twin's
  documented same-bar convention, reproduced). Same parameterless
  carry-forward and NaN fail-closed semantics as ``raf_arrow_dir``.

Confirmation-feature columns (LOCK-034 D2: meta-labeler/fade-study features
only, NEVER standalone triggers; the fade-predicate CANDIDATES for the
operator-pending "exit on signal fade" ride here):

* ``squeeze_type`` — the raw {0,1,2,3} compression ladder.
* ``squeeze_released`` — the squeeze FIRE event (``squeeze_type`` 0 this
  bar, >= 1 prior bar): the anticipation window closing, and a fade-exit
  candidate.
* ``histogram`` — the raw TTM momentum (price units; NaN during warmup):
  the histogram TURN is a fade-exit candidate, and the sign supports the
  flagged sign-reading alternative.
* ``squeeze_is_bullish`` — SqueezeUltra's own ``ema8 > ema13 > ema21``
  (WITHOUT close): the flagged alternative stack reading.
* ``ema_stack_state`` — the zone ribbon's {-1, 0, +1} regime state.
* ``raf_sc`` — the raw recursive Ready/Aim counter (Aim = ``sc > 1`` is
  auditable from it downstream).
* ``raf_arrow`` / ``bars_since_raf_arrow`` — the raw eventwise arrow in
  {-1, 0, +1} and its recency counter (0.0 on an arrow bar; NaN before the
  first): the arrow FLIP is a fade-exit candidate, and the counter is the
  operator-pending recency-window surface.
* ``hilo_arrow`` / ``bars_since_hilo_arrow`` — the HiLoElite mirror of the
  same pair.
* ``hilo_thrust`` — the HiLoElite sticky direction state {-1, 0, +1} (the
  twin's primary line), exposed for the meta-labeler.

Causality: every input series is a sub-part of the truncation-invariant
indicator layer; ``raf_arrow_dir`` / ``hilo_arrow_dir`` /
``bars_since_*`` are forward-fills over PAST arrow bars; ``hist_falling`` /
``hist_rising`` / ``squeeze_released`` compare each bar to its OWN past
(``shift(1)``); every other transform is elementwise. The composed
``system_score`` is held to the layer-wide truncation-invariance bar by
``tests/sleeves/H2/test_squeeze_anticipation_truncation.py``
(planted-look-ahead self-test included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.ema_fib_stack import EmaFibStack, EmaFibStackParams
from optionsr.indicators.tos.hilo_elite import HiLoElite
from optionsr.indicators.tos.ready_aim_fire import ReadyAimFire
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra

__all__ = [
    "FEATURE_COLUMNS",
    "bars_since_last",
    "carry_dir",
    "compute_features",
]

# Component columns compute_features returns (besides trade_date). The nine
# trigger components come FIRST (compression state, the adverse-momentum
# flags, the encoded daily regime legs, the RAF ready states, the carried
# arrow directions); everything after them is confirmation/fade-study
# surface per the D2 roles documented in the module docstring. There are NO
# sleeve-level numeric constants: every parameter below is the component
# twins' canonical DAILY default (SqueezeUltra Length=21 + the 8/13/21 EMA
# stack; EmaFibStack zone_8_13_21 — the operator's 2026-06-09 preset;
# ReadyAimFire ProLength=28 / OB=1.2; HiLoElite P1=99/P2=3/P3=3 with the
# DAY OB/OS table), reproduced — nothing is LLM-chosen (LOCK-040 D6.1).
FEATURE_COLUMNS: tuple[str, ...] = (
    "squeeze_on",
    "hist_falling",
    "hist_rising",
    "regime_bull",
    "regime_bear",
    "raf_ready_buy",
    "raf_ready_sell",
    "raf_arrow_dir",
    "hilo_arrow_dir",
    "squeeze_type",
    "squeeze_released",
    "histogram",
    "squeeze_is_bullish",
    "ema_stack_state",
    "raf_sc",
    "raf_arrow",
    "bars_since_raf_arrow",
    "hilo_arrow",
    "bars_since_hilo_arrow",
    "hilo_thrust",
)


def carry_dir(arrow: pd.Series) -> pd.Series:
    """Direction of the most recent signed arrow at or before each bar.

    "Arrow already present at trigger" (testimony item 3): a per-bar arrow
    EVENT in {-1, 0, +1} becomes a carried presence state — the most recent
    non-zero event's sign, forward-filled PARAMETERLESSLY (the tenx
    ``holb_dir`` precedent: the testimony names presence/direction, not a
    recency window; any cutoff is OPERATOR-PENDING and applied downstream
    over the exposed ``bars_since_*`` counters, never here). NaN before the
    first arrow — the composition fails closed. Causal: a forward-fill over
    PAST arrow bars only.
    """
    return arrow.astype(float).replace(0.0, np.nan).ffill()


def bars_since_last(flag: pd.Series) -> pd.Series:
    """Bars since ``flag`` was last 1.0 (0.0 on a flag bar; NaN before the first).

    Causal: a forward-fill of PAST flag positions only — the value at bar
    ``t`` depends on bars ``0..t``. No window constant involved (the
    arrow-recency cutoff is OPERATOR-PENDING and applied downstream, never
    here). Same helper shape as the tenx/monster_momo siblings' counters.
    """
    n = len(flag)
    positions = pd.Series(
        np.where(flag.astype(float).to_numpy() == 1.0, np.arange(n, dtype=float), np.nan),
        index=flag.index,
    ).ffill()
    out = np.arange(n, dtype=float) - positions.to_numpy()
    return pd.Series(out, index=flag.index, name="bars_since_last")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The squeeze-anticipation component columns from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` + OHLCV,
    ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    squeeze = SqueezeUltra().compute(df).metadata  # canonical DAILY (Length=21)
    stack = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df).metadata
    raf = ReadyAimFire().compute(df).metadata  # DAILY (ProLength=28, OB=1.2)
    hilo = HiLoElite().compute(df).metadata  # DAILY (P1=99/P2=3/P3=3, DAY table)

    # "There are squeeze dots ... the squeeze ofcourse didnt fire":
    # compression present = any ladder level (>= 1, the parameterless
    # reading — spec header OPERATOR-CONFIRM); the release/fire event is
    # the transition to 0 (confirmation/fade surface — the window closes).
    squeeze_type = squeeze["squeeze_type"].astype(float)
    squeeze_on = (squeeze_type >= 1.0).astype(float)
    squeeze_released = ((squeeze_type == 0.0) & (squeeze_type.shift(1).fillna(0.0) >= 1.0)).astype(
        float
    )

    # "The momentum is going down": the histogram SLOPE reading (TOS paints
    # the histogram by slope; the sign reading is the flagged alternative —
    # spec header OPERATOR-CONFIRM). NaN warmup compares False both ways.
    histogram = squeeze["histogram"].astype(float)
    hist_falling = (histogram < histogram.shift(1)).astype(float)
    hist_rising = (histogram > histogram.shift(1)).astype(float)

    # The encoded DAILY regime leg (addendum 40a): the 8>13>21 stack via
    # the operator's zone_8_13_21 preset (close included in the ladder —
    # the preset's canonical reading); SqueezeUltra's own close-free
    # is_bullish rides the confirmation surface as the flagged alternative.
    regime_bull = stack["bull_aligned"].astype(float)
    regime_bear = stack["bear_aligned"].astype(float)

    # "The raf pro with ready and buy arrow": Ready state AT the bar
    # (sc >= 1 buy-side / <= -1 sell-side) and the arrow events per the
    # raf_full-established mapping (major_buy == 1 or fire == 3; sell
    # mirror). major_buy/major_sell are mutually exclusive by construction
    # (opposite Fisher-turn signs), so the signed difference is exclusive.
    sc = raf["sc"].astype(float)
    raf_ready_buy = (sc >= 1.0).astype(float)
    raf_ready_sell = (sc <= -1.0).astype(float)
    raf_buy = (raf["major_buy"].astype(float) == 1.0) | (raf["fire"].astype(float) == 3.0)
    raf_sell = (raf["major_sell"].astype(float) == 1.0) | (raf["fire"].astype(float) == -3.0)
    raf_arrow = raf_buy.astype(float) - raf_sell.astype(float)
    raf_arrow_dir = carry_dir(raf_arrow)

    # "Or hilo elite arrow": the twin's per-bar arrow events (any_buy /
    # any_sell; buy precedence on a degenerate both-fired bar — the
    # HolbLohb twin's documented same-bar convention, reproduced).
    any_buy = hilo["any_buy"].astype(float)
    any_sell = hilo["any_sell"].astype(float)
    hilo_arrow = pd.Series(
        np.where(any_buy == 1.0, 1.0, np.where(any_sell == 1.0, -1.0, 0.0)),
        index=df.index,
    )
    hilo_arrow_dir = carry_dir(hilo_arrow)

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "squeeze_on": squeeze_on.to_numpy(),
            "hist_falling": hist_falling.to_numpy(),
            "hist_rising": hist_rising.to_numpy(),
            "regime_bull": regime_bull.to_numpy(),
            "regime_bear": regime_bear.to_numpy(),
            "raf_ready_buy": raf_ready_buy.to_numpy(),
            "raf_ready_sell": raf_ready_sell.to_numpy(),
            "raf_arrow_dir": raf_arrow_dir.to_numpy(),
            "hilo_arrow_dir": hilo_arrow_dir.to_numpy(),
            "squeeze_type": squeeze_type.to_numpy(),
            "squeeze_released": squeeze_released.to_numpy(),
            "histogram": histogram.to_numpy(),
            "squeeze_is_bullish": squeeze["is_bullish"].astype(float).to_numpy(),
            "ema_stack_state": stack["state"].astype(float).to_numpy(),
            "raf_sc": sc.to_numpy(),
            "raf_arrow": raf_arrow.to_numpy(),
            "bars_since_raf_arrow": bars_since_last((raf_arrow != 0.0).astype(float)).to_numpy(),
            "hilo_arrow": hilo_arrow.to_numpy(),
            "bars_since_hilo_arrow": bars_since_last((hilo_arrow != 0.0).astype(float)).to_numpy(),
            "hilo_thrust": hilo["thrust"].astype(float).to_numpy(),
        }
    )
