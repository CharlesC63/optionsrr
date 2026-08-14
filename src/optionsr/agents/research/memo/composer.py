"""Memo composer for the quant memo (PR-REPORT-UPGRADE-036).

Assembles the final markdown from the upstream layers. Deterministic: NO LLM call
here -- the literature and Board layers were produced upstream and are only
rendered. Emits the nine required H2 sections in order; every layer degrades to an
honest "not requested / not computed" line rather than a fabricated value when its
input is None (the charter rule).

The minBTL gate line follows the 2026-06-09 audit fix: with ``n_study <= 1`` the
``false_strategy_min_backtest_length`` correctly returns 0 (no multiple-testing
penalty), which is mathematically valid but visually misleading, so it renders
``N/A (n_study=1)`` instead of ``0.0``.
"""

from __future__ import annotations

import math
from datetime import datetime
from pathlib import Path

from optionsr.agents.research.edge_backlog import spec_for
from optionsr.agents.research.memo.critique import CritiqueBundle
from optionsr.agents.research.memo.empirics import EmpiricalSummary
from optionsr.agents.research.memo.literature import LiteratureNote
from optionsr.agents.research.payoff_transport import (
    TransportReport,
    render_transport_markdown,
)
from optionsr.agents.research.spread_stress import (
    SpreadStressSummary,
    render_spread_stress_markdown,
)
from optionsr.agents.research.types import CampaignResult, GateOutcome, Hypothesis
from optionsr.agents.research.unpriced_management import unpriced_management_markdown_lines
from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE
from optionsr.lib.afml.haircut import haircut_from_returns
from optionsr.lib.afml.lo_sharpe import LoSharpeResult

__all__ = ["compose_memo"]

_OUTCOME_LINES: dict[str, str] = {
    "promoted": "ADVANCED to `current_paper` for forward (paper) calibration.",
    "gate_fail": "CEMETERIED (deterministic gate FAIL; 252-trading-day moratorium).",
    "fail_provisional_data": (
        "FAIL-PROVISIONAL (data coverage): gate FAIL measured on windows overlapping "
        "KNOWN data gaps — routed to the RETEST QUEUE, NOT cemeteried; re-arms when "
        "the recorded gaps close (PR-DATA-TRUST-048)."
    ),
    "gate_underpowered": "UNDERPOWERED (n_events below minBTL; NOT cemeteried, no advancement).",
    "board_blocked": "BLOCKED by the Board (gate cleared but not a unanimous PASS) — needs human review.",
    "blocked": "BLOCKED-ON-DATA (trigger data not in the historical store) — logged to discovery_inbox.",
    "blocked_provisional_data": (
        "BLOCKED-PROVISIONAL (data coverage): the trigger data was absent over windows "
        "overlapping KNOWN data gaps — routed to the RETEST QUEUE, NOT the discovery inbox; "
        "re-enters automatically when the recorded coverage lands (P3.4)."
    ),
}

_NEXT_STEP: dict[str, str] = {
    "promoted": "Begin forward paper calibration; track estimated-vs-realized hit-rate and "
    "EV-after-costs before any human-gated live consideration.",
    "gate_fail": "No re-proposal until the 252-trading-day moratorium lapses; revisit only "
    "with a materially different mechanism or data set.",
    "fail_provisional_data": "No re-proposal until the recorded coverage gaps close "
    "(harvest PRs update config/data_coverage.yaml); the re-run repeats the FULL "
    "campaign on completed data.",
    "gate_underpowered": "Hold for more data; the sample is too thin for the gate to rule. "
    "Re-run once additional qualifying events accrue.",
    "board_blocked": "Route to human review; resolve the Board's dissent before reconsidering.",
    "blocked": "Eligible again once the trigger data (or the structure's simulator) lands; "
    "no fabricated test was run.",
    "blocked_provisional_data": "No re-proposal until the recorded coverage gaps close "
    "(harvest PRs update config/data_coverage.yaml); the edge re-enters through the retest "
    "queue and runs the FULL campaign once the absent data lands.",
}


def _fmt(x: object, places: int = 4) -> str:
    if isinstance(x, bool) or not isinstance(x, int | float):
        return "n/a"
    if not math.isfinite(float(x)):
        return "n/a"
    return f"{float(x):.{places}f}"


