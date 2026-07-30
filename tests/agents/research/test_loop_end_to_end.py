"""CHARACTERISATION suite: what the research loop DOES, end to end, at each n_study.

This suite is not a correctness suite. It pins observed behaviour — including
where the loop refuses to advance — so that any change to that behaviour is
LOUD. Nothing here may be "fixed" by editing ``lib/afml/gates.py``: the gate
constants are LOCK-027 property and this file only records their consequences.

WHY IT EXISTS
-------------
The operator asked to "test with a hypothesis we know would pass, to see if it
passed, and other variations". Before this file the repo had exactly one
known-good-hypothesis test — ``tests/agents/research/test_gate.py``'s
``test_strong_edge_advances`` — and it (a) called ``evaluate_gate`` directly
rather than the loop, and (b) built its fixture with ``n_study=1``::

    $ grep -Hn "n_study" tests/agents/research/test_gate.py
    tests/agents/research/test_gate.py:35:        n_study=1,
    tests/agents/research/test_gate.py:53:        n_study=1,

``n_study=1`` is the ONE value at which the False-Strategy-Theorem power floor
is exactly zero (``false_strategy_min_backtest_length`` returns ``0.0`` for
``n_trials == 1``; see its docstring at
``src/optionsr/lib/afml/minbtl.py:115``). It is a REACHABLE value — the runner
assigns it to a bare single-threshold campaign
(``campaign_runner.py:443``) — but it is precisely the case that carries no
multiplicity deflation at all.

Every PRE-REGISTERED GRID campaign instead gates at ``n_study = len(grid)``
(``campaign_runner.py:665``), and every grid this repo defines or has
adjudicated is at least 3 wide. The three curated backlog grids are 5 wide::

    $ grep -Hn "trigger_threshold_grid=(" src/optionsr/agents/research/edge_backlog.py
    src/optionsr/agents/research/edge_backlog.py:319:            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),
    src/optionsr/agents/research/edge_backlog.py:376:            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),
    src/optionsr/agents/research/edge_backlog.py:431:            trigger_threshold_grid=(50.0, 55.0, 60.0, 65.0, 70.0),

and the seven generated campaigns already adjudicated ran at 5/4/4/4/3/3/4::

    $ git show HEAD:optionsr_logs/generated_trial_manifest.json | python3 -c \
        "import sys,json;d=json.load(sys.stdin);print([h['grid_size'] for h in d['history']], d['n_configurations'])"
    [5, 4, 4, 4, 3, 3, 4] 27

A GENERATED edge is deflated further still: the loop floors its ``n_study`` at
the cumulative family count (27 configurations committed so far, plus the
current campaign's own grid), putting it at 30 or above.

Driving the SAME strong-edge fixture through the real
``optionsr.agents.research.loop.run_cycle``, this suite records that the loop
promotes at ``n_study`` 1 and 2 and returns ``gate_underpowered`` at 3, 4, 5
and 7 — so **on this fixture the loop advances only at n_study values below
every grid the repo defines**. In other words the only demonstrated path to a
promotion is a campaign that searched one or two configurations. That is the
property pinned here, not a bug this suite tries to fix.

WHAT MAKES THE CLIFF DIAGNOSABLE
--------------------------------
The refusal is a pure function of the EVENT-SERIES SPAN. ``stage_b_gate`` marks
a cell underpowered when ``n_events < min_btl_events``, and ``min_btl_events``
is ``false_strategy_min_backtest_length(n_trials=n_study,
target_annual_sharpe=SHIP_SHARPE_MIN, periods_per_year=events_per_year)``, where
``events_per_year`` is itself ``n_events / span_years``. The ``n_events`` factor
cancels, so the condition reduces exactly to::

    span_years < minBTL_years(n_study)

The tests below demonstrate all three halves of that claim against the real
code: lengthening the span moves the boundary, adding events at the same span
does not, and multiplying the edge strength by 100 does not.

D1 (STAGED LOCK-027 amendment 001) does NOT touch this reduction: it changes the
Sharpe/DSR STATISTIC, not the minBTL precondition, and ``events_per_year`` still
reads the per-event series. What D1 did move in this file is the ECONOMIC leg —
the fixture's monotone-ramp P&L no longer clears ``SHIP_SHARPE_MIN`` once the
span is stretched, so two tests that used to demonstrate the span claim VIA a
promotion now demonstrate it directly on ``min_btl_events``. Each carries a
"RE-MEASURED under D1" block naming the old and new numbers.

HERMETICITY / WHAT IS NOT EXERCISED
-----------------------------------
No network, no S3, no LLM, no real kill file: every seam is a local stub and
every path is under ``tmp_path``. The following production stages are therefore
NOT exercised here, and are named rather than faked:

* the real ``CampaignRunner`` (reads the S3 research lake) — stubbed;
* ``prereg_commit_fn`` (a real ``git`` commit) — left ``None``, which the loop
  records as ``research.prereg_commit_failed`` (see
  ``test_loop.py::test_prereg_attestation_requires_a_real_commit``);
* the three-Opus Board — stubbed reviewers returning a fixed verdict;
* ``replication_fn`` / ``falsification_audit_fn`` / ``memo_fn`` — left ``None``
  (inert seams), so ``replication_blocked`` and ``falsified_blocked`` are out of
  scope for this file.

``run_cycle`` does touch the real checkout in three best-effort, never-raising
places while writing the prereg: ``git rev-parse HEAD`` (``loop.py:228``), the
``config/costs.yaml`` digest (``loop.py:248``), and
``config/sigma_sr_empirical.yaml`` via ``sigma_sr_empirical_binding()``. The
last is ``binding: false`` today::

    $ grep -Hn "^binding" config/sigma_sr_empirical.yaml
    config/sigma_sr_empirical.yaml:41:binding: false

Flipping it would halt every cycle in this suite, which is the intended
fail-closed behaviour of ``loop.py:873`` and not a defect in these tests.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from optionsr.agents.research.controls import SafetyControls
from optionsr.agents.research.loop import LoopConfig, run_cycle
from optionsr.agents.research.spend_ledger import LlmSpendLedger
from optionsr.agents.research.types import (
    BoardVerdict,
    CampaignCell,
    CampaignResult,
    CycleOutcome,
    Hypothesis,
)
from optionsr.lib.activity_log import read_activity
from optionsr.lib.afml.gates import (
    SHIP_AUC_MIN,
    SHIP_DSR_MIN,
    SHIP_PATH_IC_MIN,
    SHIP_SHARPE_MIN,
)

_NOW = datetime(2026, 6, 8, 12, 0, tzinfo=UTC)
_START = datetime(2023, 1, 2, tzinfo=UTC)

#: Grid sizes of every generated campaign the fund has actually adjudicated,
#: transcribed from the tracked manifest so this suite stays hermetic::
#:
#:     $ git show HEAD:optionsr_logs/generated_trial_manifest.json \
#:           | python3 -c "import sys,json;print([h['grid_size'] for h in json.load(sys.stdin)['history']])"
#:     [5, 4, 4, 4, 3, 3, 4]
#:
#: The three curated backlog grids are also 5 wide
#: (``edge_backlog.py:319``, ``:376``, ``:431``), so 5 is already covered and
#: the distinct grid widths in play are exactly {3, 4, 5}. ``n_study`` is
#: ``len(grid)`` for a grid campaign
#: (``src/optionsr/agents/research/campaign_runner.py:665``).
REAL_GRID_SIZES = (5, 4, 4, 4, 3, 3, 4)
REALISTIC_N_STUDY = tuple(sorted(set(REAL_GRID_SIZES)))  # (3, 4, 5)

#: Cumulative generated-family configuration count committed at HEAD (same
#: command as above, field ``n_configurations``). The loop floors a GENERATED
#: campaign's n_study at ``max(local_grid, family_count)``
#: (``src/optionsr/agents/research/loop.py:846``), and the family count INCLUDES
#: the current campaign, so the next 4-cell generated grid gates at 27 + 4 = 31.
COMMITTED_GENERATED_CONFIGURATIONS = 27


# --- synthetic fixtures ------------------------------------------------------


def _times(n: int, step_days: float = 1.0) -> list[datetime]:
    return [_START + timedelta(days=i * step_days) for i in range(n)]


def _strong_edge(
    *,
    n_events: int = 240,
    step_days: float = 1.0,
    n_study: int = 1,
    pnl_scale: float = 1.0,
    generated: bool = False,
) -> CampaignResult:
    """A KNOWN-GOOD campaign: the same shape as ``test_gate.py::_strong_edge``.

    Monotone edges in [0.05, 0.95] with net pnl tracking ``edge - 0.2`` (so the
    edge perfectly orders the outcome) and a positive low-variance OOS series.
    On the default 240-daily-event series the real gate measures AUC 1.0,
    path-IC 1.0, DSR 0.9986 and HAC net Sharpe 3.7040 — every one of the four
    ship metrics clears its LOCK-027 threshold (asserted in
    :func:`test_underpowered_cycle_had_all_four_ship_metrics_cleared`).

    D1 CAVEAT (STAGED LOCK-027 amendment 001). ``net_pnls`` here is a MONOTONE
    RAMP, i.e. a perfectly serially dependent series. The pre-D1 statistic read
    it as 240 independent observations and reported a Sharpe ~6x the HAC one;
    D1's Newey-West denominator prices the dependence and the published
    ``concurrency_ratio`` (5.9331) says so on every verdict.

    RE-CUT under STAGED LOCK-027 amendment 003 (the offset was ``edge - 0.4``,
    HAC Sharpe 1.2347). Once the DSR leg is standardized by the SAME long-run
    variance, one year of a HAC-Sharpe-1.23 series prices at DSR
    ~Phi(1.0) = 0.8404 < SHIP_DSR_MIN — the one-year window's information
    floor (am-001 §6 N2), now visible through a correctly sized DSR. The old
    fixture was "known good" only under a variance that ignored dependence; a
    fixture that must represent a genuinely PROMOTABLE edge therefore carries
    a larger true mean (offset 0.2 -> DSR 0.9986 at n_study 1, 0.9833 at 3).
    This is the opposite of fitting the fixture to the gate: the old outcomes
    do not reappear — the stretched-span arm now PROMOTES (its HAC Sharpe
    1.8520 and DSR clear honestly), where the old fixture's stretched arm
    failed the Sharpe leg at 0.6173. The old numbers are preserved in the
    amendment-003 record §5 as the fixture-finding.
    """
    edges = [0.05 + 0.9 * (i / (n_events - 1)) for i in range(n_events)]
    net = [pnl_scale * 0.04 * (e - 0.2) for e in edges]
    oos = [pnl_scale * (0.012 + 0.001 * math.sin(i)) for i in range(n_events)]
    stamps = _times(n_events, step_days)
    return CampaignResult(
        hypothesis_id="H-KNOWN-GOOD",
        sleeve_id="EDGE-KNOWN-GOOD",
        correlation_id="CAMP-fixed",
        artifact_uri="file:///synthetic/known-good.json",
        n_study=n_study,
        net_pnls=net,
        edges=edges,
        event_times=stamps,
        oos_net_stopfill=oos,
        oos_event_times=stamps,
        binom_p=0.0001,
        generated=generated,
        cells=[
            CampaignCell(
                cell_id="c1",
                signal_id="EDGE-KNOWN-GOOD",
                sleeve_id="EDGE-KNOWN-GOOD",
                verdict="FAIL",
                p_value=0.4,
            )
        ],
    )


def _no_edge(*, n_events: int = 240, step_days: float = 1.0, n_study: int = 1) -> CampaignResult:
    """A KNOWN-BAD campaign: pure noise, the same shape as ``test_gate.py::_no_edge``.

    Edges and pnl are uncorrelated deterministic oscillators with ~zero mean,
    and ``binom_p=0.9`` denies the delta-1 binomial leg. Nothing about this
    fixture should ever advance; a test here failing "upward" is a
    false-positive leak in the gate, not good news.
    """
    edges = [0.5 + 0.4 * math.sin(i) for i in range(n_events)]
    net = [0.01 * math.cos(i * 1.7) for i in range(n_events)]
    stamps = _times(n_events, step_days)
    return CampaignResult(
        hypothesis_id="H-KNOWN-BAD",
        sleeve_id="EDGE-KNOWN-BAD",
        correlation_id="CAMP-fixed",
        artifact_uri="file:///synthetic/known-bad.json",
        n_study=n_study,
        net_pnls=net,
        edges=edges,
        event_times=stamps,
        oos_net_stopfill=net,
        oos_event_times=stamps,
        binom_p=0.9,
        cells=[
            CampaignCell(
                cell_id="c1",
                signal_id="EDGE-KNOWN-BAD",
                sleeve_id="EDGE-KNOWN-BAD",
                verdict="FAIL",
                p_value=0.4,
            )
        ],
    )


# --- stubs (the established idiom from test_loop.py / test_loop_team_wiring.py) ---


@dataclass
class _StubAgent:
    hypothesis: Hypothesis | None

    def propose(
        self, *, backlog: Sequence[str], cemetery_signal_ids: Sequence[str]
    ) -> Hypothesis | None:
        return self.hypothesis


@dataclass
class _StubRunner:
    result: CampaignResult

    def run(self, hypothesis: Hypothesis, *, regime_conditioning: bool) -> CampaignResult:
        return self.result


@dataclass
class _StubReviewer:
    verdict: str = "PASS"

    def review(self, *, role: str, context: str) -> BoardVerdict:
        return BoardVerdict(role=role, verdict=self.verdict, report_uri=f"stub://{role}")


@dataclass
class _RecordingPromote:
    calls: list[dict] = field(default_factory=list)

    def __call__(self, **kwargs: object) -> None:
        self.calls.append(kwargs)


@dataclass
class _RecordingReport:
    calls: list[dict] = field(default_factory=list)

    def __call__(self, **kwargs: object) -> Path:
        self.calls.append(kwargs)
        return Path("/synthetic/report.md")


def _hypothesis_for(campaign: CampaignResult) -> Hypothesis:
    return Hypothesis(
        hypothesis_id=campaign.hypothesis_id,
        sleeve_id=campaign.sleeve_id,
        edge_id=campaign.sleeve_id,
        mechanism="synthetic characterisation fixture; no economic claim is made",
        as_of=_NOW,
    )


def _config(
    tmp_path: Path,
    campaign: CampaignResult,
    *,
    promote_fn: _RecordingPromote | None = None,
    report_fn: _RecordingReport | None = None,
    generated_family_count_fn: object | None = None,
) -> LoopConfig:
    """A hermetic LoopConfig driving the REAL gate.

    ``gate_fn`` is deliberately NOT overridden — that is the whole point of this
    suite. ``test_loop.py`` injects a canned ``GateOutcome`` to exercise the
    promotion/halt plumbing; here the default ``gate_fn=evaluate_gate``
    (``src/optionsr/agents/research/loop.py:145``) adjudicates the synthetic
    series for real.

    The kill file is ``tmp_path / "KILL"`` and never the repo's
    ``optionsr_logs/research/KILL``: this suite must not couple to the live
    loop's pause state in either direction.
    """
    return LoopConfig(
        hypothesis_agent=_StubAgent(_hypothesis_for(campaign)),  # type: ignore[arg-type]
        campaign_runner=_StubRunner(campaign),  # type: ignore[arg-type]
        reviewers={r: _StubReviewer() for r in ("auditor", "tester", "risk")},
        promote_fn=promote_fn or _RecordingPromote(),
        controls=SafetyControls(
            enabled=True,
            kill_file=tmp_path / "KILL",
            promotion_cap=5,
            cap_state_file=tmp_path / "cap.json",
            # HERMETICITY: SafetyControls falls back to
            # ``LlmSpendLedger(resolve_spend_ledger_path())`` when this is None
            # (``controls.py`` — the ``self.llm_spend_ledger or ...`` line in the
            # monthly-status helper), which reads a LIVE runtime path. That is
            # the same coupling PR #310 removed from the loop-cycle drivers for
            # the KILL file: a real spend history could halt this suite for a
            # reason unrelated to anything under test. Pin an empty ledger under
            # tmp_path so the budget rail is exercised, not inherited.
            llm_spend_ledger=LlmSpendLedger(tmp_path / "llm_spend_ledger.jsonl"),
        ),
        backlog=[campaign.sleeve_id],
        prereg_dir=tmp_path / "prereg",
        cemetery_path=tmp_path / "cemetery.parquet",
        auto_promo_dir=tmp_path / "auto_promo",
        needs_human_review_dir=tmp_path / "needs_review",
        activity_root=tmp_path / "activity",
        report_fn=report_fn,  # type: ignore[arg-type]
        discovery_inbox_path=tmp_path / "discovery_inbox.md",
        cid_factory=lambda: "CAMP-fixed",
        now_fn=lambda: _NOW,
        generated_family_count_fn=generated_family_count_fn,  # type: ignore[arg-type]
    )


def _legs(out: CycleOutcome) -> tuple[str, str]:
    """``(stage_b_verdict, delta1_verdict)`` — WHICH leg refused."""
    assert out.gate is not None, f"stage {out.stage} produced no gate result"
    return out.gate.stage_b_verdict, out.gate.delta1_verdict


def _all_activity(activity_root: Path) -> list[dict]:
    """Every research activity record under ``activity_root``, whatever day it landed on.

    ``log_activity`` keys its JSONL day-file by the WALL-CLOCK emission date
    (``ts = _utc_now_iso_ms()`` at ``activity_log.py:217``, sliced to a day at
    ``activity_log.py:238``), not by ``cfg.now_fn``, so reading a hard-coded
    ``_NOW``-derived day would find nothing and a ``datetime.now()``-derived one
    would flake across midnight. Globbing the tmp-path domain directory is exact
    and clock-independent.
    """
    domain_dir = activity_root / "research"
    records: list[dict] = []
    for day_file in sorted(domain_dir.glob("*.jsonl")):
        records.extend(read_activity("research", day_file.stem, activity_root=activity_root))
    return records


# =============================================================================
# A. The known-GOOD hypothesis, swept across n_study
# =============================================================================

#: Observed ``(stage, gate.verdict, stage_b_verdict, delta1_verdict)`` for the
#: 240-daily-event known-good fixture at each n_study, measured by running
#: ``run_cycle`` with the real gate. The 1/2 -> 3 transition is the cliff this
#: whole file exists to make visible.
KNOWN_GOOD_BY_N_STUDY: dict[int, tuple[str, str, str, str]] = {
    1: ("promoted", "ADVANCE", "ADVANCE", "SURVIVE"),
    2: ("promoted", "ADVANCE", "ADVANCE", "SURVIVE"),
    3: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    4: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    5: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    7: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
}


@pytest.mark.parametrize("n_study", sorted(KNOWN_GOOD_BY_N_STUDY))
def test_known_good_hypothesis_outcome_by_n_study(tmp_path: Path, n_study: int) -> None:
    """The operator's question, answered executably at the LOOP level.

    A hypothesis we KNOW is good (perfect edge ordering, HAC-annualised Sharpe
    3.7040 on the dense series — 21.9763 under the pre-D1 ``sqrt(events/yr)``
    reading, also published — HAC DSR 0.9986) is driven through the full
    ``run_cycle``. It reaches ``promoted`` at n_study 1 and 2 and
    ``gate_underpowered`` at 3, 4, 5 and 7. RE-MEASURED under D1 and again
    under amendment 003: this table itself is UNCHANGED, because at the dense
    1-day spacing the (re-cut, see ``_strong_edge``) fixture still clears
    every ship metric.

    Breaking this table means the loop's disposition of a maximal-strength edge
    changed. If it moved UPWARD (an UNDERPOWERED row becoming ``promoted``) that
    is the LOCK-027 power-floor amendment landing and this table should be
    re-measured, not patched by hand. If it moved DOWNWARD (a ``promoted`` row
    regressing) something broke a working path.
    """
    stage, verdict, stage_b, delta1 = KNOWN_GOOD_BY_N_STUDY[n_study]
    promote = _RecordingPromote()
    out = run_cycle(_config(tmp_path, _strong_edge(n_study=n_study), promote_fn=promote))

    assert out.stage == stage
    assert out.gate is not None
    assert out.gate.verdict == verdict
    assert _legs(out) == (stage_b, delta1)
    assert out.promoted is (stage == "promoted")
    assert len(promote.calls) == (1 if stage == "promoted" else 0)


def test_known_good_advances_only_below_every_realistic_grid_size(tmp_path: Path) -> None:
    """The headline: no GRID campaign's n_study is in the advancing set.

    ``n_study`` for a grid campaign is ``len(trigger_threshold_grid)``
    (``src/optionsr/agents/research/campaign_runner.py:665``) and every grid
    this repo defines or has adjudicated is at least 3 wide
    (:data:`REAL_GRID_SIZES`, plus the three 5-wide curated backlog grids at
    ``edge_backlog.py:319``, ``:376``, ``:431``). The set of n_study values at
    which this maximal-strength fixture promotes is exactly {1, 2} — disjoint
    from {3, 4, 5}.

    ``n_study=1`` remains reachable for a bare single-threshold campaign
    (``campaign_runner.py:443``), so this is not a claim that promotion is
    impossible; it is a claim that promotion has only ever been DEMONSTRATED for
    a search of one or two configurations.
    """
    advancing = {n for n, row in KNOWN_GOOD_BY_N_STUDY.items() if row[0] == "promoted"}
    assert advancing == {1, 2}
    assert advancing.isdisjoint(REALISTIC_N_STUDY)
    # and the claim is measured, not just tabulated:
    for n_study in sorted(advancing):
        out = run_cycle(_config(tmp_path / f"adv{n_study}", _strong_edge(n_study=n_study)))
        assert out.stage == "promoted", n_study


# =============================================================================
# B. The known-BAD hypothesis (pure noise) — must never advance
# =============================================================================

KNOWN_BAD_BY_N_STUDY: dict[int, tuple[str, str, str, str]] = {
    1: ("gate_fail", "FAIL", "FAIL", "FAIL"),
    2: ("gate_fail", "FAIL", "FAIL", "FAIL"),
    3: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    4: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    5: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
    7: ("gate_underpowered", "UNDERPOWERED", "UNDERPOWERED", "UNDERPOWERED"),
}


@pytest.mark.parametrize("n_study", sorted(KNOWN_BAD_BY_N_STUDY))
def test_known_bad_hypothesis_never_advances(tmp_path: Path, n_study: int) -> None:
    """A no-edge fixture must NOT advance at any n_study — a false-positive leak.

    Note the disposition SPLIT this pins: at n_study 1 and 2 the loop reaches a
    definitive ``gate_fail`` (and buries the cell), while from 3 upward the same
    noise is merely ``gate_underpowered`` — no FAIL, no cemetery row (LOCK-027,
    ``loop.py:992``). So the power floor does not only block good edges from
    promoting; it also stops the fund from ever KILLING a bad one at the
    n_study values it actually uses. Both halves of that are pinned here.
    """
    stage, verdict, stage_b, delta1 = KNOWN_BAD_BY_N_STUDY[n_study]
    promote = _RecordingPromote()
    out = run_cycle(_config(tmp_path, _no_edge(n_study=n_study), promote_fn=promote))

    assert out.stage == stage
    assert out.gate is not None
    assert out.gate.verdict == verdict
    assert out.gate.advanced is False
    assert _legs(out) == (stage_b, delta1)
    assert out.promoted is False
    assert promote.calls == []
    assert out.auto_promotion_record is None
    assert out.board is None  # the Board is never consulted on a non-ADVANCE


def test_known_bad_never_advances_once_the_power_floor_is_satisfied(tmp_path: Path) -> None:
    """The no-edge fixture stays refused even when the power floor is satisfied.

    Section C shows the power floor is a span condition; this test removes the
    floor entirely (a 4x-longer span at n_study 3/4/5) so the four-metric ship
    rule is the ONLY thing left standing between noise and promotion. It holds:
    the verdict flips from UNDERPOWERED to a definitive FAIL, never to ADVANCE.
    """
    for n_study in REALISTIC_N_STUDY:
        out = run_cycle(
            _config(tmp_path / f"bad{n_study}", _no_edge(step_days=4.0, n_study=n_study))
        )
        assert out.stage == "gate_fail", n_study
        assert out.gate is not None
        assert out.gate.advanced is False
        assert _legs(out) == ("FAIL", "FAIL"), n_study


# =============================================================================
# C. The boundary — a function of the event-series SPAN, not of edge strength
# =============================================================================


def test_boundary_is_between_n_study_two_and_three_for_a_240_day_span(tmp_path: Path) -> None:
    """Pin the exact cliff, and the arithmetic that produces it.

    240 daily events span 239 days = 0.6543 years. ``stage_b_gate`` refuses when
    ``n_events < min_btl_events`` (``gates.py:503``); the measured
    ``min_btl_events`` is 99.084 at n_study 2 (below 240 -> powered) and 266.749
    at n_study 3 (above 240 -> UNDERPOWERED). Those two numbers ARE the cliff.
    """
    powered = run_cycle(_config(tmp_path / "n2", _strong_edge(n_study=2)))
    assert powered.stage == "promoted"
    assert powered.gate is not None
    assert powered.gate.metrics["n_events"] == 240.0
    assert powered.gate.metrics["min_btl_events"] == pytest.approx(99.084, abs=0.01)
    assert powered.gate.metrics["min_btl_events"] < powered.gate.metrics["n_events"]

    refused = run_cycle(_config(tmp_path / "n3", _strong_edge(n_study=3)))
    assert refused.stage == "gate_underpowered"
    assert refused.gate is not None
    assert refused.gate.metrics["n_events"] == 240.0
    assert refused.gate.metrics["min_btl_events"] == pytest.approx(266.749, abs=0.01)
    assert refused.gate.metrics["min_btl_events"] > refused.gate.metrics["n_events"]


def test_lengthening_the_span_moves_the_boundary(tmp_path: Path) -> None:
    """The cliff is a SPAN cliff: stretch the same 240 events and it moves.

    Same fixture, same 240 events, same edge strength — only the spacing between
    event timestamps changes from 1 day to 4 days (span 0.6543y -> 2.6174y).
    At n_study 3, 4, 5 and 7 the minBTL floor stops binding: the loop stops
    REFUSING and starts ADJUDICATING.

    This is what makes the refusal diagnosable rather than mysterious: the fix
    for an UNDERPOWERED campaign is a longer event history, not a stronger
    signal. It also shows the cliff has not been removed, only relocated — at
    the stretched span the loop refuses again from n_study 11 upward
    (minBTL_years(11) = 2.6315 > 2.6174).

    RE-MEASURED under D1 (STAGED LOCK-027 amendment 001), and AGAIN under
    amendment 003 with the re-cut fixture (see ``_strong_edge``):

    * The span claim this test exists to make is UNTOUCHED and is asserted
      DIRECTLY — ``min_btl_events`` crosses ``n_events`` at exactly the same
      place, because neither amendment changes any minBTL input
      (``events_per_year`` still reads the per-event series).
    * Under D1 with the OLD fixture (offset 0.4, stretched-span HAC Sharpe
      0.6173 < SHIP_SHARPE_MIN) the adjudication arm was ``gate_fail`` at
      every n_study. The amendment-003 re-cut raises the fixture's true mean
      (offset 0.2), so the stretched-span series reports HAC Sharpe **1.8520**
      and the arm recovers its ORIGINAL claim at n_study 3-5: the floor stops
      binding and the loop stops refusing and PROMOTES (DSR 0.9833 / 0.9730 /
      0.9630 at n_study 3/4/5 — the multiplicity deflation visibly eating the
      margin). At **n_study 7 the deflation itself crosses the threshold**
      (DSR 0.9443 < SHIP_DSR_MIN) and the arm is ``gate_fail`` — under
      amendment 003 the family-size hurdle has real teeth on the HAC basis,
      where the pre-003 saturated DSR (~1.0) made the deflation invisible.
      Measured, all values, through the real gate at ``h_max=21`` / ``L=42``.
    * The refusal boundary itself never moved in either direction: n_study 3-7
      refuse at the dense span, and n_study 11 still refuses at the stretched
      span, under both fixtures and both amendments.
    """
    stretched_dsr = {3: 0.9833, 4: 0.9730, 5: 0.9630, 7: 0.9443}
    for n_study in (3, 4, 5, 7):
        short = run_cycle(_config(tmp_path / f"s{n_study}", _strong_edge(n_study=n_study)))
        assert short.stage == "gate_underpowered", n_study
        assert short.gate is not None
        assert short.gate.metrics["min_btl_events"] > short.gate.metrics["n_events"], n_study

        long = run_cycle(
            _config(tmp_path / f"l{n_study}", _strong_edge(step_days=4.0, n_study=n_study))
        )
        # THE SPAN CLAIM: the floor stops binding at the stretched span.
        assert long.gate is not None
        assert long.gate.metrics["min_btl_events"] < long.gate.metrics["n_events"], n_study
        assert long.gate.underpowered is False, n_study
        # ...so the gate now ADJUDICATES: promotion while the deflated DSR
        # holds above 0.95 (n_study 3-5), FAIL once it crosses (n_study 7).
        if n_study <= 5:
            assert long.stage == "promoted", n_study
            assert _legs(long) == ("ADVANCE", "SURVIVE"), n_study
        else:
            assert long.stage == "gate_fail", n_study
            assert _legs(long) == ("FAIL", "SURVIVE"), n_study
        assert long.gate.metrics["net_sharpe"] == pytest.approx(1.8520, abs=1e-4), n_study
        assert long.gate.metrics["sharpe_naive_events"] == pytest.approx(10.9882, abs=1e-4), n_study
        assert long.gate.metrics["dsr"] == pytest.approx(stretched_dsr[n_study], abs=1e-4), n_study

    # the relocated cliff, measured — unchanged by D1
    still_refused = run_cycle(_config(tmp_path / "l11", _strong_edge(step_days=4.0, n_study=11)))
    assert still_refused.stage == "gate_underpowered"
    assert still_refused.gate is not None
    assert still_refused.gate.metrics["min_btl_events"] == pytest.approx(241.297, abs=0.01)


def test_boundary_does_not_move_when_event_count_alone_grows(tmp_path: Path) -> None:
    """4x the events over the SAME span does not buy any power.

    960 events at a 0.25-day step cover the same ~239.75-day window as 240
    events at a 1-day step. ``min_btl_events`` scales with ``events_per_year``
    (``gates.py:499-501``), which scales with the event count, so the
    ``n_events`` factor cancels out of ``n_events < min_btl_events`` and the
    boundary sits at n_study 3 either way — despite ``min_btl_events`` itself
    rising from 266.749 to 1063.657.

    Together with :func:`test_lengthening_the_span_moves_the_boundary` this
    isolates the cause: SPAN, not sample size.
    """
    dense_powered = run_cycle(
        _config(tmp_path / "d2", _strong_edge(n_events=960, step_days=0.25, n_study=2))
    )
    assert dense_powered.stage == "promoted"

    dense_refused = run_cycle(
        _config(tmp_path / "d3", _strong_edge(n_events=960, step_days=0.25, n_study=3))
    )
    assert dense_refused.stage == "gate_underpowered"
    assert dense_refused.gate is not None
    assert dense_refused.gate.metrics["n_events"] == 960.0
    assert dense_refused.gate.metrics["min_btl_events"] == pytest.approx(1063.657, abs=0.01)


@pytest.mark.parametrize("pnl_scale", [1.0, 5.0, 25.0, 100.0])
def test_boundary_does_not_move_with_edge_strength(tmp_path: Path, pnl_scale: float) -> None:
    """100x the pnl at n_study=3 changes nothing — not even ``min_btl_events``.

    ``min_btl_events`` depends only on ``n_study``, ``SHIP_SHARPE_MIN`` and the
    event timestamps (``gates.py:499-501``); the pnl series does not enter it.
    So no amount of alpha can buy its way past the power floor. This is the
    complement of the two tests above: span moves the boundary, events do not,
    edge strength does not.
    """
    out = run_cycle(
        _config(
            tmp_path,
            _strong_edge(n_study=3, pnl_scale=pnl_scale),
        )
    )
    assert out.stage == "gate_underpowered"
    assert out.gate is not None
    assert out.gate.metrics["min_btl_events"] == pytest.approx(266.749, abs=0.01)


def test_underpowered_cycle_had_all_four_ship_metrics_cleared(tmp_path: Path) -> None:
    """At n_study=3 all FOUR ship metrics clear and the loop still refuses.

    This is the diagnosis in one assertion. The LOCK-027 four-metric ship rule
    (AUC >= 0.55, path-IC >= 0.04, DSR > 0.95, Sharpe > 1.0) is fully satisfied
    — AUC 1.0, path-IC 1.0, DSR ~1.0, Sharpe > 1.0 — and the verdict is still
    UNDERPOWERED, because ``stage_b_gate`` returns before the four legs are ever
    compared. Nobody reading a future UNDERPOWERED report should conclude the
    edge was weak.

    RE-MEASURED under D1 (STAGED LOCK-027 amendment 001), and again under
    amendment 003 with the re-cut fixture (see ``_strong_edge``): the pinned
    Sharpe is now **3.7040** (naive ``sqrt(events/yr)`` reading 21.9763) and
    the DSR — now standardized by the same Newey-West long-run variance —
    measures **0.9833** at this n_study=3 deflation. The claim the test makes
    is unchanged through both amendments, because all four metrics still
    clear. The concurrency/persistence ratio (5.9331) is invariant to the
    re-cut: raising the fixture's true mean scales the naive and HAC readings
    together, and the ratio is exactly the "how much of this was
    concurrency / persistence" figure D1.5 exists to surface.
    """
    out = run_cycle(_config(tmp_path, _strong_edge(n_study=3)))
    assert out.stage == "gate_underpowered"
    assert out.gate is not None
    m = out.gate.metrics

    assert m["auc"] >= SHIP_AUC_MIN
    assert m["path_ic"] >= SHIP_PATH_IC_MIN
    assert m["dsr"] > SHIP_DSR_MIN
    assert m["net_sharpe"] > SHIP_SHARPE_MIN
    # measured values, not just threshold clearance
    assert m["auc"] == pytest.approx(1.0, abs=1e-9)
    assert m["path_ic"] == pytest.approx(1.0, abs=1e-9)
    assert m["net_sharpe"] == pytest.approx(3.7040, abs=0.0001)
    assert m["dsr"] == pytest.approx(0.9833, abs=0.0001)
    # D1.5: the pre-D1 reading and the ratio are BOTH on the record.
    assert m["sharpe_naive_events"] == pytest.approx(21.9763, abs=0.0001)
    assert m["concurrency_ratio"] == pytest.approx(5.9331, abs=0.0001)
    assert m["h_max"] == 21.0 and m["hac_lag"] == 42.0 and m["h_max_declared"] == 0.0
    assert m["n_trade_dates"] == 240.0 and m["calendar_aggregated"] == 1.0
    # and yet:
    assert out.gate.advanced is False
    assert out.gate.underpowered is True
    assert "minBTL" in out.gate.reason


# =============================================================================
# D. Leg attribution — WHICH leg refused
# =============================================================================


def test_both_legs_refuse_together_on_the_power_floor(tmp_path: Path) -> None:
    """The power floor trips Stage-B and delta-1 SIMULTANEOUSLY, not one of them.

    Both legs compute their own ``min_btl_events`` from their own event series
    (``gates.py:499`` and ``gates.py:613``); the fixture gives both legs the same
    timestamps, so both go UNDERPOWERED together. A future change that leaves one
    leg powered while the other is not would show up here as a changed tuple
    rather than as an unchanged ``gate_underpowered`` stage.
    """
    for n_study in REALISTIC_N_STUDY:
        out = run_cycle(_config(tmp_path / f"legs{n_study}", _strong_edge(n_study=n_study)))
        assert _legs(out) == ("UNDERPOWERED", "UNDERPOWERED"), n_study


def test_delta1_alone_can_refuse_a_stage_b_advance(tmp_path: Path) -> None:
    """A single-leg refusal, at the loop level: Stage-B ADVANCE + delta-1 FAIL.

    The in-sample series is untouched (Stage-B still ADVANCEs) but the OOS column
    is replaced with a zero-mean oscillator and the binomial is made
    insignificant. ``evaluate_gate`` requires BOTH legs (``gate.py:70``), so the
    cycle lands on ``gate_fail`` — the #113 lesson, now pinned through
    ``run_cycle`` rather than only through ``evaluate_gate``
    (cf. ``test_gate.py::test_advance_requires_both_gates``).

    Attribution matters: this cycle FAILs (and buries), where a power-floor
    refusal merely goes UNDERPOWERED. A change that swapped one for the other
    would silently change what gets cemeteried.
    """
    campaign = _strong_edge(n_study=1)
    flat_oos = [0.002 * math.cos(i * 1.3) for i in range(len(campaign.oos_net_stopfill))]
    broken = replace(campaign, oos_net_stopfill=flat_oos, binom_p=0.9)

    out = run_cycle(_config(tmp_path, broken))

    assert out.stage == "gate_fail"
    assert _legs(out) == ("ADVANCE", "FAIL")
    assert out.gate is not None
    assert out.gate.advanced is False
    assert out.gate.reason == "stage_b=ADVANCE, delta1=FAIL"
    assert out.board is None  # an LLM never sees a deterministic FAIL


def test_stage_b_alone_can_refuse_a_delta1_survive(tmp_path: Path) -> None:
    """The mirror single-leg refusal: delta-1 SURVIVE + Stage-B FAIL.

    The OOS leg is left intact (it SURVIVEs) while the in-sample pnl is replaced
    with a zero-mean oscillator, so the four-metric Stage-B gate FAILs. The
    combined verdict is FAIL and nothing promotes: neither leg is sufficient
    alone, in either direction.
    """
    campaign = _strong_edge(n_study=1)
    flat_is = [0.002 * math.cos(i * 1.3) for i in range(len(campaign.net_pnls))]
    broken = replace(campaign, net_pnls=flat_is)

    out = run_cycle(_config(tmp_path, broken))

    assert out.stage == "gate_fail"
    assert _legs(out) == ("FAIL", "SURVIVE")
    assert out.gate is not None
    assert out.gate.reason == "stage_b=FAIL, delta1=SURVIVE"
    assert out.promoted is False


# =============================================================================
# E. Loop-level plumbing — the artifacts a real tick produces
# =============================================================================


def test_promoted_cycle_produces_the_full_artifact_set(tmp_path: Path) -> None:
    """Pin what a PROMOTED tick actually writes (``loop.py:1098-1148``).

    Prereg markdown, an auto-promotion record, exactly one ``promote_fn`` call
    into ``current_paper`` carrying the gate metrics, one edge report tagged
    ``promoted``, a unanimous Board — and NO cemetery file. ``promote_fn`` is a
    recorder here; in production it is always the held-promotion-record writer,
    never a registry write (R6', LOCK-030 am-001 A2).
    """
    promote = _RecordingPromote()
    report = _RecordingReport()
    out = run_cycle(
        _config(tmp_path, _strong_edge(n_study=1), promote_fn=promote, report_fn=report)
    )

    assert out.stage == "promoted"
    assert out.promoted is True

    assert out.prereg_path is not None and Path(out.prereg_path).is_file()
    assert Path(out.prereg_path).name == "PREREG-CAMP-fixed.md"

    assert out.auto_promotion_record is not None
    assert Path(out.auto_promotion_record).is_file()
    assert Path(out.auto_promotion_record).name == "AUTO-PROMO-CAMP-fixed.md"

    assert len(promote.calls) == 1
    call = promote.calls[0]
    assert call["slot"] == "current_paper"  # paper ONLY; current_live is unreachable
    assert call["key"] == "EDGE-KNOWN-GOOD"
    assert call["lock_ref"] == "LOCK-030"
    assert call["initiated_by"] == "research_loop"
    assert call["promoted_by"] == "AUTO-PROMO-CAMP-fixed"
    assert call["metrics"]["auc"] == pytest.approx(1.0, abs=1e-9)

    assert [c["outcome"] for c in report.calls] == ["promoted"]
    assert out.board is not None and out.board.unanimous_pass is True
    assert not (tmp_path / "cemetery.parquet").exists()


def test_underpowered_cycle_writes_a_report_but_no_cemetery_and_no_promotion(
    tmp_path: Path,
) -> None:
    """An UNDERPOWERED tick is a NON-EVENT on disk except for prereg + report.

    LOCK-027 forbids a cemetery row on UNDERPOWERED (``loop.py:992``), so the
    edge is neither promoted nor buried nor queued: at a realistic n_study the
    loop cannot make progress in EITHER direction. That is the cost of the cliff,
    and this test is what makes it visible in the artifact layer.
    """
    promote = _RecordingPromote()
    report = _RecordingReport()
    out = run_cycle(
        _config(tmp_path, _strong_edge(n_study=3), promote_fn=promote, report_fn=report)
    )

    assert out.stage == "gate_underpowered"
    assert out.prereg_path is not None and Path(out.prereg_path).is_file()
    assert [c["outcome"] for c in report.calls] == ["gate_underpowered"]
    assert promote.calls == []
    assert out.auto_promotion_record is None
    assert out.board is None
    assert not (tmp_path / "cemetery.parquet").exists()
    assert not (tmp_path / "needs_review").exists()
    assert not (tmp_path / "discovery_inbox.md").exists()


def test_definitive_fail_routes_to_the_cemetery(tmp_path: Path) -> None:
    """A definitive FAIL buries its FAIL cells (``loop.py:977``).

    UNDERPOWERED does not bury and ADVANCE does not bury, so the cemetery is
    reached only from ``gate_fail`` — which, for the known-bad fixture, exists
    only at n_study 1 and 2 (:data:`KNOWN_BAD_BY_N_STUDY`).

    The retest-queue fallback (``fail_provisional_data``) is deliberately NOT
    reachable here: the stub campaign carries no coverage report, so
    ``campaign.coverage`` is None and ``_park_provisional_retest`` returns None
    (``loop.py:563``). That branch is covered by
    ``tests/agents/research/test_loop_coverage_routing.py``, not by this file.
    """
    report = _RecordingReport()
    out = run_cycle(_config(tmp_path, _no_edge(n_study=1), report_fn=report))

    assert out.stage == "gate_fail"
    assert (tmp_path / "cemetery.parquet").is_file()
    assert [c["outcome"] for c in report.calls] == ["gate_fail"]
    assert out.prereg_path is not None and Path(out.prereg_path).is_file()
    assert out.board is None


def test_activity_ledger_records_the_gate_verdict_for_every_outcome(tmp_path: Path) -> None:
    """Every tick emits ``research.gate_result`` with the real verdict.

    The ledger row is the audit surface a reader reconstructs a cycle from, so a
    silent change in what the loop records would be as bad as a silent change in
    what it decides. Also pins the terminal event per outcome and the
    correlation-id threading.
    """
    cases = [
        (_strong_edge(n_study=1), "ADVANCE", "research.promotion"),
        (_strong_edge(n_study=3), "UNDERPOWERED", "research.gate_underpowered"),
        (_no_edge(n_study=1), "FAIL", "research.cemetery_write"),
    ]
    for campaign, verdict, terminal_event in cases:
        root = tmp_path / f"{campaign.sleeve_id}-{verdict}"
        run_cycle(_config(root, campaign))
        records = _all_activity(root / "activity")
        assert records, verdict
        assert all(r["correlation_id"] == "CAMP-fixed" for r in records)
        events = {r["event"] for r in records}
        assert "research.gate_result" in events
        assert terminal_event in events
        gate_rows = [r for r in records if r["event"] == "research.gate_result"]
        assert len(gate_rows) == 1
        assert gate_rows[0]["verdict"] == verdict


def test_generated_family_deflation_pushes_a_powered_cycle_back_under_the_floor(
    tmp_path: Path,
) -> None:
    """The loop's OWN n_study floor, not just the campaign's.

    For a GENERATED edge the loop replaces ``campaign.n_study`` with
    ``max(local_grid, generated_family_count)`` BEFORE the gate
    (``loop.py:846-848``). The committed manifest already holds
    :data:`COMMITTED_GENERATED_CONFIGURATIONS` = 27 configurations, so the next
    4-cell generated grid gates at 31, not 4.

    Measured consequence: the stretched-span fixture that the gate ADJUDICATES
    at a local n_study of 4 (see
    :func:`test_lengthening_the_span_moves_the_boundary`) becomes
    ``gate_underpowered`` once the family floor is applied — the gate stops
    answering the question at all. The generated-edge family is therefore
    further from advancing than its own grid size suggests, and gets further
    with every generated campaign the fund runs.

    RE-MEASURED under D1 (STAGED LOCK-027 amendment 001) and again under
    amendment 003. Under D1 with the old fixture the undeflated arm was
    ``gate_fail`` (stretched-span HAC Sharpe 0.6173 < SHIP_SHARPE_MIN); with
    the amendment-003 re-cut fixture (HAC Sharpe 1.8520, DSR 0.9730 at
    n_study 4) it is ``promoted`` again. The claim under test is unaffected by
    either move — it is about the FLOOR, and what this test needs from the
    undeflated arm is only that the floor is NOT binding there, which is
    asserted directly below on ``min_btl_events`` rather than inferred from
    the promotion.
    """
    local_grid = 4
    family_count = COMMITTED_GENERATED_CONFIGURATIONS + local_grid  # 31

    undeflated = run_cycle(
        _config(tmp_path / "local", _strong_edge(step_days=4.0, n_study=local_grid))
    )
    assert undeflated.gate is not None
    # The floor does NOT bind at the local grid size: the gate adjudicates.
    assert undeflated.gate.underpowered is False
    assert undeflated.gate.metrics["min_btl_events"] < undeflated.gate.metrics["n_events"]
    assert undeflated.stage == "promoted"

    deflated = run_cycle(
        _config(
            tmp_path / "family",
            _strong_edge(step_days=4.0, n_study=local_grid, generated=True),
            generated_family_count_fn=lambda _local: family_count,
        )
    )
    assert deflated.stage == "gate_underpowered"
    assert deflated.campaign is not None
    assert deflated.campaign.n_study == family_count
    assert deflated.gate is not None
    assert deflated.gate.metrics["min_btl_events"] == pytest.approx(399.335, abs=0.01)


# =============================================================================
# F. The canary — this test FAILING is GOOD NEWS
# =============================================================================


@pytest.mark.parametrize("n_study", REALISTIC_N_STUDY)
def test_canary_loop_still_cannot_advance_at_realistic_n_study(
    tmp_path: Path, n_study: int
) -> None:
    """READ THIS BEFORE "FIXING" A FAILURE HERE — a failure is GOOD NEWS.

    This test asserts a LIMITATION, so it fails when the situation IMPROVES. If
    it is red, the most likely cause is that the LOCK-027 power-floor amendment
    work landed and the loop can now advance a strong edge at an n_study it
    actually uses ({3, 4, 5}; see :data:`REAL_GRID_SIZES`). That is the outcome
    the fund wants.

    The right response to a failure is:

    1. Confirm the change was intentional and ratified by a LOCK amendment.
    2. Re-measure :data:`KNOWN_GOOD_BY_N_STUDY` by running the cycles, and
       update it from the observed output.
    3. DELETE this canary — its job is done.

    The wrong response is to weaken the fixture, lengthen its span, or touch
    ``lib/afml/gates.py`` to make it green again.

    The fixture is the strongest edge the gate can perceive: AUC 1.0, path-IC
    1.0, DSR ~1.0, annualised Sharpe ~7.33 over 240 daily events. It does not
    promote at any realistic n_study, and neither would a real one on a series
    of that span.
    """
    promote = _RecordingPromote()
    out = run_cycle(_config(tmp_path, _strong_edge(n_study=n_study), promote_fn=promote))

    assert out.promoted is False, (
        f"GOOD NEWS: the loop advanced a known-good edge at n_study={n_study}, "
        "a grid size the fund actually uses. See this test's docstring — "
        "re-measure KNOWN_GOOD_BY_N_STUDY and delete this canary."
    )
    assert out.stage == "gate_underpowered"
    assert promote.calls == []
    assert out.gate is not None
    assert out.gate.underpowered is True
