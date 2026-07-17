"""EDGAR 8-K Item 2.02 earnings-results index (LOCK-048 am-002 A2 #5).

The $0 historical event-timing solve: realized earnings announcement dates +
filing timestamps, Aug 2004 -> present (Item 2.02 "Results of Operations and
Financial Condition" exists since the 2004-08-23 8-K modernization),
survivorship-free because EDGAR indexes every registrant that ever filed.

Real sources (operator-run fetch; documented for the operator — this module
performs NO network I/O):

* Quarterly bulk form index (pipe-delimited ``master.idx``)::

      https://www.sec.gov/Archives/edgar/full-index/{YYYY}/QTR{1-4}/master.idx

  Format: preamble lines, then a dashed separator, then rows
  ``CIK|Company Name|Form Type|Date Filed|Filename``. Filter ``Form Type``
  to ``8-K`` / ``8-K/A``.

* Per-filing SGML header (item codes + acceptance timestamp)::

      https://www.sec.gov/Archives/{Filename from the index}

  The submission ``.txt`` header carries ``<ACCEPTANCE-DATETIME>YYYYMMDDHHMMSS``
  (US/Eastern), ``CONFORMED PERIOD OF REPORT: YYYYMMDD`` (the event date — for
  an earnings 8-K, the announcement date), ``FILED AS OF DATE``, and one
  ``ITEM INFORMATION:`` line per item (modern headers) and/or numeric
  ``<ITEMS>2.02`` tags. SEC fair-access rules: declared User-Agent, <= 10 req/s.

R9' mapping: ``event_date`` = CONFORMED PERIOD OF REPORT; ``published_at`` =
ACCEPTANCE-DATETIME (ET) converted to UTC. **Conservative fallback (pinned):**
filings without an acceptance stamp (some pre-2005 headers) get
``published_at = FILED-AS-OF date 23:59:59 US/Eastern`` — never earlier than
reality, so the rail can only under-admit, never leak.
"""

from __future__ import annotations

import datetime as dt
import re
from zoneinfo import ZoneInfo

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = [
    "EARNINGS_ITEM",
    "ITEM_TEXT_TO_CODE",
    "normalize_8k",
    "parse_master_index",
    "parse_sgml_header",
]

_ET = ZoneInfo("America/New_York")

#: The earnings-results item code (8-K Item 2.02, effective 2004-08-23).
EARNINGS_ITEM = "2.02"

#: Modern SGML headers spell items as text; map the ones the mirror keys on.
#: Unmapped texts are retained verbatim (never dropped silently).
ITEM_TEXT_TO_CODE: dict[str, str] = {
    "Results of Operations and Financial Condition": "2.02",
    "Financial Statements and Exhibits": "9.01",
    "Regulation FD Disclosure": "7.01",
    "Other Events": "8.01",
    "Departure of Directors or Certain Officers; Election of Directors; "
    "Appointment of Certain Officers; Compensatory Arrangements of Certain Officers": "5.02",
    "Entry into a Material Definitive Agreement": "1.01",
    "Completion of Acquisition or Disposition of Assets": "2.01",
}

_ITEMS_TAG_RE = re.compile(r"<ITEMS>\s*([0-9]+\.[0-9]+)")
_ITEM_INFO_RE = re.compile(r"^ITEM INFORMATION:\s*(.+?)\s*$", re.MULTILINE)
_ACCEPTANCE_RE = re.compile(r"<ACCEPTANCE-DATETIME>\s*(\d{14})")
_PERIOD_RE = re.compile(r"CONFORMED PERIOD OF REPORT:\s*(\d{8})")
_FILED_RE = re.compile(r"FILED AS OF DATE:\s*(\d{8})")
_ACCESSION_RE = re.compile(r"ACCESSION NUMBER:\s*(\S+)")
_FORM_TYPE_RE = re.compile(r"CONFORMED SUBMISSION TYPE:\s*(\S+)")


