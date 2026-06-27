"""EOD Regime Feature Surface — orchestration + atomic writer (LOCK-046, Role 2).

This module is the ``agents``-layer producer of the EOD regime feature surface.
It reads raw index closes from the Massive indices lake, computes the four
:mod:`optionsr.indicators.regime_axes` readings, stamps deterministic calendar
context from :mod:`optionsr.data.regime_calendar`, optionally embeds a
read-through copy of the LOCK-006 classifier label (Q1 = composite), and
serializes the resulting :class:`~optionsr.contracts.RegimeSnapshot` to
``optionsr_logs/runtime/regime-state.json``.

It runs **parallel** to the LOCK-006 ``agents/regime.py`` HMM+LightGBM
classifier, never downstream of it. The classifier remains the sole authority
for the discrete regime label; any label copied into the snapshot is a
convenience read-through.

The lake reader (``data/massive_indices_lake.load_indices_raw``) is injected via
the ``loader`` parameter so the surface is unit-testable on a synthetic panel
with no S3/network dependency. The classifier is likewise an optional injected
callable, decoupling this producer from the heavy ``agents/regime.py`` import
surface.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from optionsr.contracts import RegimeFeatures, RegimeSnapshot, RegimeState
from optionsr.data.regime_calendar import build_calendar
from optionsr.indicators import regime_axes
from optionsr.ingest.massive_indices.paths import safe_symbol

__all__ = ["DEFAULT_SYMBOLS", "build_snapshot", "write_snapshot"]

#: Index symbols the EOD surface consumes. ^VIX6M/^VVIX are loaded for
#: forward-compat (reserved by the v1 composite) but not required for any axis.
DEFAULT_SYMBOLS: tuple[str, ...] = (
    "^SPX",
    "^NDX",
    "^RUT",
    "^VIX9D",
    "^VIX",
    "^VIX3M",
    "^VIX6M",
    "^VVIX",
    "^SKEW",
)

#: Calendar-day lookback for the read window. >= 252 trading days (~365 calendar
#: days) so the ^SKEW 1-year percentile and the daily-return axes have history.
_DEFAULT_LOOKBACK_DAYS = 420

#: Runtime artifact filename (Q3 ratification).
_ARTIFACT_NAME = "regime-state.json"

LoaderFn = Callable[..., pd.DataFrame]
ClassifierFn = Callable[[], RegimeState | None]


def _close_by_symbol(panel: pd.DataFrame) -> dict[str, pd.Series]:
    """Slice the ``(trade_date, ticker)`` panel into per-symbol close series.

    Returns a dict keyed by the canonical symbol (e.g. ``"^SPX"``); a symbol
    absent from the panel maps to an empty float series.
    """
    closes: dict[str, pd.Series] = {}
    present: set[str] = set(panel.index.get_level_values("ticker")) if not panel.empty else set()
    for symbol in DEFAULT_SYMBOLS:
        key = safe_symbol(symbol)
        if key in present:
            sub = panel.xs(key, level="ticker").sort_index()
            closes[symbol] = pd.to_numeric(sub["close"], errors="coerce")
        else:
            closes[symbol] = pd.Series(dtype=float)
    return closes


def build_snapshot(
    as_of: date,
    *,
    loader: LoaderFn | None = None,
    classifier: ClassifierFn | None = None,
    lookback_days: int = _DEFAULT_LOOKBACK_DAYS,
) -> RegimeSnapshot:
    """Compute the EOD :class:`RegimeSnapshot` for ``as_of``.

    Args:
        as_of: EOD trade date the surface is computed for.
        loader: Lake reader with the ``load_indices_raw`` signature
            ``(symbols, start, end, **kwargs) -> DataFrame``. Injected for tests.
            When ``None`` (default), the real ``data.massive_indices_lake``
            reader is imported lazily on first use, so merely importing this
            module does not pull the lake (and its boto3/ingest deps) into
            ``sys.modules``.
        classifier: Optional zero-arg callable returning the latest
            ``RegimeState`` (or ``None``). When provided and non-``None``, its
            label/distribution are read-through into the snapshot (Q1 composite).
            Sole authority remains ``agents/regime.py``.
        lookback_days: Calendar-day read window ending on ``as_of``.

    Returns:
        A fully-populated ``RegimeSnapshot`` (not yet written to disk).
    """
    if loader is None:
        from optionsr.data.massive_indices_lake import load_indices_raw as _default_loader

        loader = _default_loader

    start = as_of - timedelta(days=lookback_days)
    panel = loader(list(DEFAULT_SYMBOLS), start, as_of)
    closes = _close_by_symbol(panel)

    features = RegimeFeatures(
        trend=regime_axes.trend(closes["^SPX"], closes["^NDX"], closes["^RUT"]),
        vol=regime_axes.vol(
            closes["^VIX"],
            closes["^SPX"],
            vix9d_close=closes["^VIX9D"],
            vix3m_close=closes["^VIX3M"],
        ),
        skew=regime_axes.skew(closes["^SKEW"]),
        gamma=regime_axes.gamma(),
    )
    calendar = build_calendar(as_of)

    state = classifier() if classifier is not None else None

    return RegimeSnapshot(
        as_of=datetime.now(UTC),
        features=features,
        calendar=calendar,
        classifier_label=state.regime_label if state is not None else None,
        classifier_distribution=dict(state.probabilities) if state is not None else None,
    )


def write_snapshot(
    snapshot: RegimeSnapshot,
    *,
    runtime_dir: Path = Path("optionsr_logs/runtime"),
) -> Path:
    """Atomically serialize ``snapshot`` to ``{runtime_dir}/regime-state.json``.

    Writes ``model_dump_json(indent=2)`` to a temp file in ``runtime_dir`` then
    ``os.replace``-renames it onto the target (atomic on POSIX). Creates
    ``runtime_dir`` with ``parents=True, exist_ok=True``. Returns the written path.
    """
    runtime_dir.mkdir(parents=True, exist_ok=True)
    target = runtime_dir / _ARTIFACT_NAME
    payload = snapshot.model_dump_json(indent=2)

    fd, tmp_name = tempfile.mkstemp(dir=runtime_dir, prefix=".regime-state.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.write("\n")
        os.replace(tmp_name, target)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target
