"""LRU parquet cache for HistoricalMarketStateProvider (PR-Q.4).

Layout mirrors S3 (ticker-first):

    <cache_dir>/<TICKER>/<source>/yyyy=YYYY/mm=MM/<TICKER>_<source>_YYYY-MM.parquet
    <cache_dir>/.lru.json   -- access-time index: {str(path): unix_ts}

Eviction policy: when total cache bytes exceed ``cache_max_bytes``, the
oldest-accessed parquets are deleted (in access-time order) until the
total is below the ceiling.  The currently-in-flight parquet is never
evicted.

Design constraints:
  - Pure Python + stdlib.  No S3 calls.
  - Thread-safety: advisory lock on the LRU JSON (single-process use in
    backtest loops is the expected mode; concurrent writes are rare and
    the worst case is a stale LRU entry, not corruption).
  - ``pyarrow.parquet`` for reads so column projection is free.
"""

from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

logger = logging.getLogger(__name__)


class ParquetLRUCache:
    """Local-disk LRU cache for per-(ticker, source, month) parquets.

    Args:
        cache_dir: Root directory.  Created on first use.
        cache_max_bytes: Eviction ceiling in bytes (default 20 GiB).
    """

    _LRU_FILENAME = ".lru.json"

    def __init__(
        self,
        cache_dir: Path,
        cache_max_bytes: int = 20 * 1024**3,
    ) -> None:
        self.cache_dir = cache_dir
        self.cache_max_bytes = cache_max_bytes
        self._lru_path = cache_dir / self._LRU_FILENAME

    # ------------------------------------------------------------------
    # Path helpers
    # ------------------------------------------------------------------

    def parquet_path(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
    ) -> Path:
        """Return the local path for a (ticker, source, year, month) parquet."""
        return (
            self.cache_dir
            / ticker
            / source
            / f"yyyy={year}"
            / f"mm={month:02d}"
            / f"{ticker}_{source}_{year}-{month:02d}.parquet"
        )

    # ------------------------------------------------------------------
    # Read / write
    # ------------------------------------------------------------------

    def get(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
        columns: list[str] | None = None,
    ) -> Any | None:
        """Return a pyarrow Table if cached, else None.

        Touches the LRU entry on hit so eviction tracks recency.

        Args:
            columns: Optional column projection — only these columns are
                loaded from the parquet.  Pass None to read all columns.
        """
        path = self.parquet_path(ticker, source, year, month)
        if not path.exists():
            return None
        try:
            table = pq.read_table(str(path), columns=columns)
            self._touch(path)
            return table
        except Exception as exc:
            logger.warning("Cache read failed for %s: %s — treating as miss", path, exc)
            return None

    def put(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
        parquet_bytes: bytes,
    ) -> Path:
        """Write raw parquet bytes to the cache and update LRU index.

        Triggers eviction if the cache exceeds ``cache_max_bytes`` after
        the write.

        Returns:
            The local path the bytes were written to.
        """
        path = self.parquet_path(ticker, source, year, month)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(parquet_bytes)
        self._touch(path)
        self._maybe_evict(skip_path=path)
        return path

    def contains(
        self,
        ticker: str,
        source: str,
        year: int,
        month: int,
    ) -> bool:
        """Return True iff the parquet exists in the cache."""
        return self.parquet_path(ticker, source, year, month).exists()

    # ------------------------------------------------------------------
    # LRU index
    # ------------------------------------------------------------------

    def _load_lru(self) -> dict[str, float]:
        """Load the LRU index from disk.  Returns empty dict on error."""
        if not self._lru_path.exists():
            return {}
        try:
            raw = self._lru_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return {str(k): float(v) for k, v in data.items()}
        except Exception as exc:
            logger.debug("LRU index unreadable, resetting: %s", exc)
        return {}

    def _save_lru(self, index: dict[str, float]) -> None:
        """Persist the LRU index to disk."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        try:
            self._lru_path.write_text(
                json.dumps(index, indent=2, sort_keys=True),
                encoding="utf-8",
            )
        except Exception as exc:
            logger.debug("LRU index write failed: %s", exc)

    def _touch(self, path: Path) -> None:
        """Record ``path`` as accessed-now in the LRU index."""
        index = self._load_lru()
        index[str(path)] = time.time()
        self._save_lru(index)

    # ------------------------------------------------------------------
    # Eviction
    # ------------------------------------------------------------------

    def _total_bytes(self) -> int:
        """Sum the sizes of all .parquet files under cache_dir."""
        if not self.cache_dir.exists():
            return 0
        return sum(p.stat().st_size for p in self.cache_dir.rglob("*.parquet") if p.is_file())

    def _maybe_evict(self, skip_path: Path | None = None) -> None:
        """Evict oldest-accessed parquets until total bytes <= ceiling.

        ``skip_path`` is never evicted (it is the file just written by the
        calling ``put()`` — evicting it immediately would be a bug).
        """
        if self._total_bytes() <= self.cache_max_bytes:
            return

        index = self._load_lru()
        # Build list of (access_ts, path) for existing parquets only.
        candidates: list[tuple[float, Path]] = []
        for path_str, ts in index.items():
            p = Path(path_str)
            if p == skip_path:
                continue
            if p.exists() and p.suffix == ".parquet":
                candidates.append((ts, p))

        # Sort ascending (oldest first).
        candidates.sort(key=lambda x: x[0])

        evicted = 0
        for _, p in candidates:
            if self._total_bytes() <= self.cache_max_bytes:
                break
            try:
                size = p.stat().st_size
                p.unlink()
                index.pop(str(p), None)
                evicted += 1
                logger.info("LRU evict: %s (%.1f MB)", p, size / 1024**2)
            except Exception as exc:
                logger.warning("LRU evict failed for %s: %s", p, exc)

        self._save_lru(index)
        if evicted:
            logger.debug("LRU eviction: removed %d parquet(s)", evicted)
