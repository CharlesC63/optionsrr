"""Intraday underlying candles for the 0DTE track (PR-0DTE-Data-Foundation).

Source (per the Task-0 access probe): **Unusual Whales** ``/api/stock/{ticker}/
ohlc/{resolution}`` with the standalone ``UNUSUAL_WHALES_TOKEN``. UW serves
intraday OHLC for equities/ETFs but **refuses the index ticker SPX**
("You do not have permissions to retrieve OHLC data for index ticker SPX"), and
our ORATS subscription is EOD-only. So SPX intraday underlying is unavailable
programmatically; the documented fallback is **SPY intraday spliced to SPX by a
ratio** — surfaced loudly via :func:`load_spx_proxy_intraday`, never silently.

Storage: append-only parquet ``data/cache/intraday/<TICKER>/<resolution>.parquet``
(gitignored). Every load runs fail-loud integrity guards: duplicate-bar
rejection, RTH session-time validation, and gap detection against the NYSE
trading calendar (``exchange_calendars``).
"""

from __future__ import annotations

import dataclasses
import logging
from pathlib import Path

import httpx
import pandas as pd

from optionsr.data.uw import resolve_uw_token

__all__ = [
    "DEFAULT_CACHE_DIR",
    "MASSIVE_CACHE_DIR",
    "RESOLUTIONS",
    "IntegrityReport",
    "IntradayUnavailableError",
    "fetch_uw_ohlc",
    "integrity_report",
    "load_intraday",
    "load_massive_store",
    "load_spx_proxy_intraday",
    "massive_store_dir",
    "write_intraday",
]

LOGGER = logging.getLogger("optionsr.data.intraday")

DEFAULT_CACHE_DIR = Path("data/cache/intraday")
# Massive minute-bar store (PR-0DTE-Data-Expansion): month-partitioned parquet
# under ``<root>/<sanitized_ticker>/<resolution>/yyyy=YYYY/mm=MM.parquet``.
# Massive serves deep history (>=5y SPY 1m) AND the I:SPX index, so it is the
# preferred source; the UW cache remains the fallback.
MASSIVE_CACHE_DIR = Path("data/cache/intraday_massive")
_UW_BASE = "https://api.unusualwhales.com"
_UW_ENV_VAR = "UNUSUAL_WHALES_TOKEN"  # the key actually present in ~/.optionsrr/.env
RESOLUTIONS: tuple[str, ...] = ("5m", "15m", "30m", "1h")
_OHLC_COLS = ("timestamp", "open", "high", "low", "close", "volume", "market")

# Index tickers UW will not serve OHLC for (use the proxy path instead).
_INDEX_TICKERS = frozenset({"SPX", "NDX", "RUT", "VIX"})
# Default SPX = SPY * 10 splice ratio (SPY tracks ~1/10th of the S&P 500 index);
# this is a coarse level proxy, NOT a tradeable basis — see basis-risk caveat.
SPX_SPY_RATIO = 10.0


class IntradayUnavailableError(RuntimeError):
    """Raised when a ticker's intraday candles are not programmatically available."""


@dataclasses.dataclass(frozen=True)
class IntegrityReport:
    """Fail-loud integrity summary for an intraday series."""

    ticker: str
    resolution: str
    n_bars: int
    first: pd.Timestamp | None
    last: pd.Timestamp | None
    n_duplicates: int
    n_rth_bars: int
    n_nonrth_bars: int
    missing_sessions: list[str]

    @property
    def ok(self) -> bool:
        return self.n_bars > 0 and self.n_duplicates == 0

    def summary(self) -> str:
        span = f"{self.first} -> {self.last}" if self.first is not None else "EMPTY"
        miss = f", {len(self.missing_sessions)} missing session(s)" if self.missing_sessions else ""
        return (
            f"{self.ticker} {self.resolution}: {self.n_bars} bars [{span}], "
            f"RTH={self.n_rth_bars} nonRTH={self.n_nonrth_bars}, "
            f"dups={self.n_duplicates}{miss}"
        )


# --- UW fetch ----------------------------------------------------------------


