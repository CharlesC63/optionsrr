"""ORATS v2 backfill package (LOCK-009 v2, LOCK-012).

The 13 ORATS sources for Phase 9 Sleeve A are partitioned as:

    11 raw endpoints   — fetched directly from ORATS via ``pullers``
    2  derived sources — gex_real, vix_slope; computed downstream by
                          Lead-C (Phase 9 PR-Q.5 / post-Q.3). The backfill
                          script reserves their S3 prefixes in dry-run
                          path enumeration but never writes to them.

Sole writer: ``scripts/backfill_orats.py``. Nothing else in the codebase
may produce objects under ``s3://optionsrr-703-research-569016464204/historical/``.
"""

from optionsr.ingest.orats.schemas import (
    ALL_SOURCES,
    DERIVED_SOURCES,
    RAW_SOURCES,
    SourceSchema,
    get_schema,
    validate_dataframe,
)

__all__ = [
    "ALL_SOURCES",
    "DERIVED_SOURCES",
    "RAW_SOURCES",
    "SourceSchema",
    "get_schema",
    "validate_dataframe",
]
