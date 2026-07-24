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
import importlib
import inspect
import statistics
import subprocess
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from optionsr.agents.research.types import BoardOutcome, CampaignResult, GateOutcome, Hypothesis
from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE
from optionsr.lib.afml.gates import wilson_score_interval
from optionsr.lib.afml.haircut import haircut_from_returns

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

# Structure -> (sim module, sim function). Mirrors campaign_runner._SIM_DISPATCH
# so the A1 can pin the ACTUAL frozen strike/expiry defaults the sim priced when
# a spec left a leg param None -- read from the sim source (NO duplicated literal,
# so the pin can never drift from what was priced).
_STRUCTURE_SIM: dict[str, tuple[str, str]] = {
    "iron_condor": ("optionsr.sleeves.A.iron_condor_sim", "simulate_iron_condor_pnl"),
    "debit_vertical": ("optionsr.sleeves.A.debit_vertical_sim", "simulate_debit_vertical_pnl"),
    "long_call": ("optionsr.sleeves.A.long_call_sim", "simulate_long_call_pnl"),
    "long_put": ("optionsr.sleeves.A.long_put_sim", "simulate_long_put_pnl"),
    "put_debit_vertical": (
        "optionsr.sleeves.A.put_debit_vertical_sim",
        "simulate_put_debit_vertical_pnl",
    ),
    "call_credit_vertical": (
        "optionsr.sleeves.A.call_credit_vertical_sim",
        "simulate_call_credit_vertical_pnl",
    ),
    "put_credit_vertical": (
        "optionsr.sleeves.A.put_credit_vertical_sim",
        "simulate_put_credit_vertical_pnl",
    ),
}

#: Each priced leg/expiry param -> the sim module-level constant that names its
#: frozen default (some sims carry the DTE band as a typed signature default
#: instead; the resolver falls through to ``inspect.signature`` for those).
_STRUCTURE_PARAM_CONST: dict[str, str] = {
    "long_delta": "DEFAULT_LONG_DELTA",
    "short_delta": "DEFAULT_SHORT_DELTA",
    "target_dte": "DEFAULT_TARGET_DTE",
    "target_dte_low": "DEFAULT_TARGET_DTE_LOW",
    "target_dte_high": "DEFAULT_TARGET_DTE_HIGH",
}

