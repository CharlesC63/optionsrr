"""Per-source normalizers: hermetic fixtures shaped like the real payloads.

Every test proves the same contract: fixture bytes -> normalized frame that
(a) carries the R9' rail pair ``(event_date, published_at)``, (b) passes the
pinned :func:`validate_mirror_frame` contract, and (c) stamps ``published_at``
with the documented conversion (EDGAR acceptance ET->UTC, ALFRED vintage /
same-evening EOD-ET pins, FINRA schedule dates). No network anywhere.
"""

from __future__ import annotations

import datetime as dt

import pandas as pd
import pytest

from optionsr.ingest.mirrors import cboe, finra, fred, sec_8k, sec_master, sec_ownership
from optionsr.ingest.mirrors.rail import require_rail
from optionsr.ingest.mirrors.schemas import MIRROR_SOURCES, validate_mirror_frame

# --------------------------------------------------------------------------
# SEC 8-K Item 2.02 — the earnings-event index
# --------------------------------------------------------------------------

_MASTER_IDX = """Description:           Master Index of EDGAR Dissemination Feed
Last Data Received:    March 31, 2024
Anonymous FTP:         ftp://ftp.sec.gov/edgar/

CIK|Company Name|Form Type|Date Filed|Filename
--------------------------------------------------------------------------------
320193|Apple Inc.|8-K|2024-02-01|edgar/data/320193/0000320193-24-000006.txt
320193|Apple Inc.|10-K|2024-02-02|edgar/data/320193/0000320193-24-000007.txt
789019|MICROSOFT CORP|8-K/A|2024-01-31|edgar/data/789019/0000789019-24-000010.txt
"""

_AAPL_8K_HEADER = """<SEC-HEADER>0000320193-24-000006.hdr.sgml : 20240201
<ACCEPTANCE-DATETIME>20240201163012
ACCESSION NUMBER:\t\t0000320193-24-000006
CONFORMED SUBMISSION TYPE:\t8-K
PUBLIC DOCUMENT COUNT:\t\t2
CONFORMED PERIOD OF REPORT:\t20240201
ITEM INFORMATION:\t\tResults of Operations and Financial Condition
ITEM INFORMATION:\t\tFinancial Statements and Exhibits
FILED AS OF DATE:\t\t20240201
</SEC-HEADER>
"""

_MSFT_8KA_HEADER = """<SEC-HEADER>0000789019-24-000010.hdr.sgml : 20240131
<ACCEPTANCE-DATETIME>20240131083000
ACCESSION NUMBER:\t\t0000789019-24-000010
CONFORMED SUBMISSION TYPE:\t8-K/A
CONFORMED PERIOD OF REPORT:\t20240130
ITEM INFORMATION:\t\tOther Events
<ITEMS>8.01
FILED AS OF DATE:\t\t20240131
</SEC-HEADER>
"""


def test_master_index_parses_and_filters_to_8k() -> None:
    idx = sec_8k.parse_master_index(_MASTER_IDX)
    assert len(idx) == 2  # the 10-K row is filtered out
    assert idx["form_type"].tolist() == ["8-K", "8-K/A"]
    assert idx["cik"].tolist() == [320193, 789019]


def test_8k_normalizes_with_acceptance_timestamp_et_to_utc() -> None:
    idx = sec_8k.parse_master_index(_MASTER_IDX)
    frame = sec_8k.normalize_8k(
        idx,
        {
            "edgar/data/320193/0000320193-24-000006.txt": _AAPL_8K_HEADER,
            "edgar/data/789019/0000789019-24-000010.txt": _MSFT_8KA_HEADER,
        },
    )
    validate_mirror_frame(frame, "sec_8k")
    require_rail(frame, "sec_8k")
    aapl = frame[frame["cik"] == 320193].iloc[0]
    # 2024-02-01 16:30:12 ET (EST, UTC-5) == 21:30:12 UTC.
    assert aapl["published_at"] == pd.Timestamp("2024-02-01 21:30:12", tz="UTC")
    assert aapl["event_date"] == "2024-02-01"
    assert aapl["is_item_2_02"]  # Results of Operations -> 2.02
    assert aapl["items"] == "2.02,9.01"
    msft = frame[frame["cik"] == 789019].iloc[0]
    assert not msft["is_item_2_02"]
    assert msft["items"] == "8.01"
    assert msft["event_date"] == "2024-01-30"  # period of report, not filing date


