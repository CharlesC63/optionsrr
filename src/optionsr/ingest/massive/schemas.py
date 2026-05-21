"""Per-asset-class Massive DataFrame schemas (LOCK-009 v2 §5, LOCK-014 v2).

Massive supplies one schema shape — daily OHLCV — for both asset
classes. The asset-class identifier (``indices`` / ``equities``)
governs only:

  - the S3 prefix carve-out (``historical/massive/{asset_class}/...``)
  - the flat-file S3 prefix within the Massive ``flatfiles`` bucket
    (``us_indices/day_aggs_v1`` vs ``us_stocks_sip/day_aggs_v1``)
  - the universe loader entry point (``load_indices`` vs
    ``load_universe``)
  - tolerance for zero-volume rows (indices like ``^VIX`` carry no
    transactional volume; equity zero-volume rows are a vendor bug)

The OHLCV column set is shared between the two schemas so downstream
feature readers can ignore the asset_class distinction below the
partition prefix.

LOCK-014 v2 amendment (2026-05-21): ``endpoint`` field replaced with
``s3_prefix`` reflecting the pivot from REST to S3 flat-file mode.
"""

from __future__ import annotations

from typing import Final

import pandas as pd
from pydantic import BaseModel, ConfigDict


class AssetClassSchema(BaseModel):
    """Column contract for one Massive asset class (indices / equities)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str  # "indices" or "equities"
    s3_prefix: str  # flat-file prefix within the Massive ``flatfiles`` bucket
    required_columns: tuple[str, ...]
    dtype_map: dict[str, str]
    primary_key: tuple[str, ...]
    zero_volume_ok: bool = False


_OHLCV_DTYPES: dict[str, str] = {
    "trade_date": "object",
    "ticker": "object",
    "open": "float64",
    "high": "float64",
    "low": "float64",
    "close": "float64",
    "volume": "int64",
    "vwap": "float64",
    "n_trades": "int64",
}

_OHLCV_REQUIRED: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "open",
    "high",
    "low",
    "close",
    "volume",
)


_INDICES = AssetClassSchema(
    name="indices",
    s3_prefix="us_indices/day_aggs_v1",
    required_columns=_OHLCV_REQUIRED,
    dtype_map=_OHLCV_DTYPES,
    primary_key=("trade_date", "ticker"),
    zero_volume_ok=True,
)


_EQUITIES = AssetClassSchema(
    name="equities",
    s3_prefix="us_stocks_sip/day_aggs_v1",
    required_columns=_OHLCV_REQUIRED,
    dtype_map=_OHLCV_DTYPES,
    primary_key=("trade_date", "ticker"),
    zero_volume_ok=False,
)


ASSET_CLASSES: Final[tuple[str, ...]] = ("indices", "equities")

_REGISTRY: Final[dict[str, AssetClassSchema]] = {
    "indices": _INDICES,
    "equities": _EQUITIES,
}


def get_schema(asset_class: str) -> AssetClassSchema:
    if asset_class not in _REGISTRY:
        raise KeyError(f"unknown Massive asset class {asset_class!r}; valid: {ASSET_CLASSES}")
    return _REGISTRY[asset_class]


class SchemaValidationError(RuntimeError):
    """Raised when a parsed DataFrame violates its asset-class schema."""


def validate_dataframe(df: pd.DataFrame, asset_class: str) -> None:
    """Fail-loud DataFrame validation for a Massive asset-class partition.

    Checks:
      1. asset_class is registered.
      2. Required columns present, no unknown columns.
      3. Non-empty frame (Massive is non-sparse: every trading day
         must have a row per requested ticker).
      4. OHLC numeric columns are not 100% NaN.
      5. ``volume`` invariant — equities forbid all-zero, indices
         tolerate it (e.g. ^VIX which is a calculated level).
      6. Primary-key uniqueness (trade_date, ticker).
    """
    schema = get_schema(asset_class)

    missing = [c for c in schema.required_columns if c not in df.columns]
    if missing:
        raise SchemaValidationError(
            f"{asset_class}: missing required columns {missing} " f"(got {sorted(df.columns)})"
        )

    known = set(schema.dtype_map.keys())
    unknown = [c for c in df.columns if c not in known]
    if unknown:
        raise SchemaValidationError(
            f"{asset_class}: unknown columns {unknown} not in schema; "
            f"refusing to write to preserve dtype contract"
        )

    if df.empty:
        raise SchemaValidationError(
            f"{asset_class}: DataFrame is empty (zero rows) — Massive "
            f"must yield at least one bar per ticker per partition"
        )

    for col in ("open", "high", "low", "close"):
        if df[col].isna().all():
            raise SchemaValidationError(f"{asset_class}: column {col!r} is 100% NaN")

    if not schema.zero_volume_ok:
        if (df["volume"].fillna(0) == 0).all():
            raise SchemaValidationError(
                f"{asset_class}: all rows have volume=0 — vendor anomaly, "
                f"refusing to write (override via zero_volume_ok=True if "
                f"adding a non-transactional asset class)"
            )

    dup_mask = df.duplicated(subset=list(schema.primary_key), keep=False)
    if dup_mask.any():
        n_dups = int(dup_mask.sum())
        raise SchemaValidationError(
            f"{asset_class}: {n_dups} rows violate primary-key uniqueness " f"{schema.primary_key}"
        )