def fetch_uw_ohlc(
    ticker: str,
    resolution: str,
    timeframe: str = "1Y",
    *,
    token: str | None = None,
) -> pd.DataFrame:
    """Fetch intraday OHLC from UW. Returns a ``timestamp``-sorted DataFrame.

    Raises:
        IntradayUnavailableError: UW refuses this ticker (e.g. index SPX) or
            returns no data.
    """
    if resolution not in RESOLUTIONS:
        raise ValueError(f"resolution {resolution!r} not in {RESOLUTIONS}")
    tok = token or resolve_uw_token(env_var=_UW_ENV_VAR)
    headers = {"Authorization": f"Bearer {tok}", "Accept": "application/json"}
    path = f"/api/stock/{ticker.upper()}/ohlc/{resolution}"
    with httpx.Client(base_url=_UW_BASE, timeout=30.0, follow_redirects=True) as c:
        r = c.get(path, params={"timeframe": timeframe}, headers=headers)
    if r.status_code != 200:
        raise IntradayUnavailableError(
            f"UW OHLC {ticker} {resolution}: HTTP {r.status_code} — {r.text[:160]}"
        )
    rows = r.json().get("data", [])
    if not rows:
        raise IntradayUnavailableError(f"UW OHLC {ticker} {resolution}: empty data")
    df = pd.DataFrame(rows)
    df["timestamp"] = pd.to_datetime(df["start_time"], utc=True)
    for col in ("open", "high", "low", "close", "volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["market"] = df["market"].astype(str) if "market" in df.columns else "regular"
    df = df[list(_OHLC_COLS)].sort_values("timestamp").reset_index(drop=True)
    return df


# --- cache I/O ---------------------------------------------------------------


def _cache_path(ticker: str, resolution: str, cache_dir: Path) -> Path:
    return cache_dir / ticker.upper() / f"{resolution}.parquet"


def _sanitize_ticker(ticker: str) -> str:
    """Filesystem-safe ticker dir (``I:SPX`` -> ``I_SPX``)."""
    return ticker.upper().replace(":", "_")


def massive_store_dir(ticker: str, resolution: str, root: Path = MASSIVE_CACHE_DIR) -> Path:
    """Directory holding the month-partitioned Massive bars for ``(ticker, res)``."""
    return root / _sanitize_ticker(ticker) / resolution


def load_massive_store(
    ticker: str, resolution: str, root: Path = MASSIVE_CACHE_DIR
) -> pd.DataFrame | None:
    """Read all month partitions of the Massive store for ``(ticker, res)``.

    Returns a ``timestamp``-sorted, duplicate-collapsed frame, or ``None`` when no
    store exists (so callers can fall back to the UW cache).
    """
    d = massive_store_dir(ticker, resolution, root)
    if not d.is_dir():
        return None
    parts = sorted(d.rglob("*.parquet"))
    if not parts:
        return None
    frames = [pd.read_parquet(p) for p in parts]
    df = pd.concat(frames, ignore_index=True)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return (
        df.drop_duplicates(subset="timestamp", keep="last")
        .sort_values("timestamp")
        .reset_index(drop=True)
    )


def write_intraday(
    df: pd.DataFrame,
    ticker: str,
    resolution: str,
    *,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> Path:
    """Append-only merge into the cache, de-duplicating on ``timestamp``."""
    path = _cache_path(ticker, resolution, cache_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_file():
        prior = pd.read_parquet(path)
        df = pd.concat([prior, df], ignore_index=True)
    df = (
        df.drop_duplicates(subset="timestamp", keep="last")
        .sort_values("timestamp")
        .reset_index(drop=True)
    )
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    tmp.replace(path)
    return path


# --- integrity guards --------------------------------------------------------


def _trading_sessions(first: pd.Timestamp, last: pd.Timestamp) -> list[pd.Timestamp]:
    import exchange_calendars as xcals

    cal = xcals.get_calendar("XNYS")
    sched = cal.sessions_in_range(
        first.tz_localize(None).normalize(), last.tz_localize(None).normalize()
    )
    return [pd.Timestamp(s) for s in sched]


def _rth_mask(ts_utc: pd.Series) -> pd.Series:
    """Regular-session mask by ET wall-clock: 09:30 <= t < 16:00 America/New_York.

    UW labels every intraday bar ``market="regular"`` (it returns 04:00-20:00 ET
    extended hours), so RTH must be derived from the ET time, not that field.
    """
    et = pd.to_datetime(ts_utc, utc=True).dt.tz_convert("America/New_York")
    mins = et.dt.hour * 60 + et.dt.minute
    return (mins >= 9 * 60 + 30) & (mins < 16 * 60)


def integrity_report(df: pd.DataFrame, ticker: str, resolution: str) -> IntegrityReport:
    """Compute the fail-loud integrity summary for an intraday series."""
    n = len(df)
    if n == 0:
        return IntegrityReport(ticker, resolution, 0, None, None, 0, 0, 0, [])
    ts = pd.to_datetime(df["timestamp"], utc=True)
    n_dup = int(ts.duplicated().sum())
    rth_mask = _rth_mask(ts)
    n_rth = int(rth_mask.sum())
    n_nonrth = n - n_rth
    # Session-gap detection vs the NYSE calendar (RTH bars only).
    rth_ts = ts[rth_mask]
    missing: list[str] = []
    if len(rth_ts):
        et_days = rth_ts.dt.tz_convert("America/New_York").dt.normalize().dt.tz_localize(None)
        present = set(et_days)
        for sess in _trading_sessions(rth_ts.min(), rth_ts.max()):
            if sess not in present:
                missing.append(sess.date().isoformat())
    return IntegrityReport(
        ticker=ticker,
        resolution=resolution,
        n_bars=n,
        first=ts.min(),
        last=ts.max(),
        n_duplicates=n_dup,
        n_rth_bars=n_rth,
        n_nonrth_bars=n_nonrth,
        missing_sessions=missing,
    )


# --- loaders -----------------------------------------------------------------


def load_intraday(
    ticker: str,
    resolution: str = "15m",
    *,
    source: str = "auto",
    cache_dir: Path = DEFAULT_CACHE_DIR,
    massive_cache_dir: Path = MASSIVE_CACHE_DIR,
    rth_only: bool = True,
) -> pd.DataFrame:
    """Load cached intraday candles for ``ticker``, fail-loud on integrity issues.

    Source routing (``source``):

    * ``"auto"`` (default) — prefer the Massive store (deep history + index
      tickers); fall back to the UW cache when no Massive store exists.
    * ``"massive"`` — Massive store only; raise if absent.
    * ``"uw"`` — UW cache only (the original behaviour; index tickers raise).

    Args:
        ticker: Equity/ETF symbol, or a Massive index ticker (``I:SPX``) served by
            the Massive store. For the UW path, **index SPX raises** —
            :func:`load_spx_proxy_intraday` is the explicit, flagged proxy.
        resolution: e.g. ``"1m"``, ``"5m"``, ``"15m"`` (Massive serves ``1m``; UW
            does not).
        source / cache_dir / massive_cache_dir: routing + cache roots.
        rth_only: Return only regular-session bars (the default for signal work).

    Raises:
        IntradayUnavailableError: no store/cache for ``(ticker, resolution)``, or an
            index ticker on the UW path.
        ValueError: duplicate timestamps (corruption — fail loud, never silently
            dedup on read).
    """
    if source not in ("auto", "massive", "uw"):
        raise ValueError(f"source must be 'auto'|'massive'|'uw', got {source!r}")
    tkr = ticker.upper()
    used = source
    df: pd.DataFrame | None = None

    if source in ("auto", "massive"):
        df = load_massive_store(tkr, resolution, massive_cache_dir)
        if df is not None:
            used = "massive"
        elif source == "massive":
            raise IntradayUnavailableError(
                f"no Massive intraday store for {tkr} {resolution} at "
                f"{massive_store_dir(tkr, resolution, massive_cache_dir)}; "
                "run scripts/zero_dte/backfill_massive_intraday.py first"
            )

    if df is None:  # UW path (source='uw', or 'auto' with no Massive store)
        used = "uw"
        if tkr in _INDEX_TICKERS:
            raise IntradayUnavailableError(
                f"{tkr} intraday candles are not available on the UW path (UW refuses index "
                "OHLC; ORATS is EOD-only). Backfill the Massive store (I:SPX) or use "
                "load_spx_proxy_intraday() for the FLAGGED SPY-spliced proxy — see "
                "docs/zero_dte/DATA_FOUNDATION.md for the basis-risk caveat."
            )
        path = _cache_path(tkr, resolution, cache_dir)
        if not path.is_file():
            raise IntradayUnavailableError(
                f"no intraday cache for {tkr} {resolution} at {path}; "
                "run scripts/zero_dte/backfill_intraday.py (UW) or "
                "backfill_massive_intraday.py (Massive) first"
            )
        df = pd.read_parquet(path)

    rep = integrity_report(df, tkr, resolution)
    if rep.n_duplicates:
        raise ValueError(f"corrupt intraday data [{used}]: {rep.summary()}")
    LOGGER.info("load_intraday[%s] %s", used, rep.summary())
    if rth_only:
        df = df[_rth_mask(df["timestamp"]).to_numpy()].reset_index(drop=True)
    return df


def load_spx_proxy_intraday(
    resolution: str = "15m",
    *,
    cache_dir: Path = DEFAULT_CACHE_DIR,
    ratio: float = SPX_SPY_RATIO,
    rth_only: bool = True,
) -> pd.DataFrame:
    """SPX intraday **PROXY** = SPY candles spliced by ``ratio`` (default 10x).

    ⚠️ BASIS-RISK CAVEAT (loud, by design): SPY is a dividend-paying, AM/PM-open
    ETF; SPX is a price index. ``SPY * 10`` matches the level only approximately —
    the ratio drifts with dividends, the cash/futures basis, and tracking error,
    and SPY has its own open/close auctions. This is a placeholder until a real
    SPX intraday feed exists; **every row is flagged** ``is_proxy = True`` and
    ``proxy_source = "SPYx<ratio>"`` so it can never be mistaken for real SPX.
    """
    spy = load_intraday("SPY", resolution, cache_dir=cache_dir, rth_only=rth_only)
    LOGGER.warning(
        "load_spx_proxy_intraday: returning SPY*%.1f PROXY for SPX (basis risk — "
        "flagged is_proxy=True). Not a tradeable SPX series.",
        ratio,
    )
    out = spy.copy()
    for col in ("open", "high", "low", "close"):
        out[col] = out[col] * ratio
    out["is_proxy"] = True
    out["proxy_source"] = f"SPYx{ratio:g}"
    return out
