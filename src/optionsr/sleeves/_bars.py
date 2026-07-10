"""Daily-bars seam for system score functions (PR-SYS-CORE-042, repointed B-2b).

System scores are computed from the indicator layer on Massive daily bars, so
they need SPLIT-ADJUSTED prices (every consumer that compares prices across
time does; raw contemporaneous bars are the option sims' concern, not the
score layer's). This module wraps the canonical read path —
``optionsr.data.massive_bars_lake.load_adjusted_bars`` over the LOCK-045
by-ticker lake (``massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet``, local
mirror ``data/cache/massive_bars/``) — behind one small helper. This IS the
lake-reader migration the original module header reserved for itself ("when
038 lands, only this module changes"): the prior path went through
``optionsr.data.adjusted`` over the retired ``strategy_005`` monthly cache,
whose import died with that package (fugu blocker #4 family, 2026-07-10).

Score computation is lake-only and causal: the loader reads OUR research
lake (S3 + the local mirror the reader maintains) and has structurally no
vendor path — a cache/lake miss yields an EMPTY frame (absent partitions
simply don't exist in a survivorship-honest lake), never a vendor fetch.
Read-time split/dividend adjustment comes from the lake's own corpactions
reference (pulled by the ingest job, not the hand-maintained
``config/corporate_actions.yaml``). ``MassiveBarsError`` (reader cannot
produce a usable panel) -> ``None`` -> empty frame, mirroring the old
seam's total-miss contract; any OTHER exception (credentials, throttle,
integrity) propagates — the campaign runner's loader seam contains score-fn
exceptions into honest blocked results (no loop crash), so such alarms are
loud in tests and the operator smoke, not on the autonomous hot path.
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

# The bars lake reader's own local mirror (it writes-through on every S3 read).
_DEFAULT_CACHE_DIR = Path("data/cache/massive_bars")


def _empty_bars() -> Any:
    import pandas as pd

    return pd.DataFrame({col: [] for col in BAR_COLUMNS})


def _default_panel_loader(cache_dir: Path) -> Callable[..., Any]:
    from optionsr.data.massive_bars_lake import MassiveBarsError, load_adjusted_bars

    def _load(tickers: list[str], *, start: dt.date, end: dt.date) -> Any:
        try:
            return load_adjusted_bars(
                tickers,
                start=start,
                end=end,
                cache_dir=cache_dir,
                with_returns=False,
            )
        except MassiveBarsError:
            # Reader could not produce a usable panel: the seam's total-miss
            # contract -> empty frame. Credential/throttle/integrity errors are
            # NOT caught: alarms propagate (contained upstream by the campaign
            # runner's loader seam into honest blocked results).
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
