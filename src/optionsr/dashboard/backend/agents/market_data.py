"""Market-data agent: Massive canonical bars + ORATS IV metrics, cache-only.

Hard rule (PR-DASH-01 / LOCK-034 D7): the dashboard is read-only against the
local lake caches. A cache miss renders as "no data" — NEVER a vendor call.
Two mechanisms enforce that here:

1. Bars go through the existing read-through loaders
   (``optionsr.data.adjusted.load_adjusted_ohlcv`` over the
   ``data/cache/massive`` monthly partitions) with a **no-network client
   factory** injected: the stub's ``get_object`` raises an exception whose
   message and ``response`` carry ``NoSuchKey``, which both loaders already
   treat as partition-absent (NaN rows), exactly like the cache-only pattern
   in ``scripts/sleeve_A`` — upgraded so misses degrade instead of raising.
2. IV metrics are read **directly from parquet** out of the strategy_005
   per-day ORATS cores cache (``data/cache/orats/hist-eod-cores``). The
   existing ``load_orats_panel`` loader is deliberately NOT used: it shells
   out to the ORATS CLI on any cache miss and has no offline flag.

Watchlist tickers absent from the 23-ticker monthly cache fall back to the
local LOCK-033-staging lake (``data/cache/massive_lake/historical``,
134 tickers, raw day_aggs) — still local parquet, still no network.
"""

from __future__ import annotations

import datetime as dt
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.dashboard.models.cards import IvCard
from optionsr.data.adjusted import (
    MassiveLoadError,
    UnregisteredSplitError,
    load_adjusted_ohlcv,
    load_massive_panel,
)

logger = logging.getLogger(__name__)

OHLCV_COLUMNS = ["open", "high", "low", "close", "volume"]

#: Trailing sessions used for the min-max IV rank.
IV_RANK_LOOKBACK = 252


class CacheOnlyMissError(Exception):
    """Raised by the no-network stub client on any S3 access attempt.

    The message contains ``NoSuchKey`` and ``response`` mirrors the botocore
    error shape, so ``massive_loader._is_not_found`` and
    ``orats_lake._read_partition_s3`` both classify it as partition-absent
    (graceful "no data") instead of an error.
    """

    def __init__(self) -> None:
        super().__init__("NoSuchKey: dashboard is cache-only (LOCK-034 D7) — no vendor calls")
        self.response: dict[str, Any] = {"Error": {"Code": "NoSuchKey"}}


class _NoNetworkS3Client:
    def get_object(self, **_kwargs: Any) -> Any:
        raise CacheOnlyMissError()


def no_network_client_factory() -> _NoNetworkS3Client:
    """Zero-arg ``client_factory`` for the lake loaders: cache-only, ever."""
    return _NoNetworkS3Client()


@dataclass(frozen=True)
class BarHistory:
    """Daily OHLCV history for one ticker, ready for the indicator layer."""

    ticker: str
    frame: pd.DataFrame  # columns open/high/low/close/volume, DatetimeIndex
    source: str  # "massive:adjusted" | "massive:raw" | "massive_lake:raw"

    @property
    def last_bar(self) -> dt.date:
        return self.frame.index[-1].date()

    @property
    def last_close(self) -> float:
        return float(self.frame["close"].iloc[-1])


def _panel_to_frames(panel: pd.DataFrame, source: str) -> dict[str, BarHistory]:
    out: dict[str, BarHistory] = {}
    for ticker in panel.index.get_level_values("ticker").unique():
        frame = panel.xs(ticker, level="ticker")[OHLCV_COLUMNS].dropna(subset=["close"])
        if frame.empty:
            continue
        frame = frame.copy()
        frame.index = pd.DatetimeIndex(frame.index)
        out[str(ticker)] = BarHistory(ticker=str(ticker), frame=frame, source=source)
    return out


def _load_panel_tickers(
    tickers: list[str], *, start: dt.date, end: dt.date, cache_dir: Path
) -> dict[str, BarHistory]:
    """Load the monthly-partition cache via the canonical loaders, cache-only."""
    if not tickers:
        return {}
    common: dict[str, Any] = {
        "start": start,
        "end": end,
        "cache_dir": cache_dir,
        "client_factory": no_network_client_factory,
    }
    try:
        panel = load_adjusted_ohlcv(tickers, **common)
        return _panel_to_frames(panel, "massive:adjusted")
    except UnregisteredSplitError as exc:
        # An unregistered split would silently corrupt back-adjustment; fall
        # back to RAW bars and label the source so the operator can see it.
        logger.warning("unregistered split detected; serving raw bars: %s", exc)
    except MassiveLoadError:
        return {}
    except Exception:
        # E.g. one corrupt partition raising SchemaValidationError must not
        # brick the whole universe — callers fall through to the lake reader.
        logger.exception("adjusted panel load failed; trying raw bars")
    try:
        panel = load_massive_panel(tickers, **common)
        return _panel_to_frames(panel, "massive:raw")
    except MassiveLoadError:
        return {}
    except Exception:
        logger.exception("raw panel load failed; tickers fall back to the lake reader")
        return {}


