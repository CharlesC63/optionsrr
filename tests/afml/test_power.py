"""Tests for :mod:`optionsr.lib.afml.power`.

Two kinds of numeric pin live here and they are NOT interchangeable.

*Analytic and structural pins.* ``TestMinBtlYears``, ``TestMaxConfigurations``,
``TestSyntheticEventTimes`` and ``TestBindingLeg`` never call
``delta1_oos_verdict``. The first two derive every number they assert from
``minbtl.false_strategy_min_backtest_length``, a closed form (Euler-Mascheroni
plus two ``norm.ppf`` calls, squared and scaled); the other two pin the
harness's own arithmetic — event spacing and which leg binds. They are
predictions about the harness, not measurements of the gate, and are pinned as
such.

*Measured pins.* The remaining classes drive the REAL gate
(``optionsr.lib.afml.gates.delta1_oos_verdict``) through the harness, and their
numbers were produced by running it. An earlier revision of this docstring
claimed "every other class" does so; that was false for the four named above,
which is why they are now listed by name rather than by exclusion.

``TestGoldenPowerProfile`` is what makes "these tests break when the gate's
power profile moves" true rather than decorative. It pins the published power
and false-positive numbers at a fixed seed and draw count. Measured: mutating
``gates.SHIP_DSR_MIN`` from 0.95 to 0.90, to 0.96 and to 0.99 each fails at
least three of its four tests. DRAFT LOCK-027 amendment 001 D3.2 requires a
ratified gate-constant change to report its effect on the power table; a suite
blind to such a change could not serve that requirement.
"""

from __future__ import annotations

from itertools import pairwise
from typing import ClassVar

import numpy as np
import pytest

from optionsr.agents.research.windows import oos_span_days_in_force
from optionsr.lib.afml.gates import (
    SHIP_SHARPE_MIN,
    STAGE_A_MIN_EVENTS,
    TRADING_DAYS_YEAR,
    delta1_oos_verdict,
    events_per_year,
)
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length
from optionsr.lib.afml.power import (
    BINDING_ECONOMICS,
    BINDING_MIN_EVENTS,
    BINDING_MINBTL,
    DEFAULT_BINOM_P,
    DEFAULT_REF_SHARPE,
    LEGEND_LINES,
    LIVE_OOS_SPAN_DAYS,
    LIVE_OOS_SPAN_YEARS,
    binding_leg,
    distinct_trade_dates,
    format_power_table,
    main,
    max_configurations,
    min_btl_years,
    minimum_detectable_sharpe,
    power_at,
    power_table,
    synthetic_event_times,
    verdict_counts,
)
from optionsr.lib.afml.research_windows import load_oos_span_days

# Draw counts kept small so the file stays CI-fast; the headline
# acceptance-criterion test uses the full default of 200.
FAST_DRAWS = 40

#: Slack on the golden power pins below: 0.01 of 200 draws is 2 draws. Wide
#: enough to absorb one-draw jitter at a borderline verdict, far tighter than
#: the 8-to-32-draw moves measured for ``SHIP_DSR_MIN 0.95 -> 0.90`` (see
#: ``TestGoldenPowerProfile``).
GOLDEN_TOL = 0.01


class TestMinBtlYears:
    """minBTL in years at SR* = SHIP_SHARPE_MIN. These scalars are the whole
    reason the cliff exists, so they are pinned to 4dp."""

    @pytest.mark.parametrize(
        ("n_trials", "expected"),
        [
            (1, 0.0000),
            (2, 0.2701),
            (3, 0.7273),
            (4, 1.1070),
            (5, 1.4223),
            (21, 3.6945),
            (27, 4.1193),
            (337, 8.5959),
            (340, 8.6121),
            (341, 8.6175),
            (720, 9.9888),
            (1000, 10.5958),
        ],
    )
    def test_pinned_values(self, n_trials: int, expected: float) -> None:
        assert min_btl_years(n_trials) == pytest.approx(expected, abs=5e-5)

    def test_single_trial_has_no_floor(self) -> None:
        # minbtl.py short-circuits N == 1: no selection, so no selection floor.
        assert min_btl_years(1) == 0.0

    def test_agrees_with_the_scalar_the_gate_computes(self) -> None:
        # gates.py:613 calls false_strategy_min_backtest_length with
        # periods_per_year=epy; dividing that by epy must give min_btl_years.
        for n_trials in (2, 3, 4, 21):
            for epy in (12.0, 252.0, 250.0):
                periods = false_strategy_min_backtest_length(
                    n_trials=n_trials,
                    target_annual_sharpe=SHIP_SHARPE_MIN,
                    periods_per_year=epy,
                )
                assert periods / epy == pytest.approx(min_btl_years(n_trials), rel=1e-12)

    def test_monotone_non_decreasing_in_n_trials(self) -> None:
        values = [min_btl_years(n) for n in range(1, 400)]
        assert all(b >= a for a, b in pairwise(values))

    def test_rejects_zero_trials(self) -> None:
        with pytest.raises(ValueError, match="n_trials must be >= 1"):
            min_btl_years(0)


