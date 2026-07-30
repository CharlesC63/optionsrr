"""Type-II (power) harness for the LOCK-027 delta-1 OOS gate leg.

``optionsr.agents.research.falsification_audit`` measures the gate's **Type-I**
error: it runs the pipeline's own selection + gate machinery over five seeded
synthetic NULL environments (``NULL_ENVIRONMENT_NAMES`` in that module, with a
Bonferroni ``alpha_fw = nominal_alpha / K`` at ``K = 5``). This module measures
the converse — **Type II** — by running the REAL gate against synthetic
strategies of KNOWN true Sharpe and reporting, at each operating ``n_study``,
the minimum true Sharpe the gate can actually detect.

Requirement source: the DRAFT LOCK-027 amendment 001 D3.1 — *"A power harness
SHALL exist that runs the REAL gate against synthetic strategies of KNOWN true
Sharpe, and reports the minimum detectable true Sharpe at each operating
``n_study``."*

# ---- WHAT THIS MEASURES, PRECISELY ----

**It drives the delta-1 OOS leg only.** Every draw calls
:func:`optionsr.lib.afml.gates.delta1_oos_verdict`. It does NOT call
``stage_b_gate`` and does NOT call ``optionsr.agents.research.gate.evaluate_gate``,
so no number produced here describes the discovery leg or the AND of the two.

That is the leg worth measuring because LOCK-051 D3 established it as the
binding one — ``optionsr_logs/decisions/LOCK-051_IND10_indicator_discovery_charter.md:134``:
"Because the disjoint OOS window is roughly one year while the discovery window
is roughly nine, the OOS leg is the binding constraint by an order of
magnitude". Its dated snapshot (same file, line 168-169) puts the OOS ceiling at
N <= 3 against the discovery leg's N <= 340.

**``binom_p`` is held at a passing value.** ``gates.delta1_oos_verdict`` reads
``crit_binom = bool(np.isfinite(binom_p) and binom_p < BINOM_ALPHA)`` — the
argument is a p-value that Stage-A computed, not a null success probability. The
harness supplies :data:`DEFAULT_BINOM_P` (1e-6, passing) so the measurement
isolates the power/economics/DSR legs. Because a passing ``binom_p`` can only
raise the advance rate, both the reported power AND the reported false-positive
rate are UPPER bounds on what the full OOS leg would deliver with an honestly
computed binomial.

**The null column is Gaussian only.** ``true_sharpe=0.0`` draws from the same
distribution as the ``white_noise_returns`` environment of
``falsification_audit`` (iid Gaussian, its default ``sigma=0.01``) and nothing
else — same distribution, not the same RNG stream. The regime-switching,
bid-ask-bounce, factor-null and GARCH(1,1) environments are that module's
business; this one does not replicate them.

**``FPR@0`` is a PER-CANDIDATE advance rate.** The column is
``power_at(0.0, ...)``, i.e. the fraction of draws on which the gate advances
ONE candidate whose true Sharpe is zero. It is NOT a family-wise or
selection-adjusted rate: nothing in it divides by, or otherwise accounts for,
how many candidates the pipeline screens. ``n_trials`` enters only where the
gate itself uses it — the DSR deflation and the minBTL floor — and does not
convert this column into a family-wise figure. It is therefore not comparable
to ``falsification_audit``'s Bonferroni ``alpha_fw = nominal_alpha / K``, which
IS an explicit family-wise adjustment over that module's ``K = 5``
environments.

**``MDS@power`` can OVERSTATE the true minimum.**
:func:`minimum_detectable_sharpe` bisects and returns the UPPER bracket
endpoint ``hi``, a Sharpe it has OBSERVED to reach ``target_power``. The loop
stops once ``hi - lo <= tol`` (default ``0.05``) with ``power_at(lo)`` still
below target, so the true crossing lies in ``(lo, hi]`` and the reported number
is an upper bound on it, never a lower one. Read it as "this Sharpe is detected
at the target power, and nothing more than ``tol`` below it is known to be".

# ---- D1 (STAGED LOCK-027 amendment 001) ----

``gates.delta1_oos_verdict`` now computes its Sharpe and DSR on the
CALENDAR-DAY-AGGREGATED net-P&L series, Newey-West-annualized at bandwidth
``L = 2 * H_max``. This harness drives that gate, so:

* it forwards ``h_max`` (default ``None`` -> the gate's own
  :data:`~optionsr.lib.afml.gates.DEFAULT_H_MAX_TRADING_DAYS`, which is the
  operating point every campaign that declares none actually runs at), and
  publishes ``H_max`` / ``L`` / the trade-date count on every table;
* its synthetic events are ~1.46 calendar days apart at the default geometries,
  so each is its own trade date and the aggregation is a cardinality no-op here.
  :func:`distinct_trade_dates` computes the count exactly rather than assuming
  it, and :func:`binding_leg` reads it, because D1.4 extended the
  ``STAGE_A_MIN_EVENTS`` minimum-observations precondition to trade dates.

D1's measured effect on this module's own default table, run BEFORE (origin/main
``bcdd5f5``) and AFTER on the same seed: the 1-year and 2-year blocks are
unchanged to within one draw in 200; the 3-year N=1 row moves pow@1.5
0.780 -> 0.790; the 4-year N=1 row moves pow@1.5 0.860 -> 0.885, FPR@0
0.015 -> 0.025 and MDS 1.41 -> 1.38. The harness's null is iid by construction,
so there is no concurrency here for D1 to remove and the residual drift is the
extra estimation noise of a Bartlett LRV at ``L = 42``. Declaring ``--h-max 5``
puts the 4-year row back at 0.865 / 0.015.

# ---- STAGED LOCK-027 amendment 003 (the DSR leg on the same HAC basis) ----

``delta1_oos_verdict`` now forwards ``hac_lag = L`` into ``deflated_sharpe``,
so the DSR standardizes by the same Bartlett long-run variance the Sharpe leg
annualizes by. Measured effect on this module's own default table (BEFORE =
main ``305a382``, AFTER = the amendment-003 branch, same seed 20260727, 200
draws): the 1-year N=1 row moves FPR@0 0.045 -> 0.060, pow@1.5 0.420 -> 0.510
and MDS 2.53 -> 2.28; power rises at every economics-bound (span, N) cell
(e.g. 2y N=2 pow@1.5 0.465 -> 0.545) while FPR@0 drifts 0-3 draws. Both
directions are the DSR's ``observed_sr`` denominator switching to a Bartlett
LRV at ``L = 42`` on an iid series: a noisier null estimate (fatter tail) that
is also smaller on signal draws — the pre-003 DSR at the default bandwidth was
needlessly conservative against genuine iid edges. The four-year N=1
acceptance row (0.885 / 0.025) is unchanged to the golden tolerance, and the
``--cliff`` probe is byte-identical (a calendar refusal reads no return
series).

# ---- WHY A ROW CAN HAVE NO ANSWER ----

``gates.delta1_oos_verdict`` sets ``underpowered = bool(n < STAGE_A_MIN_EVENTS
or n_trade_dates < STAGE_A_MIN_EVENTS or n < min_btl_events)``, with
``min_btl_events = false_strategy_min_backtest_length(n_trials=..., target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=epy)``.
With ``epy = events_per_year(event_times)`` and evenly-spaced events over
``span_years`` this is ``epy == n / span_years`` exactly (``n >= 2``, so
``events_per_year``'s degenerate-span fallback is not taken), and the last
disjunct becomes ``n < minBTL_years(N) * n / span_years``, i.e.
``span_years < minBTL_years(N)`` — a condition on the CALENDAR ONLY. No
property of the return series appears in it. D1 did NOT change this: it changes
the Sharpe/DSR statistic, never the minBTL precondition. :func:`binding_leg`
tests the two count disjuncts first, so the reduction is only ever applied at
``n >= 30`` and ``n_trade_dates >= 30``.

So when it fires the verdict is ``UNDERPOWERED`` for every possible return
series, and the minimum detectable Sharpe is genuinely undefined.
:func:`minimum_detectable_sharpe` returns ``None`` there rather than a finite
number, and :func:`binding_leg` names which disjunct fired.

# ---- REPRODUCED AGAINST THE REAL GATE ----

Regenerate with::

    python -m optionsr.lib.afml.power --cliff --n-events 250 --span-years 1.0 \
        --n-draws 400 --n-trials 1 2 3 4 5 7

which printed, at true annualized Sharpe 10.0 and seed 20260727 (re-run under
D1; the tally is IDENTICAL to the pre-D1 one, because this cliff is a calendar
refusal and D1 touches no calendar input)::

    CLIFF PROBE — true annualized Sharpe 10.0, n_events=250, span_years=1.0000, n_draws=400, seed=20260727, H_max=21, L=42
        N  minBTL_y  SURVIVE  UNDERPOWERED  FAIL
        1    0.0000      400             0     0
        2    0.2701      400             0     0
        3    0.7273      400             0     0
        4    1.1070        0           400     0
        5    1.4223        0           400     0
        7    1.9231        0           400     0

The step sits between 3 and 4 because ``min_btl_years(4) == 1.1070`` exceeds the
one-year span while ``min_btl_years(3) == 0.7273`` does not. Both scalars are
pinned in ``tests/afml/test_power.py``.

# ---- DETERMINISM ----

Every draw comes from ``numpy.random.default_rng(seed)``. The standardized
matrix is NOT cached and NOT hoisted: :func:`_standard_draws` is re-entered for
every candidate ``true_sharpe``, and each call regenerates the same matrix from
the same seed. Instrumented, ``power_table((1,), n_events=1001, span_years=4.0,
n_draws=200)`` calls it 12 times with the identical arguments
``(200, 1001, 20260727)`` every time. Common random numbers therefore hold as a
statistical property — the ``Z`` really is the same across candidate Sharpes —
while costing a redraw per candidate. So the same ``(seed, n_draws, n_events)``
gives the same table byte for byte and the power curve is monotone in
``true_sharpe``.

No gate constant is defined here. ``SHIP_SHARPE_MIN`` and
``STAGE_A_MIN_EVENTS`` are imported from ``optionsr.lib.afml.gates``; the
remaining ship-rule thresholds are never named, only exercised through
``delta1_oos_verdict``. LOCK-027 §7's binding rule is that "no module outside
``lib/afml/`` may hand-roll an advancement/screen verdict"
(``optionsr_logs/decisions/LOCK-027_validation_recalibration.md:156``) — this
module hand-rolls none, inside or outside. It MEASURES the gate; it never
changes it.
"""

