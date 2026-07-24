"""LLM parametric-look-ahead CONTROL (institutional GAP 6).

The autonomous loop's hypotheses come from an LLM whose training data can span
the 2007-2026 backtest window, so a "survivor" could reflect *memorization* of
what worked historically rather than a genuine out-of-sample edge. The existing
P-3 line in ``optionsr.agents.reporting.a1_pre_paper`` only *discloses* this and
DEFERS the actual recompute; this module is the real, complementary CONTROL that
the disclosure defers to. It is a DETECTION / REPORTING tool only — it never
advances a survivor, never writes a gate verdict, and touches no ``lib/afml``
gate constant (LOCK-027). Detecting nothing is NOT proof that look-ahead is
absent; a clean result narrows, it does not close, the gap.

Two complementary probes, both computed READ-ONLY from a persisted campaign
artifact's ``per_trial`` blocks (P-1), never by re-touching the lake:

* **Post-cutoff subsample (memorization-specific).** Split the campaign's events
  (discovery + OOS pooled) by event date into PRE-cutoff (the model could have
  seen this outcome) vs POST-cutoff (it provably could not), using the GENERATING
  model's knowledge cutoff. Recompute {mean net-PnL, net Sharpe, DSR, hit-rate}
  on each side (reusing the canonical ``delta1_oos_verdict`` metric bundle). The
  memorization signature is strong PRE-cutoff performance that MATERIALLY DECAYS
  POST-cutoff. Small-n is handled honestly: below the power floor the verdict is
  UNDERPOWERED (``memorization_suspected = None``), never a false all-clear.

* **Parametrization robustness.** The LLM hand-picks specific thresholds. The
  grid campaign already re-ran the neighbouring thresholds; this probe reads that
  sensitivity curve and flags BRITTLENESS — an edge strong at exactly one
  hand-picked setting whose every neighbour collapses (over-specific
  parametrization = a memorization / overfit smell) — vs graceful degradation.
  An optional injected re-run seam lets the promotion path extend the curve with
  live DTE/delta perturbations later; the READ-ONLY path uses the grid alone.

The pre-declared decision thresholds below are detection heuristics. The two
power floors REUSE the study gate's ``STAGE_A_MIN_EVENTS`` and the "strong"
Sharpe bar REUSES ``SHIP_SHARPE_MIN`` so the probe's notion of "enough events"
and "ship-worthy" matches the binding gate rather than inventing new numbers.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from optionsr.lib.afml.dsr import SIGMA_SR_BASIS_NOTE
from optionsr.lib.afml.gates import (
    SHIP_SHARPE_MIN,
    STAGE_A_MIN_EVENTS,
    delta1_oos_verdict,
)

__all__ = [
    "BRITTLE_MIN_CELLS",
    "BRITTLE_SUPPORT_RETAINED_FRACTION",
    "MEMO_DECAY_RETAINED_FRACTION",
    "MEMO_MIN_POST_EVENTS",
    "MEMO_MIN_PRE_EVENTS",
    "MEMO_PRE_STRONG_SHARPE",
    "CellPoint",
    "CutoffUnavailableError",
    "LookaheadReport",
    "ParametrizationProbeResult",
    "PostCutoffProbeResult",
    "ResolvedCutoff",
    "SubsampleMetrics",
    "load_campaign_artifact",
    "parametrization_robustness_probe",
    "post_cutoff_subsample_probe",
    "resolve_knowledge_cutoff",
    "run_lookahead_harness",
    "select_cell",
    "subsample_metrics",
]

# --- pre-declared detection thresholds (NOT gate constants; LOCK-027 clean) ----

#: A subsample must carry at least this many events before its metrics are
#: trusted. REUSES the study gate's own power floor so "enough events" means the
#: same here as in ``lib/afml/gates``.
MEMO_MIN_PRE_EVENTS: int = STAGE_A_MIN_EVENTS
MEMO_MIN_POST_EVENTS: int = STAGE_A_MIN_EVENTS

#: "Strong historically" = PRE-cutoff net Sharpe at least the ship floor: on data
#: the model could have seen, the edge would look ship-worthy. REUSES the gate's
#: ship-Sharpe bar rather than inventing a threshold.
MEMO_PRE_STRONG_SHARPE: float = SHIP_SHARPE_MIN

#: "Material decay" = POST-cutoff net Sharpe retains <= this fraction of the
#: PRE-cutoff net Sharpe (0.5 => the edge keeps <= half its historical Sharpe on
#: provably-unseen data). Chosen conservatively: only a clear halving (or a sign
#: flip, which trivially satisfies it) raises the memorization flag.
MEMO_DECAY_RETAINED_FRACTION: float = 0.5

#: Minimum grid cells (parameter settings) carrying a finite metric before the
#: sensitivity SHAPE is judged; below this the brittleness probe is UNDERPOWERED.
BRITTLE_MIN_CELLS: int = 3

#: A neighbouring parameter setting "supports" the peak when it retains at least
#: this fraction of the peak metric. If NO neighbour supports the peak, the edge
#: works at exactly one hand-picked setting => BRITTLE.
BRITTLE_SUPPORT_RETAINED_FRACTION: float = 0.5


# --- knowledge-cutoff resolution ---------------------------------------------

DEFAULT_CUTOFF_CONFIG = Path("config/model_knowledge_cutoffs.yaml")


class CutoffUnavailableError(RuntimeError):
    """Raised (fail-loud) when no sourced knowledge cutoff can be resolved.

    A null / unconfirmed config entry, or an absent model id, with no explicit
    ``--cutoff`` override is a HARD ERROR — the probe never invents a date.
    """


@dataclass(frozen=True)
class ResolvedCutoff:
    model_id: str
    cutoff: dt.date
    source: str  # "cli-override" | "config(confirmed)" | "config(UNCONFIRMED)"
    confirmed: bool


def _load_yaml(path: Path) -> Mapping[str, Any]:
    import yaml

    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(raw, Mapping):
        raise CutoffUnavailableError(f"cutoff config {path} is not a mapping")
    return raw


def resolve_knowledge_cutoff(
    model_id: str,
    *,
    config_path: Path | str = DEFAULT_CUTOFF_CONFIG,
    cli_override: str | dt.date | None = None,
) -> ResolvedCutoff:
    """Resolve the generating model's knowledge cutoff, fail-loud when unsourced.

    Precedence: an explicit ``cli_override`` (operator-typed, treated confirmed)
    wins; else a parseable, confirmed config entry; else a parseable but
    UNCONFIRMED config entry is used with ``confirmed=False`` (the caller surfaces
    a 《confirm》 warning). A null / unparseable / absent entry with no override is
    a :class:`CutoffUnavailableError` — never a silently-invented date.
    """
    if cli_override is not None:
        cutoff = cli_override if isinstance(cli_override, dt.date) else _parse_date(cli_override)
        if cutoff is None:
            raise CutoffUnavailableError(f"--cutoff {cli_override!r} is not an ISO date")
        return ResolvedCutoff(model_id, cutoff, "cli-override", confirmed=True)

    path = Path(config_path)
    if not path.exists():
        raise CutoffUnavailableError(
            f"no cutoff config at {path}; confirm the cutoff there or pass --cutoff YYYY-MM-DD"
        )
    entries = _load_yaml(path).get("cutoffs")
    entry = entries.get(model_id) if isinstance(entries, Mapping) else None
    if not isinstance(entry, Mapping):
        raise CutoffUnavailableError(
            f"no cutoff entry for model {model_id!r} in {path}; add one and confirm it, "
            "or pass --cutoff YYYY-MM-DD"
        )
    cutoff = _parse_date(entry.get("knowledge_cutoff"))
    if cutoff is None:
        raise CutoffUnavailableError(
            f"model {model_id!r} has no sourced knowledge_cutoff in {path} "
            "(《confirm》 pending); pass --cutoff YYYY-MM-DD to run the probe"
        )
    confirmed = bool(entry.get("confirmed", False))
    return ResolvedCutoff(
        model_id,
        cutoff,
        "config(confirmed)" if confirmed else "config(UNCONFIRMED)",
        confirmed=confirmed,
    )


def _parse_date(value: Any) -> dt.date | None:
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def _to_date(value: Any) -> dt.date | None:
    """Normalise a per_trial ``event_times`` entry (ISO datetime string) to a date."""
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.datetime.fromisoformat(str(value)).date()
    except ValueError:
        return _parse_date(value)


# --- subsample metrics (canonical reuse) -------------------------------------


@dataclass(frozen=True)
class SubsampleMetrics:
    n_events: int
    mean_pnl: float
    net_sharpe: float
    dsr: float
    hit_rate: float
    events_per_year: float
    underpowered: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_events": self.n_events,
            "mean_pnl": _jsonf(self.mean_pnl),
            "net_sharpe": _jsonf(self.net_sharpe),
            "dsr": _jsonf(self.dsr),
            "hit_rate": _jsonf(self.hit_rate),
            "events_per_year": _jsonf(self.events_per_year),
            "underpowered": self.underpowered,
        }


def subsample_metrics(
    net_pnls: Sequence[float],
    event_times: Sequence[Any],
    *,
    n_study: int,
) -> SubsampleMetrics:
    """Metric bundle {mean, net Sharpe, DSR, hit-rate} for one event subsample.

    REUSES the canonical ``lib.afml.gates.delta1_oos_verdict`` so the numbers are
    byte-identical to what the binding OOS gate computes (annualization, ddof=1
    Sharpe, DSR-only-when n>=30, the minBTL/UNDERPOWERED power gate). ``binom_p``
    is irrelevant here (memorization comparison reads the economics only) and is
    passed as NaN.
    """
    verdict = delta1_oos_verdict(
        net_stopfill=list(net_pnls),
        binom_p=float("nan"),
        event_times=list(event_times),
        n_trials=n_study,
    )
    return SubsampleMetrics(
        n_events=verdict.n_events,
        mean_pnl=verdict.mean_net,
        net_sharpe=verdict.net_sharpe,
        dsr=verdict.dsr,
        hit_rate=verdict.hit_rate,
        events_per_year=verdict.events_per_year,
        underpowered=verdict.underpowered,
    )


# --- probe 1: post-cutoff subsample ------------------------------------------


@dataclass(frozen=True)
class PostCutoffProbeResult:
    verdict: str  # "MEMORIZATION_SUSPECTED" | "CLEAN" | "UNDERPOWERED"
    memorization_suspected: bool | None  # None on UNDERPOWERED (never a false all-clear)
    cutoff: str
    n_pre: int
    n_post: int
    pre: SubsampleMetrics
    post: SubsampleMetrics
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "probe": "post_cutoff_subsample",
            "verdict": self.verdict,
            "memorization_suspected": self.memorization_suspected,
            "cutoff": self.cutoff,
            "n_pre": self.n_pre,
            "n_post": self.n_post,
            "pre_cutoff_metrics": self.pre.to_dict(),
            "post_cutoff_metrics": self.post.to_dict(),
            "reason": self.reason,
            "decision_thresholds": {
                "min_pre_events": MEMO_MIN_PRE_EVENTS,
                "min_post_events": MEMO_MIN_POST_EVENTS,
                "pre_strong_sharpe": MEMO_PRE_STRONG_SHARPE,
                "decay_retained_fraction": MEMO_DECAY_RETAINED_FRACTION,
            },
        }


def post_cutoff_subsample_probe(
    net_pnls: Sequence[float],
    event_times: Sequence[Any],
    *,
    cutoff: dt.date,
    n_study: int,
) -> PostCutoffProbeResult:
    """Split pooled events at ``cutoff`` and test PRE-strong / POST-decays.

    An event dated ON the cutoff day is PRE (the model could have seen up to and
    including its cutoff), matching the ``a1_pre_paper`` disclosure boundary
    (``event.date() > cutoff`` => POST).
    """
    pre_p: list[float] = []
    pre_t: list[dt.date] = []
    post_p: list[float] = []
    post_t: list[dt.date] = []
    for pnl, when in zip(net_pnls, event_times, strict=True):
        d = _to_date(when)
        if d is None:
            continue
        if d > cutoff:
            post_p.append(float(pnl))
            post_t.append(d)
        else:
            pre_p.append(float(pnl))
            pre_t.append(d)

    pre = subsample_metrics(pre_p, pre_t, n_study=n_study)
    post = subsample_metrics(post_p, post_t, n_study=n_study)

    if pre.n_events < MEMO_MIN_PRE_EVENTS or post.n_events < MEMO_MIN_POST_EVENTS:
        short = []
        if pre.n_events < MEMO_MIN_PRE_EVENTS:
            short.append(f"pre n={pre.n_events} < {MEMO_MIN_PRE_EVENTS}")
        if post.n_events < MEMO_MIN_POST_EVENTS:
            short.append(f"post n={post.n_events} < {MEMO_MIN_POST_EVENTS}")
        return PostCutoffProbeResult(
            verdict="UNDERPOWERED",
            memorization_suspected=None,
            cutoff=cutoff.isoformat(),
            n_pre=pre.n_events,
            n_post=post.n_events,
            pre=pre,
            post=post,
            reason=(
                "subsample too small to distinguish decay from noise ("
                + "; ".join(short)
                + "); reporting UNDERPOWERED, NOT an all-clear"
            ),
        )

    import math

    pre_strong = math.isfinite(pre.net_sharpe) and pre.net_sharpe >= MEMO_PRE_STRONG_SHARPE
    # Decay is only meaningful when pre is finite/positive; a negative pre Sharpe
    # is not "strong" so pre_strong already gates this branch.
    decay = math.isfinite(post.net_sharpe) and post.net_sharpe <= (
        pre.net_sharpe * MEMO_DECAY_RETAINED_FRACTION
    )
    suspected = bool(pre_strong and decay)
    if suspected:
        reason = (
            f"PRE-cutoff Sharpe {pre.net_sharpe:.4f} >= {MEMO_PRE_STRONG_SHARPE} (ship-worthy on "
            f"seen data) but POST-cutoff Sharpe {post.net_sharpe:.4f} retains <= "
            f"{MEMO_DECAY_RETAINED_FRACTION:g}x it => memorization signature"
        )
    elif not pre_strong:
        reason = (
            f"PRE-cutoff Sharpe {pre.net_sharpe:.4f} < {MEMO_PRE_STRONG_SHARPE}: nothing "
            "ship-worthy on seen data to have been memorized"
        )
    else:
        reason = (
            f"PRE-cutoff Sharpe {pre.net_sharpe:.4f} persists POST-cutoff "
            f"({post.net_sharpe:.4f} > {MEMO_DECAY_RETAINED_FRACTION:g}x): no material decay"
        )
    return PostCutoffProbeResult(
        verdict="MEMORIZATION_SUSPECTED" if suspected else "CLEAN",
        memorization_suspected=suspected,
        cutoff=cutoff.isoformat(),
        n_pre=pre.n_events,
        n_post=post.n_events,
        pre=pre,
        post=post,
        reason=reason,
    )


# --- probe 2: parametrization robustness -------------------------------------


@dataclass(frozen=True)
class CellPoint:
    label: str  # "thr=0.03" for a grid cell, or "dte=14" for a rerun point
    n_events: int
    mean_pnl: float
    net_sharpe: float
    retained_fraction: float | None  # mean_pnl / peak (None until peak is known)

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "n_events": self.n_events,
            "mean_pnl": _jsonf(self.mean_pnl),
            "net_sharpe": _jsonf(self.net_sharpe),
            "retained_fraction": _jsonf(self.retained_fraction)
            if self.retained_fraction is not None
            else None,
        }


@dataclass(frozen=True)
class ParametrizationProbeResult:
    verdict: str  # "BRITTLE" | "ROBUST" | "NO_POSITIVE_EDGE" | "UNDERPOWERED"
    brittle: bool | None  # None on UNDERPOWERED
    primary_metric: str
    peak_label: str | None
    n_cells: int
    n_supporting: int | None
    curve: list[CellPoint]
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "probe": "parametrization_robustness",
            "verdict": self.verdict,
            "brittle": self.brittle,
            "primary_metric": self.primary_metric,
            "peak_label": self.peak_label,
            "n_cells": self.n_cells,
            "n_supporting": self.n_supporting,
            "curve": [p.to_dict() for p in self.curve],
            "reason": self.reason,
            "decision_thresholds": {
                "min_cells": BRITTLE_MIN_CELLS,
                "support_retained_fraction": BRITTLE_SUPPORT_RETAINED_FRACTION,
            },
        }


def parametrization_robustness_probe(
    points: Sequence[Mapping[str, Any]],
    *,
    n_study: int,
) -> ParametrizationProbeResult:
    """Flag an edge that works at exactly one hand-picked parameter setting.

    ``points`` is one mapping per parameter setting (grid thresholds, and
    optionally injected live DTE/delta re-run points) with ``label``,
    ``net_pnls`` and ``event_times``. The primary metric is mean net-PnL per event
    (defined for n>=1, robust to the small samples these campaigns produce). A
    setting "supports" the peak when it retains >= BRITTLE_SUPPORT_RETAINED_FRACTION
    of the peak metric; BRITTLE iff NO other setting supports the peak.
    """
    curve: list[CellPoint] = []
    for pt in points:
        m = subsample_metrics(
            list(pt.get("net_pnls", [])),
            list(pt.get("event_times", [])),
            n_study=n_study,
        )
        curve.append(
            CellPoint(
                label=str(pt.get("label", "?")),
                n_events=m.n_events,
                mean_pnl=m.mean_pnl,
                net_sharpe=m.net_sharpe,
                retained_fraction=None,
            )
        )

    import math

    finite = [p for p in curve if p.n_events >= 1 and math.isfinite(p.mean_pnl)]
    if len(finite) < BRITTLE_MIN_CELLS:
        return ParametrizationProbeResult(
            verdict="UNDERPOWERED",
            brittle=None,
            primary_metric="mean_pnl",
            peak_label=None,
            n_cells=len(finite),
            n_supporting=None,
            curve=curve,
            reason=(
                f"only {len(finite)} parameter settings carry a finite metric "
                f"(< {BRITTLE_MIN_CELLS}); UNDERPOWERED, NOT an all-clear"
            ),
        )

    peak_point = max(finite, key=lambda p: p.mean_pnl)
    peak = peak_point.mean_pnl
    if peak <= 0.0:
        # No positive edge at any setting => nothing to have overfit TO.
        curve = [_with_retained(p, peak) for p in curve]
        return ParametrizationProbeResult(
            verdict="NO_POSITIVE_EDGE",
            brittle=False,
            primary_metric="mean_pnl",
            peak_label=peak_point.label,
            n_cells=len(finite),
            n_supporting=0,
            curve=curve,
            reason=(
                f"peak mean net-PnL {peak:.4f} <= 0 across all {len(finite)} settings: "
                "no positive edge to be brittle about"
            ),
        )

    curve = [_with_retained(p, peak) for p in curve]
    supporting = [
        p
        for p in curve
        if p.label != peak_point.label
        and p.n_events >= 1
        and p.retained_fraction is not None
        and p.retained_fraction >= BRITTLE_SUPPORT_RETAINED_FRACTION
    ]
    brittle = len(supporting) == 0
    reason = (
        f"peak mean net-PnL {peak:.4f} at {peak_point.label}; "
        f"{len(supporting)} of {len(finite) - 1} neighbouring settings retain >= "
        f"{BRITTLE_SUPPORT_RETAINED_FRACTION:g}x it "
        + (
            "=> works at exactly one hand-picked setting (BRITTLE)"
            if brittle
            else "=> degrades gracefully across the neighbourhood (ROBUST)"
        )
    )
    return ParametrizationProbeResult(
        verdict="BRITTLE" if brittle else "ROBUST",
        brittle=brittle,
        primary_metric="mean_pnl",
        peak_label=peak_point.label,
        n_cells=len(finite),
        n_supporting=len(supporting),
        curve=curve,
        reason=reason,
    )


def _with_retained(p: CellPoint, peak: float) -> CellPoint:
    import math

    frac = (p.mean_pnl / peak) if (peak != 0.0 and math.isfinite(p.mean_pnl)) else None
    return CellPoint(
        label=p.label,
        n_events=p.n_events,
        mean_pnl=p.mean_pnl,
        net_sharpe=p.net_sharpe,
        retained_fraction=frac,
    )


# --- artifact reading + combined harness -------------------------------------


def load_campaign_artifact(path: Path | str) -> dict[str, Any]:
    """Read a persisted campaign artifact JSON (READ-ONLY)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _leg_series(cell: Mapping[str, Any], leg: str) -> tuple[list[float], list[Any]]:
    pt = cell.get("per_trial")
    if not isinstance(pt, Mapping):
        raise ValueError(
            "campaign artifact cell has no per_trial block (P-1); regenerate with the "
            "current campaign_runner"
        )
    block = pt.get(leg) or {}
    return list(block.get("net_pnls", [])), list(block.get("event_times", []))


