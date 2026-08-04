"""Chronological walk-forward fold-replay satellite (audit G1) — REPORT-ONLY.

BACKTEST_WFV_AUDIT_2026-08-04 G1: a gate survivor passes on ONE pooled window;
nothing requires it to hold across sub-windows. The only machinery that ever
did a time-ordered fold replay — the harness that caught the Outcome-D
sign-flip ("Every Sharpe number flipped sign") a pooled read would have
soft-passed — lives in archaeology. This module reinstates that capability as
a SATELLITE of the locked gate, on the ``spread_stress.py`` pattern: reuse the
SAME pricing engine and the gate's own metric DEFINITIONS, never its verdict.

What it does, per invocation (and ONLY when invoked — nothing in ``loop.py``
imports or calls this module; the loop's flow is untouched):

1. Take a FROZEN surviving config (its :class:`~optionsr.agents.research.types.Hypothesis`,
   exactly as pre-registered) plus its committed campaign artifact
   (``CAMPAIGN-<cid>.json``).
2. Derive contiguous chronological sub-windows from EXISTING FACTS ONLY — the
   artifact's committed ``discovery_window`` / ``oos_window`` (or the coverage
   registry's binding-dataset intersection via
   :func:`fold_source_window_from_coverage`). The FOLD COUNT is never invented
   here: ``n_folds`` is a REQUIRED caller argument with NO default — an
   OPERATOR INPUT (LOCK-040 §D6.1; the audit's G1 boundary: "the fold rule
   itself [is] the operator's").
3. Replay the frozen spec per sub-window through the SAME pricing engine the
   pooled verdict used — :meth:`EdgeCampaignRunner.price_discovery_panel`
   composes the runner's own trigger build -> slice -> ``_price`` path, so the
   per-fold ``net_pnl`` events are the pooled events, partitioned by time.
4. Publish per-fold economics + sign-consistency/dispersion BESIDE the pooled
   verdict: ``WFV-<cid>.json`` and ``WFV-<cid>.md`` written next to the
   campaign artifact. Fold metrics are read from :func:`stage_b_gate` purely
   for the gate's metric definitions (events/yr Sharpe, deflated Sharpe) —
   the gate's verdict is never consulted, no ``SHIP_*`` threshold is compared,
   and no advancement decision is emitted.

Gate boundary (BINDING): this module changes NO verdict, threshold, or binding
series. Whether any fold statistic ever binds — and the fold rule itself — are
the operator's D4.5 determinations; this satellite only INFORMS them.
"""

from __future__ import annotations

import datetime as dt
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from optionsr.agents.research.types import Hypothesis
from optionsr.agents.research.windows import (
    DEFAULT_BINDING_DATASETS,
    _intersect_coverage,
    load_dataset_coverage,
)

__all__ = [
    "FoldWindow",
    "WfvFoldRow",
    "WfvSummary",
    "derive_fold_windows",
    "fold_source_window_from_coverage",
    "render_wfv_markdown",
    "replay_survivor_folds",
    "run_wfv_satellite",
]


# --- fold windows -------------------------------------------------------------


@dataclass(frozen=True)
class FoldWindow:
    """One contiguous chronological sub-window (closed interval, inclusive)."""

    index: int
    start: dt.date
    end: dt.date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def as_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "days": self.days,
        }