class TestMaxConfigurations:
    """``N_max = max { N : minBTL_years(N) <= span_years }`` — LOCK-051 D3."""

    def test_lock051_dated_snapshot_oos_leg(self) -> None:
        # LOCK-051_IND10_indicator_discovery_charter.md:168 — the delta-1 OOS
        # leg's 0.99658y window carries a ceiling of N <= 3.
        assert max_configurations(0.99658) == 3

    def test_lock051_dated_snapshot_discovery_leg(self) -> None:
        # Same table, line 169 — the 8.61328y discovery window gives N <= 340.
        assert max_configurations(8.61328) == 340

    def test_single_config_always_fits(self) -> None:
        assert max_configurations(0.0) == 1
        assert max_configurations(1e-9) == 1

    def test_boundary_is_inclusive(self) -> None:
        # The rule is `minBTL_years(N) <= span`, so a span exactly equal to
        # minBTL_years(N) still admits N.
        for n in (2, 3, 4, 21):
            span = min_btl_years(n)
            assert max_configurations(span) == n
            assert max_configurations(np.nextafter(span, 0.0)) == n - 1

    def test_negative_span_rejected(self) -> None:
        with pytest.raises(ValueError, match="span_years must be finite"):
            max_configurations(-1.0)

    def test_nan_span_rejected(self) -> None:
        with pytest.raises(ValueError, match="span_years must be finite"):
            max_configurations(float("nan"))

    def test_saturating_span_raises_instead_of_lying(self) -> None:
        with pytest.raises(ValueError, match="search_ceiling"):
            max_configurations(50.0, search_ceiling=64)


class TestSyntheticEventTimes:
    def test_events_per_year_is_exactly_n_over_span(self) -> None:
        # The harness's calendar-only reduction of the minBTL leg depends on
        # this identity holding against the REAL gates.events_per_year.
        for n_events, span in ((250, 1.0), (1001, 4.0), (37, 0.5), (60, 8.61328)):
            times = synthetic_event_times(n_events, span)
            assert events_per_year(times) == pytest.approx(n_events / span, rel=1e-12)

    def test_ascending_and_correct_length(self) -> None:
        times = synthetic_event_times(11, 2.0)
        assert len(times) == 11
        assert times == sorted(times)

    def test_rejects_degenerate_inputs(self) -> None:
        with pytest.raises(ValueError, match="n_events must be >= 1"):
            synthetic_event_times(0, 1.0)
        with pytest.raises(ValueError, match="span_years must be finite and > 0"):
            synthetic_event_times(10, 0.0)


class TestBindingLeg:
    def test_min_events_leg_named_first(self) -> None:
        assert (
            binding_leg(n_events=STAGE_A_MIN_EVENTS - 1, n_trials=1, span_years=1.0)
            == BINDING_MIN_EVENTS
        )
        assert (
            binding_leg(n_events=STAGE_A_MIN_EVENTS, n_trials=1, span_years=1.0)
            == BINDING_ECONOMICS
        )

    def test_min_events_wins_when_both_disjuncts_would_fire(self) -> None:
        """The priority the source docstring claims, at a point where it is
        observable.

        ``power.py`` says ``STAGE_A_MIN_EVENTS`` is "checked first, matching the
        ``or`` short-circuit order in the gate". The two cases above both use
        ``n_trials=1``, where ``min_btl_years(1) == 0.0`` can never fire, so
        neither of them can see the order. Here BOTH disjuncts are true —
        ``n_events=20 < 30`` and ``span_years=1.0 < min_btl_years(4)`` — and
        only the order decides the answer.
        """
        assert STAGE_A_MIN_EVENTS > 20
        assert min_btl_years(4) > 1.0
        assert binding_leg(n_events=20, n_trials=4, span_years=1.0) == BINDING_MIN_EVENTS

    def test_minbtl_leg_at_four_configs_on_a_one_year_span(self) -> None:
        assert binding_leg(n_events=250, n_trials=3, span_years=1.0) == BINDING_ECONOMICS
        assert binding_leg(n_events=250, n_trials=4, span_years=1.0) == BINDING_MINBTL

    def test_reduction_matches_the_real_gate_at_the_boundary(self) -> None:
        """``span_years < min_btl_years(N)`` must be exactly the gate's
        ``n < min_btl_events`` — verified by straddling the boundary."""
        boundary = min_btl_years(4)
        returns = np.random.default_rng(1).normal(0.006, 0.01, 250)
        for span, expect_underpowered in ((boundary * 0.999, True), (boundary * 1.001, False)):
            verdict = delta1_oos_verdict(
                net_stopfill=returns,
                binom_p=DEFAULT_BINOM_P,
                event_times=synthetic_event_times(250, span),
                n_trials=4,
            )
            assert verdict.underpowered is expect_underpowered
            expected_leg = BINDING_MINBTL if expect_underpowered else BINDING_ECONOMICS
            assert binding_leg(n_events=250, n_trials=4, span_years=span) == expected_leg

    def test_boundary_is_exclusive_at_exact_equality(self) -> None:
        """``span_years == min_btl_years(N)`` is NOT minBTL-bound.

        The straddle above never touches equality, so ``<`` and ``<=`` are
        indistinguishable to it. The REAL gate decides the case: at a span of
        exactly ``min_btl_years(4)`` it returns ``underpowered=False``, so the
        correct label is ``economics``. (``max_configurations`` already pins the
        mirror-image inclusivity for ``N_max`` in
        ``test_boundary_is_inclusive``.)
        """
        boundary = min_btl_years(4)
        returns = np.random.default_rng(1).normal(0.006, 0.01, 250)
        verdict = delta1_oos_verdict(
            net_stopfill=returns,
            binom_p=DEFAULT_BINOM_P,
            event_times=synthetic_event_times(250, boundary),
            n_trials=4,
        )
        assert verdict.underpowered is False
        assert binding_leg(n_events=250, n_trials=4, span_years=boundary) == BINDING_ECONOMICS


