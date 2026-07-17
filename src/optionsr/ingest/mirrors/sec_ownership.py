"""EDGAR Form 4 (insider transactions) + 13F (institutional holdings) mirrors.

LOCK-048 am-002 A2 #6 companions. Real sources (operator-run fetch; documented
for the operator — this module performs NO network I/O):

* Discovery: the same quarterly ``master.idx`` as the 8-K mirror
  (``https://www.sec.gov/Archives/edgar/full-index/{YYYY}/QTR{n}/master.idx``),
  filtered to form types ``4`` / ``4/A`` and ``13F-HR`` / ``13F-HR/A``.
* Form 4 payload: the ownership XML inside the filing
  (``https://www.sec.gov/Archives/{filename}``; primary doc
  ``ownershipDocument`` XML) — issuer CIK/ticker, reporting-owner CIK,
  non-derivative and derivative transaction tables.
* 13F payload: the information-table XML
  (namespace ``http://www.sec.gov/edgar/document/thirteenf/informationtable``)
  — one ``infoTable`` per (issuer, cusip, share class). NOTE: since the
  2023-01 amendments the ``value`` field is whole DOLLARS; older filings
  reported THOUSANDS. The fetch driver passes the filing period so the
  normalizer applies the pinned cutover (period >= 2023-01-01 -> dollars,
  else value * 1000).
* Acceptance timestamps come from each filing's SGML header
  (:func:`optionsr.ingest.mirrors.sec_8k.parse_sgml_header` — shared parser).

R9' mapping: Form 4 ``event_date`` = transactionDate (the insider's trade
date); 13F ``event_date`` = periodOfReport (quarter end). ``published_at`` =
the filing's ACCEPTANCE-DATETIME (ET -> UTC) in both cases — an insider trade
is knowable to the market only at FILING time (up to 2 business days after the
trade; 13Fs up to 45 days after quarter end), which is exactly the look-ahead
the rail exists to block.
"""

from __future__ import annotations

import datetime as dt
import xml.etree.ElementTree as ET

import pandas as pd

from optionsr.ingest.mirrors.schemas import validate_mirror_frame

__all__ = ["normalize_13f", "normalize_form4"]

#: 13F value-units cutover (SEC 2023 amendments): periods on/after this date
#: report whole dollars; earlier periods report thousands.
THIRTEENF_DOLLARS_FROM = dt.date(2023, 1, 1)


def _local(tag: str) -> str:
    """Namespace-agnostic local tag name."""
    return tag.rsplit("}", 1)[-1]


def _find_text(node: ET.Element, path: list[str]) -> str | None:
    """Descend by local names; return stripped text or None."""
    current = [node]
    for name in path:
        nxt: list[ET.Element] = []
        for c in current:
            nxt.extend(ch for ch in c if _local(ch.tag) == name)
        current = nxt
        if not current:
            return None
    text = current[0].text
    return text.strip() if text and text.strip() else None


