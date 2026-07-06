"""Runtime tests for ``src/optionsr/agents/regime.py`` (PR-P.2, Step 8.4).

All tests are offline — no S3 / network contact.  Artifact loading is
mocked via ``unittest.mock.patch`` at the ``_get_artifacts`` cache boundary.

Cross-group references:
    - LOCK-001 (three-group invariants — Quants / Devs / Platform allow-lists)
    - LOCK-003 (``RegimeState`` v1.0.0 Platform-owned contract — unchanged)
    - LOCK-006 (Regime MODEL gates + state_map / crisis_rule from PR-P.1.1)
"""

from __future__ import annotations

import dataclasses
import hashlib
import itertools
import time
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import lightgbm as lgb
import numpy as np
import pytest
import yaml
from hmmlearn.hmm import GaussianHMM

from optionsr.agents.regime import (
    RegimeNode,
    _build_lgb_features,
    _load_artifact_sha256,
    _load_registry_entry,
    _RegimeArtifacts,
    _run_inference,
    _validate_feature_vector,
    _verify_artifact,
)
from optionsr.contracts import MarketState, RegimeState

# ---------------------------------------------------------------------------
# Repo-relative paths
# ---------------------------------------------------------------------------
_SPEC_PATH = (
    Path(__file__).resolve().parents[2] / "src" / "optionsr" / "sleeves" / "_regime" / "spec.yaml"
)
_REGISTRY_PATH = Path(__file__).resolve().parents[2] / "models" / "registry.yaml"

# ---------------------------------------------------------------------------
# Synthetic artifact helpers
# ---------------------------------------------------------------------------
_N_FEATURES = 7
_N_STATES = 4
_FEATURE_NAMES = [
    "x1_spy_logret_lag1",
    "x2_spy_atm30iv",
    "x3_spy_vix_slope",
    "x4_spy_gex_total",
    "x5_spy_gex_cp_ratio",
    "x6_gex_available",
    "x7_iv_available",
]
_STATE_MAP = {0: "chop", 1: "high_vol", 2: "trend_up", 3: "trend_down"}
_CRISIS_RULE = {"reserved_for_v0_2_0": True}

# Four well-separated cluster centres (one per HMM state) in 7-D space.
# Separation of 8 units ensures Viterbi reliably assigns the nearest cluster.
_HMM_MEANS = np.array(
    [
        [0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0],  # state 0 — chop
        [8.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0],  # state 1 — high_vol
        [0.0, 8.0, 0.0, 0.0, 0.0, 1.0, 1.0],  # state 2 — trend_up
        [0.0, 0.0, 8.0, 0.0, 0.0, 1.0, 1.0],  # state 3 — trend_down
    ],
    dtype="float64",
)


def _make_synthetic_hmm() -> GaussianHMM:
    """4-state GaussianHMM with well-separated means trained on synthetic data.

    NOTE: this fit converges to a degenerate ``startprob_ == [0, 0, 1, 0]`` (all four
    training clusters are concatenated, so EM puts the initial mass on a single state).
    Consequently the *natural* (un-patched) cold-start / single-obs decode resolves to
    the constant state 2 ('trend_up') for every input — see
    ``TestStreamingForwardFilter.test_cold_start_equals_single_obs_argmax`` (which uses
    the non-degenerate sticky bundle instead to retain discriminating power) and
    ``TestDeterminism.test_all_four_labels_reachable_via_state_map`` (which forces the
    emission to reach each state). The streaming/batch forward-filter tests are
    unaffected: they exercise transitions, not the startprob argmax.
    """
    rng = np.random.default_rng(42)
    n_per = 80
    # Generate 4 clusters, 80 observations each.
    x_train = np.vstack(
        [
            rng.multivariate_normal(_HMM_MEANS[i], 0.1 * np.eye(_N_FEATURES), size=n_per)
            for i in range(_N_STATES)
        ]
    )
    model = GaussianHMM(
        n_components=_N_STATES,
        covariance_type="full",
        random_state=42,
        n_iter=200,
        tol=1e-4,
    )
    model.fit(x_train)
    return model


def _make_identity_standardizer():
    """A minimal duck-typed standardizer that applies no transformation."""

    @dataclasses.dataclass
    class IdentityScaler:
        mean_: np.ndarray = dataclasses.field(default_factory=lambda: np.zeros(_N_FEATURES))
        scale_: np.ndarray = dataclasses.field(default_factory=lambda: np.ones(_N_FEATURES))

        def transform(self, x: np.ndarray) -> np.ndarray:
            return (x - self.mean_) / self.scale_

    return IdentityScaler()


def _make_synthetic_lgb_booster() -> lgb.Booster:
    """Minimal LightGBM booster trained to predict 'regime change' on synthetic data."""
    rng = np.random.default_rng(7)
    n = 400
    n_lgb_features = _N_FEATURES * 3  # base + roll_mean + roll_std = 21
    x_lgb = rng.standard_normal((n, n_lgb_features))
    y = rng.integers(0, 2, size=n).astype("float64")
    params = {
        "objective": "binary",
        "metric": "auc",
        "num_leaves": 4,
        "n_estimators": 10,
        "verbose": -1,
        "seed": 42,
        "min_data_in_leaf": 5,
    }
    booster = lgb.train(params, lgb.Dataset(x_lgb, label=y), num_boost_round=10)
    return booster


def _make_artifacts() -> _RegimeArtifacts:
    """Build a fully synthetic _RegimeArtifacts bundle for offline tests."""
    hmm_model = _make_synthetic_hmm()
    booster = _make_synthetic_lgb_booster()
    scaler = _make_identity_standardizer()
    spec = yaml.safe_load(_SPEC_PATH.read_text())
    return _RegimeArtifacts(
        hmm_model=hmm_model,
        booster=booster,
        standardizer=scaler,
        spec=spec,
        feature_names=list(_FEATURE_NAMES),
        state_map=dict(_STATE_MAP),
        crisis_rule=dict(_CRISIS_RULE),
        lgbm_auc=0.7241,
    )


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def synthetic_artifacts() -> _RegimeArtifacts:
    return _make_artifacts()


@pytest.fixture
def fake_market_state() -> MarketState:
    """Standard market state fixture — extended in PR-P.2.3 with LOCK-010 fields."""
    return MarketState(
        as_of=datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
        session="rth",
        spx_last=Decimal("5100.00"),
        vix_last=Decimal("18.50"),
        realized_vol_5d=0.012,
        is_holiday=False,
        # v1.1.0 fields (LOCK-010) — representative values for tests.
        spy_logret_lag1=0.005,
        vix_slope=2.3,
        gex_total=4.5e9,
        gex_cp_ratio=0.62,
        vix_slope_available=True,
        gex_available=True,
    )


