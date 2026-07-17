"""A1 pre-paper promotion report writer (LOCK-029 amendment 001 §A9).

The Reporting Agent's first artifact template. Per the §A9 table
(``optionsr_logs/decisions/LOCK-029_amendment_001_runtime_stack_umbrella.md``):

- **Trigger:** Gate ADVANCE + Board unanimous PASS
- **Reads:** gate verdict, prereg/memo, audit (Board) reports
- **Writes:** ``optionsr_logs/reports/promotion/<strategy>/A1.md``

All Reporting Agent templates are "deterministic Python writing markdown. No
LLM in the report generation path" (§A9). The operator reads A1 before the
squash-merge that gates paper promotion (§A9), so the report is evidentiary:

- every artifact URI is listed with its sha256, or an honest
  ``hash unavailable`` when no local bytes exist to hash (e.g. ``s3://`` URIs);
- the report carries a self-hash: the final ``CONTENT-SHA256:`` line is the
  sha256 of every byte above it, and a sibling ``A1.sha256`` file repeats that
  digest so tampering with either file is detectable;
- the literal ``READY-FOR-PAPER: yes`` marker appears ONLY when the
  deterministic gate advanced (LOCK-030 D3) AND the Board was a unanimous
  PASS — otherwise ``READY-FOR-PAPER: no (<reason>)`` states why.

This writer computes NO advancement verdict; it formats the gate/Board facts
it is handed. The strategy key is ``hypothesis.sleeve_id``.
"""

from __future__ import annotations

import hashlib
import statistics
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

import yaml

from optionsr.agents.research.types import BoardOutcome, CampaignResult, GateOutcome, Hypothesis
from optionsr.lib.afml.gates import wilson_score_interval

__all__ = [
    "HASH_LINE_PREFIX",
    "HASH_UNAVAILABLE",
    "a1_from_cycle",
    "a1_report_path",
    "write_a1_report",
]

#: Prefix of the final self-hash line. Everything ABOVE this line is hashed.
HASH_LINE_PREFIX = "CONTENT-SHA256: "

#: Honest placeholder when no local bytes exist to hash (e.g. s3:// URIs).
HASH_UNAVAILABLE = "hash unavailable"

# The four ship-rule metrics (LOCK-027 constants live in lib/afml/gates.py;
# key names match the gate's metrics dict as rendered by research/reports.py).
_FOUR_METRICS: tuple[tuple[str, str], ...] = (
    ("auc", "AUC"),
    ("path_ic", "path-IC"),
    ("dsr", "DSR"),
    ("net_sharpe", "net Sharpe"),
)


def a1_report_path(reports_root: Path, strategy_key: str) -> Path:
    """§A9 path: ``<reports_root>/promotion/<strategy>/A1.md``."""
    return reports_root / "promotion" / strategy_key / "A1.md"


def _fmt_metric(value: object) -> str:
    return f"{value:.4f}" if isinstance(value, int | float) else "n/a"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _local_candidate(uri: str) -> Path | None:
    """Map a URI to a local path when one can exist; None for remote schemes."""
    if uri.startswith("file://"):
        return Path(uri[len("file://") :])
    if "://" in uri:  # s3://, https://, ... -- no local bytes to hash
        return None
    return Path(uri)


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _coverage_registry_default() -> Path:
    return _repo_root() / "config" / "data_coverage.yaml"


def _book_identity(hypothesis: Hypothesis) -> str:
    book = hypothesis.params.get("book")
    if isinstance(book, str) and book.strip():
        return book.strip()
    dataset = str(hypothesis.params.get("dataset", ""))
    if dataset.startswith("system:"):
        system_id = dataset.split(":", 1)[1]
        for spec_path in (_repo_root() / "src" / "optionsr" / "sleeves").glob("H[0-3]/*/spec.yaml"):
            try:
                raw = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
            except (OSError, yaml.YAMLError):
                continue
            if isinstance(raw, Mapping) and raw.get("system_id") == system_id and raw.get("book"):
                return str(raw["book"])
    return "(not recorded)"


