"""End-to-end integration tests for S_FLOW_meta (PR-M).

Per PR-M.md §7 table — 4 tests in this file (step 3 + step 6
combined; SyntheticUWReplayClient and chain runner ship in
``conftest.py``):

  * test_universe_resolver_*               (step 3, landed earlier)
  * test_synthetic_client_satisfies_uw_replay_protocol   (step 6)
  * test_synthetic_fixture_has_balanced_nonzero_classes  (step 6)
  * test_end_to_end_synthetic_chain                      (step 6)

§13.7 lock: this file pairs with ``test_model.py`` (5 unit tests).
Together they form PR-M's failure-localization story — a chain-level
failure here points to PR-G..PR-L wiring; a model-level failure
points to the XGBoost wrapper.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pytest
import yaml

from optionsr.pipeline.backfill import ReplayableClient, UWReplayClient
from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.walk_forward import walk_forward
from optionsr.sleeves.S_FLOW_meta import SFlowMetaModel, resolve_all_s_flow_eligible

from .conftest import SyntheticUWReplayClient, build_synthetic_chain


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


# --- §7 #3: Protocol satisfaction --------------------------------------------


def test_synthetic_client_satisfies_uw_replay_protocol(
    synth_client: SyntheticUWReplayClient,
):
    """SyntheticUWReplayClient satisfies BOTH Protocols (§13.b ping 1).

    Pairs with ``test_uw_replay_client_protocol_check`` in
    ``tests/pipeline/test_backfill.py`` which asserts the SFlowClient
    asymmetry (Replayable yes, UWReplay no).
    """
    assert isinstance(synth_client, ReplayableClient)
    assert isinstance(synth_client, UWReplayClient)


# --- §7 #4: Fixture-balance sanity (§13b ping 3 resolution) -----------------


def test_synthetic_fixture_has_balanced_nonzero_classes(
    synth_client: SyntheticUWReplayClient,
    synth_universe_yaml: Path,
    tmp_path: Path,
):
    """Pinned seed produces ≥30 +1 events AND ≥30 -1 events post-stitch.

    Guards against any future seed/parameter change that would push
    the integration test through PR-K's degenerate-fold AUC sentinel.
    """
    features_root = tmp_path / "features"
    labels_root = tmp_path / "labels"
    matrix = build_synthetic_chain(
        synth_client=synth_client,
        universe_yaml=synth_universe_yaml,
        features_root=features_root,
        labels_root=labels_root,
    )
    n_pos = int((matrix.y == 1).sum())
    n_neg = int((matrix.y == -1).sum())
    assert n_pos >= 30, f"synthetic fixture has {n_pos} +1 events (<30)"
    assert n_neg >= 30, f"synthetic fixture has {n_neg} -1 events (<30)"


# --- §7 #1: End-to-end chain -------------------------------------------------


def test_end_to_end_synthetic_chain(
    synth_client: SyntheticUWReplayClient,
    synth_universe_yaml: Path,
    tmp_path: Path,
):
    """PR-M.md §4 step 6: synthetic → backfill → labels → stitch →
    walk_forward → ship_metrics chain returns a valid
    :class:`ShipMetricsReport`.

    Pass/fail of the ship-rule decision is intentionally NOT pinned —
    synthetic fixture noise dominates.  This test proves the wiring
    holds, not that the alpha exists.
    """
    features_root = tmp_path / "features"
    labels_root = tmp_path / "labels"
    matrix = build_synthetic_chain(
        synth_client=synth_client,
        universe_yaml=synth_universe_yaml,
        features_root=features_root,
        labels_root=labels_root,
    )

    # Walk-forward + ship-metrics.
    def _factory() -> SFlowMetaModel:
        return SFlowMetaModel()  # loads config.yaml

    wf_report = walk_forward(matrix=matrix, model_factory=_factory)
    ship_report = compute_ship_metrics(
        wf_report=wf_report,
        matrix=matrix,
        sleeve="S_FLOW_meta",
        git_sha="0" * 40,
        labels_root=labels_root,
        n_trials=1,
        cost_bps=5.0,
        mode="hard",  # §13.3 lock: PR-M does NOT invoke soft mode
    )
    # Shape assertions only; pass/fail not pinned.
    assert ship_report.sleeve == "S_FLOW_meta"
    assert ship_report.ship_rule.mode == "hard"
    assert ship_report.ship_rule.cost_bps == 5.0
    for metric in (
        ship_report.metrics.auc,
        ship_report.metrics.path_ic,
        ship_report.metrics.dsr,
        ship_report.metrics.sharpe_post_cost,
    ):
        assert np.isfinite(metric), f"metric is not finite: {metric}"
    # Provenance.
    assert ship_report.n_train_events > 0
    assert ship_report.n_test_events > 0
    assert ship_report.cpcv_n_groups == 6
    assert ship_report.cpcv_n_test_groups == 2
    assert ship_report.embargo_pct == pytest.approx(0.01)
    assert ship_report.n_trials == 1
    # as_of is tz-aware UTC.
    assert ship_report.as_of.tzinfo is not None
    assert ship_report.as_of.utcoffset() == dt.timedelta(0)