def test_8k_missing_acceptance_uses_conservative_eod_fallback() -> None:
    header = _AAPL_8K_HEADER.replace("<ACCEPTANCE-DATETIME>20240201163012\n", "")
    parsed = sec_8k.parse_sgml_header(header)
    # Pinned fallback: FILED date 23:59:59 ET == 2024-02-02 04:59:59 UTC.
    assert parsed["published_at"] == pd.Timestamp("2024-02-02 04:59:59", tz="UTC")


def test_8k_missing_header_is_a_hard_error() -> None:
    idx = sec_8k.parse_master_index(_MASTER_IDX)
    with pytest.raises(ValueError, match="no SGML header"):
        sec_8k.normalize_8k(idx, {})


# --------------------------------------------------------------------------
# EDGAR security master — PIT snapshot
# --------------------------------------------------------------------------

_TICKERS_JSON = (
    b'{"0":{"cik_str":320193,"ticker":"AAPL","title":"Apple Inc."},'
    b'"1":{"cik_str":789019,"ticker":"MSFT","title":"MICROSOFT CORP"}}'
)

_AAPL_FACTS = {
    "cik": 320193,
    "facts": {
        "dei": {
            "EntityCommonStockSharesOutstanding": {
                "units": {
                    "shares": [
                        {"end": "2025-10-17", "val": 15.0e9, "filed": "2025-11-01"},
                        {"end": "2026-01-16", "val": 14.9e9, "filed": "2026-02-02"},
                        {"end": "2026-04-17", "val": 14.8e9, "filed": "2026-05-01"},
                    ]
                }
            }
        }
    },
}


def test_pit_shares_fact_selection_respects_filed_dates() -> None:
    # Snapshot 2026-03-01: the May filing is NOT knowable yet.
    got = sec_master.select_pit_shares_fact(_AAPL_FACTS, dt.date(2026, 3, 1))
    assert got == (14.9e9, "2026-01-16", "2026-02-02")
    # Snapshot 2025-10-20: nothing filed yet.
    assert sec_master.select_pit_shares_fact(_AAPL_FACTS, dt.date(2025, 10, 20)) is None


def test_build_snapshot_carries_rail_and_pit_fields() -> None:
    tickers = sec_master.parse_company_tickers(_TICKERS_JSON)
    frame = sec_master.build_snapshot(
        tickers,
        submissions={320193: {"sic": "3571", "sicDescription": "Electronic Computers"}},
        companyfacts={320193: _AAPL_FACTS},
        snapshot_date=dt.date(2026, 3, 1),
        fetched_at_utc=pd.Timestamp("2026-03-01 21:00:00", tz="UTC"),
    )
    validate_mirror_frame(frame, "sec_master")
    require_rail(frame, "sec_master")
    aapl = frame[frame["ticker"] == "AAPL"].iloc[0]
    assert aapl["shares_outstanding"] == 14.9e9  # PIT: the 2026-05-01 filing invisible
    assert aapl["sic"] == "3571"
    msft = frame[frame["ticker"] == "MSFT"].iloc[0]
    assert pd.isna(msft["shares_outstanding"])  # honest missing, never imputed
    assert (frame["snapshot_date"] == "2026-03-01").all()


def test_build_snapshot_refuses_naive_fetch_instant() -> None:
    tickers = sec_master.parse_company_tickers(_TICKERS_JSON)
    with pytest.raises(ValueError, match="tz-aware"):
        sec_master.build_snapshot(
            tickers,
            submissions={},
            companyfacts={},
            snapshot_date=dt.date(2026, 3, 1),
            fetched_at_utc=pd.Timestamp("2026-03-01 21:00:00"),
        )


# --------------------------------------------------------------------------
# FRED / ALFRED vintages
# --------------------------------------------------------------------------

_FRED_JSON = b"""{
  "realtime_start": "1776-07-04", "realtime_end": "9999-12-31",
  "observations": [
    {"realtime_start": "2024-01-03", "realtime_end": "2024-01-04",
     "date": "2024-01-02", "value": "3.95"},
    {"realtime_start": "2024-01-05", "realtime_end": "9999-12-31",
     "date": "2024-01-02", "value": "3.97"},
    {"realtime_start": "2024-01-04", "realtime_end": "9999-12-31",
     "date": "2024-01-03", "value": "."}
  ]
}"""


