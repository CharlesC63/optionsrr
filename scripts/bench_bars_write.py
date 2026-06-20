"""Bench the bars-lake partition writes: serial vs bounded-parallel.

Hermetic by default — a latency-injecting fake client simulates S3 round-trip
time so the throughput win is demonstrated deterministically (no AWS). The
write win comes from overlapping independent partitions' S3 GET(merge)+PUT
latency across worker threads.

    .venv/bin/python scripts/bench_bars_write.py --partitions 200 --rtt-ms 15 --workers 16
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import date

import pandas as pd

from optionsr.ingest.massive_bars.ingest import _write_year_partitions


class _NoSuchKeyError(Exception):
    def __init__(self) -> None:
        super().__init__("NoSuchKey")
        self.response = {"Error": {"Code": "NoSuchKey"}}


class _LatencyS3:
    """In-memory S3 stand-in that sleeps ``rtt`` per call (simulated round-trip)."""

    def __init__(self, rtt: float) -> None:
        self._rtt = rtt
        self.store: dict[str, bytes] = {}

    def get_object(self, *, Bucket: str, Key: str):  # noqa: N803
        time.sleep(self._rtt)
        raise _NoSuchKeyError()

    def put_object(self, *, Bucket: str, Key: str, Body: bytes):  # noqa: N803
        time.sleep(self._rtt)
        self.store[Key] = Body


def _build(partitions: int) -> dict[str, list[pd.DataFrame]]:
    per_ticker: dict[str, list[pd.DataFrame]] = {}
    for i in range(partitions):
        df = pd.DataFrame(
            {
                "ticker": [f"TK{i:05d}"],
                "date": [date(2024, 1, 2)],
                "open": [1.0],
                "high": [2.0],
                "low": [0.5],
                "close": [1.5],
                "volume": [1000.5],
                "transactions": [3],
                "window_start_ns": [0],
            }
        )
        per_ticker[f"TK{i:05d}"] = [df]
    return per_ticker


def _run(per_ticker: dict[str, list[pd.DataFrame]], workers: int, rtt: float) -> float:
    fake = _LatencyS3(rtt)
    t0 = time.perf_counter()
    _write_year_partitions(
        "s3://bench",
        2024,
        per_ticker,
        dest_client=fake,
        dest_client_factory=lambda: _LatencyS3(rtt),
        max_workers=workers,
        merge=True,
    )
    return time.perf_counter() - t0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--partitions", type=int, default=200)
    ap.add_argument("--rtt-ms", type=float, default=15.0)
    ap.add_argument("--workers", type=int, default=16)
    args = ap.parse_args(argv)
    rtt = args.rtt_ms / 1000.0

    per_ticker = _build(args.partitions)
    serial = _run(per_ticker, 1, rtt)
    parallel = _run(per_ticker, args.workers, rtt)
    print(f"partitions={args.partitions}  rtt={args.rtt_ms:.0f}ms (x2 per partition: GET+PUT)")
    print(f"  serial  (workers=1)        {serial:6.2f}s")
    print(f"  parallel(workers={args.workers:<2})       {parallel:6.2f}s")
    print(f"  speedup                    {serial / parallel:5.1f}x")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
