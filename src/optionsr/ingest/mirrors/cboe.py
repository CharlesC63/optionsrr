"""CBOE volatility index daily histories (LOCK-048 am-002 A2 v1).

VIX / VIX3M / VVIX / SKEW full daily histories from CBOE's free CDN
(operator-run fetch; documented for the operator — this module performs NO
network I/O)::

    https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv
    https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX3M_History.csv
    https://cdn.cboe.com/api/global/us_indices/daily_prices/VVIX_History.csv
    https://cdn.cboe.com/api/global/us_indices/daily_prices/SKEW_History.csv

CSV format: header ``DATE,OPEN,HIGH,LOW,CLOSE`` with ``MM/DD/YYYY`` dates
(older archive extracts use ``YYYY-MM-DD``; both are accepted with EXPLICIT
formats — anything else is a hard error, never NaT-coerced). Some series
(SKEW, VVIX vintages) publish only a close; absent O/H/L parse as NaN.

R9' mapping: ``event_date`` = the index trade date; ``published_at`` = pinned
**23:59:59 US/Eastern on event_date -> UTC** — index closes are computed and
disseminated the same evening; end-of-day is the conservative bound (features
consume at t+1, matching the R9 EOD doctrine).
"""

from __future__ import annotations

import csv
import datetime as dt
import io
from zoneinfo import ZoneInfo

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = ["CBOE_SYMBOLS", "normalize_cboe_history"]

_ET = ZoneInfo("America/New_York")

#: The four vol-complex histories the amendment names.
CBOE_SYMBOLS: tuple[str, ...] = ("VIX", "VIX3M", "VVIX", "SKEW")


def _parse_date(token: str) -> dt.date:
    token = token.strip()
    for fmt in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"cboe: unparseable DATE {token!r} (pinned formats MM/DD/YYYY, YYYY-MM-DD)")


def _num(token: str) -> float:
    token = token.strip()
    return float(token) if token else float("nan")


def normalize_cboe_history(raw: bytes | str, symbol: str) -> pd.DataFrame:
    """One ``{SYMBOL}_History.csv`` payload -> the normalized ``cboe_index`` frame."""
    if symbol not in CBOE_SYMBOLS:
        raise ValueError(f"cboe: unexpected symbol {symbol!r}; pinned set {CBOE_SYMBOLS}")
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    reader = csv.reader(io.StringIO(text))
    header = [c.strip().upper() for c in next(reader)]
    # Two live header shapes: OHLC files (VIX/VIX3M: DATE,OPEN,HIGH,LOW,CLOSE)
    # and single-value files (VVIX/SKEW: DATE,{SYMBOL}) where the symbol column
    # IS the close. Both are accepted; anything else fails loud.
    if header[:1] != ["DATE"] or ("CLOSE" not in header and header != ["DATE", symbol.upper()]):
        raise ValueError(f"cboe {symbol}: unexpected header {header!r}")
    idx = {name: i for i, name in enumerate(header)}
    if "CLOSE" not in idx:
        idx["CLOSE"] = idx[symbol.upper()]

    rows = []
    for rec in reader:
        if not rec or not rec[0].strip():
            continue
        day = _parse_date(rec[idx["DATE"]])
        eod = dt.datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=_ET)
        rows.append(
            {
                "event_date": day.isoformat(),
                "published_at": pd.Timestamp(eod).tz_convert("UTC"),
                "index_symbol": symbol,
                "open": _num(rec[idx["OPEN"]]) if "OPEN" in idx else float("nan"),
                "high": _num(rec[idx["HIGH"]]) if "HIGH" in idx else float("nan"),
                "low": _num(rec[idx["LOW"]]) if "LOW" in idx else float("nan"),
                "close": _num(rec[idx["CLOSE"]]),
            }
        )
    frame = pd.DataFrame(
        rows,
        columns=["event_date", "published_at", "index_symbol", "open", "high", "low", "close"],
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    validate_mirror_frame(frame, "cboe_index")
    return frame
