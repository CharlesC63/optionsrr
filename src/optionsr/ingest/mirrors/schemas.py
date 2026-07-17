"""Normalized column contracts for the free-source mirrors (LOCK-048 am-002 A2).

One :class:`MirrorSchema` per mirrored dataset. Every schema includes the two
R9' rail columns ``(event_date, published_at)`` — reader-enforced by
:mod:`optionsr.ingest.mirrors.rail`. Physical types are pinned via the arrow
schema so published partitions are byte-deterministic given identical input
(R3 byte-stability); ``published_at`` is stored ``timestamp[us, UTC]``,
``event_date`` as ``YYYY-MM-DD`` strings (the lake date convention).

Sources (the six mirror families of Decision A2):

======================  =====================================================
dataset                 family
======================  =====================================================
``sec_8k``              EDGAR 8-K filing index with item codes; Item 2.02 =
                        the realized earnings-announcement event index
``sec_master``          EDGAR security master (tickers + SIC + shares
                        outstanding), point-in-time snapshots per mirror run
``fred``                FRED/ALFRED market-observed series (vintage-stamped)
``cboe_index``          CBOE volatility index daily histories
                        (VIX / VIX3M / VVIX / SKEW)
``finra_regsho``        FINRA Reg SHO daily short-sale volume
``finra_short_interest``FINRA bi-monthly equity short interest
``finra_ats``           FINRA ATS/OTC weekly transparency volumes
``form4``               EDGAR Form 4 insider transactions
``form13f``             EDGAR 13F institutional holdings
======================  =====================================================
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import pyarrow as pa

__all__ = [
    "MIRROR_SOURCES",
    "MirrorSchema",
    "MirrorSchemaError",
    "get_mirror_schema",
    "validate_mirror_frame",
]

#: Pinned physical type of the rail timestamp column.
_PUBLISHED_AT = pa.timestamp("us", tz="UTC")


class MirrorSchemaError(ValueError):
    """A frame does not satisfy its mirror source's pinned column contract."""


@dataclass(frozen=True)
class MirrorSchema:
    """Column-level contract for one mirrored dataset."""

    name: str
    kind: str  # "month" (partitioned by published_at month) | "snapshot" (PIT snapshots)
    arrow_schema: pa.Schema
    primary_key: tuple[str, ...]

    @property
    def required_columns(self) -> tuple[str, ...]:
        return tuple(self.arrow_schema.names)


def _schema(
    name: str, kind: str, fields: list[tuple[str, pa.DataType]], pk: tuple[str, ...]
) -> MirrorSchema:
    return MirrorSchema(name=name, kind=kind, arrow_schema=pa.schema(fields), primary_key=pk)