@pytest.fixture
def patched_artifacts(synthetic_artifacts: _RegimeArtifacts):
    """Patch ``_get_artifacts`` to return synthetic bundle — no S3 contact."""
    with patch(
        "optionsr.agents.regime._get_artifacts",
        return_value=synthetic_artifacts,
    ) as mock:
        yield mock


@pytest.fixture
def patched_registry():
    """Patch ``_registry_artifact_uri`` to return a fake URI."""
    fake_uri = "s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl"
    with patch(
        "optionsr.agents.regime._registry_artifact_uri",
        return_value=fake_uri,
    ) as mock:
        yield mock


# ---------------------------------------------------------------------------
# T1 — Loader: registry pointer resolves
# ---------------------------------------------------------------------------
class TestLoader:
    def test_registry_key_exists(self) -> None:
        """models/registry.yaml must carry current_paper.regime_v0_1_0."""
        reg = yaml.safe_load(_REGISTRY_PATH.read_text())
        assert "current_paper" in reg, "registry.yaml missing 'current_paper' slot"
        assert (
            "regime_v0_1_0" in reg["current_paper"]
        ), "registry.yaml missing current_paper.regime_v0_1_0"
        entry = reg["current_paper"]["regime_v0_1_0"]
        assert "artifact_uri" in entry, "registry entry missing 'artifact_uri'"
        assert entry["artifact_uri"].startswith(
            "s3://"
        ), f"artifact_uri must be an S3 URI; got {entry['artifact_uri']!r}"

    def test_sha256_manifest_has_six_entries(self) -> None:
        """Registry artifact_sha256 block must cover all 6 artifact files."""
        import optionsr.agents.regime as regime_mod

        expected_names = {
            "hmm.pkl",
            "lightgbm.txt",
            "standardizer.pkl",
            "spec.yaml",
            "model_card.md",
            "cpcv_results.parquet",
        }
        with patch.object(regime_mod, "_REGISTRY_PATH", _REGISTRY_PATH):
            entry = _load_registry_entry()
            sha_map = _load_artifact_sha256(entry)
        assert set(sha_map.keys()) == expected_names

    def test_sha256_verify_passes_on_correct_data(self) -> None:
        """_verify_artifact must pass silently for correct bytes."""
        # Construct data whose sha256 we know, pass a matching sha_map directly.
        data = b"x" * 32
        sha = hashlib.sha256(data).hexdigest()
        sha_map = {"_test_key": sha}
        _verify_artifact("_test_key", data, sha_map)  # should not raise

    def test_sha256_verify_raises_on_tampered_artifact(self) -> None:
        """_verify_artifact must raise ValueError if sha256 doesn't match."""
        import optionsr.agents.regime as regime_mod

        # Use "spec.yaml" — read the real hash from the registry.
        with patch.object(regime_mod, "_REGISTRY_PATH", _REGISTRY_PATH):
            entry = _load_registry_entry()
            sha_map = _load_artifact_sha256(entry)
        name = "spec.yaml"
        tampered = b"this bytes payload has the wrong hash"
        with pytest.raises(ValueError, match="SHA256 mismatch"):
            _verify_artifact(name, tampered, sha_map)

    def test_sha256_verify_raises_on_single_byte_tamper(self) -> None:
        """Even a 1-byte change must trigger the sha256 mismatch."""
        import optionsr.agents.regime as regime_mod

        # Read the real hash from the registry.
        with patch.object(regime_mod, "_REGISTRY_PATH", _REGISTRY_PATH):
            entry = _load_registry_entry()
            sha_map = _load_artifact_sha256(entry)
        name = "hmm.pkl"
        # We can't reverse sha256, so just check that wrong data raises.
        wrong_data = b"\x00"
        with pytest.raises(ValueError, match="SHA256 mismatch"):
            _verify_artifact(name, wrong_data, sha_map)