def derive_fold_windows(window: tuple[dt.date, dt.date], *, n_folds: int) -> tuple[FoldWindow, ...]:
    """Partition a closed date window into ``n_folds`` contiguous chronological
    folds (no gaps, no overlaps, exact cover; earlier folds absorb remainder
    days so sizes differ by at most one day).

    ``n_folds`` is a REQUIRED keyword-only argument with NO default — the fold
    count is OPERATOR INPUT, never a code-invented number (LOCK-040 §D6.1).
    The window itself must come from existing facts (a campaign artifact's
    committed windows, or :func:`fold_source_window_from_coverage`).

    Raises:
        ValueError: inverted window, non-positive ``n_folds``, or more folds
            than the window has days (an empty fold cannot be replayed).
    """
    start, end = window
    if start > end:
        raise ValueError(f"window is inverted: {start} > {end}")
    n_folds = int(n_folds)
    if n_folds <= 0:
        raise ValueError(f"n_folds must be a positive integer (got {n_folds})")
    total_days = (end - start).days + 1
    if n_folds > total_days:
        raise ValueError(f"cannot cut {total_days} calendar days into {n_folds} non-empty folds")
    base, remainder = divmod(total_days, n_folds)
    folds: list[FoldWindow] = []
    cursor = start
    for i in range(n_folds):
        size = base + (1 if i < remainder else 0)
        fold_end = cursor + dt.timedelta(days=size - 1)
        folds.append(FoldWindow(index=i, start=cursor, end=fold_end))
        cursor = fold_end + dt.timedelta(days=1)
    assert folds[-1].end == end  # exact cover by construction
    return tuple(folds)


def fold_source_window_from_coverage(
    registry_path: Path | str,
    *,
    binding_datasets: tuple[str, ...] = DEFAULT_BINDING_DATASETS,
) -> tuple[dt.date, dt.date]:
    """The binding-dataset coverage INTERSECTION window from the registry.

    Reuses the P2.5 window-derivation loaders verbatim (``windows.py`` — same
    fail-LOUD posture: missing registry / missing binding stamp raises
    :class:`~optionsr.agents.research.windows.WindowDerivationError`). This is
    the "coverage registry" fold source the audit's G1 mechanism names; the
    usual satellite source is the campaign artifact's own committed windows.
    """
    coverage = load_dataset_coverage(registry_path, binding_datasets=binding_datasets)
    return _intersect_coverage(coverage, binding_datasets)


# --- per-fold replay ----------------------------------------------------------


@dataclass(frozen=True)
class WfvFoldRow:
    """One replayed fold's economics. All fields are report-only."""

    fold_index: int
    start: dt.date
    end: dt.date
    n_events: int
    n_skips: int
    total_net_pnl: float
    mean_net_pnl: float
    hit_rate: float
    net_sharpe: float
    dsr: float

    def as_dict(self) -> dict[str, object]:
        return {
            "fold_index": self.fold_index,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "n_events": self.n_events,
            "n_skips": self.n_skips,
            "total_net_pnl": self.total_net_pnl,
            "mean_net_pnl": self.mean_net_pnl,
            "hit_rate": self.hit_rate,
            "net_sharpe": self.net_sharpe,
            "dsr": self.dsr,
        }


@dataclass(frozen=True)
class WfvSummary:
    """The full fold table + sign-consistency read, beside the pooled verdict.

    ``sign_consistency`` = share of non-empty folds whose mean-net-PnL sign
    matches the POOLED leg's sign; ``fold_mean_dispersion`` = sample std of the
    non-empty folds' mean net PnL. Report-only descriptive statistics — no
    threshold is applied to either (whether any fold statistic binds is the
    operator's D4.5 call).
    """

    edge_id: str
    correlation_id: str
    structure: str
    window_leg: str  # "discovery" | "oos"
    window: tuple[dt.date, dt.date]
    n_folds: int
    n_study: int
    pooled_n_events: int
    pooled_mean_net_pnl: float
    pooled_sign: int  # -1 / 0 / +1
    n_positive_folds: int
    n_negative_folds: int
    n_empty_folds: int
    sign_consistency: float  # nan when no non-empty folds
    fold_mean_dispersion: float  # nan below 2 non-empty folds
    rows: tuple[WfvFoldRow, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "edge_id": self.edge_id,
            "correlation_id": self.correlation_id,
            "structure": self.structure,
            "window_leg": self.window_leg,
            "window": [self.window[0].isoformat(), self.window[1].isoformat()],
            "n_folds": self.n_folds,
            "n_study": self.n_study,
            "pooled_n_events": self.pooled_n_events,
            "pooled_mean_net_pnl": self.pooled_mean_net_pnl,
            "pooled_sign": self.pooled_sign,
            "n_positive_folds": self.n_positive_folds,
            "n_negative_folds": self.n_negative_folds,
            "n_empty_folds": self.n_empty_folds,
            "sign_consistency": self.sign_consistency,
            "fold_mean_dispersion": self.fold_mean_dispersion,
            "report_only": True,
            "rows": [r.as_dict() for r in self.rows],
        }


