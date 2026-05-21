"""Ingest layer — vendor-facing data fetchers and backfill machinery.

Sole-writer modules under this package target the canonical S3 buckets
defined in LOCK-012 (and the proposed LOCK-014 carve-out). No sleeve,
signal, indicator, agent, or runtime code may write to those buckets;
they read parquet output only.
"""
