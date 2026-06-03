"""Task 1b — self-computed GEX backfill on Sleeve-A event dates (23 ETFs).

Pulls ORATS /hist/strikes gamma+OI and computes dealer GEX
(``fetch_orats_gex_real``) for each unique (ticker, event trade_date) in the
event panel — scoped to event dates (≈1.3k pulls), NOT the full daily history
(~33k), since the meta-labeler only consumes GEX as a per-event feature.
Writes ``gex_features.parquet`` [ticker, trade_date, gex_total, gex_call,
gex_put, spot_gamma_strike, gex_sign, gex_pc_ratio].
"""

from __future__ import annotations

import datetime as dt
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.historical.orats_gex_real import fetch_orats_gex_real

ART = Path("optionsr_logs/sleeve_A_trend_metalabel")
SCRATCH = "file:///tmp/optionsrr_gex_backfill/"
WORKERS = 8
_lock = threading.Lock()
_rows: list[dict] = []
_counts = {"ok": 0, "fail": 0}


def _pull(ticker: str, date: dt.date) -> None:
    try:
        df = fetch_orats_gex_real(ticker, date, date, out_uri=SCRATCH)
        status = "ok" if len(df) else "fail"
        with _lock:
            if len(df):
                _rows.append(df.iloc[0].to_dict())
            _counts[status] += 1
    except Exception:
        with _lock:
            _counts["fail"] += 1


def main() -> None:
    events = pd.read_parquet(ART / "events_panel.parquet")
    pairs = (
        events[["ticker", "trade_date"]]
        .assign(trade_date=lambda d: pd.to_datetime(d["trade_date"]).dt.date)
        .drop_duplicates()
    )
    tasks = list(pairs.itertuples(index=False, name=None))
    total = len(tasks)
    t0 = time.time()
    print(f"GEX backfill: {total} (ticker,date) pulls, {WORKERS} workers")
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = [ex.submit(_pull, str(tk).upper(), d) for tk, d in tasks]
        for i, _ in enumerate(as_completed(futs), 1):
            if i % 200 == 0 or i == total:
                el = time.time() - t0
                with _lock:
                    c = dict(_counts)
                print(f"[{i}/{total}] ok={c['ok']} fail={c['fail']} | {i/el:.1f}/s", flush=True)

    gex = pd.DataFrame(_rows)
    gex["trade_date"] = pd.to_datetime(gex["trade_date"]).dt.normalize()
    gex["ticker"] = gex["ticker"].str.upper()
    gex["gex_sign"] = np.sign(gex["gex_total"]).astype(float)
    denom = gex["gex_call"].replace(0.0, np.nan)
    gex["gex_pc_ratio"] = (gex["gex_put"].abs() / denom).astype(float)
    gex = gex.drop_duplicates(["ticker", "trade_date"]).sort_values(["ticker", "trade_date"])
    gex.to_parquet(ART / "gex_features.parquet", index=False)
    print(
        f"DONE ok={_counts['ok']} fail={_counts['fail']} | wrote {ART/'gex_features.parquet'} ({len(gex)} rows)"
    )


if __name__ == "__main__":
    main()
