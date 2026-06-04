"""SPX 0DTE pre-registered signal study (PR-0DTE-Signal-Study).

Tier-H historical screen (Stage-A underlying path-IC → Stage-B option PnL) + the
Tier-F forward scoring harness. The design is frozen by the pre-registration
``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` (committed
before any engine code — the audit anchor); the verdict is in
``ZERO_DTE_SIGNAL_STUDY_RESULTS_2026-06-04.md``. Reproduce with
``scripts/zero_dte/run_signal_study.py``.
"""

from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, StageACell, run_stage_a
from optionsr.sims.zero_dte_study.stage_b import (
    StageBCell,
    build_credit_vertical,
    build_debit_vertical,
    load_prior_eod_smile,
    run_stage_b,
)
from optionsr.sims.zero_dte_study.tier_f import (
    DailyForwardScorecard,
    compute_flow_features,
    compute_gex_features,
    daily_forward_scorecard,
)
from optionsr.sims.zero_dte_study.triggers import TriggerSignals, build_all_triggers

__all__ = [
    "HOLDS",
    "WINDOWS",
    "DailyForwardScorecard",
    "StageACell",
    "StageBCell",
    "TriggerSignals",
    "build_all_triggers",
    "build_credit_vertical",
    "build_debit_vertical",
    "compute_flow_features",
    "compute_gex_features",
    "daily_forward_scorecard",
    "load_prior_eod_smile",
    "run_stage_a",
    "run_stage_b",
]