def test_fred_keeps_every_vintage_and_stamps_the_vintage_date() -> None:
    frame = fred.normalize_fred(_FRED_JSON, "DGS10")
    validate_mirror_frame(frame, "fred")
    require_rail(frame, "fred")
    assert len(frame) == 2  # the "." vintage is dropped
    first = frame.iloc[0]
    # Vintage 2024-01-03, pinned EOD ET (EST, UTC-5) -> 2024-01-04 04:59:59 UTC.
    assert first["published_at"] == pd.Timestamp("2024-01-04 04:59:59", tz="UTC")
    assert first["event_date"] == "2024-01-02"
    assert first["value"] == 3.95
    # The revision is a SEPARATE row with its own later vintage stamp.
    second = frame.iloc[1]
    assert second["value"] == 3.97
    assert second["published_at"] > first["published_at"]


def test_fred_vintage_without_realtime_start_is_a_hard_error() -> None:
    bad = b'{"observations": [{"date": "2024-01-02", "value": "3.95"}]}'
    with pytest.raises(ValueError, match="realtime_start"):
        fred.normalize_fred(bad, "DGS10")


# --------------------------------------------------------------------------
# CBOE vol indices
# --------------------------------------------------------------------------

_VIX_CSV = b"""DATE,OPEN,HIGH,LOW,CLOSE
01/02/2024,13.21,14.23,13.10,13.85
01/03/2024,14.01,14.50,13.90,14.04
"""

_SKEW_ISO_CSV = b"""DATE,CLOSE
2024-01-02,145.20
"""


def test_cboe_history_normalizes_with_eod_et_pin() -> None:
    frame = cboe.normalize_cboe_history(_VIX_CSV, "VIX")
    validate_mirror_frame(frame, "cboe_index")
    require_rail(frame, "cboe_index")
    row = frame.iloc[0]
    assert row["event_date"] == "2024-01-02"
    assert row["close"] == 13.85
    # 2024-01-02 23:59:59 ET (EST) == 2024-01-03 04:59:59 UTC.
    assert row["published_at"] == pd.Timestamp("2024-01-03 04:59:59", tz="UTC")


def test_cboe_accepts_iso_dates_and_close_only_files() -> None:
    frame = cboe.normalize_cboe_history(_SKEW_ISO_CSV, "SKEW")
    validate_mirror_frame(frame, "cboe_index")
    assert frame.iloc[0]["event_date"] == "2024-01-02"
    assert pd.isna(frame.iloc[0]["open"])


def test_cboe_accepts_symbol_named_single_value_header() -> None:
    # Live CBOE VVIX/SKEW histories publish DATE,{SYMBOL} — the symbol column
    # IS the close (observed on the real VVIX_History.csv, 2026-07-17).
    frame = cboe.normalize_cboe_history(b"DATE,VVIX\n01/02/2024,91.55\n", "VVIX")
    validate_mirror_frame(frame, "cboe_index")
    assert frame.iloc[0]["close"] == 91.55
    assert pd.isna(frame.iloc[0]["high"])
    # A symbol-named column for the WRONG symbol still fails loud.
    with pytest.raises(ValueError, match="header"):
        cboe.normalize_cboe_history(b"DATE,VVIX\n01/02/2024,91.55\n", "VIX")


def test_cboe_rejects_unknown_symbols_and_headers() -> None:
    with pytest.raises(ValueError, match="pinned set"):
        cboe.normalize_cboe_history(_VIX_CSV, "VIX9D")
    with pytest.raises(ValueError, match="header"):
        cboe.normalize_cboe_history(b"WHEN,PRICE\n01/02/2024,1.0\n", "VIX")


# --------------------------------------------------------------------------
# FINRA
# --------------------------------------------------------------------------

_REGSHO = b"""Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market
20240116|AAPL|1200345|1200|4500678|B,Q,N
20240116|MSFT|800111|0|2100222|B,Q,N
2
"""