def _spec_field(hypothesis: Hypothesis, key: str, default: str = "(unspecified)") -> str:
    """Prefer the agent-filled param, fall back to the seed EdgeSpec, then default."""
    params = hypothesis.params
    if key in params and params[key] not in (None, ""):
        return str(params[key])
    spec = spec_for(hypothesis.edge_id)
    if spec is not None:
        mapped = {
            # PR-GATE-GRID-045: trigger_display renders a grid spec's family,
            # never "> None".
            "trigger": f"{spec.dataset}.{spec.trigger_column} {spec.trigger_op} "
            f"{spec.trigger_display}".strip(),
            "confirmation": spec.confirmation,
            "structure": spec.structure,
            "stops": spec.stops,
            "sample_target": str(spec.sample_target),
        }
        if mapped.get(key):
            return mapped[key]
    return default


def compose_memo(
    *,
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    charts: dict[str, Path] | None,
    literature: LiteratureNote | None,
    critique: CritiqueBundle | None,
    outcome: str,
    correlation_id: str,
    now: datetime,
    spread_stress: SpreadStressSummary | None = None,
    transport: TransportReport | None = None,
) -> str:
    """Compose the full quant-memo markdown. Returns the markdown string.

    ``spread_stress`` (institutional #54) is an OPTIONAL report-only sensitivity
    table (section 5.7); when None the memo is byte-identical to before, so the
    field never changes an existing memo or a golden snapshot.

    ``transport`` (R5 payoff-transport) is likewise an OPTIONAL report-only table
    (section 5.8); when None the memo is byte-identical to before. It never
    changes a gate verdict (see ``research.payoff_transport``).
    """
    out: list[str] = []
    out += _header(hypothesis, outcome, correlation_id, now)
    out += _executive_summary(hypothesis, gate, empirics, outcome)
    out += _mechanism(hypothesis)
    out += _literature(literature)
    out += _edge_spec(hypothesis, campaign)
    out += _gate_section(campaign, gate)
    out += _empirics_section(empirics, charts, correlation_id, campaign=campaign)
    out += _spread_stress_section(spread_stress)
    out += _transport_section(transport)
    out += _population_section(campaign)
    out += _bootstrap_section(empirics)
    out += _cemetery_section(empirics)
    out += _board_section(critique)
    out += _calibration_section(hypothesis, outcome)
    out += ["---", "*Generated by reports.write_edge_report (PR-REPORT-UPGRADE-036)*", ""]
    return "\n".join(out)


def _header(hypothesis: Hypothesis, outcome: str, cid: str, now: datetime) -> list[str]:
    return [
        f"# Edge memo — {hypothesis.edge_id}",
        "",
        f"**Written:** {now.isoformat()}",
        f"**Correlation id:** {cid}",
        f"**Hypothesis:** {hypothesis.hypothesis_id}  ·  **Sleeve:** {hypothesis.sleeve_id}",
        f"**Outcome:** {_OUTCOME_LINES.get(outcome, outcome)}",
        "",
    ]


def _executive_summary(
    hypothesis: Hypothesis,
    gate: GateOutcome | None,
    empirics: EmpiricalSummary | None,
    outcome: str,
) -> list[str]:
    gate_clause = (
        f"The deterministic gate returned **{gate.verdict}** (advanced={gate.advanced})."
        if gate is not None
        else "The deterministic gate did not run (the campaign was blocked before it)."
    )
    emp_clause = ""
    if empirics is not None:
        lo, point, hi = empirics.sharpe_bootstrap_ci
        emp_clause = (
            f" Per-event Sharpe was {point:.3f} (95% CI {lo:.3f}..{hi:.3f}) with a max drawdown "
            f"of {empirics.drawdown.get('max_dd', 0.0):.4f}."
        )
    return [
        "## Executive summary",
        f"The edge proposes: {_one_line(hypothesis.mechanism)} "
        f"{gate_clause}{emp_clause} "
        f"Recommendation: {_NEXT_STEP.get(outcome, 'hold for review')}",
        "",
    ]


def _one_line(text: str) -> str:
    """First non-empty, non-heading line of the mechanism, trimmed for the summary."""
    for raw in text.splitlines():
        line = raw.strip().lstrip("#").strip().strip("*").strip()
        if line and not line.lower().startswith("mechanism"):
            return (line[:240] + "…") if len(line) > 240 else line
    return "(mechanism stated below)."