def _pool_cell(cell: Mapping[str, Any]) -> tuple[list[float], list[Any]]:
    """Pool a cell's discovery + OOS per-event series (the memorization frame)."""
    d_p, d_t = _leg_series(cell, "discovery")
    o_p, o_t = _leg_series(cell, "oos")
    return d_p + o_p, d_t + o_t


def select_cell(
    artifact: Mapping[str, Any], *, threshold: float | None = None
) -> Mapping[str, Any]:
    """Pick the grid cell to feed the post-cutoff probe (default: the GATE cell)."""
    grid = artifact.get("grid")
    if not isinstance(grid, Mapping):
        raise ValueError("campaign artifact has no grid block")
    cells = grid.get("cells") or []
    if not cells:
        raise ValueError("campaign artifact grid has no cells")
    want = threshold
    if want is None:
        want = grid.get("selected_threshold")
        if want is None:
            want = grid.get("gate_threshold")
    for cell in cells:
        if want is not None and cell.get("threshold") == want:
            return cell
    return cells[0]


@dataclass(frozen=True)
class LookaheadReport:
    correlation_id: str
    edge_id: str
    model_id: str
    cutoff: str
    cutoff_source: str
    cutoff_confirmed: bool
    cell_threshold: Any
    post_cutoff: PostCutoffProbeResult
    parametrization: ParametrizationProbeResult
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "control": "llm_parametric_lookahead",
            "scope_note": (
                "DETECTION / REPORTING control only — a clean result narrows but does NOT "
                "prove the absence of LLM parametric look-ahead. Never advances a survivor, "
                "never writes a gate verdict, touches no lib/afml gate constant."
            ),
            "correlation_id": self.correlation_id,
            "edge_id": self.edge_id,
            "generating_model": self.model_id,
            "knowledge_cutoff": self.cutoff,
            "cutoff_source": self.cutoff_source,
            "cutoff_confirmed": self.cutoff_confirmed,
            "cell_threshold": self.cell_threshold,
            "post_cutoff_probe": self.post_cutoff.to_dict(),
            "parametrization_probe": self.parametrization.to_dict(),
            "warnings": list(self.warnings),
        }

    def to_markdown(self) -> str:
        return _render_markdown(self)


