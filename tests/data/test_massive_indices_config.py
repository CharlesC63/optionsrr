"""Config carries the research-lake destination and index source defaults."""

from __future__ import annotations

from datetime import date

from optionsr.ingest.massive_indices.config import (
    DEFAULT_CONFIG_PATH,
    load_config,
    load_universe_symbols,
)


def test_config_file_exists() -> None:
    assert DEFAULT_CONFIG_PATH.is_file(), DEFAULT_CONFIG_PATH


def test_config_carries_bucket_paths_storage_class_and_floor() -> None:
    cfg = load_config()
    assert cfg.bucket == "optionsrr-703-research-569016464204"
    assert cfg.region == "us-east-1"
    assert cfg.indices_prefix == "massive-indices/by-symbol"
    assert cfg.manifest_key == "_manifests/massive-indices.sha256"
    assert cfg.storage_class == "INTELLIGENT_TIERING"
    assert cfg.floor_date == date(2016, 6, 20)
    assert cfg.lake_uri == f"s3://{cfg.bucket}"


def test_config_carries_indices_source_namespace_and_universe_blocks() -> None:
    cfg = load_config()
    assert cfg.source_endpoint == "https://files.massive.com"
    assert cfg.source_bucket == "flatfiles"
    assert cfg.day_aggs_prefix == "us_indices/day_aggs_v1"
    assert cfg.vendor_namespace == "I:"
    assert cfg.universe_config_path.name == "universe_v2.yaml"
    assert cfg.universe_blocks == (
        "tier_i1_core_vol",
        "tier_i2_sector_rates",
        "tier_i3_specialty",
    )


def test_load_universe_symbols_uses_configured_index_blocks() -> None:
    symbols = load_universe_symbols(load_config())
    assert symbols[:3] == ["^SPX", "^NDX", "^DJI"]
    assert "^VIX" in symbols
    assert "^MOVE" in symbols
    assert len(symbols) == len(set(symbols)) == 26
