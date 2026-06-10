"""Daily-bars seam for system score functions (PR-SYS-CORE-042).

System scores are computed from the indicator layer on Massive daily bars, so
they need SPLIT-ADJUSTED prices (every consumer that compares prices across
time does — see ``optionsr/data/adjusted.py``; raw contemporaneous bars are
the option sims' concern, not the score layer's). This module wraps the
current canonical read path — ``optionsr.data.adjusted.load_adjusted_ohlcv``
over the ``strategy_005`` Massive panel loader's monthly-partition cache
(``data/cache/massive/``) — behind one small helper so the system PRs are
insulated from the PR-UNIVERSE-EXPAND-038 lake-reader migration: when 038
lands, only this module changes.

Score computation is lake-only and causal: the wrapped loader is pinned to a
no-network S3 client, so a cache miss — partial (absent partitions render as
NaN and drop on a missing close) or total (the panel loader's empty-result
raise) — yields an EMPTY frame, never a vendor fetch. The one exception that
propagates out of this helper is ``UnregisteredSplitError`` — a data-integrity
alarm (a split-band move missing from ``config/corporate_actions.yaml``), not
a cache miss. Note the campaign runner's loader seam contains score-fn
exceptions into honest blocked results (no loop crash), so that alarm is loud
in tests and the operator smoke, not on the autonomous hot path.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from pathlib import Path
from typing import Any

__all__ = ["BAR_COLUMNS", "load_daily_bars"]

# The fixed frame contract score functions consume. trade_date is a
# ``datetime.date``; prices are split-adjusted floats.
BAR_COLUMNS: tuple[str, ...] = ("trade_date", "open", "high", "low", "close", "volume")

_DEFAULT_CACHE_DIR = Path("data/cache/massive")


class _CacheOnlyMissError(Exception):
    """Shaped like botocore's NoSuchKey so the loader treats it as partition-absent."""

    def __init__(self) -> None:
        super().__init__("NoSuchKey: score functions are lake-only (no vendor calls)")
        self.response: dict[str, Any] = {"Error": {"Code": "NoSuchKey"}}


class _NoNetworkS3Client:
    def get_object(self, **_kwargs: Any) -> Any:
        raise _CacheOnlyMissError()


def _no_network_client_factory() -> _NoNetworkS3Client:
    return _NoNetworkS3Client()


def _empty_bars() -> Any:
    import pandas as pd

    return pd.DataFrame({col: [] for col in BAR_COLUMNS})


def _default_panel_loader(cache_dir: Path) -> Callable[..., Any]:
    from optionsr.data.adjusted import load_adjusted_ohlcv
    from optionsr.strategies.strategy_005_vrp_ic_index.massive_loader import MassiveLoadError

    def _load(tickers: list[str], *, start: dt.date, end: dt.date) -> Any:
        try:
            return load_adjusted_ohlcv(
                tickers,
                start=start,
                end=end,
                cache_dir=cache_dir,
                client_factory=_no_network_client_factory,
            )
        except MassiveLoadError:
            # TOTAL cache miss (no partition returned any rows): still just a
            # cache miss under the seam contract -> empty frame, no network.
            # UnregisteredSplitError is NOT caught: integrity alarms propagate.
            return None

    return _load


def load_daily_bars(
    ticker: str,
    start: dt.date,
    end: dt.date,
    *,
    cache_dir: Path = _DEFAULT_CACHE_DIR,
    panel_loader: Callable[..., Any] | None = None,
) -> Any:
    """Split-adjusted daily OHLCV for ONE ticker, cache-only.

    Returns a frame with exactly :data:`BAR_COLUMNS` — ``trade_date``
    (``datetime.date``, ascending), ``open/high/low/close/volume`` (float) —
    or an EMPTY frame with those columns when the cache has no rows for the
    window (missing partitions render as NaN upstream and are dropped on a
    missing close). ``panel_loader`` is the hermetic-test seam: a fake with
    the panel loader's ``(tickers, *, start, end) -> (trade_date, ticker)``
    MultiIndex shape replaces the production path in CI.
    """
    import pandas as pd

    loader = panel_loader or _default_panel_loader(cache_dir)
    panel = loader([ticker], start=start, end=end)
    if panel is None or len(panel) == 0:
        return _empty_bars()
    try:
        # The panel loader uppercases its ticker index; match it so a
        # lower-case caller cannot silently read an empty frame.
        frame = panel.xs(ticker.upper(), level="ticker")
    except KeyError:
        return _empty_bars()
    frame = frame.dropna(subset=["close"])
    if len(frame) == 0:
        return _empty_bars()
    frame = frame.sort_index()
    return pd.DataFrame(
        {
            "trade_date": [pd.Timestamp(d).date() for d in frame.index],
            "open": frame["open"].astype(float).to_numpy(),
            "high": frame["high"].astype(float).to_numpy(),
            "low": frame["low"].astype(float).to_numpy(),
            "close": frame["close"].astype(float).to_numpy(),
            "volume": frame["volume"].astype(float).to_numpy(),
        }
    )