def _mechanism(hypothesis: Hypothesis) -> list[str]:
    return ["## 1. Hypothesis & mechanism", "", hypothesis.mechanism.strip(), ""]


def _literature(literature: LiteratureNote | None) -> list[str]:
    lines = ["## 2. Literature & prior", ""]
    if literature is None:
        return [*lines, "Prior: not requested.", ""]
    if literature.prior_strength == "weak" and not (
        literature.supporting_refs or literature.contradicting_refs
    ):
        return [*lines, "Prior: weak. No published references located.", ""]
    lines.append(f"**Prior strength:** {literature.prior_strength}")
    lines.append("")
    lines.append("**Supporting references:**")
    lines += [f"- {r}" for r in literature.supporting_refs] or ["- (none)"]
    lines.append("")
    lines.append("**Contradicting references:**")
    lines += [f"- {r}" for r in literature.contradicting_refs] or ["- (none)"]
    lines.append("")
    lines.append("**Nearest published analogs:**")
    lines += [f"- {r}" for r in literature.analogs] or ["- (none)"]
    lines.append("")
    if literature.ex_ante_summary:
        lines += [literature.ex_ante_summary, ""]
    return lines


def _edge_spec(hypothesis: Hypothesis, campaign: CampaignResult | None) -> list[str]:
    # B1 (the memo twin of the artifact-side R1 fix, campaign_runner
    # _write_artifact): a MANAGED campaign PRICED its management — the
    # UNPRICED-MANAGEMENT flag would assert the opposite in the same memo;
    # the §4 managed disclosure IS the honesty block there. Unmanaged memos
    # keep the flag byte-identically (snapshot-pinned).
    priced_management = campaign is not None and campaign.managed_memo is not None
    return [
        "## 3. Edge spec",
        "",
        "| field | value |",
        "| --- | --- |",
        f"| trigger | {_spec_field(hypothesis, 'trigger')} |",
        f"| confirmation | {_spec_field(hypothesis, 'confirmation')} |",
        f"| structure | {_spec_field(hypothesis, 'structure')} |",
        f"| stops/targets | {_spec_field(hypothesis, 'stops')} |",
        f"| sample_target | {_spec_field(hypothesis, 'sample_target')} instances |",
        "",
        # G2(a) stopfill honesty (BACKTEST_WFV_AUDIT_2026-08-04): loud
        # UNPRICED-MANAGEMENT flag when the spec pre-registers stop/management
        # prose the sims never priced. [] when no prose. Flag-only; reject-mode
        # is an operator option (see ``research.unpriced_management``).
        *(
            []
            if priced_management
            else unpriced_management_markdown_lines(_spec_field(hypothesis, "stops", default=""))
        ),
    ]


def _minbtl_cell(campaign: CampaignResult | None, gate: GateOutcome | None) -> str:
    """minBTL renders N/A when n_study<=1 (no multiple-testing penalty); else numeric."""
    if campaign is not None and campaign.n_study <= 1:
        return "N/A (n_study=1)"
    value = gate.metrics.get("min_btl_events") if gate is not None else None
    return _fmt(value, 1)


def _haircut_line(campaign: CampaignResult | None) -> list[str]:
    """Report-only Harvey & Liu (2015) multiple-testing haircut Sharpe line.

    Surfaces the multiple-testing-adjusted ("haircut") Sharpe next to the raw
    SR/DSR the gate table shows (institutional requirement #9/#25). Derived from
    the campaign's per-event net-PnL series + study trial count via the shared lib
    helper (the per-observation scale the DSR consumes). REPORT-ONLY (LOCK-025):
    it never gates advancement or changes the verdict rendered above.
    """
    label = "Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015)"
    if campaign is None:
        return []
    haircut = haircut_from_returns(campaign.net_pnls, n_trials=campaign.n_study)
    if haircut is None:
        return [
            "",
            f"**{label}:** n/a (fewer than 2 finite events or zero dispersion).",
            "",
        ]
    return [
        "",
        f"**{label}:** {_fmt(haircut.haircut_sharpe)} on the per-observation (DSR) scale — "
        f"the observed per-event Sharpe {_fmt(haircut.observed_sharpe)} deflated for "
        f"N = {haircut.n_trials} simultaneous trials (Bonferroni; haircut ratio "
        f"{_fmt(haircut.haircut_ratio)}, adjusted p = {_fmt(haircut.adjusted_pvalue)}). "
        "A second multiple-testing lens alongside the DSR; report-only, it does NOT change "
        "the gate verdict.",
        "",
    ]


