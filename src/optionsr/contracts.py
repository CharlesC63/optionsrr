"""Cross-group contracts (LOCK-003).

The six Pydantic v2 models in this module are the **only** typed payloads
that legally cross the OptionsRR group boundaries (Quants ↔ Runtime ↔ Board).
Every model is decorated with ``@stable_contract(version=..., lock=...)``.

This file is the only file in the repository under ``mypy --strict``
(see ``CLAUDE.md`` hard rules and LOCK-003). Imports are restricted to the
standard library and ``pydantic`` to honour the LOCK-007 one-way import chain:

    agents -> sleeves -> signals -> indicators -> validation -> data -> lib

``contracts.py`` sits below ``lib/`` in the chain conceptually: it must not
depend on any domain module.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from optionsr.lib.stable import stable_contract

__all__ = [
    "AgentInput",
    "AgentOutput",
    "HypothesisSpec",
    "MarketState",
    "RegimeState",
    "TradingState",
]


# ---------------------------------------------------------------------------
# 1. AgentInput — generic envelope into any LangGraph runtime node.
# ---------------------------------------------------------------------------
@stable_contract(version="1.0.0", lock="LOCK-003")
class AgentInput(BaseModel):
    """Generic input envelope passed into a LangGraph node (§6.2)."""

    model_config = ConfigDict(frozen=True)

    node: str = Field(description="Target node name, e.g. 'regime', 'risk'.")
    event_id: str = Field(description="Orchestrator-issued idempotency key.")
    as_of: datetime = Field(description="Event wall-clock time, UTC.")
    payload: dict[str, Any] = Field(
        default_factory=dict,
        description="Node-specific input data.",
    )
    trace_id: str | None = Field(
        default=None,
        description="Distributed-trace correlation id.",
    )


# ---------------------------------------------------------------------------
# 2. AgentOutput — generic envelope out of any LangGraph runtime node.
# ---------------------------------------------------------------------------
@stable_contract(version="1.0.0", lock="LOCK-003")
class AgentOutput(BaseModel):
    """Generic output envelope produced by a LangGraph node (§6.2)."""

    model_config = ConfigDict(frozen=True)

    node: str = Field(description="Source node name; echoes AgentInput.node.")
    event_id: str = Field(description="Echoes AgentInput.event_id.")
    as_of: datetime = Field(description="Output wall-clock time, UTC.")
    status: Literal["ok", "skip", "error"] = Field(
        description="Terminal status of the node invocation."
    )
    payload: dict[str, Any] = Field(
        default_factory=dict,
        description="Node-specific output data.",
    )
    error: str | None = Field(
        default=None,
        description="Populated iff status == 'error'.",
    )


# ---------------------------------------------------------------------------
# 3. MarketState — snapshot of market context for Risk / Execution agents.
#    v1.1.0 (LOCK-010): additive, non-breaking — 6 optional LOCK-006 fields.
#    v1.2.0 (LOCK-015): additive, non-breaking — provider_mode + as_of_source.
# ---------------------------------------------------------------------------
@stable_contract(version="1.2.0", lock="LOCK-015")
class MarketState(BaseModel):
    """Read-only market-context snapshot consumed by Risk and Execution."""

    model_config = ConfigDict(frozen=True)

    # --- original v1.0.0 fields (LOCK-003) -----------------------------------
    as_of: datetime = Field(description="Snapshot wall-clock time, UTC.")
    session: Literal["pre", "rth", "post", "closed"] = Field(
        description="US-equities session label."
    )
    spx_last: Decimal = Field(description="Most recent SPX print.")
    vix_last: Decimal = Field(description="Most recent VIX print.")
    realized_vol_5d: float = Field(
        description="Trailing 5-day realized vol of the underlying basket."
    )
    is_holiday: bool = Field(description="True if US-equities exchange holiday.")

    # --- v1.1.0 additions (LOCK-010) — all optional with safe defaults -------
    spy_logret_lag1: float | None = Field(
        default=None,
        description=(
            "Lag-1 SPY log return (close-to-close). None when not yet "
            "available (e.g. session=='pre' before first print)."
        ),
    )
    vix_slope: float | None = Field(
        default=None,
        description=(
            "VIX term-structure slope (e.g. VIX3M minus VIX, in vol points). "
            "Computed by feature pipeline upstream. None when feed is degraded."
        ),
    )
    gex_total: float | None = Field(
        default=None,
        description=(
            "OI-weighted total gamma exposure across SPX/SPY chains, in "
            "$/1% move units (matches PR-P.0.7's ORATS-derived definition). "
            "None when ORATS feed is degraded."
        ),
    )
    gex_cp_ratio: float | None = Field(
        default=None,
        description=(
            "Call GEX divided by total absolute GEX, in [0, 1]. None when " "gex_total is None."
        ),
    )
    # Availability flags — explicit boolean signals so consumers do not have
    # to introspect Optional/None semantics to determine feed health.
    vix_slope_available: bool = Field(
        default=False,
        description="True iff vix_slope is populated and trustworthy.",
    )
    gex_available: bool = Field(
        default=False,
        description=(
            "True iff gex_total AND gex_cp_ratio are populated and "
            "trustworthy. The two are produced atomically by the ORATS feed."
        ),
    )

    # --- v1.2.0 additions (LOCK-015) — all optional with safe defaults -------
    provider_mode: Literal["live", "historical"] = Field(
        default="live",
        description=(
            "Which provider populated this snapshot. 'live' for the ORATS "
            "REST path; 'historical' for HistoricalMarketStateProvider "
            "(reads from s3://optionsrr-orats-569016464204/historical/). "
            "Default 'live' preserves back-compat with v1.1.x consumers."
        ),
    )
    as_of_source: dict[str, str] = Field(
        default_factory=dict,
        description=(
            "Audit map: source_name -> manifest_uri for each parquet that "
            "contributed to this snapshot. Empty in live mode. "
            "Example: {'cores': 's3://optionsrr-orats-569016464204/historical/"
            "SPY/cores/yyyy=2024/mm=07/SPY_cores_2024-07.parquet.manifest.json'}"
        ),
    )


# ---------------------------------------------------------------------------
# 4. TradingState — durable per-account state mutated by Risk / Execution.
# ---------------------------------------------------------------------------
@stable_contract(version="1.0.0", lock="LOCK-003")
class TradingState(BaseModel):
    """Open positions, working orders, and cash for one account.

    Intentionally **not** frozen: Risk and Execution agents mutate this in
    place as fills land and positions roll. Sleeve-specific position shape
    lives downstream of the contract layer; the contract carries the generic
    envelope only.
    """

    model_config = ConfigDict(frozen=False)

    as_of: datetime = Field(description="State wall-clock time, UTC.")
    account_id: str = Field(description="IBKR account identifier.")
    cash: Decimal = Field(description="Settled cash balance.")
    nlv: Decimal = Field(description="Net liquidating value.")
    positions: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Open positions (sleeve-specific shape).",
    )
    working_orders: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Unfilled IBKR orders.",
    )


# ---------------------------------------------------------------------------
# 5. HypothesisSpec — output of the Hypothesis Agent (Opus).
# ---------------------------------------------------------------------------
@stable_contract(version="1.0.0", lock="LOCK-003")
class HypothesisSpec(BaseModel):
    """Strategy spec emitted by the Hypothesis Agent.

    The Hypothesis Agent has **no trading authority** (LOCK-004). A
    ``HypothesisSpec`` is a candidate idea consumed by Quants, never an order.
    """

    model_config = ConfigDict(frozen=True)

    hypothesis_id: str = Field(description="Unique hypothesis identifier.")
    sleeve_id: str = Field(description="One of the 12 strategy sleeves (validated downstream).")
    as_of: datetime = Field(description="Emission time, UTC.")
    rationale: str = Field(description="Opus's natural-language justification.")
    features: dict[str, float] = Field(
        default_factory=dict,
        description="Proposed feature vector.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Proposed sleeve parameter overrides.",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Self-reported confidence in [0, 1].",
    )


# ---------------------------------------------------------------------------
# 6. RegimeState — output of the Regime Agent (LOCK-006).
# ---------------------------------------------------------------------------
@stable_contract(version="1.0.0", lock="LOCK-003")
class RegimeState(BaseModel):
    """Output of the Regime Agent: discrete label plus HMM/LightGBM agreement.

    Validation gates for this contract live with the Regime Agent itself
    (LOCK-006: HMM-likelihood + LightGBM-AUC + agreement, not the four-metric
    ship rule). The contract only carries the typed values.
    """

    model_config = ConfigDict(frozen=True)

    as_of: datetime = Field(description="Classification time, UTC.")
    regime_label: Literal["trend_up", "trend_down", "chop", "high_vol", "crisis"] = Field(
        description="Discrete regime label."
    )
    probabilities: dict[str, float] = Field(
        description="Full distribution over the regime label set."
    )
    hmm_likelihood: float = Field(description="Log-likelihood from the HMM model.")
    lgbm_auc: float = Field(description="Held-out AUC of the LightGBM twin model.")
    agreement: float = Field(
        ge=0.0,
        le=1.0,
        description="HMM/LightGBM agreement metric (LOCK-006 gate).",
    )
