"""Data types for the autonomous research loop (LOCK-030).

Internal to the Devs-Runtime lane (``agents/research/``). These are NOT
``@stable_contract`` cross-group payloads -- they never cross a group boundary;
they wire the loop's stages together. The only cross-group writes the loop makes
go through ``scripts/promote.py`` (the registry) and ``LOCK-NN.md`` records.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Hypothesis:
    """One research hypothesis drafted from the edge-charter backlog.

    ``mechanism`` is REQUIRED and non-empty (the charter rule: "No mechanism
    statement -> no campaign"). The Hypothesis agent has zero trading authority
    (manual Invariant 3 / LOCK-004); it proposes, the gate disposes.
    """

    hypothesis_id: str
    sleeve_id: str
    edge_id: str
    mechanism: str
    as_of: datetime
    params: dict[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.mechanism.strip():
            raise ValueError(
                "Hypothesis.mechanism is required and non-empty "
                "(edge charter rule: no mechanism statement -> no campaign)."
            )


@dataclass(frozen=True)
class CampaignCell:
    """One cell of a campaign grid (for BH-FDR accounting).

    ``verdict == "FAIL"`` marks the bury-on-fail target the cemetery writer
    consumes when the OVERALL gate FAILs. A threshold-grid campaign
    (PR-GATE-GRID-045) reports its whole family but marks exactly ONE cell
    "FAIL" (signal_id = the edge id, the grid in its metrics) -- the others
    carry "REPORTED" so a gate FAIL buries the edge once, never one row per
    threshold (a threshold value is not a signal).
    """

    cell_id: str
    signal_id: str
    sleeve_id: str
    verdict: str  # ADVANCE | FAIL | UNDERPOWERED | REPORTED (grid family, non-burial)
    p_value: float
    metrics: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class CampaignResult:
    """Output of running a campaign on the existing sims/strategy engines.

    Carries the raw per-event series the deterministic gate consumes -- the loop
    never recomputes metrics itself, it routes these into ``lib/afml/gates.py``.
    ``oos_*`` fields carry the mandatory disjoint out-of-sample confirmation
    window (#113 lesson); ``binom_p`` is the Stage-A drift-null binomial p the
    delta-1 confirmatory verdict consumes.
    """

    hypothesis_id: str
    sleeve_id: str
    correlation_id: str
    artifact_uri: str
    n_study: int
    # in-sample / full-campaign per-event series
    net_pnls: list[float]
    edges: list[float]
    event_times: list[datetime]
    # disjoint OOS confirmation window
    oos_net_stopfill: list[float]
    oos_event_times: list[datetime]
    binom_p: float
    # per-cell grid for BH-FDR accounting
    cells: list[CampaignCell] = field(default_factory=list)
    # Runner status. "ok" -> the gate disposes. A "blocked_on_data" /
    # "blocked_on_engine" status means the edge's trigger data is not in the
    # historical store (or no simulator is wired for the structure): the loop
    # records it to discovery_inbox and does NOT cemetery it (no fabricated
    # test). The runner NEVER computes an advancement verdict either way.
    status: str = "ok"
    blocked_reason: str = ""
    # PR-DATA-TRUST-048: the deterministic data-coverage report
    # (data_coverage.CoverageReport.as_dict()) the runner attaches when it
    # loaded real series. None (hermetic stubs / blocked results) means
    # coverage UNKNOWN -> the loop's FAIL branch buries exactly as pre-048.
    coverage: dict[str, object] | None = None
    # B3 (SESSION-27 add.18 B-queue; EDGE-15 audit findings 3/9): per-event
    # ticker labels for both legs — aligned with net_pnls /
    # oos_net_stopfill — and the OOS edge series (previously discarded at
    # the runner). The memo layer's per-ticker split (empirics) consumes
    # event_tickers; the artifact persists all three. None on results built
    # by pre-B3 constructors (hermetic fixtures) -> the empirics socket
    # falls back to the single pooled bucket exactly as before.
    event_tickers: list[str] | None = None
    oos_event_tickers: list[str] | None = None
    oos_edges: list[float] | None = None
    # PR-GATE-GLOBAL-MULTIPLICITY: provenance carried from the edge's
    # EdgeSpec.generated. Default False -> a curated/seed campaign whose n_study
    # is sourced exactly as today (byte-identical, golden-pinned). When True, the
    # loop deflates the gate against the cumulative generated-family multiplicity
    # (LOCK-035) before routing the campaign into the four-metric / delta-1 gate.
    generated: bool = False
    # P-2 (CONSOLIDATED_PLAN 2026-07-16): the CSCV Probability of Backtest
    # Overfitting diagnostic across a GRID campaign's cells (lib/afml/pbo.py,
    # AFML Ch 11). REPORT-ONLY -- it never feeds evaluate_gate, changes a
    # verdict, or touches a gate constant (LOCK-027). Rides the result exactly
    # as ``coverage`` does so the A1 writer can render the reported-diagnostic
    # line without re-parsing the artifact. None for single-threshold / blocked
    # campaigns (no grid family) -> the golden result pin is byte-identical
    # (the pin never serializes this field, same as ``coverage``/``generated``).
    pbo: dict[str, object] | None = None
    # R9(a) STAGED, INACTIVE (LOCK-035 amendment 002 D4). Per-event cross-trial
    # Sharpes -- the BLdP ``sigma_SR`` input -- and their MANDATORY unit tags.
    # The tags ride here as DATA rather than being hard-coded at the gate router
    # (agents/research/gate.py), so a future populator that fills the arrays but
    # forgets to tag them fails CLOSED inside
    # ``lib.afml.dsr.assert_trial_sharpe_units`` instead of being silently
    # blessed. Units MUST be ``dsr.TRIAL_SHARPE_UNITS`` ("per_event": mean/std
    # with ddof=1, NO annualization), sourced from campaign artifacts'
    # ``per_trial.<leg>.sharpe_per_event``
    # (agents/research/campaign_runner.py:121-141) -- NEVER from the activity
    # ledger's ``net_sharpe`` / ``oos_net_sharpe``, which are
    # sqrt(events/yr)-annualized (lib/afml/gates.py:266-274) and 4dp-rounded at
    # emission. All None (today, always) -> the gate uses the estimation-noise
    # fallback and is byte-identical; the golden result pin never serializes
    # these fields, same as ``coverage`` / ``generated`` / ``pbo``.
    trial_sharpes: list[float] | None = None
    oos_trial_sharpes: list[float] | None = None
    trial_sharpes_units: str | None = None
    trial_sharpes_periods_per_year: float | None = None
    # D1.3 (STAGED LOCK-027 amendment 001). The campaign's PRE-REGISTERED maximum
    # holding horizon in TRADING DAYS -- target DTE plus the management-hold
    # buffer -- carried from the hypothesis's EdgeSpec (``spec.h_max``) and
    # committed to the prereg BEFORE the campaign runs (``loop._write_prereg``).
    # It sets the Newey-West bandwidth ``L = 2 * h_max`` both gate legs use to
    # annualize the calendar-day-aggregated P&L series, and it is NEVER fitted
    # from the realized returns. None -> ``gates.DEFAULT_H_MAX_TRADING_DAYS``,
    # and which of the two was used is published on every verdict
    # (``h_max_declared``).
    h_max: int | None = None
    # B1 (R1 follow-through; SESSION-28 handoff): REPORT-ONLY population
    # accounting + the managed-pricing disclosure, riding the result exactly
    # as ``coverage``/``pbo`` do so the memo composer renders them without
    # re-parsing the artifact. ``population`` = {"cells": [{cell, gate,
    # discovery: {triggered, priced, sim_skipped, managed_censored,
    # managed_deferred_tranches}, oos: {...}}]} — ``gate`` marks the
    # GATE-CONSUMED representative cell (gate_idx; NOT the artifact cell
    # metrics' BH-survivor "selected", which is 0 for every cell on the
    # no-BH-survivor branch) and the managed buckets are
    # None (honestly absent) on unmanaged campaigns, never fabricated zeros.
    # ``managed_memo`` = the memo-facing echo of the artifact's managed
    # record (system, policy_sha256, reference_lots, units, censored/
    # deferred counts, PRICED-AT-EOD-MARKS, sensitivity sha). Neither feeds
    # evaluate_gate or any verdict; None (hermetic fixtures, blocked
    # results, pre-B1 constructors) -> the memo is byte-identical (the
    # golden result pin never serializes these fields, same as ``coverage``
    # / ``generated`` / ``pbo``).
    population: dict[str, object] | None = None
    managed_memo: dict[str, object] | None = None
    # B5 STAGE 1 (SESSION-29 add.9; decision packet §2.1): the binom_null
    # versioning block — {null_version: "v0-half" (0.5) | "v0-fixed"
    # (injected symmetric scalar), p0_discovery, p0_oos,
    # reported_drift?: <tape table, managed campaigns only>} — recording the
    # null the runner ACTUALLY used (today: the injectable 0.5 default on
    # both legs; ZERO gate change). REPORT-ONLY, rides the result exactly as
    # coverage/pbo do (the memo renderers read it; the artifact persists
    # it); None on pre-Stage-1 constructors -> every existing memo/report
    # byte-identical.
    binom_null: dict[str, object] | None = None

    @property
    def oos_net_unmanaged(self) -> list[float]:
        """HONEST ALIAS for ``oos_net_stopfill`` (BACKTEST_WFV_AUDIT G2(a)).

        The stored field name says "stopfill", but the series contains no stop
        mechanics: it is the hold-to-settlement (unmanaged) OOS net PnL — the
        sims price no stop path and ``spec.stops`` prose is display-only. The
        old name stays the stored, gate-read canonical field (``gate.py``
        reads ``campaign.oos_net_stopfill`` byte-identically); this property
        is the truthful vocabulary for new report-only consumers. See
        ``optionsr.agents.research.unpriced_management`` for the companion
        UNPRICED-MANAGEMENT flag and the (operator-option) reject mode.
        """
        return self.oos_net_stopfill


@dataclass(frozen=True)
class GateOutcome:
    """Deterministic advancement-gate result. The BINDING pass/fail (LOCK-030 D3).

    ``verdict`` is one of ADVANCE | FAIL | UNDERPOWERED. ``advanced`` is True only
    when the four-metric Stage-B gate ADVANCEs AND the disjoint-OOS delta-1
    confirmatory verdict SURVIVEs. No LLM can change this.
    """

    verdict: str
    advanced: bool
    underpowered: bool
    stage_b_verdict: str
    delta1_verdict: str
    metrics: dict[str, float] = field(default_factory=dict)
    reason: str = ""


@dataclass(frozen=True)
class BoardVerdict:
    """One Group C reviewer's verdict (role in {auditor, tester, risk}).

    ``errored`` distinguishes a reviewer that raised / could not be run (a
    Board-agent error -> critical halt) from a substantive CONCERNS/FAIL verdict.
    """

    role: str
    verdict: str  # PASS | CONCERNS | FAIL
    report_uri: str
    rationale: str = ""
    errored: bool = False

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"


@dataclass(frozen=True)
class BoardOutcome:
    """Aggregate of the three Board verdicts. Unanimous PASS is required."""

    verdicts: tuple[BoardVerdict, ...]

    @property
    def unanimous_pass(self) -> bool:
        roles = {v.role for v in self.verdicts}
        required = {"auditor", "tester", "risk"}
        return required <= roles and all(v.passed for v in self.verdicts)

    @property
    def dissent(self) -> tuple[BoardVerdict, ...]:
        return tuple(v for v in self.verdicts if not v.passed)


@dataclass(frozen=True)
class CycleOutcome:
    """Result of one loop cycle."""

    stage: str  # halted | skipped_no_mechanism | skipped_cemetery | skipped_retest_queue |
    # blocked | blocked_provisional_data | gate_fail | fail_provisional_data |
    # gate_underpowered | replication_blocked | board_blocked | falsified_blocked | promoted
    correlation_id: str
    hypothesis: Hypothesis | None = None
    gate: GateOutcome | None = None
    board: BoardOutcome | None = None
    campaign: CampaignResult | None = None
    prereg_path: str | None = None
    promoted: bool = False
    auto_promotion_record: str | None = None
    halt_reason: str = ""
    # R1 falsification-audit verdict (FalsificationVerdict.as_dict()), attached on
    # the ADVANCE path when the audit ran. REPORT-ONLY: default None -> the field
    # is never serialized by existing golden pins (same posture as coverage / pbo
    # / generated), so a promoting cycle with the audit OFF is byte-identical.
    falsification: dict[str, object] | None = None
    # A2 independent replication report (ReplicationReport.as_dict() in
    # production). A gate-ADVANCE survivor cannot reach the Board unless this
    # verdict is REPRODUCED when the replication seam is wired.
    replication: dict[str, object] | None = None