def _universe_identity(hypothesis: Hypothesis, campaign: CampaignResult | None) -> str:
    params = hypothesis.params
    policy = params.get("universe_policy")
    universe = params.get("universe")
    pieces: list[str] = []
    if isinstance(policy, str) and policy:
        pieces.append(f"policy={policy}")
    if isinstance(universe, list | tuple) and universe:
        tickers = [str(t) for t in universe]
        sample = ", ".join(tickers[:8])
        pieces.append(
            f"explicit={len(tickers)} ticker(s) [{sample}{'…' if len(tickers) > 8 else ''}]"
        )
    coverage = campaign.coverage if campaign is not None else None
    if isinstance(coverage, Mapping):
        cov_universe = coverage.get("universe")
        if isinstance(cov_universe, list | tuple) and cov_universe:
            pieces.append(f"campaign_coverage_universe_n={len(cov_universe)}")
    return "; ".join(pieces) if pieces else "(not recorded)"


def _identity_table(
    hypothesis: Hypothesis,
    campaign: CampaignResult | None,
    coverage_registry_path: Path | None,
) -> list[str]:
    rows = [
        ("strategy_key", hypothesis.sleeve_id),
        ("edge_id", hypothesis.edge_id),
        ("hypothesis_id", hypothesis.hypothesis_id),
        ("book", _book_identity(hypothesis)),
        ("universe", _universe_identity(hypothesis, campaign)),
        ("structure", str(hypothesis.params.get("structure", "(unspecified)"))),
        ("trigger", str(hypothesis.params.get("trigger", "(unspecified)"))),
        ("entry_basis", _entry_basis(hypothesis, _load_coverage_registry(coverage_registry_path))),
    ]
    return ["| field | value |", "| --- | --- |", *(f"| {k} | {v} |" for k, v in rows)]


def _verbatim_block(text: str | None) -> list[str]:
    if not text:
        return ["Pre-registration text not available to A1 writer."]
    return ["```markdown", text.rstrip(), "```"]


def _metric(metrics: Mapping[str, float], key: str) -> object:
    return metrics.get(key)


def _window_row(
    *,
    name: str,
    values: Sequence[float],
    metrics: Mapping[str, float],
    keys: tuple[str, str, str, str],
) -> str:
    vals = [float(v) for v in values if isinstance(v, int | float) and not isinstance(v, bool)]
    n = len(vals)
    hits = sum(1 for v in vals if v > 0.0)
    lo, hi = wilson_score_interval(hits, n) if n else (0.0, 1.0)
    hit = hits / n if n else float("nan")
    auc_key, path_ic_key, dsr_key, sharpe_key = keys
    return (
        f"| {name} | {n} | {hits}/{n} | {_fmt_metric(hit)} "
        f"[{_fmt_metric(lo)}, {_fmt_metric(hi)}] | {_fmt_metric(_metric(metrics, auc_key))} | "
        f"{_fmt_metric(_metric(metrics, path_ic_key))} | {_fmt_metric(_metric(metrics, dsr_key))} | "
        f"{_fmt_metric(_metric(metrics, sharpe_key))} |"
    )


def _metrics_by_window(
    campaign: CampaignResult | None, gate: GateOutcome, metrics: Mapping[str, float]
) -> list[str]:
    del gate  # metrics dict is the rendered gate payload; kept for signature clarity.
    rows = [
        "| window | n trades | wins | hit-rate Wilson 80% bounds | AUC | path-IC | DSR | net Sharpe |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |",
    ]
    if campaign is None:
        return [
            *rows,
            "| discovery | n/a | n/a | n/a | n/a | n/a | n/a | n/a |",
            "| disjoint OOS | n/a | n/a | n/a | n/a | n/a | n/a | n/a |",
        ]
    rows.append(
        _window_row(
            name="discovery / Stage-B",
            values=campaign.net_pnls,
            metrics=metrics,
            keys=("auc", "path_ic", "dsr", "net_sharpe"),
        )
    )
    rows.append(
        _window_row(
            name="disjoint OOS / delta-1",
            values=campaign.oos_net_stopfill,
            metrics=metrics,
            keys=("oos_auc", "oos_path_ic", "oos_dsr", "oos_net_sharpe"),
        )
    )
    rows.append("")
    rows.append(
        "Wilson bounds are two-sided 80% score intervals on per-window hit-rate; "
        "OOS AUC/path-IC render n/a unless the gate payload supplies oos_auc/oos_path_ic."
    )
    return rows