def run_lookahead_harness(
    artifact: Mapping[str, Any],
    *,
    model_id: str,
    config_path: Path | str = DEFAULT_CUTOFF_CONFIG,
    cli_cutoff: str | dt.date | None = None,
    threshold: float | None = None,
    extra_points: Sequence[Mapping[str, Any]] | None = None,
) -> LookaheadReport:
    """Run both look-ahead probes against one campaign artifact (READ-ONLY).

    This is the reusable entry the promotion path calls on a survivor later:
    resolve the generating model's cutoff (fail-loud if unsourced), split the
    gate cell's pooled events at the cutoff, and read the grid's threshold sweep
    (optionally extended with injected live re-run ``extra_points``) for the
    brittleness curve.
    """
    resolved = resolve_knowledge_cutoff(model_id, config_path=config_path, cli_override=cli_cutoff)
    warnings: list[str] = []
    if not resolved.confirmed:
        warnings.append(
            f"knowledge cutoff for {model_id} is NOT operator-confirmed "
            f"(source={resolved.source}); 《confirm》 before relying on this verdict"
        )

    n_study = _n_study(artifact)
    cell = select_cell(artifact, threshold=threshold)
    pooled_pnls, pooled_times = _pool_cell(cell)
    post = post_cutoff_subsample_probe(
        pooled_pnls, pooled_times, cutoff=resolved.cutoff, n_study=n_study
    )

    grid = artifact.get("grid") or {}
    points: list[Mapping[str, Any]] = []
    for c in grid.get("cells", []):
        p, t = _pool_cell(c)
        points.append({"label": f"thr={c.get('threshold')}", "net_pnls": p, "event_times": t})
    if extra_points:
        points.extend(extra_points)
    param = parametrization_robustness_probe(points, n_study=n_study)

    return LookaheadReport(
        correlation_id=str(artifact.get("correlation_id", "?")),
        edge_id=str(artifact.get("edge_id", "?")),
        model_id=model_id,
        cutoff=resolved.cutoff.isoformat(),
        cutoff_source=resolved.source,
        cutoff_confirmed=resolved.confirmed,
        cell_threshold=cell.get("threshold"),
        post_cutoff=post,
        parametrization=param,
        warnings=warnings,
    )


