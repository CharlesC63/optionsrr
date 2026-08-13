"""Pure-numpy/pandas empirical analytics for the quant memo (PR-REPORT-UPGRADE-036).

Computes the per-campaign empirical depth layer the thin report lacked: per-ticker
breakdown, PnL distribution, equity-curve drawdown, a seeded Sharpe bootstrap CI,
IS-vs-OOS coherence, a cost-sensitivity sweep, a capacity sketch, and the nearest
cemetery analog.

Honesty boundary (the charter rule: never fabricate). ``CampaignResult`` carries
FLAT per-event series (``net_pnls`` / ``oos_net_stopfill`` / ``event_times``) and,
since B3, per-event ``event_tickers`` labels — but still **no gross/notional** --
the runner already nets the per-leg CostModel costs (config/costs.yaml, LOCK-005)
before it returns. So two layers remain honest approximations, labelled as such
here and in the memo, never silently invented:

- ``per_ticker``: REAL for B3+ results (``campaign.event_tickers`` is
  auto-consumed by :func:`compute_empirics`; an explicit ``event_tickers``
  argument overrides). Only a pre-B3 result carrying neither reports the
  single portfolio bucket keyed by the sleeve id -- never a fabricated split.
- ``cost_sensitivity``: ``net_pnls`` is already at the 1.0x baseline; with no gross
  series we model an incremental per-event cost proxy and re-deduct it. Monotone by
  construction, clearly a sketch.
- ``capacity_sketch``: no contract/notional data exists, so this is an illustrative
  sketch off the event cadence, not a measured capacity.

This module computes NO advancement verdict (that is the deterministic gate in
``lib/afml``); it only summarises the raw series the gate already consumed.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from optionsr.agents.research.types import CampaignResult
from optionsr.lib.afml.lo_sharpe import (
    DEFAULT_Q,
    LoSharpeResult,
    lo_serial_correlation_sharpe,
)

__all__ = ["EmpiricalSummary", "compute_empirics"]

# Bootstrap configuration (memo §6). Fixed so the summary is deterministic.
_N_BOOTSTRAP = 1000
_BOOTSTRAP_SEED = 0

# Cost-sensitivity proxy: with no gross series, model an incremental per-event
# cost as a fraction of the mean absolute net PnL (a transparent, monotone sketch).
_COST_PROXY_FRACTION = 0.20

# Capacity sketch: an illustrative per-contract notional (NOT a measured value).
_ILLUSTRATIVE_NOTIONAL_USD = 10_000.0

# Token-overlap floor for accepting a cemetery row as a "nearest analog". Two
# MEANINGFUL tokens must overlap: the literal "edge" prefix and bare numeric
# tokens ("01", "2026") are stopwords, else every EDGE-* id matches every other.
_CEMETERY_SIM_FLOOR = 2
_CEMETERY_STOPWORDS = frozenset({"edge"})


@dataclass(frozen=True)
class EmpiricalSummary:
    """Per-campaign empirical summary. All fields are derived, never fabricated.

    ``per_ticker`` is a real per-name split for B3+ results
    (``campaign.event_tickers`` auto-consumed; explicit ``event_tickers``
    overrides) and a single sleeve-keyed portfolio bucket only for pre-B3
    results carrying no labels. ``cost_sensitivity`` and ``capacity_sketch``
    are documented sketches (see the module docstring).
    """

    per_ticker: dict[str, dict[str, float]]  # ticker -> {n, mean_pnl, hit_rate, sharpe}
    pnl_distribution: dict[str, float]  # mean, median, std, skew, kurt, min, max, p5, p95
    drawdown: dict[str, float]  # max_dd, max_dd_duration_days, recovery_days
    sharpe_bootstrap_ci: tuple[float, float, float]  # (lo, point, hi) at 95%
    is_oos_coherence: dict[str, float]  # is_sharpe, oos_sharpe, ratio, sign_agreement
    cost_sensitivity: dict[float, float]  # cost_multiplier -> mean_pnl_after_costs
    capacity_sketch: dict[str, float]  # avg_contracts, peak_concurrent, est_capacity_usd
    nearest_cemetery: dict[str, str] | None  # signal_id, reason, sharpe, similarity_note
    # Lo (2002) serial-correlation-adjusted Sharpe (REPORT-ONLY; never a gate).
    # None when the series is too short for the eta(q) horizon (n < q+1).
    lo_sharpe: LoSharpeResult | None = None


def compute_empirics(
    campaign: CampaignResult,
    cemetery_path: Path | None,
    *,
    cost_grid: tuple[float, ...] = (0.5, 1.0, 1.5, 2.0),
    event_tickers: Sequence[str] | None = None,
    seed: int = _BOOTSTRAP_SEED,
) -> EmpiricalSummary:
    """Summarise a campaign's raw per-event series into an :class:`EmpiricalSummary`.

    ``cemetery_path`` None (or a missing file) skips the nearest-analog lookup.
    ``event_tickers`` (len == len(net_pnls)) enables a real per-ticker split;
    absent it, the campaign's own ``event_tickers`` (B3 — the runner now
    labels every event) is consumed automatically, so BOTH memo callers get
    the real split with no call-site change; only a result carrying neither
    falls back to the single pooled sleeve bucket.
    ``seed`` makes the Sharpe bootstrap deterministic (memo §6).
    """
    if event_tickers is None:
        event_tickers = getattr(campaign, "event_tickers", None)
    pnls = np.asarray(campaign.net_pnls, dtype=float)
    oos = np.asarray(campaign.oos_net_stopfill, dtype=float)

    return EmpiricalSummary(
        per_ticker=_per_ticker(campaign, pnls, event_tickers),
        pnl_distribution=_pnl_distribution(pnls),
        drawdown=_drawdown(pnls, campaign.event_times),
        sharpe_bootstrap_ci=_sharpe_bootstrap_ci(pnls, seed=seed),
        is_oos_coherence=_is_oos_coherence(pnls, oos),
        cost_sensitivity=_cost_sensitivity(pnls, cost_grid),
        capacity_sketch=_capacity_sketch(pnls, campaign.event_times),
        nearest_cemetery=_nearest_cemetery(campaign, cemetery_path),
        lo_sharpe=_lo_sharpe(pnls),
    )


# -- per-event statistics -----------------------------------------------------
def _sharpe(xs: np.ndarray) -> float:
    """Per-event Sharpe (mean / sample-std); 0.0 when undefined (n<2 or zero std)."""
    if xs.size < 2:
        return 0.0
    sd = float(np.std(xs, ddof=1))
    if sd == 0.0 or not math.isfinite(sd):
        return 0.0
    return float(np.mean(xs) / sd)


def _hit_rate(xs: np.ndarray) -> float:
    if xs.size == 0:
        return 0.0
    return float(np.count_nonzero(xs > 0) / xs.size)


def _per_ticker(
    campaign: CampaignResult, pnls: np.ndarray, event_tickers: Sequence[str] | None
) -> dict[str, dict[str, float]]:
    """Per-ticker {n, mean_pnl, hit_rate, sharpe}.

    Real split when ``event_tickers`` aligns with the series; otherwise a single
    portfolio bucket keyed by the sleeve id (a pre-B3 result carries no
    per-event ticker label -- the memo says so plainly rather than inventing a
    split; B3 results supply ``campaign.event_tickers`` via compute_empirics).
    """
    if pnls.size == 0:
        return {}
    if event_tickers is not None and len(event_tickers) == pnls.size:
        out: dict[str, dict[str, float]] = {}
        for ticker in dict.fromkeys(event_tickers):  # stable unique order
            mask = np.array([t == ticker for t in event_tickers], dtype=bool)
            sub = pnls[mask]
            out[str(ticker)] = {
                "n": float(sub.size),
                "mean_pnl": float(np.mean(sub)) if sub.size else 0.0,
                "hit_rate": _hit_rate(sub),
                "sharpe": _sharpe(sub),
            }
        return out
    key = campaign.sleeve_id or "portfolio"
    return {
        key: {
            "n": float(pnls.size),
            "mean_pnl": float(np.mean(pnls)),
            "hit_rate": _hit_rate(pnls),
            "sharpe": _sharpe(pnls),
        }
    }


def _pnl_distribution(pnls: np.ndarray) -> dict[str, float]:
    if pnls.size == 0:
        return dict.fromkeys(
            ("mean", "median", "std", "skew", "kurt", "min", "max", "p5", "p95"), 0.0
        )
    from scipy import stats  # lazy; scipy is a first-party dependency

    std = float(np.std(pnls, ddof=1)) if pnls.size > 1 else 0.0
    # Zero-variance data makes scipy's skew/kurtosis NaN (with a warning); the
    # honest degenerate value is 0.0, never a NaN that renders as noise.
    has_spread = std > 0.0
    return {
        "mean": float(np.mean(pnls)),
        "median": float(np.median(pnls)),
        "std": std,
        # bias=False matches the sample (unbiased) estimators; 0.0 when undefined.
        "skew": float(stats.skew(pnls, bias=False)) if pnls.size > 2 and has_spread else 0.0,
        "kurt": float(stats.kurtosis(pnls, bias=False)) if pnls.size > 3 and has_spread else 0.0,
        "min": float(np.min(pnls)),
        "max": float(np.max(pnls)),
        "p5": float(np.percentile(pnls, 5)),
        "p95": float(np.percentile(pnls, 95)),
    }


# -- equity curve / drawdown --------------------------------------------------
def _ordered(pnls: np.ndarray, event_times: Sequence[datetime]) -> tuple[np.ndarray, list | None]:
    """Order the series by event time when the times align; else keep input order.

    Returns ``(ordered_pnls, ordered_dates_or_None)``. Dates are returned only when
    usable for day-based durations (aligned length, all datetimes).
    """
    if len(event_times) == pnls.size and pnls.size > 0 and all_is_datetime(event_times):
        order = sorted(range(pnls.size), key=lambda i: event_times[i])
        return pnls[order], [event_times[i].date() for i in order]
    return pnls, None


def all_is_datetime(times: Sequence[object]) -> bool:
    return all(isinstance(t, datetime) for t in times)


def _drawdown(pnls: np.ndarray, event_times: Sequence[datetime]) -> dict[str, float]:
    """Max drawdown (magnitude) + its duration / recovery in days when datable.

    Durations are day-based when ``event_times`` aligns with the series; otherwise
    they fall back to event-count units (still reported, never silently dropped).
    """
    if pnls.size == 0:
        return {"max_dd": 0.0, "max_dd_duration_days": 0.0, "recovery_days": 0.0}
    ordered, dates = _ordered(pnls, event_times)
    equity = np.cumsum(ordered)
    running_max = np.maximum.accumulate(equity)
    underwater = equity - running_max  # <= 0
    trough_i = int(np.argmin(underwater))
    max_dd = float(-underwater[trough_i])  # positive magnitude
    if max_dd == 0.0:
        return {"max_dd": 0.0, "max_dd_duration_days": 0.0, "recovery_days": 0.0}

    # Peak that preceded the trough (last index at/above the running max there).
    peak_i = int(np.argmax(equity[: trough_i + 1]))
    # Recovery: first index after the trough that regains the prior peak equity.
    peak_level = equity[peak_i]
    recovered_i: int | None = None
    for i in range(trough_i + 1, equity.size):
        if equity[i] >= peak_level:
            recovered_i = i
            break

    def _span(i0: int, i1: int) -> float:
        if dates is not None:
            return float((dates[i1] - dates[i0]).days)
        return float(i1 - i0)  # event-count fallback

    duration = _span(peak_i, recovered_i if recovered_i is not None else equity.size - 1)
    recovery = _span(trough_i, recovered_i) if recovered_i is not None else float("nan")
    return {
        "max_dd": max_dd,
        "max_dd_duration_days": duration,
        "recovery_days": recovery,
    }


# -- Sharpe bootstrap (stationary block; seeded for determinism) --------------
def _sharpe_bootstrap_ci(pnls: np.ndarray, *, seed: int) -> tuple[float, float, float]:
    """95% CI for the per-event Sharpe via a seeded stationary block bootstrap.

    Mean block length ``L = round(sqrt(n))`` (geometric block lengths, the
    Politis-Romano stationary bootstrap). Returns ``(lo, point, hi)`` where
    ``point`` is the full-sample Sharpe and lo/hi are the 2.5/97.5 percentiles.
    """
    point = _sharpe(pnls)
    n = pnls.size
    if n < 2:
        return (point, point, point)
    rng = np.random.default_rng(seed)
    mean_block = max(1, round(math.sqrt(n)))
    p_restart = 1.0 / mean_block
    stats_out = np.empty(_N_BOOTSTRAP, dtype=float)
    for b in range(_N_BOOTSTRAP):
        idx = np.empty(n, dtype=int)
        i = int(rng.integers(n))
        for k in range(n):
            idx[k] = i
            if rng.random() < p_restart:
                i = int(rng.integers(n))  # start a new block
            else:
                i = (i + 1) % n  # continue the block (wrap)
        stats_out[b] = _sharpe(pnls[idx])
    lo = float(np.percentile(stats_out, 2.5))
    hi = float(np.percentile(stats_out, 97.5))
    return (lo, point, hi)


# -- Lo (2002) serial-correlation-adjusted Sharpe (REPORT-ONLY) ----------------
def _lo_sharpe(pnls: np.ndarray) -> LoSharpeResult | None:
    """Lo (2002) eta(q) adjustment of the per-event Sharpe at the default horizon.

    Report-only (never a gate). Returns None when the series is too short for the
    eta(q) horizon (n < q+1) -- the memo renders an honest "not computed" line
    rather than a fabricated factor. Degenerate-variance series still return a
    result (with NaN factor) so the reason is visible.
    """
    if pnls.size < DEFAULT_Q + 1:
        return None
    return lo_serial_correlation_sharpe(pnls, q=DEFAULT_Q)


# -- IS vs OOS coherence ------------------------------------------------------
def _is_oos_coherence(pnls: np.ndarray, oos: np.ndarray) -> dict[str, float]:
    is_sharpe = _sharpe(pnls)
    oos_sharpe = _sharpe(oos)
    ratio = oos_sharpe / is_sharpe if is_sharpe != 0.0 else 0.0
    is_mean = float(np.mean(pnls)) if pnls.size else 0.0
    oos_mean = float(np.mean(oos)) if oos.size else 0.0
    sign_agreement = 1.0 if (is_mean > 0) == (oos_mean > 0) else 0.0
    return {
        "is_sharpe": is_sharpe,
        "oos_sharpe": oos_sharpe,
        "ratio": float(ratio),
        "sign_agreement": sign_agreement,
    }


# -- cost sensitivity (sketch; see module docstring) --------------------------
def _cost_sensitivity(pnls: np.ndarray, cost_grid: tuple[float, ...]) -> dict[float, float]:
    """``cost_multiplier -> mean_pnl_after_costs``.

    ``net_pnls`` is already at the 1.0x baseline; with no gross series we re-deduct
    an incremental per-event cost proxy = ``_COST_PROXY_FRACTION * mean|pnl|``. The
    result is monotone non-increasing in the multiplier by construction.
    """
    base_mean = float(np.mean(pnls)) if pnls.size else 0.0
    unit = _COST_PROXY_FRACTION * float(np.mean(np.abs(pnls))) if pnls.size else 0.0
    return {float(m): base_mean - (float(m) - 1.0) * unit for m in cost_grid}


# -- capacity sketch (illustrative; see module docstring) ---------------------
def _capacity_sketch(pnls: np.ndarray, event_times: Sequence[datetime]) -> dict[str, float]:
    """Illustrative capacity off the event cadence (NOT a measured capacity).

    ``avg_contracts`` is 1.0 (the runner prices one structure per ticker-date).
    ``peak_concurrent`` is the most events landing on any single calendar day.
    ``est_capacity_usd`` scales the peak by an illustrative per-contract notional.
    """
    if pnls.size == 0:
        return {"avg_contracts": 0.0, "peak_concurrent": 0.0, "est_capacity_usd": 0.0}
    peak = 1.0
    if len(event_times) == pnls.size and all_is_datetime(event_times):
        counts: dict[object, int] = {}
        for t in event_times:
            d = t.date()
            counts[d] = counts.get(d, 0) + 1
        peak = float(max(counts.values()))
    return {
        "avg_contracts": 1.0,
        "peak_concurrent": peak,
        "est_capacity_usd": peak * _ILLUSTRATIVE_NOTIONAL_USD,
    }


# -- nearest cemetery analog --------------------------------------------------
def _tokens(text: str) -> set[str]:
    """Meaningful edge-id tokens: lowercased, split on -/_, stopwords/numerics out."""
    raw = (tok for tok in str(text).replace("_", "-").lower().split("-") if tok)
    return {tok for tok in raw if tok not in _CEMETERY_STOPWORDS and not tok.isdigit()}


def _nearest_cemetery(
    campaign: CampaignResult, cemetery_path: Path | None
) -> dict[str, str] | None:
    """Closest cemetery row by signal/sleeve token overlap; None when none qualifies."""
    if cemetery_path is None or not Path(cemetery_path).is_file():
        return None
    import pandas as pd

    try:
        df = pd.read_parquet(cemetery_path)
    except Exception:
        return None
    if df.empty or "signal_id" not in df.columns:
        return None

    query = _tokens(campaign.sleeve_id) | _tokens(campaign.hypothesis_id)
    best_row: dict[str, object] | None = None
    best_overlap = 0
    for _, row in df.iterrows():
        sig = row.get("signal_id")
        if sig is None or (isinstance(sig, float) and pd.isna(sig)):
            continue
        cand = _tokens(sig) | _tokens(row.get("sleeve_id", ""))
        overlap = len(query & cand)
        if overlap > best_overlap:
            best_overlap = overlap
            best_row = dict(row)
    if best_row is None or best_overlap < _CEMETERY_SIM_FLOOR:
        return None
    return {
        "signal_id": str(best_row.get("signal_id", "")),
        "reason": str(best_row.get("retirement_reason", "")),
        "sharpe": str(best_row.get("final_sharpe_252d", "")),
        "similarity_note": (
            f"{best_overlap} meaningful token(s) shared with this campaign's edge id "
            "(stopwords/numerics excluded)"
        ),
    }
