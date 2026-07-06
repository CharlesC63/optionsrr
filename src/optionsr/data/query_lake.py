"""
QueryLake — sole read-path for OptionsRR research lake.

Per LOCK-045 §6.1, all quant code MUST read through this module.
CI test tests/test_lake_access_allowlist.py enforces this.

Cache fall-through (LOCK-045 §6.6): local Mac-mini cache → S3.
The facade hides cache presence from callers; same data, identical
DataFrames regardless of which tier serves the read.

Authority:
    - LOCK-045 §6 (facade contract)
    - LOCK-045 §6.3 (earnings-aware features BANNED in v1)
    - LOCK-045 §6.5 (golden-record tolerances)
    - K39 (master plan §14.2; mandates this fixture)

Implementation notes (deviations from the M1.4 charter template, each
necessary and intentional — see PR report):

1. ``@stable_contract`` IS applied. ``optionsr.contracts.stable_contract``
   exists and accepts ``(version=, lock=)`` (it re-exports
   ``optionsr.lib.stable.stable_contract``), so per charter §3.2 the
   decorator is used rather than skipped.

2. The banned-feature guard is implemented BOTH at module level (charter
   §3.6, verbatim) AND as a class-level ``QueryLake.__getattr__``. A bare
   module-level ``__getattr__`` is only consulted for *module* attribute
   access; it is NOT consulted for *instance* access such as
   ``QueryLake().next_earnings_date`` (charter §9 gate 3). The class-level
   ``__getattr__`` is what makes gate 3 raise ``NotImplementedError``.

3. Only pandas + pyarrow + numpy + boto3 are imported — all declared in
   ``pyproject.toml``. ``polars`` is NOT imported (the facade does not need
   it), so the charter §1.9 "no new dependencies" guarantee holds with the
   currently-declared dependency set.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

try:  # charter §3.2 — use the decorator iff it is available with (version=, lock=)
    from optionsr.contracts import stable_contract

    _HAS_STABLE_CONTRACT = True
except Exception:  # pragma: no cover - defensive; decorator is expected to exist
    _HAS_STABLE_CONTRACT = False

    def stable_contract(*, version: str, lock: str):  # type: ignore[misc]
        def _identity(cls):
            return cls

        return _identity


DEFAULT_CACHE_ROOT = Path.home() / ".optionsrr" / "lake-cache"
DEFAULT_S3_BUCKET = OPTIONSRR_RESEARCH_BUCKET
DEFAULT_S3_REGION = "us-east-1"

# Valid query targets per LOCK-045 §6.6 — never the raw/ prefix.
_VALID_QUERY_PREFIXES = (
    "massive-stocks/by-ticker/",
    "massive-indices/by-symbol/",
    "orats-strikes/by-ticker/",
)

# LOCK-045 §7 cache-freshness SLA cutoff (Eastern).
_SLA_CUTOFF_ET = time(8, 30)
_ET = ZoneInfo("America/New_York")

# Per LOCK-045 §6.3, the following are BANNED in v1:
# - next_earnings_date, weeks_to_next_earnings, next_earnings_tod
# - ex_earnings_iv30d (exErnIv30d decomposition)
# - implied_earnings_move, impErnMv*
# - Any feature whose generating process requires knowledge of earnings calendar
#
# Adding any of these REQUIRES a LOCK-045 amendment (LOCK-045 §10 v2 backlog).
_BANNED_V1_METHODS = frozenset(
    {
        "next_earnings_date",
        "weeks_to_next_earnings",
        "next_earnings_tod",
        "ex_earnings_iv30d",
        "implied_earnings_move",
    }
)


class LakeFreshnessError(RuntimeError):
    """Raised when the Mac-mini cache fails the LOCK-045 §7 SLA (stale past 08:30 ET).

    This error MUST propagate up to agents (L6 monitor) so they refuse to arm.
    """


@stable_contract(version="1.0.0", lock="LOCK-045")
class QueryLake:
    """Sole entry point for research-lake reads (LOCK-045 §6)."""

    def __init__(
        self,
        cache_root: Path | None = None,
        s3_bucket: str = DEFAULT_S3_BUCKET,
        s3_region: str = DEFAULT_S3_REGION,
        prefer_cache: bool = True,
    ):
        self.cache_root = cache_root if cache_root is not None else DEFAULT_CACHE_ROOT
        self.s3_bucket = s3_bucket
        self.s3_region = s3_region
        self.prefer_cache = prefer_cache
        # Lazy boto3 client init — only instantiated on cache miss
        self._s3_client = None

    # ------------------------------------------------------------------ #
    # Banned-feature runtime guard (LOCK-045 §6.3) — instance access.
    # ------------------------------------------------------------------ #
    def __getattr__(self, name: str):
        # Only called when normal attribute lookup fails. Real methods /
        # attributes resolve before this point.
        if name in _BANNED_V1_METHODS:
            raise NotImplementedError(
                f"{name} is BANNED in QueryLake v1 per LOCK-045 §6.3 "
                f"(earnings-aware features deferred to v2; see §10 v2 backlog)."
            )
        raise AttributeError(name)

    # ================================================================== #
    # Cache fall-through plumbing (LOCK-045 §6.6)
    # ================================================================== #
    def _read_parquet(self, s3_key: str) -> pd.DataFrame:
        """Cache-aware Parquet read. Cache hit → local file. Cache miss → S3.

        Callers MUST NOT inspect cache state.

        Per LOCK-045 §6.6: never read from S3 'raw/' prefix at query time.
        Only by-ticker/ and by-symbol/ Parquet keys are valid query targets.
        """
        if not s3_key.startswith(_VALID_QUERY_PREFIXES):
            raise ValueError(f"Invalid query target (raw/ access forbidden): {s3_key}")

        cache_path = self.cache_root / s3_key
        if self.prefer_cache and cache_path.exists():
            return pd.read_parquet(cache_path)

        # Cache miss → S3
        if self._s3_client is None:
            import boto3

            self._s3_client = boto3.client("s3", region_name=self.s3_region)

        import io

        obj = self._s3_client.get_object(Bucket=self.s3_bucket, Key=s3_key)
        return pd.read_parquet(io.BytesIO(obj["Body"].read()))

    def _read_cache_only(self, s3_key: str) -> pd.DataFrame | None:
        """Read a Parquet partition from the local cache only (no S3 fan-out).

        Used for trailing-window history scans (e.g. iv_rank_1y) where probing
        S3 for every absent year would be wasteful and is not the query path.
        """
        if not s3_key.startswith(_VALID_QUERY_PREFIXES):
            raise ValueError(f"Invalid query target (raw/ access forbidden): {s3_key}")
        cache_path = self.cache_root / s3_key
        if cache_path.exists():
            return pd.read_parquet(cache_path)
        return None

    def _resolve_partition(self, ticker: str, trade_date: date) -> tuple[str, Path | None, str]:
        """Return (s3_key, cache_path|None, served_from) for an orats-strikes partition."""
        s3_key = f"orats-strikes/by-ticker/{ticker}/{trade_date.year}.parquet"
        cache_path = self.cache_root / s3_key
        if self.prefer_cache and cache_path.exists():
            return s3_key, cache_path, "cache"
        return s3_key, None, "s3"

    @staticmethod
    def _kv_metadata(cache_path: Path) -> dict[str, str]:
        import pyarrow.parquet as pq

        raw = pq.read_metadata(str(cache_path)).metadata or {}
        out: dict[str, str] = {}
        for k, v in raw.items():
            try:
                out[k.decode()] = v.decode()
            except Exception:  # pragma: no cover - non-utf8 metadata
                continue
        return out

    def _cache_metadata(self) -> dict | None:
        p = self.cache_root / "_cache_metadata.json"
        if p.exists():
            return json.loads(p.read_text())
        return None

    # ================================================================== #
    # Cache-freshness SLA (LOCK-045 §7)
    # ================================================================== #
    def check_freshness(
        self, substrate: str = "orats-strikes", *, now: datetime | None = None
    ) -> datetime:
        """Verify the Mac-mini cache satisfies the LOCK-045 §7 freshness SLA.

        The SLA: the cache MUST contain yesterday's EOD data by 08:30 ET each
        weekday. Returns the ``last_sync_at`` timestamp (UTC) when fresh;
        raises ``LakeFreshnessError`` when the cache is stale or its metadata
        is missing.
        """
        meta = self._cache_metadata()
        if not meta:
            raise LakeFreshnessError(
                "lake cache freshness cannot be verified: _cache_metadata.json missing "
                "(LOCK-045 §7.5)."
            )
        entry = meta.get(substrate, meta)
        ts = entry.get("last_sync_at") if isinstance(entry, dict) else entry
        if not ts:
            raise LakeFreshnessError(
                f"lake cache metadata has no last_sync_at for substrate {substrate!r} "
                "(LOCK-045 §7.5)."
            )
        last = datetime.fromisoformat(ts)
        if last.tzinfo is None:
            last = last.replace(tzinfo=UTC)
        last_et = last.astimezone(_ET)

        now_et = (now or datetime.now(tz=_ET)).astimezone(_ET)
        deadline_date = (
            now_et.date()
            if now_et.timetz().replace(tzinfo=None) >= _SLA_CUTOFF_ET
            else (now_et - timedelta(days=1)).date()
        )
        # Roll a weekend deadline back to the preceding Friday.
        while deadline_date.weekday() >= 5:
            deadline_date = deadline_date - timedelta(days=1)
        required_floor = datetime.combine(deadline_date, time(0, 0), tzinfo=_ET)
        if last_et < required_floor:
            raise LakeFreshnessError(
                f"lake cache stale: last_sync_at={last_et.isoformat()} is older than the "
                f"LOCK-045 §7 SLA floor {required_floor.isoformat()} "
                f"(must contain yesterday's EOD by 08:30 ET). Agents MUST refuse to arm."
            )
        return last.astimezone(UTC)

    # ================================================================== #
    # Raw substrate accessors (LOCK-045 §6.2)
    # ================================================================== #
    def stocks(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """Read massive-stocks OHLCV bars for ticker over [start, end] inclusive.

        Returns DataFrame with columns: date, open, high, low, close, volume, vwap.
        """
        cols = ["date", "open", "high", "low", "close", "volume", "vwap"]
        frames = []
        for yr in range(start.year, end.year + 1):
            frames.append(self._read_parquet(f"massive-stocks/by-ticker/{ticker}/{yr}.parquet"))
        if not frames:
            return pd.DataFrame(columns=cols)
        df = pd.concat(frames, ignore_index=True)
        d = pd.to_datetime(df["date"]).dt.date
        df = df[(d >= start) & (d <= end)].copy()
        keep = [c for c in cols if c in df.columns] + [c for c in df.columns if c not in cols]
        return df[keep].sort_values("date").reset_index(drop=True)

    def indices(self, symbol: str, start: date, end: date) -> pd.DataFrame:
        """Read massive-indices values for symbol (e.g. '^SPX', '^VIX') over [start, end].

        Returns DataFrame with columns: date, value (and any vendor-provided extras).
        """
        frames = []
        for yr in range(start.year, end.year + 1):
            frames.append(self._read_parquet(f"massive-indices/by-symbol/{symbol}/{yr}.parquet"))
        if not frames:
            return pd.DataFrame(columns=["date", "value"])
        df = pd.concat(frames, ignore_index=True)
        d = pd.to_datetime(df["date"]).dt.date
        df = df[(d >= start) & (d <= end)].copy()
        lead = [c for c in ("date", "value") if c in df.columns]
        keep = lead + [c for c in df.columns if c not in lead]
        return df[keep].sort_values("date").reset_index(drop=True)

    def strikes(
        self,
        ticker: str,
        trade_date: date,
        dte: tuple[int, int] | None = None,
        delta: tuple[float, float] | None = None,
    ) -> pd.DataFrame:
        """Read ORATS strikes chain for ticker on trade_date.

        Optional dte filter (e.g. (25, 35)) and delta filter (e.g. (0.30, 0.70)).
        Returns the ORATS Strikes schema as DataFrame.
        """
        df = self._strikes_raw(ticker, trade_date)
        if df.empty:
            return df
        if dte is not None:
            lo, hi = dte
            calc = (pd.to_datetime(df["expirDate"]).dt.date - trade_date).map(lambda x: x.days)
            df = df[(calc >= lo) & (calc <= hi)]
        if delta is not None:
            lo, hi = delta
            df = df[(df["delta"] >= lo) & (df["delta"] <= hi)]
        return df.reset_index(drop=True)

    def _strikes_raw(self, ticker: str, trade_date: date) -> pd.DataFrame:
        df = self._read_parquet(f"orats-strikes/by-ticker/{ticker}/{trade_date.year}.parquet")
        td = pd.to_datetime(df["tradeDate"]).dt.date
        return df[td == trade_date].copy()

    # ================================================================== #
    # Derived analytic layer (LOCK-045 §6.4)
    # ================================================================== #
    @staticmethod
    def _atm_term_structure(
        df: pd.DataFrame, ref_date: date, vol_col: str
    ) -> list[tuple[int, float]]:
        """ATM (delta≈0.5) vol per expiry, as a sorted list of (dte, vol)."""
        ts: list[tuple[int, float]] = []
        for exp, g in df.groupby("expirDate"):
            dte = (pd.to_datetime(exp).date() - ref_date).days
            idx = (g["delta"] - 0.5).abs().idxmin()
            ts.append((dte, float(g.loc[idx, vol_col])))
        ts.sort()
        return ts

    @staticmethod
    def _sqrt_interp(points: list[tuple[int, float]], target: float) -> float:
        """√τ (sqrt-time) interpolation across the term structure (LOCK-045 §6.4)."""
        if not points:
            return float("nan")
        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        if target <= xs[0]:
            return ys[0]
        if target >= xs[-1]:
            return ys[-1]
        for i in range(1, len(xs)):
            if xs[i - 1] <= target <= xs[i]:
                lo, hi = xs[i - 1], xs[i]
                vlo, vhi = ys[i - 1], ys[i]
                w = (math.sqrt(target) - math.sqrt(lo)) / (math.sqrt(hi) - math.sqrt(lo))
                return float(vlo + (vhi - vlo) * w)
        return ys[-1]

    def _iv_tenor(
        self, ticker: str, trade_date: date, target: float, vol_col: str = "smvVol"
    ) -> float:
        df = self._strikes_raw(ticker, trade_date)
        if df.empty:
            return float("nan")
        ts = self._atm_term_structure(df, trade_date, vol_col)
        return self._sqrt_interp(ts, target)

    def iv30d(self, ticker: str, trade_date: date) -> float:
        """30-day ATM IV via √τ interpolation. Tolerance ±0.5 vol points vs ORATS-native."""
        return self._iv_tenor(ticker, trade_date, 30, "smvVol")

    def iv60d(self, ticker: str, trade_date: date) -> float:
        """60-day ATM IV via √τ interpolation. Tolerance ±0.5 vol points."""
        return self._iv_tenor(ticker, trade_date, 60, "smvVol")

    def iv90d(self, ticker: str, trade_date: date) -> float:
        """90-day ATM IV via √τ interpolation. Tolerance ±0.5 vol points."""
        return self._iv_tenor(ticker, trade_date, 90, "smvVol")

    def or_fcst_20d(self, ticker: str, trade_date: date) -> float:
        """20-day realized-vol forecast (extVol interpolation). Tolerance ±0.75 vol points."""
        return self._iv_tenor(ticker, trade_date, 20, "extSmvVol")

    def _smile_fit(self, ticker: str, trade_date: date, dte: int) -> tuple[float, float]:
        """Recover (slope, deriv) from the per-expiry SMV smile via least squares.

        Model (LOCK-045 §6.4 / orats-api skill "Key formula — IV at any strike"):
            IV = atmIv * (1 + (slope/1000 + deriv/1000 * x/2) * x),  x = delta*100 - 50
        ⇒  IV/atmIv - 1 = (slope/1000) * x + (deriv/2000) * x^2
        Fit [x, x^2] (no intercept); slope = a*1000, deriv = b*2000.
        """
        df = self._strikes_raw(ticker, trade_date)
        if df.empty:
            return float("nan"), float("nan")
        exps = list(df["expirDate"].unique())
        best = min(exps, key=lambda e: abs((pd.to_datetime(e).date() - trade_date).days - dte))
        g = df[df["expirDate"] == best]
        idx = (g["delta"] - 0.5).abs().idxmin()
        atm = float(g.loc[idx, "smvVol"])
        x = g["delta"].to_numpy(dtype=float) * 100.0 - 50.0
        y = g["smvVol"].to_numpy(dtype=float) / atm - 1.0
        a_mat = np.column_stack([x, x**2])
        coef, *_ = np.linalg.lstsq(a_mat, y, rcond=None)
        return float(coef[0] * 1000.0), float(coef[1] * 2000.0)

    def slope(self, ticker: str, trade_date: date, dte: int) -> float:
        """Per-expiry IV slope from SMV-smile fit. Tolerance ±5% relative."""
        return self._smile_fit(ticker, trade_date, dte)[0]

    def deriv(self, ticker: str, trade_date: date, dte: int) -> float:
        """Per-expiry IV second-derivative from SMV-smile fit. Tolerance ±5% relative."""
        return self._smile_fit(ticker, trade_date, dte)[1]

    def contango(self, ticker: str, trade_date: date) -> float:
        """iv30d / iv1y ratio. Tolerance ±0.02 absolute."""
        iv30 = self.iv30d(ticker, trade_date)
        iv1y = self._iv_tenor(ticker, trade_date, 365, "smvVol")
        if not iv1y:
            return float("nan")
        return iv30 / iv1y

    def iv_rank_1y(self, ticker: str, trade_date: date) -> float:
        """Range-rank of iv30d over the trailing ~252 trading days. Tolerance ±0.02 absolute.

        Approximated as the trailing 365-calendar-day window over the trade
        dates physically present in the cached partitions.
        """
        frames = []
        years = {trade_date.year, (trade_date - timedelta(days=365)).year}
        for yr in years:
            df = self._read_cache_only(f"orats-strikes/by-ticker/{ticker}/{yr}.parquet")
            if df is not None:
                frames.append(df)
        if not frames:
            return float("nan")
        alldf = pd.concat(frames, ignore_index=True)
        td = pd.to_datetime(alldf["tradeDate"]).dt.date
        start = trade_date - timedelta(days=365)
        window_dates = sorted({d for d in td if start <= d <= trade_date})
        if not window_dates:
            return float("nan")
        ivs = []
        for d in window_dates:
            sub = alldf[td == d]
            ivs.append(self._sqrt_interp(self._atm_term_structure(sub, d, "smvVol"), 30))
        ivs = [v for v in ivs if v == v]  # drop NaN
        if not ivs:
            return float("nan")
        cur = self._sqrt_interp(
            self._atm_term_structure(alldf[td == trade_date], trade_date, "smvVol"), 30
        )
        lo, hi = min(ivs), max(ivs)
        if hi == lo:
            return 0.0
        return max(0.0, min(1.0, (cur - lo) / (hi - lo)))

    # ================================================================== #
    # Provenance (LOCK-045 §6.2; required by L1 OrderSpec metadata)
    # ================================================================== #
    def vol_surface_freshness(self, ticker: str, trade_date: date) -> datetime:
        """Returns the UTC timestamp when the underlying ORATS snapshot was written.

        For ORATS EOD substrates, this is read from the Parquet key-value
        metadata written alongside ``orats_source_sha256`` at transcode time
        (LOCK-045 §5.2). Falls back to the cache file mtime if the explicit
        timestamp key is absent.
        """
        _key, cache_path, _served = self._resolve_partition(ticker, trade_date)
        if cache_path is None:
            raise FileNotFoundError(
                f"no cached orats-strikes partition for {ticker} {trade_date.year}; "
                "vol_surface_freshness requires the snapshot to be resident."
            )
        kv = self._kv_metadata(cache_path)
        ts = kv.get("source_written_at") or kv.get("orats_source_written_at")
        if ts:
            dt = datetime.fromisoformat(ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=UTC)
            return dt.astimezone(UTC)
        return datetime.fromtimestamp(cache_path.stat().st_mtime, tz=UTC)

    def chain_provenance(self, ticker: str, trade_date: date) -> dict:
        """Returns provenance dict (see LOCK-045 §6.2)."""
        s3_key, cache_path, served = self._resolve_partition(ticker, trade_date)
        source_sha256 = ""
        if cache_path is not None:
            source_sha256 = self._kv_metadata(cache_path).get("orats_source_sha256", "")
        return {
            "source": "orats-strikes",
            "source_sha256": source_sha256,
            "s3_key": s3_key,
            "cache_path": str(cache_path) if cache_path is not None else None,
            "served_from": served,
        }


def __getattr__(name: str):
    # Module-level guard (charter §3.6) — makes the ban discoverable on
    # ``optionsr.data.query_lake.<banned>`` module attribute access. Instance
    # access is guarded by QueryLake.__getattr__ above.
    if name in _BANNED_V1_METHODS:
        raise NotImplementedError(
            f"{name} is BANNED in QueryLake v1 per LOCK-045 §6.3 "
            f"(earnings-aware features deferred to v2; see §10 v2 backlog)."
        )
    raise AttributeError(name)
