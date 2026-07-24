"""AFML primitives (Phase 6, LOCK-003 compliant).

Public surface for the nine AFML primitives, following López de Prado's
"Advances in Financial Machine Learning" (AFML):

* :mod:`.bars` (Ch 2)        — :func:`dollar_bars`, :func:`premium_imbalance_bars`
* :mod:`.frac_diff` (Ch 5)   — :func:`find_min_d`, :func:`frac_diff_FFD`
* :mod:`.labels` (Ch 3)      — :func:`triple_barrier_labels`,
  :func:`filtered_triple_barrier`
* :mod:`.weights` (Ch 4)     — :func:`time_decay`, :func:`uniqueness_x_return`
* :mod:`.cpcv` (Ch 7)        — :class:`PurgedCPCV`
* :mod:`.pbo` (Ch 11)        — :func:`compute_pbo`
* :mod:`.dsr` (Ch 14)        — :func:`deflated_sharpe`
* :mod:`.minbtl` (Ch 8)      — :func:`min_backtest_length`
* :mod:`.importance` (Ch 8.5) — :func:`mdi`, :func:`mda`, :func:`sfi`,
  :func:`shap_importance` (auxiliary, gated)

All modules import only stdlib, numpy, pandas, scipy, statsmodels,
scikit-learn, mlfinpy, and optionally ``shap``. None of them import from
:mod:`optionsr.contracts`, :mod:`optionsr.indicators`,
:mod:`optionsr.signals`, :mod:`optionsr.sleeves`, or :mod:`optionsr.agents`
— this package sits at the bottom of the three-groups layered import
contract (LOCK-007).
"""

from __future__ import annotations

from .bars import dollar_bars, premium_imbalance_bars
from .cpcv import PurgedCPCV
from .dsr import (
    SIGMA_SR_BASIS_NOTE,
    TRIAL_SHARPE_PERIODS_PER_YEAR,
    TRIAL_SHARPE_SCALE_RATIO_MAX,
    TRIAL_SHARPE_UNITS,
    assert_trial_sharpe_units,
    deflated_sharpe,
)
from .frac_diff import find_min_d, frac_diff_FFD
from .gates import (
    Delta1Verdict,
    StageACellScreen,
    StageBGateResult,
    benjamini_hochberg,
    delta1_oos_verdict,
    drift_null_prob,
    finalize_stage_a_grid,
    newey_west_tstat,
    paper_protocol_kill,
    stage_a_screen,
    stage_b_gate,
    wilson_score_interval,
    wilson_upper_bound,
)
from .haircut import HaircutResult, harvey_liu_haircut
from .importance import mda, mdi, sfi, shap_importance
from .labels import filtered_triple_barrier, triple_barrier_labels
from .lo_sharpe import LoSharpeResult, lo_serial_correlation_sharpe
from .minbtl import false_strategy_min_backtest_length, min_backtest_length
from .pbo import compute_pbo
from .weights import time_decay, uniqueness_x_return

__all__ = [
    "Delta1Verdict",
    "HaircutResult",
    "LoSharpeResult",
    "PurgedCPCV",
    "SIGMA_SR_BASIS_NOTE",
    "StageACellScreen",
    "StageBGateResult",
    "TRIAL_SHARPE_PERIODS_PER_YEAR",
    "TRIAL_SHARPE_SCALE_RATIO_MAX",
    "TRIAL_SHARPE_UNITS",
    "assert_trial_sharpe_units",
    "benjamini_hochberg",
    "compute_pbo",
    "deflated_sharpe",
    "delta1_oos_verdict",
    "dollar_bars",
    "drift_null_prob",
    "false_strategy_min_backtest_length",
    "filtered_triple_barrier",
    "finalize_stage_a_grid",
    "find_min_d",
    "frac_diff_FFD",
    "harvey_liu_haircut",
    "lo_serial_correlation_sharpe",
    "mda",
    "mdi",
    "min_backtest_length",
    "newey_west_tstat",
    "paper_protocol_kill",
    "premium_imbalance_bars",
    "sfi",
    "shap_importance",
    "stage_a_screen",
    "stage_b_gate",
    "time_decay",
    "triple_barrier_labels",
    "uniqueness_x_return",
    "wilson_score_interval",
    "wilson_upper_bound",
]