class TestTheCliff:
    """N >= 4 on a one-year OOS window: UNDERPOWERED for every strategy."""

    @pytest.mark.parametrize("n_trials", [1, 2, 3])
    def test_below_the_cliff_a_strong_edge_always_survives(self, n_trials: int) -> None:
        counts = verdict_counts(
            10.0, n_events=250, n_trials=n_trials, span_years=1.0, n_draws=FAST_DRAWS
        )
        assert counts["SURVIVE"] == FAST_DRAWS
        assert counts["UNDERPOWERED"] == 0

    @pytest.mark.parametrize("n_trials", [4, 5, 7, 21])
    def test_above_the_cliff_nothing_survives(self, n_trials: int) -> None:
        counts = verdict_counts(
            10.0, n_events=250, n_trials=n_trials, span_years=1.0, n_draws=FAST_DRAWS
        )
        assert counts["UNDERPOWERED"] == FAST_DRAWS
        assert counts["SURVIVE"] == 0

    def test_an_absurd_edge_still_cannot_pass_above_the_cliff(self) -> None:
        # The minBTL disjunct reads no property of the return series, so no
        # amount of true edge helps. A true annualized Sharpe of 1000.
        counts = verdict_counts(1000.0, n_events=250, n_trials=4, span_years=1.0, n_draws=20)
        assert counts["UNDERPOWERED"] == 20

    def test_the_cliff_sits_between_three_and_four(self) -> None:
        # Because min_btl_years(3) fits a one-year span and min_btl_years(4)
        # does not — the arithmetic reason the step is where it is.
        assert min_btl_years(3) < 1.0 < min_btl_years(4)


class TestMinimumDetectableSharpe:
    def test_no_detectable_sharpe_above_the_cliff(self) -> None:
        for n_trials in (4, 5, 21, 337):
            assert (
                minimum_detectable_sharpe(
                    n_events=250, n_trials=n_trials, span_years=1.0, n_draws=FAST_DRAWS
                )
                is None
            )

    def test_no_detectable_sharpe_below_the_event_minimum(self) -> None:
        assert (
            minimum_detectable_sharpe(
                n_events=STAGE_A_MIN_EVENTS - 1,
                n_trials=1,
                span_years=1.0,
                n_draws=FAST_DRAWS,
            )
            is None
        )

    def test_finite_below_the_cliff(self) -> None:
        mds = minimum_detectable_sharpe(
            n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS
        )
        assert mds is not None
        # Well above the ship rule's own SHIP_SHARPE_MIN = 1.0 threshold: a
        # one-year window cannot detect a Sharpe near the hurdle at 80% power.
        assert mds > SHIP_SHARPE_MIN
        assert power_at(mds, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS) >= 0.80

    def test_is_minimal_not_merely_sufficient(self) -> None:
        """Pins the bisection's PRECISION, which sufficiency alone cannot.

        ``test_finite_below_the_cliff`` only asserts that the returned Sharpe
        reaches the target power; any coarser bracket also satisfies that, so a
        widened ``tol`` could inflate the published MDS without failing a test.
        This asserts the other side of the bracket: the exit invariant is
        ``power_at(lo) < target`` with ``hi - lo <= tol``, ``tol`` defaulting to
        0.05, so 0.10 below the answer must still be under target. The 0.10 is
        deliberately a literal — importing the default would move with it and
        pin nothing.
        """
        mds = minimum_detectable_sharpe(
            n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS
        )
        assert mds is not None
        below = power_at(mds - 0.10, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS)
        assert below < 0.80

    def test_more_trials_never_makes_detection_easier(self) -> None:
        values = [
            minimum_detectable_sharpe(n_events=1001, n_trials=n, span_years=4.0, n_draws=FAST_DRAWS)
            for n in (1, 2, 3, 4, 5)
        ]
        assert all(v is not None for v in values)
        assert all(b >= a for a, b in pairwise(values))  # type: ignore[operator]

    def test_returns_none_when_even_max_sharpe_misses_target(self) -> None:
        # target_power = 1.0 with a null-heavy operating point: no candidate
        # Sharpe in the bracket advances every single draw.
        assert (
            minimum_detectable_sharpe(
                n_events=30,
                n_trials=1,
                span_years=1.0,
                target_power=1.0,
                max_sharpe=0.2,
                n_draws=FAST_DRAWS,
            )
            is None
        )

    def test_rejects_bad_target_power(self) -> None:
        with pytest.raises(ValueError, match="target_power"):
            minimum_detectable_sharpe(n_events=250, n_trials=1, span_years=1.0, target_power=0.0)

    def test_rejects_bad_bracket(self) -> None:
        with pytest.raises(ValueError, match="max_sharpe"):
            minimum_detectable_sharpe(n_events=250, n_trials=1, span_years=1.0, max_sharpe=0.0)