from __future__ import annotations

import argparse
import datetime as dt
import math
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from optionsr.lib.afml.gates import (
    DEFAULT_H_MAX_TRADING_DAYS,
    SHIP_SHARPE_MIN,
    STAGE_A_MIN_EVENTS,
    Delta1Verdict,
    delta1_oos_verdict,
    events_per_year,
    resolve_hac_bandwidth,
)
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length
from optionsr.lib.afml.research_windows import load_oos_span_days

__all__ = [
    "ANCHOR_EVENT_TIME",
    "BINDING_ECONOMICS",
    "BINDING_LEGS",
    "BINDING_MIN_EVENTS",
    "BINDING_MINBTL",
    "DEFAULT_BINOM_P",
    "DEFAULT_EVENT_SIGMA",
    "DEFAULT_MAX_SHARPE",
    "DEFAULT_N_DRAWS",
    "DEFAULT_REF_SHARPE",
    "DEFAULT_SEED",
    "DEFAULT_TARGET_POWER",
    "LEGEND_LINES",
    "LIVE_OOS_SPAN_DAYS",
    "LIVE_OOS_SPAN_YEARS",
    "PowerRow",
    "binding_leg",
    "distinct_trade_dates",
    "format_power_table",
    "main",
    "max_configurations",
    "min_btl_years",
    "minimum_detectable_sharpe",
    "power_at",
    "power_table",
    "synthetic_event_times",
    "verdict_counts",
]