def _n_study(artifact: Mapping[str, Any]) -> int:
    grid = artifact.get("grid")
    if isinstance(grid, Mapping):
        n = grid.get("n_study")
        if isinstance(n, int) and n >= 1:
            return n
        cells = grid.get("cells")
        if isinstance(cells, list) and cells:
            return len(cells)
    return 1


def _jsonf(x: float | None) -> float | None:
    """JSON-safe float: NaN/inf -> None (JSON has no NaN)."""
    import math

    if x is None:
        return None
    try:
        return float(x) if math.isfinite(float(x)) else None
    except (TypeError, ValueError):
        return None


def _fmt(x: float | None) -> str:
    if x is None:
        return "n/a"
    import math

    if not math.isfinite(x):
        return "n/a"
    return f"{x:.4f}"


def _render_markdown(rep: LookaheadReport) -> str:
    post = rep.post_cutoff
    param = rep.parametrization
    lines: list[str] = []
    lines.append("# LLM parametric-look-ahead control")
    lines.append("")
    lines.append(
        "> DETECTION / REPORTING control only — a clean result **narrows but does NOT "
        "prove** the absence of LLM parametric look-ahead. It never advances a survivor, "
        "never writes a gate verdict, and touches no `lib/afml` gate constant (LOCK-027)."
    )
    lines.append("")
    lines.append(f"- Campaign: `{rep.correlation_id}` (edge `{rep.edge_id}`)")
    lines.append(f"- Generating model: `{rep.model_id}`")
    lines.append(
        f"- Knowledge cutoff: `{rep.cutoff}` (source: {rep.cutoff_source}; "
        f"confirmed: {rep.cutoff_confirmed})"
    )
    lines.append(f"- Cell threshold fed to post-cutoff probe: `{rep.cell_threshold}`")
    for w in rep.warnings:
        lines.append(f"- ⚠️ {w}")
    lines.append("")
    lines.append("## Probe 1 — post-cutoff subsample (memorization-specific)")
    lines.append("")
    lines.append(
        f"- **Verdict: `{post.verdict}`** (memorization_suspected: "
        f"`{post.memorization_suspected}`)"
    )
    lines.append(f"- Boundary: events dated > `{post.cutoff}` are POST-cutoff")
    lines.append(f"- {post.reason}")
    lines.append("")
    lines.append("| metric | PRE-cutoff | POST-cutoff |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| n_events | {post.n_pre} | {post.n_post} |")
    lines.append(f"| mean net-PnL | {_fmt(post.pre.mean_pnl)} | {_fmt(post.post.mean_pnl)} |")
    lines.append(f"| net Sharpe | {_fmt(post.pre.net_sharpe)} | {_fmt(post.post.net_sharpe)} |")
    lines.append(f"| DSR | {_fmt(post.pre.dsr)} | {_fmt(post.post.dsr)} |")
    lines.append(f"| hit-rate | {_fmt(post.pre.hit_rate)} | {_fmt(post.post.hit_rate)} |")
    lines.append(f"| underpowered | {post.pre.underpowered} | {post.post.underpowered} |")
    lines.append("")
    lines.append(f"_{SIGMA_SR_BASIS_NOTE}_")
    lines.append("")
    lines.append("## Probe 2 — parametrization robustness")
    lines.append("")
    lines.append(f"- **Verdict: `{param.verdict}`** (brittle: `{param.brittle}`)")
    lines.append(f"- Primary metric: `{param.primary_metric}` (peak at `{param.peak_label}`)")
    lines.append(f"- {param.reason}")
    lines.append("")
    lines.append("| setting | n_events | mean net-PnL | net Sharpe | retained |")
    lines.append("| --- | --- | --- | --- | --- |")
    for p in param.curve:
        ret = "n/a" if p.retained_fraction is None else f"{p.retained_fraction:.3f}"
        lines.append(
            f"| {p.label} | {p.n_events} | {_fmt(p.mean_pnl)} | {_fmt(p.net_sharpe)} | {ret} |"
        )
    lines.append("")
    return "\n".join(lines)