def replay_survivor_folds(
    runner: Any,
    hypothesis: Hypothesis,
    folds: Sequence[FoldWindow],
    *,
    n_study: int,
) -> tuple[WfvFoldRow, ...]:
    """Replay the frozen spec per fold through the SAME pricing engine.

    ``runner`` is the :class:`EdgeCampaignRunner` configured EXACTLY as the
    pooled campaign ran (same loaders, same windows, same cost model); each
    fold prices via ``runner.price_discovery_panel(hypothesis, window=fold)``,
    the runner's own report-only priced-panel seam over its trigger-build ->
    slice -> ``_price`` path. ``n_study`` must be carried VERBATIM from the
    pooled :class:`CampaignResult` (it parameterises the DSR definition
    exactly as the pooled read did — this module never invents it).

    Fold metrics are read from :func:`stage_b_gate` for the gate's own metric
    DEFINITIONS only (the ``spread_stress`` pattern): the verdict is never
    consulted and no ``SHIP_*`` constant is compared.
    """
    import numpy as np

    from optionsr.lib.afml.gates import stage_b_gate

    rows: list[WfvFoldRow] = []
    for fold in folds:
        panel, skips = runner.price_discovery_panel(hypothesis, window=(fold.start, fold.end))
        net = (
            np.asarray(panel["net_pnl"], dtype=float)
            if panel is not None and len(panel)
            else np.array([], dtype=float)
        )
        times = None
        if panel is not None and len(panel) and "trade_date" in panel.columns:
            import pandas as pd

            times = [pd.Timestamp(t).to_pydatetime() for t in panel["trade_date"]]
        res = stage_b_gate(
            net_pnls=net,
            edges=np.zeros(net.size, dtype=float),
            event_times=times,
            n_study=n_study,
        )
        hit = float(np.mean(net > 0)) if net.size else float("nan")
        rows.append(
            WfvFoldRow(
                fold_index=fold.index,
                start=fold.start,
                end=fold.end,
                n_events=int(net.size),
                n_skips=int(len(skips)) if skips is not None else 0,
                total_net_pnl=float(net.sum()) if net.size else 0.0,
                mean_net_pnl=float(net.mean()) if net.size else float("nan"),
                hit_rate=hit,
                net_sharpe=res.net_sharpe,
                dsr=res.dsr,
            )
        )
    return tuple(rows)


# --- summary / publication ----------------------------------------------------


def _sign(x: float) -> int:
    if x != x:  # nan
        return 0
    return (x > 0) - (x < 0)


