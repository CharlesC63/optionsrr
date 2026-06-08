"""Edge calibration report writer (PR-Autonomous-Team-Wiring, Task 4).

EVERY campaign writes a report -- pass, fail, or blocked-on-data -- to
``optionsr_logs/reports/<edge_id>_<date>.md`` in a calibration-log format. The
report carries the edge spec, the historical **gate** metrics over the discovery
+ disjoint-OOS windows, the n instances, the realized hit-rate / EV-after-costs
for the historical sample, the gate verdict, the Board verdicts (if reached), and
the outcome (cemeteried / promoted-to-paper / blocked-on-data).

It states explicitly that the **forward 25+-instance calibration is the
paper-trading phase** that begins only after promotion to ``current_paper`` -- the
historical gate is necessary, not sufficient. FAIL is a first-class, publishable
report.

This writer computes NO advancement verdict (that is ``lib/afml`` via the loop's
gate); it only formats the gate/Board/campaign facts it is handed.
"""

from __future__ import annotations

import statistics
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path

from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.types import (
    BoardOutcome,
    CampaignResult,
    GateOutcome,
    Hypothesis,
)

__all__ = ["edge_report_path", "write_edge_report"]

# How the cycle stage maps to a human outcome line.
_OUTCOME_LINES: dict[str, str] = {
    "promoted": "PROMOTED to `current_paper` for forward (paper) calibration.",
    "gate_fail": "CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).",
    "gate_underpowered": "UNDERPOWERED (n_events < minBTL; NOT cemeteried, no promotion).",
    "board_blocked": "BLOCKED by the Board (gate ADVANCE but not a unanimous PASS) — needs human review.",
    "blocked": "BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.",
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


def write_edge_report(
    reports_dir: Path,
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult,
    gate: GateOutcome | None,
    board: BoardOutcome | None,
    outcome: str,
    correlation_id: str,
    now: datetime | None = None,
) -> Path:
    """Write the calibration-format edge report for one campaign. Returns the path."""
    stamp = now or datetime.now(UTC)
    reports_dir.mkdir(parents=True, exist_ok=True)
    path = edge_report_path(reports_dir, hypothesis.edge_id, now=stamp)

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
        "",
        "## Edge spec",
        f"- **mechanism:** {hypothesis.mechanism}",
        f"- **trigger:** {_spec_field(hypothesis, 'trigger')}",
        f"- **confirmation:** {_spec_field(hypothesis, 'confirmation')}",
        f"- **structure:** {_spec_field(hypothesis, 'structure')}",
        f"- **stops/targets:** {_spec_field(hypothesis, 'stops')}",
        f"- **sample_target:** {_spec_field(hypothesis, 'sample_target')} instances",
        "",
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
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    lines += [
        "## Historical gate (necessary, not sufficient)",
        "",
        f"- **gate verdict:** {gate.verdict if gate else 'n/a'} "
        f"(advanced={gate.advanced if gate else 'n/a'})",
        f"- **AUC:** {_fmt(_metric(metrics, 'auc'))}  ·  "
        f"**path-IC:** {_fmt(_metric(metrics, 'path_ic'))}  ·  "
        f"**DSR:** {_fmt(_metric(metrics, 'dsr'))}  ·  "
        f"**net Sharpe √(events/yr):** {_fmt(_metric(metrics, 'net_sharpe'))}",
        f"- **n events (discovery):** {len(campaign.net_pnls)}  ·  "
        f"**minBTL events:** {_fmt(_metric(metrics, 'min_btl_events'), 1)}  ·  "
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

    if board is not None:
        lines += ["## Three-Opus Board (consulted only on a gate-ADVANCE survivor)", ""]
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
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