def _load_massive_lake_frame(
    ticker: str, *, start: dt.date, end: dt.date, lake_root: Path
) -> pd.DataFrame | None:
    """Direct parquet read of the LOCK-033-staging day_aggs lake (local only)."""
    base = lake_root / ticker / "day_aggs"
    if not base.is_dir():
        return None
    parts: list[pd.DataFrame] = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        path = (
            base
            / f"yyyy={year:04d}"
            / f"mm={month:02d}"
            / f"{ticker}_day_aggs_{year:04d}-{month:02d}.parquet"
        )
        if path.exists():
            parts.append(pd.read_parquet(path))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    if not parts:
        return None
    df = pd.concat(parts, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df = df[(df["date"] >= pd.Timestamp(start)) & (df["date"] <= pd.Timestamp(end))]
    if df.empty:
        return None
    df = df.sort_values("date").set_index("date")
    frame = df[["open", "high", "low", "close", "volume"]].astype(float)
    frame.index.name = None
    return frame


def load_bar_histories(
    tickers: list[str], *, start: dt.date, end: dt.date, cache_root: Path
) -> dict[str, BarHistory]:
    """Daily bars for every ticker with local coverage; absentees are omitted.

    Primary source: the canonical monthly cache (``{cache_root}/massive``,
    split-adjusted). Fallback for tickers not present there: the local
    massive_lake staging parquets (raw bars). Tickers in neither render as
    "no data" upstream.
    """
    massive_dir = cache_root / "massive"
    lake_root = cache_root / "massive_lake" / "historical"
    cached = [t for t in tickers if (massive_dir / "equities" / t).is_dir()]
    histories = _load_panel_tickers(cached, start=start, end=end, cache_dir=massive_dir)
    for ticker in tickers:
        if ticker in histories:
            continue
        frame = _load_massive_lake_frame(ticker, start=start, end=end, lake_root=lake_root)
        if frame is not None and not frame.empty:
            histories[ticker] = BarHistory(ticker=ticker, frame=frame, source="massive_lake:raw")
    return histories


# EOD data: per (root, ticker) the metrics only change when a new daily file
# lands (or the latest file is re-pulled in place), so stamp the memo with the
# newest filename + its mtime.
_IV_CACHE: dict[tuple[str, str], tuple[tuple[str, int], IvCard]] = {}


def _latest_stamp(path: Path) -> tuple[str, int]:
    try:
        mtime_ns = path.stat().st_mtime_ns
    except OSError:
        mtime_ns = 0
    return (path.name, mtime_ns)


def _read_iv_history(files: list[Path]) -> pd.Series:
    rows: list[tuple[str, float]] = []
    for path in files:
        try:
            df = pd.read_parquet(path, columns=["iv30d"])
        except Exception:
            continue
        if df.empty or pd.isna(df["iv30d"].iloc[0]):
            continue
        rows.append((path.stem, float(df["iv30d"].iloc[0])))
    if not rows:
        return pd.Series(dtype=float)
    return pd.Series({d: v for d, v in rows}).sort_index()


def load_iv_metrics(
    tickers: list[str], *, cores_root: Path, lookback: int = IV_RANK_LOOKBACK
) -> dict[str, IvCard]:
    """IV-rank / IV-percentile per ticker from the local ORATS cores cache.

    ``ivPctile1y`` is the vendor 1y IV percentile (0-100) from the latest
    cached day; ``iv_rank_1y`` is the classic min-max rank of ``iv30d`` over
    the trailing ``lookback`` cached sessions. Values stay in vendor percent
    units (the per-day cores cache stores raw vendor scale).
    """
    out: dict[str, IvCard] = {}
    for ticker in tickers:
        tdir = cores_root / ticker
        files = sorted(tdir.glob("*.parquet")) if tdir.is_dir() else []
        if not files:
            continue
        cache_key = (str(cores_root), ticker)
        stamp = _latest_stamp(files[-1])
        memo = _IV_CACHE.get(cache_key)
        if memo is not None and memo[0] == stamp:
            out[ticker] = memo[1]
            continue
        try:
            latest = pd.read_parquet(files[-1], columns=["iv30d", "ivPctile1y"])
        except Exception:
            logger.warning("unreadable cores parquet for %s: %s", ticker, files[-1])
            continue
        if latest.empty:
            continue
        iv30d = latest["iv30d"].iloc[0]
        pctile = latest["ivPctile1y"].iloc[0]
        history = _read_iv_history(files[-lookback:])
        rank: float | None = None
        if len(history) >= 20 and not pd.isna(iv30d):
            lo, hi = float(history.min()), float(history.max())
            if hi > lo:
                rank = round(100.0 * (float(iv30d) - lo) / (hi - lo), 1)
        card = IvCard(
            asof=dt.date.fromisoformat(files[-1].stem),
            iv30d=None if pd.isna(iv30d) else float(iv30d),
            iv_pctile_1y=None if pd.isna(pctile) else float(pctile),
            iv_rank_1y=rank,
        )
        _IV_CACHE[cache_key] = (stamp, card)
        out[ticker] = card
    return out
