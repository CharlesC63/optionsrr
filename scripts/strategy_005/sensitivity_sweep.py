"""Threshold sensitivity diagnostic for Strategy 005 vrp_adj entry rule.

PR #83's ``--live`` verdict was ``INSUFFICIENT_TRIGGERS``: 0 of 746 panel
rows met the ``vrp_adj >= 1.10`` entry condition on SPY/QQQ/IWM in
Dec 2024 → Nov 2025. This script resolves three competing hypotheses
with data, not opinion:

  * H1_regime       — 1.10 is correct; 2025 was just dry.
  * H2_calibration  — 1.10 is too tight on liquid indices.
  * H3_universe     — Index ETFs are too liquid; need sector ETFs.

Workflow
========

1. Pulls the live ORATS panel for the training universe (SPY/QQQ/IWM)
   over a user-specified window (default Dec 2021 → today) via
   :func:`build_live_feature_panel` (reusing the parquet cache from
   PR #83).
2. Counts panel rows where ``vrp_adj >= T`` for
   ``T ∈ {1.05, 1.07, 1.10, 1.12, 1.15}``, sliced by
   ``(ticker, year)``.
3. Computes per-year regime context (mean / 75th-percentile vrp_adj).
4. Applies a verdict heuristic (see :func:`summarize_verdict`) and
   writes:
   - ``optionsr_logs/diagnostics/strategy_005_vrp_sensitivity_<DATE>.json``
   - ``optionsr_logs/decisions/STRATEGY_005_VRP_SENSITIVITY_<DATE>.md``

The script ALWAYS exits 0; the verdict (whatever it says) IS the
deliverable. No card edits, no charter edits, no threshold changes
are made in this PR — this is a read-only diagnostic.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.live_panel import (
    build_live_feature_panel,
)
from optionsr.strategies.strategy_005_vrp_ic_index.universe import (
    TRAINING_UNIVERSE_3,
)

LOGGER = logging.getLogger("strategy_005.sensitivity_sweep")

THRESHOLDS: tuple[float, ...] = (1.05, 1.07, 1.10, 1.12, 1.15)
DEFAULT_START = dt.date(2021, 12, 1)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_DECISIONS_DIR = _REPO_ROOT / "optionsr_logs" / "decisions"
_DIAGNOSTICS_DIR = _REPO_ROOT / "optionsr_logs" / "diagnostics"


# --- Types -------------------------------------------------------------------

Hypothesis = Literal["H1_regime", "H2_calibration", "H3_universe"]


@dataclass(frozen=True, slots=True)
class VerdictSummary:
    """Result of the verdict heuristic."""

    hypothesis: Hypothesis
    reasoning: str
    total_triggers_by_threshold: dict[float, int]
    strongest_year: tuple[int, int]
    strongest_ticker: tuple[str, int]


# --- Matrix computation ------------------------------------------------------


def compute_sensitivity_matrix(
    panel: pd.DataFrame,
    thresholds: Sequence[float] = THRESHOLDS,
) -> pd.DataFrame:
    """Count rows where ``vrp_adj >= threshold`` per (ticker, year, threshold).

    Returns:
        DataFrame with a MultiIndex ``(ticker, year)`` and one column per
        threshold (named ``"thr_1.05"`` etc) plus three context columns:

        - ``days_in_window``: panel rows with a finite ``vrp_adj`` value.
        - ``mean_vrp_adj``: mean over those rows.
        - ``p75_vrp_adj``: 75th percentile.

        Includes a ``("__TOTAL__", "all")`` row at the bottom summing
        every threshold column across the panel.
    """
    if "vrp_adj" not in panel.columns:
        raise KeyError("panel must contain a 'vrp_adj' column")
    if not panel.index.names == ["trade_date", "ticker"]:
        raise ValueError(
            f"panel index must be MultiIndex (trade_date, ticker), got names "
            f"{panel.index.names!r}"
        )

    df = panel[["vrp_adj"]].copy()
    df["year"] = df.index.get_level_values("trade_date").year
    df = df.dropna(subset=["vrp_adj"])

    groups = df.groupby(
        [df.index.get_level_values("ticker"), df["year"]],
        sort=True,
    )
    out_rows: list[dict] = []
    for (ticker, year), grp in groups:
        row: dict = {"ticker": ticker, "year": int(year)}
        for thr in thresholds:
            row[f"thr_{thr:.2f}"] = int((grp["vrp_adj"] >= thr).sum())
        row["days_in_window"] = int(len(grp))
        row["mean_vrp_adj"] = float(grp["vrp_adj"].mean())
        row["p75_vrp_adj"] = float(grp["vrp_adj"].quantile(0.75))
        out_rows.append(row)

    if not out_rows:
        # Empty panel — return an empty matrix with the right columns.
        cols = (
            ["ticker", "year"]
            + [f"thr_{t:.2f}" for t in thresholds]
            + [
                "days_in_window",
                "mean_vrp_adj",
                "p75_vrp_adj",
            ]
        )
        empty = pd.DataFrame(columns=cols).set_index(["ticker", "year"])
        return empty

    matrix = pd.DataFrame(out_rows).set_index(["ticker", "year"]).sort_index()

    # Append the TOTAL row.
    totals: dict = {}
    for thr in thresholds:
        col = f"thr_{thr:.2f}"
        totals[col] = int(matrix[col].sum())
    totals["days_in_window"] = int(matrix["days_in_window"].sum())
    totals["mean_vrp_adj"] = float(df["vrp_adj"].mean())
    totals["p75_vrp_adj"] = float(df["vrp_adj"].quantile(0.75))
    total_row = pd.DataFrame(
        [totals],
        index=pd.MultiIndex.from_tuples([("__TOTAL__", 0)], names=["ticker", "year"]),
    )
    return pd.concat([matrix, total_row])


# --- Verdict heuristic -------------------------------------------------------


def _max_year_count(matrix: pd.DataFrame, col: str) -> int:
    """Max trigger count over (ticker, year) cells (excluding TOTAL row)."""
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    if body.empty or col not in body.columns:
        return 0
    return int(body[col].max())


def _argmax_year(matrix: pd.DataFrame, col: str) -> tuple[int, int]:
    """(year, count) of the strongest (ticker, year) cell at the given threshold."""
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    if body.empty or col not in body.columns:
        return (0, 0)
    idx = body[col].idxmax()
    return (int(idx[1]), int(body.loc[idx, col]))


def _argmax_ticker(matrix: pd.DataFrame, col: str) -> tuple[str, int]:
    """(ticker, count) of the strongest ticker (summed across years)."""
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    if body.empty or col not in body.columns:
        return ("", 0)
    per_ticker = body.groupby(level="ticker")[col].sum()
    if per_ticker.empty:
        return ("", 0)
    ticker = str(per_ticker.idxmax())
    return (ticker, int(per_ticker.loc[ticker]))


def summarize_verdict(matrix: pd.DataFrame) -> VerdictSummary:
    """Classify the panel into one of H1 / H2 / H3 by trigger-count heuristics.

    H1_regime: at threshold 1.10 max year-trigger count >= 10 (proves
        the threshold CAN fire in some regime) AND most-recent-year
        trigger count is 0 (proves the recent year was dry).

    H2_calibration: at 1.10 max < 5 across ALL years/tickers, but at
        1.05 max >= 20. Threshold needs loosening.

    H3_universe: neither (1.10 max < 5 AND 1.05 max < 10). Index ETFs
        are too liquid; broader universe needed.

    Edge case: if more than one heuristic matches (or none does), H1 is
    the default when 1.10 ever fires; otherwise H2 / H3 by 1.05 count.
    """
    totals = {
        thr: int(matrix.loc[("__TOTAL__", 0), f"thr_{thr:.2f}"])
        if ("__TOTAL__", 0) in matrix.index
        else 0
        for thr in THRESHOLDS
    }

    max_at_110 = _max_year_count(matrix, "thr_1.10")
    max_at_105 = _max_year_count(matrix, "thr_1.05")

    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    years = sorted({int(y) for _, y in body.index}) if not body.empty else []
    latest_year = years[-1] if years else 0
    latest_year_count_110 = 0
    if latest_year and not body.empty:
        latest_slice = body.xs(latest_year, level="year", drop_level=False)
        if "thr_1.10" in latest_slice.columns:
            latest_year_count_110 = int(latest_slice["thr_1.10"].sum())

    # Classification.
    if max_at_110 >= 10 and latest_year_count_110 == 0:
        hypothesis: Hypothesis = "H1_regime"
        reasoning = (
            f"At the 1.10 threshold, the strategy fired up to {max_at_110} "
            f"times in a single (ticker, year) cell — proving the threshold "
            f"CAN fire when the regime is right. The latest year ({latest_year}) "
            f"produced 0 firings, consistent with the PR #83 INSUFFICIENT_TRIGGERS "
            f"verdict being a regime-driven dormancy rather than a calibration "
            f"failure. Card stays as-is; expect intermittent activity."
        )
    elif max_at_110 < 5 and max_at_105 >= 20:
        hypothesis = "H2_calibration"
        reasoning = (
            f"At the 1.10 threshold, the strongest (ticker, year) cell saw only "
            f"{max_at_110} firings across the entire panel; at the 1.05 threshold "
            f"the max jumps to {max_at_105}. The 1.10 threshold is empirically too "
            f"tight for liquid index ETFs in any of the observed regimes. "
            f"A follow-up LOCK-023 amendment should propose a calibrated threshold "
            f"(candidate: 1.05, justified by the matrix below)."
        )
    elif max_at_110 < 5 and max_at_105 < 10:
        hypothesis = "H3_universe"
        reasoning = (
            f"Across all five thresholds the strongest (ticker, year) cell never "
            f"exceeded {max(max_at_105, max_at_110)} firings. Index ETFs are too "
            f"liquid for this strategy — VRP rarely separates from realised vol "
            f"by enough to clear even the loosest tested threshold. A follow-up "
            f"charter amendment should expand the training universe (candidates: "
            f"SPY/QQQ/IWM + XLE/XLF/XLK sector ETFs)."
        )
    else:
        # Default: if 1.10 fires at all anywhere, call it H1; else H2.
        if max_at_110 >= 5:
            hypothesis = "H1_regime"
            reasoning = (
                f"At 1.10 the strongest cell fired {max_at_110} times; latest "
                f"year fired {latest_year_count_110}. The pattern does not cleanly "
                f"fit the H1/H2/H3 thresholds in this heuristic — default H1 "
                f"applied (1.10 demonstrably fires somewhere). Operator review "
                f"of the matrix recommended."
            )
        else:
            hypothesis = "H2_calibration" if max_at_105 >= 10 else "H3_universe"
            reasoning = (
                f"At 1.10 the strongest cell fired only {max_at_110} times. "
                f"At 1.05 it fired {max_at_105} times. Pattern is between "
                f"calibration and universe explanations — default "
                f"{hypothesis} applied; operator review recommended."
            )

    return VerdictSummary(
        hypothesis=hypothesis,
        reasoning=reasoning,
        total_triggers_by_threshold=totals,
        strongest_year=_argmax_year(matrix, "thr_1.10"),
        strongest_ticker=_argmax_ticker(matrix, "thr_1.10"),
    )


# --- IO ----------------------------------------------------------------------


def _safe_relative(path: Path) -> str:
    """Return ``path`` relative to the repo root if possible, else as-is."""
    try:
        return str(Path(path).resolve().relative_to(_REPO_ROOT))
    except ValueError:
        return str(path)


def _matrix_to_jsonable(matrix: pd.DataFrame) -> list[dict]:
    out: list[dict] = []
    for (ticker, year), row in matrix.iterrows():
        rec = {"ticker": str(ticker), "year": int(year)}
        for col in matrix.columns:
            v = row[col]
            if isinstance(v, (np.integer, int)):
                rec[col] = int(v)
            elif isinstance(v, (np.floating, float)):
                rec[col] = float(v) if np.isfinite(v) else None
            else:
                rec[col] = v
        out.append(rec)
    return out


def write_json_dump(
    matrix: pd.DataFrame,
    summary: VerdictSummary,
    *,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    out_dir: Path = _DIAGNOSTICS_DIR,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    path = out_dir / f"strategy_005_vrp_sensitivity_{today}.json"
    payload = {
        "schema_version": 1,
        "generated_utc": dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds"),
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "tickers": list(tickers),
        "thresholds": list(THRESHOLDS),
        "verdict": {
            "hypothesis": summary.hypothesis,
            "reasoning": summary.reasoning,
            "total_triggers_by_threshold": {
                str(k): v for k, v in summary.total_triggers_by_threshold.items()
            },
            "strongest_year": list(summary.strongest_year),
            "strongest_ticker": list(summary.strongest_ticker),
        },
        "matrix": _matrix_to_jsonable(matrix),
    }
    path.write_text(json.dumps(payload, indent=2))
    return path


def render_decision_record(
    matrix: pd.DataFrame,
    summary: VerdictSummary,
    *,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    json_path: Path,
) -> str:
    """Render the markdown decision record."""
    today = dt.date.today().isoformat()
    body: list[str] = [
        f"# STRATEGY 005 — vrp_adj Threshold Sensitivity ({today})",
        "",
        "**Status:** Diagnostic complete · Decision pending",
        "**Panel window:** " f"{start.isoformat()} → {end.isoformat()}",
        f"**Training universe:** {', '.join(tickers)}",
        "**Triggers counted on:** live ORATS panel via " "`build_live_feature_panel()`",
        "",
        "## Sensitivity matrix (trigger counts)",
        "",
        "|              "
        + "".join(f"| {t:.2f} " for t in THRESHOLDS)
        + "| days | mean vrp | p75 vrp |",
        "|--------------"
        + "".join("|------" for _ in THRESHOLDS)
        + "|------|----------|---------|",
    ]
    body_matrix = matrix.drop(("__TOTAL__", 0), errors="ignore")
    for (ticker, year), row in body_matrix.iterrows():
        cells = (
            "| "
            + f"**{ticker} {year}**".ljust(12)
            + " "
            + "".join(f"| {int(row[f'thr_{t:.2f}']):>4d} " for t in THRESHOLDS)
            + f"| {int(row['days_in_window']):>4d} "
            + f"| {row['mean_vrp_adj']:.4f} "
            + f"| {row['p75_vrp_adj']:.4f} |"
        )
        body.append(cells)
    if ("__TOTAL__", 0) in matrix.index:
        trow = matrix.loc[("__TOTAL__", 0)]
        body.append(
            "| **TOTAL**    "
            + "".join(f"| {int(trow[f'thr_{t:.2f}']):>4d} " for t in THRESHOLDS)
            + f"| {int(trow['days_in_window']):>4d} "
            + f"| {trow['mean_vrp_adj']:.4f} "
            + f"| {trow['p75_vrp_adj']:.4f} |"
        )

    body.extend(
        [
            "",
            "## Verdict",
            "",
            f"**Hypothesis:** `{summary.hypothesis}`",
            "",
            summary.reasoning,
            "",
            f"- Strongest single (ticker, year) cell at threshold 1.10: "
            f"year {summary.strongest_year[0]} with "
            f"{summary.strongest_year[1]} firings.",
            f"- Strongest ticker (sum across all years) at threshold 1.10: "
            f"{summary.strongest_ticker[0]} with "
            f"{summary.strongest_ticker[1]} firings.",
            "",
            "## Implications (no action taken in this PR)",
            "",
            "- If `H1_regime`: card threshold stays at 1.10; expect dormant "
            "periods in low-VRP regimes; consider documenting expected duty "
            "cycle (% of days strategy is 'armed').",
            "- If `H2_calibration`: candidate looser threshold = 1.05 "
            "(justified by the matrix above); follow-up PR amends the card "
            "via LOCK-023 amendment.",
            "- If `H3_universe`: candidate expanded training universe = "
            "SPY/QQQ/IWM + sector ETFs (XLE, XLF, XLK); follow-up PR amends "
            "the charter universe field.",
            "",
            "**This PR makes no code or charter changes.** It produces "
            "evidence; the operator decides the next move.",
            "",
            "## Appendix: raw JSON",
            "",
            f"See `{_safe_relative(json_path)}` for the full matrix + " "per-row trigger detail.",
        ]
    )
    return "\n".join(body) + "\n"


def write_decision_record(
    matrix: pd.DataFrame,
    summary: VerdictSummary,
    *,
    start: dt.date,
    end: dt.date,
    tickers: Sequence[str],
    json_path: Path,
    out_dir: Path = _DECISIONS_DIR,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().isoformat()
    path = out_dir / f"STRATEGY_005_VRP_SENSITIVITY_{today}.md"
    path.write_text(
        render_decision_record(
            matrix, summary, start=start, end=end, tickers=tickers, json_path=json_path
        )
    )
    return path


def print_summary_table(matrix: pd.DataFrame, summary: VerdictSummary) -> None:
    body = matrix.drop(("__TOTAL__", 0), errors="ignore")
    print()
    print("=" * 64)
    print(f"vrp_adj sensitivity — verdict: {summary.hypothesis}")
    print("=" * 64)
    print(body.to_string())
    if ("__TOTAL__", 0) in matrix.index:
        print("-" * 64)
        print("TOTAL")
        print(matrix.loc[[("__TOTAL__", 0)]].to_string())
    print()
    print(f"Reasoning: {summary.reasoning}")


# --- CLI ---------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    ap = argparse.ArgumentParser(
        description="Strategy 005 vrp_adj threshold sensitivity sweep.",
    )
    ap.add_argument(
        "--start",
        type=lambda s: dt.date.fromisoformat(s),
        default=DEFAULT_START,
    )
    ap.add_argument(
        "--end",
        type=lambda s: dt.date.fromisoformat(s),
        default=dt.date.today(),
    )
    ap.add_argument("--tickers", nargs="+", default=list(TRAINING_UNIVERSE_3))
    ap.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/cache/orats"),
        help="ORATS parquet cache root (default data/cache/orats).",
    )
    ap.add_argument(
        "--decisions-dir",
        type=Path,
        default=_DECISIONS_DIR,
        help="Output directory for the decision-record markdown.",
    )
    ap.add_argument(
        "--diagnostics-dir",
        type=Path,
        default=_DIAGNOSTICS_DIR,
        help="Output directory for the raw JSON dump.",
    )
    args = ap.parse_args(argv)

    LOGGER.info(
        "sensitivity sweep: tickers=%s window=%s → %s",
        args.tickers,
        args.start,
        args.end,
    )
    panel = build_live_feature_panel(
        tickers=tuple(args.tickers),
        start=args.start,
        end=args.end,
        cache_dir=args.cache_dir,
    )
    LOGGER.info("panel rows: %d", len(panel))

    matrix = compute_sensitivity_matrix(panel, THRESHOLDS)
    summary = summarize_verdict(matrix)

    json_path = write_json_dump(
        matrix,
        summary,
        start=args.start,
        end=args.end,
        tickers=args.tickers,
        out_dir=args.diagnostics_dir,
    )
    record_path = write_decision_record(
        matrix,
        summary,
        start=args.start,
        end=args.end,
        tickers=args.tickers,
        json_path=json_path,
        out_dir=args.decisions_dir,
    )

    print_summary_table(matrix, summary)
    print(
        json.dumps(
            {
                "verdict": summary.hypothesis,
                "record": str(record_path),
                "json": str(json_path),
                "total_triggers_by_threshold": {
                    str(k): v for k, v in summary.total_triggers_by_threshold.items()
                },
            }
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
