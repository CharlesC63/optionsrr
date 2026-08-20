"""Edge calibration report writer (PR-Autonomous-Team-Wiring, Task 4).

EVERY campaign writes a report -- pass, fail, or blocked-on-data -- to
``optionsr_logs/reports/<edge_id>_<date>.md``. There are now two renderers behind
one stable signature:

- the **legacy thin** report (the original calibration-log format), emitted when no
  memo inputs are supplied -- so every existing call site is byte-compatible; and
- the **quant memo** (PR-REPORT-UPGRADE-036), emitted when any of ``cemetery_path``
  / ``literature_agent`` / ``board_reviewers`` / ``chart_dir`` is supplied. It adds
  literature, empirics, charts, and a framed three-reviewer Board critique by
  delegating to ``memo.compose_memo`` (the memo modules are imported lazily so this
  writer stays light for callers that only want the thin report).

This writer computes NO advancement verdict (that is ``lib/afml`` via the loop's
gate); it only formats the gate/Board/campaign facts it is handed. FAIL is a
first-class, publishable report.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from optionsr.agents.research.binom_null import (
    disclosure_for_campaign as binom_null_disclosure_for_campaign,
)
from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.types import (
    BoardOutcome,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)
from optionsr.agents.research.unpriced_management import unpriced_management_markdown_lines
from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE

if TYPE_CHECKING:  # annotations only; avoids importing the memo chain (matplotlib) eagerly
    from optionsr.agents.research.memo.literature import LiteratureAgent
    from optionsr.agents.research.protocols import BoardReviewer

__all__ = ["edge_report_path", "write_edge_report"]

# How the cycle stage maps to a human outcome line.
_OUTCOME_LINES: dict[str, str] = {
    "promoted": "PROMOTED to `current_paper` for forward (paper) calibration.",
    "gate_fail": "CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).",
    "fail_provisional_data": (
        "FAIL-PROVISIONAL (data coverage): the gate FAIL was measured on windows "
        "overlapping KNOWN data gaps — routed to the RETEST QUEUE "
        "(`optionsr_logs/research/retest_queue.md`), NOT cemeteried; re-arms when "
        "the recorded gaps close (PR-DATA-TRUST-048)."
    ),
    "gate_underpowered": "UNDERPOWERED (n_events < minBTL; NOT cemeteried, no promotion).",
    "board_blocked": "BLOCKED by the Board (gate ADVANCE but not a unanimous PASS) — needs human review.",
    "blocked": "BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.",
    "blocked_provisional_data": (
        "BLOCKED-PROVISIONAL (data coverage): the trigger data was absent over windows "
        "overlapping KNOWN data gaps — routed to the RETEST QUEUE "
        "(`optionsr_logs/research/retest_queue.md`), NOT the discovery inbox; re-enters "
        "automatically when the recorded coverage lands (P3.4, same fail-closed rule as "
        "FAIL-PROVISIONAL)."
    ),
}


def edge_report_path(reports_dir: Path, edge_id: str, *, now: datetime | None = None) -> Path:
    """Deterministic report path: ``<reports_dir>/<edge_id>_<YYYY-MM-DD>.md``."""
    stamp = (now or datetime.now(UTC)).date().isoformat()
    # edge_id already starts with EDGE- ; avoid an "EDGE_EDGE-" double prefix.
    stem = edge_id if edge_id.upper().startswith("EDGE-") else f"EDGE_{edge_id}"
    return reports_dir / f"{stem}_{stamp}.md"


def _spec_field(hypothesis: Hypothesis, key: str, default: str = "(unspecified)") -> str:
    """Prefer the agent-filled param, fall back to the seed EdgeSpec, then default."""
    params = hypothesis.params
    if key in params and params[key] not in (None, ""):
        return str(params[key])
    spec = spec_for(hypothesis.edge_id)
    if spec is not None:
        mapped = {
            "trigger": _spec_trigger(spec),
            "confirmation": spec.confirmation,
            "structure": spec.structure,
            "stops": spec.stops,
            "sample_target": str(spec.sample_target),
        }
        if mapped.get(key):
            return mapped[key]
    return default


def _spec_trigger(spec: object) -> str:
    ds = getattr(spec, "dataset", "")
    col = getattr(spec, "trigger_column", "")
    op = getattr(spec, "trigger_op", "")
    # PR-GATE-GRID-045: grid specs render their family, never "> None".
    thr = getattr(spec, "trigger_display", None)
    if thr is None:
        thr = getattr(spec, "trigger_threshold", "")
    return f"{ds}.{col} {op} {thr}".strip()


def _hit_rate(pnls: list[float]) -> float | None:
    if not pnls:
        return None
    return sum(1 for p in pnls if p > 0) / len(pnls)


def _mean(pnls: list[float]) -> float | None:
    if not pnls:
        return None
    return statistics.fmean(pnls)


def _fmt(x: float | None, places: int = 4) -> str:
    return f"{x:.{places}f}" if isinstance(x, int | float) else "n/a"


def _metric(metrics: Mapping[str, float], key: str) -> float | None:
    v = metrics.get(key)
    return float(v) if isinstance(v, int | float) else None


def _minbtl_legacy(campaign: CampaignResult, metrics: Mapping[str, float]) -> str:
    """minBTL renders N/A when n_study<=1 (no multiple-testing penalty); else numeric.

    With ``n_study=1`` the false-strategy minimum backtest length correctly returns 0
    (no penalty); rendering ``0.0`` reads as a real, failing threshold, so ``N/A`` is
    the honest cell (2026-06-09 smoke #3 audit fix).
    """
    if campaign.n_study <= 1:
        return "N/A (n_study=1)"
    return _fmt(_metric(metrics, "min_btl_events"), 1)


def write_edge_report(
    reports_dir: Path,
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    board: BoardOutcome | None,  # kept for back-compat; ignored on the memo path
    outcome: str,
    correlation_id: str,
    now: datetime | None = None,
    # Memo layers (all default None for back-compat -> legacy thin report):
    cemetery_path: Path | None = None,
    literature_agent: LiteratureAgent | None = None,
    board_reviewers: Mapping[str, BoardReviewer] | None = None,
    chart_dir: Path | None = None,
    cost_grid: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0),
) -> Path:
    """Write the edge report for one campaign. Returns the path.

    With no memo inputs the legacy thin report is written (existing call sites are
    unchanged). Supplying any of ``cemetery_path`` / ``literature_agent`` /
    ``board_reviewers`` / ``chart_dir`` switches to the quant memo.
    """
    stamp = now or datetime.now(UTC)
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = edge_report_path(reports_dir, hypothesis.edge_id, now=stamp)

    memo_requested = any(
        x is not None for x in (cemetery_path, literature_agent, board_reviewers, chart_dir)
    )
    if memo_requested:
        content = _memo_report(
            hypothesis=hypothesis,
            campaign=campaign,
            gate=gate,
            outcome=outcome,
            correlation_id=correlation_id,
            now=stamp,
            cemetery_path=cemetery_path,
            literature_agent=literature_agent,
            board_reviewers=board_reviewers,
            chart_dir=chart_dir,
            cost_grid=cost_grid,
        )
    else:
        content = _legacy_report(
            hypothesis=hypothesis,
            campaign=campaign,
            gate=gate,
            board=board,
            outcome=outcome,
            correlation_id=correlation_id,
            stamp=stamp,
        )
    path.write_text(content, encoding="utf-8")
    return path


def _memo_report(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    outcome: str,
    correlation_id: str,
    now: datetime,
    cemetery_path: Path | None,
    literature_agent: LiteratureAgent | None,
    board_reviewers: Mapping[str, BoardReviewer] | None,
    chart_dir: Path | None,
    cost_grid: tuple[float, ...],
) -> str:
    """Build the quant memo markdown by composing the upstream layers (lazy imports)."""
    from optionsr.agents.research.memo.charts import write_charts
    from optionsr.agents.research.memo.composer import compose_memo
    from optionsr.agents.research.memo.critique import run_critique
    from optionsr.agents.research.memo.empirics import compute_empirics

    empirics = None
    charts = None
    if campaign.status == "ok":
        empirics = compute_empirics(campaign, cemetery_path, cost_grid=cost_grid)
        if chart_dir is not None:
            charts = write_charts(
                Path(chart_dir) / correlation_id,
                campaign,
                empirics,
                correlation_id=correlation_id,
            )
    literature = literature_agent.summarize(hypothesis) if literature_agent is not None else None
    critique = (
        run_critique(
            hypothesis=hypothesis,
            campaign=campaign,
            gate=gate,
            empirics=empirics,
            reviewers=board_reviewers,
        )
        if board_reviewers is not None
        else None
    )
    return compose_memo(
        hypothesis=hypothesis,
        campaign=campaign,
        gate=gate,
        empirics=empirics,
        charts=charts,
        literature=literature,
        critique=critique,
        outcome=outcome,
        correlation_id=correlation_id,
        now=now,
    )


def _managed_pricing_summary_lines(campaign: CampaignResult) -> list[str]:
    """B1: the legacy report's managed disclosure — rendered in the
    UNPRICED-MANAGEMENT flag's place when the campaign PRICED its management
    (the flag would assert the opposite of the same campaign's artifact and
    memo). Every value comes from ``campaign.managed_memo`` (D6.1)."""
    m = campaign.managed_memo
    assert m is not None  # caller gates on managed_memo
    return [
        f"> **MANAGED (R1):** the gate-read series IS the managed series — priced "
        f"through the ruled exit policy for system `{m['system']}` "
        f"(policy sha256 `{m['policy_sha256']}`). {m['eod_marks_disclosure']}",
        "",
    ]


def _legacy_report(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    board: BoardOutcome | None,
    outcome: str,
    correlation_id: str,
    stamp: datetime,
) -> str:
    """The original calibration-log report (byte-compatible with prior call sites)."""
    disc_hit = _hit_rate(campaign.net_pnls)
    disc_ev = _mean(campaign.net_pnls)
    oos_hit = _hit_rate(campaign.oos_net_stopfill)
    oos_ev = _mean(campaign.oos_net_stopfill)
    metrics = gate.metrics if gate is not None else {}

    lines: list[str] = [
        f"# Edge report — {hypothesis.edge_id}",
        "",
        f"**Written:** {stamp.isoformat()}",
        f"**Correlation id:** {correlation_id}",
        f"**Hypothesis:** {hypothesis.hypothesis_id}  ·  **Sleeve:** {hypothesis.sleeve_id}",
        f"**Outcome:** {_OUTCOME_LINES.get(outcome, outcome)}",
        # PR-HYP-GEN-049: surface generated provenance so the Board/report shows
        # origin. Conditional so EVERY curated report stays byte-identical.
        *(
            ["**Provenance:** generated (autonomous discovery — PR-HYP-GEN-049)"]
            if campaign.generated
            else []
        ),
        "",
        "## Edge spec",
        f"- **mechanism:** {hypothesis.mechanism}",
        f"- **trigger:** {_spec_field(hypothesis, 'trigger')}",
        f"- **confirmation:** {_spec_field(hypothesis, 'confirmation')}",
        f"- **structure:** {_spec_field(hypothesis, 'structure')}",
        f"- **stops/targets:** {_spec_field(hypothesis, 'stops')}",
        f"- **sample_target:** {_spec_field(hypothesis, 'sample_target')} instances",
        "",
        # G2(a) stopfill honesty (BACKTEST_WFV_AUDIT_2026-08-04): loud
        # UNPRICED-MANAGEMENT flag when the spec pre-registers stop/management
        # prose the sims never priced. [] when no prose — those reports stay
        # byte-identical. Flag-only; reject-mode is an operator option (see
        # ``research.unpriced_management``). B1 review MAJOR: a MANAGED
        # campaign PRICED its management — this durable report asserting the
        # opposite of the same campaign's artifact and memo was a direct
        # contradiction (the production loop wires THIS legacy path); the
        # managed disclosure renders in the flag's place.
        *(
            _managed_pricing_summary_lines(campaign)
            if campaign.managed_memo is not None
            else unpriced_management_markdown_lines(_spec_field(hypothesis, "stops", default=""))
        ),
        # B5 Stage 1: the binomial-null disclosure (shared renderer with the
        # memo composer — one source; [] on unmanaged/pre-Stage-1 results).
        *binom_null_disclosure_for_campaign(campaign),
    ]

    if campaign.status != "ok":
        lines += [
            "## Status — BLOCKED",
            "",
            f"This edge was **not tested**: {campaign.blocked_reason or campaign.status}.",
            "",
            "No fabricated test was run. The edge is logged to "
            "`optionsr_logs/discovery_inbox.md` (blocked-on-capture) and is NOT "
            "cemeteried — it becomes eligible again once the trigger data (or the "
            "structure's simulator) lands. FAIL and BLOCKED are both first-class, "
            "publishable answers.",
            "",
        ]
        return "\n".join(lines) + "\n"

    lines += [
        "## Historical gate (necessary, not sufficient)",
        "",
        f"- **gate verdict:** {gate.verdict if gate else 'n/a'} "
        f"(advanced={gate.advanced if gate else 'n/a'})",
        f"- **AUC:** {_fmt(_metric(metrics, 'auc'))}  ·  "
        f"**path-IC:** {_fmt(_metric(metrics, 'path_ic'))}  ·  "
        f"**DSR:** {_fmt(_metric(metrics, 'dsr'))}  ·  "
        f"**net Sharpe √(events/yr):** {_fmt(_metric(metrics, 'net_sharpe'))}",
        f"- _{SIGMA_SR_BASIS_NOTE}_",
        f"- **n events (discovery):** {len(campaign.net_pnls)}  ·  "
        f"**minBTL events:** {_minbtl_legacy(campaign, metrics)}  ·  "
        f"**n_study (trials):** {campaign.n_study}",
        "",
        "### Discovery window (in-sample)",
        f"- realized hit-rate: {_fmt(disc_hit, 3)}  ·  "
        f"EV after costs (mean net PnL): {_fmt(disc_ev)}",
        "",
        "### Disjoint OOS confirmation window (#113 lesson — mandatory)",
        f"- OOS net Sharpe: {_fmt(_metric(metrics, 'oos_net_sharpe'))}  ·  "
        f"OOS DSR: {_fmt(_metric(metrics, 'oos_dsr'))}  ·  "
        f"OOS hit-rate (gate): {_fmt(_metric(metrics, 'oos_hit_rate'), 3)}",
        f"- OOS realized hit-rate: {_fmt(oos_hit, 3)}  ·  "
        f"OOS EV after costs: {_fmt(oos_ev)}  ·  "
        f"n events (OOS): {len(campaign.oos_net_stopfill)}  ·  binom_p: {_fmt(campaign.binom_p)}",
        "",
    ]

    # PR-DATA-TRUST-048: the deterministic coverage report, when the runner
    # attached one (None for hermetic stubs -> section omitted, byte-compatible).
    if campaign.coverage is not None:
        cov = campaign.coverage
        blind = cov.get("blind_trading_days") or {}
        lines += [
            "## Data coverage (deterministic; routes a FAIL, never flips one)",
            "",
            f"- **covered:** {cov.get('covered')}  ·  **status:** {cov.get('status')}  ·  "
            f"blind weekdays — discovery: {blind.get('discovery', 0)}, "
            f"oos: {blind.get('oos', 0)}",
        ]
        for gap in cov.get("gaps") or []:
            if isinstance(gap, dict):
                lines.append(
                    f"- gap `{gap.get('id', '?')}` ({gap.get('dataset', '?')}): "
                    f"{gap.get('gap_start', '?')} .. {gap.get('gap_end', 'open')} — "
                    f"overlap {gap.get('overlap', {})}"
                )
        lines.append("")

    if board is not None:
        lines += ["## Three-reviewer Board (consulted only on a gate-ADVANCE survivor)", ""]
        for v in board.verdicts:
            lines.append(f"- **{v.role}**: {v.verdict} — {v.report_uri or '(no uri)'}")
            if v.rationale:
                lines.append(f"  - {v.rationale[:300]}")
        lines += ["", f"**Unanimous PASS:** {board.unanimous_pass}", ""]

    lines += [
        "## Calibration note",
        "",
        "The historical gate above is **necessary, not sufficient**. The forward "
        f"{_spec_field(hypothesis, 'sample_target')}+-instance calibration is the "
        "**paper-trading phase** that begins only after promotion to `current_paper`; "
        "estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) "
        "before any human-gated live consideration. Live capital is never reachable from "
        "this research loop.",
        "",
    ]
    return "\n".join(lines) + "\n"