_FloatArray = npt.NDArray[np.float64]

#: Arbitrary fixed epoch for synthetic event series. Only differences matter —
#: ``gates.events_per_year`` uses ``max - min``.
ANCHOR_EVENT_TIME = dt.datetime(2020, 1, 1)

#: Days per year used by ``gates.events_per_year`` (its 365.25 divisor).
_DAYS_PER_YEAR = 365.25

#: A PASSING Stage-A p-value. See the module docstring: ``binom_p`` is a
#: p-value, not a null probability, and 0.5 would fail every draw.
DEFAULT_BINOM_P = 1e-6

#: Per-event return scale. The delta-1 leg is scale-free (every statistic it
#: reads is a ratio of moments), so this changes nothing about the verdicts; it
#: matches ``falsification_audit.white_noise_returns``'s default so the two
#: harnesses draw from the same null.
DEFAULT_EVENT_SIGMA = 0.01

DEFAULT_N_DRAWS = 200
DEFAULT_SEED = 20260727
DEFAULT_TARGET_POWER = 0.80

#: The true Sharpe named by the draft amendment's acceptance criterion 1.
DEFAULT_REF_SHARPE = 1.5

#: Upper end of the bisection bracket for :func:`minimum_detectable_sharpe`.
DEFAULT_MAX_SHARPE = 8.0

BINDING_MIN_EVENTS = "STAGE_A_MIN_EVENTS"
BINDING_MINBTL = "minBTL"
BINDING_ECONOMICS = "economics"
BINDING_LEGS: tuple[str, str, str] = (
    BINDING_MIN_EVENTS,
    BINDING_MINBTL,
    BINDING_ECONOMICS,
)


# --- minBTL in calendar years ------------------------------------------------


def min_btl_years(n_trials: int) -> float:
    """minBTL for ``n_trials`` expressed in YEARS at the ship-rule target.

    Thin wrapper over
    :func:`optionsr.lib.afml.minbtl.false_strategy_min_backtest_length` with
    ``target_annual_sharpe=SHIP_SHARPE_MIN`` (imported from ``gates``) and
    ``periods_per_year=1.0``, so the returned periods ARE years. This is the
    same scalar the gate computes for ``min_btl_events``, just not yet multiplied
    by the cell's events-per-year.

    Args:
        n_trials: Number of configurations charged to the leg (``N >= 1``).

    Returns:
        minBTL in years. ``0.0`` at ``n_trials == 1`` (``minbtl.py:139-141``
        short-circuits the single-trial case: no selection, no floor).

    Raises:
        ValueError: propagated from ``false_strategy_min_backtest_length``
            when ``n_trials < 1``.
    """
    return float(
        false_strategy_min_backtest_length(
            n_trials=int(n_trials),
            target_annual_sharpe=SHIP_SHARPE_MIN,
            periods_per_year=1.0,
        )
    )


def max_configurations(span_years: float, *, search_ceiling: int = 10_000_000) -> int:
    """``N_max`` — the largest configuration count whose minBTL fits the span.

    Implements the LOCK-051 D3 budget rule verbatim
    (``optionsr_logs/decisions/LOCK-051_IND10_indicator_discovery_charter.md:154``)::

        N_max = max { N : minBTL_years(N) <= span_years(OOS event series) }

    That LOCK requires every IND-10 packet to publish this recomputed for both
    legs and to label which one binds (same file, line 159-160); it is a
    derived quantity, never a constant.

    Args:
        span_years: Calendar span of the leg's event series, in years.
        search_ceiling: Largest ``N`` the search will consider. Guards against
            an unbounded doubling loop on an absurd span.

    Returns:
        The largest ``N >= 1`` satisfying the rule. Always at least 1, because
        ``min_btl_years(1) == 0.0``.

    Raises:
        ValueError: if ``span_years`` is negative or not finite, or if the span
            is so long that ``search_ceiling`` itself still fits (the answer
            would be a search artefact rather than the real ceiling).
    """
    span = float(span_years)
    if not math.isfinite(span) or span < 0.0:
        raise ValueError(f"span_years must be finite and >= 0, got {span_years!r}")
    if search_ceiling < 2:
        raise ValueError(f"search_ceiling must be >= 2, got {search_ceiling!r}")

    lo = 1  # min_btl_years(1) == 0.0, so N=1 fits every non-negative span.
    hi = 2
    while hi <= search_ceiling and min_btl_years(hi) <= span:
        lo, hi = hi, hi * 2
    if lo >= search_ceiling or (hi > search_ceiling and min_btl_years(search_ceiling) <= span):
        raise ValueError(
            f"span_years={span!r} admits N >= search_ceiling={search_ceiling}; "
            "raise search_ceiling if this span is real."
        )
    hi = min(hi, search_ceiling)
    # Invariant: min_btl_years(lo) <= span < min_btl_years(hi).
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if min_btl_years(mid) <= span:
            lo = mid
        else:
            hi = mid
    return lo


