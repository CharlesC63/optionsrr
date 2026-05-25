"""Strategy 005 TrainingMatrix builder for the AFML walk-forward.

Bridges PR-1's feature panel + primary trigger to PR-G's
:class:`optionsr.pipeline.models.TrainingMatrix` in the shape the
AFML walk-forward + ship-metrics + promotion-gate chain expects.

PnL proxy
=========
The card's actual strategy is a 30-45 DTE iron condor on SPY/QQQ/IWM.
A faithful iron-condor PnL simulator requires a strike-by-strike
ORATS chain replay and is deferred to a follow-up PR. For the
LOCK-018 baseline run this builder uses a **5-day short-straddle
PnL proxy**:

* For each trigger row, the realised PnL of the short condor over the
  card's ``path_ic_config.k_ahead`` horizon is approximated by the
  negative change in an at-the-money straddle price over the same
  window: ``pnl_t = -(straddle_{t+5} - straddle_t)``.
* Inputs are passed in as a pre-computed ``straddle_paths`` DataFrame
  so the builder is testable without ORATS coupling; the live gate
  runner is responsible for sourcing the straddle prices (PR-1
  ORATS auto-load not yet wired in `extractors.py`).
* The proxy preserves sign and ordering of the iron-condor PnL: when
  realised vol is below implied (the VRP harvesting thesis), short
  straddle PnL is positive — same sign as a short iron condor's edge.

If the gate FAILS on the straddle proxy, the verdict still lands on
disk; the diagnostic in that case is "try the iron-condor simulator
before re-running" — a deliberately separate PR scope (handoff §2).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.lib.afml.labels import triple_barrier_labels
from optionsr.lib.afml.weights import uniqueness_x_return
from optionsr.pipeline.models import StitchReport, TrainingMatrix
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
)

__all__ = ["build_training_matrix", "synthesize_straddle_paths"]


# --- Public types ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class _BarrierConfig:
    """Triple-barrier params resolved into the locked AFML shape."""

    k_ahead: int
    pt: float
    sl: float


# --- Helpers -----------------------------------------------------------------


def _resolve_triggers(
    panel: pd.DataFrame,
    trigger: pd.Series,
) -> pd.DataFrame:
    """Restrict ``panel`` to rows where ``trigger`` is truthy.

    The PR-1 primary rule returns a 0/1 (or bool) ``pd.Series`` aligned
    to the panel's ``(trade_date, ticker)`` MultiIndex. Triggered rows
    become the AFML events.
    """
    if not panel.index.equals(trigger.index):
        raise ValueError(
            "panel and trigger must share the same MultiIndex "
            f"(panel n={len(panel)}, trigger n={len(trigger)})"
        )
    mask = trigger.astype(bool)
    triggered = panel.loc[mask]
    if triggered.empty:
        raise ValueError(
            "trigger selected zero rows from panel; "
            "Strategy 005 primary rule never fired on the supplied panel"
        )
    return triggered


def _validate_meta_features(panel: pd.DataFrame) -> None:
    missing = [c for c in META_LABEL_FEATURE_NAMES if c not in panel.columns]
    if missing:
        raise KeyError(
            f"panel missing required meta_label_features (card §meta_label_features): {missing}"
        )


def _build_event_close_path(
    *,
    triggered: pd.DataFrame,
    straddle_paths: pd.DataFrame,
    k_ahead: int,
) -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Stack per-trigger straddle paths into a flat (close-indexed) frame.

    The AFML ``triple_barrier_labels`` helper expects a single DataFrame
    with a monotonic time index and a ``close`` column. For each trigger
    event ``(trade_date, ticker)`` we look up the corresponding
    ``k_ahead+1`` consecutive straddle prices from ``straddle_paths``
    (indexed by ``(trade_date, ticker)``, columns ``t0, t1, …, t{k}``)
    and emit one (synthetic) per-event sub-path indexed by event order.

    For the PnL proxy we feed the **inverse** straddle price as ``close``
    so that the triple-barrier interprets premium *decay* as positive
    return (short-straddle PnL convention). See module docstring.

    Returns:
        events: DataFrame indexed positionally (0, 1, …) carrying the
            single ``close`` column ``triple_barrier_labels`` needs.
        first_pos: Series mapping each (trade_date, ticker) trigger
            event to the positional offset of its bar-0 row in the
            flattened events frame.
        vol: Series indexed identically to ``events`` holding a per-event
            constant sigma_t (the std of intra-event log-returns).
            Passed explicitly to :func:`triple_barrier_labels` so the
            barrier thresholds reflect each event's own volatility
            rather than a cross-event EWM std (which would be polluted
            by the bar-to-bar discontinuity at event boundaries).
    """
    if k_ahead < 1:
        raise ValueError(f"k_ahead must be >= 1 (got {k_ahead})")
    expected_cols = [f"t{i}" for i in range(k_ahead + 1)]
    missing_cols = [c for c in expected_cols if c not in straddle_paths.columns]
    if missing_cols:
        raise KeyError(
            f"straddle_paths missing required columns: {missing_cols} "
            f"(need t0..t{k_ahead} for k_ahead={k_ahead})"
        )
    # Align straddle_paths to the triggered events.
    aligned = straddle_paths.reindex(triggered.index)
    missing_events = aligned[expected_cols].isna().any(axis=1)
    if missing_events.any():
        n_missing = int(missing_events.sum())
        raise ValueError(
            f"straddle_paths is missing forward path for {n_missing} of "
            f"{len(triggered)} triggered events"
        )

    n_events = len(triggered)
    bars_per = k_ahead + 1
    n_rows = n_events * bars_per

    closes = np.empty(n_rows, dtype=np.float64)
    sigmas = np.empty(n_rows, dtype=np.float64)
    for i, (_, row) in enumerate(aligned[expected_cols].iterrows()):
        prices = row.to_numpy(dtype=np.float64)
        # Short-straddle convention: positive return = premium decay.
        # We feed (peak_price / prices) so log(close[k]/close[0]) carries
        # the short-straddle PnL sign without inflating sigma.
        peak = float(np.max(prices))
        # Guard against zero straddle prices (degenerate path).
        prices_safe = np.where(prices > 0.0, prices, peak if peak > 0 else 1.0)
        synthetic_close = peak / prices_safe
        closes[i * bars_per : (i + 1) * bars_per] = synthetic_close

        # Per-event sigma: std of the **cumulative** log-returns measured
        # from bar 0. Calibrating sigma to cumulative scale (rather than
        # bar-to-bar increments) makes the barrier multiples ``pt`` /
        # ``sl`` comparable to a horizon-level move, so the default
        # ``(pt=1.0, sl=1.0)`` produces a mix of pt / sl / vert touches
        # instead of saturating every event to pt or sl. Floor at 1e-4
        # so a flat path does not trigger the lib's sigma<=0 → label=0
        # short-circuit on real-data edge cases.
        log_close = np.log(np.clip(synthetic_close, 1e-12, None))
        cum = log_close - log_close[0]
        sigma_event = float(np.std(cum, ddof=0)) if cum.size > 1 else 0.0
        sigma_event = max(sigma_event, 1e-4)
        sigmas[i * bars_per : (i + 1) * bars_per] = sigma_event

    flat_index = pd.RangeIndex(n_rows)
    events = pd.DataFrame({"close": closes}, index=flat_index)
    first_pos = pd.Series(
        np.arange(n_events) * bars_per,
        index=triggered.index,
        name="first_pos",
        dtype=np.int64,
    )
    vol = pd.Series(sigmas, index=flat_index, name="sigma", dtype=np.float64)
    return events, first_pos, vol