def normalize_form4(
    xml_payloads: list[tuple[str, bytes | str, pd.Timestamp]],
) -> pd.DataFrame:
    """(accession, ownershipDocument XML, acceptance UTC) triples -> ``form4`` frame.

    Both transaction tables are read (``is_derivative`` distinguishes them).
    ``txn_seq`` is the transaction's 0-based ordinal within the filing document
    (non-derivative table first, then derivative, each in document order) — the
    deterministic primary-key tail, so two otherwise-identical transactions
    (same code, size and day at different prices — legal and real) are both
    kept. A transaction without a date is a hard error; a missing price (gifts,
    some option exercises) is NaN, never zero-imputed.
    """
    rows = []
    for accession, payload, published_at in xml_payloads:
        if published_at.tzinfo is None:
            raise ValueError(f"form4 {accession}: acceptance timestamp must be tz-aware")
        root = ET.fromstring(payload if isinstance(payload, str) else payload.decode())
        issuer_cik = _find_text(root, ["issuer", "issuerCik"])
        issuer_ticker = _find_text(root, ["issuer", "issuerTradingSymbol"]) or ""
        owner_cik = _find_text(root, ["reportingOwner", "reportingOwnerId", "rptOwnerCik"])
        if issuer_cik is None or owner_cik is None:
            raise ValueError(f"form4 {accession}: issuer/owner CIK missing")
        txn_seq = 0
        for is_deriv in (False, True):
            txn_name = "derivativeTransaction" if is_deriv else "nonDerivativeTransaction"
            for txn in root.iter():
                if _local(txn.tag) != txn_name:
                    continue
                tdate = _find_text(txn, ["transactionDate", "value"])
                if tdate is None:
                    raise ValueError(f"form4 {accession}: transaction without a date")
                shares = _find_text(txn, ["transactionAmounts", "transactionShares", "value"])
                price = _find_text(txn, ["transactionAmounts", "transactionPricePerShare", "value"])
                rows.append(
                    {
                        "event_date": dt.date.fromisoformat(tdate).isoformat(),
                        "published_at": published_at.tz_convert("UTC"),
                        "issuer_cik": int(issuer_cik),
                        "issuer_ticker": issuer_ticker.upper(),
                        "reporting_owner_cik": int(owner_cik),
                        "accession": accession,
                        "txn_seq": txn_seq,
                        "transaction_code": _find_text(
                            txn, ["transactionCoding", "transactionCode"]
                        )
                        or "",
                        "acquired_disposed": _find_text(
                            txn,
                            [
                                "transactionAmounts",
                                "transactionAcquiredDisposedCode",
                                "value",
                            ],
                        )
                        or "",
                        "shares": float(shares) if shares is not None else float("nan"),
                        "price_per_share": float(price) if price is not None else float("nan"),
                        "is_derivative": is_deriv,
                    }
                )
                txn_seq += 1
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_date",
            "published_at",
            "issuer_cik",
            "issuer_ticker",
            "reporting_owner_cik",
            "accession",
            "txn_seq",
            "transaction_code",
            "acquired_disposed",
            "shares",
            "price_per_share",
            "is_derivative",
        ],
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    validate_mirror_frame(frame, "form4")
    return frame.reset_index(drop=True)


def normalize_13f(
    info_table_xml: bytes | str,
    *,
    accession: str,
    manager_cik: int,
    period_of_report: dt.date,
    published_at: pd.Timestamp,
) -> pd.DataFrame:
    """One 13F information-table XML -> the ``form13f`` frame.

    ``value`` is normalized to whole dollars via the pinned 2023 cutover (see
    module docstring). Rows aggregate duplicates on (cusip, share_type) —
    managers may split a position across discretion buckets; the mirror keeps
    the SUM (documented, deterministic).
    """
    if published_at.tzinfo is None:
        raise ValueError(f"form13f {accession}: acceptance timestamp must be tz-aware")
    root = ET.fromstring(
        info_table_xml if isinstance(info_table_xml, str) else info_table_xml.decode()
    )
    in_thousands = period_of_report < THIRTEENF_DOLLARS_FROM
    rows = []
    for node in root.iter():
        if _local(node.tag) != "infoTable":
            continue
        cusip = _find_text(node, ["cusip"])
        value = _find_text(node, ["value"])
        shares = _find_text(node, ["shrsOrPrnAmt", "sshPrnamt"])
        if cusip is None or value is None or shares is None:
            raise ValueError(f"form13f {accession}: infoTable missing cusip/value/shares")
        rows.append(
            {
                "event_date": period_of_report.isoformat(),
                "published_at": published_at.tz_convert("UTC"),
                "manager_cik": int(manager_cik),
                "accession": accession,
                "issuer_name": _find_text(node, ["nameOfIssuer"]) or "",
                "cusip": cusip,
                "value_usd": float(value) * (1000.0 if in_thousands else 1.0),
                "shares": float(shares),
                "share_type": _find_text(node, ["shrsOrPrnAmt", "sshPrnamtType"]) or "SH",
            }
        )
    frame = pd.DataFrame(
        rows,
        columns=[
            "event_date",
            "published_at",
            "manager_cik",
            "accession",
            "issuer_name",
            "cusip",
            "value_usd",
            "shares",
            "share_type",
        ],
    )
    frame["published_at"] = pd.to_datetime(frame["published_at"], utc=True).astype(
        "datetime64[us, UTC]"
    )
    if len(frame):
        frame = (
            frame.groupby(
                [
                    "event_date",
                    "manager_cik",
                    "accession",
                    "cusip",
                    "share_type",
                ],
                as_index=False,
                sort=True,
            )
            .agg(
                published_at=("published_at", "first"),
                issuer_name=("issuer_name", "first"),
                value_usd=("value_usd", "sum"),
                shares=("shares", "sum"),
            )
            .reset_index(drop=True)
        )
    validate_mirror_frame(frame, "form13f")
    return frame
