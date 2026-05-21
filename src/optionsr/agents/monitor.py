"""Monitor Agent — drift detection and runtime-health emission.

This module implements the LOCK-006 §3 SOFT-tier ``regime_agreement_soft_fail``
emission on top of the scaffold landed in PR-P.2.6.0 (squash ``951e688``).

On every paper-trade bar, ``on_paper_trade_bar`` reads the live regime
artifact's last CPCV fold agreement from the registry.  When that value falls
in [0.60, 0.70) (SOFT tier), it emits a structured log event via
``lib.structured_log.emit_event``.  PASS tier (>=0.70) is silent; HARD tier
(<0.60) is runtime-silent and enforced at promotion time by ``promote.py``
(a separate Lead-Infra concern).

Drift-detection logic (CUSUM / Page-Hinkley / SPRT per manual §390) is NOT
implemented in this PR; the ``on_paper_trade_bar`` hook carries only the
LOCK-006 §3 emission for now.

Cross-group references:
    - LOCK-001: three-group invariants (Lead-Runtime allow-list).
    - LOCK-002: registry read-only; Monitor Agent does not write the registry.
    - LOCK-006 §3: three-tier disagreement handling (PASS / SOFT / HARD).
    - LOCK-007: one-way import chain.  This module imports from ``lib/`` only;
                no lateral imports from ``sleeves/``, ``signals/``,
                ``indicators/``, or ``validation/``.

``BarEvent`` is defined locally as a Protocol.  If a sibling agent needs the
same shape, promote it to ``optionsr.contracts.BarEvent`` (LOCK-003) in a
Lead-Platform PR.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol, runtime_checkable

from optionsr.lib.registry import load_entry
from optionsr.lib.structured_log import emit_event

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LOCK-006 §3 disagreement-handling thresholds (PR-P.2.4 squash 9956847).
# PASS tier: agreement >= 0.70 -> silent.
# SOFT tier: 0.60 <= agreement < 0.70 -> emit regime_agreement_soft_fail on every bar.
# HARD tier: agreement < 0.60 -> promotion-time quarantine (NOT runtime --
#   separate promote.py concern).
# ---------------------------------------------------------------------------
REGIME_AGREEMENT_SOFT_LOW = 0.60  # inclusive — SOFT tier starts here
REGIME_AGREEMENT_PASS_LOW = 0.70  # inclusive — PASS tier starts here

# Hard-coded for v0_1_0.  When a second regime artifact ships, glob regime_v*
# and pick the one with the most recent promoted_at; or require a single
# `live_regime: <key>` pointer in the registry.
# TODO(regime_v0_2_0): when a second regime artifact ships, glob regime_v* and
# pick the entry with the most recent promoted_at, or add a live_regime pointer
# in registry.yaml, rather than hard-coding this key.
LIVE_REGIME_ARTIFACT_KEY = "regime_v0_1_0"


@runtime_checkable
class BarEvent(Protocol):
    """Per-bar event from the paper-trade runtime.

    Defined locally as a ``@runtime_checkable`` Protocol so consumers in
    ``agents/`` can use ``isinstance`` checks without cross-guild contract
    churn.  If a sibling agent needs the same shape, promote to
    ``optionsr.contracts.BarEvent`` (LOCK-003) in a Lead-Platform PR.
    """

    @property
    def timestamp(self) -> datetime: ...


@dataclass(frozen=True)
class _MinimalBar:
    """Minimal BarEvent implementation for tests and early consumers.

    Production runtime should construct a richer event from the broker /
    LangGraph layer; this stub gives the Monitor Agent a concrete callable
    target for offline testing.
    """

    timestamp: datetime


class MonitorAgent:
    """Runtime monitor for drift detection and structured-event emission.

    Per-bar entry point: ``on_paper_trade_bar(bar)``.  On every bar, the
    Monitor Agent checks the live regime artifact's last CPCV fold agreement
    against the LOCK-006 §3 three-tier thresholds and emits a structured log
    event when in the SOFT tier [0.60, 0.70).

    The constructor accepts a ``slot`` keyword parameter to control which
    registry slot is read (default ``"current_paper"``).  This makes it
    straightforward to test with fixture registries and to wire a live-slot
    monitor in future.

    Subclasses may override ``on_paper_trade_bar`` to inject additional
    monitoring behaviour without modifying this base class.
    """

    def __init__(self, *, slot: str = "current_paper") -> None:
        self._slot = slot
        self._logger = logger  # subclasses may override for testing

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_live_regime_last_fold_agreement(
        self,
    ) -> tuple[str, float, int] | None:
        """Return ``(artifact_version, last_fold_agreement, fold_id)`` for the
        live regime artifact's last CPCV fold, or ``None`` if the registry
        entry or ``per_fold_metrics`` field is absent / empty.

        The "last fold" is the final element of ``agreement_pct_by_fold`` —
        the most recent held-out CPCV fold, which is the strongest signal for
        current market-regime fit per LOCK-006 §3.

        Registry reads happen on every call (no caching).  ``load_entry``
        parses a small YAML file and is not on any hot path.  If profiling
        later shows this is a bottleneck, add a TTL cache keyed on the
        registry file's mtime in a follow-up PR.  The read-every-bar pattern
        is preferred here because it guarantees a manual registry edit (e.g.
        a PR-P.2.5-style per_fold update) is picked up automatically without
        a process restart.
        """
        try:
            entry = load_entry(self._slot, LIVE_REGIME_ARTIFACT_KEY)
        except RuntimeError:
            # Slot or key absent, or entry is not a dict — silent, return None.
            return None
        per_fold = entry.get("per_fold_metrics", {}).get("agreement_pct_by_fold")
        if not per_fold:
            return None
        last_idx = len(per_fold) - 1
        return (LIVE_REGIME_ARTIFACT_KEY, float(per_fold[last_idx]), last_idx)

    # ------------------------------------------------------------------
    # Per-bar hook
    # ------------------------------------------------------------------

    def on_paper_trade_bar(self, bar: BarEvent) -> None:
        """Per-bar hook called by the paper-trade runtime.  Emits the
        ``regime_agreement_soft_fail`` structured event when the live regime
        artifact's last CPCV fold agreement falls in the SOFT range
        [0.60, 0.70) per LOCK-006 §3.

        Design decisions (all three documented per handoff §132):

        1. **Rate limiting:** literal-every-bar emission per LOCK-006 §3
           wording.  Downstream consumers deduplicate / aggregate as needed.
           ~390 events per RTH session per ticker; flag for follow-up if log
           volume becomes a problem.

        2. **``bar_ts`` field:** included as ISO-8601 string.  LOCK-006 §3
           lists ``artifact_version, agreement_pct, fold_id`` but without
           ``bar_ts`` the events are not replayable.  Reviewer may drop in a
           follow-up if objectionable.

        3. **Multi-version glob:** ``LIVE_REGIME_ARTIFACT_KEY`` is hard-coded
           to ``regime_v0_1_0`` with a ``TODO(regime_v0_2_0)`` comment above.

        PASS tier (>=0.70) and HARD tier (<0.60) are silent at runtime;
        HARD is enforced at promotion time by ``promote.py``, not here.
        """
        info = self._get_live_regime_last_fold_agreement()
        if info is None:
            return  # no live regime artifact or per_fold field absent — silent

        artifact_version, last_fold_agreement, fold_id = info

        if REGIME_AGREEMENT_SOFT_LOW <= last_fold_agreement < REGIME_AGREEMENT_PASS_LOW:
            # SOFT tier: 0.60 <= agreement < 0.70 — emit on every bar.
            emit_event(
                self._logger,
                "regime_agreement_soft_fail",
                artifact_version=artifact_version,
                agreement_pct=last_fold_agreement,
                fold_id=fold_id,
                bar_ts=bar.timestamp.isoformat(),
            )
        # PASS tier (>=0.70): silent.
        # HARD tier (<0.60): runtime-silent; enforcement is at promote.py time
        #   (registry quarantine).  Out of scope for this PR.