def _gate_section(campaign: CampaignResult | None, gate: GateOutcome | None) -> list[str]:
    lines = ["## 4. Deterministic gate", ""]
    if gate is None:
        return [*lines, "The gate did not run (campaign blocked before evaluation).", ""]
    m = gate.metrics
    n_study = campaign.n_study if campaign is not None else "n/a"
    lines += [
        f"**Verdict:** {gate.verdict} (advanced={gate.advanced}); "
        f"stage-B {gate.stage_b_verdict}; disjoint-OOS delta-1 {gate.delta1_verdict}",
        "",
        "| metric | value | ship-rule |",
        "| --- | --- | --- |",
        f"| AUC | {_fmt(m.get('auc'))} | ≥ 0.55 |",
        f"| path-IC | {_fmt(m.get('path_ic'))} | ≥ 0.04 |",
        f"| DSR | {_fmt(m.get('dsr'))} | > 0.95 |",
        f"| net Sharpe √(events/yr) | {_fmt(m.get('net_sharpe'))} | > 1.0 |",
        f"| OOS net Sharpe | {_fmt(m.get('oos_net_sharpe'))} | confirm |",
        f"| OOS DSR | {_fmt(m.get('oos_dsr'))} | confirm |",
        f"| minBTL events | {_minbtl_cell(campaign, gate)} | n_study={n_study} |",
        "",
        "The four-metric advancement gate (LOCK-030; ship rule AUC≥0.55, path-IC≥0.04, "
        "DSR>0.95, Sharpe>1.0) is the binding pass/fail. The disjoint-OOS delta-1 "
        "confirmation (#113 lesson) must also survive for an ADVANCE.",
        "",
        f"_{SIGMA_SR_BASIS_NOTE}_",
    ]
    lines += _haircut_line(campaign)
    lines += _binom_null_line(campaign)
    lines += _managed_pricing_lines(campaign)
    if gate.reason:
        lines.append(f"Gate note: {gate.reason}")
    lines.append("")
    return lines


def _binom_null_line(campaign: CampaignResult | None) -> list[str]:
    """B5: name the null the delta-1 binomial actually tested against —
    a p-value without its null misstates its population. Splices ``[]``
    when absent (pre-B5 results) so existing memos stay byte-identical."""
    if campaign is None or campaign.binom_nulls is None:
        return []
    nulls = campaign.binom_nulls
    disc = nulls.get("discovery")
    disc_clause = (
        f" Grid BH-selection null: {disc:g} (configured; the tape-drift-aware "
        "selection null stays staged pending operator values)."
        if disc is not None
        else ""
    )
    return [
        "",
        f"**Delta-1 binomial null (LOCK-027 drift-aware, B5):** the OOS win-rate "
        f"is tested against p0 = {nulls['oos']:.6g} — the campaign's own in-sample "
        "(gate-series) win rate, clipped — not a 0.5 coin flip in a drifting "
        f"tape.{disc_clause}",
    ]


def _managed_pricing_lines(campaign: CampaignResult | None) -> list[str]:
    """B1: the managed-pricing disclosure, rendered INSIDE §4 where the
    verdict is read (the gate series IS the managed series on a managed
    campaign — R1). Splices ``[]`` when the campaign carries no managed
    record, so unmanaged memos stay byte-identical. Every value comes from
    ``campaign.managed_memo`` (the runner's echo of the artifact record) —
    this function records, it sets nothing (D6.1)."""
    if campaign is None or campaign.managed_memo is None:
        return []
    m = campaign.managed_memo
    censored = m["censored"]
    deferred = m["deferred_tranches"]
    sens = m.get("sensitivity_policy_sha256")
    sens_line = (
        f"Sensitivity policy (report-only): sha256 `{sens}` — priced in the same "
        "campaign, never gate-read, no extra trial."
        if sens
        else "Sensitivity policy (report-only): none ruled for this system."
    )
    return [
        "",
        f"**Managed exit pricing (R1):** the gate series IS the managed series — "
        f"priced through the ruled exit policy for system `{m['system']}` "
        f"(policy sha256 `{m['policy_sha256']}`; reference size {m['reference_lots']} lot(s)); "
        f"censored: discovery {censored['discovery']} / OOS {censored['oos']}; "
        f"deferred tranches: discovery {deferred['discovery']} / OOS {deferred['oos']} "
        f"(counts describe the gate-consumed series). {m['units']}.",
        "",
        f"> {m['eod_marks_disclosure']}",
        "",
        sens_line,
    ]


