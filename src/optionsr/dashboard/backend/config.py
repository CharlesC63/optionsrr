"""Dashboard scan configuration (radar set, cadence, cache roots).

The radar set = :data:`DEFAULT_RADAR_TICKERS` (a UI default watchlist of the
liquid index/sector ETFs — a product choice for the discretionary-support
radar, NOT a universe claim; the research universe is predicate-derived per
LOCK-048 D2) + the operator-editable ``config/dashboard_watchlist.yaml``.
Cache roots default to the repo-relative ``data/cache`` layout, overridable
via environment for non-root cwds:

- ``DASHBOARD_CACHE_ROOT``       (default ``data/cache``)
- ``DASHBOARD_WATCHLIST``        (default ``config/dashboard_watchlist.yaml``)
- ``DASHBOARD_CADENCE_SECONDS``  (default ``60``)
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

logger = logging.getLogger(__name__)

DEFAULT_CADENCE_SECONDS = 60
DEFAULT_CACHE_ROOT = Path("data/cache")
DEFAULT_WATCHLIST_PATH = Path("config/dashboard_watchlist.yaml")

#: The default radar set: the liquid index + sector ETFs the operator's
#: discretionary radar has always covered. A UI WATCHLIST default (extended by
#: ``config/dashboard_watchlist.yaml``), deliberately decoupled from
#: ``orats_lake.CHAIN_UNIVERSE`` — that frozenset is the legacy-partition
#: write-protection list, retired as any kind of universe (LOCK-048 D2 / P0.4).
DEFAULT_RADAR_TICKERS: tuple[str, ...] = (
    "DIA", "GDX", "ITB", "IWM", "IYR", "KRE", "QQQ", "SMH", "SPY", "XBI",
    "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV",
    "XLY", "XOP",
)  # fmt: skip

#: Trailing calendar-day window loaded per ticker. ~730 days ≈ 500 trading
#: bars — past every indicator warmup (sma200 regime branch at bar 200,
#: HiLoElite p1=99) with a full 252-bar channel window on top.
DEFAULT_LOOKBACK_DAYS = 730

BENCHMARK_TICKER = "SPY"


@dataclass(frozen=True)
class ScanConfig:
    """Resolved configuration for one dashboard process."""

    universe: tuple[str, ...]
    cadence_seconds: int = DEFAULT_CADENCE_SECONDS
    cache_root: Path = DEFAULT_CACHE_ROOT
    lookback_days: int = DEFAULT_LOOKBACK_DAYS
    benchmark: str = BENCHMARK_TICKER
    watchlist: tuple[str, ...] = field(default_factory=tuple)

    @property
    def massive_cache_dir(self) -> Path:
        return self.cache_root / "massive"

    @property
    def massive_lake_root(self) -> Path:
        return self.cache_root / "massive_lake" / "historical"

    @property
    def orats_cores_root(self) -> Path:
        return self.cache_root / "orats" / "hist-eod-cores"


#: Valid radar symbols (covers BRK.B / BF-B style classes). Anything else in
#: the operator-edited watchlist is skipped with a warning — symbols flow into
#: the frontend, so the charset is enforced at the trust boundary.
_SYMBOL_RE = re.compile(r"^[A-Z0-9.\-]{1,12}$")


def load_watchlist(path: Path) -> tuple[str, ...]:
    """Read the operator watchlist; a missing/empty/odd-shaped file never raises.

    Accepts the documented mapping form (``tickers: [...]``), a bare top-level
    list, or a single scalar under ``tickers`` — the file is operator-edited.
    """
    if not path.exists():
        return ()
    raw = yaml.safe_load(path.read_text())
    if isinstance(raw, list):
        tickers = raw
    elif isinstance(raw, dict):
        tickers = raw.get("tickers") or []
    else:
        tickers = []
    if isinstance(tickers, str):
        tickers = [tickers]
    out: list[str] = []
    for t in tickers:
        sym = str(t).strip().upper()
        if not _SYMBOL_RE.fullmatch(sym):
            logger.warning("watchlist %s: skipping invalid symbol %r", path, t)
            continue
        if sym not in out:
            out.append(sym)
    return tuple(out)


def load_config(env: dict[str, str] | None = None) -> ScanConfig:
    """Build the ScanConfig from environment + watchlist file."""
    e = dict(os.environ) if env is None else env
    cache_root = Path(e.get("DASHBOARD_CACHE_ROOT", str(DEFAULT_CACHE_ROOT)))
    watchlist_path = Path(e.get("DASHBOARD_WATCHLIST", str(DEFAULT_WATCHLIST_PATH)))
    cadence_raw = e.get("DASHBOARD_CADENCE_SECONDS", str(DEFAULT_CADENCE_SECONDS))
    try:
        cadence = int(cadence_raw)
    except ValueError as exc:
        raise ValueError(
            f"DASHBOARD_CADENCE_SECONDS must be an integer, got {cadence_raw!r}"
        ) from exc
    watchlist = load_watchlist(watchlist_path)
    universe = list(DEFAULT_RADAR_TICKERS)
    for sym in watchlist:
        if sym not in universe:
            universe.append(sym)
    return ScanConfig(
        universe=tuple(universe),
        cadence_seconds=max(cadence, 5),
        cache_root=cache_root,
        watchlist=watchlist,
    )