# --- synthetic strategies ----------------------------------------------------


def synthetic_event_times(n_events: int, span_years: float) -> list[dt.datetime]:
    """``n_events`` timestamps spread evenly over ``span_years`` calendar years.

    Even spacing makes ``gates.events_per_year`` return exactly
    ``n_events / span_years`` (it divides the first-to-last span by 365.25 —
    inside ``gates.events_per_year`` — and the generator uses the same 365.25), which is
    what lets :func:`binding_leg` reduce the minBTL disjunct to a
    calendar-only test. ``tests/afml/test_power.py`` pins that identity
    against the real ``events_per_year``.

    Args:
        n_events: Number of timestamps (``>= 1``).
        span_years: First-to-last span in years (``> 0``).

    Returns:
        A list of ``n_events`` ``datetime`` objects, ascending, starting at
        :data:`ANCHOR_EVENT_TIME`.

    Raises:
        ValueError: if ``n_events < 1`` or ``span_years <= 0``.
    """
    n = int(n_events)
    span = float(span_years)
    if n < 1:
        raise ValueError(f"n_events must be >= 1, got {n_events!r}")
    if not math.isfinite(span) or span <= 0.0:
        raise ValueError(f"span_years must be finite and > 0, got {span_years!r}")
    total_seconds = span * _DAYS_PER_YEAR * 86400.0
    offsets = np.linspace(0.0, total_seconds, n)
    return [ANCHOR_EVENT_TIME + dt.timedelta(seconds=float(s)) for s in offsets]


def _standard_draws(n_draws: int, n_events: int, seed: int) -> _FloatArray:
    """``(n_draws, n_events)`` iid standard normals from ``default_rng(seed)``.

    Not cached: every candidate ``true_sharpe`` in a call re-enters this
    function and REGENERATES the matrix from the same seed, so the matrix is
    identical across candidates rather than literally shared. Common random
    numbers hold as a statistical property regardless — the returns for Sharpe
    ``s`` are ``mu(s) + sigma * Z`` over the same ``Z``, a pure location shift,
    so each draw's sample standard deviation and therefore its annualization
    factor are identical across ``s`` while its mean is strictly increasing in
    ``s``.
    """
    if n_draws < 1:
        raise ValueError(f"n_draws must be >= 1, got {n_draws!r}")
    rng = np.random.default_rng(int(seed))
    return np.asarray(rng.standard_normal((int(n_draws), int(n_events))), dtype=np.float64)


def _per_event_mean(true_sharpe: float, *, n_events: int, span_years: float, sigma: float) -> float:
    """Per-event mean giving an ANNUALIZED true Sharpe of ``true_sharpe``.

    The POPULATION annualized Sharpe of an iid series with per-event mean ``mu``
    and standard deviation ``sigma`` observed ``epy`` times a year is
    ``mu / sigma * sqrt(epy)``, so ``mu = true_sharpe / sqrt(epy) * sigma``
    delivers exactly ``true_sharpe``.

    D1 does not change what this function has to compute. Under D1 the gate's
    ESTIMATOR is ``sqrt(trade_dates_per_year) * mean(daily) / sqrt(LRV)`` rather
    than ``mean/std * sqrt(epy)``, but both estimate the same population
    quantity: this harness's generator is iid with one event per trade date, so
    ``LRV`` estimates ``sigma^2`` and ``trade_dates_per_year`` estimates ``epy``.
    The x-axis of every table in this module is therefore still TRUE annualized
    Sharpe, unchanged in meaning.
    """
    epy = float(n_events) / float(span_years)
    return float(true_sharpe) / math.sqrt(epy) * float(sigma)


# --- which leg blocks --------------------------------------------------------


def distinct_trade_dates(n_events: int, span_years: float) -> int:
    """Number of distinct CALENDAR DATES :func:`synthetic_event_times` produces.

    D1.1 aggregates the gate's P&L series by trade date, so the trade-date count
    — not the event count — is what the ``STAGE_A_MIN_EVENTS``
    minimum-observations precondition now reads (D1.4). This computes it
    EXACTLY, from the harness's own generator, rather than assuming one event
    per date.
    """
    return len({t.date() for t in synthetic_event_times(n_events, span_years)})