def test_regsho_daily_same_evening_publication_pin() -> None:
    frame = finra.normalize_regsho_daily(_REGSHO)
    validate_mirror_frame(frame, "finra_regsho")
    require_rail(frame, "finra_regsho")
    assert len(frame) == 2  # trailing record-count line ignored
    row = frame.iloc[0]
    assert row["event_date"] == "2024-01-16"
    assert row["short_volume"] == 1200345
    assert row["published_at"] == pd.Timestamp("2024-01-17 04:59:59", tz="UTC")


def test_regsho_header_drift_is_a_hard_error() -> None:
    with pytest.raises(ValueError, match="header drift"):
        finra.normalize_regsho_daily(b"Date|Symbol|Short\n20240116|AAPL|1\n")


def test_short_interest_requires_and_applies_dissemination_date() -> None:
    records = pd.DataFrame(
        {
            "settlementDate": ["2024-01-12"],
            "symbolCode": ["AAPL"],
            "currentShortPositionQuantity": [123456789],
            "averageDailyVolumeQuantity": [50000000],
            "daysToCoverQuantity": [2.47],
        }
    )
    frame = finra.normalize_short_interest(records, dissemination_date=dt.date(2024, 1, 25))
    validate_mirror_frame(frame, "finra_short_interest")
    require_rail(frame, "finra_short_interest")
    row = frame.iloc[0]
    assert row["event_date"] == "2024-01-12"  # settlement date
    # Published ~2 weeks later per FINRA's schedule, EOD-ET pinned.
    assert row["published_at"] == pd.Timestamp("2024-01-26 04:59:59", tz="UTC")
    with pytest.raises(ValueError, match="precedes"):
        finra.normalize_short_interest(records, dissemination_date=dt.date(2024, 1, 11))


def test_ats_weekly_requires_and_applies_publication_date() -> None:
    records = pd.DataFrame(
        {
            "weekStartDate": ["2024-01-08"],
            "issueSymbolIdentifier": ["AAPL"],
            "totalWeeklyShareQuantity": [987654321],
            "totalWeeklyTradeCount": [123456],
            "tierIdentifier": ["T1"],
        }
    )
    frame = finra.normalize_ats_weekly(records, published_date=dt.date(2024, 1, 22))
    validate_mirror_frame(frame, "finra_ats")
    require_rail(frame, "finra_ats")
    assert frame.iloc[0]["event_date"] == "2024-01-08"
    assert frame.iloc[0]["published_at"] == pd.Timestamp("2024-01-23 04:59:59", tz="UTC")


# --------------------------------------------------------------------------
# Form 4 + 13F
# --------------------------------------------------------------------------

_FORM4_XML = """<?xml version="1.0"?>
<ownershipDocument>
  <issuer>
    <issuerCik>0000320193</issuerCik>
    <issuerName>Apple Inc.</issuerName>
    <issuerTradingSymbol>AAPL</issuerTradingSymbol>
  </issuer>
  <reportingOwner>
    <reportingOwnerId><rptOwnerCik>0001214156</rptOwnerCik></reportingOwnerId>
  </reportingOwner>
  <nonDerivativeTable>
    <nonDerivativeTransaction>
      <transactionDate><value>2024-01-12</value></transactionDate>
      <transactionCoding><transactionCode>S</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>10000</value></transactionShares>
        <transactionPricePerShare><value>185.64</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
  </nonDerivativeTable>
</ownershipDocument>
"""


def test_form4_event_is_trade_date_but_published_is_filing_acceptance() -> None:
    accepted = pd.Timestamp("2024-01-16 18:05:00", tz="America/New_York")
    frame = sec_ownership.normalize_form4([("0001214156-24-000001", _FORM4_XML, accepted)])
    validate_mirror_frame(frame, "form4")
    require_rail(frame, "form4")
    row = frame.iloc[0]
    assert row["event_date"] == "2024-01-12"  # the insider's trade date
    assert row["published_at"] == pd.Timestamp("2024-01-16 23:05:00", tz="UTC")
    assert row["issuer_ticker"] == "AAPL"
    assert row["transaction_code"] == "S"
    assert row["acquired_disposed"] == "D"
    assert row["shares"] == 10000.0
    assert row["txn_seq"] == 0
    assert not row["is_derivative"]


