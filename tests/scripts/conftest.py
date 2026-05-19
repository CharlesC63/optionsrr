"""Shared fixtures for tests/scripts/ — PR-N CLI tests reuse the synthetic
chain helpers from tests/sleeves/S_FLOW_meta/conftest.py.

Fixtures must live in a local conftest.py (pytest cannot import fixtures
across packages by ordinary Python import).  The underlying helper
functions are imported from the sleeve conftest module.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from tests.sleeves.S_FLOW_meta.conftest import (
    SyntheticUWReplayClient,
    run_synthetic_backfill,
    run_synthetic_labels,
)


@pytest.fixture
def synth_universe_yaml(tmp_path: Path) -> Path:
    """Universe yaml satisfying backfill_feature's per-ticker guard."""
    p = tmp_path / "universe.yaml"
    p.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "version": "test",
                "count": 2,
                "tickers": ["AAPL", "MSFT"],
                "buckets": {
                    "test_core": {
                        "description": "synthetic core",
                        "members": ["AAPL", "MSFT"],
                    }
                },
                "signal_eligibility_defaults": {"test_core": {"S_FLOW": True}},
            }
        )
    )
    return p


@pytest.fixture
def synthetic_data_roots(synth_universe_yaml: Path, tmp_path: Path) -> tuple[Path, Path]:
    """Run synthetic backfill + labels into tmp_path; return (features_root, labels_root)."""
    features_root = tmp_path / "features"
    labels_root = tmp_path / "labels"
    client = SyntheticUWReplayClient()
    run_synthetic_backfill(
        synth_client=client, universe_yaml=synth_universe_yaml, features_root=features_root
    )
    run_synthetic_labels(synth_client=client, labels_root=labels_root)
    return features_root, labels_root
