"""Tests for :mod:`optionsr.lib.afml.haircut` (Harvey & Liu 2015 haircut)."""

from __future__ import annotations

import pytest

from optionsr.lib.afml.haircut import (
    HaircutResult,
    haircut_from_returns,
    harvey_liu_haircut,
)


class TestHarveyLiuHaircut:
    def test_returns_haircut_result(self) -> None:
        res = harvey_liu_haircut(observed_sharpe=0.2, n_obs=300, n_trials=10)
        assert isinstance(res, HaircutResult)
        assert res.n_trials == 10
        assert res.method == "bonferroni"

    def test_more_trials_haircut_harder(self) -> None:
        few = harvey_liu_haircut(observed_sharpe=0.15, n_obs=400, n_trials=2)
        many = harvey_liu_haircut(observed_sharpe=0.15, n_obs=400, n_trials=200)
        assert many.haircut_ratio > few.haircut_ratio
        assert many.haircut_sharpe < few.haircut_sharpe

    def test_strong_edge_survives_mostly_intact(self) -> None:
        # Per-event SR 0.30 over 543 events should keep most of its Sharpe
        # even under 40 trials (this is the genuine-edge case).
        res = harvey_liu_haircut(observed_sharpe=0.30, n_obs=543, n_trials=40)
        assert res.haircut_ratio < 0.2
        assert res.haircut_sharpe > 0.24

    def test_weak_edge_fully_haircut(self) -> None:
        # A tiny edge under many trials does not survive: adjusted p >= 0.5 ⇒
        # the entire Sharpe is removed.
        res = harvey_liu_haircut(observed_sharpe=0.02, n_obs=504, n_trials=200)
        assert res.haircut_ratio == pytest.approx(1.0)
        assert res.haircut_sharpe == 0.0
        assert res.adjusted_pvalue == pytest.approx(1.0)

    def test_haircut_ratio_in_unit_interval(self) -> None:
        for sr in (0.05, 0.1, 0.2, 0.5):
            res = harvey_liu_haircut(observed_sharpe=sr, n_obs=300, n_trials=25)
            assert 0.0 <= res.haircut_ratio <= 1.0
            assert 0.0 <= res.haircut_sharpe <= sr + 1e-12

    def test_single_trial_no_penalty(self) -> None:
        # N == 1 ⇒ Bonferroni factor 1 ⇒ adjusted p == single p; a clearly
        # significant edge keeps essentially all its Sharpe.
        res = harvey_liu_haircut(observed_sharpe=0.3, n_obs=400, n_trials=1)
        assert res.adjusted_pvalue == pytest.approx(res.single_pvalue)
        assert res.haircut_ratio < 0.05

    def test_non_positive_sharpe_is_noop(self) -> None:
        res = harvey_liu_haircut(observed_sharpe=-0.1, n_obs=300, n_trials=10)
        assert res.haircut_ratio == 0.0
        assert res.haircut_sharpe == pytest.approx(-0.1)

    def test_too_few_obs_raises(self) -> None:
        with pytest.raises(ValueError, match="n_obs"):
            harvey_liu_haircut(observed_sharpe=0.2, n_obs=1, n_trials=10)

    def test_invalid_n_trials_raises(self) -> None:
        with pytest.raises(ValueError, match="n_trials"):
            harvey_liu_haircut(observed_sharpe=0.2, n_obs=300, n_trials=0)

    def test_unsupported_method_raises(self) -> None:
        with pytest.raises(ValueError, match="method"):
            harvey_liu_haircut(
                observed_sharpe=0.2,
                n_obs=300,
                n_trials=10,
                method="holm",  # type: ignore[arg-type]
            )


class TestHaircutFromReturns:
    def test_matches_manual_per_obs_sharpe_path(self) -> None:
        # net=[+1]*37+[-1]*13 -> per-obs Sharpe 0.12/std(ddof=1); the wrapper must
        # equal harvey_liu_haircut fed that same per-obs Sharpe and n_obs.
        net = [1.0] * 37 + [-1.0] * 13
        import numpy as np

        arr = np.asarray(net, dtype=float)
        per_obs = float(arr.mean()) / float(arr.std(ddof=1))
        direct = harvey_liu_haircut(observed_sharpe=per_obs, n_obs=len(net), n_trials=25)
        wrapped = haircut_from_returns(net, n_trials=25)
        assert wrapped is not None
        assert wrapped.haircut_sharpe == pytest.approx(direct.haircut_sharpe)
        assert wrapped.haircut_ratio == pytest.approx(direct.haircut_ratio)
        assert wrapped.n_trials == 25

    def test_drops_non_finite_before_sharpe(self) -> None:
        clean = haircut_from_returns([1.0] * 37 + [-1.0] * 13, n_trials=25)
        with_nan = haircut_from_returns(
            [1.0] * 37 + [-1.0] * 13 + [float("nan"), float("inf")], n_trials=25
        )
        assert clean is not None and with_nan is not None
        assert with_nan.haircut_sharpe == pytest.approx(clean.haircut_sharpe)

    def test_none_when_too_few_finite_obs(self) -> None:
        assert haircut_from_returns([1.0], n_trials=5) is None
        assert haircut_from_returns([1.0, float("nan")], n_trials=5) is None

    def test_none_on_zero_dispersion(self) -> None:
        assert haircut_from_returns([2.0, 2.0, 2.0], n_trials=5) is None
