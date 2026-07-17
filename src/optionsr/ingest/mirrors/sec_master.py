"""EDGAR security master — point-in-time snapshots (LOCK-048 am-002 A2 #6).

Company tickers + SIC classification + shares outstanding, snapshotted
POINT-IN-TIME per mirror run: each run appends one dated snapshot under
``mirrors/sec_master/snapshot_date=YYYY-MM-DD/``; readers pick the latest
snapshot with ``snapshot_date <= t``
(:meth:`optionsr.ingest.mirrors.rail.MirrorReader.load_security_master`).
Enables sector maps for cross-sectional neutralization and TRUE share
turnover (the A1b ``dollar_vol_pctile_21d`` proxy retires once this lands).

Real sources (operator-run fetch; documented for the operator — this module
performs NO network I/O):

* Ticker <-> CIK map: ``https://www.sec.gov/files/company_tickers.json`` —
  ``{"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."}, ...}``.
* SIC classification: ``https://data.sec.gov/submissions/CIK{cik:010d}.json``
  — fields ``sic`` / ``sicDescription``.
* Shares outstanding:
  ``https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json`` — fact
  ``facts.dei.EntityCommonStockSharesOutstanding.units.shares``: a list of
  ``{"end": ..., "val": ..., "filed": ..., "form": ...}`` observations.

**PIT fact selection (pinned):** for a snapshot dated D, the shares fact used
is the one with the latest ``filed <= D`` (tie-break: latest ``end``, then
largest ``val`` for determinism). Facts filed after D are invisible to the D
snapshot even when the payload carries them — the snapshot is honest about
what was knowable on D.

R9' mapping: ``event_date = snapshot_date``; ``published_at`` = the mirror
run's fetch instant (UTC) — a snapshot is knowable only once it was taken.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Any

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = [
    "build_snapshot",
    "parse_company_tickers",
    "select_pit_shares_fact",
]


def parse_company_tickers(raw: bytes | str) -> pd.DataFrame:
    """``company_tickers.json`` -> (cik, ticker, company_name) frame."""
    doc = json.loads(raw)
    rows = [
        {
            "cik": int(entry["cik_str"]),
            "ticker": str(entry["ticker"]).upper(),
            "company_name": str(entry["title"]),
        }
        for entry in doc.values()
    ]
    return pd.DataFrame(rows, columns=["cik", "ticker", "company_name"])


def select_pit_shares_fact(
    companyfacts: dict[str, Any], snapshot_date: dt.date
) -> tuple[float, str, str] | None:
    """(val, end, filed) of the PIT-selected dei shares-outstanding fact, or None.

    Latest ``filed <= snapshot_date``; ties broken by latest ``end`` then
    largest ``val`` (deterministic). None when the entity has no dei shares
    fact filed on or before the snapshot date.
    """
    try:
        obs = companyfacts["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"]
    except (KeyError, TypeError):
        return None
    cutoff = snapshot_date.isoformat()
    eligible = [o for o in obs if str(o.get("filed", "")) and str(o["filed"]) <= cutoff]
    if not eligible:
        return None
    pick = max(eligible, key=lambda o: (str(o["filed"]), str(o.get("end", "")), float(o["val"])))
    return float(pick["val"]), str(pick.get("end", "")), str(pick["filed"])


def build_snapshot(
    tickers: pd.DataFrame,
    submissions: dict[int, dict[str, Any]],
    companyfacts: dict[int, dict[str, Any]],
    *,
    snapshot_date: dt.date,
    fetched_at_utc: pd.Timestamp,
) -> pd.DataFrame:
    """Assemble one point-in-time ``sec_master`` snapshot frame.

    Args:
        tickers: from :func:`parse_company_tickers`.
        submissions: cik -> parsed submissions JSON (for ``sic``/``sicDescription``);
            an absent cik yields empty SIC fields (EDGAR carries shells with no
            submissions doc — recorded, not fatal).
        companyfacts: cik -> parsed companyfacts JSON; absent cik or absent dei
            fact yields NaN shares (honest missing, never imputed).
        snapshot_date: the run's as-of date (label of the snapshot partition).
        fetched_at_utc: tz-aware fetch instant; becomes ``published_at``.
    """
    if fetched_at_utc.tzinfo is None:
        raise ValueError("fetched_at_utc must be tz-aware (stored UTC)")
    label = snapshot_date.isoformat()
    rows = []
    for r in tickers.itertuples(index=False):
        sub = submissions.get(int(r.cik), {})
        fact = select_pit_shares_fact(companyfacts.get(int(r.cik), {}), snapshot_date)
        shares, end, filed = fact if fact is not None else (float("nan"), "", "")
        rows.append(
            {
                "event_date": label,
                "published_at": fetched_at_utc,
                "snapshot_date": label,
                "cik": int(r.cik),
                "ticker": str(r.ticker),
                "company_name": str(r.company_name),
                "sic": str(sub.get("sic", "") or ""),
                "sic_description": str(sub.get("sicDescription", "") or ""),
                "shares_outstanding": shares,
                "shares_asof": end,
                "shares_filed": filed,
            }
        )
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_date",
            "published_at",
            "snapshot_date",
            "cik",
            "ticker",
            "company_name",
            "sic",
            "sic_description",
            "shares_outstanding",
            "shares_asof",
            "shares_filed",
        ],
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    validate_mirror_frame(frame, "sec_master")
    return frame
