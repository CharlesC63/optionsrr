"""S-FLOW feature aggregator (Manual §12 f8, f9) + per-ticker writer wire-up.

This module:

  * Re-exports each feature's ``compute`` under a friendly name so
    callers can write::

        from optionsr.signals.S_FLOW.features import aggressive_flow, vwks

  * Provides ``compute_and_write_*`` convenience helpers that pipe the
    scalar result through :func:`optionsr.io.per_ticker_writer.write_per_ticker`.
    The pure ``compute`` functions stay side-effect-free for use in
    backtesting; the writer-attached variants are what the live signal
    loop calls in Phase 8.

PR-E note: S_FLOW is the first sleeve to wire ``compute_and_write_*``,
which exercises the per-ticker Parquet writer's real code path.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

from optionsr.io.per_ticker_writer import write_per_ticker
from optionsr.signals.S_FLOW._common import DEFAULT_LOOKBACK
from optionsr.signals.S_FLOW.f8 import compute as aggressive_flow
from optionsr.signals.S_FLOW.f9 import compute as vwks

__all__ = [
    "aggressive_flow",
    "vwks",
    "compute_and_write_aggressive_flow",
    "compute_and_write_vwks",
]

_SLEEVE = "S_FLOW"


def compute_and_write_aggressive_flow(
    payload: dict[str, Any],
    *,
    ticker: str,
    as_of: dt.datetime,
    root: Path,
    lookback: dt.timedelta = DEFAULT_LOOKBACK,
) -> tuple[float, Path]:
    """Run :func:`aggressive_flow` then persist via ``write_per_ticker``.

    Returns ``(value, path)`` so callers can both log the scalar and
    locate the file on disk.  Keeps ``aggressive_flow`` itself pure -
    backtests should call that directly; the writer-attached variant
    is the live-loop convenience.
    """
    value = aggressive_flow(payload, ticker=ticker, as_of=as_of, lookback=lookback)
    path = write_per_ticker(
        sleeve=_SLEEVE,
        feature="f8",
        ticker=ticker,
        as_of=as_of,
        value=value,
        root=root,
    )
    return value, path


def compute_and_write_vwks(
    alerts_payload: dict[str, Any],
    spot_payload: dict[str, Any],
    *,
    ticker: str,
    as_of: dt.datetime,
    root: Path,
    lookback: dt.timedelta = DEFAULT_LOOKBACK,
) -> tuple[float, Path]:
    """Run :func:`vwks` then persist via ``write_per_ticker``.

    Same pure/writer separation as
    :func:`compute_and_write_aggressive_flow`.
    """
    value = vwks(
        alerts_payload,
        spot_payload,
        ticker=ticker,
        as_of=as_of,
        lookback=lookback,
    )
    path = write_per_ticker(
        sleeve=_SLEEVE,
        feature="f9",
        ticker=ticker,
        as_of=as_of,
        value=value,
        root=root,
    )
    return value, path