class TestFalsePositiveRate:
    """True Sharpe 0 — the iid Gaussian null, ``binom_p`` held passing."""

    @pytest.mark.parametrize("n_trials", [1, 2, 3])
    def test_null_advance_rate_is_low(self, n_trials: int) -> None:
        fpr = power_at(0.0, n_events=250, n_trials=n_trials, span_years=1.0, n_draws=200)
        assert fpr <= 0.10

    def test_null_advance_rate_falls_as_trials_rise(self) -> None:
        # The DSR deflation hurdle grows with N, so the null gets harder to
        # pass even where minBTL has not yet bitten.
        rates = [
            power_at(0.0, n_events=250, n_trials=n, span_years=1.0, n_draws=200) for n in (1, 2, 3)
        ]
        assert rates[0] >= rates[-1]

    def test_a_true_edge_beats_the_null_rate(self) -> None:
        null = power_at(0.0, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        edge = power_at(3.0, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        assert edge > null


class TestEventCalendarReachesTheGate:
    """The harness's calendar must be what the gate annualizes on.

    ``gates.py:595`` is
    ``epy = events_per_year(event_times) if event_times is not None else
    TRADING_DAYS_YEAR``. If the harness ever stopped forwarding ``event_times``,
    the gate would silently annualize on 252 instead of the cell's own
    events/year, and the whole minBTL reduction the module documents would
    describe something that is not happening.

    Measured: substituting ``event_times=None`` in :func:`verdict_counts` fails
    exactly the two tests below and no others in this file. The two sit at
    ``epy = 80`` and ``epy = 62.5``, the regime ``gates.py:251-252`` names as
    real — "real 0DTE cells span ~2 years and resolve to ~72-90 events/yr".
    """

    def test_low_epy_changes_the_structural_verdict(self) -> None:
        """A point the 252 fallback would call UNDERPOWERED and the real
        calendar does not.

        At ``epy = 80`` the gate's ``min_btl_events`` is
        ``min_btl_years(3) * 80 = 58.2``, comfortably under the 160 events, so
        the leg is economics and a strong edge SURVIVES. Under the 252 fallback
        the same floor is ``min_btl_years(3) * 252 = 183.3``, above 160, so
        every draw would be UNDERPOWERED. No Monte Carlo noise is involved —
        the minBTL disjunct reads no property of the return series.
        """
        n_events, span, n_trials = 160, 2.0, 3
        epy = events_per_year(synthetic_event_times(n_events, span))
        assert epy == pytest.approx(80.0)
        assert min_btl_years(n_trials) * epy < n_events
        assert min_btl_years(n_trials) * TRADING_DAYS_YEAR > n_events

        counts = verdict_counts(
            10.0, n_events=n_events, n_trials=n_trials, span_years=span, n_draws=8
        )
        assert counts["SURVIVE"] == 8
        assert counts["UNDERPOWERED"] == 0

    def test_low_epy_changes_the_measured_power(self) -> None:
        """And a point where it moves the number the table publishes.

        RE-MEASURED under D1 (STAGED LOCK-027 amendment 001). ``epy = 62.5`` and
        the calendar is still what decides: over these 40 draws the DSR leg
        passes 37 times and the annualized-Sharpe leg **22**, so it is still the
        Sharpe leg that sets the answer. Measured against the real gate:
        **0.550** (was 0.450 pre-D1). Substituting the 252 fallback still gives
        0.925, so the pin has to stay tight.

        WHAT MOVED AND WHY. The 500 events are 5.86 days apart, so every one of
        them is its own trade date: D1's calendar-day aggregation is a
        cardinality no-op here and the trade-date rate equals ``epy``. The whole
        0.450 -> 0.550 move is D1.2's Newey-West denominator at ``L = 42`` on a
        500-point iid series, which is slightly smaller than the plain variance
        for these draws and therefore reports a slightly larger Sharpe. That
        direction is expected on an INDEPENDENT series — the HAC correction only
        shrinks a statistic when there is dependence to correct, and there is
        none here by construction.
        """
        n_events, span = 500, 8.0
        assert events_per_year(synthetic_event_times(n_events, span)) == pytest.approx(62.5)
        assert distinct_trade_dates(n_events, span) == n_events  # no aggregation to do
        assert binding_leg(n_events=n_events, n_trials=1, span_years=span) == BINDING_ECONOMICS
        power = power_at(1.0, n_events=n_events, n_trials=1, span_years=span, n_draws=FAST_DRAWS)
        assert power == pytest.approx(0.550, abs=0.05)


class TestGoldenPowerProfile:
    """Golden pins so a moved gate constant cannot ship green.

    DRAFT LOCK-027 amendment 001 D3.2 requires a ratified gate-constant change
    to report its effect on this table. That is only enforceable if the suite
    notices the change, and a loose inequality does not. Measured with
    ``SHIP_DSR_MIN`` mutated 0.95 -> 0.90 in a disposable copy of ``gates.py``:
    the three tests below at the live window fail, while the loose assertions
    elsewhere in this file (``fpr <= 0.10`` in ``TestFalsePositiveRate``,
    ``power < 0.80`` in ``TestAcceptanceCriterion``) all still pass.

    These are measured values at ``seed=20260727``, ``n_draws=200``, pinned to
    +/-2 draws.

    RE-MEASURED under D1 (STAGED LOCK-027 amendment 001). The harness's
    synthetic events are ~1.46 calendar days apart at the live-window geometry
    and ~1.46 at the four-year one, so every event is its own trade date and
    D1's calendar-day aggregation is a cardinality no-op on this harness. The
    only thing that moves these rows is D1.2's Newey-West denominator at
    ``L = 2 * DEFAULT_H_MAX_TRADING_DAYS = 42``.

    Measured effect of D1 on these four rows:

    * live window (250 events, 1.0y): null 0.045 -> **0.045**, power@1.0
      0.235 -> **0.235**, power@1.5 0.420 -> **0.420**. UNCHANGED to the pin's
      tolerance, which is the correct result: the harness's null is iid by
      construction, so there is no concurrency for D1 to remove.
    * four-year row (1001 events, 4.0y): power@1.5 0.860 -> **0.885** and null
      0.015 -> **0.025**. Both drift up by ~2-5 draws in 200 because a Bartlett
      LRV at ``L = 42`` is a noisier variance estimate than the plain one, which
      fattens both tails of the statistic. That is D1's own honest limitation
      (residual size distortion), not a threshold move: no LOCK-027 constant
      changed, and ``TestD1MovesNoShipConstant`` in ``tests/afml/test_gates.py``
      pins all ten of them.

    RE-MEASURED under amendment 003 (STAGED — the DSR leg on the same HAC
    basis). The live-window rows move for the first time:

    * live window: null 0.045 -> **0.060**, power@1.0 0.235 -> **0.295**,
      power@1.5 0.420 -> **0.510**. Both directions are the DSR leg switching
      its ``observed_sr`` denominator to the Bartlett LRV at ``L = 42`` on an
      iid ~250-point series: the LRV is a noisier estimate than the plain
      variance (fatter null tail, +3 draws of FPR) and slightly smaller on
      signal draws (higher power at every true Sharpe — the pre-003 DSR at
      the default bandwidth was needlessly conservative against genuine iid
      edges). Declaring the campaign's true ``h_max`` narrows both effects,
      exactly as the sibling test with ``h_max=5`` shows for the Sharpe leg.
    * four-year row: 0.885 / 0.025 — unchanged to the pin's tolerance.
    """

    def test_live_window_null_rate(self) -> None:
        fpr = power_at(0.0, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        assert fpr == pytest.approx(0.060, abs=GOLDEN_TOL)

    def test_live_window_power_at_the_ship_hurdle(self) -> None:
        # True Sharpe 1.0 is SHIP_SHARPE_MIN itself.
        power = power_at(SHIP_SHARPE_MIN, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        assert power == pytest.approx(0.295, abs=GOLDEN_TOL)

    def test_live_window_power_at_the_reference_sharpe(self) -> None:
        power = power_at(DEFAULT_REF_SHARPE, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        assert power == pytest.approx(0.510, abs=GOLDEN_TOL)

    def test_four_year_row_is_the_published_acceptance_row(self) -> None:
        # The two numbers the PR body quotes for acceptance criterion 1.
        # RE-MEASURED under D1: 0.860 -> 0.885 and 0.015 -> 0.025.
        power = power_at(DEFAULT_REF_SHARPE, n_events=1001, n_trials=1, span_years=4.0, n_draws=200)
        fpr = power_at(0.0, n_events=1001, n_trials=1, span_years=4.0, n_draws=200)
        assert power == pytest.approx(0.885, abs=GOLDEN_TOL)
        assert fpr == pytest.approx(0.025, abs=GOLDEN_TOL)

    def test_declaring_a_shorter_horizon_narrows_the_bandwidth_and_moves_the_row(self) -> None:
        """D1.3 reaches the harness: a DECLARED h_max is not cosmetic.

        Same operating point as the four-year row, with ``h_max = 5`` (``L =
        10``) instead of the 21-day default (``L = 42``). Measured: power@1.5
        0.885 -> **0.865** and the null 0.025 -> **0.015**. A narrower bandwidth
        is a less noisy variance estimate on an iid series, so both tails thin —
        and at ``L = 10`` the row lands back within one draw of its pre-D1
        values (0.860 / 0.015), which is the cleanest available evidence that the
        four-year row's drift is bandwidth noise and not a threshold move.
        """
        power = power_at(
            DEFAULT_REF_SHARPE, n_events=1001, n_trials=1, span_years=4.0, n_draws=200, h_max=5
        )
        fpr = power_at(0.0, n_events=1001, n_trials=1, span_years=4.0, n_draws=200, h_max=5)
        assert power == pytest.approx(0.865, abs=GOLDEN_TOL)
        assert fpr == pytest.approx(0.015, abs=GOLDEN_TOL)


class TestAcceptanceCriterion:
    """DRAFT LOCK-027 amendment 001, acceptance criterion 1: a NON-EMPTY region
    where a true Sharpe of 1.5 is detected at >= 80% power."""

    def test_region_exists_at_four_years_and_one_configuration(self) -> None:
        power = power_at(1.5, n_events=1001, n_trials=1, span_years=4.0, n_draws=200)
        assert power >= 0.80

    def test_that_region_is_not_reached_on_a_one_year_window(self) -> None:
        # The same true Sharpe on a fixed ONE-YEAR window (the oos_span_days=365
        # value config/research_windows.yaml shipped with; whether that is still
        # the value in force is the config's business, not this pin's): the
        # gate's Type-II cost, stated rather than assumed.
        power = power_at(1.5, n_events=250, n_trials=1, span_years=1.0, n_draws=200)
        assert power < 0.80

    def test_the_region_still_rejects_the_gaussian_null(self) -> None:
        fpr = power_at(0.0, n_events=1001, n_trials=1, span_years=4.0, n_draws=200)
        assert fpr <= 0.10


class TestDeterminism:
    def test_same_seed_same_power(self) -> None:
        kwargs = {"n_events": 250, "n_trials": 2, "span_years": 1.0, "n_draws": FAST_DRAWS}
        assert power_at(1.5, **kwargs) == power_at(1.5, **kwargs)  # type: ignore[arg-type]

    def test_same_seed_same_table_byte_for_byte(self) -> None:
        rows_a = power_table((1, 2, 3, 4), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        rows_b = power_table((1, 2, 3, 4), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        assert rows_a == rows_b
        assert format_power_table(rows_a) == format_power_table(rows_b)

    def test_different_seed_can_move_the_estimate(self) -> None:
        a = power_at(1.5, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS, seed=1)
        b = power_at(1.5, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS, seed=2)
        assert a != b

    def test_monotone_in_true_sharpe_under_common_random_numbers(self) -> None:
        powers = [
            power_at(s, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS)
            for s in (0.0, 1.0, 2.0, 3.0, 4.0, 6.0)
        ]
        assert all(b >= a for a, b in pairwise(powers))


class TestHarnessInvariants:
    def test_binom_p_is_a_p_value_not_a_null_probability(self) -> None:
        """The fixture trap. ``gates.py:617`` tests ``binom_p < BINOM_ALPHA``,
        so 0.5 fails the binomial leg for a strategy that is otherwise a
        SURVIVE, and a harness that passed 0.5 would report zero power for the
        wrong reason."""
        returns = np.random.default_rng(2).normal(0.006, 0.01, 250)
        event_times = synthetic_event_times(250, 1.0)
        passing = delta1_oos_verdict(
            net_stopfill=returns, binom_p=1e-6, event_times=event_times, n_trials=1
        )
        trap = delta1_oos_verdict(
            net_stopfill=returns, binom_p=0.5, event_times=event_times, n_trials=1
        )
        assert passing.verdict == "SURVIVE"
        assert trap.verdict == "FAIL"
        assert trap.crit_delta1 is True  # the economics leg passed; only the p-value failed
        assert (
            power_at(
                10.0, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS, binom_p=0.5
            )
            == 0.0
        )

    def test_delta1_leg_is_scale_free_in_event_sigma(self) -> None:
        # Every statistic delta1_oos_verdict reads is a ratio of moments, so
        # the return scale cannot change a verdict.
        base = power_at(1.5, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS)
        for sigma in (0.05, 1.0):
            assert (
                power_at(
                    1.5,
                    n_events=250,
                    n_trials=1,
                    span_years=1.0,
                    n_draws=FAST_DRAWS,
                    event_sigma=sigma,
                )
                == base
            )

    def test_verdict_counts_sum_to_n_draws_and_always_have_all_keys(self) -> None:
        counts = verdict_counts(2.0, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS)
        assert set(counts) == {"SURVIVE", "FAIL", "UNDERPOWERED"}
        assert sum(counts.values()) == FAST_DRAWS

    def test_power_at_rejects_zero_draws(self) -> None:
        with pytest.raises(ValueError, match="n_draws must be >= 1"):
            power_at(1.0, n_events=250, n_trials=1, span_years=1.0, n_draws=0)


class TestTableAndCli:
    def test_row_fields_agree_with_the_standalone_helpers(self) -> None:
        rows = power_table((1, 4), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        assert [r.n_trials for r in rows] == [1, 4]
        assert rows[0].binding_leg == BINDING_ECONOMICS
        assert rows[1].binding_leg == BINDING_MINBTL
        assert rows[1].min_detectable_sharpe is None
        assert rows[1].power_at_ref_sharpe == 0.0
        for row in rows:
            assert row.min_btl_years == min_btl_years(row.n_trials)
            assert row.max_configurations == max_configurations(row.span_years)
            assert row.events_per_year == pytest.approx(row.n_events / row.span_years)

    def test_the_two_published_columns_are_wired_to_the_right_true_sharpe(self) -> None:
        """``pow@ref`` and ``FPR@0`` are the columns the PR quotes, and they are
        the ones a wiring slip would swap without changing any shape.

        The row above only checks ``power_at_ref_sharpe`` on the ``n_trials=4``
        row, where the minBTL leg forces 0.0 under EVERY wiring, so it cannot
        see a swap. This checks the ``n_trials=1`` economics row, where
        ``power_at(0.0)``, ``power_at(ref)`` and ``power_at(-ref)`` are three
        different numbers, against independently recomputed values.
        """
        rows = power_table((1,), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        row = rows[0]
        assert row.binding_leg == BINDING_ECONOMICS
        assert row.ref_sharpe == DEFAULT_REF_SHARPE

        at_ref = power_at(
            DEFAULT_REF_SHARPE, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS
        )
        at_null = power_at(0.0, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS)
        at_neg_ref = power_at(
            -DEFAULT_REF_SHARPE, n_events=250, n_trials=1, span_years=1.0, n_draws=FAST_DRAWS
        )
        # The three candidate wirings really are distinguishable here.
        assert len({at_ref, at_null, at_neg_ref}) == 3

        assert row.power_at_ref_sharpe == at_ref
        assert row.false_positive_rate == at_null

    def test_row_provenance_fields_are_the_ones_the_header_prints(self) -> None:
        """``format_power_table``'s header line is the row's reproducibility
        record; if the fields behind it were zeroed the printed provenance would
        be wrong and nothing else would change."""
        rows = power_table((1,), n_events=250, span_years=1.0, n_draws=FAST_DRAWS, seed=4242)
        row = rows[0]
        assert row.n_draws == FAST_DRAWS
        assert row.seed == 4242
        assert row.target_power == 0.80
        header = format_power_table(rows).splitlines()[0]
        assert f"n_draws={FAST_DRAWS}" in header
        assert "seed=4242" in header
        assert "target_power=0.80" in header

    def test_legend_states_what_the_two_quoted_columns_are_not(self) -> None:
        """FPR@0 is a per-candidate advance rate and MDS is an upper bracket
        endpoint. Both get quoted out of context, so both caveats ship with
        every rendered table."""
        rendered = format_power_table(
            power_table((1,), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        )
        for line in LEGEND_LINES:
            assert line in rendered
        assert "PER-CANDIDATE" in rendered
        assert "Not family-wise" in rendered
        assert "OVERSTATE" in rendered

    def test_format_renders_none_as_none_not_a_number(self) -> None:
        rows = power_table((4,), n_events=250, span_years=1.0, n_draws=FAST_DRAWS)
        rendered = format_power_table(rows, title="probe")
        assert "probe" in rendered
        assert BINDING_MINBTL in rendered
        assert "none" in rendered

    def test_cli_cliff_mode_prints_the_step(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert (
            main(
                [
                    "--cliff",
                    "--n-events",
                    "250",
                    "--span-years",
                    "1.0",
                    "--n-draws",
                    str(FAST_DRAWS),
                    "--n-trials",
                    "3",
                    "4",
                ]
            )
            == 0
        )
        out = capsys.readouterr().out
        lines = [ln.split() for ln in out.splitlines() if ln.strip().startswith(("3 ", "4 "))]
        by_n = {int(parts[0]): parts for parts in lines}
        assert by_n[3][2] == str(FAST_DRAWS)  # SURVIVE column
        assert by_n[4][3] == str(FAST_DRAWS)  # UNDERPOWERED column

    def test_cli_table_mode_runs(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert (
            main(
                [
                    "--n-events",
                    "250",
                    "--span-years",
                    "1.0",
                    "--n-trials",
                    "1",
                    "4",
                    "--n-draws",
                    str(FAST_DRAWS),
                ]
            )
            == 0
        )
        out = capsys.readouterr().out
        assert "delta1_oos_verdict" in out
        assert BINDING_MINBTL in out

    def test_live_oos_span_is_derived_from_the_windows_config_not_mirrored(self) -> None:
        """``LIVE_OOS_SPAN_YEARS`` labels the first sweep block "the live OOS
        window", so it has to be DERIVED from the value the standing loop
        actually derives its OOS window from — ``config/research_windows.yaml``
        ``oos_span_days`` — and not a copied literal.

        ``power.py`` cannot import ``agents.research.windows``: LOCK-007's
        one-way chain (``forbidden_imports.yaml`` layers, ``optionsr.agents``
        above ``optionsr.lib``) forbids ``lib/afml`` importing
        ``agents.research``. Before LOCK-027 am-002 the coupling was therefore
        a MANUALLY-MIRRORED literal ``365.0`` pinned only by this test's
        predecessor. Now both sides read one config through
        ``optionsr.lib.afml.research_windows.load_oos_span_days`` (legal from
        both layers), so this test asserts the three-way tie WITHOUT pinning
        the value itself — flipping the config must move all three together,
        not break this test.
        """
        span_days = load_oos_span_days()  # fail-loud read of the shipped config
        assert isinstance(span_days, int) and span_days > 0
        assert LIVE_OOS_SPAN_DAYS == span_days
        assert LIVE_OOS_SPAN_YEARS == span_days / 365.25
        # The windows side of the seam resolves the SAME value (translated
        # through its own fail-loud wrapper), so the loop's derived OOS span
        # and the harness's "live" sweep block can never silently diverge.
        assert oos_span_days_in_force() == span_days

    def test_cli_default_span_sweep_really_holds_events_per_year(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The default ``--spans`` sweep is what produced the published table,
        and no other test runs it: ``test_cli_table_mode_runs`` always passes
        ``--span-years``, which replaces the sweep with a single span.

        ``main`` prints a header announcing the events/year it is targeting
        across the sweep, so that announcement is checked against the rows
        printed underneath it: each block must carry
        ``n_events = round(60 * span)`` and a realised ``epy`` within
        integer-rounding distance of 60.

        The expected first span (and its event count) is DERIVED from
        ``LIVE_OOS_SPAN_YEARS`` rather than hardcoded, because that block
        follows ``config/research_windows.yaml`` and this test must hold under
        both am-002 states (365 in force / 1095 proposed).
        """
        assert main(["--events-per-year", "60", "--n-trials", "1", "--n-draws", "4"]) == 0
        out = capsys.readouterr().out

        spans: list[float] = []
        rows: list[list[str]] = []
        for raw in out.splitlines():
            if raw.startswith("span_years = "):
                spans.append(float(raw.split("=")[1]))
                continue
            parts = raw.split()
            if len(parts) == 10 and parts[0].isdigit():
                rows.append(parts)

        expected_spans = [LIVE_OOS_SPAN_YEARS, 2.0, 3.0, 4.0]
        assert spans == pytest.approx(expected_spans, abs=1e-4)
        assert len(rows) == 4
        # n_evt column: round(60 * span) per block, derived from the sweep.
        assert [int(p[3]) for p in rows] == [round(60 * s) for s in expected_spans]
        for parts in rows:
            assert float(parts[4]) == pytest.approx(60.0, abs=0.2)  # epy column
        assert "events/year TARGETED at 60.00" in out


class TestPowerTableThreadsEachRowsOwnParameters:
    """Every ``PowerRow`` field must come from THAT row's parameters.

    ``power_table`` calls ``power_at`` and ``minimum_detectable_sharpe`` once per
    row. Each call takes ``n_trials``, ``n_events`` and ``span_years``, and every
    one of those is an opportunity to pass a constant — or the wrong row's value —
    instead of threading the row's own. A mutation audit found ten such mutants
    surviving the rest of this file: e.g. ``span_years=span_years -> 1.0``,
    ``n_trials=n_trials -> 1``, ``n_events=n_events -> 250``. They survived because
    the DEFAULT grid contains exactly those values, so a row computed at the
    default point cannot tell a threaded argument from a hardcoded one.

    These tests therefore evaluate AWAY from every default: a span that is not
    1.0, an event count that is not 250, and a trials grid that does not contain
    1. Each published field is compared against a direct call made with that
    row's own values, so any substitution changes one side and not the other.
    """

    # Deliberately none of power_table's defaults.
    _SPAN = 2.5
    _N_EVENTS = 400
    _GRID = (2, 4)
    _KW: ClassVar[dict[str, float | int]] = {
        "n_draws": 40,
        "seed": 4242,
        "target_power": 0.80,
        "ref_sharpe": 1.5,
    }

    def _rows(self):
        return power_table(self._GRID, n_events=self._N_EVENTS, span_years=self._SPAN, **self._KW)

    def test_published_power_columns_recompute_from_the_rows_own_values(self) -> None:
        for row in self._rows():
            direct_ref = power_at(
                self._KW["ref_sharpe"],
                n_events=row.n_events,
                n_trials=row.n_trials,
                span_years=row.span_years,
                n_draws=self._KW["n_draws"],
                seed=self._KW["seed"],
            )
            direct_fpr = power_at(
                0.0,
                n_events=row.n_events,
                n_trials=row.n_trials,
                span_years=row.span_years,
                n_draws=self._KW["n_draws"],
                seed=self._KW["seed"],
            )
            assert row.power_at_ref_sharpe == direct_ref, f"pow@ref not threaded (N={row.n_trials})"
            assert row.false_positive_rate == direct_fpr, f"FPR@0 not threaded (N={row.n_trials})"

    def test_min_detectable_sharpe_recomputes_from_the_rows_own_values(self) -> None:
        for row in self._rows():
            direct = minimum_detectable_sharpe(
                n_events=row.n_events,
                n_trials=row.n_trials,
                span_years=row.span_years,
                target_power=self._KW["target_power"],
                n_draws=self._KW["n_draws"],
                seed=self._KW["seed"],
            )
            assert row.min_detectable_sharpe == direct, f"MDS not threaded (N={row.n_trials})"

    def test_the_grid_argument_reaches_the_rows(self) -> None:
        rows = self._rows()
        assert tuple(r.n_trials for r in rows) == self._GRID
        for row in rows:
            assert row.n_events == self._N_EVENTS
            assert row.span_years == self._SPAN

    def test_rows_at_different_n_trials_are_actually_different(self) -> None:
        """Guards the whole class: if every row were computed at one fixed
        n_trials, the assertions above would still pass vacuously."""
        rows = self._rows()
        assert rows[0].min_btl_years != rows[1].min_btl_years