def parse_master_index(text: str, *, forms: tuple[str, ...] = ("8-K", "8-K/A")) -> pd.DataFrame:
    """Parse an EDGAR quarterly ``master.idx`` into (cik, company, form, filed, filename).

    Rows before the dashed separator are preamble; data rows are pipe-delimited
    with exactly five fields. Only *forms* are kept. A malformed data row is a
    hard error (the index format is a published contract; never coerced).
    """
    lines = text.splitlines()
    try:
        start = next(i for i, ln in enumerate(lines) if set(ln.strip()) == {"-"} and ln.strip())
    except StopIteration:
        raise ValueError("master.idx: dashed separator not found — not an EDGAR index") from None
    rows = []
    for ln in lines[start + 1 :]:
        if not ln.strip():
            continue
        parts = ln.split("|")
        if len(parts) != 5:
            raise ValueError(f"master.idx: malformed row (expected 5 pipe fields): {ln!r}")
        cik, company, form, filed, filename = (p.strip() for p in parts)
        if form not in forms:
            continue
        rows.append(
            {
                "cik": int(cik),
                "company_name": company,
                "form_type": form,
                "filing_date": dt.datetime.strptime(filed, "%Y-%m-%d").date().isoformat(),
                "filename": filename,
            }
        )
    return pd.DataFrame(
        rows, columns=["cik", "company_name", "form_type", "filing_date", "filename"]
    )


def parse_sgml_header(text: str) -> dict[str, object]:
    """Extract the R9'-relevant fields from one filing's SGML header.

    Returns accession, form_type, item codes (numeric ``<ITEMS>`` tags union
    the mapped ``ITEM INFORMATION`` texts), event_date (period of report),
    filing_date, and published_at (acceptance ET -> UTC; pinned conservative
    fallback = filing date 23:59:59 ET when no acceptance stamp exists).
    """
    accession_m = _ACCESSION_RE.search(text)
    if accession_m is None:
        raise ValueError("SGML header: ACCESSION NUMBER not found")
    filed_m = _FILED_RE.search(text)
    if filed_m is None:
        raise ValueError("SGML header: FILED AS OF DATE not found")
    filing_date = dt.datetime.strptime(filed_m.group(1), "%Y%m%d").date()

    codes: list[str] = list(dict.fromkeys(_ITEMS_TAG_RE.findall(text)))
    for item_text in _ITEM_INFO_RE.findall(text):
        code = ITEM_TEXT_TO_CODE.get(item_text)
        token = code if code is not None else item_text
        if token not in codes:
            codes.append(token)

    acceptance_m = _ACCEPTANCE_RE.search(text)
    if acceptance_m is not None:
        naive = dt.datetime.strptime(acceptance_m.group(1), "%Y%m%d%H%M%S")
        published = naive.replace(tzinfo=_ET)
    else:
        # Pinned conservative fallback: end of the filing day, US/Eastern.
        published = dt.datetime(
            filing_date.year, filing_date.month, filing_date.day, 23, 59, 59, tzinfo=_ET
        )

    period_m = _PERIOD_RE.search(text)
    event_date = (
        dt.datetime.strptime(period_m.group(1), "%Y%m%d").date()
        if period_m is not None
        else filing_date  # rare headers omit the period; the filing date bounds it
    )
    form_m = _FORM_TYPE_RE.search(text)
    return {
        "accession": accession_m.group(1),
        "form_type": form_m.group(1) if form_m else "8-K",
        "items": codes,
        "event_date": event_date.isoformat(),
        "filing_date": filing_date.isoformat(),
        "published_at": pd.Timestamp(published).tz_convert("UTC"),
    }


def normalize_8k(index: pd.DataFrame, headers: dict[str, str]) -> pd.DataFrame:
    """(index rows, filename -> SGML header text) -> the normalized ``sec_8k`` frame.

    A filename present in *index* but absent from *headers* is a hard error —
    a silently-missing header would silently drop an earnings event.
    """
    rows = []
    for r in index.itertuples(index=False):
        if r.filename not in headers:
            raise ValueError(f"sec_8k: no SGML header supplied for {r.filename!r}")
        h = parse_sgml_header(headers[r.filename])
        items = list(h["items"])  # type: ignore[arg-type]
        rows.append(
            {
                "event_date": h["event_date"],
                "published_at": h["published_at"],
                "cik": int(r.cik),
                "company_name": str(r.company_name),
                "form_type": str(h["form_type"]),
                "accession": str(h["accession"]),
                "items": ",".join(items),
                "is_item_2_02": EARNINGS_ITEM in items,
                "filing_date": h["filing_date"],
            }
        )
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_date",
            "published_at",
            "cik",
            "company_name",
            "form_type",
            "accession",
            "items",
            "is_item_2_02",
            "filing_date",
        ],
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    validate_mirror_frame(frame, "sec_8k")
    return frame
