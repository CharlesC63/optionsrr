"""LOCK-018 confluence-grade promotion gate.

Wraps ``optionsr.lib.afml.dsr.deflated_sharpe`` (AFML §14.2, Bailey-LdP 2014)
behind a policy layer that loads thresholds from ``config/ship_rule.yaml``
and enforces grade caps per memo §LOCK-015.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
import pandas as pd
import yaml

from optionsr.lib.afml.dsr import deflated_sharpe
from optionsr.lib.afml.haircut import haircut_from_returns
from optionsr.lib.afml.minbtl import false_strategy_min_backtest_length

ConfluenceGrade = Literal[
    "single-layer",
    "double-stack",
    "triple-stack",
    "quadruple-stack",
    "macro-overlay",
]
PromotionStatus = Literal[
    "current_dev",
    "current_paper",
    "current_live",
]

_STATUS_RANK: dict[str, int] = {
    "current_dev": 0,
    "current_paper": 1,
    "current_live": 2,
}

_REQUIRED_TOP_KEYS: frozenset[str] = frozenset(
    {
        "schema_version",
        "version",
        "thresholds",
        "cpcv",
        "grade_caps",
        "path_ic_exempt_grades",
    }
)
_REQUIRED_THRESHOLD_KEYS: frozenset[str] = frozenset(
    {
        "auc_min",
        "path_ic_min",
        "dsr_min",
        "post_cost_sharpe_min",
        "history_min_days",
    }
)
_REQUIRED_CPCV_KEYS: frozenset[str] = frozenset({"splits", "embargo_pct", "min_trades"})


@dataclass(frozen=True, slots=True)
class ShipRule:
    schema_version: int
    version: str
    auc_min: float
    path_ic_min: float
    dsr_min: float
    post_cost_sharpe_min: float
    history_min_days: int
    cpcv_splits: int
    cpcv_embargo_pct: float
    cpcv_min_trades: int
    grade_caps: dict[str, str]
    path_ic_exempt_grades: frozenset[str]


@dataclass(frozen=True, slots=True)
class PromotionInputs:
    auc: float
    path_ic: float
    returns: pd.Series
    post_cost_sharpe: float
    trial_count: int
    confluence_grade: ConfluenceGrade
    history_days: int


@dataclass(frozen=True, slots=True)
class PromotionResult:
    eligible: bool
    target_status: PromotionStatus
    grade_cap: PromotionStatus
    failures: tuple[str, ...]
    metrics: dict[str, float]


def _default_config_path() -> Path:
    return Path(__file__).resolve().parents[3] / "config" / "ship_rule.yaml"


def _require_keys(raw: dict[str, Any], required: frozenset[str], where: str) -> None:
    missing = required - set(raw.keys())
    if missing:
        raise ValueError(
            f"config/ship_rule.yaml: missing required key(s) in {where}: " f"{sorted(missing)}"
        )


def load_ship_rule(path: Path | None = None) -> ShipRule:
    """Load and validate ``config/ship_rule.yaml``.

    Raises ``ValueError`` on any missing required key; never silently defaults.
    """
    if path is None:
        path = _default_config_path()
    with path.open() as f:
        raw = yaml.safe_load(f)
    if not isinstance(raw, dict):
        raise ValueError(
            f"config/ship_rule.yaml: top-level must be a mapping, got {type(raw).__name__}"
        )

    _require_keys(raw, _REQUIRED_TOP_KEYS, "top-level")
    thresholds = raw["thresholds"]
    cpcv = raw["cpcv"]
    if not isinstance(thresholds, dict):
        raise ValueError("config/ship_rule.yaml: 'thresholds' must be a mapping")
    if not isinstance(cpcv, dict):
        raise ValueError("config/ship_rule.yaml: 'cpcv' must be a mapping")
    _require_keys(thresholds, _REQUIRED_THRESHOLD_KEYS, "thresholds")
    _require_keys(cpcv, _REQUIRED_CPCV_KEYS, "cpcv")

    grade_caps_raw = raw["grade_caps"]
    if not isinstance(grade_caps_raw, dict):
        raise ValueError("config/ship_rule.yaml: 'grade_caps' must be a mapping")
    for grade, status in grade_caps_raw.items():
        if status not in _STATUS_RANK:
            raise ValueError(
                f"config/ship_rule.yaml: grade_caps['{grade}'] = '{status}' "
                f"is not a valid PromotionStatus"
            )

    exempt_raw = raw["path_ic_exempt_grades"]
    if not isinstance(exempt_raw, list):
        raise ValueError("config/ship_rule.yaml: 'path_ic_exempt_grades' must be a list")

    return ShipRule(
        schema_version=int(raw["schema_version"]),
        version=str(raw["version"]),
        auc_min=float(thresholds["auc_min"]),
        path_ic_min=float(thresholds["path_ic_min"]),
        dsr_min=float(thresholds["dsr_min"]),
        post_cost_sharpe_min=float(thresholds["post_cost_sharpe_min"]),
        history_min_days=int(thresholds["history_min_days"]),
        cpcv_splits=int(cpcv["splits"]),
        cpcv_embargo_pct=float(cpcv["embargo_pct"]),
        cpcv_min_trades=int(cpcv["min_trades"]),
        grade_caps=dict(grade_caps_raw),
        path_ic_exempt_grades=frozenset(exempt_raw),
    )


def check_promotion_eligibility(
    inputs: PromotionInputs,
    target_status: PromotionStatus,
    ship_rule: ShipRule | None = None,
) -> PromotionResult:
    """Evaluate all four metric gates plus grade cap; return ``PromotionResult``.

    DSR is computed via :func:`deflated_sharpe`; this layer does not
    re-implement Bailey-LdP 2014. Non-finite metric values FAIL CLOSED
    (a NaN/inf leg is a failure, never a silent pass); the path-IC
    exemption for exempt grades is N/A-by-design and survives NaN.
    """
    if ship_rule is None:
        ship_rule = load_ship_rule()
    if target_status not in _STATUS_RANK:
        raise ValueError(
            f"target_status must be one of {sorted(_STATUS_RANK)}, got {target_status!r}"
        )
    if inputs.confluence_grade not in ship_rule.grade_caps:
        raise ValueError(
            f"confluence_grade {inputs.confluence_grade!r} has no entry in "
            f"ship_rule.grade_caps (known: {sorted(ship_rule.grade_caps)})"
        )

    failures: list[str] = []
    metrics: dict[str, float] = {}

    # Fail-closed on non-finite metric values (Phase-0 hygiene): a bare
    # ``NaN < threshold`` comparison is False, so NaN silently PASSED every
    # float leg below. Mirror the lib/afml/gates.py idiom (a leg passes only
    # via a positive assertion conjoined with isfinite); the path-IC exemption
    # stays N/A-by-design rather than NaN → FAIL, matching gates.py.
    if not math.isfinite(inputs.auc):
        failures.append(f"AUC {inputs.auc} is non-finite (fail-closed)")
    elif inputs.auc < ship_rule.auc_min:
        failures.append(f"AUC {inputs.auc:.3f} < {ship_rule.auc_min}")
    metrics["auc"] = float(inputs.auc)

    if inputs.confluence_grade not in ship_rule.path_ic_exempt_grades:
        if not math.isfinite(inputs.path_ic):
            failures.append(f"path-IC {inputs.path_ic} is non-finite (fail-closed)")
        elif inputs.path_ic < ship_rule.path_ic_min:
            failures.append(f"path-IC {inputs.path_ic:.3f} < {ship_rule.path_ic_min}")
    metrics["path_ic"] = float(inputs.path_ic)

    dsr = float(deflated_sharpe(inputs.returns, inputs.trial_count))
    metrics["dsr"] = dsr
    if not math.isfinite(dsr):
        failures.append(f"DSR {dsr} is non-finite (fail-closed)")
    elif dsr <= ship_rule.dsr_min:
        failures.append(f"DSR {dsr:.3f} <= {ship_rule.dsr_min} (strict-greater required)")

    # Harvey & Liu (2015) multiple-testing haircut — REPORT-ONLY (LOCK-025).
    # A second, independent multiple-testing lens reported alongside the DSR;
    # it never gates eligibility (the DSR is the binding selection-bias hurdle).
    haircut = haircut_from_returns(
        inputs.returns.to_numpy(dtype=np.float64), n_trials=inputs.trial_count
    )
    if haircut is not None:
        metrics["haircut_sharpe"] = haircut.haircut_sharpe
        metrics["haircut_ratio"] = haircut.haircut_ratio

    if not math.isfinite(inputs.post_cost_sharpe):
        failures.append(f"post-cost Sharpe {inputs.post_cost_sharpe} is non-finite (fail-closed)")
    elif inputs.post_cost_sharpe < ship_rule.post_cost_sharpe_min:
        failures.append(
            f"post-cost Sharpe {inputs.post_cost_sharpe:.3f} < " f"{ship_rule.post_cost_sharpe_min}"
        )
    metrics["post_cost_sharpe"] = float(inputs.post_cost_sharpe)

    if inputs.history_days < ship_rule.history_min_days:
        failures.append(f"history {inputs.history_days} days < {ship_rule.history_min_days}")
    metrics["history_days"] = float(inputs.history_days)

    # minBTL selection-bias guard (LOCK-025): the López de Prado & Bailey
    # False-Strategy Theorem requires more track record as more trials are
    # searched, so the best-of-N is not attributable to selection luck. Require
    # the available history to clear minBTL(trial_count) at the gate's REQUIRED
    # Sharpe (post_cost_sharpe_min) — a structural floor independent of the
    # (easily inflated) observed Sharpe. trial_count == 1 ⇒ no selection ⇒
    # minBTL 0 ⇒ no-op. (AFML §12 / manual §5: "sleeve with MinBTL > available
    # history not promotable".)
    min_btl_days = false_strategy_min_backtest_length(
        n_trials=inputs.trial_count,
        target_annual_sharpe=ship_rule.post_cost_sharpe_min,
    )
    metrics["minbtl_required_days"] = float(min_btl_days)
    if not math.isfinite(min_btl_days):
        failures.append(f"minBTL required days {min_btl_days} is non-finite (fail-closed)")
    elif inputs.history_days < min_btl_days:
        failures.append(
            f"minBTL {inputs.history_days} days < {math.ceil(min_btl_days)} required "
            f"({inputs.trial_count} trials @ SR*={ship_rule.post_cost_sharpe_min})"
        )

    grade_cap = ship_rule.grade_caps[inputs.confluence_grade]
    if _STATUS_RANK[target_status] > _STATUS_RANK[grade_cap]:
        failures.append(
            f"grade {inputs.confluence_grade} caps at {grade_cap}; " f"requested {target_status}"
        )

    return PromotionResult(
        eligible=not failures,
        target_status=target_status,  # type: ignore[arg-type]
        grade_cap=grade_cap,  # type: ignore[arg-type]
        failures=tuple(failures),
        metrics=metrics,
    )