def synthesize_straddle_paths(
    triggers_index: pd.MultiIndex,
    *,
    k_ahead: int = 5,
    base_premium: float = 1.0,
    decay_rate: float = 0.02,
    noise_scale: float = 0.05,
    seed: int = 42,
) -> pd.DataFrame:
    """Deterministic synthetic 5-day straddle price paths for testing.

    Emits a DataFrame indexed by ``triggers_index`` with columns
    ``t0..t{k_ahead}`` carrying a per-trigger geometric-Brownian-style
    straddle price path that decays in expectation (so the
    short-straddle PnL proxy is positive on average — a clean signal
    for the triple-barrier to label).

    Used by the gate runner's ``--synthetic`` mode and by the
    test suite to exercise :func:`build_training_matrix` without
    ORATS coupling. NOT a substitute for the real ORATS straddle
    auto-load (PR-005-build-2 follow-on).
    """
    rng = np.random.default_rng(seed)
    n_events = len(triggers_index)
    bars = k_ahead + 1
    log_drift = -decay_rate * np.arange(bars, dtype=np.float64)
    paths = np.empty((n_events, bars), dtype=np.float64)
    for i in range(n_events):
        noise = rng.normal(loc=0.0, scale=noise_scale, size=bars).cumsum()
        paths[i, :] = base_premium * np.exp(log_drift + noise)
    cols = [f"t{i}" for i in range(bars)]
    return pd.DataFrame(paths, index=triggers_index, columns=cols)


def _stretch_label_to_event(
    *,
    labels: pd.DataFrame,
    first_pos: pd.Series,
    triggered: pd.DataFrame,
) -> pd.DataFrame:
    """Project the per-bar-0 triple-barrier output back onto event index."""
    selected = labels.loc[first_pos.to_numpy()].copy()
    selected.index = triggered.index
    return selected


