"""RVOL by Time — clean-room rebuild of the Simpler Trading §7 upload (unnamed).

Ground truth: ``docs/indicators/originals/ORIGINALS_simplertrading.md`` §7
("UNNAMED — Cumulative Session Volume vs Same-Time Average") — the verbatim
ThinkScript operator upload — plus its clean-room note, pinned as a build
contract by the PR-Rotation-Instruments Lead prompt
(``optionsr_logs/handoffs/PR-Rotation-Instruments_Lead_prompt.md`` item 7).
Implemented strictly from those texts; no legacy port exists or was read.

Original logic (§7, verbatim core)::

    input referenceTimeEST = 0930;
    input referencePercentage = 100;
    def referenceBar = if SecondsTillTime(referenceTimeEST) == 0
                       or (SecondsFromTime(referenceTimeEST) > 0
                           and SecondsTillTime(referenceTimeEST)[1] > 0) then 1 else 0;
    def CV = if referenceBar == 1 then volume else CV[1] + volume;
    def seriesCount    = fold b = 1 to maxLookBack ... if time[b] == time
                         then seriesCount[b] + 1 else 0;
    def totalCVThisBar = fold c = 1 to maxLookBack ... if time[c] == time
                         then totalCVThisBar[c] + CV else 0;
    def percentOfAve = (100 * Round(CV / ((totalCVThisBar - CV)
                                          / (seriesCount - 1)), 3)) - 100;
    AddLabel(yes, Concat("Intraday Vol% ", percentOfAve),
             if percentOfAve > referencePercentage then yellow else light_gray);
    plot AveCumulativeVolume = ((totalCVThisBar - CV) / (seriesCount - 1));
    plot CumulativeVolume = CV;

The fold recursion walks BACKWARD over prior bars at the same clock time —
backward-looking, causal. ``totalCVThisBar - CV`` subtracts today's own CV out
of the numerator, i.e. **today is strictly excluded from its own average**.
Canonical clean-room form (the §7 clean-room note + the Lead prompt): per-session
cumulative volume anchored at 09:30 ET vs the **expanding mean over PRIOR
sessions only at the same minute-of-day**; the first session of history has no
prior sessions and is NaN — never fabricated.

Constants (LOCK-040 D6.1 — every number traced)
-----------------------------------------------
* ``reference_time_et = 930`` — the script's ``input referenceTimeEST = 0930``.
* ``reference_percentage = 100.0`` — the script's ``input referencePercentage = 100``;
  the gate is STRICT (``percentOfAve > referencePercentage``).
* ``window_sessions = None`` (expanding mean over ALL prior sessions) — the §7
  script's fold is bounded only by the chart-lookback artifact ``maxLookBack``,
  and the clean-room note + Lead prompt pin the expanding form as canonical.
  The layup deck notates a 15-session variant (``$Intraday VolAvg(15,100)``,
  slides s62/84/93 via ``optionsr_logs/memos/TOS_SYSTEM_DECKS_EXTRACTION_2026-08-01.md``),
  available as ``window_sessions=15``. **RULED 2026-08-06 (ratification
  sitting round 3): the LAYUP arming trigger uses the deck-faithful
  ``window_sessions=15``; this module's expanding default stays canonical for
  the §7 indicator itself (Lead prompt pin).**

Documented deviations from the raw script (all display artifacts / causality)
-----------------------------------------------------------------------------
* The script's ``Round(CV/avg, 3)`` is display rounding; the Lead prompt pins
  ``pct_of_ave = 100·CV/avg - 100`` unrounded — implemented unrounded.
* Bars before the 09:30 ET anchor (premarket) are NaN on every sub-part and
  their volume does NOT enter the session's CV: the canonical form is
  "per-session cumulative volume anchored at 09:30 ET" (§7 clean-room note).
  (On an extended-hours chart the raw script would chain premarket volume onto
  the PRIOR day's CV — a chart artifact, not the operative semantics.)
* ``maxLookBack = 8h / aggregation`` is a TOS chart-lookback bound, not a
  parameter of the indicator; the rebuild has no such cap.

Causality
---------
``cum_vol`` at bar ``t`` sums only volumes of bars ``<= t`` in ``t``'s own
session; ``avg_cum_vol_prior`` at ``t`` reads only sessions strictly before
``t``'s session. No centered windows, no full-sample normalization, no forward
indexing — truncation-invariant by construction (enforced by
``tests/indicators/st/test_truncation_invariance.py``).

Volume source (the I:SPX / study-1 MomentumContinuation lesson)
---------------------------------------------------------------
Volume MUST come from a traded instrument (SPY) — index series like I:SPX carry
volume ≡ 0. A volume series with no positive value raises ``ValueError``.

Binding scope guard (PR-Rotation-Instruments Lead prompt, verbatim)
-------------------------------------------------------------------
Study 2 (``ZERO_DTE_CONFLUENCE_STUDY_RESULTS_2026-06-05.md``) FAILED the
MTF-vote hypothesis family 0/320. Therefore:

- These components are **NOT entry signals** and **MUST NOT** be added to any
  study grid, sweep, or trigger table without a fresh operator-approved
  pre-registration.
- Their sanctioned uses are exactly two: (a) **candidate meta-label FEATURES**
  for the upcoming LOCK-017 two-tier study (entry stream fixed elsewhere;
  features declared in that study's own prereg), and (b) **display instruments**
  (dashboard/TOS context).

Sub-parts exposed in ``metadata`` (all numeric ``pd.Series`` aligned to ``df``):

======================  ======================================================
``cum_vol``             CV: per-session cumulative volume, anchored 09:30 ET.
``avg_cum_vol_prior``   Mean CV at the same minute-of-day over PRIOR sessions
                        only (expanding, or rolling ``window_sessions``); NaN
                        when no prior session has that minute.
``pct_of_ave``          ``100·CV/avg_cum_vol_prior - 100`` (the "Intraday Vol%"
                        label; unrounded).
``above_ref``           1.0 where ``pct_of_ave > reference_percentage``
                        (strict), 0.0 otherwise; NaN where ``pct_of_ave`` is
                        NaN (insufficient history is never coerced to "no").
======================  ======================================================

The primary ``values`` series is ``pct_of_ave``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators._base import Indicator, IndicatorResult
from optionsr.indicators.tsp._common import session_id

_ET = "America/New_York"


@dataclass(frozen=True)
class RvolByTimeParams:
    """Parameters for :class:`RvolByTime`.

    Attributes:
        reference_time_et: Session anchor as HHMM in ET — the script's
            ``input referenceTimeEST = 0930``. CV starts at the first bar at or
            after this wall-clock time each session; earlier bars are NaN.
        reference_percentage: The strict ``above_ref`` gate threshold — the
            script's ``input referencePercentage = 100``.
        window_sessions: ``None`` (default) = expanding mean over ALL prior
            sessions at the same minute-of-day (canonical — §7 clean-room note
            + Lead prompt). An ``int`` W = mean over the last W prior sessions
            that have the minute — the layup deck's ``$Intraday VolAvg(15,100)``
            variant is ``window_sessions=15``. The DEFAULT choice for the layup
            twin is OPERATOR-CONFIRM (see module docstring).
    """

    reference_time_et: int = 930
    reference_percentage: float = 100.0
    window_sessions: int | None = None


class RvolByTime(Indicator):
    """Simpler Trading §7 — cumulative session volume vs same-time prior average."""

    name = "RVOL by Time"

    def __init__(self, params: RvolByTimeParams | None = None) -> None:
        self.params = params or RvolByTimeParams()
        w = self.params.window_sessions
        if w is not None and w < 1:
            raise ValueError(f"window_sessions must be a positive int or None; got {w!r}")

    def compute(self, df: pd.DataFrame) -> IndicatorResult:
        self._validate_ohlcv(df)
        if not isinstance(df.index, pd.DatetimeIndex):
            raise TypeError(
                "RvolByTime requires a DatetimeIndex (minute-of-day session "
                "structure); got a non-datetime index."
            )
        p = self.params
        idx = df.index
        volume = df["volume"].astype(float)

        # --- SPY-volume guard (the I:SPX lesson) ---------------------------
        if not (volume.to_numpy() > 0.0).any():
            raise ValueError(
                "RvolByTime requires a traded-instrument volume series (SPY): "
                "the input volume is zero everywhere. Index series (I:SPX) "
                "carry volume == 0 — the study-1 MomentumContinuation lesson."
            )

        # ET wall clock: tz-aware indexes are converted; tz-naive indexes are
        # treated as ET wall clock already (the tsp session convention).
        et = idx.tz_convert(_ET) if idx.tz is not None else idx
        sid = session_id(et)
        minute_of_day = (et.hour * 60 + et.minute).to_numpy(dtype=np.int64)
        ref_minute = (p.reference_time_et // 100) * 60 + (p.reference_time_et % 100)
        in_scope = minute_of_day >= ref_minute

        # One bar per (session, minute) is the §7 contract (1-15 minute chart
        # periods): duplicates would silently corrupt the same-minute average.
        scope_key = sid[in_scope] * 10_000 + minute_of_day[in_scope]
        if pd.Index(scope_key).has_duplicates:
            raise ValueError(
                "RvolByTime found duplicate bars at the same (session, "
                "minute-of-day) — the same-clock average is undefined on "
                "sub-minute or duplicated data."
            )

        # --- CV: per-session cumulative volume anchored at the reference bar
        # (premarket bars are NaN and excluded; groupby-cumsum never resets on
        # NaN, and all NaNs precede the anchor within a session).
        vol_scoped = volume.where(pd.Series(in_scope, index=idx))
        cum_vol = vol_scoped.groupby(sid).cumsum().rename("cum_vol")

        # --- expanding (or rolling) mean over PRIOR sessions at the same
        # minute-of-day. Within a minute-of-day group each session contributes
        # at most one bar, in chronological order, so shift(1) after the
        # trailing mean == "mean over prior sessions only" (today excluded —
        # the script's totalCVThisBar - CV / (seriesCount - 1)).
        if p.window_sessions is None:

            def _prior_mean(s: pd.Series) -> pd.Series:
                return s.expanding(min_periods=1).mean().shift(1)

        else:
            w = p.window_sessions

            def _prior_mean(s: pd.Series) -> pd.Series:
                return s.rolling(w, min_periods=1).mean().shift(1)

        avg_prior = (
            cum_vol.groupby(minute_of_day).transform(_prior_mean).rename("avg_cum_vol_prior")
        )
        # Premarket bars must stay NaN even when a prior in-scope value would
        # otherwise be carried into their minute group.
        avg_prior = avg_prior.where(pd.Series(in_scope, index=idx))

        # --- percentOfAve = 100·CV/avg - 100 (unrounded; the script's
        # Round(,3) is display-only). Zero average -> NaN, never inf.
        pct_of_ave = (100.0 * cum_vol / avg_prior.replace(0.0, np.nan) - 100.0).rename("pct_of_ave")

        # --- above_ref: STRICT `percentOfAve > referencePercentage`; NaN pct
        # stays NaN (insufficient history is never coerced to "no").
        above_ref = pd.Series(
            np.where(
                pct_of_ave.notna(),
                (pct_of_ave > p.reference_percentage).astype(float),
                np.nan,
            ),
            index=idx,
            name="above_ref",
        )

        metadata: dict[str, pd.Series] = {
            "cum_vol": cum_vol,
            "avg_cum_vol_prior": avg_prior,
            "pct_of_ave": pct_of_ave,
            "above_ref": above_ref,
        }

        return IndicatorResult(
            name=self.name,
            values=pct_of_ave,
            metadata=metadata,
            params={
                "reference_time_et": p.reference_time_et,
                "reference_percentage": p.reference_percentage,
                "window_sessions": p.window_sessions,
                "operator_confirm": (
                    "default averaging window: expanding over ALL prior sessions "
                    "(the §7 clean-room note + Lead prompt pin). The layup deck's "
                    "$Intraday VolAvg(15,100) 15-session rolling variant is "
                    "window_sessions=15; which default the layup twin uses is an "
                    "OPERATOR decision, not set here."
                ),
                "causal_deviation": (
                    "premarket bars (before the 09:30 ET anchor) are NaN and "
                    "excluded from CV (canonical anchored form); Round(,3) "
                    "display rounding omitted per the Lead prompt pin"
                ),
            },
        )
