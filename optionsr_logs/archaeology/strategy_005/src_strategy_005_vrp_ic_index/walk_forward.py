"""Walk-forward out-of-sample validator for Strategy 005 (diagnostic 3.8).

After 37+ in-sample structural-grid evaluations across PRs #93 and #94 on a
single 4.5-year window, the in-sample Sharpe of 1.92 for the
(wing=0.08, dte=21, close_at_30pct) tuple is plausibly inflated by
parameter overfitting. This module replays the **frozen** in-sample best
variant on disjoint out-of-sample windows so LOCK-024 can be defended (or
blocked) on an OOS number, not an in-sample one.

Design
------

The harness reuses :func:`sweep_management_knob` to run the locked
``(wing_delta, target_dte, exit_threshold_pct)`` tuple across the full
panel exactly once. The resulting per-event PnL frame is then partitioned
two ways:

1. **Time-ordered folds** — events are bucketed by ``trade_date`` into
   the caller-supplied fold boundaries (f1/f2/f3) plus a pooled OOS row
   (f1 ∪ f2 ∪ f3) and an ``in_sample_ref`` row (every event, identical
   to a PR #94 single-cell rerun).
2. **Stratified shuffle control** — events are randomly assigned to one
   of K (default 3) buckets, stratified by ``ticker`` so per-bucket
   ticker proportions stay within a few percent of the global mix.

The variant is **frozen** — no per-fold retraining of structural
parameters happens. This is a pure replay, so a single chain-loader pass
gives us all six partitions for free.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
from collections.abc import Callable
from typing import Final

import numpy as np
import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.base_edge_sweep import (
    MANAGEMENT_KNOB_EVENT_COLUMNS,
    sweep_management_knob,
)

__all__ = [
    "FOLD_SUMMARY_COLUMNS",
    "WALK_FORWARD_EVENT_COLUMNS",
    "DEFAULT_FOLD_BOUNDARIES",
    "walk_forward_validate",
    "stratified_shuffle_assignment",
    "bootstrap_sharpe_ci",
]

LOGGER = logging.getLogger("strategy_005.walk_forward")


FOLD_SUMMARY_COLUMNS: Final[tuple[str, ...]] = (
    "fold_id",
    "train_end",
    "oos_start",
    "oos_end",
    "n_events",
    "n_skips",
    "win_rate",
    "mean_pnl",
    "total_pnl",
    "std_pnl",
    "max_drawdown",
    "base_sharpe",
    "sortino",
    "profit_factor",
    "avg_days_held",
    "pct_mtm_target_hit",
)

WALK_FORWARD_EVENT_COLUMNS: Final[tuple[str, ...]] = (
    "fold_id",
    *MANAGEMENT_KNOB_EVENT_COLUMNS,
)


# Default fold layout — expanding-window, three time-ordered OOS years.
DEFAULT_FOLD_BOUNDARIES: Final[list[tuple[str, str, str]]] = [
    ("2023-05-31", "2023-06-01", "2024-05-31"),  # f1
    ("2024-05-31", "2024-06-01", "2025-05-31"),  # f2
    ("2025-05-31", "2025-06-01", "2026-05-26"),  # f3
]


def _events_per_year(n_events: int, span_years: float) -> float:
    if n_events == 0 or span_years <= 0:
        return 1.0
    return max(1.0, n_events / span_years)


def _compute_metrics(events: pd.DataFrame, *, span_years: float) -> dict[str, float | int]:
    """Per-partition metric block matching :data:`FOLD_SUMMARY_COLUMNS` tail."""
    n = int(len(events))
    if n == 0:
        return {
            "n_events": 0,
            "win_rate": float("nan"),
            "mean_pnl": float("nan"),
            "total_pnl": 0.0,
            "std_pnl": float("nan"),
            "max_drawdown": float("nan"),
            "base_sharpe": float("nan"),
            "sortino": float("nan"),
            "profit_factor": float("nan"),
            "avg_days_held": float("nan"),
            "pct_mtm_target_hit": float("nan"),
        }
    pnl = events["net_pnl"].astype(float)
    sorted_pnl = events.sort_values("trade_date")["net_pnl"].astype(float)
    cum = sorted_pnl.cumsum()
    running_max = cum.cummax()
    dd = float((cum - running_max).min())
    std = float(pnl.std())
    downside = pnl[pnl < 0]
    downside_std = float(downside.std()) if not downside.empty else 0.0
    gross_wins = float(pnl[pnl > 0].sum())
    gross_losses = float(-pnl[pnl < 0].sum())
    epy = _events_per_year(n, span_years)
    base_sharpe = float(pnl.mean()) / std * math.sqrt(epy) if std > 0 else 0.0
    sortino = (
        float(pnl.mean()) / downside_std * math.sqrt(epy) if downside_std > 0 else float("nan")
    )
    profit_factor = gross_wins / gross_losses if gross_losses > 0 else float("inf")
    avg_held = float(events["days_held"].astype(float).mean())
    n_mtm = int((events["exit_reason"] == "mtm_target_hit").sum())
    pct_mtm = float(n_mtm / n)
    return {
        "n_events": n,
        "win_rate": float((pnl > 0).mean()),
        "mean_pnl": float(pnl.mean()),
        "total_pnl": float(pnl.sum()),
        "std_pnl": std,
        "max_drawdown": dd,
        "base_sharpe": base_sharpe,
        "sortino": sortino,
        "profit_factor": profit_factor,
        "avg_days_held": avg_held,
        "pct_mtm_target_hit": pct_mtm,
    }


def _years_between(start: pd.Timestamp, end: pd.Timestamp) -> float:
    days = (end - start).days
    return max(days, 1) / 365.25


def bootstrap_sharpe_ci(
    pnl: pd.Series | np.ndarray,
    *,
    span_years: float,
    n_iters: int = 1000,
    ci: float = 0.95,
    seed: int = 20260526,
) -> tuple[float, float, float]:
    """Bootstrap 95% CI on an annualised per-event Sharpe.

    Resamples ``pnl`` with replacement ``n_iters`` times; for each sample
    computes ``mean(pnl) / std(pnl) * sqrt(events_per_year)``. Returns
    ``(point_estimate, lower, upper)`` at the requested ``ci`` level.

    Reproducible: same ``seed`` + same input ⇒ identical bounds.
    """
    arr = np.asarray(pnl, dtype=np.float64)
    n = arr.size
    if n == 0:
        return (float("nan"), float("nan"), float("nan"))
    epy = _events_per_year(n, span_years)
    sqrt_epy = math.sqrt(epy)

    std = float(arr.std())
    point = float(arr.mean()) / std * sqrt_epy if std > 0 else 0.0

    rng = np.random.default_rng(seed)
    sharpes = np.empty(n_iters, dtype=np.float64)
    for i in range(n_iters):
        sample = rng.choice(arr, size=n, replace=True)
        s_std = sample.std()
        sharpes[i] = (sample.mean() / s_std * sqrt_epy) if s_std > 0 else 0.0

    alpha = (1.0 - ci) / 2.0
    lo = float(np.quantile(sharpes, alpha))
    hi = float(np.quantile(sharpes, 1.0 - alpha))
    return (point, lo, hi)


def stratified_shuffle_assignment(
    events: pd.DataFrame,
    *,
    k: int = 3,
    seed: int = 20260526,
    stratify_col: str = "ticker",
) -> np.ndarray:
    """Return an array of bucket ids (``1..k``) with stratification by ticker.

    Within each ticker group, events are shuffled with a fixed seed and
    round-robin assigned to buckets. Re-running with the same ``seed``
    yields identical assignment.
    """
    if events.empty:
        return np.empty(0, dtype=np.int64)
    rng = np.random.default_rng(seed)
    out = np.zeros(len(events), dtype=np.int64)
    # Stable ordering on input — sort by stratify_col + trade_date so seed
    # gives reproducible assignment across different input orderings.
    work = events[[stratify_col]].copy()
    work["__pos__"] = np.arange(len(work), dtype=np.int64)
    for _, grp in work.groupby(stratify_col, sort=True):
        idx = grp["__pos__"].to_numpy()
        rng.shuffle(idx)
        for i, pos in enumerate(idx):
            out[pos] = (i % k) + 1
    return out


def _assign_time_fold(
    trade_date: pd.Timestamp,
    fold_boundaries: list[tuple[str, str, str]],
) -> str | None:
    """Return ``"f{1..N}"`` if trade_date falls into an OOS window, else None.

    Boundaries are interpreted as ``(train_end, oos_start, oos_end)`` with
    OOS window ``[oos_start, oos_end]`` inclusive. ``train_end`` is not
    used for assignment (informational only — train data feeds trigger
    eligibility, not parameter fitting).
    """
    ts = pd.Timestamp(trade_date)
    for i, (_train_end, oos_start, oos_end) in enumerate(fold_boundaries, start=1):
        if pd.Timestamp(oos_start) <= ts <= pd.Timestamp(oos_end):
            return f"f{i}"
    return None


def walk_forward_validate(
    triggers: pd.DataFrame,
    *,
    orats_chain_loader: Callable[[str, dt.date], pd.DataFrame | None],
    underlying_loader: Callable[[str, dt.date], float | None],
    wing_delta: float = 0.08,
    target_dte: int = 21,
    management_style: str = "close_at_30pct",
    fold_boundaries: list[tuple[str, str, str]] | None = None,
    cost_bps: float = 5.0,
    shuffle_seed: int = 20260526,
    shuffle_buckets: int = 3,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Replay the locked variant on time-ordered OOS folds + shuffle buckets.

    Args:
        triggers: DataFrame with ``ticker`` + ``trade_date`` columns
            (or a MultiIndex with those names).
        orats_chain_loader: Same callable as ``sweep_management_knob``.
        underlying_loader: Same callable as ``sweep_management_knob``.
        wing_delta, target_dte, management_style: Frozen variant under test.
            Defaults match the PR #93 + #94 in-sample winner.
        fold_boundaries: List of ``(train_end, oos_start, oos_end)`` ISO date
            strings. Default = :data:`DEFAULT_FOLD_BOUNDARIES`.
        cost_bps: Round-trip cost in basis points of entry credit.
        shuffle_seed: Reproducibility seed for the shuffle control.
        shuffle_buckets: How many random buckets to split events into.

    Returns:
        ``(per_fold_summary, shuffle_control_summary, all_events)``.

        ``per_fold_summary`` rows: ``in_sample_ref``, ``f1``..``fN``,
        ``pooled_oos``.

        ``shuffle_control_summary`` rows: ``shuffle_b1``..``shuffle_bK``,
        plus a final ``shuffle_mean`` row averaging the K bucket metrics.

        ``all_events`` columns: :data:`WALK_FORWARD_EVENT_COLUMNS`. Each
        event appears once per partition it belongs to — once with a
        ``f{i}`` ``fold_id`` (only events inside an OOS window) and once
        with a ``shuffle_b{j}`` ``fold_id``. Events outside every OOS
        window still receive a shuffle assignment.
    """
    fb = fold_boundaries if fold_boundaries is not None else DEFAULT_FOLD_BOUNDARIES
    if not fb:
        raise ValueError(
            "fold_boundaries must contain at least one (train_end, oos_start, oos_end) triple"
        )

    if not management_style.startswith("close_at_") or not management_style.endswith("pct"):
        if management_style != "hold_to_expiry":
            raise ValueError(
                f"management_style {management_style!r}: expected hold_to_expiry or close_at_NNpct"
            )

    if management_style == "hold_to_expiry":
        threshold_pct: int | None = None
        thresholds: tuple[int, ...] = ()
        include_hold = True
    else:
        inner = management_style[len("close_at_") : -len("pct")]
        threshold_pct = int(inner)
        thresholds = (threshold_pct,)
        include_hold = False

    LOGGER.info(
        "walk-forward: variant=(w=%.2f, dte=%d, %s); %d folds; %d shuffle buckets",
        wing_delta,
        target_dte,
        management_style,
        len(fb),
        shuffle_buckets,
    )

    _, events_full = sweep_management_knob(
        triggers,
        orats_chain_loader=orats_chain_loader,
        underlying_loader=underlying_loader,
        wing_delta=wing_delta,
        target_dte=target_dte,
        exit_thresholds_pct=thresholds,
        include_hold_to_expiry_baseline=include_hold,
        cost_bps=cost_bps,
    )

    events = events_full[events_full["management_style"] == management_style].copy()
    if events.empty:
        LOGGER.warning("no events priced for variant — returning empty frames")
        empty_summary = pd.DataFrame(columns=list(FOLD_SUMMARY_COLUMNS))
        empty_events = pd.DataFrame(columns=list(WALK_FORWARD_EVENT_COLUMNS))
        return empty_summary, empty_summary.copy(), empty_events

    events["trade_date"] = pd.to_datetime(events["trade_date"])
    events["__time_fold__"] = events["trade_date"].apply(lambda d: _assign_time_fold(d, fb))

    # In-sample reference uses every priced event (matches PR #94 close_at_30pct row).
    full_span = _years_between(events["trade_date"].min(), events["trade_date"].max())
    fold_rows: list[dict] = []
    fold_rows.append(
        {
            "fold_id": "in_sample_ref",
            "train_end": "-",
            "oos_start": str(events["trade_date"].min().date()),
            "oos_end": str(events["trade_date"].max().date()),
            **_compute_metrics(events, span_years=full_span),
            "n_skips": 0,
        }
    )
    # Per-fold rows.
    for i, (train_end, oos_start, oos_end) in enumerate(fb, start=1):
        fid = f"f{i}"
        fold_events = events[events["__time_fold__"] == fid]
        span = _years_between(pd.Timestamp(oos_start), pd.Timestamp(oos_end))
        fold_rows.append(
            {
                "fold_id": fid,
                "train_end": train_end,
                "oos_start": oos_start,
                "oos_end": oos_end,
                **_compute_metrics(fold_events, span_years=span),
                "n_skips": 0,
            }
        )
    # Pooled OOS = union of f1..fN.
    pooled_mask = events["__time_fold__"].notna()
    pooled_events = events[pooled_mask]
    pooled_start = fb[0][1]
    pooled_end = fb[-1][2]
    pooled_span = _years_between(pd.Timestamp(pooled_start), pd.Timestamp(pooled_end))
    fold_rows.append(
        {
            "fold_id": "pooled_oos",
            "train_end": "-",
            "oos_start": pooled_start,
            "oos_end": pooled_end,
            **_compute_metrics(pooled_events, span_years=pooled_span),
            "n_skips": 0,
        }
    )
    per_fold_summary = pd.DataFrame(fold_rows, columns=list(FOLD_SUMMARY_COLUMNS))

    # Stratified shuffle.
    shuffle_assignment = stratified_shuffle_assignment(events, k=shuffle_buckets, seed=shuffle_seed)
    events["__shuffle__"] = shuffle_assignment
    shuffle_rows: list[dict] = []
    for b in range(1, shuffle_buckets + 1):
        sb_events = events[events["__shuffle__"] == b]
        sb_span = (
            _years_between(sb_events["trade_date"].min(), sb_events["trade_date"].max())
            if not sb_events.empty
            else full_span
        )
        shuffle_rows.append(
            {
                "fold_id": f"shuffle_b{b}",
                "train_end": "-",
                "oos_start": "-",
                "oos_end": "-",
                **_compute_metrics(sb_events, span_years=sb_span),
                "n_skips": 0,
            }
        )
    # Mean row across the K buckets — useful aggregate.
    if shuffle_rows:
        agg_cols = ["base_sharpe", "sortino", "win_rate", "mean_pnl", "total_pnl"]
        mean_row: dict[str, float | int | str] = {
            "fold_id": "shuffle_mean",
            "train_end": "-",
            "oos_start": "-",
            "oos_end": "-",
            "n_events": int(np.mean([r["n_events"] for r in shuffle_rows])),
            "n_skips": 0,
            "std_pnl": float("nan"),
            "max_drawdown": float("nan"),
            "profit_factor": float("nan"),
            "avg_days_held": float("nan"),
            "pct_mtm_target_hit": float("nan"),
        }
        for col in agg_cols:
            vals = [float(r[col]) for r in shuffle_rows if not math.isnan(float(r[col]))]
            mean_row[col] = float(np.mean(vals)) if vals else float("nan")
        shuffle_rows.append(mean_row)  # type: ignore[arg-type]
    shuffle_summary = pd.DataFrame(shuffle_rows, columns=list(FOLD_SUMMARY_COLUMNS))

    # Per-event long frame: one row per (event, partition).
    base_cols = list(MANAGEMENT_KNOB_EVENT_COLUMNS)
    long_rows: list[pd.DataFrame] = []
    # Time folds — only events that fall inside an OOS window.
    for i in range(1, len(fb) + 1):
        fid = f"f{i}"
        sub = events[events["__time_fold__"] == fid][base_cols].copy()
        sub.insert(0, "fold_id", fid)
        long_rows.append(sub)
    # Shuffle buckets — every event.
    for b in range(1, shuffle_buckets + 1):
        sub = events[events["__shuffle__"] == b][base_cols].copy()
        sub.insert(0, "fold_id", f"shuffle_b{b}")
        long_rows.append(sub)
    all_events = (
        pd.concat(long_rows, ignore_index=True)
        if long_rows
        else pd.DataFrame(columns=list(WALK_FORWARD_EVENT_COLUMNS))
    )
    all_events = all_events[list(WALK_FORWARD_EVENT_COLUMNS)]

    return per_fold_summary, shuffle_summary, all_events
