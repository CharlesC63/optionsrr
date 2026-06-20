"""Massive bars-only research lake — ingest layer (PR-MASSIVE-BARS-LAKE).

Materialises Massive's daily flat-files (``us_stocks_sip/day_aggs_v1``) into a
curated, survivorship-clean, **per-ticker year-partitioned** Parquet lake on a
dedicated S3 bucket, plus a corporate-actions reference (splits + dividends)
pulled from the Massive REST API. RAW OHLCV is stored exactly as delivered; the
read-time adjustment lives in :mod:`optionsr.data.massive_bars_lake`.

This package is intentionally decoupled from :mod:`optionsr.ingest.massive`
(the older 134-ticker, month-partitioned options-universe lake on a different
bucket): different bucket, different partition granularity, different universe
(the full survivorship-clean tape, delisted names included).
"""