def summarize_folds(
    rows: Sequence[WfvFoldRow],
    *,
    edge_id: str,
    correlation_id: str,
    structure: str,
    window_leg: str,
    window: tuple[dt.date, dt.date],
    n_study: int,
    pooled_net_pnls: Sequence[float],
) -> WfvSummary:
    """Fold table -> sign-consistency/dispersion summary vs the POOLED leg.

    ``pooled_net_pnls`` is the artifact's committed per-trial series for the
    same leg — existing facts, so the pooled row beside the folds is exactly
    what the gate consumed, not a re-computation.
    """
    import numpy as np

    pooled = np.asarray(list(pooled_net_pnls), dtype=float)
    pooled_mean = float(pooled.mean()) if pooled.size else float("nan")
    pooled_sign = _sign(pooled_mean)

    non_empty = [r for r in rows if r.n_events > 0]
    fold_means = np.asarray([r.mean_net_pnl for r in non_empty], dtype=float)
    n_pos = int(sum(1 for r in non_empty if _sign(r.mean_net_pnl) > 0))
    n_neg = int(sum(1 for r in non_empty if _sign(r.mean_net_pnl) < 0))
    if non_empty and pooled_sign != 0:
        matches = sum(1 for r in non_empty if _sign(r.mean_net_pnl) == pooled_sign)
        consistency = float(matches / len(non_empty))
    else:
        consistency = float("nan")
    dispersion = float(np.std(fold_means, ddof=1)) if len(non_empty) >= 2 else float("nan")

    return WfvSummary(
        edge_id=edge_id,
        correlation_id=correlation_id,
        structure=structure,
        window_leg=window_leg,
        window=window,
        n_folds=len(rows),
        n_study=n_study,
        pooled_n_events=int(pooled.size),
        pooled_mean_net_pnl=pooled_mean,
        pooled_sign=pooled_sign,
        n_positive_folds=n_pos,
        n_negative_folds=n_neg,
        n_empty_folds=len(rows) - len(non_empty),
        sign_consistency=consistency,
        fold_mean_dispersion=dispersion,
        rows=tuple(rows),
    )


def _fmt(x: float, places: int = 4) -> str:
    if x is None or (isinstance(x, float) and x != x):
        return "n/a"
    return f"{x:.{places}f}"


def render_wfv_markdown(summary: WfvSummary) -> list[str]:
    """Compact report-only markdown: the fold table beside the pooled row."""
    if not summary.rows:
        return []
    lines = [
        f"### Walk-forward fold replay (report-only) — {summary.edge_id}",
        "",
        f"Campaign `{summary.correlation_id}` ({summary.structure}), "
        f"{summary.window_leg} window {summary.window[0].isoformat()} → "
        f"{summary.window[1].isoformat()}, {summary.n_folds} chronological folds "
        "(fold count is operator input; boundaries derived from the committed window).",
        "",
        "| fold | window | n_events | total_net_pnl | mean_net_pnl | hit_rate | net_sharpe | dsr |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in summary.rows:
        lines.append(
            f"| {r.fold_index} | {r.start.isoformat()} → {r.end.isoformat()} | "
            f"{r.n_events} | {_fmt(r.total_net_pnl, 2)} | {_fmt(r.mean_net_pnl)} | "
            f"{_fmt(r.hit_rate, 3)} | {_fmt(r.net_sharpe, 3)} | {_fmt(r.dsr, 4)} |"
        )
    lines += [
        f"| pooled | {summary.window[0].isoformat()} → {summary.window[1].isoformat()} | "
        f"{summary.pooled_n_events} |  | {_fmt(summary.pooled_mean_net_pnl)} |  |  |  |",
        "",
        f"**Sign consistency vs pooled:** {_fmt(summary.sign_consistency, 3)} "
        f"({summary.n_positive_folds} positive / {summary.n_negative_folds} negative / "
        f"{summary.n_empty_folds} empty folds; pooled sign "
        f"{'+' if summary.pooled_sign > 0 else '-' if summary.pooled_sign < 0 else '0'})  ·  "
        f"**fold-mean dispersion (sample sd):** {_fmt(summary.fold_mean_dispersion)}",
        "",
        "_Report-only satellite of the locked gate (BACKTEST_WFV_AUDIT G1, the "
        "spread_stress pattern): the SAME pricing engine replayed the frozen "
        "surviving spec per chronological sub-window; fold metrics reuse the "
        "gate's metric definitions but no verdict is consulted, no SHIP_* "
        "threshold is applied, and the pooled verdict is unchanged. Whether any "
        "fold statistic binds — and the fold rule itself — are the operator's "
        "(LOCK-052 D4.5)._",
        "",
    ]
    return lines


def _load_campaign_artifact(path: Path) -> dict[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"campaign artifact {path} is not a JSON object")
    return raw


def _artifact_window(artifact: dict[str, Any], window_leg: str) -> tuple[dt.date, dt.date]:
    key = {"discovery": "discovery_window", "oos": "oos_window"}.get(window_leg)
    if key is None:
        raise ValueError(f"window_leg must be 'discovery' or 'oos' (got {window_leg!r})")
    try:
        start_s, end_s = artifact[key]
        return dt.date.fromisoformat(str(start_s)[:10]), dt.date.fromisoformat(str(end_s)[:10])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"campaign artifact lacks a parseable {key}: {exc}") from exc