_PRICED_PARAMS: tuple[str, ...] = (
    "long_delta",
    "short_delta",
    "target_dte",
    "target_dte_low",
    "target_dte_high",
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


def _a1_costs_sha256() -> str:
    """sha256 of ``config/costs.yaml`` (LOCK-005) as of A1 render. Honest note when unreadable."""
    path = _repo_root() / "config" / "costs.yaml"
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return f"{HASH_UNAVAILABLE} (config/costs.yaml unreadable)"


def _a1_repo_head_commit() -> str:
    """Best-effort repo HEAD sha as of A1 render. Never raises."""
    try:
        result = subprocess.run(
            ["git", "-C", str(_repo_root()), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return f"{HASH_UNAVAILABLE} (git rev-parse failed / not a checkout)"


def _sim_frozen_default(structure: str, param: str) -> object:
    """The frozen default the sim prices for ``param`` when a spec leaves it None.

    Read from the sim SOURCE (module-level ``DEFAULT_*`` constant preferred, else
    the sim function's typed signature default) so the A1 pin can never drift from
    what was actually priced. Returns None when the structure has no such leg
    (e.g. ``iron_condor`` has no single ``long_delta``) or the sim is unavailable.
    """
    mod_fn = _STRUCTURE_SIM.get(structure)
    if mod_fn is None:
        return None
    module_path, fn_name = mod_fn
    try:
        module = importlib.import_module(module_path)
    except Exception:  # pragma: no cover - import guard
        return None
    const_name = _STRUCTURE_PARAM_CONST.get(param)
    if const_name is not None:
        val = getattr(module, const_name, None)
        if val is not None:
            return val
    fn = getattr(module, fn_name, None)
    if fn is None:
        return None
    try:
        default = inspect.signature(fn).parameters[param].default
    except (KeyError, ValueError, TypeError):
        return None
    return None if default is inspect.Parameter.empty else default


def _fmt_param(value: object) -> str:
    if isinstance(value, bool) or value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.4f}"
    if isinstance(value, int):
        return str(value)
    return str(value)


def _spec_pin(hypothesis: Hypothesis, spec: object, param: str) -> object:
    """The pre-registered value of ``param``: the seed spec's field when the edge
    is seed-table (``campaign_runner`` uses the spec directly), else the
    hypothesis params (the agent-proposed path builds the spec from these)."""
    if spec is not None:
        return getattr(spec, param, None)
    return hypothesis.params.get(param)


def _priced_structure_params(hypothesis: Hypothesis) -> list[str]:
    """Pin the strike/expiry params ACTUALLY priced for the campaign's structure.

    For each leg/expiry param: the pre-registered value when the spec set it,
    else the sim's frozen default (read from the sim source) -- so a reader sees
    the concrete deltas/DTE the backtest priced even where the spec left them None.
    """
    structure = str(hypothesis.params.get("structure", "")).strip()
    if structure not in _STRUCTURE_SIM:
        return [
            f"- structure `{structure or '(unspecified)'}`: no wired PR-SIM-01 sim; "
            "strike/expiry priced-defaults n/a."
        ]
    spec: object = None
    try:
        from optionsr.agents.research.edge_backlog import spec_for

        spec = spec_for(hypothesis.edge_id)
    except Exception:  # pragma: no cover - lookup guard
        spec = None
    rows = [
        f"Structure `{structure}` priced with these strike/expiry params "
        "(pre-registered where the spec set them, else the sim's frozen default):",
        "",
        "| leg/expiry param | pre-registered | priced | source |",
        "| --- | --- | --- | --- |",
    ]
    for param in _PRICED_PARAMS:
        pinned = _spec_pin(hypothesis, spec, param)
        if pinned is not None:
            priced, source = pinned, "spec pre-registered"
        else:
            priced = _sim_frozen_default(structure, param)
            source = "sim frozen default" if priced is not None else "n/a for structure"
        rows.append(f"| {param} | {_fmt_param(pinned)} | {_fmt_param(priced)} | {source} |")
    return rows


def _registry_path() -> Path:
    return _repo_root() / "models" / "registry.yaml"


def _generating_model_and_cutoff() -> tuple[str | None, str | None, str | None]:
    """Read the generating (Hypothesis-agent) model + its knowledge cutoff from the
    registry ``claude_models`` block (READ-ONLY; never written here).

    Returns ``(primary, fallback, knowledge_cutoff)``. ``knowledge_cutoff`` is None
    when the registry records none -- looked for on the ``hypothesis_agent`` block
    first, then on a per-model block keyed by the primary model name (future-proof).
    """
    try:
        raw = yaml.safe_load(_registry_path().read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return (None, None, None)
    cm = raw.get("claude_models") if isinstance(raw, Mapping) else None
    if not isinstance(cm, Mapping):
        return (None, None, None)
    hyp = cm.get("hypothesis_agent")
    if not isinstance(hyp, Mapping):
        return (None, None, None)
    primary = hyp.get("primary")
    fallback = hyp.get("fallback")
    cutoff = hyp.get("knowledge_cutoff")
    if cutoff is None and isinstance(primary, str):
        model_block = cm.get(primary)
        if isinstance(model_block, Mapping):
            cutoff = model_block.get("knowledge_cutoff")
    return (
        str(primary) if primary is not None else None,
        str(fallback) if fallback is not None else None,
        str(cutoff) if cutoff is not None else None,
    )


def _oos_after_cutoff_row(campaign: CampaignResult | None, cutoff: date) -> str:
    """Boundary + n_events for the OOS subsample past the generating model's cutoff.

    Metrics are DEFERRED (per-window recompute on this subsample is heavy) -- the
    row states the boundary and event count only, and discloses the deferral.
    """
    times = list(campaign.oos_event_times) if campaign is not None else []
    after = [t for t in times if isinstance(t, datetime) and t.date() > cutoff]
    return (
        f"  - post-cutoff OOS subsample: boundary = events dated > {cutoff.isoformat()}; "
        f"n_events = {len(after)} of {len(times)} OOS events. Per-window metrics on this "
        "subsample are DEFERRED (heavy recompute; boundary + n_events only, disclosed)."
    )


def _llm_lookahead_flags(hypothesis: Hypothesis, campaign: CampaignResult | None) -> list[str]:
    """Early-assignment + LLM parametric-look-ahead standing known-debt lines."""
    del hypothesis  # structural/family flags, not per-hypothesis
    lines = [
        "- **Early assignment not modeled (short legs):** the sims price to the "
        "chosen expiry and never model early exercise/assignment of a short leg "
        "(American-style equity/ETF options). For credit/debit verticals and iron "
        "condors this can overstate held-to-expiry premium capture on deep-ITM "
        "short strikes near dividends; long-only structures are unaffected.",
    ]
    primary, fallback, cutoff = _generating_model_and_cutoff()
    model_str = primary or "(registry claude_models.hypothesis_agent.primary unreadable)"
    fallback_str = f", fallback {fallback}" if fallback else ""
    llm = (
        "- **LLM parametric look-ahead (generated hypotheses):** self-proposed "
        f"hypotheses come from an LLM (generating model {model_str}{fallback_str}) "
        "whose training data can cover the backtest window, so a 'discovered' edge "
        "may reflect memorized outcomes rather than an out-of-sample relationship. "
        "Memorization risk is MITIGATED (a required falsifiable mechanism statement + "
        "cross-family dedup gate a bare curve-fit) but NOT eliminated; treat generated "
        "families with this caveat."
    )
    lines.append(llm)
    parsed_cutoff: date | None = None
    if cutoff is not None:
        try:
            parsed_cutoff = date.fromisoformat(cutoff)
        except ValueError:
            parsed_cutoff = None
    if parsed_cutoff is not None:
        lines.append(_oos_after_cutoff_row(campaign, parsed_cutoff))
    else:
        lines.append(
            "  - post-cutoff OOS subsample: the registry claude_models block records "
            "NO knowledge_cutoff for the generating model, so the subsample boundary "
            "cannot be pinned here. DEFERRED pending a registry cutoff field; the reader "
            "computes boundary + n_events automatically once one is recorded (backlog E-class)."
        )
    return lines


def _methodology_notes() -> list[str]:
    """P-4 (DSR trial-count) + P-5 (Stage-A FDR) rulings, per PHASE0_RULINGS_2026-07-16."""
    rulings = "optionsr_logs/decisions/PHASE0_RULINGS_2026-07-16.md"
    return [
        f"- **DSR trial-count semantics (LOCK-035; P-4, {rulings}):** the deflated-Sharpe "
        "trial count N = local `n_study` + the generated-family cumulative floor "
        "(`config/generated_multiplicity.yaml`); the global trial-ledger count is "
        "ADVISORY-only. The principled upgrade -- empirical cross-trial Var[SR] via "
        "`deflated_sharpe(trial_sharpes=...)` fed by per-trial persistence -- is scheduled "
        "as backlog E1 and requires its own LOCK amendment (it changes verdict inputs).",
        f"- **Stage-A FDR procedure (P-5, {rulings}):** multiple-testing control across the "
        "Stage-A threshold grid is Benjamini-Hochberg, valid under the positive-regression-"
        "dependence (PRDS) shape of nested one-sided threshold tests on co-monotone statistics "
        "(Benjamini-Yekutieli 2001, Thm 1.2); the BY log(m) correction is NOT applied -- it "
        "guards arbitrary dependence this grid does not have and would cost real power for no "
        "added honesty.",
        "- **sigma_SR basis (R9(a), LOCK-035 amendment 002; source finding "
        "`optionsr_logs/audits/FABLE5_LOCK_ARCH_AUDIT_2026-07-23.md` M1):** "
        + SIGMA_SR_BASIS_NOTE
        + " The empirical path is CODED (`lib/afml/dsr.deflated_sharpe`'s "
        "`trial_sharpes=` branch, guarded by `dsr.assert_trial_sharpe_units`) and "
        "STAGED at both gate call sites (`lib/afml/gates.stage_b_gate` and "
        "`lib/afml/gates.delta1_oos_verdict`), but is NOT ACTIVATED: activation "
        "needs the DF-6 sigma_trial precondition (~100 clustered trials), the "
        "`config/sigma_sr_empirical.yaml` seam flipped to binding:true, and its "
        "own LOCK amendment.",
    ]


def _provenance_pins(hypothesis: Hypothesis) -> list[str]:
    """config/costs.yaml sha256 + repo HEAD + the priced strike/expiry defaults."""
    lines = [
        "- **config/costs.yaml sha256 (LOCK-005 cost model priced into the sim):** "
        f"`{_a1_costs_sha256()}` (as of A1 render)",
        f"- **repo HEAD (as of A1 render):** `{_a1_repo_head_commit()}`",
        "- The prereg record (verbatim above) pins the repo HEAD and costs.yaml sha256 "
        "captured at campaign start (git-order discipline); these render-time pins are the "
        "A1's self-contained copy.",
        "",
        "### Sim structure params priced",
        "",
        *_priced_structure_params(hypothesis),
    ]
    return lines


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
        "OOS AUC/path-IC render n/a unless the gate payload supplies oos_auc/oos_path_ic. "
        + SIGMA_SR_BASIS_NOTE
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


def _known_debt_flags(
    hypothesis: Hypothesis,
    coverage_registry_path: Path | None,
    campaign: CampaignResult | None = None,
) -> list[str]:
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
    lines.extend(_llm_lookahead_flags(hypothesis, campaign))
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


def _haircut_diagnostic(campaign: CampaignResult | None) -> list[str]:
    """The report-only Harvey & Liu (2015) multiple-testing haircut Sharpe line.

    Institutions require the multiple-testing-adjusted ("haircut") Sharpe reported
    alongside the raw SR/DSR (institutional #9/#25). Computed here from the
    campaign's per-event net-PnL series and its study trial count (``n_study``)
    via the shared lib helper — the same per-observation scale the DSR consumes.
    REPORT-ONLY (LOCK-025): it never changes the gate verdict or the four-metric
    ship-rule pass/fail.
    """
    label = "Multiple-testing haircut Sharpe (report-only, Harvey-Liu 2015)"
    if campaign is None:
        return [f"- **{label}:** n/a (no campaign series)."]
    haircut = haircut_from_returns(campaign.net_pnls, n_trials=campaign.n_study)
    if haircut is None:
        return [f"- **{label}:** n/a (fewer than 2 finite events or zero dispersion)."]
    return [
        f"- **{label}:** {_fmt_metric(haircut.haircut_sharpe)} on the per-observation "
        f"(DSR) scale — the observed per-event Sharpe {_fmt_metric(haircut.observed_sharpe)} "
        f"deflated for N = {haircut.n_trials} simultaneous trials (Bonferroni; haircut ratio "
        f"{_fmt_metric(haircut.haircut_ratio)}, adjusted p = {_fmt_metric(haircut.adjusted_pvalue)}). "
        "A second multiple-testing lens alongside the DSR; report-only, it does NOT change "
        "the gate verdict."
    ]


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
        f"- _{SIGMA_SR_BASIS_NOTE}_",
        *_haircut_diagnostic(campaign),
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
        "## Provenance pins",
        "",
        *_provenance_pins(hypothesis),
        "",
        "## Methodology notes (P-4/P-5 rulings)",
        "",
        *_methodology_notes(),
        "",
        "## Known-debt flags carried into paper",
        "",
        *_known_debt_flags(hypothesis, coverage_registry_path, campaign),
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
