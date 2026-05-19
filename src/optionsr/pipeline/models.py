"""Phase-8 pipeline report models (PR-G).

Pydantic v2 models that PR-H..PR-L will return.  Field names and types
are transcribed from ``docs/design/phase8.md`` (sections cited per
class).  This module is the *only* file in PR-G with real code; the
five sibling modules (``backfill``, ``labels``, ``stitch``,
``walk_forward``, ``ship_metrics``) are stubs that raise
``NotImplementedError`` until the corresponding PR lands.

All datetime fields are tz-aware UTC.  Models that hold pandas objects
opt into ``arbitrary_types_allowed`` per-class — never globally.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Literal

import pandas as pd
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

# --- Datetime guard ----------------------------------------------------

_UTC = UTC


def _require_utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise ValueError("datetime must be tz-aware UTC (got naive datetime)")
    if value.utcoffset() != _UTC.utcoffset(value):
        raise ValueError("datetime must be tz-aware UTC (got non-UTC offset)")
    return value


# --- §4.2 BackfillReport -----------------------------------------------


class BackfillFailure(BaseModel):
    """One per-step failure captured by the backfill harness (PR-H)."""

    as_of: datetime
    exception_class: str
    exception_message: str = Field(max_length=500)

    @field_validator("as_of")
    @classmethod
    def _as_of_utc(cls, v: datetime) -> datetime:
        return _require_utc(v)


class BackfillReport(BaseModel):
    """Backfill harness return type (phase8.md §4.2)."""

    sleeve: str
    feature: str
    ticker: str
    start: datetime
    end: datetime
    step_seconds: int = Field(ge=1)
    n_attempted: int = Field(ge=0)
    n_written: int = Field(ge=0)
    n_skipped_existing: int = Field(ge=0)
    n_failed: int = Field(ge=0)
    failures: Annotated[list[BackfillFailure], Field(max_length=100)] = Field(default_factory=list)
    overflow_count: int = Field(default=0, ge=0)
    elapsed_seconds: float = Field(ge=0.0)

    @field_validator("start", "end")
    @classmethod
    def _utc(cls, v: datetime) -> datetime:
        return _require_utc(v)

    @model_validator(mode="after")
    def _counts_balance(self) -> BackfillReport:
        expected = self.n_written + self.n_skipped_existing + self.n_failed + self.overflow_count
        if self.n_attempted != expected:
            raise ValueError(
                "n_attempted must equal "
                "n_written + n_skipped_existing + n_failed + overflow_count "
                f"(got n_attempted={self.n_attempted}, sum={expected})"
            )
        return self


# --- §6.2 StitchReport -------------------------------------------------


class StitchReport(BaseModel):
    """Stitch diagnostics (phase8.md §6.2).

    Fields are exactly the four counters §6.2 calls out so silent
    shrinkage during the feature ↔ label inner join is auditable.
    """

    n_features_pre_join: int = Field(ge=0)
    n_labels_pre_join: int = Field(ge=0)
    n_inner_join_rows: int = Field(ge=0)
    n_after_nan_drop: int = Field(ge=0)


# --- §3.3 / §6.1 TrainingMatrix ---------------------------------------


class TrainingMatrix(BaseModel):
    """In-memory training matrix handed from stitch to walk-forward.

    Per phase8.md §6.1, the container exposes ``X``, ``y``, ``w``,
    ``events``, and the stitch ``report``.  §3.3 explicitly says the
    matrix is *not persisted* — this is a typed handle, not a
    serialization contract.  Pandas objects are allowed via per-class
    ``arbitrary_types_allowed``.
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    X: pd.DataFrame
    y: pd.Series
    w: pd.Series
    events: pd.DataFrame
    report: StitchReport


# --- §7.3 WalkForwardReport -------------------------------------------


class FoldResult(BaseModel):
    """Per-fold result inside a ``WalkForwardReport``.

    Minimal shape for PR-G so ``WalkForwardReport`` is importable.
    Extended by PR-K when ``walk_forward.py`` lands; phase8.md §7.3
    currently references ``FoldResult`` without defining its fields.
    """

    fold_idx: int = Field(ge=0)
    n_train: int = Field(ge=1)
    n_test: int = Field(ge=1)
    auc: float = Field(ge=0.0, le=1.0)


class WalkForwardReport(BaseModel):
    """CPCV walk-forward driver return type (phase8.md §7.3)."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    n_groups: int = Field(ge=4)
    n_test_groups: int = Field(ge=1)
    embargo_pct: float = Field(gt=0.0, lt=0.1)
    fold_results: list[FoldResult]
    paths: list[list[int]]
    oos_predictions: pd.Series
    fold_sharpes: list[float]
    n_trials: int = Field(ge=1)

    @model_validator(mode="after")
    def _test_lt_groups(self) -> WalkForwardReport:
        if self.n_test_groups >= self.n_groups:
            raise ValueError(
                f"n_test_groups ({self.n_test_groups}) must be < " f"n_groups ({self.n_groups})"
            )
        return self


# --- §3.4 / §8.2 ShipMetricsReport ------------------------------------


class ShipRuleMetrics(BaseModel):
    """The four ship-rule metrics (phase8.md §3.4 ``metrics`` block)."""

    auc: float
    path_ic: float
    dsr: float
    sharpe_post_cost: float


class ShipRuleDecision(BaseModel):
    """Ship-rule thresholds + verdict (phase8.md §3.4 ``ship_rule`` block)."""

    mode: Literal["hard", "soft"]
    auc_threshold: float
    path_ic_threshold: float
    dsr_threshold: float
    sharpe_threshold: float
    cost_bps: float = Field(ge=0.0)
    passed: bool
    blocking_failures: list[str] = Field(default_factory=list)


class ShipMetricsReport(BaseModel):
    """Ship-rule report serialized to ``ship_runs/{sleeve}-pr-{N}.json``.

    JSON shape is fixed by phase8.md §3.4 — ``ship-rule.yml`` (PR-N)
    will parse this with no tolerance for field-name drift.
    §8.2 explicitly defers to §3.4, so this model is the single source
    of truth for the JSON contract.
    """

    sleeve: str
    git_sha: str
    as_of: datetime
    n_train_events: int = Field(ge=0)
    n_test_events: int = Field(ge=0)
    cpcv_n_groups: int = Field(ge=4)
    cpcv_n_test_groups: int = Field(ge=1)
    embargo_pct: float = Field(gt=0.0, lt=0.1)
    n_trials: int = Field(ge=1)
    metrics: ShipRuleMetrics
    ship_rule: ShipRuleDecision

    @field_validator("as_of")
    @classmethod
    def _as_of_utc(cls, v: datetime) -> datetime:
        return _require_utc(v)