def test_form4_identical_size_transactions_at_different_prices_both_kept() -> None:
    # Two same-day sales of the SAME size at different prices are legal and
    # real; txn_seq (the document ordinal) keeps both as distinct PK rows.
    twin = _FORM4_XML.replace(
        "</nonDerivativeTable>",
        """<nonDerivativeTransaction>
      <transactionDate><value>2024-01-12</value></transactionDate>
      <transactionCoding><transactionCode>S</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>10000</value></transactionShares>
        <transactionPricePerShare><value>186.10</value></transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>D</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
    </nonDerivativeTransaction>
  </nonDerivativeTable>""",
    )
    accepted = pd.Timestamp("2024-01-16 18:05:00", tz="America/New_York")
    frame = sec_ownership.normalize_form4([("0001214156-24-000001", twin, accepted)])
    validate_mirror_frame(frame, "form4")
    assert len(frame) == 2
    assert frame["txn_seq"].tolist() == [0, 1]
    assert sorted(frame["price_per_share"].tolist()) == [185.64, 186.10]


def test_form4_joint_filing_attributes_every_reporting_owner() -> None:
    # Joint Form 4s (fund + GP filing together) carry multiple reportingOwner
    # blocks; each owner gets a row per transaction (PK includes the owner
    # CIK), so no transaction is misattributed to the first owner only.
    joint = _FORM4_XML.replace(
        "</reportingOwner>",
        """</reportingOwner>
  <reportingOwner>
    <reportingOwnerId><rptOwnerCik>0001214157</rptOwnerCik></reportingOwnerId>
  </reportingOwner>""",
    )
    accepted = pd.Timestamp("2024-01-16 18:05:00", tz="America/New_York")
    frame = sec_ownership.normalize_form4([("0001214156-24-000001", joint, accepted)])
    validate_mirror_frame(frame, "form4")
    assert len(frame) == 2  # one transaction x two owners
    assert sorted(frame["reporting_owner_cik"].tolist()) == [1214156, 1214157]
    assert frame["txn_seq"].tolist() == [0, 0]  # SAME economic transaction
    assert frame["shares"].tolist() == [10000.0, 10000.0]


_13F_XML = """<?xml version="1.0"?>
<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">
  <infoTable>
    <nameOfIssuer>APPLE INC</nameOfIssuer>
    <cusip>037833100</cusip>
    <value>1850000</value>
    <shrsOrPrnAmt><sshPrnamt>10000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
  </infoTable>
  <infoTable>
    <nameOfIssuer>APPLE INC</nameOfIssuer>
    <cusip>037833100</cusip>
    <value>925000</value>
    <shrsOrPrnAmt><sshPrnamt>5000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
  </infoTable>
</informationTable>
"""


def test_13f_aggregates_split_positions_and_stamps_acceptance() -> None:
    accepted = pd.Timestamp("2024-02-14 12:00:00", tz="UTC")
    frame = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-24-000123",
        manager_cik=909012,
        period_of_report=dt.date(2023, 12, 31),
        published_at=accepted,
    )
    validate_mirror_frame(frame, "form13f")
    require_rail(frame, "form13f")
    assert len(frame) == 1  # split discretion buckets summed
    row = frame.iloc[0]
    assert row["event_date"] == "2023-12-31"  # quarter end
    assert row["published_at"] == accepted  # the 45-day-later filing instant
    assert row["shares"] == 15000.0
    assert row["value_usd"] == 2775000.0  # filed post-cutover: already dollars
    assert row["put_call"] == ""  # long position — no putCall element


def test_13f_pre_2023_filings_scale_from_thousands() -> None:
    # Accepted 2021-02-12 — before the 2023-01-03 EDGAR cutover -> thousands.
    frame = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-20-000001",
        manager_cik=909012,
        period_of_report=dt.date(2020, 12, 31),
        published_at=pd.Timestamp("2021-02-12 12:00:00", tz="UTC"),
    )
    assert frame.iloc[0]["value_usd"] == 2775000.0 * 1000


