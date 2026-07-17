"""FINRA short-sale mirrors: Reg SHO daily, short interest, ATS weekly.

Three normalizers, one module — the FINRA members of the unnumbered LOCK-048
am-002 A2 v1 set (#5/#6 are the two v2 EDGAR additions). Real sources
(operator-run fetch; documented for the operator — this module performs NO
network I/O):

* **Reg SHO daily short-sale volume** (consolidated NMS)::

      https://cdn.finra.org/equity/regsho/daily/CNMSshvol{YYYYMMDD}.txt

  Pipe-delimited ``Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market``
  with a trailing record-count line. Published the SAME evening as the trade
  date -> ``published_at`` pinned to 23:59:59 US/Eastern on the trade date.

* **Equity short interest** (bi-monthly, mid/EOM settlement)::

      https://api.finra.org/data/group/otcMarket/name/equityShortInterest
      (or the legacy file browser: FINRA equity short-interest downloads)

  Key fields: settlement date, symbol, current short position, average daily
  volume, days to cover. THE FILE CARRIES NO PUBLICATION TIMESTAMP — FINRA
  disseminates on its published schedule ~2 weeks after settlement. The
  normalizer therefore REQUIRES ``dissemination_date`` (from FINRA's schedule
  page, https://www.finra.org/filing-reporting/regulatory-filing-systems/
  short-interest) — explicit beats guessed; there is no default.

* **ATS weekly transparency** (OTC Transparency data)::

      https://api.finra.org/data/group/otcMarket/name/weeklySummary

  ISSUE-LEVEL weekly share/trade totals per (symbol, tier, week) — the
  ``weeklySummary`` aggregate dataset, which is what the operator MUST feed
  this normalizer. The per-venue ATS/MPID breakdown FINRA also publishes
  (``weeklyDownloadDetails``) is deliberately OUT OF SCOPE for the pinned
  schema — its (ATS, symbol, week) grain would collide on the
  (ticker, event_date, tier) primary key and fail PK validation loudly;
  admitting it is a column/grain addition and therefore a further LOCK
  amendment (am-002 condition 4). Disseminated on a 2-week (Tier 1 NMS) /
  4-week (Tier 2 / OTCE) delay. Same rule: ``published_date`` is REQUIRED
  from FINRA's dissemination calendar.

R9' mapping: ``event_date`` = trade date / settlement date / week start;
``published_at`` = same-evening pin (Reg SHO) or the REQUIRED operator-supplied
dissemination date pinned to 23:59:59 US/Eastern -> UTC.
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = [
    "normalize_ats_weekly",
    "normalize_regsho_daily",
    "normalize_short_interest",
]

_ET = ZoneInfo("America/New_York")


def _eod_et_utc(day: dt.date) -> pd.Timestamp:
    eod = dt.datetime(day.year, day.month, day.day, 23, 59, 59, tzinfo=_ET)
    return pd.Timestamp(eod).tz_convert("UTC")


def _finish(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    validate_mirror_frame(frame, source)
    return frame.reset_index(drop=True)


def normalize_regsho_daily(raw: bytes | str) -> pd.DataFrame:
    """One ``CNMSshvol{YYYYMMDD}.txt`` payload -> the ``finra_regsho`` frame."""
    text = raw.decode("utf-8-sig") if isinstance(raw, bytes) else raw
    lines = [ln for ln in text.splitlines() if ln.strip()]
    header = [c.strip() for c in lines[0].split("|")]
    expected = ["Date", "Symbol", "ShortVolume", "ShortExemptVolume", "TotalVolume", "Market"]
    if header != expected:
        raise ValueError(f"finra_regsho: header drift {header!r}; pinned {expected!r}")
    rows = []
    for ln in lines[1:]:
        parts = [p.strip() for p in ln.split("|")]
        if len(parts) == 1:  # trailing record-count line
            continue
        if len(parts) != len(expected):
            raise ValueError(f"finra_regsho: malformed row {ln!r}")
        day = dt.datetime.strptime(parts[0], "%Y%m%d").date()
        rows.append(
            {
                "event_date": day.isoformat(),
                "published_at": _eod_et_utc(day),  # same-evening publication pin
                "ticker": parts[1],
                "short_volume": int(parts[2]),
                "short_exempt_volume": int(parts[3]),
                "total_volume": int(parts[4]),
                "market": parts[5],
            }
        )
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_date",
            "published_at",
            "ticker",
            "short_volume",
            "short_exempt_volume",
            "total_volume",
            "market",
        ],
    )
    return _finish(frame, "finra_regsho")


def normalize_short_interest(records: pd.DataFrame, *, dissemination_date: dt.date) -> pd.DataFrame:
    """Parsed short-interest records -> the ``finra_short_interest`` frame.

    ``records`` columns (the FINRA API field names, pinned):
    ``settlementDate`` (YYYY-MM-DD), ``symbolCode``,
    ``currentShortPositionQuantity``, ``averageDailyVolumeQuantity``,
    ``daysToCoverQuantity``. ``dissemination_date`` is REQUIRED — the file
    carries no publication stamp and the rail never defaults one.
    """
    required = [
        "settlementDate",
        "symbolCode",
        "currentShortPositionQuantity",
        "averageDailyVolumeQuantity",
        "daysToCoverQuantity",
    ]
    missing = [c for c in required if c not in records.columns]
    if missing:
        raise ValueError(f"finra_short_interest: missing input columns {missing}")
    settle = pd.to_datetime(records["settlementDate"], format="%Y-%m-%d", errors="raise")
    if (dissemination_date.isoformat() < settle.dt.strftime("%Y-%m-%d")).any():
        raise ValueError(
            "finra_short_interest: dissemination_date precedes a settlement date — "
            "publication cannot predate the event; check FINRA's schedule."
        )
    frame = pd.DataFrame(
        {
            "event_date": settle.dt.strftime("%Y-%m-%d"),
            "published_at": _eod_et_utc(dissemination_date),
            "ticker": records["symbolCode"].astype(str),
            "short_interest_shares": records["currentShortPositionQuantity"].astype("int64"),
            "avg_daily_volume": records["averageDailyVolumeQuantity"].astype("int64"),
            "days_to_cover": records["daysToCoverQuantity"].astype("float64"),
        }
    )
    return _finish(frame, "finra_short_interest")


def normalize_ats_weekly(records: pd.DataFrame, *, published_date: dt.date) -> pd.DataFrame:
    """Parsed ATS weekly records -> the ``finra_ats`` frame.

    ``records`` columns (FINRA weekly-summary field names, pinned):
    ``weekStartDate`` (YYYY-MM-DD), ``issueSymbolIdentifier``,
    ``totalWeeklyShareQuantity``, ``totalWeeklyTradeCount``, ``tierIdentifier``.
    ``published_date`` is REQUIRED (FINRA's 2/4-week dissemination delay).
    """
    required = [
        "weekStartDate",
        "issueSymbolIdentifier",
        "totalWeeklyShareQuantity",
        "totalWeeklyTradeCount",
        "tierIdentifier",
    ]
    missing = [c for c in required if c not in records.columns]
    if missing:
        raise ValueError(f"finra_ats: missing input columns {missing}")
    week = pd.to_datetime(records["weekStartDate"], format="%Y-%m-%d", errors="raise")
    if (published_date.isoformat() < week.dt.strftime("%Y-%m-%d")).any():
        raise ValueError(
            "finra_ats: published_date precedes a week start — publication cannot "
            "predate the event; check FINRA's dissemination calendar."
        )
    frame = pd.DataFrame(
        {
            "event_date": week.dt.strftime("%Y-%m-%d"),
            "published_at": _eod_et_utc(published_date),
            "ticker": records["issueSymbolIdentifier"].astype(str),
            "total_weekly_shares": records["totalWeeklyShareQuantity"].astype("int64"),
            "total_weekly_trades": records["totalWeeklyTradeCount"].astype("int64"),
            "tier": records["tierIdentifier"].astype(str),
        }
    )
    return _finish(frame, "finra_ats")
