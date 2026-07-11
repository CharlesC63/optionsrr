"""Pre-warm the ORATS dte[1,30] strikes cache for every Sleeve-A event date.

Reads ``prewarm_pairs.parquet`` (entry ∪ exit (ticker, date) pairs from
build_events.py) and pulls each chain via the strategy_005 chain_loader,
which caches to ``data/cache/orats/hist-eod-strikes/<TICKER>/<DATE>_dte1-30.parquet``.
Band [1,30] covers entry expiry selection (18–28 DTE) AND off-chain exit
mark-to-market of the original expiry (1–27 DTE remaining at exit).

Threaded (default 8 workers). Idempotent: cache hits are skipped, so re-runs
only fill gaps. Writes a JSON status file with success/fail/empty counts.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd

from optionsr.strategies.strategy_005_vrp_ic_index.chain_loader import load_chain

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
DTE_LOW, DTE_HIGH = 1, 30
WORKERS = 8

_lock = threading.Lock()
_counts = {"ok": 0, "empty": 0, "fail": 0, "done": 0}


def _pull(ticker: str, date: dt.date) -> str:
    try:
        df = load_chain(ticker, date, dte_low=DTE_LOW, dte_high=DTE_HIGH)
        status = "ok" if (df is not None and len(df) > 0) else "empty"
    except Exception:
        status = "fail"
    with _lock:
        _counts[status] += 1
        _counts["done"] += 1
    return status


def main() -> None:
    pairs = pd.read_parquet(ART / "prewarm_pairs.parquet")
    pairs["date"] = pd.to_datetime(pairs["date"]).dt.date
    tasks = list(pairs.itertuples(index=False, name=None))  # (ticker, date)
    total = len(tasks)
    t0 = time.time()
    print(
        f"pre-warming {total} (ticker,date) chains at dte[{DTE_LOW},{DTE_HIGH}], {WORKERS} workers"
    )
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_pull, str(tk).upper(), d) for tk, d in tasks]
        for i, _ in enumerate(as_completed(futs), 1):
            if i % 100 == 0 or i == total:
                el = time.time() - t0
                with _lock:
                    c = dict(_counts)
                rate = i / el if el else 0
                eta = (total - i) / rate if rate else 0
                print(
                    f"[{i}/{total}] ok={c['ok']} empty={c['empty']} fail={c['fail']} "
                    f"| {rate:.1f}/s ETA {eta/60:.1f}m",
                    flush=True,
                )
                (ART / "prewarm_status.json").write_text(
                    json.dumps({"i": i, "total": total, **c, "elapsed_s": round(el, 1)})
                )
    el = time.time() - t0
    with _lock:
        c = dict(_counts)
    summary = {"total": total, **c, "elapsed_s": round(el, 1)}
    (ART / "prewarm_status.json").write_text(json.dumps(summary))
    print(f"DONE {summary}")
    # Non-zero exit if a large fraction failed (network/token problem).
    if c["fail"] > total * 0.10:
        print(f"WARNING: {c['fail']}/{total} failed (> 10%)", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