def test_13f_units_cutover_keys_on_acceptance_not_period() -> None:
    # The SEC whole-dollar change (EDGAR release of 2023-01-03) governs
    # FILINGS from that date. The period-ending-2022-12-31 reports were due
    # 2023-02-13 and FILED IN WHOLE DOLLARS — keying on periodOfReport would
    # inflate every Q4-2022 holding by 1000x.
    q4_2022 = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-23-000045",
        manager_cik=909012,
        period_of_report=dt.date(2022, 12, 31),
        published_at=pd.Timestamp("2023-02-14 10:00:00", tz="America/New_York"),
    )
    assert q4_2022.iloc[0]["value_usd"] == 2775000.0  # NOT scaled

    # A 13F-HR/A amendment to a PRE-2023 period filed after the cutover is
    # also whole dollars — the period plays no part in the units decision.
    amendment = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-23-000099",
        manager_cik=909012,
        period_of_report=dt.date(2020, 12, 31),
        published_at=pd.Timestamp("2023-06-01 09:00:00", tz="America/New_York"),
    )
    assert amendment.iloc[0]["value_usd"] == 2775000.0  # NOT scaled

    # Immediately before the cutover instant: still thousands. 2023-01-03
    # 02:00 UTC is 2023-01-02 21:00 ET — the ET acceptance date decides.
    before = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-23-000001",
        manager_cik=909012,
        period_of_report=dt.date(2022, 9, 30),
        published_at=pd.Timestamp("2023-01-03 02:00:00", tz="UTC"),
    )
    assert before.iloc[0]["value_usd"] == 2775000.0 * 1000

    # First cutover morning (ET): whole dollars.
    on_cutover = sec_ownership.normalize_13f(
        _13F_XML,
        accession="0000909012-23-000002",
        manager_cik=909012,
        period_of_report=dt.date(2022, 9, 30),
        published_at=pd.Timestamp("2023-01-03 08:00:00", tz="America/New_York"),
    )
    assert on_cutover.iloc[0]["value_usd"] == 2775000.0


_13F_PUTCALL_XML = """<?xml version="1.0"?>
<informationTable xmlns="http://www.sec.gov/edgar/document/thirteenf/informationtable">
  <infoTable>
    <nameOfIssuer>APPLE INC</nameOfIssuer>
    <cusip>037833100</cusip>
    <value>1850000</value>
    <shrsOrPrnAmt><sshPrnamt>10000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
  </infoTable>
  <infoTable>
    <nameOfIssuer>APPLE INC</nameOfIssuer>
    <cusip>037833100</cusip>
    <value>92500</value>
    <shrsOrPrnAmt><sshPrnamt>5000</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
    <putCall>Call</putCall>
  </infoTable>
  <infoTable>
    <nameOfIssuer>APPLE INC</nameOfIssuer>
    <cusip>037833100</cusip>
    <value>46250</value>
    <shrsOrPrnAmt><sshPrnamt>2500</sshPrnamt><sshPrnamtType>SH</sshPrnamtType></shrsOrPrnAmt>
    <putCall>Put</putCall>
  </infoTable>
</informationTable>
"""


def test_13f_put_call_positions_stay_distinct_from_stock() -> None:
    # 13F instructions list options under the UNDERLYING's CUSIP with the
    # underlying share count (type SH): stock + calls + puts on the same
    # issuer share (cusip, share_type). They are economically distinct
    # positions — the putCall bucket must keep them apart, never sum them.
    frame = sec_ownership.normalize_13f(
        _13F_PUTCALL_XML,
        accession="0000909012-24-000777",
        manager_cik=909012,
        period_of_report=dt.date(2023, 12, 31),
        published_at=pd.Timestamp("2024-02-14 12:00:00", tz="UTC"),
    )
    validate_mirror_frame(frame, "form13f")
    assert len(frame) == 3  # stock / Call / Put — three PK rows
    by_bucket = frame.set_index("put_call")
    assert by_bucket.loc["", "shares"] == 10000.0
    assert by_bucket.loc["", "value_usd"] == 1850000.0
    assert by_bucket.loc["Call", "shares"] == 5000.0
    assert by_bucket.loc["Call", "value_usd"] == 92500.0
    assert by_bucket.loc["Put", "shares"] == 2500.0
    assert by_bucket.loc["Put", "value_usd"] == 46250.0


# --------------------------------------------------------------------------
# Uniform contract across ALL sources
# --------------------------------------------------------------------------


def test_every_pinned_schema_carries_the_rail_pair_first() -> None:
    for name, schema in MIRROR_SOURCES.items():
        assert schema.required_columns[:2] == ("event_date", "published_at"), name
        assert schema.kind in ("month", "snapshot"), name