def binding_leg(*, n_events: int, n_trials: int, span_years: float) -> str:
    """Which leg of ``delta1_oos_verdict`` decides this operating point.

    The gate's structural refusal is
    ``underpowered = bool(n < STAGE_A_MIN_EVENTS or n_trade_dates <
    STAGE_A_MIN_EVENTS or n < min_btl_events)``. No disjunct reads the return
    series, so all three are decidable from ``(n_events, n_trials,
    span_years)`` alone given this module's own event-time generator; whichever
    fires makes the verdict ``UNDERPOWERED`` for every possible strategy.

    Returns:
        * :data:`BINDING_MIN_EVENTS` — ``n_events < STAGE_A_MIN_EVENTS`` OR
          (D1.4) fewer than ``STAGE_A_MIN_EVENTS`` distinct trade dates.
          Checked first, matching the ``or`` short-circuit order in the gate.
        * :data:`BINDING_MINBTL` — ``span_years < min_btl_years(n_trials)``,
          the calendar-only reduction of ``n < min_btl_events``. UNCHANGED by
          D1: the minBTL precondition still reads the per-event series.
        * :data:`BINDING_ECONOMICS` — no structural leg fires, so the verdict is
          decided by ``crit_binom and crit_delta1`` (mean > 0, HAC-annualized
          Sharpe > SHIP_SHARPE_MIN, DSR > SHIP_DSR_MIN, plus the supplied
          binomial p-value).
    """
    if int(n_events) < STAGE_A_MIN_EVENTS:
        return BINDING_MIN_EVENTS
    if distinct_trade_dates(int(n_events), float(span_years)) < STAGE_A_MIN_EVENTS:
        return BINDING_MIN_EVENTS
    if float(span_years) < min_btl_years(int(n_trials)):
        return BINDING_MINBTL
    return BINDING_ECONOMICS


# --- Monte Carlo against the real gate ---------------------------------------


def verdict_counts(
    true_sharpe: float,
    *,
    n_events: int,
    n_trials: int,
    span_years: float,
    n_draws: int = DEFAULT_N_DRAWS,
    seed: int = DEFAULT_SEED,
    binom_p: float = DEFAULT_BINOM_P,
    event_sigma: float = DEFAULT_EVENT_SIGMA,
    h_max: int | None = None,
) -> dict[str, int]:
    """Tally ``delta1_oos_verdict`` verdicts over ``n_draws`` synthetic draws.

    Each draw is ``n_events`` iid Gaussian per-event returns whose TRUE
    annualized Sharpe is ``true_sharpe``, timestamped by
    :func:`synthetic_event_times`, handed to the REAL
    :func:`optionsr.lib.afml.gates.delta1_oos_verdict`.

    ``h_max`` is the pre-registered maximum holding horizon the gate uses to set
    its Newey-West bandwidth (D1.3). ``None`` -> the gate's own published
    default, which is the operating point every campaign that declares none
    actually runs at.

    Returns:
        A dict keyed by verdict string. Keys ``"SURVIVE"``, ``"FAIL"`` and
        ``"UNDERPOWERED"`` are always present (zero when unobserved) so callers
        need no ``.get`` defaults.
    """
    event_times = synthetic_event_times(n_events, span_years)
    draws = _standard_draws(n_draws, n_events, seed)
    mu = _per_event_mean(true_sharpe, n_events=n_events, span_years=span_years, sigma=event_sigma)
    counts: Counter[str] = Counter({"SURVIVE": 0, "FAIL": 0, "UNDERPOWERED": 0})
    for row in draws:
        verdict: Delta1Verdict = delta1_oos_verdict(
            net_stopfill=mu + float(event_sigma) * row,
            binom_p=float(binom_p),
            event_times=event_times,
            n_trials=int(n_trials),
            h_max=h_max,
        )
        counts[verdict.verdict] += 1
    return dict(counts)


def power_at(
    true_sharpe: float,
    *,
    n_events: int,
    n_trials: int,
    span_years: float,
    n_draws: int = DEFAULT_N_DRAWS,
    seed: int = DEFAULT_SEED,
    binom_p: float = DEFAULT_BINOM_P,
    event_sigma: float = DEFAULT_EVENT_SIGMA,
    h_max: int | None = None,
) -> float:
    """Fraction of draws the REAL gate advances at a KNOWN true Sharpe.

    "Advances" means ``Delta1Verdict.verdict == "SURVIVE"``. ``UNDERPOWERED`` is
    not an advance — ``gate.py`` requires ``delta1.verdict == "SURVIVE"``
    (quoted at ``LOCK-051_IND10_indicator_discovery_charter.md:116``).

    At ``true_sharpe=0.0`` this is the false-positive rate against the iid
    Gaussian null, conditional on the supplied ``binom_p`` passing.

    Deterministic: same ``(seed, n_draws, n_events)`` gives the same value.
    """
    counts = verdict_counts(
        true_sharpe,
        n_events=n_events,
        n_trials=n_trials,
        span_years=span_years,
        n_draws=n_draws,
        seed=seed,
        binom_p=binom_p,
        event_sigma=event_sigma,
        h_max=h_max,
    )
    return counts["SURVIVE"] / float(n_draws)