def _skips_cell(skips: dict[str, int]) -> str:
    """Render one sim-skip taxonomy cell: total + reason breakdown."""
    total = sum(int(v) for v in skips.values())
    if not total:
        return "0"
    detail = ", ".join(f"{k}: {v}" for k, v in sorted(skips.items()))
    return f"{total} ({detail})"


def _dash_if_absent(value: object) -> str:
    return "—" if value is None else str(value)


def _population_section(campaign: CampaignResult | None) -> list[str]:
    """B1: population accounting per cell per phase (### 5.9). Splices ``[]``
    when the campaign carries no population record (hermetic fixtures,
    pre-B1 results) — existing memos stay byte-identical. Report-only."""
    if campaign is None or campaign.population is None:
        return []
    cells = campaign.population.get("cells") or []
    if not cells:
        return []
    lines = [
        "### 5.9 Population accounting",
        "",
        "_Population honesty: triggered = signal rows entering pricing; "
        "priced = the gate-consumed series (managed campaigns EXCLUDE censored "
        "events from it); sim-skipped = the simulator skip taxonomy; the "
        "managed buckets render — (absent) when no managed path was priced. "
        "The (gate) cell is the one whose series the gate consumed._",
        "",
        "| cell | phase | triggered | priced | sim-skipped | managed-censored | deferred tranches |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for cell in cells:
        label = f"{cell['cell']} (gate)" if cell.get("gate") else str(cell["cell"])
        for phase in ("discovery", "oos"):
            p = cell[phase]
            lines.append(
                f"| {label} | {phase} | {p['triggered']} | {p['priced']} | "
                f"{_skips_cell(p['sim_skipped'])} | {_dash_if_absent(p['managed_censored'])} | "
                f"{_dash_if_absent(p['managed_deferred_tranches'])} |"
            )
    lines.append("")
    return lines


def _empirics_section(
    empirics: EmpiricalSummary | None,
    charts: dict[str, Path] | None,
    cid: str,
    *,
    campaign: CampaignResult | None = None,
) -> list[str]:
    lines = ["## 5. Empirical analysis", ""]
    if empirics is None:
        return [*lines, "Empirical analysis not computed (no campaign series).", ""]

    def embed(name: str, alt: str) -> list[str]:
        if charts is not None and name in charts:
            return [f"![{alt}](./{cid}/{name}.png)", ""]
        return []

    d = empirics.pnl_distribution
    lines += [
        "### 5.1 PnL distribution",
        "",
        "| stat | value |",
        "| --- | --- |",
        *(
            f"| {k} | {_fmt(d.get(k))} |"
            for k in ("mean", "median", "std", "skew", "kurt", "min", "max", "p5", "p95")
        ),
        "",
        *embed("return_histogram", "Return histogram"),
        "### 5.2 Equity curve & drawdown",
        "",
        *embed("equity_curve", "Equity curve"),
        *embed("drawdown", "Drawdown"),
        "| stat | value |",
        "| --- | --- |",
        f"| max_dd | {_fmt(empirics.drawdown.get('max_dd'))} |",
        f"| max_dd_duration_days | {_fmt(empirics.drawdown.get('max_dd_duration_days'), 1)} |",
        f"| recovery_days | {_fmt(empirics.drawdown.get('recovery_days'), 1)} |",
        "",
        "### 5.3 Per-ticker breakdown",
        "",
        *embed("per_ticker_bar", "Per ticker"),
        "| ticker | n | mean_pnl | hit_rate | sharpe |",
        "| --- | --- | --- | --- | --- |",
        *(
            f"| {t} | {_fmt(s['n'], 0)} | {_fmt(s['mean_pnl'])} | "
            f"{_fmt(s['hit_rate'], 3)} | {_fmt(s['sharpe'], 3)} |"
            for t, s in empirics.per_ticker.items()
        ),
        "",
    ]
    # B3 verifier fix: the note belongs to the POOLED FALLBACK only — the
    # single bucket _per_ticker keys by the SLEEVE id when no labels exist.
    # Gating on bucket count alone rendered the false pre-B3 claim under a
    # REAL single-ticker split (SPY-only universes: the golden pin, the
    # canary). A real split's key is a ticker, never the sleeve id.
    pooled_fallback = (
        campaign is not None
        and len(empirics.per_ticker) == 1
        and next(iter(empirics.per_ticker)) == campaign.sleeve_id
    )
    if pooled_fallback:
        lines += [
            "_Note: this result carries no per-event ticker labels, so this is a "
            "single portfolio bucket, not a fabricated per-name split._",
            "",
        ]
    c = empirics.is_oos_coherence
    lines += [
        "### 5.4 IS vs OOS coherence",
        "",
        "| stat | value |",
        "| --- | --- |",
        f"| is_sharpe | {_fmt(c.get('is_sharpe'), 3)} |",
        f"| oos_sharpe | {_fmt(c.get('oos_sharpe'), 3)} |",
        f"| ratio | {_fmt(c.get('ratio'), 3)} |",
        f"| sign_agreement | {_fmt(c.get('sign_agreement'), 1)} |",
        "",
        _coherence_reading(c),
        "",
        "### 5.5 Cost sensitivity",
        "",
        *embed("cost_sensitivity", "Cost sensitivity"),
        "| cost_multiplier | mean_pnl_after_costs |",
        "| --- | --- |",
        *(
            f"| {_fmt(mult, 1)} | {_fmt(val)} |"
            for mult, val in sorted(empirics.cost_sensitivity.items())
        ),
        "",
        "_Cost sensitivity is a sketch: net_pnls already net the baseline cost, so an "
        "incremental per-event cost proxy is re-deducted (monotone by construction)._",
        "",
        "### 5.6 Capacity sketch",
        "",
        "| stat | value |",
        "| --- | --- |",
        f"| avg_contracts | {_fmt(empirics.capacity_sketch.get('avg_contracts'), 2)} |",
        f"| peak_concurrent | {_fmt(empirics.capacity_sketch.get('peak_concurrent'), 1)} |",
        f"| est_capacity_usd | {_fmt(empirics.capacity_sketch.get('est_capacity_usd'), 0)} |",
        "",
        "_Capacity is illustrative (no contract/notional data exists in CampaignResult)._",
        "",
    ]
    return lines


def _coherence_reading(c: dict[str, float]) -> str:
    if c.get("sign_agreement", 0.0) >= 1.0:
        return (
            "IS and OOS means agree in sign; the OOS/IS Sharpe ratio quantifies how much "
            "the edge held out of sample (a ratio near 1.0 is coherent, near 0 is decay)."
        )
    return (
        "IS and OOS means DISAGREE in sign — the edge did not hold out of sample, a strong "
        "signal of overfit or regime dependence (#113 lesson)."
    )


def _spread_stress_section(spread_stress: SpreadStressSummary | None) -> list[str]:
    """Report-only spread-stress table (section 5.7, institutional #54).

    Returns ``[]`` when no summary was supplied, so a memo without a spread
    re-price is byte-identical to before (the golden snapshot is unaffected).
    Unlike the ``cost_sensitivity`` sketch (5.5), this is a real per-event spread
    re-price and NEVER changes a gate verdict (see ``research.spread_stress``).
    """
    if spread_stress is None:
        return []
    return render_spread_stress_markdown(spread_stress)


def _transport_section(transport: TransportReport | None) -> list[str]:
    """Report-only R5 payoff-transport table (section 5.8).

    Returns ``[]`` when no report was supplied, so a memo without a transport
    campaign is byte-identical to before (the golden snapshot is unaffected).
    NEVER changes a gate verdict (see ``research.payoff_transport``): the survival
    descriptor is inert text and the config binding:false default keeps it so.
    """
    if transport is None:
        return []
    return render_transport_markdown(transport)


def _bootstrap_section(empirics: EmpiricalSummary | None) -> list[str]:
    lines = ["## 6. Sharpe bootstrap CI", ""]
    if empirics is None:
        return [*lines, "Not computed (no campaign series).", ""]
    lo, point, hi = empirics.sharpe_bootstrap_ci
    return [
        *lines,
        f"95% CI = ({lo:.4f}, {point:.4f}, {hi:.4f}); n_bootstrap = 1000; "
        "method = stationary block, block_size = sqrt(n).",
        _lo_sharpe_line(empirics.lo_sharpe),
        "",
    ]


def _lo_sharpe_line(lo_sharpe: LoSharpeResult | None) -> str:
    """One REPORT-ONLY line: Lo (2002) serial-correlation-adjusted Sharpe.

    Surfaced next to the naive Sharpe / bootstrap CI; it is NOT a gate input and
    changes no ship-rule verdict (the four-metric gate lives in lib/afml/gates).
    """
    label = "- **Lo (2002) serial-correlation-adjusted Sharpe (REPORTED — not a gate):**"
    if lo_sharpe is None:
        return f"{label} not computed (fewer events than the eta(q) horizon needs)."
    cf = lo_sharpe.correction_factor
    if math.isfinite(cf):
        reading = (
            "positive serial correlation deflates the annualized Sharpe"
            if cf < 1.0
            else "negative serial correlation inflates the annualized Sharpe"
            if cf > 1.0
            else "returns are serially independent at this horizon"
        )
    else:
        reading = "eta(q) undefined (degenerate variance / small-sample negative q-period variance)"
    return (
        f"{label} q={lo_sharpe.q}; eta(q)/√q correction factor = {_fmt(cf)} "
        f"(naive √q·SR = {_fmt(lo_sharpe.naive_annualized_sharpe)} → "
        f"Lo eta(q)·SR = {_fmt(lo_sharpe.lo_annualized_sharpe)}); {reading}."
    )


def _cemetery_section(empirics: EmpiricalSummary | None) -> list[str]:
    lines = ["## 7. Nearest cemetery analog", ""]
    nearest = empirics.nearest_cemetery if empirics is not None else None
    if nearest is None:
        return [*lines, "No comparable cemetery entry within similarity threshold.", ""]
    return [
        *lines,
        f"- **signal_id:** {nearest.get('signal_id', '')}",
        f"- **retirement_reason:** {nearest.get('reason', '')}",
        f"- **final_sharpe_252d:** {nearest.get('sharpe', '')}",
        f"- **similarity:** {nearest.get('similarity_note', '')}",
        "",
    ]


def _board_section(critique: CritiqueBundle | None) -> list[str]:
    lines = ["## 8. Board critique", ""]
    if critique is None:
        return [*lines, "Board: not requested.", ""]
    if critique.board is None:
        return [
            *lines,
            f"Board did not run: no reviewers available (framing: {critique.framing}).",
            "",
        ]
    by_role = {v.role: v for v in critique.board.verdicts}
    titles = (("auditor", "8.1 Auditor"), ("tester", "8.2 Tester"), ("risk", "8.3 Risk"))
    for role, heading in titles:
        v = by_role.get(role)
        if v is None:
            lines += [f"### {heading} — (absent)", "", "No verdict returned for this role.", ""]
            continue
        lines += [
            f"### {heading} — {v.verdict}",
            "",
            (v.rationale.strip() or "(no rationale text)"),
            "",
        ]
    lines += [f"**Unanimous PASS:** {critique.board.unanimous_pass}", ""]
    return lines


def _calibration_section(hypothesis: Hypothesis, outcome: str) -> list[str]:
    return [
        "## 9. Calibration & next step",
        "",
        "The historical gate above is **necessary, not sufficient**. The forward "
        f"{_spec_field(hypothesis, 'sample_target')}+-instance calibration is the "
        "**paper-trading phase** that begins only after advancement to `current_paper`; "
        "estimated-vs-realized hit-rate and EV-after-costs are then tracked live (paper) "
        "before any human-gated live consideration. Live capital is never reachable from "
        "this research loop.",
        "",
        f"**Next step:** {_NEXT_STEP.get(outcome, 'hold for review')}",
        "",
    ]
