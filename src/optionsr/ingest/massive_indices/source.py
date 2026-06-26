"""I/O factories for the Massive indices research-lake writer.

Source-side reads reuse the LOCK-014 Massive puller unchanged so the vendor
``I:`` namespace is mapped back to universe ``^`` symbols in one place. The
destination research-lake clients live here so scripts and ingest code share one
auditable boto3 surface.
"""

from __future__ import annotations

from typing import Any


def make_source_s3_client() -> Any:
    """Return a Massive flat-file S3 client using the legacy credential resolver."""
    from optionsr.ingest.massive import pullers

    access_key, secret_key = pullers.resolve_massive_s3_creds()
    return pullers.make_massive_s3_client(access_key, secret_key)


def make_dest_s3_client(*, profile_name: str = "optionsrr", region_name: str = "us-east-1") -> Any:
    """boto3 S3 client for the OptionsRR-owned destination research lake."""
    import boto3  # type: ignore[import-untyped]

    return boto3.Session(profile_name=profile_name).client("s3", region_name=region_name)


def make_dest_sts_client(*, profile_name: str = "optionsrr", region_name: str = "us-east-1") -> Any:
    """boto3 STS client on the destination profile for pre-flight identity."""
    import boto3  # type: ignore[import-untyped]

    return boto3.Session(profile_name=profile_name).client("sts", region_name=region_name)


def put_lake_object(
    client: Any,
    *,
    bucket: str,
    key: str,
    body: bytes,
    storage_class: str,
    content_type: str | None = None,
) -> None:
    """Destination ``PutObject`` chokepoint for Path A Parquet writes.

    Every ``.parquet`` object written by the indices sole-writer must set
    ``StorageClass`` at PutObject time. The manifest writer deliberately bypasses
    this helper so the small manifest remains in the default Standard tier.
    """
    if key.endswith(".parquet") and not storage_class:
        raise ValueError(f"storage_class is required for Parquet lake object {key}")
    extra: dict[str, Any] = {}
    if content_type is not None:
        extra["ContentType"] = content_type
    client.put_object(Bucket=bucket, Key=key, Body=body, StorageClass=storage_class, **extra)