def minimum_detectable_sharpe(
    *,
    n_events: int,
    n_trials: int,
    span_years: float,
    target_power: float = DEFAULT_TARGET_POWER,
    n_draws: int = DEFAULT_N_DRAWS,
    seed: int = DEFAULT_SEED,
    binom_p: float = DEFAULT_BINOM_P,
    event_sigma: float = DEFAULT_EVENT_SIGMA,
    max_sharpe: float = DEFAULT_MAX_SHARPE,
    tol: float = 0.05,
    h_max: int | None = None,
) -> float | None:
    """Smallest true annualized Sharpe the gate advances at ``target_power``.

    Bisects :func:`power_at` on ``[0, max_sharpe]`` under common random
    numbers and returns the upper bracket endpoint — a value the harness has
    OBSERVED to reach ``target_power``, never an interpolation.

    Because it is the UPPER endpoint, it can OVERSTATE the true minimum. The
    loop exits with ``power_at(lo) < target_power <= power_at(hi)`` and
    ``hi - lo <= tol``, so the crossing lies in ``(lo, hi]`` and the returned
    ``hi`` is at most ``tol`` above it. ``tol`` defaults to ``0.05``; enlarging
    it enlarges the overstatement one-for-one, which is why
    ``tests/afml/test_power.py`` pins minimality against a hardcoded ``0.10``
    margin rather than against ``tol`` itself.

    Returns:
        The minimum detectable Sharpe, or ``None`` when no true Sharpe reaches
        ``target_power``. ``None`` has two distinct causes and both are honest
        answers rather than failures:

        * a structural leg binds (:func:`binding_leg` is not
          :data:`BINDING_ECONOMICS`), so EVERY strategy is ``UNDERPOWERED``
          regardless of its Sharpe. This is the ``n_trials >= 4`` on a
          one-year window case, and it is checked without spending a draw;
        * ``power_at(max_sharpe)`` is still below ``target_power``.

        Callers MUST NOT substitute a large finite number for ``None``: at
        ``n_trials >= 4`` on a one-year span the gate returns ``UNDERPOWERED``
        for a true Sharpe of 10.0 in 400 of 400 draws, so any finite figure
        would misrepresent the gate.

    Raises:
        ValueError: if ``target_power`` is outside ``(0, 1]``, ``max_sharpe``
            is not positive, or ``tol`` is not positive.
    """
    if not 0.0 < float(target_power) <= 1.0:
        raise ValueError(f"target_power must be in (0, 1], got {target_power!r}")
    if not math.isfinite(max_sharpe) or max_sharpe <= 0.0:
        raise ValueError(f"max_sharpe must be finite and > 0, got {max_sharpe!r}")
    if not math.isfinite(tol) or tol <= 0.0:
        raise ValueError(f"tol must be finite and > 0, got {tol!r}")

    if binding_leg(n_events=n_events, n_trials=n_trials, span_years=span_years) != (
        BINDING_ECONOMICS
    ):
        return None

    def _power(s: float) -> float:
        return power_at(
            s,
            n_events=n_events,
            n_trials=n_trials,
            span_years=span_years,
            n_draws=n_draws,
            seed=seed,
            binom_p=binom_p,
            event_sigma=event_sigma,
            h_max=h_max,
        )

    if _power(float(max_sharpe)) < float(target_power):
        return None
    if _power(0.0) >= float(target_power):
        # The gate advances the null at the requested rate; the smallest
        # detectable Sharpe is 0 and the harness says so rather than hiding it.
        return 0.0

    lo, hi = 0.0, float(max_sharpe)
    while hi - lo > float(tol):
        mid = 0.5 * (lo + hi)
        if _power(mid) >= float(target_power):
            hi = mid
        else:
            lo = mid
    return hi


# --- the table ---------------------------------------------------------------


@dataclass(frozen=True)
class PowerRow:
    """One operating point of the delta-1 OOS leg.

    ``min_detectable_sharpe is None`` means no true Sharpe reaches
    ``target_power``; see :func:`minimum_detectable_sharpe`.
    """

    n_trials: int
    n_events: int
    span_years: float
    min_btl_years: float
    events_per_year: float
    max_configurations: int
    binding_leg: str
    target_power: float
    min_detectable_sharpe: float | None
    ref_sharpe: float
    power_at_ref_sharpe: float
    false_positive_rate: float
    n_draws: int
    seed: int
    #: D1.3/D1.5: the pre-registered holding horizon the gate ran at and the
    #: Newey-West bandwidth ``L = 2 * h_max`` it implied. Defaulted so existing
    #: positional construction in tests keeps working.
    h_max: int = DEFAULT_H_MAX_TRADING_DAYS
    hac_lag: int = 2 * DEFAULT_H_MAX_TRADING_DAYS
    n_trade_dates: int = 0


