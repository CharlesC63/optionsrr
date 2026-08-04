"""10x Trade Formula (tenx) components (operative-source encoding, 2026-08-02;
third-bar re-encode 2026-08-04).

The components below encode the operator's RULING 2 (2026-08-02, verbatim —
PROGRESS SESSION-26 addendum 11): "for 10x the triggers are the green bars
for long and red bars for short and the direction of the arrows from holb
and lohb." — as AMENDED by the RULING AMENDMENT (2026-08-04, verbatim —
PROGRESS SESSION-26 addendum 17 item 8): "I need to upload holb and lohb
arrows. also it should trigger with the third green or third red bar." The
bar-count convention was ruled with it: the TRANSITION BAR is new-color bar
#1, so the trigger fires on the 3rd consecutive green bar (long) / 3rd
consecutive red bar (short). Implemented plainly, NOT tuned against backtest
results (the prereg discipline; the gate decides whether the deck's edge
claims survive). Every constant traces to an operative source, the deck, the
extraction memo, a cited existing repo value, or the operator's own ruling —
nothing is LLM-chosen (LOCK-040 D6.1).

OPERATIVE SOURCES (provenance hierarchy): the in-repo verbatim ThinkScript —
``docs/indicators/originals/ORIGINALS_thinkscript.md`` §6 ("10x Bar", lines
410-442) and §7 ("HOLB LOHB V2", lines 444-471) — OUTRANKS slide prose
wherever they conflict (the true_momentum precedent). The operator's
2026-08-04 in-session arrows upload is byte-identical (modulo blank lines)
to the pinned §7 block (lookback=21, NO signalWindow), CONFIRMING the arrow
gate as-built. Deck: "10x Trade Formula Slides.pdf" (sha256
``9b84289626b07f040dfeb710979c2250c43166ec08c6be926d2c2d107a0580aa``, class
2017-08-26, 133 slides); extraction memo
``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md`` §2.3 (its
features-only role proposal is SUPERSEDED by the ruling). The run length 3
and the transition-bar = #1 convention are OPERATOR-SOURCED (the 2026-08-04
amendment) — see :data:`TRIGGER_RUN_LENGTH`.

Trigger components (all consumed by ``primary_model.compose_score``):

* ``third_green`` / ``third_red`` — THE TRIGGER EVENTS (2026-08-04
  amendment): the 3rd consecutive green / red bar of a color streak, i.e.
  ``green_run == 3`` / ``red_run == 3`` over the consecutive-run counters
  below. Conventions the code cannot show by itself (both are
  OPERATOR-CONFIRM pendings, spec.yaml items 11-12): a streak is broken by
  ANY non-matching bar — yellow or the opposite color alike (the twin's
  paint is an exhaustive three-state {-1, 0, +1}, never NaN, so the counter
  needs no NaN rule); and the trigger is ONE-SHOT at exactly bar #3 — the
  count is monotone within a run, so ``== 3`` selects at most one bar per
  run, and bars 4+ are standing color, which is never a trigger (s.79/82).
  A run that dies at length 2 never fires.
* ``green_run`` / ``red_run`` — the consecutive-run counters over the §6
  color states (0 on any non-matching bar; 1 on streak bar #1 == the
  transition bar; +1 per sustained bar). Exposed raw for the meta-labeler
  and for the streak conventions above to be auditable downstream.
* ``into_green`` / ``into_red`` — the 10x color TRANSITION markers, the
  originals' own alert predicates ``long and !long[1]`` (§6:436, "10x Green
  Alert") and ``short and !short[1]`` (§6:437, "10x Red Alert") over
  ``long = DIp > DIm and ADX > 20`` / ``short = DIm > DIp and ADX > 20``
  (§6:421-422, twin defaults DMIlength=14 / ADXThreshold=20). Under the
  2026-08-04 amendment these mark STREAK BAR #1 (the trigger fired here
  under the superseded first-transition encoding; they are retained as
  confirmation/documentation surface — equal to ``green_run == 1`` /
  ``red_run == 1`` wherever the state is set). The deck prints both
  red-to-green (s.53) and yellow-to-green (s.79) long forms, which the
  alert predicate unifies as ANY entry into green; the short mirror's
  green-to-red inclusion rests on the originals' Red Alert predicate alone
  — narrowing to yellow-only transitions is an operator call (spec.yaml
  OPERATOR-PENDING item 3, which now defines what STARTS a streak).
* ``holb_dir`` — "the direction of the arrows from holb and lohb": the
  direction of the MOST RECENT ``HolbLohb`` arrow at or before the bar
  (+1 buy arrow §7:452, -1 sell arrow §7:459, carried forward; NaN before
  the first arrow — no agreement is possible, so the score fails closed to
  0). The carry-forward is PARAMETERLESS: the ruling names a direction, not
  a recency window, and encoding a window would be an invented number —
  the raw ``bars_since_holb_arrow`` counter is exposed so an operator-set
  recency cutoff (spec.yaml OPERATOR-PENDING item 2) can be applied
  downstream without re-encoding. The gate is evaluated AT the trigger bar
  (bar #3): the carry-forward's most-recent-arrow-at-or-before convention
  transfers verbatim, so an arrow firing on streak bar #1 or #2 — or on
  bar #3 itself — counts.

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
past (``shift(1)``); the run counters are grouped cumulative counts over
bars ``0..t`` only; every other transform is elementwise. The composed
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
    "TRIGGER_RUN_LENGTH",
    "bars_since_last",
    "compute_features",
    "consecutive_run",
]

# The trigger's consecutive-bar run length: OPERATOR-SOURCED, not a study
# default and not LLM-chosen (LOCK-040 D6.1). RULING AMENDMENT 2026-08-04
# (verbatim — PROGRESS SESSION-26 addendum 17 item 8): "...it should trigger
# with the third green or third red bar", with the bar-count convention
# ruled as TRANSITION BAR = new-color bar #1. The count is monotone within a
# run, so `== TRIGGER_RUN_LENGTH` fires exactly once per 3+ run (one-shot;
# spec.yaml OPERATOR-PENDING item 12).
TRIGGER_RUN_LENGTH = 3.0

# Component columns compute_features returns (besides trade_date). The
# trigger components (third_green / third_red / holb_dir) come first, then
# the streak surface (run counters + the streak-#1 transition markers);
# everything after them is confirmation/exit-side surface per the D2 roles
# documented in the module docstring. The ONLY sleeve-level constant is the
# operator-ruled TRIGGER_RUN_LENGTH above; every other parameter is the
# operative twins' canonical DAILY default (TenXBars: DMIlength=14 /
# ADXThreshold=20 / volumeAveragingLength=20 / volumePercentThreshold=50,
# §6:414-417 + :427-429; HolbLohb: lookback=21, §7:447), reproduced —
# nothing is LLM-chosen (LOCK-040 D6.1).
FEATURE_COLUMNS: tuple[str, ...] = (
    "third_green",
    "third_red",
    "holb_dir",
    "green_run",
    "red_run",
    "into_green",
    "into_red",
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


def consecutive_run(state: pd.Series) -> pd.Series:
    """Consecutive-bar run length of ``state == 1.0`` (0.0 on any other bar).

    The streak counter under the 2026-08-04 ruling amendment's bar-count
    convention: ANY non-matching bar resets the count to 0 (for a color
    state that means yellow or the opposite color alike — the twin's paint
    is an exhaustive three-state, never NaN), and the count restarts at 1
    only on a fresh transition bar (streak bar #1 == the §6:436-437 alert
    bar). Causal: a grouped cumulative count over bars ``0..t`` only.
    """
    s = state.astype(float) == 1.0
    run = s.groupby((~s).cumsum()).cumsum().astype(float)
    return pd.Series(run.to_numpy(), index=state.index, name="consecutive_run")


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
    # short and !short[1] — under the 2026-08-04 amendment these mark
    # STREAK BAR #1, retained as confirmation/documentation surface. The
    # shift(1) fill of 0.0 makes bar 0 a potential transition in principle,
    # but the DMI/ADX warmup NaNs force the first bars neutral (comparisons
    # against NaN are False in the twin), so no first-bar artifact can fire
    # in practice.
    into_green = ((long_state == 1.0) & (long_state.shift(1).fillna(0.0) == 0.0)).astype(float)
    into_red = ((short_state == 1.0) & (short_state.shift(1).fillna(0.0) == 0.0)).astype(float)

    # THE TRIGGER EVENTS (RULING AMENDMENT 2026-08-04): the 3rd consecutive
    # green / red bar (transition = #1). The counters reset on ANY
    # non-matching bar and never see NaN (warmup bars are yellow in the
    # twin, holding the count at 0 — no first-bar artifact here either).
    green_run = consecutive_run(long_state)
    red_run = consecutive_run(short_state)
    third_green = (green_run == TRIGGER_RUN_LENGTH).astype(float)
    third_red = (red_run == TRIGGER_RUN_LENGTH).astype(float)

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
            "third_green": third_green.to_numpy(),
            "third_red": third_red.to_numpy(),
            "holb_dir": holb_dir.to_numpy(),
            "green_run": green_run.to_numpy(),
            "red_run": red_run.to_numpy(),
            "into_green": into_green.to_numpy(),
            "into_red": into_red.to_numpy(),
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
