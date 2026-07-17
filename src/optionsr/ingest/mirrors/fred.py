"""FRED market-observed series mirror, vintage-stamped (LOCK-048 am-002 A2 #3).

Real source (operator-run fetch; documented for the operator — this module
performs NO network I/O): the FRED/ALFRED observations API::

    https://api.stlouisfed.org/fred/series/observations
        ?series_id={SERIES}&api_key={KEY}&file_type=json
        &realtime_start=1776-07-04&realtime_end=9999-12-31

The realtime range request returns EVERY vintage of every observation:
``{"observations": [{"realtime_start": "2013-06-26", "realtime_end": ...,
"date": "2013-01-01", "value": "157.3"}, ...]}``. ``realtime_start`` is the
date the value (or revision) became publicly available — the ALFRED vintage.
Missing values arrive as the literal string ``"."``.

R9' mapping: ``event_date`` = observation ``date``; ``published_at`` =
``realtime_start`` pinned to **23:59:59 US/Eastern of that date -> UTC**
(conservative: FRED stamps the vintage date, not an intraday release time, so
the mirror admits the value only once the vintage day has fully ended — the
rail can under-admit by hours, never leak). Every vintage is kept (one row per
(series, date, vintage)); a feature at t sees the latest vintage with
``published_at <= t``, exactly the ALFRED real-time semantics.

Series selection is operator-declared at run time (market-observed series per
the amendment — e.g. DGS10, T10Y2Y, BAMLH0A0HYM2, VIXCLS cross-checks); this
module is series-agnostic.
"""

from __future__ import annotations

import datetime as dt
import json
from zoneinfo import ZoneInfo

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = ["normalize_fred"]

_ET = ZoneInfo("America/New_York")


def _vintage_published_at(realtime_start: str) -> pd.Timestamp:
    d = dt.date.fromisoformat(realtime_start)
    eod = dt.datetime(d.year, d.month, d.day, 23, 59, 59, tzinfo=_ET)
    return pd.Timestamp(eod).tz_convert("UTC")


def normalize_fred(raw: bytes | str, series_id: str) -> pd.DataFrame:
    """One ALFRED observations payload -> the normalized ``fred`` frame.

    Missing-value vintages (``value == "."``) are DROPPED with their identity
    intact in the vintage chain — a later real vintage for the same date is a
    separate row. A vintage lacking ``realtime_start`` is a hard error (the
    rail cannot stamp it).
    """
    doc = json.loads(raw)
    rows = []
    for obs in doc["observations"]:
        rt = obs.get("realtime_start")
        if not rt:
            raise ValueError(f"fred {series_id}: observation without realtime_start: {obs!r}")
        if str(obs["value"]).strip() == ".":
            continue
        rows.append(
            {
                "event_date": dt.date.fromisoformat(str(obs["date"])).isoformat(),
                "published_at": _vintage_published_at(str(rt)),
                "series_id": series_id,
                "value": float(obs["value"]),
                "realtime_start": str(rt),
            }
        )
    frame = pd.DataFrame(
        rows, columns=["event_date", "published_at", "series_id", "value", "realtime_start"]
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    frame = frame.drop_duplicates(subset=["series_id", "event_date", "realtime_start"])
    validate_mirror_frame(frame, "fred")
    return frame.reset_index(drop=True)