def _events_table(
    *,
    triggered: pd.DataFrame,
    event_labels: pd.DataFrame,
    k_ahead: int,
) -> pd.DataFrame:
    """Construct the 5-column events frame consumed by walk_forward.

    Columns: ticker, as_of (tz-aware UTC), t1 (tz-aware UTC),
    meta_ret, barrier. ``t1`` is event-bar-0 + k_ahead trading days.
    """
    levels = triggered.index
    trade_date = pd.to_datetime(levels.get_level_values("trade_date"))
    ticker = levels.get_level_values("ticker").astype(str).str.upper()
    if trade_date.tz is None:
        as_of_utc = trade_date.tz_localize("UTC")
    else:
        as_of_utc = trade_date.tz_convert("UTC")
    t1_utc = as_of_utc + pd.Timedelta(days=int(k_ahead))
    return pd.DataFrame(
        {
            "ticker": ticker.to_numpy(),
            "as_of": as_of_utc,
            "t1": t1_utc,
            "meta_ret": event_labels["ret"].to_numpy(dtype=np.float64),
            "barrier": event_labels["barrier"].astype(str).to_numpy(),
        }
    ).reset_index(drop=True)


# --- Public API --------------------------------------------------------------


def build_training_matrix(
    panel: pd.DataFrame,
    trigger: pd.Series,
    straddle_paths: pd.DataFrame,
    *,
    k_ahead: int = 5,
    pt_sl: tuple[float, float] = (1.0, 1.0),
    meta_features: Iterable[str] = META_LABEL_FEATURE_NAMES,
) -> TrainingMatrix:
    """Build a :class:`TrainingMatrix` for Strategy 005's AFML run.

    Args:
        panel: Output of :func:`build_feature_panel` — MultiIndex
            ``(trade_date, ticker)`` DataFrame with the 5 primary + 10
            meta-label features.
        trigger: Output of :func:`apply_primary_rule` — bool/int
            Series aligned to ``panel.index``; True = strategy fires.
        straddle_paths: DataFrame indexed by the same MultiIndex
            carrying columns ``t0..t{k_ahead}`` with the ATM straddle
            price over the forward window. See module docstring for
            the proxy semantics.
        k_ahead: Forward horizon in bars (card default: 5).
        pt_sl: Triple-barrier (pt, sl) multiples in units of EWM-σ.
            Defaults to (1.0, 1.0) so the barriers are symmetric — the
            AFML §3 standard for a sleeve without a directional bet.
        meta_features: Feature columns to use as X. Defaults to the
            card's 10 meta_label_features.

    Returns:
        TrainingMatrix with:
            * ``X`` — triggered rows × meta_features.
            * ``y`` — triple-barrier labels in ``{-1, 0, +1}``.
            * ``w`` — AFML §4.4 uniqueness × |ret| weights.
            * ``events`` — 5-column table (ticker, as_of, t1, meta_ret,
              barrier); as_of and t1 are tz-aware UTC.
            * ``report`` — StitchReport with the four counters.

    Raises:
        ValueError / KeyError on schema or alignment mismatches.
    """
    if k_ahead < 1:
        raise ValueError(f"k_ahead must be >= 1 (got {k_ahead})")
    pt, sl = pt_sl
    if pt <= 0 or sl <= 0:
        raise ValueError(f"pt and sl must be positive (got pt={pt}, sl={sl})")

    feature_cols = list(meta_features)
    if not feature_cols:
        raise ValueError("meta_features is empty; nothing to train on")

    _validate_meta_features(
        panel[feature_cols] if set(feature_cols) <= set(panel.columns) else panel
    )

    n_features_pre = int(panel[feature_cols].notna().all(axis=1).sum())
    triggered = _resolve_triggers(panel, trigger)
    n_labels_pre = len(triggered)

    # Drop trigger rows that have any NaN in the meta features.
    triggered = triggered.dropna(subset=feature_cols, how="any")
    n_inner = len(triggered)
    if n_inner == 0:
        raise ValueError("after dropping NaN meta-feature rows, zero events remain")

    flat_events, first_pos, vol = _build_event_close_path(
        triggered=triggered,
        straddle_paths=straddle_paths,
        k_ahead=k_ahead,
    )
    labels = triple_barrier_labels(flat_events, pt=pt, sl=sl, vert=k_ahead, vol=vol)
    event_labels = _stretch_label_to_event(
        labels=labels,
        first_pos=first_pos,
        triggered=triggered,
    )

    # Sample weights via AFML uniqueness × |ret|. For independent trigger
    # bars (one event per (trade_date, ticker)) average uniqueness ~ 1;
    # the absolute-return scaling does the work.
    weights = uniqueness_x_return(event_labels)

    x = triggered.loc[:, feature_cols].copy()
    x = x.reset_index(drop=True)
    y = event_labels["label"].reset_index(drop=True).astype(np.int64)
    w = weights.reset_index(drop=True).astype(np.float64)
    w.name = "weight"
    events = _events_table(
        triggered=triggered,
        event_labels=event_labels,
        k_ahead=k_ahead,
    )

    report = StitchReport(
        n_features_pre_join=n_features_pre,
        n_labels_pre_join=n_labels_pre,
        n_inner_join_rows=n_inner,
        n_after_nan_drop=n_inner,
    )
    return TrainingMatrix(X=x, y=y, w=w, events=events, report=report)
