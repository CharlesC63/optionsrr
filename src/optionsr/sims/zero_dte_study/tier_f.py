"""Tier-F FORWARD scoring harness for the SPX 0DTE signal study.

PRE-REGISTRATION: ``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` §13.

FORWARD-ONLY CONTRACT
----------------------
This module emits DAILY FORWARD SCORECARDS describing the current dealer-positioning
and flow state.  It does **not** compute or claim any historical performance metric,
backtest result, or edge estimate.  Every scorecard field is either measured from
the capture store / live feed on the day it is consumed, or is explicitly marked
unavailable.  A FAIL (missing data) is reported loudly, never fabricated.

Registered Tier-F features (definitions frozen at pre-registration):

PRIMARY (Tier-A mechanism)
    Signed delta-notional flow (HIRO-equivalent): per-minute
    sum(side_sign * delta * size * 100 * spot), rolling 5/10/30-min windows;
    lines total / 0DTE-only / call / put; divergence vs price slope
    -> CONFIRMING / DIVERGING / FLAT.

CONDITIONING (Tier-B)
    Dealer gamma regime: sign + percentile of front-expiry net GEX;
    distance of spot to gamma-flip strike; regime badge
    DAMPENING / AMPLIFYING / TRANSITION.

CHARM (Tier-B-)
    Net 0DTE charm sign x time-of-day (14:30+ window highlighted).

EXPLORATORY (Tier-C — clearly labelled)
    Gamma-flip cross flag, max-pain drift, dark-pool cluster levels.

Capture-store limitations (unavailability reasons) are documented inline and
propagated to availability flags in the scorecard.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Literals / types
# ---------------------------------------------------------------------------

RegimeBadge = Literal["DAMPENING", "AMPLIFYING", "TRANSITION"]
DivergenceLabel = Literal["CONFIRMING", "DIVERGING", "FLAT"]
_FLAT_THRESHOLD = 1e-9  # slope magnitude below which a line is considered flat


# ---------------------------------------------------------------------------
# Feature 1 — signed delta-notional flow (HIRO-equivalent)
# ---------------------------------------------------------------------------
#
# CAPTURE-STORE NOTE: the capture store (scripts/zero_dte/capture_spx.py) does NOT
# currently include a per-interval flow table.  The ``gex``, ``spot``, ``chain``,
# ``tide``, and ``darkpool`` tables are captured; ``greek-flow`` (UW's per-minute
# directionalized delta/vega) is NOT in the current schema.  The harness therefore
# computes flow features only when a flow frame is explicitly provided by the caller
# (e.g. via the ``greek_flow_from_uw`` live adapter below).  When no flow frame is
# supplied, the scorecard flow section is null / "unavailable".


@dataclass(frozen=True)
class FlowRollingLines:
    """Rolling signed-delta-notional sums for one window size."""

    window_minutes: int
    total: float | None
    zero_dte: float | None  # None if is_0dte column absent
    calls: float | None  # None if right column absent
    puts: float | None  # None if right column absent


@dataclass(frozen=True)
class FlowFeatures:
    """Computed PRIMARY flow features for one scorecard.

    ``divergence`` applies to the longest available window (30m if present).
    """

    windows: tuple[FlowRollingLines, ...]  # ordered by window_minutes
    divergence: DivergenceLabel | None
    divergence_window_minutes: int | None
    available: bool = True


_UNAVAILABLE_FLOW = FlowFeatures(
    windows=(),
    divergence=None,
    divergence_window_minutes=None,
    available=False,
)


def compute_signed_delta_notional(
    flow_df: pd.DataFrame,
) -> pd.Series:
    """Return per-row signed delta-notional: ``side_sign * delta * size * 100 * spot``.

    Args:
        flow_df: DataFrame with columns ``side_sign`` (+1 ask / -1 bid / 0 mid),
            ``delta``, ``size``, ``spot``, and a ``timestamp`` column
            (used as the series index after computation).

    Returns:
        Series of signed delta-notional values indexed by ``timestamp``.

    Notes:
        Mid-flagged rows (``side_sign == 0``) contribute zero, per the registered
        definition — they are not excluded but carry no directional weight.
    """
    required = {"side_sign", "delta", "size", "spot", "timestamp"}
    missing = required - set(flow_df.columns)
    if missing:
        raise ValueError(f"flow_df missing required columns: {sorted(missing)}")

    sdn = (
        flow_df["side_sign"].astype(float)
        * flow_df["delta"].astype(float)
        * flow_df["size"].astype(float)
        * 100.0
        * flow_df["spot"].astype(float)
    )
    return sdn.values  # caller indexes by timestamp


def _rolling_sum_at_last(
    series: pd.Series,
    window_minutes: int,
) -> float | None:
    """Return the rolling sum over the last ``window_minutes`` of a time-indexed Series.

    Returns None if the series is empty or entirely NaN.
    """
    if series.empty:
        return None
    cutoff = series.index[-1] - pd.Timedelta(minutes=window_minutes)
    window_vals = series[series.index >= cutoff]
    if window_vals.empty:
        return None
    result = float(window_vals.sum())
    return result if math.isfinite(result) else None


def _slope(series: pd.Series) -> float:
    """Ordinary-least-squares slope of a numeric series against integer positions."""
    n = len(series)
    if n < 2:
        return 0.0
    x = np.arange(n, dtype=float)
    y = series.to_numpy(dtype=float)
    valid = np.isfinite(y)
    if valid.sum() < 2:
        return 0.0
    x, y = x[valid], y[valid]
    xm, ym = x.mean(), y.mean()
    denom = float(((x - xm) ** 2).sum())
    if denom == 0.0:
        return 0.0
    return float(((x - xm) * (y - ym)).sum() / denom)


def _divergence_label(
    price_series: pd.Series,
    flow_series: pd.Series,
) -> DivergenceLabel:
    """Classify divergence between price slope and flow slope over a window.

    CONFIRMING: price and flow slope have the same sign (both up or both down).
    DIVERGING:  opposite signs.
    FLAT:       either slope is negligible (below ``_FLAT_THRESHOLD``).
    """
    ps = _slope(price_series)
    fs = _slope(flow_series)
    if abs(ps) < _FLAT_THRESHOLD or abs(fs) < _FLAT_THRESHOLD:
        return "FLAT"
    if ps * fs > 0:
        return "CONFIRMING"
    return "DIVERGING"


def compute_flow_features(
    flow_df: pd.DataFrame,
    *,
    price_series: pd.Series | None = None,
    windows: tuple[int, ...] = (5, 10, 30),
) -> FlowFeatures:
    """Compute registered Tier-F PRIMARY flow features from a per-minute flow frame.

    Args:
        flow_df: Per-minute (or finer) flow frame with required columns:
            ``timestamp`` (datetime-like, used as the time axis),
            ``side_sign`` (+1 ask / -1 bid / 0 mid),
            ``delta``, ``size``, ``spot``.
            Optional columns: ``is_0dte`` (bool), ``right`` ('C'/'P').
        price_series: Optional time-indexed Series of spot prices aligned to the
            flow frame's time axis.  Used only for the divergence computation.
            If absent, divergence is FLAT.
        windows: Rolling window sizes in minutes.  Defaults: (5, 10, 30).

    Returns:
        :class:`FlowFeatures` with one :class:`FlowRollingLines` per window.

    Notes:
        The capture store does not currently include a per-interval flow table.
        Supply a frame produced by :func:`greek_flow_from_uw` or a synthetic
        frame in tests.  When ``flow_df`` is empty, returns ``_UNAVAILABLE_FLOW``.
    """
    if flow_df.empty:
        return _UNAVAILABLE_FLOW

    required = {"timestamp", "side_sign", "delta", "size", "spot"}
    missing = required - set(flow_df.columns)
    if missing:
        raise ValueError(f"flow_df missing columns: {sorted(missing)}")

    df = flow_df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)

    has_0dte = "is_0dte" in df.columns
    has_right = "right" in df.columns

    sdn = compute_signed_delta_notional(df)
    df["_sdn"] = sdn

    # Build time-indexed Series for rolling sums
    ts_idx = df["timestamp"]

    def _make_ts_series(mask: pd.Series | None = None) -> pd.Series:
        vals = df["_sdn"] if mask is None else df["_sdn"].where(mask, 0.0)
        s = pd.Series(vals.values, index=ts_idx)
        return s

    total_s = _make_ts_series()
    dte0_s = _make_ts_series(df["is_0dte"].astype(bool)) if has_0dte else None
    call_s = _make_ts_series(df["right"] == "C") if has_right else None
    put_s = _make_ts_series(df["right"] == "P") if has_right else None

    rolling_lines: list[FlowRollingLines] = []
    for w in sorted(windows):
        rolling_lines.append(
            FlowRollingLines(
                window_minutes=w,
                total=_rolling_sum_at_last(total_s, w),
                zero_dte=_rolling_sum_at_last(dte0_s, w) if dte0_s is not None else None,
                calls=_rolling_sum_at_last(call_s, w) if call_s is not None else None,
                puts=_rolling_sum_at_last(put_s, w) if put_s is not None else None,
            )
        )

    # Divergence uses the longest window
    longest_w = max(windows)
    if price_series is not None and not price_series.empty:
        cutoff = total_s.index[-1] - pd.Timedelta(minutes=longest_w)
        flow_window = total_s[total_s.index >= cutoff]
        price_window = (
            price_series[price_series.index >= cutoff]
            if not price_series.empty
            else pd.Series(dtype=float)
        )
        div_label: DivergenceLabel | None = _divergence_label(
            price_window.reset_index(drop=True),
            flow_window.reset_index(drop=True),
        )
    else:
        div_label = "FLAT"

    return FlowFeatures(
        windows=tuple(rolling_lines),
        divergence=div_label,
        divergence_window_minutes=longest_w,
        available=True,
    )


# ---------------------------------------------------------------------------
# Feature 2 — dealer gamma regime (CONDITIONING)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GexFeatures:
    """Computed CONDITIONING features from the captured ``gex`` table.

    ``percentile`` is over available history; if fewer than 30 days are present
    it is None and ``percentile_note`` explains why.
    """

    net_front_gex: float | None
    net_front_gex_sign: int | None  # +1 / -1 / 0
    flip_strike: float | None
    flip_distance_pts: float | None  # spot - flip_strike; None if no flip found
    regime: RegimeBadge | None
    percentile: float | None
    percentile_note: str
    history_days: int
    available: bool = True

    # Exploratory: gamma-flip cross flag (Tier-C)
    gamma_flip_cross: bool | None = None  # True if spot crossed flip vs prior snapshot


_UNAVAILABLE_GEX = GexFeatures(
    net_front_gex=None,
    net_front_gex_sign=None,
    flip_strike=None,
    flip_distance_pts=None,
    regime=None,
    percentile=None,
    percentile_note="unavailable: no gex data supplied",
    history_days=0,
    available=False,
)

_MIN_DAYS_FOR_PERCENTILE = 30


def _find_gamma_flip(
    strike_gex: pd.Series,
) -> float | None:
    """Return the strike where cumulative GEX (sorted by strike) crosses zero.

    The flip is the strike at which the sign of the running cumulative sum changes
    for the first time.  Returns None if no sign change is found.

    Args:
        strike_gex: Series indexed by strike (numeric), values are total_gex.
    """
    if strike_gex.empty:
        return None
    sorted_s = strike_gex.sort_index()
    cumulative = sorted_s.cumsum()
    signs = np.sign(cumulative.values)
    # Find the first index where sign changes (ignoring zeros)
    nonzero_mask = signs != 0
    if not nonzero_mask.any():
        return None
    first_nonzero = np.argmax(nonzero_mask)
    for i in range(first_nonzero + 1, len(signs)):
        if signs[i] != 0 and signs[i] != signs[first_nonzero]:
            # The flip is between strikes i-1 and i; return the crossing strike
            return float(sorted_s.index[i])
    return None


def compute_gex_features(
    gex_df: pd.DataFrame,
    spot: float,
    *,
    history_gex_df: pd.DataFrame | None = None,
    prior_spot: float | None = None,
    prior_flip_strike: float | None = None,
) -> GexFeatures:
    """Compute registered CONDITIONING dealer-gamma features from the captured ``gex`` table.

    Args:
        gex_df: One day's ``gex`` table rows for the front expiry (or all expiries —
            the function selects the nearest expiry automatically).  Required columns:
            ``snapshot_ts``, ``source``, ``expiry``, ``strike``, ``call_gex``,
            ``put_gex``, ``total_gex``.  Use the most recent snapshot (max
            ``snapshot_ts``) from the day's file.
        spot: Current spot price (from the ``spot`` capture table or live feed).
        history_gex_df: Optional multi-day GEX frame (concatenated across date
            partitions) used to compute the rolling percentile.  If fewer than
            ``_MIN_DAYS_FOR_PERCENTILE`` (30) distinct days are present, the
            percentile is None with an explanatory note.
        prior_spot: Spot from the previous snapshot (for flip-cross detection).
        prior_flip_strike: Flip strike from the previous scorecard (for cross detection).

    Returns:
        :class:`GexFeatures`.

    Notes:
        Capture-store: the ``gex`` table uses OI-sign assumptions per UW convention
        (dealers short calls, long puts on indices — opposite to SpotGamma DDOI).
        This is documented on the scorecard; the percentile and regime badge are based
        on UW's convention exclusively.
    """
    if gex_df is None or gex_df.empty:
        return _UNAVAILABLE_GEX

    required_cols = {"snapshot_ts", "expiry", "strike", "call_gex", "put_gex", "total_gex"}
    missing = required_cols - set(gex_df.columns)
    if missing:
        raise ValueError(f"gex_df missing columns: {sorted(missing)}")

    df = gex_df.copy()
    df["snapshot_ts"] = pd.to_datetime(df["snapshot_ts"])
    # Use most recent snapshot
    latest_ts = df["snapshot_ts"].max()
    df = df[df["snapshot_ts"] == latest_ts]

    # Select the nearest expiry (front expiry)
    df["expiry"] = pd.to_datetime(df["expiry"])
    nearest_expiry = df["expiry"].min()
    front = df[df["expiry"] == nearest_expiry].copy()

    if front.empty:
        return _UNAVAILABLE_GEX

    strike_gex = front.set_index("strike")["total_gex"]
    net_front_gex = float(strike_gex.sum())
    sign = int(np.sign(net_front_gex)) if net_front_gex != 0.0 else 0

    flip_strike = _find_gamma_flip(strike_gex)
    flip_dist: float | None = None
    if flip_strike is not None:
        flip_dist = spot - flip_strike

    # Regime badge
    # DAMPENING: net GEX > 0 (dealers net long gamma → hedging dampens moves)
    # AMPLIFYING: net GEX < 0 (dealers net short gamma → hedging amplifies moves)
    # TRANSITION: near flip (|flip_dist| < 0.1% of spot) OR GEX near zero OR flip unavailable
    transition_threshold = spot * 0.001  # 0.1% of spot
    if flip_dist is not None and abs(flip_dist) < transition_threshold:
        regime: RegimeBadge = "TRANSITION"
    elif abs(net_front_gex) < 1e-6:
        regime = "TRANSITION"
    elif sign > 0:
        regime = "DAMPENING"
    elif sign < 0:
        regime = "AMPLIFYING"
    else:
        regime = "TRANSITION"

    # Percentile vs rolling history
    percentile: float | None = None
    percentile_note = ""
    history_days = 0

    if history_gex_df is not None and not history_gex_df.empty:
        hist = history_gex_df.copy()
        hist["snapshot_ts"] = pd.to_datetime(hist["snapshot_ts"])
        # Daily net front-expiry GEX: use max snapshot_ts per day
        hist["date"] = hist["snapshot_ts"].dt.date
        day_gex_vals: list[float] = []
        for _date, day_group in hist.groupby("date"):
            day_latest_ts = day_group["snapshot_ts"].max()
            day_latest = day_group[day_group["snapshot_ts"] == day_latest_ts]
            if "expiry" in day_latest.columns:
                day_latest = day_latest.copy()
                day_latest["expiry"] = pd.to_datetime(day_latest["expiry"])
                day_near = day_latest["expiry"].min()
                day_front = day_latest[day_latest["expiry"] == day_near]
                day_gex_vals.append(float(day_front["total_gex"].sum()))
            else:
                day_gex_vals.append(float(day_latest["total_gex"].sum()))
        history_days = len(day_gex_vals)
        if history_days < _MIN_DAYS_FOR_PERCENTILE:
            percentile = None
            percentile_note = (
                f"insufficient history for percentile: {history_days} days present, "
                f"need ≥ {_MIN_DAYS_FOR_PERCENTILE}; raw net_front_gex reported"
            )
        else:
            arr = np.array(day_gex_vals, dtype=float)
            percentile = float(np.mean(arr <= net_front_gex) * 100.0)
            percentile_note = f"based on {history_days} days of history"
    else:
        percentile_note = "no history supplied; raw net_front_gex reported"

    # Exploratory: flip cross detection (Tier-C)
    gamma_flip_cross: bool | None = None
    if prior_spot is not None and prior_flip_strike is not None and flip_strike is not None:
        # Cross if spot crossed flip_strike between prior and current
        was_above = prior_spot >= prior_flip_strike
        now_above = spot >= flip_strike
        gamma_flip_cross = was_above != now_above

    return GexFeatures(
        net_front_gex=net_front_gex,
        net_front_gex_sign=sign,
        flip_strike=flip_strike,
        flip_distance_pts=flip_dist,
        regime=regime,
        percentile=percentile,
        percentile_note=percentile_note,
        history_days=history_days,
        gamma_flip_cross=gamma_flip_cross,
        available=True,
    )


# ---------------------------------------------------------------------------
# Feature 3 — charm (CHARM, Tier-B-)
# ---------------------------------------------------------------------------
#
# CAPTURE-STORE NOTE: the current ``gex`` table schema captures ``call_gex``,
# ``put_gex``, and ``total_gex`` per strike but does NOT include a ``charm``
# column.  UW's greek-exposure endpoint may carry charm/vanna in some responses,
# but this field is not in the SCHEMAS dict of capture_spx.py.  Charm features
# are therefore UNAVAILABLE from the current capture store.  They will become
# available when either (a) the capture daemon is extended to store charm per
# strike, or (b) charm is read directly from a live UW call that includes CEX.
# The scorecard marks charm "unavailable: no charm column in captured gex table".


@dataclass(frozen=True)
class CharmFeatures:
    """Computed CHARM features (net 0DTE charm x time-of-day).

    The 14:30+ window is highlighted per pre-registration §13.
    """

    net_charm: float | None
    net_charm_sign: int | None  # +1 / -1 / 0
    in_charm_window: bool  # True if current ET time is >= 14:30
    in_power_window: bool  # True if current ET time is >= 15:30
    available: bool = True
    note: str = ""


_UNAVAILABLE_CHARM = CharmFeatures(
    net_charm=None,
    net_charm_sign=None,
    in_charm_window=False,
    in_power_window=False,
    available=False,
    note=(
        "unavailable: no charm column in captured gex table — the current capture "
        "schema (SCHEMAS['gex']) stores call_gex/put_gex/total_gex only; extend "
        "the capture daemon to include per-strike charm (CEX) to enable this feature"
    ),
)


def compute_charm_features(
    charm_df: pd.DataFrame | None,
    current_et_hour: int,
    current_et_minute: int,
) -> CharmFeatures:
    """Compute CHARM features if a charm-column frame is available.

    Args:
        charm_df: Optional DataFrame with columns ``strike`` and ``charm``
            (net per-strike 0DTE charm, summed or per-contract).  If None or
            empty (or missing the ``charm`` column), returns
            :data:`_UNAVAILABLE_CHARM`.
        current_et_hour: Current hour in Eastern Time (for window detection).
        current_et_minute: Current minute in Eastern Time.

    Returns:
        :class:`CharmFeatures`.
    """
    in_charm = (current_et_hour > 14) or (current_et_hour == 14 and current_et_minute >= 30)
    in_power = current_et_hour >= 15 and current_et_minute >= 30

    if charm_df is None or charm_df.empty:
        return CharmFeatures(
            net_charm=None,
            net_charm_sign=None,
            in_charm_window=in_charm,
            in_power_window=in_power,
            available=False,
            note=_UNAVAILABLE_CHARM.note,
        )

    if "charm" not in charm_df.columns:
        return CharmFeatures(
            net_charm=None,
            net_charm_sign=None,
            in_charm_window=in_charm,
            in_power_window=in_power,
            available=False,
            note=_UNAVAILABLE_CHARM.note,
        )

    net = float(charm_df["charm"].sum())
    sign = int(np.sign(net)) if net != 0.0 else 0
    return CharmFeatures(
        net_charm=net,
        net_charm_sign=sign,
        in_charm_window=in_charm,
        in_power_window=in_power,
        available=True,
        note="",
    )


# ---------------------------------------------------------------------------
# Feature 4 — exploratory dark-pool cluster levels (Tier-C)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DarkPoolLevel:
    """One cluster level derived from dark-pool prints."""

    price: float
    total_size: float
    n_prints: int


@dataclass(frozen=True)
class DarkPoolFeatures:
    """Exploratory dark-pool cluster levels (Tier-C)."""

    levels: tuple[DarkPoolLevel, ...]  # ranked by total_size descending
    max_pain: float | None  # if available in the supply frame
    max_pain_drift_pts: float | None  # spot - max_pain; None if max_pain absent
    available: bool = True
    note: str = ""


_UNAVAILABLE_DP = DarkPoolFeatures(
    levels=(),
    max_pain=None,
    max_pain_drift_pts=None,
    available=False,
    note="unavailable: no darkpool data supplied",
)

# SPY/SPX conversion factor: dark-pool prints are SPY shares; SPX ~= SPY x 10
_SPY_TO_SPX_MULT = 10.0
# Cluster bins: prints within ±0.05% of a round price are merged
_CLUSTER_BIN_PCT = 0.0005


def _cluster_darkpool(
    dp_df: pd.DataFrame,
    n_levels: int = 5,
) -> tuple[DarkPoolLevel, ...]:
    """Cluster dark-pool prints by price proximity and return the top levels.

    SPY prices are NOT converted here — they are presented as-is.  The scorecard
    consumer is responsible for SPY→SPX-equiv mapping if needed.

    Args:
        dp_df: ``darkpool`` capture table rows; required columns: ``price``, ``size``.
        n_levels: Number of top levels to return (by total_size).
    """
    if dp_df.empty or "price" not in dp_df.columns or "size" not in dp_df.columns:
        return ()

    df = dp_df[["price", "size"]].dropna()
    if df.empty:
        return ()

    df = df.copy()
    df["price"] = df["price"].astype(float)
    df["size"] = df["size"].astype(float)

    # Simple bin by rounding to nearest 0.05% of mid-price
    mid_price = df["price"].median()
    bin_width = mid_price * _CLUSTER_BIN_PCT if mid_price > 0 else 0.5
    df["bin"] = (df["price"] / bin_width).round() * bin_width

    grouped = (
        df.groupby("bin")
        .agg(total_size=("size", "sum"), n_prints=("size", "count"), price=("price", "median"))
        .reset_index(drop=True)
        .sort_values("total_size", ascending=False)
        .head(n_levels)
    )
    return tuple(
        DarkPoolLevel(
            price=float(row["price"]),
            total_size=float(row["total_size"]),
            n_prints=int(row["n_prints"]),
        )
        for _, row in grouped.iterrows()
    )


def compute_darkpool_features(
    dp_df: pd.DataFrame | None,
    spot: float,
    *,
    max_pain: float | None = None,
    n_levels: int = 5,
) -> DarkPoolFeatures:
    """Compute exploratory (Tier-C) dark-pool cluster levels.

    Args:
        dp_df: ``darkpool`` table rows for the day.  Required columns:
            ``price``, ``size``.  Prints are SPY tape (the capture daemon
            serves no SPX index dark-pool tape — SPY is the proxy).
        spot: Current SPX spot (used for max-pain drift computation).
        max_pain: Optional max-pain strike.  If supplied, drift = spot - max_pain.
        n_levels: Number of top cluster levels to surface.

    Returns:
        :class:`DarkPoolFeatures`.

    Notes:
        This feature is pre-registered as **EXPLORATORY (Tier-C)**.  No
        directional claims are made; the levels are a descriptive input for
        the paper protocol.

        The dark-pool prints are SPY tape (the capture daemon stores SPY dark
        pool because UW serves no SPX index dark-pool tape).  SPX-equivalent
        price mapping would require SPY x ~10; this is left to the consumer.
    """
    if dp_df is None or dp_df.empty:
        return _UNAVAILABLE_DP

    levels = _cluster_darkpool(dp_df, n_levels=n_levels)
    max_pain_drift: float | None = (spot - max_pain) if max_pain is not None else None

    note_parts: list[str] = [
        "exploratory (Tier-C): dark-pool prints are SPY tape (UW serves no SPX index "
        "dark-pool); SPX-equiv mapping: SPY price x ~10"
    ]
    if max_pain is None:
        note_parts.append("max_pain not supplied")

    return DarkPoolFeatures(
        levels=levels,
        max_pain=max_pain,
        max_pain_drift_pts=max_pain_drift,
        available=True,
        note="; ".join(note_parts),
    )


# ---------------------------------------------------------------------------
# Scorecard dataclass
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DailyForwardScorecard:
    """Daily forward scorecard for one SPX 0DTE session.

    This is a DESCRIPTIVE STATE object — no performance claim is embedded.
    Every feature carries an ``available`` flag; unavailable features are
    None / empty, never fabricated.

    Fields
    ------
    date : str
        ISO date string (YYYY-MM-DD) for the session.
    spot : float | None
        SPX spot at scorecard-generation time.
    flow : FlowFeatures
        PRIMARY (Tier-A) signed delta-notional flow features.
        ``available=False`` when no flow frame was supplied (the capture store
        does not yet include a per-interval flow table — use the UW adapter).
    gex : GexFeatures
        CONDITIONING (Tier-B) dealer gamma regime features from the ``gex`` table.
    charm : CharmFeatures
        CHARM (Tier-B-) net 0DTE charm x time-of-day.
        ``available=False`` until the capture daemon stores per-strike charm (CEX).
    darkpool : DarkPoolFeatures
        EXPLORATORY (Tier-C) dark-pool cluster levels (SPY tape).
    regime_badge : RegimeBadge | None
        Top-level regime badge propagated from ``gex.regime`` for quick access.
    availability : dict[str, bool]
        Per-feature availability flags for fast inspection.
    honesty_banner : str
        Permanent advisory text (always shown).
    """

    date: str
    spot: float | None
    flow: FlowFeatures
    gex: GexFeatures
    charm: CharmFeatures
    darkpool: DarkPoolFeatures
    regime_badge: RegimeBadge | None
    availability: dict[str, bool] = field(default_factory=dict)
    honesty_banner: str = (
        "FORWARD-ONLY SCORECARD — Dealer positioning is ESTIMATED from public data "
        "(OI-sign + side-tag assumptions; SpotGamma and UW assume opposite index call "
        "books). All features are descriptive state, not validated edge. No historical "
        "performance claim is made or implied. This scorecard is advisory input for the "
        "pre-registered paper protocol only (ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04 §13)."
    )


# ---------------------------------------------------------------------------
# Feature 5 — daily_forward_scorecard aggregator
# ---------------------------------------------------------------------------


def daily_forward_scorecard(
    date: str,
    *,
    gex_df: pd.DataFrame | None = None,
    flow_df: pd.DataFrame | None = None,
    dp_df: pd.DataFrame | None = None,
    charm_df: pd.DataFrame | None = None,
    spot: float | None = None,
    spot_series: pd.Series | None = None,
    history_gex_df: pd.DataFrame | None = None,
    max_pain: float | None = None,
    current_et_hour: int = 12,
    current_et_minute: int = 0,
    prior_spot: float | None = None,
    prior_flip_strike: float | None = None,
    flow_windows: tuple[int, ...] = (5, 10, 30),
    n_dp_levels: int = 5,
) -> DailyForwardScorecard:
    """Build the daily forward scorecard from available captured frames.

    Computes all registered Tier-F features (§13 of the pre-registration) from
    whichever frames are supplied.  Features whose input frames are absent are
    marked unavailable and their scorecard fields are null — nothing is fabricated.

    Args:
        date: ISO date string (YYYY-MM-DD) identifying the session.
        gex_df: ``gex`` capture table rows for the front expiry (or all expiries).
        flow_df: Per-minute flow frame (not in capture store — provide via
            :func:`greek_flow_from_uw` or synthetic in tests).
        dp_df: ``darkpool`` capture table rows for the session.
        charm_df: Optional frame with ``strike`` and ``charm`` columns.  Currently
            unavailable from the capture store (see :func:`compute_charm_features`).
        spot: Current SPX spot.  If None and ``gex_df`` is provided, the scorecard
            records None.
        spot_series: Time-indexed Series of spot prices for flow divergence detection.
        history_gex_df: Multi-day GEX history for percentile computation.
        max_pain: Max-pain strike (exploratory, Tier-C).
        current_et_hour: ET hour at scorecard generation time.
        current_et_minute: ET minute at scorecard generation time.
        prior_spot: Spot from the previous snapshot (for gamma-flip cross detection).
        prior_flip_strike: Flip strike from the prior scorecard (for cross detection).
        flow_windows: Rolling window sizes in minutes for flow features.
        n_dp_levels: Number of dark-pool cluster levels to surface.

    Returns:
        :class:`DailyForwardScorecard` with per-feature availability flags.

    Raises:
        ValueError: if any supplied frame is missing required columns.
    """
    # --- flow ---
    if flow_df is not None and not flow_df.empty:
        flow_features = compute_flow_features(
            flow_df,
            price_series=spot_series,
            windows=flow_windows,
        )
    else:
        flow_features = _UNAVAILABLE_FLOW

    # --- gex ---
    if gex_df is not None and not gex_df.empty and spot is not None:
        gex_features = compute_gex_features(
            gex_df,
            spot,
            history_gex_df=history_gex_df,
            prior_spot=prior_spot,
            prior_flip_strike=prior_flip_strike,
        )
    elif gex_df is not None and not gex_df.empty and spot is None:
        gex_features = GexFeatures(
            net_front_gex=None,
            net_front_gex_sign=None,
            flip_strike=None,
            flip_distance_pts=None,
            regime=None,
            percentile=None,
            percentile_note="unavailable: spot price not supplied",
            history_days=0,
            available=False,
        )
    else:
        gex_features = _UNAVAILABLE_GEX

    # --- charm ---
    charm_features = compute_charm_features(charm_df, current_et_hour, current_et_minute)

    # --- dark pool ---
    if dp_df is not None and not dp_df.empty and spot is not None:
        dp_features = compute_darkpool_features(
            dp_df, spot, max_pain=max_pain, n_levels=n_dp_levels
        )
    else:
        dp_features = DarkPoolFeatures(
            levels=(),
            max_pain=max_pain,
            max_pain_drift_pts=None,
            available=dp_df is not None and not dp_df.empty,
            note="unavailable: no darkpool data or spot not supplied",
        )

    regime_badge = gex_features.regime if gex_features.available else None

    availability = {
        "flow": flow_features.available,
        "gex": gex_features.available,
        "charm": charm_features.available,
        "darkpool": dp_features.available,
    }

    return DailyForwardScorecard(
        date=date,
        spot=spot,
        flow=flow_features,
        gex=gex_features,
        charm=charm_features,
        darkpool=dp_features,
        regime_badge=regime_badge,
        availability=availability,
    )


# ---------------------------------------------------------------------------
# Feature 6 — UW live adapter
# ---------------------------------------------------------------------------


def greek_flow_from_uw(
    ticker: str = "SPX",
    *,
    client: object | None = None,
) -> pd.DataFrame:
    """Fetch per-minute directionalized delta flow from UW and normalise to the flow-frame schema.

    This adapter pulls ``/stock/{ticker}/greek-flow`` (a pre-aggregated HIRO-equivalent)
    and normalises the response to the flow frame schema expected by
    :func:`compute_flow_features`:

        timestamp, side_sign, delta, size, spot, [is_0dte], [right]

    The UW greek-flow endpoint provides per-minute aggregated buckets with
    directionalized delta/vega flow.  Side sign is inferred from the bucket's
    net flow direction (ask-side positive, bid-side negative; mid is excluded).

    Args:
        ticker: Underlying ticker (default ``"SPX"``).
        client: Optional pre-built ``UwClient`` instance (for testing with a
            mock).  If None, a fresh client is constructed using
            ``resolve_uw_token`` (lazy import of ``optionsr.data.uw``).

    Returns:
        DataFrame with columns ``timestamp``, ``side_sign``, ``delta``, ``size``,
        ``spot``, ``is_0dte``.  Empty DataFrame if the endpoint returns no rows.

    Raises:
        UwAuthError: if no UW token is available (from ``resolve_uw_token``).
        RuntimeError: if the endpoint returns an unexpected shape.
        httpx.HTTPStatusError: on HTTP errors from the UW API.

    Notes:
        - This function is NOT exercised by any test that requires a live token.
          Pass a mock ``client`` for unit testing.
        - Import of ``optionsr.data.uw`` is lazy (inside the function body) to
          keep this module importable without the full optionsr.data stack.
        - The capture store does not include a per-interval flow table; this adapter
          is the live path.  For historical simulation use synthetic frames.
    """
    # Lazy import — keeps this module importable without the full data stack
    import httpx

    from optionsr.data.uw import UwAuthError, resolve_uw_token  # noqa: F401

    uw_base = "https://api.unusualwhales.com"
    endpoint = f"/api/stock/{ticker}/greek-flow"

    if client is not None:
        # Use the provided client (for testing / dependency injection)
        raw = _invoke_client(client, endpoint)
    else:
        token = resolve_uw_token()  # raises UwAuthError if missing
        with httpx.Client(base_url=uw_base, timeout=30.0, follow_redirects=True) as http:
            resp = http.get(endpoint, headers={"Authorization": f"Bearer {token}"})
        resp.raise_for_status()
        raw = resp.json()

    data = raw.get("data", [])
    if not data:
        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])

    rows: list[dict] = []
    for record in data:
        # UW greek-flow fields (documented endpoint, live-probed 2026-06-04):
        # ``net_delta`` (net directionalized delta flow for the minute bucket),
        # ``ask_volume``, ``bid_volume`` (for side-sign inference),
        # ``avg_delta`` (per-contract delta), ``total_size`` (contracts),
        # ``avg_price`` or ``spot`` (underlying price), ``date``/``time``/``timestamp``.
        ts_raw = record.get("timestamp") or record.get("date")
        if ts_raw is None:
            continue

        net_delta = _safe_float(record.get("net_delta"))
        ask_vol = _safe_float(record.get("ask_volume")) or 0.0
        bid_vol = _safe_float(record.get("bid_volume")) or 0.0
        avg_delta = _safe_float(record.get("avg_delta"))
        total_size = _safe_float(record.get("total_size")) or 0.0
        spot_val = _safe_float(record.get("spot") or record.get("avg_price"))
        is_0dte = bool(record.get("is_zero_dte") or record.get("is_0dte") or False)

        # Infer side_sign from ask vs bid volume dominance
        if ask_vol > bid_vol:
            side_sign = 1.0
        elif bid_vol > ask_vol:
            side_sign = -1.0
        else:
            side_sign = 0.0  # mid / balanced

        # Use net_delta directly if per-contract delta is unavailable
        delta = avg_delta if avg_delta is not None else (net_delta or 0.0)
        size = total_size if total_size > 0 else 1.0
        spot_use = spot_val if spot_val is not None else float("nan")

        rows.append(
            {
                "timestamp": pd.Timestamp(ts_raw),
                "side_sign": side_sign,
                "delta": delta,
                "size": size,
                "spot": spot_use,
                "is_0dte": is_0dte,
            }
        )

    if not rows:
        return pd.DataFrame(columns=["timestamp", "side_sign", "delta", "size", "spot", "is_0dte"])

    return pd.DataFrame(rows).sort_values("timestamp").reset_index(drop=True)


def _invoke_client(client: object, endpoint: str) -> dict:
    """Invoke a mock or real UwClient-like object.

    Supports objects with a ``fetch(endpoint)`` method or a ``get(endpoint)`` method.
    """
    if hasattr(client, "fetch"):
        return client.fetch(endpoint)  # type: ignore[union-attr]
    if hasattr(client, "get"):
        return client.get(endpoint)  # type: ignore[union-attr]
    raise TypeError(f"client must have .fetch() or .get(); got {type(client)}")


def _safe_float(v: object) -> float | None:
    """Convert a value to float, returning None on failure."""
    try:
        return float(v)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