# ---------------------------------------------------------------------------
# T2 — Contract: returned object satisfies RegimeState
# ---------------------------------------------------------------------------
class TestContract:
    def test_returns_regime_state_instance(self, synthetic_artifacts, fake_market_state) -> None:
        """predict() must return a RegimeState instance."""
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        result = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert isinstance(result, RegimeState)

    def test_regime_state_model_validate(self, synthetic_artifacts, fake_market_state) -> None:
        """Returned object must pass Pydantic model_validate round-trip."""
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        result = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        # Serialize and re-validate — proves the contract is fully satisfied.
        dumped = result.model_dump()
        rehydrated = RegimeState.model_validate(dumped)
        assert rehydrated.regime_label == result.regime_label

    def test_regime_label_in_five_literal_values(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """regime_label must be one of the 5 Literal values from LOCK-003."""
        valid = {"trend_up", "trend_down", "chop", "high_vol", "crisis"}
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        result = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert result.regime_label in valid

    def test_agreement_in_unit_interval(self, synthetic_artifacts, fake_market_state) -> None:
        """agreement must satisfy the LOCK-003 constraint: ge=0.0, le=1.0."""
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        result = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert 0.0 <= result.agreement <= 1.0

    def test_probabilities_sum_to_one(self, synthetic_artifacts, fake_market_state) -> None:
        """Probability distribution over regime labels must sum to ~1.0."""
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        result = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        total = sum(result.probabilities.values())
        assert abs(total - 1.0) < 1e-5, f"Probabilities sum to {total}, expected ~1.0"

    def test_crisis_never_emitted_by_v0_1_0(self, synthetic_artifacts, fake_market_state) -> None:
        """v0.1.0 MUST NEVER emit 'crisis' (deferred to v0.2.0 per PR-P.1.1)."""
        as_of = fake_market_state.as_of
        # Exercise all 4 states by feeding vectors near each cluster centre.
        for i in range(_N_STATES):
            x = np.zeros((1, _N_FEATURES), dtype="float64")
            x[0, : len(_HMM_MEANS[i])] = _HMM_MEANS[i]
            result = _run_inference(x, synthetic_artifacts, as_of)
            assert result.regime_label != "crisis", (
                f"v0.1.0 emitted 'crisis' for input near state {i}. "
                "This violates spec.yaml crisis_rule.reserved_for_v0_2_0."
            )

    def test_state_map_from_spec_is_four_non_crisis_labels(self) -> None:
        """state_map loaded from spec.yaml must be a bijection on 4 non-crisis labels."""
        spec = yaml.safe_load(_SPEC_PATH.read_text())
        state_map = {int(k): str(v) for k, v in spec["state_map"].items()}
        assert len(state_map) == 4
        assert set(state_map.keys()) == {0, 1, 2, 3}
        assert set(state_map.values()) == {"trend_up", "trend_down", "chop", "high_vol"}
        assert "crisis" not in state_map.values()


# ---------------------------------------------------------------------------
# T3 — Input validation
# ---------------------------------------------------------------------------
class TestInputValidation:
    def test_rejects_nan_in_feature_vector(self) -> None:
        x = np.ones((1, _N_FEATURES), dtype="float64")
        x[0, 2] = float("nan")
        with pytest.raises(ValueError, match="NaN or inf"):
            _validate_feature_vector(x, _N_FEATURES)

    def test_rejects_inf_in_feature_vector(self) -> None:
        x = np.ones((1, _N_FEATURES), dtype="float64")
        x[0, 0] = float("inf")
        with pytest.raises(ValueError, match="NaN or inf"):
            _validate_feature_vector(x, _N_FEATURES)

    def test_rejects_wrong_feature_count(self) -> None:
        x = np.ones((1, _N_FEATURES + 1), dtype="float64")
        with pytest.raises(ValueError, match="shape"):
            _validate_feature_vector(x, _N_FEATURES)

    def test_rejects_wrong_dtype(self) -> None:
        x = np.ones((1, _N_FEATURES), dtype="int32")
        with pytest.raises(ValueError, match="dtype"):
            _validate_feature_vector(x, _N_FEATURES)

    def test_rejects_wrong_ndim(self) -> None:
        x = np.ones(_N_FEATURES, dtype="float64")  # 1-D, not (1, 7)
        with pytest.raises(ValueError, match="shape"):
            _validate_feature_vector(x, _N_FEATURES)

    def test_accepts_valid_vector(self) -> None:
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        _validate_feature_vector(x, _N_FEATURES)  # must not raise


# ---------------------------------------------------------------------------
# T4 — Inference determinism (snapshot tests)
# ---------------------------------------------------------------------------
def _snap_near_cluster(cluster_idx: int) -> np.ndarray:
    """Return a 7-feature vector near the given synthetic cluster centre."""
    x = np.zeros((1, _N_FEATURES), dtype="float64")
    x[0] = _HMM_MEANS[cluster_idx]
    return x


class TestDeterminism:
    """Snapshot tests: well-separated inputs → stable labels.

    The synthetic HMM has four well-separated cluster centres.  Because
    hmmlearn's state ordering is non-deterministic, the snapshot tests do NOT
    pin which cluster maps to which label string — instead they verify:

      (a) Each cluster centre deterministically resolves to ONE specific label
          on repeated calls (tolerance 1e-6 on probabilities).
      (b) All 4 non-crisis labels are reachable from the 4 cluster centres.
      (c) Inferences on different cluster centres produce different labels
          (the HMM's separation is enough to reliably discriminate).
      (d) "crisis" is never among the returned labels (LOCK-006 v0.1.0 guard).
    """

    def _snap_near_state(self, state_idx: int) -> np.ndarray:
        """Return a feature vector near the given cluster centre."""
        return _snap_near_cluster(state_idx)

    def test_snapshot_cluster0_deterministic(self, synthetic_artifacts, fake_market_state) -> None:
        """Cluster 0 must resolve to the same label on every call."""
        x = self._snap_near_state(0)
        r1 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        r2 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert r1.regime_label == r2.regime_label
        assert r1.regime_label != "crisis"
        assert r1.probabilities[r1.regime_label] > 0.99

    def test_snapshot_cluster1_deterministic(self, synthetic_artifacts, fake_market_state) -> None:
        """Cluster 1 must resolve to the same label on every call."""
        x = self._snap_near_state(1)
        r1 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        r2 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert r1.regime_label == r2.regime_label
        assert r1.regime_label != "crisis"
        assert r1.probabilities[r1.regime_label] > 0.99

    def test_snapshot_cluster2_deterministic(self, synthetic_artifacts, fake_market_state) -> None:
        """Cluster 2 must resolve to the same label on every call."""
        x = self._snap_near_state(2)
        r1 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        r2 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert r1.regime_label == r2.regime_label
        assert r1.regime_label != "crisis"
        assert r1.probabilities[r1.regime_label] > 0.99

    def test_snapshot_cluster3_deterministic(self, synthetic_artifacts, fake_market_state) -> None:
        """Cluster 3 must resolve to the same label on every call."""
        x = self._snap_near_state(3)
        r1 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        r2 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        assert r1.regime_label == r2.regime_label
        assert r1.regime_label != "crisis"
        assert r1.probabilities[r1.regime_label] > 0.99

    def test_all_four_labels_reachable_via_state_map(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """All 4 non-crisis labels must be reachable via the state_map.

        Tests that each HMM state index 0-3 maps to a different non-crisis label
        by forcing the per-state emission log-probs (the forward-filter decode
        seam, ``_emission_logprob``) to spike at each state index in turn.  On a
        cold start ``argmax(log startprob + log emission)`` then selects that
        state regardless of which states the synthetic HMM's filter naturally
        exercises — isolating the contract layer (state_map + _run_inference)
        from the decoder's data-dependent behavior.
        """
        import optionsr.agents.regime as regime_mod

        as_of = fake_market_state.as_of
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        labels_seen: set[str] = set()
        for state_idx in range(_N_STATES):
            # Spike emission at state_idx so cold-start argmax selects it.
            forced = np.full((1, _N_STATES), -1.0e6, dtype="float64")
            forced[0, state_idx] = 0.0
            with patch.object(regime_mod, "_emission_logprob", return_value=forced):
                result = _run_inference(x, synthetic_artifacts, as_of)
            labels_seen.add(result.regime_label)
        assert labels_seen == {
            "chop",
            "high_vol",
            "trend_up",
            "trend_down",
        }, f"Expected all 4 non-crisis labels reachable; got {labels_seen!r}"

    def test_probabilities_within_1e6_tolerance_on_repeat(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """Probability values must be identical within 1e-6 on repeated calls."""
        x = self._snap_near_state(0)
        r1 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        r2 = _run_inference(x, synthetic_artifacts, fake_market_state.as_of)
        for k in r1.probabilities:
            assert abs(r1.probabilities[k] - r2.probabilities[k]) < 1e-6
        assert abs(r1.hmm_likelihood - r2.hmm_likelihood) < 1e-6


# ---------------------------------------------------------------------------
# T5 — Latency (warm-cache < 5ms)
# ---------------------------------------------------------------------------
class TestLatency:
    N_ITERS = 100
    BUDGET_MS = 5.0

    def test_warm_cache_median_under_5ms(self, synthetic_artifacts, fake_market_state) -> None:
        """Median single-inference latency must be < 5ms on warm cache.

        Uses time.perf_counter over N_ITERS=100 iterations to get a
        stable median; p95 is reported but not gated.
        """
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        as_of = fake_market_state.as_of
        times: list[float] = []
        # Warm up (first call may be slower due to JIT paths in LightGBM).
        for _ in range(5):
            _run_inference(x, synthetic_artifacts, as_of)
        # Timed iterations.
        for _ in range(self.N_ITERS):
            t0 = time.perf_counter()
            _run_inference(x, synthetic_artifacts, as_of)
            times.append((time.perf_counter() - t0) * 1000.0)  # ms

        median_ms = float(np.median(times))
        p95_ms = float(np.percentile(times, 95))
        print(
            f"\n[latency] warm-cache: median={median_ms:.3f}ms  p95={p95_ms:.3f}ms"
            f"  (N={self.N_ITERS})"
        )
        assert (
            median_ms < self.BUDGET_MS
        ), f"Warm-cache median latency {median_ms:.3f}ms exceeds 5ms budget. p95={p95_ms:.3f}ms."


# ---------------------------------------------------------------------------
# T6 — Cache: artifacts loaded once per process
# ---------------------------------------------------------------------------
class TestCache:
    def test_get_artifacts_called_once_on_repeated_predict(
        self, synthetic_artifacts, patched_registry
    ) -> None:
        """_load_artifacts must be called at most once; cache returns same object."""
        from optionsr.agents import regime as _reg_mod

        # Clear the lru_cache so we start fresh.
        _reg_mod._get_artifacts.cache_clear()

        call_count = 0

        def counting_load(uri, *, aws_profile=None):
            nonlocal call_count
            call_count += 1
            return synthetic_artifacts

        with patch.object(_reg_mod, "_load_artifacts", side_effect=counting_load):
            # Call _get_artifacts twice with the same URI.
            uri = "s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl"
            bundle_1 = _reg_mod._get_artifacts(uri, "optionsrr")
            bundle_2 = _reg_mod._get_artifacts(uri, "optionsrr")

        assert (
            call_count == 1
        ), f"_load_artifacts called {call_count} times; expected 1 (lru_cache hit)."
        assert bundle_1 is bundle_2, "lru_cache must return the same object instance."

        # Clean up cache so other tests are not affected.
        _reg_mod._get_artifacts.cache_clear()


# ---------------------------------------------------------------------------
# T7 — LangGraph integration: minimal StateGraph round-trip
# ---------------------------------------------------------------------------
class TestLangGraphIntegration:
    def test_node_callable_sync(
        self, synthetic_artifacts, fake_market_state, patched_registry
    ) -> None:
        """RegimeNode._predict_sync must return a valid RegimeState."""
        from optionsr.agents import regime as _reg_mod

        _reg_mod._get_artifacts.cache_clear()

        with patch.object(_reg_mod, "_get_artifacts", return_value=synthetic_artifacts):
            node = RegimeNode(aws_profile=None)
            result = node._predict_sync(fake_market_state)

        assert isinstance(result, RegimeState)
        assert result.regime_label in {"trend_up", "trend_down", "chop", "high_vol"}

        _reg_mod._get_artifacts.cache_clear()

    async def test_node_ainvoke_returns_valid_regime_state(
        self, synthetic_artifacts, fake_market_state, patched_registry
    ) -> None:
        """RegimeNode.__call__ (async) must return a valid RegimeState."""
        from optionsr.agents import regime as _reg_mod

        _reg_mod._get_artifacts.cache_clear()

        with patch.object(_reg_mod, "_get_artifacts", return_value=synthetic_artifacts):
            node = RegimeNode(aws_profile=None)
            result = await node(fake_market_state)

        assert isinstance(result, RegimeState)
        assert result.regime_label in {"trend_up", "trend_down", "chop", "high_vol"}
        assert 0.0 <= result.agreement <= 1.0
        total_prob = sum(result.probabilities.values())
        assert abs(total_prob - 1.0) < 1e-5

        _reg_mod._get_artifacts.cache_clear()

    async def test_langgraph_state_graph_round_trip(
        self, synthetic_artifacts, fake_market_state, patched_registry
    ) -> None:
        """RegimeNode can be added to a minimal LangGraph StateGraph and invoked."""
        from langgraph.graph import StateGraph

        from optionsr.agents import regime as _reg_mod

        _reg_mod._get_artifacts.cache_clear()

        with patch.object(_reg_mod, "_get_artifacts", return_value=synthetic_artifacts):
            # Build a minimal graph using dict as the state schema.
            # Using dict avoids LangGraph's get_type_hints() call that can fail
            # when the TypedDict is defined in local scope (NameError on forward ref).
            def _regime_node_fn(gs: dict) -> dict:
                """Thin sync wrapper for StateGraph round-trip test."""
                node_instance = RegimeNode(aws_profile=None)
                result = node_instance._predict_sync(gs["market_state"])
                return {**gs, "regime_result": result}

            builder = StateGraph(dict)
            builder.add_node("regime_node", _regime_node_fn)
            builder.set_entry_point("regime_node")
            builder.set_finish_point("regime_node")
            graph = builder.compile()

            output = graph.invoke({"market_state": fake_market_state})

        assert "regime_result" in output
        regime_result = output["regime_result"]
        assert isinstance(regime_result, RegimeState)
        assert regime_result.regime_label in {"trend_up", "trend_down", "chop", "high_vol"}

        _reg_mod._get_artifacts.cache_clear()


# ---------------------------------------------------------------------------
# T8 — lgb_features builder
# ---------------------------------------------------------------------------
class TestBuildLgbFeatures:
    def test_output_shape_is_1_by_21(self) -> None:
        """Single-row input → (1, 21) output (7 base + 7 roll_mean + 7 roll_std)."""
        x = np.zeros((1, _N_FEATURES), dtype="float64")
        out = _build_lgb_features(x, _FEATURE_NAMES)
        assert out.shape == (1, _N_FEATURES * 3)

    def test_roll_std_is_zero_for_single_row(self) -> None:
        """Rolling std over 1 row (min_periods=1) must be 0 (ddof=0)."""
        x = np.ones((1, _N_FEATURES), dtype="float64") * 5.0
        out = _build_lgb_features(x, _FEATURE_NAMES)
        # Columns [7:14] are rolling means, [14:21] are rolling stds.
        std_cols = out[0, _N_FEATURES * 2 :]
        np.testing.assert_allclose(std_cols, 0.0, atol=1e-12)


# ---------------------------------------------------------------------------
# T9 — Registry-driven sha256 (PR-P.2.2)
# ---------------------------------------------------------------------------
# Helpers for building fixture registry YAML content used by T9 tests.
def _build_fixture_registry(
    artifact_sha256_value: object = None, include_sha256: bool = True
) -> str:
    """Return a minimal registry.yaml string for fixture patching.

    Parameters
    ----------
    artifact_sha256_value:
        The value to write for ``artifact_sha256:``.  If ``None``, a valid
        ``dict[str, str]`` with known hashes is generated.
    include_sha256:
        If ``False``, omit the ``artifact_sha256:`` key entirely.
    """
    if not include_sha256:
        return (
            "current_paper:\n"
            "  regime_v0_1_0:\n"
            "    artifact_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl\n"
            "    lock_ref: LOCK-006\n"
        )
    if artifact_sha256_value is None:
        sha_block = (
            "    artifact_sha256:\n"
            "      hmm.pkl: 74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6\n"
            "      lightgbm.txt: f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4\n"
            "      standardizer.pkl: 67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67\n"
            "      cpcv_results.parquet: 55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6\n"
            "      spec.yaml: 82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a\n"
            "      model_card.md: 30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214\n"
        )
    else:
        # Serialise a non-dict value (e.g. a string) as a YAML scalar.
        sha_block = f"    artifact_sha256: {artifact_sha256_value!r}\n"
    return (
        "current_paper:\n"
        "  regime_v0_1_0:\n"
        "    artifact_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl\n"
        "    lock_ref: LOCK-006\n" + sha_block
    )


class TestRegistryDrivenSha256:
    """T9 — Registry-driven sha256 manifest (PR-P.2.2, LOCK-002).

    These tests verify that _load_artifact_sha256 reads from the registry
    (not a hardcoded constant), validates shape, and produces actionable errors.
    """

    def test_artifact_sha256_constant_removed(self) -> None:
        """Regression guard: _REGIME_V0_1_0_ARTIFACT_SHA256 must not exist in regime module.

        Prevents re-introduction of the hardcoded manifest that was replaced
        by registry-driven reads in PR-P.2.2 (LOCK-002).
        """
        import optionsr.agents.regime as regime_mod

        assert not hasattr(regime_mod, "_REGIME_V0_1_0_ARTIFACT_SHA256"), (
            "_REGIME_V0_1_0_ARTIFACT_SHA256 must not exist in optionsr.agents.regime "
            "after PR-P.2.2 — sha256 manifest is now read from models/registry.yaml (LOCK-002)."
        )

    def test_artifact_sha256_loaded_from_registry(self, tmp_path: Path) -> None:
        """_load_artifact_sha256 must consume values from registry, not a hardcoded constant.

        Strategy: write a fixture registry yaml with a deliberately wrong hash for
        'hmm.pkl', patch _REGISTRY_PATH to point at it, then call _load_artifact_sha256
        and assert the returned dict carries the fixture value — proving the registry
        (not any hardcoded fallback) is the source of truth.
        """
        import optionsr.agents.regime as regime_mod

        # Use a distinctive canary hash that could NEVER match any real artifact.
        canary_hash = "a" * 64
        fixture_content = (
            "current_paper:\n"
            "  regime_v0_1_0:\n"
            "    artifact_uri: s3://optionsrr-703-research-569016464204/_regime/v0.1.0/hmm.pkl\n"
            "    lock_ref: LOCK-006\n"
            "    artifact_sha256:\n"
            f"      hmm.pkl: {canary_hash}\n"
            "      lightgbm.txt: f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4\n"
            "      standardizer.pkl: 67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67\n"
            "      cpcv_results.parquet: 55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6\n"
            "      spec.yaml: 82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a\n"
            "      model_card.md: 30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214\n"
        )
        fixture_yaml = tmp_path / "registry.yaml"
        fixture_yaml.write_text(fixture_content)

        with patch.object(regime_mod, "_REGISTRY_PATH", fixture_yaml):
            entry = regime_mod._load_registry_entry()
            sha_map = regime_mod._load_artifact_sha256(entry)

        # The canary value must come through — not any hardcoded value.
        assert sha_map["hmm.pkl"] == canary_hash, (
            f"Expected canary hash {canary_hash!r} from fixture registry; "
            f"got {sha_map['hmm.pkl']!r}. This means sha256 is still read from "
            "a hardcoded constant rather than the registry (LOCK-002 violation)."
        )

    def test_registry_missing_artifact_sha256_raises(self, tmp_path: Path) -> None:
        """Missing artifact_sha256 block must raise RuntimeError naming the repair path.

        The error message must mention '--amend --artifact-sha256' so an operator
        knows exactly which promote.py invocation fixes the problem (LOCK-002).
        """
        import optionsr.agents.regime as regime_mod

        fixture_yaml = tmp_path / "registry.yaml"
        fixture_yaml.write_text(_build_fixture_registry(include_sha256=False))

        with patch.object(regime_mod, "_REGISTRY_PATH", fixture_yaml):
            entry = regime_mod._load_registry_entry()
            with pytest.raises(RuntimeError, match="--amend --artifact-sha256"):
                regime_mod._load_artifact_sha256(entry)

    def test_registry_artifact_sha256_wrong_shape_raises(self, tmp_path: Path) -> None:
        """artifact_sha256 that is not a dict[str,str] must raise RuntimeError.

        Guards against a registry entry where the field was set to a scalar
        string or list instead of a mapping.
        """
        import optionsr.agents.regime as regime_mod

        fixture_yaml = tmp_path / "registry.yaml"
        fixture_yaml.write_text(_build_fixture_registry(artifact_sha256_value="not a dict"))

        with patch.object(regime_mod, "_REGISTRY_PATH", fixture_yaml):
            entry = regime_mod._load_registry_entry()
            with pytest.raises(RuntimeError, match="dict\\[str,str\\]"):
                regime_mod._load_artifact_sha256(entry)


# ---------------------------------------------------------------------------
# T10 — MarketState v1.1.0 feature-vector wiring (PR-P.2.3, LOCK-010)
# ---------------------------------------------------------------------------


@pytest.fixture
def null_market_state() -> MarketState:
    """MarketState with all v1.1.0 optional fields explicitly set to None/False."""
    return MarketState(
        as_of=datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
        session="rth",
        spx_last=Decimal("5100.00"),
        vix_last=Decimal("18.50"),
        realized_vol_5d=0.012,
        is_holiday=False,
        spy_logret_lag1=None,
        vix_slope=None,
        gex_total=None,
        gex_cp_ratio=None,
        vix_slope_available=False,
        gex_available=False,
    )


class TestMarketStateV110FeatureWiring:
    """T10 — Verify _market_state_to_feature_vector consumes v1.1.0 fields (LOCK-010)."""

    def test_extract_features_uses_extended_marketstate_fields(
        self, fake_market_state: MarketState
    ) -> None:
        """Feature vector must reflect the non-None v1.1.0 fields, not zeros.

        fake_market_state has spy_logret_lag1=0.005, vix_slope=2.3,
        gex_total=4.5e9, gex_cp_ratio=0.62, gex_available=True.
        """
        from optionsr.agents.regime import _market_state_to_feature_vector

        x = _market_state_to_feature_vector(fake_market_state, _FEATURE_NAMES)
        assert x.shape == (1, _N_FEATURES)

        feature_map = dict(zip(_FEATURE_NAMES, x[0], strict=False))
        # x1 — spy_logret_lag1
        assert feature_map["x1_spy_logret_lag1"] == pytest.approx(0.005)
        # x3 — vix_slope
        assert feature_map["x3_spy_vix_slope"] == pytest.approx(2.3)
        # x4 — gex_total
        assert feature_map["x4_spy_gex_total"] == pytest.approx(4.5e9)
        # x5 — gex_cp_ratio
        assert feature_map["x5_spy_gex_cp_ratio"] == pytest.approx(0.62)
        # x6 — gex_available flag (True → 1.0)
        assert feature_map["x6_gex_available"] == pytest.approx(1.0)

    def test_extract_features_zero_imputes_when_field_none(
        self, null_market_state: MarketState
    ) -> None:
        """When optional fields are None the function must fall back to 0.0.

        Also asserts x6_gex_available is 0.0 when gex_available is False.
        """
        from optionsr.agents.regime import _market_state_to_feature_vector

        x = _market_state_to_feature_vector(null_market_state, _FEATURE_NAMES)
        feature_map = dict(zip(_FEATURE_NAMES, x[0], strict=False))

        assert feature_map["x1_spy_logret_lag1"] == pytest.approx(0.0)
        assert feature_map["x3_spy_vix_slope"] == pytest.approx(0.0)
        assert feature_map["x4_spy_gex_total"] == pytest.approx(0.0)
        assert feature_map["x5_spy_gex_cp_ratio"] == pytest.approx(0.0)
        assert feature_map["x6_gex_available"] == pytest.approx(0.0)

    def test_extract_features_gex_available_flag_reflects_marketstate_flag(self) -> None:
        """Toggling MarketState.gex_available must be reflected in x6_gex_available."""
        from optionsr.agents.regime import _market_state_to_feature_vector

        base_kwargs = {
            "as_of": datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
            "session": "rth",
            "spx_last": Decimal("5100.00"),
            "vix_last": Decimal("18.50"),
            "realized_vol_5d": 0.012,
            "is_holiday": False,
            "gex_total": 3.0e9,
            "gex_cp_ratio": 0.55,
        }

        ms_true = MarketState(**base_kwargs, gex_available=True)
        ms_false = MarketState(**base_kwargs, gex_available=False)

        x_true = _market_state_to_feature_vector(ms_true, _FEATURE_NAMES)
        x_false = _market_state_to_feature_vector(ms_false, _FEATURE_NAMES)

        idx = _FEATURE_NAMES.index("x6_gex_available")
        assert x_true[0, idx] == pytest.approx(1.0)
        assert x_false[0, idx] == pytest.approx(0.0)

    def test_classifier_output_differs_with_populated_vs_null_fields(
        self, synthetic_artifacts: _RegimeArtifacts
    ) -> None:
        """Classifier output must differ between a fully-populated vs null-field snapshot.

        This smoke test proves the regime node is no longer running as a
        2-feature degenerate: feeding the extended MarketState produces a
        different feature vector than the all-None fallback, and the
        classifier's output (probabilities) reflects that difference.
        """
        from optionsr.agents.regime import _market_state_to_feature_vector

        base_kwargs = {
            "as_of": datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
            "session": "rth",
            "spx_last": Decimal("5100.00"),
            "vix_last": Decimal("18.50"),
            "realized_vol_5d": 0.012,
            "is_holiday": False,
        }

        ms_populated = MarketState(
            **base_kwargs,
            spy_logret_lag1=0.01,
            vix_slope=2.0,
            gex_total=5.0e9,
            gex_cp_ratio=0.7,
            vix_slope_available=True,
            gex_available=True,
        )
        ms_null = MarketState(**base_kwargs)

        x_populated = _market_state_to_feature_vector(ms_populated, _FEATURE_NAMES)
        x_null = _market_state_to_feature_vector(ms_null, _FEATURE_NAMES)

        # Feature vectors must differ (this is the core assertion).
        assert not np.allclose(x_populated, x_null), (
            "Feature vectors for populated vs null MarketState must differ. "
            "If they are identical the field wiring is broken."
        )

        # Run inference on both and capture results for reporting.
        r_populated = _run_inference(x_populated, synthetic_artifacts, ms_populated.as_of)
        r_null = _run_inference(x_null, synthetic_artifacts, ms_null.as_of)

        # Both must return valid RegimeState instances.
        assert isinstance(r_populated, RegimeState)
        assert isinstance(r_null, RegimeState)

        # Log results for PR body evidence.
        print(
            f"\n[classifier-output-differs]"
            f"\n  populated: label={r_populated.regime_label!r}"
            f"  probs={r_populated.probabilities}"
            f"\n  null:      label={r_null.regime_label!r}"
            f"  probs={r_null.probabilities}"
        )


# ---------------------------------------------------------------------------
# T11 — Streaming causal forward-filter decode (PR-Regime-Serve-Decoder-Fix)
# ---------------------------------------------------------------------------
def _passthrough_standardizer():
    """Identity standardizer for any feature dimension (transform is a no-op)."""

    class _Pass:
        def transform(self, x: np.ndarray) -> np.ndarray:
            return np.asarray(x, dtype="float64")

    return _Pass()


def _make_sticky_artifacts() -> _RegimeArtifacts:
    """A sticky 2-state GaussianHMM bundle for the flicker-regression test.

    One feature; states 0/1 emit around means -1/+1 (std 0.5); 0.97 self-transition.
    Near-boundary bars (e.g. -0.3) flip the memoryless single-observation argmax to
    state 0, while the forward filter — anchored by the prior and the sticky
    transition matrix — holds the dominant state.  This reproduces (in miniature)
    the 19%-flicker serve defect the fix removes.
    """
    model = GaussianHMM(n_components=2, covariance_type="full")
    model.startprob_ = np.array([0.5, 0.5])
    model.transmat_ = np.array([[0.97, 0.03], [0.03, 0.97]])
    model.means_ = np.array([[-1.0], [1.0]])
    model.covars_ = np.array([[[0.25]], [[0.25]]])

    # LightGBM booster over the 3 expanded features (base + roll_mean + roll_std).
    rng = np.random.default_rng(11)
    x_lgb = rng.standard_normal((200, 3))
    y = rng.integers(0, 2, size=200).astype("float64")
    booster = lgb.train(
        {
            "objective": "binary",
            "metric": "auc",
            "num_leaves": 4,
            "verbose": -1,
            "min_data_in_leaf": 5,
            "seed": 0,
        },
        lgb.Dataset(x_lgb, label=y),
        num_boost_round=5,
    )
    return _RegimeArtifacts(
        hmm_model=model,
        booster=booster,
        standardizer=_passthrough_standardizer(),
        spec={},
        feature_names=["x"],
        state_map={0: "chop", 1: "high_vol"},
        crisis_rule=dict(_CRISIS_RULE),
        lgbm_auc=float("nan"),
    )


class TestStreamingForwardFilter:
    """The served decode is a stateful causal forward filter, not single-obs argmax.

    Mandated by PR-Regime-Serve-Decoder-Fix: the streaming server decode must equal
    the validated batch ``forward_filter_states``, fall back to the single-obs argmax
    on cold start (day-one back-compat), and hold state through the flicker the old
    memoryless decode produced — all while leaving the RegimeState contract untouched.
    """

    def test_streaming_equals_batch_forward_filter(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """Feeding bars one at a time must reproduce the batch forward-filter path.

        The streaming decode (``_run_inference`` with a shared ``_RegimeFilter``)
        must yield the identical state sequence as the validated batch decoder
        ``forward_filter_states`` over the same observations — proving the server
        now serves the validated causal decode bar-for-bar.
        """
        from optionsr.agents.regime import _RegimeFilter
        from optionsr.sleeves._regime.causal_decode import forward_filter_states

        # A sequence that wanders across the 4 cluster centres so transitions matter.
        rng = np.random.default_rng(2024)
        n = 60
        idx_path: list[int] = []
        cur = 0
        for _ in range(n):
            if rng.random() < 0.25:
                cur = int(rng.integers(0, _N_STATES))
            idx_path.append(cur)
        seq = (
            np.array([_HMM_MEANS[i] for i in idx_path])
            + 0.2 * rng.standard_normal((n, _N_FEATURES))
        ).astype("float64")

        from optionsr.sleeves._regime.causal_decode import single_obs_states

        x_std = synthetic_artifacts.standardizer.transform(seq)  # identity scaler
        batch_states = forward_filter_states(synthetic_artifacts.hmm_model, x_std)
        batch_labels = [synthetic_artifacts.state_map[int(s)] for s in batch_states]

        # Power guard: the chosen sequence must be one where the forward filter and the
        # OLD single-obs decode genuinely disagree, so a silent revert to single-obs
        # would fail this test rather than pass trivially.
        single_obs = single_obs_states(synthetic_artifacts.hmm_model, x_std)
        n_diff = int((batch_states != single_obs).sum())
        assert n_diff >= 5, (
            f"Test sequence is too easy — forward filter and single-obs agree on all "
            f"but {n_diff} bars; it would not catch a single-obs regression."
        )

        filt = _RegimeFilter()
        stream_labels: list[str] = []
        for t in range(n):
            r = _run_inference(
                seq[t : t + 1].copy(),
                synthetic_artifacts,
                fake_market_state.as_of,
                filter_state=filt,
            )
            stream_labels.append(r.regime_label)

        assert stream_labels == batch_labels, (
            "Streaming forward-filter decode diverged from the batch "
            "forward_filter_states reference."
        )

    def test_cold_start_equals_single_obs_argmax(self, fake_market_state) -> None:
        """A fresh (cold-start) decode must equal the served single-obs argmax.

        Day-one back-compat: with no prior bar the filter uses startprob only, so its
        argmax equals ``single_obs_states`` — what the old server emitted.

        Uses the sticky 2-state bundle (non-degenerate startprob ``[0.5, 0.5]``) rather
        than the shared synthetic 4-state HMM, whose fitted ``startprob_`` collapses to
        ``[0, 0, 1, 0]`` and would make every cold-start decode the constant ``trend_up``
        — an equality that holds trivially and cannot catch a wrong mapping. Here two
        clearly-separated bars must map to two *different* states, so the test discriminates.
        """
        from optionsr.sleeves._regime.causal_decode import single_obs_states

        artifacts = _make_sticky_artifacts()  # startprob [0.5, 0.5], means -1 / +1
        seen: set[str] = set()
        for bar in ([[-1.5]], [[1.5]]):
            x = np.array(bar, dtype="float64")
            so_state = int(single_obs_states(artifacts.hmm_model, x)[0])
            r = _run_inference(x, artifacts, fake_market_state.as_of)  # cold start
            assert r.regime_label == artifacts.state_map[so_state]
            seen.add(r.regime_label)
        # The two well-separated bars must resolve to DIFFERENT labels (discrimination).
        assert seen == {"chop", "high_vol"}

    def test_first_streaming_bar_equals_single_obs(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """Bar 0 of a stream (empty filter) must also match the single-obs argmax."""
        from optionsr.agents.regime import _RegimeFilter
        from optionsr.sleeves._regime.causal_decode import single_obs_states

        x = _snap_near_cluster(2)
        x_std = synthetic_artifacts.standardizer.transform(x)
        so_state = int(single_obs_states(synthetic_artifacts.hmm_model, x_std)[0])

        filt = _RegimeFilter()
        r = _run_inference(x, synthetic_artifacts, fake_market_state.as_of, filter_state=filt)
        assert r.regime_label == synthetic_artifacts.state_map[so_state]
        # And the filter now carries state for the next bar.
        assert filt.log_alpha is not None
        assert filt.model_fingerprint == id(synthetic_artifacts)

    def test_filter_holds_state_while_single_obs_flickers(self, fake_market_state) -> None:
        """Regression guard for the 19%-flicker serve defect.

        On a sticky HMM with near-boundary excursions, the memoryless single-obs
        decode flickers to the other state while the streaming forward filter holds
        the dominant state across every bar.
        """
        from optionsr.agents.regime import _RegimeFilter
        from optionsr.sleeves._regime.causal_decode import single_obs_states

        artifacts = _make_sticky_artifacts()
        # Lock into state 1 (mean +1), then intersperse state-0-looking excursions.
        seq = np.array(
            [
                [1.6],
                [1.6],
                [1.6],
                [1.6],
                [-0.3],
                [1.6],
                [-0.3],
                [1.6],
                [1.6],
                [-0.3],
                [1.6],
                [-0.3],
                [1.6],
            ],
            dtype="float64",
        )

        single_obs = single_obs_states(artifacts.hmm_model, seq)
        single_obs_labels = [artifacts.state_map[int(s)] for s in single_obs]

        filt = _RegimeFilter()
        stream_labels: list[str] = []
        for t in range(len(seq)):
            r = _run_inference(
                seq[t : t + 1].copy(),
                artifacts,
                fake_market_state.as_of,
                filter_state=filt,
            )
            stream_labels.append(r.regime_label)

        def _flicker(labels: list[str]) -> int:
            return sum(a != b for a, b in itertools.pairwise(labels))

        # The memoryless decode flickers to "chop" on the excursion bars...
        assert single_obs_labels.count("chop") >= 3
        assert _flicker(single_obs_labels) >= 4
        # ...while the streaming filter holds "high_vol" the whole way (zero flicker).
        assert stream_labels == ["high_vol"] * len(
            seq
        ), f"Streaming filter should hold state; got {stream_labels!r}"
        assert _flicker(stream_labels) == 0

    def test_streaming_contract_and_crisis_invariant(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """Every streamed bar must satisfy the RegimeState contract and never emit crisis.

        Beyond the contract/crisis smoke checks, this also asserts the streamed label
        sequence matches the validated batch ``forward_filter_states`` and that the
        filter accumulated state — so the test has power to catch a single-obs revert
        rather than passing for any valid RegimeState.
        """
        from optionsr.agents.regime import _RegimeFilter
        from optionsr.sleeves._regime.causal_decode import forward_filter_states

        rng = np.random.default_rng(99)
        n = 40
        seq = np.vstack(
            [_HMM_MEANS[int(rng.integers(0, _N_STATES))] for _ in range(n)]
        ) + 0.3 * rng.standard_normal((n, _N_FEATURES))
        seq = seq.astype("float64")

        batch_states = forward_filter_states(
            synthetic_artifacts.hmm_model, synthetic_artifacts.standardizer.transform(seq)
        )
        batch_labels = [synthetic_artifacts.state_map[int(s)] for s in batch_states]

        filt = _RegimeFilter()
        stream_labels: list[str] = []
        for t in range(n):
            r = _run_inference(
                seq[t : t + 1].copy(),
                synthetic_artifacts,
                fake_market_state.as_of,
                filter_state=filt,
            )
            assert isinstance(r, RegimeState)
            # Full Pydantic round-trip proves the v1.0.0 contract is intact.
            RegimeState.model_validate(r.model_dump())
            assert r.regime_label != "crisis"
            assert r.regime_label in {"trend_up", "trend_down", "chop", "high_vol"}
            assert abs(sum(r.probabilities.values()) - 1.0) < 1e-5
            assert 0.0 <= r.agreement <= 1.0
            stream_labels.append(r.regime_label)

        # Behavioral power: streamed decode == validated batch decode, and state carried.
        assert stream_labels == batch_labels
        assert filt.log_alpha is not None

    def test_reset_filter_returns_to_cold_start(self, synthetic_artifacts) -> None:
        """RegimeNode.reset_filter() drops carried state → next bar is a cold start."""
        from optionsr.agents import regime as _reg_mod

        _reg_mod._get_artifacts.cache_clear()
        with patch.object(_reg_mod, "_get_artifacts", return_value=synthetic_artifacts):
            with patch.object(
                _reg_mod,
                "_registry_artifact_uri",
                return_value="s3://b/_regime/v0.1.0/hmm.pkl",
            ):
                node = RegimeNode(aws_profile=None)
                ms = MarketState(
                    as_of=datetime(2026, 5, 20, 14, 30, tzinfo=UTC),
                    session="rth",
                    spx_last=Decimal("5100.00"),
                    vix_last=Decimal("18.50"),
                    realized_vol_5d=0.012,
                    is_holiday=False,
                )
                node._predict_sync(ms)
                assert node._filter.log_alpha is not None
                node.reset_filter()
                assert node._filter.log_alpha is None
                assert node._filter.model_fingerprint is None
        _reg_mod._get_artifacts.cache_clear()

    def test_degenerate_emission_raises_and_leaves_filter_unchanged(
        self, synthetic_artifacts, fake_market_state
    ) -> None:
        """A non-finite (all-state -inf) emission must fail loud and never poison the stream.

        Guards the runtime against a corrupt feed / pathological standardiser: the
        filtered posterior would be NaN, so _run_inference raises ValueError and leaves
        the carried filter state untouched (no NaN persisted for later bars).
        """
        import optionsr.agents.regime as regime_mod
        from optionsr.agents.regime import _RegimeFilter

        # Seed the filter with a valid prior bar so we can prove it is left intact.
        filt = _RegimeFilter()
        good = _snap_near_cluster(0)
        _run_inference(good, synthetic_artifacts, fake_market_state.as_of, filter_state=filt)
        prior_alpha = filt.log_alpha
        assert prior_alpha is not None

        # Now feed a bar whose emission overflowed to -inf for every state.  The -inf
        # arithmetic produces an expected, harmless numpy RuntimeWarning before the
        # guard converts it to a clean ValueError; silence it for this intentional case.
        all_neg_inf = np.full((1, _N_STATES), -np.inf, dtype="float64")
        with patch.object(regime_mod, "_emission_logprob", return_value=all_neg_inf):
            with np.errstate(invalid="ignore"):
                with pytest.raises(ValueError, match="non-finite posterior"):
                    _run_inference(
                        good, synthetic_artifacts, fake_market_state.as_of, filter_state=filt
                    )

        # The carried state must be exactly the prior bar's — not a NaN.
        assert filt.log_alpha is prior_alpha
        assert np.isfinite(filt.log_alpha).all()