def power_table(
    n_trials_grid: Sequence[int] = (1, 2, 3, 4, 5, 7, 21),
    *,
    n_events: int = 250,
    span_years: float = 1.0,
    target_power: float = DEFAULT_TARGET_POWER,
    ref_sharpe: float = DEFAULT_REF_SHARPE,
    n_draws: int = DEFAULT_N_DRAWS,
    seed: int = DEFAULT_SEED,
    binom_p: float = DEFAULT_BINOM_P,
    event_sigma: float = DEFAULT_EVENT_SIGMA,
    max_sharpe: float = DEFAULT_MAX_SHARPE,
    h_max: int | None = None,
) -> tuple[PowerRow, ...]:
    """Power rows over a grid of ``n_study`` at one fixed OOS operating point.

    Each row reports the minimum detectable Sharpe, the power at
    ``ref_sharpe`` (1.5 by default — the draft amendment's acceptance
    criterion 1), the false-positive rate at true Sharpe 0, and which leg
    binds.

    Rows whose :func:`binding_leg` is not :data:`BINDING_ECONOMICS` spend no
    Monte Carlo on the Sharpe search: their power is structurally 0 and their
    minimum detectable Sharpe structurally ``None``. The ``ref_sharpe`` and
    null columns are still measured so the ``UNDERPOWERED``-always claim is
    observed rather than asserted.
    """
    rows: list[PowerRow] = []
    epy = events_per_year(synthetic_event_times(n_events, span_years))
    n_max = max_configurations(span_years)
    h_used, hac_lag = resolve_hac_bandwidth(h_max)
    n_dates = distinct_trade_dates(int(n_events), float(span_years))
    for raw_n_trials in n_trials_grid:
        n_trials = int(raw_n_trials)
        rows.append(
            PowerRow(
                n_trials=n_trials,
                n_events=int(n_events),
                span_years=float(span_years),
                min_btl_years=min_btl_years(n_trials),
                events_per_year=epy,
                max_configurations=n_max,
                binding_leg=binding_leg(
                    n_events=n_events, n_trials=n_trials, span_years=span_years
                ),
                target_power=float(target_power),
                min_detectable_sharpe=minimum_detectable_sharpe(
                    n_events=n_events,
                    n_trials=n_trials,
                    span_years=span_years,
                    target_power=target_power,
                    n_draws=n_draws,
                    seed=seed,
                    binom_p=binom_p,
                    event_sigma=event_sigma,
                    max_sharpe=max_sharpe,
                    h_max=h_max,
                ),
                ref_sharpe=float(ref_sharpe),
                power_at_ref_sharpe=power_at(
                    ref_sharpe,
                    n_events=n_events,
                    n_trials=n_trials,
                    span_years=span_years,
                    n_draws=n_draws,
                    seed=seed,
                    binom_p=binom_p,
                    event_sigma=event_sigma,
                    h_max=h_max,
                ),
                false_positive_rate=power_at(
                    0.0,
                    n_events=n_events,
                    n_trials=n_trials,
                    span_years=span_years,
                    n_draws=n_draws,
                    seed=seed,
                    binom_p=binom_p,
                    event_sigma=event_sigma,
                    h_max=h_max,
                ),
                n_draws=int(n_draws),
                seed=int(seed),
                h_max=h_used,
                hac_lag=hac_lag,
                n_trade_dates=n_dates,
            )
        )
    return tuple(rows)


_HEADER = (
    "    N  minBTL_y  span_y  n_evt      epy  N_max  binds"
    "                 MDS@power   pow@ref    FPR@0"
)

#: Printed under every table. Both statements are load-bearing and are pinned
#: in ``tests/afml/test_power.py``.
LEGEND_LINES: tuple[str, ...] = (
    "  FPR@0     = PER-CANDIDATE advance rate at true Sharpe 0 (iid Gaussian null,",
    "              binom_p held passing). Not family-wise; no selection adjustment.",
    "  MDS@power = UPPER endpoint of the bisection bracket (tol 0.05), so it can",
    "              OVERSTATE the true minimum by up to that tol.",
)


def format_power_table(rows: Iterable[PowerRow], *, title: str | None = None) -> str:
    """Render :class:`PowerRow` objects as a fixed-width table.

    ``MDS@power`` is ``None`` -> ``"none"``: no true Sharpe reaches the target
    power at that operating point.

    :data:`LEGEND_LINES` is appended so the two columns that get quoted out of
    context — ``FPR@0`` and ``MDS@power`` — travel with the caveats that make
    them readable: the first is a per-candidate rate, not a family-wise one,
    and the second is an upper bracket endpoint that can overstate.
    """
    materialized = list(rows)
    lines: list[str] = []
    if title:
        lines.append(title)
    if materialized:
        first = materialized[0]
        lines.append(
            f"  target_power={first.target_power:.2f}  ref_sharpe={first.ref_sharpe:.2f}  "
            f"n_draws={first.n_draws}  seed={first.seed}"
        )
        lines.append(
            f"  H_max={first.h_max}  HAC lag L=2*H_max={first.hac_lag}  "
            f"distinct trade dates={first.n_trade_dates}"
        )
    lines.append(_HEADER)
    for row in materialized:
        mds = "none" if row.min_detectable_sharpe is None else f"{row.min_detectable_sharpe:.2f}"
        lines.append(
            f"  {row.n_trials:>3d}  {row.min_btl_years:>8.4f}  {row.span_years:>6.4f}  "
            f"{row.n_events:>5d}  {row.events_per_year:>7.2f}  {row.max_configurations:>5d}  "
            f"{row.binding_leg:<18s}  {mds:>9s}  {row.power_at_ref_sharpe:>8.3f}  "
            f"{row.false_positive_rate:>7.3f}"
        )
    lines.extend(LEGEND_LINES)
    return "\n".join(lines)


# --- CLI ---------------------------------------------------------------------

#: The confirmatory OOS span IN FORCE, in calendar days — read FAIL-LOUD from
#: ``config/research_windows.yaml`` (``oos_span_days``), the same key
#: ``windows.derive_windows`` lays the standing loop's OOS window out from.
#: This was previously a literal ``365.0`` manually mirrored from
#: ``windows.DEFAULT_OOS_SPAN_DAYS`` (LOCK-007's one-way layer chain forbids
#: ``lib/afml`` importing ``optionsr.agents``, so the coupling was maintained
#: by hand and pinned only by a test). The shared config + the
#: :mod:`optionsr.lib.afml.research_windows` loader make it DERIVED: both
#: consumers now read one versioned value, and flipping the config moves both.
LIVE_OOS_SPAN_DAYS = load_oos_span_days()

