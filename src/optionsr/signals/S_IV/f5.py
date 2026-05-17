"""f5 — ``smirk`` — strike-level put-25Δ IV minus call-25Δ IV.

Manual references:
    * §12 row f5: ``/strikes putMidIv(Δ-25) - callMidIv(Δ+25)``.
    * Appendix E ``/strikes``: ``callMidIv``, ``putMidIv``, ``delta``,
      ``putDelta`` (per-strike).
    * Card: ``feature_registry/cards/f5.yaml``.

Pitfall mapping (§13):
    * #1 (never IV alone)   APPLIES.
    * #7 (never mix horizons) APPLIES — function takes a single strikes
      payload, which is implicitly one tenor; mixing requires multiple
      calls and is the caller's concern.

Method (see ORATS docs + Appendix E):
    ORATS ``/strikes`` returns one row per (expiry, strike) for a given
    ticker / tradeDate.  Each row carries:

      * ``callDelta``  in roughly (0, 1)  (positive)
      * ``putDelta``   in roughly (-1, 0) (negative)
      * ``callMidIv``  / ``putMidIv``

    The 25Δ call strike has ``callDelta ≈ 0.25``; the 25Δ put strike has
    ``putDelta ≈ -0.25``.  We pick the rows nearest those deltas
    (interpolation refinement is deferred to a follow-up indicator
    proposal per §4 — out of scope for this PR).

Input:
    strikes_payload: An ORATS ``/strikes`` response dict.  Must contain
        ``data`` — a list of per-(expiry, strike) row dicts.
    target_dte: The target days-to-expiry tenor to filter on.  Default
      30 (matches f3/f4 30d tenor — important for §13 #7 compliance).
    dte_tolerance: ± window around target_dte for tenor-matching.  Default
      7 days.

Output:
    ``float`` — ``putMidIv@25put - callMidIv@25call``, raw decimal IV.
    NaN if no strikes match the tenor window.

Design note (why we filter by DTE before strike):
    The smirk is *tenor-specific* — the 30-day smirk and the 90-day
    smirk carry different information (front-of-curve vs back).  Mixing
    tenors silently is exactly pitfall #7.  We filter to ``target_dte ±
    tolerance`` first, then pick nearest-delta within that subset.
"""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any

import pandas as pd

from optionsr.signals.S_IV._common import extract_rows

__all__ = ["compute"]

TARGET_CALL_DELTA = 0.25
TARGET_PUT_DELTA = -0.25
DEFAULT_TARGET_DTE = 30
DEFAULT_DTE_TOLERANCE = 7


def _parse_dte(row: dict[str, Any], trade_date: str | None) -> float | None:
    """Compute days-to-expiry from ``row['expirDate']`` and a trade date.

    Tolerant of multiple ORATS date formats (``YYYY-MM-DD`` or
    ``YYYY-MM-DDTHH:MM:SS``).  Returns None when either side is missing.
    """
    expir = row.get("expirDate")
    if expir is None:
        return None
    if trade_date is None:
        return None
    try:
        if "T" in expir:
            expir = expir.split("T", 1)[0]
        d_expir = datetime.strptime(expir, "%Y-%m-%d").date()
        d_trade = datetime.strptime(trade_date, "%Y-%m-%d").date()
        return float((d_expir - d_trade).days)
    except (ValueError, AttributeError):
        return None


def compute(
    strikes_payload: dict[str, Any],
    *,
    trade_date: str | None = None,
    target_dte: int = DEFAULT_TARGET_DTE,
    dte_tolerance: int = DEFAULT_DTE_TOLERANCE,
) -> float:
    """Return ``putMidIv@-25Δ - callMidIv@+25Δ`` at the target tenor.

    Args:
        strikes_payload: ORATS ``/strikes`` response.
        trade_date: ``YYYY-MM-DD`` — the trade date the payload was pulled
            for.  Used to compute DTE per row.  If None, the function
            takes ``tradeDate`` from the first row.
        target_dte: Target days-to-expiry (default 30).
        dte_tolerance: ± window (default 7).

    Returns:
        ``float`` — the smirk, or NaN if no qualifying strikes exist.
    """
    rows = extract_rows(strikes_payload)
    if not rows:
        return math.nan

    # If trade_date not given, infer from the first row.
    if trade_date is None:
        trade_date = rows[0].get("tradeDate")
        if isinstance(trade_date, str) and "T" in trade_date:
            trade_date = trade_date.split("T", 1)[0]

    df = pd.DataFrame(rows)
    # Numeric coercion — ORATS sometimes returns strings.
    for col in ("callDelta", "putDelta", "callMidIv", "putMidIv"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # Compute DTE per row.
    df["_dte"] = df.apply(lambda r: _parse_dte(dict(r), trade_date), axis=1)
    df = df.dropna(subset=["_dte"])
    if df.empty:
        return math.nan

    mask = (df["_dte"] - target_dte).abs() <= dte_tolerance
    df = df.loc[mask]
    if df.empty:
        return math.nan

    # Nearest-delta selection — separate call vs put rows.
    calls = df.dropna(subset=["callDelta", "callMidIv"])
    puts = df.dropna(subset=["putDelta", "putMidIv"])
    if calls.empty or puts.empty:
        return math.nan

    call_row = calls.iloc[(calls["callDelta"] - TARGET_CALL_DELTA).abs().argsort()[:1]]
    put_row = puts.iloc[(puts["putDelta"] - TARGET_PUT_DELTA).abs().argsort()[:1]]

    call_iv = float(call_row["callMidIv"].iloc[0])
    put_iv = float(put_row["putMidIv"].iloc[0])
    return put_iv - call_iv