def _summary(values: Sequence[float]) -> dict[str, float]:
    vals = [float(v) for v in values if isinstance(v, int | float) and not isinstance(v, bool)]
    if not vals:
        return {
            k: float("nan")
            for k in ("n", "mean", "median", "std", "min", "p5", "p95", "max", "hit_rate")
        }
    sorted_vals = sorted(vals)
    n = len(sorted_vals)

    def pct(q: float) -> float:
        if n == 1:
            return sorted_vals[0]
        pos = (n - 1) * q
        lo = int(pos)
        hi = min(lo + 1, n - 1)
        frac = pos - lo
        return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac

    return {
        "n": float(n),
        "mean": statistics.fmean(sorted_vals),
        "median": statistics.median(sorted_vals),
        "std": statistics.stdev(sorted_vals) if n > 1 else 0.0,
        "min": sorted_vals[0],
        "p5": pct(0.05),
        "p95": pct(0.95),
        "max": sorted_vals[-1],
        "hit_rate": sum(1 for v in sorted_vals if v > 0.0) / n,
    }


def _per_trade_summary(campaign: CampaignResult | None) -> list[str]:
    rows = [
        "| window | n | mean | median | std | min | p5 | p95 | max | hit_rate |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    if campaign is None:
        return [*rows, "| discovery | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |"]
    for name, values in (
        ("discovery / Stage-B", campaign.net_pnls),
        ("disjoint OOS / delta-1", campaign.oos_net_stopfill),
    ):
        s = _summary(values)
        rows.append(
            f"| {name} | {_fmt_metric(s['n'])} | {_fmt_metric(s['mean'])} | "
            f"{_fmt_metric(s['median'])} | {_fmt_metric(s['std'])} | {_fmt_metric(s['min'])} | "
            f"{_fmt_metric(s['p5'])} | {_fmt_metric(s['p95'])} | {_fmt_metric(s['max'])} | "
            f"{_fmt_metric(s['hit_rate'])} |"
        )
    return rows


def _pbo_diagnostic(campaign: CampaignResult | None) -> list[str]:
    """The P-2 REPORTED-DIAGNOSTIC line: CSCV PBO across a grid family.

    Report-only and clearly labeled NOT a gate (the campaign runner rides the
    value on ``campaign.pbo`` exactly as it rides ``coverage``). Renders the
    value for a grid campaign, an honest null-reason where CSCV could not run,
    or n/a for a single-threshold / blocked campaign (no grid family).
    """
    header = ["", "## Reported diagnostics (not gates)", ""]
    prefix = "- **PBO (CSCV, AFML Ch 11) — REPORTED DIAGNOSTIC, not a gate:** "
    pbo = campaign.pbo if campaign is not None else None
    if not isinstance(pbo, Mapping):
        return [*header, f"{prefix}n/a (no grid family; single-threshold or blocked campaign)."]
    value = pbo.get("value")
    n_configs = pbo.get("n_configs")
    method = pbo.get("method")
    if isinstance(value, int | float) and not isinstance(value, bool):
        return [
            *header,
            f"{prefix}{_fmt_metric(value)} across {n_configs} grid configs "
            f"(method={method}); report-only, does not affect the gate verdict.",
        ]
    return [
        *header,
        f"{prefix}n/a — {pbo.get('reason')} (n_configs={n_configs}, method={method}); report-only.",
    ]


def _load_coverage_registry(path: Path | None) -> Mapping[str, object]:
    p = path or _coverage_registry_default()
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return {"_error": str(p)}
    return raw if isinstance(raw, Mapping) else {"_error": str(p)}


def _entry_basis(hypothesis: Hypothesis, coverage: Mapping[str, object]) -> str:
    dataset = str(hypothesis.params.get("dataset", ""))
    datasets = coverage.get("datasets") if isinstance(coverage, Mapping) else None
    basis = ""
    if isinstance(datasets, Mapping):
        row = datasets.get(dataset)
        if isinstance(row, Mapping):
            basis = str(row.get("consumption_basis", ""))
    if "t+1" in basis.lower():
        return f"{dataset}: {basis}"
    if dataset == "iv_surface" or dataset.startswith("system:"):
        return f"{dataset}: EOD-derived trigger; A1 declares t+1 entry basis (R9 disclosure)"
    return (
        f"{dataset or '(unknown dataset)'}: entry basis not marked EOD-derived in coverage registry"
    )


def _known_debt_flags(hypothesis: Hypothesis, coverage_registry_path: Path | None) -> list[str]:
    coverage = _load_coverage_registry(coverage_registry_path)
    lines: list[str] = []
    universe = coverage.get("universe") if isinstance(coverage, Mapping) else None
    if isinstance(universe, Mapping) and universe.get("known_debt"):
        lines.append(f"- **K49 liquid-universe as-of bias:** {universe['known_debt']}")
    else:
        lines.append(
            "- **K49 liquid-universe as-of bias:** coverage registry note unavailable; "
            "standing A1 flag still applies until per-date universe evaluation ships."
        )
    lines.append(
        "- **Survivorship caveat:** liquid_chain membership is resolved from chain-bearing, "
        "liquid/priced names available to the research lake; mid-window delistings and absent "
        "partitions are not a CRSP-like survivor-free universe."
    )
    lines.append(
        "- **Delisting mid-hold convention (R-8):** a held position whose settlement print is "
        "absent at the sim's exit date (the name delisted / merged / was acquired mid-hold) is "
        "EXCLUDED from the PnL sample as a structured sim skip (missing_underlying_close / "
        "missing_expiry_underlying / missing_settlement_underlying), never terminal-return "
        "modeled and never carried at a stale mark; skip counts are ledger-visible in the "
        "campaign artifact (`sim_skips`). Bias: delistings correlate with extreme moves, so "
        "exclusion can flatter short-premium PnL and understate long-premium tail wins."
    )
    lines.append(f"- **t+0/t+1 entry basis:** {_entry_basis(hypothesis, coverage)}")
    datasets = coverage.get("datasets") if isinstance(coverage, Mapping) else None
    if isinstance(datasets, Mapping):
        lines.append("- **Dataset coverage stamps from config/data_coverage.yaml:**")
        for name, row in sorted(datasets.items()):
            if not isinstance(row, Mapping):
                continue
            start = row.get("coverage_start", "?")
            end = row.get("coverage_end", "?")
            note = str(row.get("note", "")).strip().replace("\n", " ")
            if len(note) > 260:
                note = note[:257] + "…"
            lines.append(f"  - `{name}`: {start} -> {end}" + (f"; {note}" if note else ""))
    gaps = coverage.get("gaps") if isinstance(coverage, Mapping) else None
    open_gaps = [g for g in gaps or [] if isinstance(g, Mapping) and g.get("status") == "open"]
    if open_gaps:
        lines.append("- **Open data holes from config/data_coverage.yaml:**")
        for gap in open_gaps:
            lines.append(
                f"  - `{gap.get('id', '(unknown)')}` dataset={gap.get('dataset', '?')} "
                f"window={gap.get('gap_start', '?')}->{gap.get('gap_end', '?')}: "
                f"{str(gap.get('note', '')).strip()}"
            )
    else:
        lines.append(
            "- **Open data holes from config/data_coverage.yaml:** none recorded/readable."
        )
    return lines


def _ready_marker(gate: GateOutcome, board: BoardOutcome) -> str:
    """The literal promotion marker. ``yes`` ONLY on gate-advanced + unanimous PASS."""
    if gate.advanced and board.unanimous_pass:
        return "READY-FOR-PAPER: yes"
    reasons: list[str] = []
    if not gate.advanced:
        reasons.append(
            f"gate did not advance: verdict={gate.verdict}, "
            f"stage_b={gate.stage_b_verdict}, delta1={gate.delta1_verdict}"
        )
    if not board.unanimous_pass:
        dissent = board.dissent
        if dissent:
            detail = ", ".join(
                f"{v.role}={v.verdict}{' [errored]' if v.errored else ''}" for v in dissent
            )
            reasons.append(f"Board not unanimous: {detail}")
        else:
            roles = sorted(v.role for v in board.verdicts)
            reasons.append(f"Board not unanimous: required role(s) missing (have: {roles})")
    return f"READY-FOR-PAPER: no ({'; '.join(reasons)})"


def write_a1_report(
    reports_root: Path,
    *,
    hypothesis: Hypothesis,
    gate: GateOutcome,
    board: BoardOutcome,
    correlation_id: str,
    memo_path: Path | None,
    memo_sha256: str | None,
    artifact_uris: list[str],
    artifact_hashes: dict[str, str],
    metrics: dict[str, float],
    now: datetime,
    campaign: CampaignResult | None = None,
    prereg_path: Path | None = None,
    prereg_text: str | None = None,
    coverage_registry_path: Path | None = None,
) -> Path:
    """Write the A1 pre-paper report; return its path.

    Deterministic markdown from the facts handed in -- no verdict is computed
    here. ``artifact_hashes`` maps artifact URI -> sha256; URIs with no entry
    render an honest ``hash unavailable``. A sibling ``A1.sha256`` is written
    next to ``A1.md`` carrying the same content digest as the report's final
    ``CONTENT-SHA256:`` line (the sha256 of every byte above that line).
    """
    strategy_key = hypothesis.sleeve_id
    path = a1_report_path(reports_root, strategy_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    plan_text = prereg_text
    if plan_text is None and prereg_path is not None and prereg_path.is_file():
        plan_text = prereg_path.read_text(encoding="utf-8")

    lines: list[str] = [
        f"# A1 pre-paper report — {strategy_key}",
        "",
        f"**Strategy key:** {strategy_key}",
        f"**Hypothesis:** {hypothesis.hypothesis_id}  ·  **Edge:** {hypothesis.edge_id}",
        f"**Correlation id:** {correlation_id}",
        f"**Written:** {now.isoformat()}",
        f"**Holding-period book:** {_book_identity(hypothesis)}",
        f"**Universe:** {_universe_identity(hypothesis, campaign)}",
        "**Doctrine:** LOCK-029 amendment 001 §A9 — deterministic Python writing "
        "markdown; no LLM in the report generation path.",
        "",
        "## Strategy identity",
        "",
        *(_identity_table(hypothesis, campaign, coverage_registry_path)),
        "",
        "## Pre-registered plan (verbatim)",
        "",
        *(_verbatim_block(plan_text)),
        "",
        "## Memo",
        "",
        f"- **memo path:** {memo_path if memo_path is not None else '(no memo)'}",
        f"- **memo sha256:** {memo_sha256 if memo_sha256 else HASH_UNAVAILABLE}",
        "",
        "## Artifacts",
        "",
    ]
    if artifact_uris:
        for uri in artifact_uris:
            lines.append(f"- `{uri}` — sha256: {artifact_hashes.get(uri) or HASH_UNAVAILABLE}")
    else:
        lines.append("- (no artifacts recorded)")
    lines += [
        "",
        "## Deterministic gate (LOCK-030 D3 — binding)",
        "",
        f"- **verdict:** {gate.verdict} (advanced={gate.advanced})",
        f"- **stage-B verdict:** {gate.stage_b_verdict}  ·  "
        f"**delta-1 verdict:** {gate.delta1_verdict}",
        "- "
        + "  ·  ".join(
            f"**{label}:** {_fmt_metric(gate.metrics.get(key, metrics.get(key)))}"
            for key, label in _FOUR_METRICS
        ),
    ]
    if gate.reason:
        lines.append(f"- **reason:** {gate.reason}")
    extra = {k: v for k, v in sorted(metrics.items()) if k not in dict(_FOUR_METRICS)}
    if extra:
        lines += ["", "### Supplementary metrics", ""]
        lines += [f"- {k}: {_fmt_metric(v)}" for k, v in extra.items()]
    lines += _pbo_diagnostic(campaign)
    lines += [
        "",
        "## Metrics by window (with Wilson hit-rate bounds)",
        "",
        *_metrics_by_window(campaign, gate, metrics),
        "",
        "## Disjoint-OOS Council",
        "",
        f"- **delta-1 verdict:** {gate.delta1_verdict}",
        f"- **OOS net Sharpe:** {_fmt_metric(metrics.get('oos_net_sharpe'))}",
        f"- **OOS DSR:** {_fmt_metric(metrics.get('oos_dsr'))}",
        "",
        "## Per-trade summary statistics",
        "",
        *_per_trade_summary(campaign),
        "",
        "## Board votes (verbatim)",
        "",
    ]
    for v in board.verdicts:
        rationale = v.rationale.strip() or "(no rationale text)"
        lines.extend(
            [
                f"### {v.role} — {v.verdict}",
                "",
                f"- **report:** {v.report_uri or '(no uri)'}",
                f"- **errored:** {v.errored}",
                "",
                rationale,
                "",
            ]
        )
    lines += [
        f"**Unanimous PASS:** {board.unanimous_pass}",
        "",
        "## Known-debt flags carried into paper",
        "",
        *_known_debt_flags(hypothesis, coverage_registry_path),
        "",
        _ready_marker(gate, board),
        "",
    ]

    body = "\n".join(lines)
    digest = _sha256_bytes(body.encode("utf-8"))
    path.write_text(f"{body}{HASH_LINE_PREFIX}{digest}\n", encoding="utf-8")
    path.with_name("A1.sha256").write_text(f"{digest}\n", encoding="utf-8")
    return path


def a1_from_cycle(
    reports_root: Path,
    *,
    hypothesis: Hypothesis,
    gate: GateOutcome,
    board: BoardOutcome,
    correlation_id: str,
    memo_path: Path | None = None,
    artifact_uris: Sequence[str] = (),
    now: datetime | None = None,
    campaign: CampaignResult | None = None,
    prereg_path: Path | None = None,
    coverage_registry_path: Path | None = None,
) -> Path:
    """One-call seam for the research loop: compute hashes, then write A1.

    Convenience wrapper so the loop (B-6 wires the actual call) hands over only
    what a cycle already has. Hash policy: the memo file's bytes are hashed
    when ``memo_path`` names an existing file; each artifact URI is hashed only
    when it resolves to a local file (plain paths or ``file://``) -- remote
    URIs such as ``s3://`` render ``hash unavailable`` unless local bytes exist.
    """
    memo_sha256 = _sha256_file(memo_path) if memo_path is not None and memo_path.is_file() else None
    artifact_hashes: dict[str, str] = {}
    for uri in artifact_uris:
        local = _local_candidate(uri)
        if local is not None and local.is_file():
            artifact_hashes[uri] = _sha256_file(local)
    return write_a1_report(
        reports_root,
        hypothesis=hypothesis,
        gate=gate,
        board=board,
        correlation_id=correlation_id,
        memo_path=memo_path,
        memo_sha256=memo_sha256,
        artifact_uris=list(artifact_uris),
        artifact_hashes=artifact_hashes,
        metrics=dict(gate.metrics),
        now=now or datetime.now(UTC),
        campaign=campaign,
        prereg_path=prereg_path,
        coverage_registry_path=coverage_registry_path,
    )