MIRROR_SOURCES: dict[str, MirrorSchema] = {
    s.name: s
    for s in (
        _schema(
            "sec_8k",
            "month",
            [
                ("event_date", pa.string()),  # CONFORMED PERIOD OF REPORT
                ("published_at", _PUBLISHED_AT),  # <ACCEPTANCE-DATETIME>, ET -> UTC
                ("cik", pa.int64()),
                ("company_name", pa.string()),
                ("form_type", pa.string()),  # 8-K / 8-K/A
                ("accession", pa.string()),
                ("items", pa.string()),  # comma-joined item codes, e.g. "2.02,9.01"
                ("is_item_2_02", pa.bool_()),  # the earnings-results event flag
                ("filing_date", pa.string()),
            ],
            ("accession",),
        ),
        _schema(
            "sec_master",
            "snapshot",
            [
                ("event_date", pa.string()),  # == snapshot_date
                ("published_at", _PUBLISHED_AT),  # mirror-run fetch instant
                ("snapshot_date", pa.string()),
                ("cik", pa.int64()),
                ("ticker", pa.string()),
                ("company_name", pa.string()),
                ("sic", pa.string()),
                ("sic_description", pa.string()),
                ("shares_outstanding", pa.float64()),
                ("shares_asof", pa.string()),  # dei fact period end (may be "")
                ("shares_filed", pa.string()),  # filing date of the fact used (PIT)
            ],
            ("snapshot_date", "cik", "ticker"),
        ),
        _schema(
            "fred",
            "month",
            [
                ("event_date", pa.string()),  # observation date
                ("published_at", _PUBLISHED_AT),  # ALFRED realtime_start, EOD-ET pin
                ("series_id", pa.string()),
                ("value", pa.float64()),
                ("realtime_start", pa.string()),  # raw vintage date, provenance
            ],
            ("series_id", "event_date", "realtime_start"),
        ),
        _schema(
            "cboe_index",
            "month",
            [
                ("event_date", pa.string()),  # index trade date
                ("published_at", _PUBLISHED_AT),  # EOD-ET pin on event_date
                ("index_symbol", pa.string()),  # VIX / VIX3M / VVIX / SKEW
                ("open", pa.float64()),
                ("high", pa.float64()),
                ("low", pa.float64()),
                ("close", pa.float64()),
            ],
            ("index_symbol", "event_date"),
        ),
        _schema(
            "finra_regsho",
            "month",
            [
                ("event_date", pa.string()),  # trade date
                ("published_at", _PUBLISHED_AT),  # EOD-ET pin on event_date
                ("ticker", pa.string()),
                ("short_volume", pa.int64()),
                ("short_exempt_volume", pa.int64()),
                ("total_volume", pa.int64()),
                ("market", pa.string()),
            ],
            ("ticker", "event_date", "market"),
        ),
        _schema(
            "finra_short_interest",
            "month",
            [
                ("event_date", pa.string()),  # settlement date
                ("published_at", _PUBLISHED_AT),  # FINRA dissemination date (operator-supplied)
                ("ticker", pa.string()),
                ("short_interest_shares", pa.int64()),
                ("avg_daily_volume", pa.int64()),
                ("days_to_cover", pa.float64()),
            ],
            ("ticker", "event_date"),
        ),
        _schema(
            "finra_ats",
            "month",
            [
                ("event_date", pa.string()),  # week start date
                ("published_at", _PUBLISHED_AT),  # FINRA publication date (operator-supplied)
                ("ticker", pa.string()),
                ("total_weekly_shares", pa.int64()),
                ("total_weekly_trades", pa.int64()),
                ("tier", pa.string()),  # T1 / T2 / OTCE dissemination tier
            ],
            ("ticker", "event_date", "tier"),
        ),
        _schema(
            "form4",
            "month",
            [
                ("event_date", pa.string()),  # transaction date
                ("published_at", _PUBLISHED_AT),  # <ACCEPTANCE-DATETIME>, ET -> UTC
                ("issuer_cik", pa.int64()),
                ("issuer_ticker", pa.string()),
                ("reporting_owner_cik", pa.int64()),
                ("accession", pa.string()),
                ("txn_seq", pa.int64()),  # transaction ordinal within the filing document
                ("transaction_code", pa.string()),
                ("acquired_disposed", pa.string()),  # A / D
                ("shares", pa.float64()),
                ("price_per_share", pa.float64()),
                ("is_derivative", pa.bool_()),
            ],
            # Joint filings emit one row per (owner, transaction); issuer-level
            # aggregation must dedupe on (accession, txn_seq) first.
            ("accession", "reporting_owner_cik", "txn_seq"),
        ),
        _schema(
            "form13f",
            "month",
            [
                ("event_date", pa.string()),  # quarter end (period of report)
                ("published_at", _PUBLISHED_AT),  # <ACCEPTANCE-DATETIME>, ET -> UTC
                ("manager_cik", pa.int64()),
                ("accession", pa.string()),
                ("issuer_name", pa.string()),
                ("cusip", pa.string()),
                ("value_usd", pa.float64()),  # dollars; acceptance-keyed 2023-01-03 cutover
                ("shares", pa.float64()),
                ("share_type", pa.string()),  # SH / PRN
                # 13F options are listed under the UNDERLYING's CUSIP with the
                # underlying share count — putCall is the ONLY column separating
                # stock / calls / puts on the same issuer. "" = long position.
                ("put_call", pa.string()),  # "" / Put / Call
            ],
            ("accession", "cusip", "share_type", "put_call"),
        ),
    )
}


def get_mirror_schema(source: str) -> MirrorSchema:
    try:
        return MIRROR_SOURCES[source]
    except KeyError:
        raise MirrorSchemaError(
            f"unknown mirror source {source!r}; known: {sorted(MIRROR_SOURCES)}"
        ) from None


def validate_mirror_frame(frame: pd.DataFrame, source: str) -> None:
    """Hard-fail unless *frame* carries exactly the pinned columns for *source*.

    Column ORDER is not enforced here (the lake writer reorders on publish);
    presence and PK-completeness are. Rail-invariant checks (tz-awareness,
    null published_at) live in :func:`optionsr.ingest.mirrors.rail.require_rail`.
    """
    schema = get_mirror_schema(source)
    missing = [c for c in schema.required_columns if c not in frame.columns]
    if missing:
        raise MirrorSchemaError(f"{source}: missing required columns {missing}")
    extra = [c for c in frame.columns if c not in schema.required_columns]
    if extra:
        raise MirrorSchemaError(
            f"{source}: unexpected columns {extra} — column additions are LOCK-governed "
            "(LOCK-048 am-002 condition 4)."
        )
    pk = list(schema.primary_key)
    if len(frame) and frame.duplicated(subset=pk).any():
        n = int(frame.duplicated(subset=pk).sum())
        raise MirrorSchemaError(f"{source}: {n} duplicate primary-key row(s) on {pk}")
