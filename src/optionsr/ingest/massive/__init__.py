"""Massive v2 backfill package (LOCK-009 v2 §5, LOCK-014 PROPOSED).

Massive supplies the equity OHLCV + indices slot that ORATS does not
cover (LOCK-009 v2 §5). Daily timeframe only for v2; intraday and
WebSocket feeds are deferred to v3.

Sole writer: ``scripts/backfill_massive.py``. Target bucket carve-out:

    s3://optionsrr-data-569016464204/historical/massive/indices/...
    s3://optionsrr-data-569016464204/historical/massive/equities/...

The carve-out lives under LOCK-014 (vendor-prefix carve-out beneath
LOCK-012); ORATS bucket (``optionsrr-orats-...``) is unaffected.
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
