"""Build tiny synthetic Parquet partitions for QueryLake unit tests.

These are NOT the golden-record fixture (charter §6 forbids using the golden
fixture for unit tests). They mimic the lake's by-ticker / by-symbol partition
layout under a temporary cache root so unit tests exercise real cache
fall-through code paths (LOCK-045 §6.6) without S3.

Synthetic ORATS strikes use authentic field names observed in
``tests/signals/S_IV/fixtures/strikes_SPY_30dte.json`` (smvVol, extSmvVol,
delta, expirDate, tradeDate, strike, greeks, ...).
"""

from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

SYN_TICKER = "SYNX"
SYN_INDEX = "^SYN"
SYN_TRADE_DATE = date(2024, 10, 17)


def _smile(atm: float, slope: float, deriv: float, deltas: list[float]) -> list[float]:
    """ORATS strike-IV model (skill 'Key formula — IV at any strike'), vols in decimals."""
    out = []
    for d in deltas:
        x = d * 100.0 - 50.0
        iv = atm * (1.0 + (slope / 1000.0 + deriv / 1000.0 * x / 2.0) * x)
        out.append(round(iv, 6))
    return out


def _strikes_rows(trade_date: date) -> list[dict]:
    deltas = [0.20, 0.35, 0.50, 0.65, 0.80]
    # Term structure: 4 expiries spanning the 20/30/60/90 tenors used by helpers.
    expiries = {
        14: (0.2400, 1.2, 0.10),
        35: (0.2200, 1.0, 0.09),
        63: (0.2100, 0.9, 0.08),
        120: (0.2000, 0.8, 0.07),
    }
    rows: list[dict] = []
    for dte, (atm, slope, deriv) in expiries.items():
        exp = trade_date + timedelta(days=dte)
        ivs = _smile(atm, slope, deriv, deltas)
        ext = _smile(atm * 0.98, slope, deriv, deltas)  # forecast surface ~ implied
        for d, iv, ev in zip(deltas, ivs, ext):
            rows.append(
                {
                    "ticker": SYN_TICKER,
                    "tradeDate": trade_date.isoformat(),
                    "expirDate": exp.isoformat(),
                    "strike": round(500 * (1 - (d - 0.5)), 2),
                    "delta": d,
                    "smvVol": iv,
                    "extSmvVol": ev,
                    "callMidIv": iv,
                    "putMidIv": iv,
                    "gamma": 0.01,
                    "theta": -0.15,
                    "vega": 0.6,
                    "rho": 0.04,
                    "phi": -0.01,
                    "stockPrice": 500.0,
                    "spotPrice": 500.0,
                    "openInterest": 1000,
                    "volume": 200,
                }
            )
    return rows


def write_strikes(cache_root: Path, *, trade_date: date = SYN_TRADE_DATE) -> Path:
    rows = _strikes_rows(trade_date)
    df = pd.DataFrame(rows)
    key = f"orats-strikes/by-ticker/{SYN_TICKER}/{trade_date.year}.parquet"
    path = cache_root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(df, preserve_index=False)
    sha = hashlib.sha256(b"synthetic-orats-strikes").hexdigest()
    md = dict(table.schema.metadata or {})
    md[b"orats_source_sha256"] = sha.encode()
    md[b"source_written_at"] = datetime(2024, 10, 17, 20, 46, tzinfo=timezone.utc).isoformat().encode()
    table = table.replace_schema_metadata(md)
    pq.write_table(table, path)
    return path


def write_stocks(cache_root: Path, *, year: int = 2024) -> Path:
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([f"{year}-10-15", f"{year}-10-16", f"{year}-10-17"]).date,
            "open": [100.0, 101.0, 102.0],
            "high": [101.5, 102.5, 103.5],
            "low": [99.5, 100.5, 101.5],
            "close": [101.0, 102.0, 103.0],
            "volume": [1_000_000, 1_100_000, 1_200_000],
            "vwap": [100.5, 101.5, 102.5],
        }
    )
    key = f"massive-stocks/by-ticker/{SYN_TICKER}/{year}.parquet"
    path = cache_root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    return path


def write_indices(cache_root: Path, *, year: int = 2024) -> Path:
    df = pd.DataFrame(
        {
            "date": pd.to_datetime([f"{year}-10-15", f"{year}-10-16", f"{year}-10-17"]).date,
            "value": [18.5, 19.0, 17.5],
        }
    )
    key = f"massive-indices/by-symbol/{SYN_INDEX}/{year}.parquet"
    path = cache_root / key
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path)
    return path


def build_all(cache_root: Path) -> dict[str, Path]:
    return {
        "strikes": write_strikes(cache_root),
        "stocks": write_stocks(cache_root),
        "indices": write_indices(cache_root),
    }
