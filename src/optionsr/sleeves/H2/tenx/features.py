"""10x Trade Formula (tenx) components (operative-source encoding, 2026-08-02).

The components below encode the operator's RULING 2 (2026-08-02, verbatim —
PROGRESS SESSION-26 addendum 11): "for 10x the triggers are the green bars
for long and red bars for short and the direction of the arrows from holb
and lohb." Implemented plainly, NOT tuned against backtest results (the
prereg discipline; the gate decides whether the deck's edge claims survive).
Every constant traces to an operative source, the deck, the extraction memo,
or a cited existing repo value — nothing is LLM-chosen (LOCK-040 D6.1).

OPERATIVE SOURCES (provenance hierarchy): the in-repo verbatim ThinkScript —
``docs/indicators/originals/ORIGINALS_thinkscript.md`` §6 ("10x Bar", lines
410-442) and §7 ("HOLB LOHB V2", lines 444-471) — OUTRANKS slide prose
wherever they conflict (the true_momentum precedent). Deck: "10x Trade
Formula Slides.pdf" (sha256
``9b84289626b07f040dfeb710979c2250c43166ec08c6be926d2c2d107a0580aa``, class
2017-08-26, 133 slides); extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.3 (its
features-only role proposal is SUPERSEDED by the ruling).

Trigger components (both consumed by ``primary_model.compose_score``):

* ``into_green`` / ``into_red`` — the 10x color TRANSITION events, the
  originals' own alert predicates ``long and !long[1]`` (§6:436, "10x Green
  Alert") and ``short and !short[1]`` (§6:437, "10x Red Alert") over
  ``long = DIp > DIm and ADX > 20`` / ``short = DIm > DIp and ADX > 20``
  (§6:421-422, twin defaults DMIlength=14 / ADXThreshold=20). The deck's
  transition semantics govern: a standing color is NOT a trigger (s.79/82 —
  "a chart with 20 green bars already is NOT a buy"); the deck prints both
  red-to-green (s.53, "momentum flips red→green = BUY") and yellow-to-green
  (s.79) long forms, which the alert predicate unifies as ANY entry into
  green. The short mirror's green-to-red inclusion rests on the originals'
  Red Alert predicate alone (the deck prints only yellow→red, s.53/79) —
  narrowing to yellow-only transitions is an operator call (spec.yaml
  OPERATOR-PENDING item 3).
* ``holb_dir`` — "the direction of the arrows from holb and lohb": the
  direction of the MOST RECENT ``HolbLohb`` arrow at or before the bar
  (+1 buy arrow §7:452, -1 sell arrow §7:459, carried forward; NaN before
  the first arrow — no agreement is possible, so the score fails closed to
  0). The carry-forward is PARAMETERLESS: the ruling names a direction, not
  a recency window, and encoding a window would be an invented number —
  the raw ``bars_since_holb_arrow`` counter is exposed so an operator-set
  recency cutoff (spec.yaml OPERATOR-PENDING item 2) can be applied
  downstream without re-encoding. An arrow firing ON the transition bar
  itself counts (the carry-forward includes the current bar).

Confirmation-feature columns (LOCK-034 D2: meta-labeler features only, NEVER
standalone triggers):

* ``pdot`` / ``volume_pct`` — the conviction-dot volume gate: volume >= 50%
  above the PRIOR bar's 20-bar average (§6:427-429 ``pVol = 100 * ((volume
  - aVol[1]) / aVol[1])``; deck s.24/46/52 — "momentum + conviction → hold
  for a greater-than-expected move", s.59-60/64-65).
* ``conviction_dot`` — the study's actually-painted dot: ``pDot and (long
  or short)`` at the canonical ``showVolumeStrengthOnYellow=No`` (§6:431).
* ``yellow_state`` — the NO-GO zone (color == 0; deck s.25/53: no
  directional trade on yellow bars; a veto/confirmation feature — the
  transition trigger already cannot fire ON a yellow bar, since a
  transition bar is by definition green or red).
* ``tenx_color`` / ``tenx_long`` / ``tenx_short`` — the standing bar paint
  (+1/0/-1) and its state booleans (§6:421-422, 439), exposed for the
  meta-labeler and the exit side (first color change = exit, s.53 — see
  spec.yaml exit_policy).
* ``adx`` — raw Wilder ADX(14) (trend-strength magnitude, deck s.31).
* ``holb_arrow`` — the raw eventwise HolbLohb signal in {-1, 0, +1}
  (§7:452/459; buy precedence on the both-fired bar is the twin's
  documented convention).
* ``bars_since_holb_arrow`` — bars since the most recent arrow (0.0 on an
  arrow bar; NaN before the first): the raw counter for the
  OPERATOR-PENDING recency window (never applied here).

Causality: every input series is a sub-part of the truncation-invariant
indicator layer; ``holb_dir`` / ``bars_since_holb_arrow`` are forward-fills
over PAST arrow bars; the transition columns compare each bar to its OWN
past (``shift(1)``); every other transform is elementwise. The composed
``system_score`` is held to the layer-wide truncation-invariance bar by
``tests/sleeves/H2/test_tenx_truncation.py`` (planted-look-ahead self-test
included).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.indicators.tos.holb_lohb import HolbLohb
from optionsr.indicators.tos.ten_x_bars import TenXBars

__all__ = [
    "FEATURE_COLUMNS",
    "bars_since_last",
    "compute_features",
]

# Component columns compute_features returns (besides trade_date). The
# trigger components (into_green / into_red / holb_dir) come first;
# everything after them is confirmation/exit-side surface per the D2 roles
# documented in the module docstring. NO tunable constants exist here: every
# parameter is the operative twins' canonical DAILY default (TenXBars:
# DMIlength=14 / ADXThreshold=20 / volumeAveragingLength=20 /
# volumePercentThreshold=50, §6:414-417 + :427-429; HolbLohb: lookback=21,
# §7:447), reproduced — nothing is LLM-chosen (LOCK-040 D6.1).
FEATURE_COLUMNS: tuple[str, ...] = (
    "into_green",
    "into_red",
    "holb_dir",
    "tenx_color",
    "tenx_long",
    "tenx_short",
    "yellow_state",
    "pdot",
    "conviction_dot",
    "volume_pct",
    "adx",
    "holb_arrow",
    "bars_since_holb_arrow",
)


def bars_since_last(flag: pd.Series) -> pd.Series:
    """Bars since ``flag`` was last 1.0 (0.0 on a flag bar; NaN before the first).

    Causal: a forward-fill of PAST flag positions only — the value at bar
    ``t`` depends on bars ``0..t``. No window constant involved (the ruling
    names an arrow DIRECTION, not a recency window; any cutoff is
    OPERATOR-PENDING and applied downstream, never here). Same helper shape
    as the monster_momo sibling's ``bars_since_mc_buy`` counter.
    """
    n = len(flag)
    positions = pd.Series(
        np.where(flag.astype(float).to_numpy() == 1.0, np.arange(n, dtype=float), np.nan),
        index=flag.index,
    ).ffill()
    out = np.arange(n, dtype=float) - positions.to_numpy()
    return pd.Series(out, index=flag.index, name="bars_since_last")


def compute_features(bars: pd.DataFrame) -> pd.DataFrame:
    """The tenx component columns from one ticker's daily bars.

    ``bars`` is a ``sleeves/_bars.py``-shaped frame (``trade_date`` + OHLCV,
    ascending). Returns a frame with ``trade_date`` plus
    :data:`FEATURE_COLUMNS`, one row per input bar. Empty in, empty out.
    """
    if len(bars) == 0:
        return pd.DataFrame({col: [] for col in ("trade_date", *FEATURE_COLUMNS)})

    df = bars[["open", "high", "low", "close", "volume"]].copy()
    df.index = pd.DatetimeIndex([pd.Timestamp(d) for d in bars["trade_date"]])

    tenx = TenXBars().compute(df).metadata  # canonical DAILY defaults (§6)
    holb = HolbLohb().compute(df)  # canonical DAILY defaults (§7: lookback=21)

    long_state = tenx["long"].astype(float)
    short_state = tenx["short"].astype(float)
    color = tenx["color"].astype(float)

    # The originals' alert predicates (§6:436-437): long and !long[1] /
    # short and !short[1]. The shift(1) fill of 0.0 makes bar 0 a potential
    # transition in principle, but the DMI/ADX warmup NaNs force the first
    # bars neutral (comparisons against NaN are False in the twin), so no
    # first-bar artifact can fire in practice.
    into_green = ((long_state == 1.0) & (long_state.shift(1).fillna(0.0) == 0.0)).astype(float)
    into_red = ((short_state == 1.0) & (short_state.shift(1).fillna(0.0) == 0.0)).astype(float)

    # "The direction of the arrows": the most recent HolbLohb arrow at or
    # before the bar, carried forward (parameterless; NaN before the first).
    arrow = holb.values.astype(float)
    holb_dir = arrow.replace(0.0, np.nan).ffill()

    # The study's actually-painted conviction dot: pDot and (long or short)
    # at the canonical showVolumeStrengthOnYellow=No (§6:431).
    pdot = tenx["pdot"].astype(float)
    conviction_dot = (pdot * ((long_state == 1.0) | (short_state == 1.0)).astype(float)).astype(
        float
    )

    return pd.DataFrame(
        {
            "trade_date": list(bars["trade_date"]),
            "into_green": into_green.to_numpy(),
            "into_red": into_red.to_numpy(),
            "holb_dir": holb_dir.to_numpy(),
            "tenx_color": color.to_numpy(),
            "tenx_long": long_state.to_numpy(),
            "tenx_short": short_state.to_numpy(),
            "yellow_state": (color == 0.0).astype(float).to_numpy(),
            "pdot": pdot.to_numpy(),
            "conviction_dot": conviction_dot.to_numpy(),
            "volume_pct": tenx["volume_pct"].astype(float).to_numpy(),
            "adx": tenx["adx"].astype(float).to_numpy(),
            "holb_arrow": arrow.to_numpy(),
            "bars_since_holb_arrow": bars_since_last((arrow != 0.0).astype(float)).to_numpy(),
        }
    )