#: :data:`LIVE_OOS_SPAN_DAYS` converted with the 365.25 divisor
#: ``gates.events_per_year`` uses.
LIVE_OOS_SPAN_YEARS = LIVE_OOS_SPAN_DAYS / _DAYS_PER_YEAR


def _cliff_report(
    *,
    n_events: int,
    span_years: float,
    true_sharpe: float,
    n_draws: int,
    seed: int,
    n_trials_grid: Sequence[int],
    h_max: int | None = None,
) -> str:
    h_used, hac_lag = resolve_hac_bandwidth(h_max)
    lines = [
        f"CLIFF PROBE — true annualized Sharpe {true_sharpe}, n_events={n_events}, "
        f"span_years={span_years:.4f}, n_draws={n_draws}, seed={seed}, "
        f"H_max={h_used}, L={hac_lag}",
        "    N  minBTL_y  SURVIVE  UNDERPOWERED  FAIL",
    ]
    for n_trials in n_trials_grid:
        counts = verdict_counts(
            true_sharpe,
            n_events=n_events,
            n_trials=n_trials,
            span_years=span_years,
            n_draws=n_draws,
            seed=seed,
            h_max=h_max,
        )
        lines.append(
            f"  {n_trials:>3d}  {min_btl_years(n_trials):>8.4f}  {counts['SURVIVE']:>7d}  "
            f"{counts['UNDERPOWERED']:>12d}  {counts['FAIL']:>4d}"
        )
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m optionsr.lib.afml.power",
        description=(
            "Type-II power table for the LOCK-027 delta-1 OOS gate leg "
            "(DRAFT LOCK-027 amendment 001 D3.1). Measures the real gate; "
            "changes no constant."
        ),
    )
    parser.add_argument("--n-events", type=int, default=250)
    parser.add_argument(
        "--span-years",
        type=float,
        default=None,
        help=(
            "OOS calendar span. Default: the sweep in --spans, or "
            f"{LIVE_OOS_SPAN_YEARS:.4f} (config/research_windows.yaml "
            f"oos_span_days={LIVE_OOS_SPAN_DAYS}) for --cliff."
        ),
    )
    parser.add_argument(
        "--spans",
        type=float,
        nargs="+",
        default=[LIVE_OOS_SPAN_YEARS, 2.0, 3.0, 4.0],
        help="Span sweep for the main table; one block printed per span.",
    )
    parser.add_argument("--n-trials", type=int, nargs="+", default=[1, 2, 3, 4, 5])
    parser.add_argument("--n-draws", type=int, default=DEFAULT_N_DRAWS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--target-power", type=float, default=DEFAULT_TARGET_POWER)
    parser.add_argument("--ref-sharpe", type=float, default=DEFAULT_REF_SHARPE)
    parser.add_argument(
        "--events-per-year",
        type=float,
        default=None,
        help=(
            "Hold events/year fixed across the span sweep by setting "
            "n_events = round(epy * span_years). Default: derive from --n-events "
            "at the first span."
        ),
    )
    parser.add_argument(
        "--cliff",
        action="store_true",
        help="Print the UNDERPOWERED-cliff verdict tally instead of the power table.",
    )
    parser.add_argument("--cliff-sharpe", type=float, default=10.0)
    parser.add_argument(
        "--h-max",
        type=int,
        default=None,
        help=(
            "Pre-registered maximum holding horizon in TRADING DAYS (D1.3). Sets "
            "the gate's Newey-West bandwidth L = 2*H_max. Default: the gate's own "
            f"published default ({DEFAULT_H_MAX_TRADING_DAYS})."
        ),
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Print the power table (or the cliff probe) to stdout.

    Returns 0. Intended for pasting into the ratifying record required by
    DRAFT LOCK-027 amendment 001 D3.2/D3.3.
    """
    args = _build_parser().parse_args(list(argv) if argv is not None else None)

    if args.cliff:
        span = LIVE_OOS_SPAN_YEARS if args.span_years is None else args.span_years
        print(
            _cliff_report(
                n_events=args.n_events,
                span_years=span,
                true_sharpe=args.cliff_sharpe,
                n_draws=args.n_draws,
                seed=args.seed,
                n_trials_grid=args.n_trials,
                h_max=args.h_max,
            )
        )
        return 0

    spans = [args.span_years] if args.span_years is not None else list(args.spans)
    epy = args.events_per_year if args.events_per_year is not None else args.n_events / spans[0]

    print("LOCK-027 delta-1 OOS leg — Type-II power table")
    print(
        f"  gate: optionsr.lib.afml.gates.delta1_oos_verdict  "
        f"SHIP_SHARPE_MIN={SHIP_SHARPE_MIN}  STAGE_A_MIN_EVENTS={STAGE_A_MIN_EVENTS}"
    )
    print(f"  binom_p held at {DEFAULT_BINOM_P} (a PASSING Stage-A p-value)")
    print(
        f"  events/year TARGETED at {epy:.2f} across the span sweep via "
        f"n_events = max(1, round(epy * span_years)); integer rounding means each "
        f"block's own epy column is the realised value, not this one"
    )
    for span in spans:
        n_events = max(1, int(round(epy * span)))
        rows = power_table(
            args.n_trials,
            n_events=n_events,
            span_years=span,
            target_power=args.target_power,
            ref_sharpe=args.ref_sharpe,
            n_draws=args.n_draws,
            seed=args.seed,
            h_max=args.h_max,
        )
        print()
        print(format_power_table(rows, title=f"span_years = {span:.4f}"))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
