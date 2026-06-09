"""Matplotlib chart writer for the quant memo (PR-REPORT-UPGRADE-036).

Renders the five memo charts as PNGs next to the markdown. Headless only:
``matplotlib.use("Agg")`` is bound at module top, before pyplot (CI has no
display). matplotlib is already a load-time import of ``optionsr.agents`` (the
regime model pulls it transitively), so this adds no new dependency. Every chart
degrades to an annotated empty axes rather than raising on thin/degenerate data,
so a campaign with a handful of events still produces a valid (>1 KB) figure.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no GUI backend; must precede the pyplot import

import matplotlib.pyplot as plt
import numpy as np

from optionsr.agents.research.memo.empirics import EmpiricalSummary
from optionsr.agents.research.types import CampaignResult

__all__ = ["CHART_NAMES", "write_charts"]

_FIGSIZE = (7, 4)
_DPI = 110

CHART_NAMES: tuple[str, ...] = (
    "equity_curve",
    "return_histogram",
    "drawdown",
    "per_ticker_bar",
    "cost_sensitivity",
)


def write_charts(
    out_dir: Path,
    campaign: CampaignResult,
    empirics: EmpiricalSummary,
    *,
    correlation_id: str,
) -> dict[str, Path]:
    """Write the five memo PNGs into ``out_dir``; return ``{chart_name: path}``.

    Paths are the absolute files written (the composer derives the relative
    markdown links from the correlation id). All charts use the Agg backend,
    ``figsize=(7, 4)``, ``dpi=110`` and ``bbox_inches="tight"``.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pnls = np.asarray(campaign.net_pnls, dtype=float)
    oos = np.asarray(campaign.oos_net_stopfill, dtype=float)

    return {
        "equity_curve": _equity_curve(out_dir, pnls, oos, correlation_id),
        "return_histogram": _return_histogram(out_dir, pnls),
        "drawdown": _drawdown(out_dir, pnls),
        "per_ticker_bar": _per_ticker_bar(out_dir, empirics),
        "cost_sensitivity": _cost_sensitivity(out_dir, empirics),
    }


def _new_ax() -> tuple[plt.Figure, plt.Axes]:
    return plt.subplots(figsize=_FIGSIZE, dpi=_DPI)


def _save(fig: plt.Figure, out_dir: Path, name: str) -> Path:
    path = out_dir / f"{name}.png"
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
    return path


def _empty(out_dir: Path, name: str, title: str) -> Path:
    fig, ax = _new_ax()
    ax.set_title(title)
    ax.text(0.5, 0.5, "no data", ha="center", va="center", transform=ax.transAxes)
    ax.set_xticks([])
    ax.set_yticks([])
    return _save(fig, out_dir, name)


def _equity_curve(out_dir: Path, pnls: np.ndarray, oos: np.ndarray, cid: str) -> Path:
    if pnls.size == 0 and oos.size == 0:
        return _empty(out_dir, "equity_curve", f"Cumulative PnL — {cid}")
    fig, ax = _new_ax()
    if pnls.size:
        is_curve = np.cumsum(pnls)
        ax.plot(np.arange(1, pnls.size + 1), is_curve, label="in-sample", color="#1f77b4")
        offset = pnls.size
        base = float(is_curve[-1])
    else:
        offset, base = 0, 0.0
    if oos.size:
        oos_curve = base + np.cumsum(oos)
        ax.plot(
            np.arange(offset + 1, offset + oos.size + 1),
            oos_curve,
            label="out-of-sample",
            color="#d62728",
        )
    ax.axhline(0.0, color="0.7", linewidth=0.8)
    ax.set_title(f"Cumulative PnL (IS + OOS) — {cid}")
    ax.set_xlabel("event #")
    ax.set_ylabel("cumulative net PnL")
    ax.legend(loc="best")
    return _save(fig, out_dir, "equity_curve")


def _return_histogram(out_dir: Path, pnls: np.ndarray) -> Path:
    if pnls.size == 0:
        return _empty(out_dir, "return_histogram", "Per-event PnL distribution")
    fig, ax = _new_ax()
    bins = max(5, min(30, pnls.size // 2)) if pnls.size > 4 else 5
    ax.hist(pnls, bins=bins, density=True, color="#1f77b4", alpha=0.65, label="net PnL")
    if pnls.size >= 2 and float(np.std(pnls)) > 0:
        try:
            from scipy import stats

            kde = stats.gaussian_kde(pnls)
            grid = np.linspace(float(pnls.min()), float(pnls.max()), 200)
            ax.plot(grid, kde(grid), color="#d62728", label="KDE")
        except Exception:
            pass  # KDE is best-effort; the histogram is the substance
    ax.axvline(0.0, color="0.7", linewidth=0.8)
    ax.set_title("Per-event PnL distribution")
    ax.set_xlabel("net PnL")
    ax.set_ylabel("density")
    ax.legend(loc="best")
    return _save(fig, out_dir, "return_histogram")


def _drawdown(out_dir: Path, pnls: np.ndarray) -> Path:
    if pnls.size == 0:
        return _empty(out_dir, "drawdown", "Underwater (drawdown) curve")
    equity = np.cumsum(pnls)
    underwater = equity - np.maximum.accumulate(equity)
    fig, ax = _new_ax()
    x = np.arange(1, pnls.size + 1)
    ax.fill_between(x, underwater, 0.0, color="#d62728", alpha=0.4)
    ax.plot(x, underwater, color="#d62728", linewidth=1.0)
    ax.set_title("Underwater (drawdown) curve")
    ax.set_xlabel("event #")
    ax.set_ylabel("equity below prior peak")
    return _save(fig, out_dir, "drawdown")


def _per_ticker_bar(out_dir: Path, empirics: EmpiricalSummary) -> Path:
    per = empirics.per_ticker
    if not per:
        return _empty(out_dir, "per_ticker_bar", "Mean PnL by ticker")
    # No per-ticker std is carried, so the error bar uses the pooled std / sqrt(n)
    # (an approximation, flagged in the memo) rather than a fabricated per-name std.
    pooled_std = float(empirics.pnl_distribution.get("std", 0.0))
    tickers = list(per)
    means = [per[t]["mean_pnl"] for t in tickers]
    errs = [pooled_std / (per[t]["n"] ** 0.5) if per[t]["n"] > 0 else 0.0 for t in tickers]
    fig, ax = _new_ax()
    ax.bar(tickers, means, yerr=errs, capsize=4, color="#1f77b4", alpha=0.75)
    ax.axhline(0.0, color="0.7", linewidth=0.8)
    ax.set_title("Mean PnL by ticker (err = pooled std / sqrt n)")
    ax.set_xlabel("ticker")
    ax.set_ylabel("mean net PnL")
    return _save(fig, out_dir, "per_ticker_bar")


def _cost_sensitivity(out_dir: Path, empirics: EmpiricalSummary) -> Path:
    cs = empirics.cost_sensitivity
    if not cs:
        return _empty(out_dir, "cost_sensitivity", "Mean PnL vs cost multiplier")
    mults = sorted(cs)
    vals = [cs[m] for m in mults]
    fig, ax = _new_ax()
    ax.plot(mults, vals, marker="o", color="#1f77b4")
    ax.axhline(0.0, color="0.7", linewidth=0.8)
    ax.set_title("Mean PnL vs cost multiplier")
    ax.set_xlabel("cost multiplier (1.0 = baseline)")
    ax.set_ylabel("mean net PnL after costs")
    return _save(fig, out_dir, "cost_sensitivity")
