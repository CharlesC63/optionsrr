"""Config carries the bucket, lake paths, and the 2016-06-20 entitlement floor.

M1.1 (LOCK-045 §4.1) redirected the lake to ``optionsrr-703-research-569016464204`` with the
``massive-stocks/by-ticker`` partition prefix and added the Path A storage class
(K42) + manifest key.
"""

from __future__ import annotations

from datetime import date

from optionsr.ingest.massive_bars.config import DEFAULT_CONFIG_PATH, load_config


def test_config_file_exists() -> None:
    assert DEFAULT_CONFIG_PATH.is_file(), DEFAULT_CONFIG_PATH


def test_config_carries_bucket_paths_and_floor() -> None:
    cfg = load_config()
    assert cfg.bucket == "optionsrr-703-research-569016464204"
    assert cfg.bars_prefix == "massive-stocks/by-ticker"
    assert cfg.corpactions_prefix == "massive-stocks/corpactions"
    # P1.1: the floor is the OWN-BUCKET mirror's first day (gap-free
    # 2016-07-05 -> 2026-07-02 per BUCKET_STUDY.md).
    assert cfg.floor_date == date(2016, 7, 5)
    assert cfg.lake_uri == f"s3://{cfg.bucket}"
    # P1.1 / R8: research-phase source = the own-bucket raw mirror; empty
    # endpoint selects the standard AWS credential chain; no vendor endpoint
    # anywhere on the research path.
    assert cfg.source_endpoint == ""
    assert cfg.source_bucket == "optionsrr-703-research-569016464204"
    assert cfg.day_aggs_prefix == "massive/us_stocks_sip/day_aggs_v1"
    assert cfg.rest_base == ""


def test_config_carries_path_a_storage_class_and_manifest_key() -> None:
    # M1.1 / LOCK-045 §4.1: Path A (K42) storage class + lake manifest key.
    cfg = load_config()
    assert cfg.storage_class == "INTELLIGENT_TIERING"
    assert cfg.manifest_key == "_manifests/massive-stocks.sha256"
