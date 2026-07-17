"""Massive v2 backfill package (LOCK-009 v2 §5, LOCK-014 PROPOSED).

Massive supplies the equity OHLCV + indices slot that ORATS does not
cover (LOCK-009 v2 §5). Daily timeframe only for v2; intraday and
WebSocket feeds are deferred to v3.

Sole writer: ``scripts/backfill_massive.py``. Target prefix:

    s3://optionsrr-703-research-569016464204/historical/massive/indices/...
    s3://optionsrr-703-research-569016464204/historical/massive/equities/...

Massive lives under the ``historical/massive/`` prefix chartered as the
LOCK-014 vendor carve-out (originally beneath the separate LOCK-012 ORATS
bucket). LOCK-045 am-003 folded the former per-vendor buckets into the single
consolidated research lake, resolved via
``optionsr.lib.buckets.OPTIONSRR_RESEARCH_BUCKET``.
"""

from optionsr.ingest.massive.schemas import (
    ASSET_CLASSES,
    AssetClassSchema,
    SchemaValidationError,
    get_schema,
    validate_dataframe,
)

__all__ = [
    "ASSET_CLASSES",
    "AssetClassSchema",
    "SchemaValidationError",
    "get_schema",
    "validate_dataframe",
]
