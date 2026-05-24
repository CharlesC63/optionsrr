"""test_historical_provider_lru_eviction.py

Verify that when the cache exceeds its byte ceiling, the oldest-accessed
parquets are evicted until the total is within bounds.
"""

from __future__ import annotations

import io
import tempfile
import time
from pathlib import Path

import pandas as pd

from optionsr.data.marketstate._cache import ParquetLRUCache


def _tiny_parquet(label: str) -> bytes:
    """Return a minimal parquet with a single row so we can measure its size."""
    buf = io.BytesIO()
    pd.DataFrame([{"label": label, "value": 42.0}]).to_parquet(buf, index=False)
    return buf.getvalue()


def test_eviction_removes_oldest_when_over_ceiling() -> None:
    """Fill cache past ceiling; assert the oldest parquets are evicted."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)

        # Write 3 parquets; each is ~2 KB.  Set ceiling to 2 × size so
        # writing the 3rd triggers eviction of the 1st.
        pq_bytes = _tiny_parquet("x")
        one_file_size = len(pq_bytes)
        # Ceiling: slightly above 2 files — so 3rd write causes eviction of 1st.
        ceiling = int(one_file_size * 2.5)
        cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=ceiling)

        # Write file A (oldest)
        cache.put("SPY", "cores", 2024, 1, pq_bytes)
        time.sleep(0.01)  # ensure distinct access timestamps

        # Write file B (middle)
        cache.put("SPY", "cores", 2024, 2, pq_bytes)
        time.sleep(0.01)

        # Write file C (newest) — should trigger eviction of A
        cache.put("SPY", "cores", 2024, 3, pq_bytes)

        # A should be evicted; B and C must still exist
        assert not cache.contains(
            "SPY", "cores", 2024, 1
        ), "Oldest parquet (month=01) should have been evicted"
        assert cache.contains("SPY", "cores", 2024, 2), "Month=02 should survive eviction"
        assert cache.contains("SPY", "cores", 2024, 3), "Month=03 should survive eviction"


def test_eviction_does_not_evict_currently_written_file() -> None:
    """The file just written by put() is never evicted in the same call."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)
        pq_bytes = _tiny_parquet("y")
        one_file_size = len(pq_bytes)
        # Ceiling below one file size — only the written file should survive.
        ceiling = one_file_size // 2
        cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=ceiling)

        # Pre-populate an old file
        cache.put("SPY", "cores", 2024, 1, pq_bytes)
        time.sleep(0.01)

        # Write new file — old one should be evicted, new one must survive
        cache.put("SPY", "cores", 2024, 2, pq_bytes)

        assert cache.contains(
            "SPY", "cores", 2024, 2
        ), "The just-written file must not be evicted immediately"


def test_lru_index_updated_on_get() -> None:
    """Reading a cached file updates its access timestamp in the LRU index."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)
        pq_bytes = _tiny_parquet("z")
        cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=1024**3)

        cache.put("QQQ", "summaries", 2024, 6, pq_bytes)
        index_before = cache._load_lru()
        ts_before = next(iter(index_before.values()))

        time.sleep(0.05)
        cache.get("QQQ", "summaries", 2024, 6)
        index_after = cache._load_lru()
        ts_after = next(iter(index_after.values()))

        assert ts_after > ts_before, "Access timestamp should increase after get()"


def test_total_bytes_counts_parquets() -> None:
    """_total_bytes() must sum the sizes of all cached parquets."""
    with tempfile.TemporaryDirectory() as tmpdir:
        cache_dir = Path(tmpdir)
        pq_bytes = _tiny_parquet("w")
        cache = ParquetLRUCache(cache_dir=cache_dir, cache_max_bytes=1024**3)

        assert cache._total_bytes() == 0

        cache.put("SPY", "cores", 2024, 1, pq_bytes)
        size_after_one = cache._total_bytes()
        assert size_after_one == len(pq_bytes)

        cache.put("SPY", "cores", 2024, 2, pq_bytes)
        size_after_two = cache._total_bytes()
        assert size_after_two == 2 * len(pq_bytes)
