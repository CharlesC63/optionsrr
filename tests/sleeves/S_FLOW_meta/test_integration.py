"""End-to-end integration tests for S_FLOW_meta (PR-M).

Lands incrementally per PR-M.md §4 build order:
  * step 3 (this commit): test_universe_resolver_filters_s_flow_ineligible_buckets
  * step 6 (later):       test_end_to_end_synthetic_chain
  * step 6 (later):       test_synthetic_client_satisfies_uw_replay_protocol
  * step 6 (later):       test_synthetic_fixture_has_balanced_nonzero_classes

The remaining tests land alongside the synthetic fixture and the
end-to-end chain test (PR-M.md §13.7 lock).
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from optionsr.sleeves.S_FLOW_meta import resolve_all_s_flow_eligible


@pytest.fixture
def universe_fixture(tmp_path: Path) -> Path:
    """Tiny universe.yaml that exercises both eligible and ineligible buckets.

    ``optionsrr_core_index_megacap`` has ``S_FLOW: true``; ``optionsrr_macro``
    has ``S_FLOW: false`` (phase8.md §10:572 — TLT/UUP/GLD/USO have thin
    options volume).  The resolver must include the megacap tickers and
    exclude the macro tickers.
    """
    path = tmp_path / "universe.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "version": "test",
                "count": 4,
                "tickers": ["AAPL", "MSFT", "TLT", "UUP"],
                "buckets": {
                    "optionsrr_core_index_megacap": {
                        "description": "test core",
                        "members": ["AAPL", "MSFT"],
                    },
                    "optionsrr_macro": {
                        "description": "test macro",
                        "members": ["TLT", "UUP"],
                    },
                },
                "signal_eligibility_defaults": {
                    "optionsrr_core_index_megacap": {"S_FLOW": True},
                    "optionsrr_macro": {"S_FLOW": False},
                },
            }
        )
    )
    return path


def test_universe_resolver_filters_s_flow_ineligible_buckets(
    universe_fixture: Path, tmp_path: Path
):
    """Phase8.md §10:593: macro-bucket tickers excluded; megacap included.

    Empty feature_registry_root → no overrides exercised (the resolver
    falls through to bucket-level eligibility).
    """
    empty_registry = tmp_path / "no_registry"
    eligible = resolve_all_s_flow_eligible(
        universe_path=universe_fixture,
        feature_registry_root=empty_registry,
    )
    assert eligible == ("AAPL", "MSFT")


def test_universe_resolver_honors_per_ticker_override(universe_fixture: Path, tmp_path: Path):
    """Per-ticker yaml with ``signal_eligibility.S_FLOW: true`` flips a
    macro-bucket ticker into the eligible set; ``false`` flips a megacap
    ticker out.  PR-E's per_ticker files don't carry this key today, so
    this test exercises the forward-compat surface only.
    """
    registry = tmp_path / "registry"
    registry.mkdir()
    (registry / "TLT.yaml").write_text(
        yaml.safe_dump(
            {
                "ticker": "TLT",
                "signal_eligibility": {"S_FLOW": True},
            }
        )
    )
    (registry / "AAPL.yaml").write_text(
        yaml.safe_dump(
            {
                "ticker": "AAPL",
                "signal_eligibility": {"S_FLOW": False},
            }
        )
    )
    eligible = resolve_all_s_flow_eligible(
        universe_path=universe_fixture,
        feature_registry_root=registry,
    )
    # AAPL flipped out, TLT flipped in.
    assert eligible == ("MSFT", "TLT")


def test_universe_resolver_is_non_caching(universe_fixture: Path, tmp_path: Path):
    """PR-M.md §13.6 lock: ``resolve_all_s_flow_eligible`` MUST NOT cache.

    Mutate universe.yaml between calls; the second call must reflect
    the mutation.
    """
    empty_registry = tmp_path / "no_registry"
    first = resolve_all_s_flow_eligible(
        universe_path=universe_fixture, feature_registry_root=empty_registry
    )
    assert first == ("AAPL", "MSFT")

    # Mutate: flip the megacap bucket's eligibility off.
    cfg = yaml.safe_load(universe_fixture.read_text())
    cfg["signal_eligibility_defaults"]["optionsrr_core_index_megacap"]["S_FLOW"] = False
    cfg["signal_eligibility_defaults"]["optionsrr_macro"]["S_FLOW"] = True
    universe_fixture.write_text(yaml.safe_dump(cfg))

    second = resolve_all_s_flow_eligible(
        universe_path=universe_fixture, feature_registry_root=empty_registry
    )
    assert second == (
        "TLT",
        "UUP",
    ), "resolver must re-read universe.yaml on every call (PR-M.md §13.6)"


def test_universe_resolver_raises_on_empty_result(tmp_path: Path):
    """Guard #4 from PR-M.md §6: empty resolved set raises ValueError."""
    path = tmp_path / "empty_universe.yaml"
    path.write_text(
        yaml.safe_dump(
            {
                "schema_version": "1.0",
                "tickers": ["TLT", "UUP"],
                "buckets": {
                    "optionsrr_macro": {
                        "description": "all S_FLOW: false",
                        "members": ["TLT", "UUP"],
                    },
                },
                "signal_eligibility_defaults": {
                    "optionsrr_macro": {"S_FLOW": False},
                },
            }
        )
    )
    with pytest.raises(ValueError, match="resolved to 0 tickers"):
        resolve_all_s_flow_eligible(
            universe_path=path,
            feature_registry_root=tmp_path / "no_registry",
        )