def _pooled_leg_series(artifact: dict[str, Any], window_leg: str) -> list[float]:
    per_trial = artifact.get("per_trial")
    if not isinstance(per_trial, dict) or window_leg not in per_trial:
        raise ValueError(
            f"campaign artifact carries no per_trial.{window_leg} series (P-1 plumbing); "
            "cannot place the pooled row beside the folds"
        )
    net = per_trial[window_leg].get("net_pnls")
    if not isinstance(net, list):
        raise ValueError(f"campaign artifact per_trial.{window_leg}.net_pnls is not a list")
    return [float(x) for x in net]


def run_wfv_satellite(
    runner: Any,
    hypothesis: Hypothesis,
    *,
    campaign_artifact_path: Path | str,
    window_leg: str,
    n_folds: int,
    n_study: int,
) -> tuple[WfvSummary, Path, Path]:
    """STANDALONE entrypoint: replay a frozen survivor per fold and publish.

    Inert unless invoked — nothing in the loop calls this. Every
    fold-shaping choice is either an existing fact or an explicit operator
    input, all REQUIRED with NO defaults (LOCK-040 §D6.1):

    - ``campaign_artifact_path``: the survivor's committed ``CAMPAIGN-<cid>.json``
      (windows, correlation id, pooled per-trial series are read from it);
    - ``window_leg``: which committed leg to fold (``"discovery"`` | ``"oos"``);
    - ``n_folds``: the fold count (operator input);
    - ``n_study``: the pooled campaign's trial count, carried VERBATIM from its
      :class:`CampaignResult` so the per-fold DSR definition matches the pooled
      read.

    ``runner``/``hypothesis`` must be the SAME configured engine + frozen spec
    the pooled campaign used. Publishes ``WFV-<cid>.json`` and ``WFV-<cid>.md``
    BESIDE the campaign artifact (same directory) and returns
    ``(summary, json_path, md_path)``.
    """
    artifact_path = Path(campaign_artifact_path)
    artifact = _load_campaign_artifact(artifact_path)
    window = _artifact_window(artifact, window_leg)
    pooled = _pooled_leg_series(artifact, window_leg)
    correlation_id = str(artifact.get("correlation_id", artifact_path.stem))
    edge_id = str(artifact.get("edge_id", hypothesis.edge_id))
    structure = str(artifact.get("structure", ""))

    folds = derive_fold_windows(window, n_folds=n_folds)
    rows = replay_survivor_folds(runner, hypothesis, folds, n_study=n_study)
    summary = summarize_folds(
        rows,
        edge_id=edge_id,
        correlation_id=correlation_id,
        structure=structure,
        window_leg=window_leg,
        window=window,
        n_study=n_study,
        pooled_net_pnls=pooled,
    )

    json_path = artifact_path.parent / f"WFV-{correlation_id}.json"
    json_path.write_text(json.dumps(summary.as_dict(), indent=2, sort_keys=True), encoding="utf-8")
    md_path = artifact_path.parent / f"WFV-{correlation_id}.md"
    md_path.write_text("\n".join(render_wfv_markdown(summary)), encoding="utf-8")
    return summary, json_path, md_path
