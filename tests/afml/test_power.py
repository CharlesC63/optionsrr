"""Tests for :mod:`optionsr.lib.afml.power`.

Every numeric pin here was produced by running the REAL gate
(``optionsr.lib.afml.gates.delta1_oos_verdict``) through the harness; none is
an analytic prediction. The tests are written to break if the gate's power
profile moves, which is the point — DRAFT LOCK-027 amendment 001 D3.2 requires
a gate change to state its Type-II cost.
"""

from __future__ import annotations

from itertools import pairwise

import numpy as np
import pytest

from optionsr.lib.afml.gates import (
    SHIP_SHARPE_MIN,
    STAGE_A_MIN_EVENTS,
    delta1_oos_verdict,
    events_per_year,
)
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length
from optionsr.lib.afml.power import (
    BINDING_ECONOMICS,
    BINDING_MIN_EVENTS,
    BINDING_MINBTL,
    DEFAULT_BINOM_P,
    binding_leg,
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

# Draw counts kept small so the file stays CI-fast; the headline
# acceptance-criterion test uses the full default of 200.
FAST_DRAWS = 40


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


class TestAcceptanceCriterion:
    """DRAFT LOCK-027 amendment 001, acceptance criterion 1: a NON-EMPTY region
    where a true Sharpe of 1.5 is detected at >= 80% power."""

    def test_region_exists_at_four_years_and_one_configuration(self) -> None:
        power = power_at(1.5, n_events=1001, n_trials=1, span_years=4.0, n_draws=200)
        assert power >= 0.80

    def test_that_region_is_not_reached_on_the_live_one_year_window(self) -> None:
        # The same true Sharpe on the DEFAULT_OOS_SPAN_DAYS=365 window: the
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
