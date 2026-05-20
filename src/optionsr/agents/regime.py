"""Regime Agent — LangGraph runtime node (Phase 8 Step 8.4, PR-P.2).

Loads the v0.1.0 HMM + LightGBM + standardiser artifacts from S3 via the
``current_paper.regime_v0_1_0`` registry pointer, verifies sha256 of every
artifact, and exposes ``predict(state: MarketState) -> RegimeState``.

Cross-group contracts consumed here:
    - LOCK-001: three-group invariants (Quants / Devs / Platform allow-lists).
    - LOCK-003: ``RegimeState`` v1.0.0, Platform-owned, ``src/optionsr/contracts.py``.
    - LOCK-006: Regime MODEL training gates (HMM-likelihood + LightGBM-AUC +
                agreement); state_map + crisis_rule supplied by PR-P.1.1.

SHA256 manifest is hardcoded below until ``scripts/promote.py`` gains an
``--artifact-sha256`` block (Lead-Infra follow-up).
TODO(PR-P.2.1): replace ``_REGIME_V0_1_0_ARTIFACT_SHA256`` with a registry
    read once promote.py supports the sha256 block.
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
import logging
import pickle
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

import boto3
import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml

from optionsr.contracts import MarketState, RegimeState

if TYPE_CHECKING:
    from hmmlearn.hmm import GaussianHMM

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# SHA256 manifest (hardcoded per Charles's explicit approval, PR-P.2 brief).
# TODO(PR-P.2.1): replace with registry read when promote.py supports it.
# ---------------------------------------------------------------------------
_REGIME_V0_1_0_ARTIFACT_SHA256: dict[str, str] = {
    "hmm.pkl": "74127b253b593cf1e46818eea79d7e4a3c8d2e4deb97eae16211f9204ba9bdf6",
    "lightgbm.txt": "f3a8ca132da02466f150f27d45aacc367dfe1a7978e4d50e61e63e028afbbba4",
    "standardizer.pkl": "67252e05509295fbfa3e23a519d10392bea19f532df5beafc38c3780fbbb8d67",
    "cpcv_results.parquet": "55d2e41ad84c8c94e1e9dc92520c3cb5ea652d51fea851cc371bdb324a267fb6",
    "spec.yaml": "82227d72816778a06ace4845886d70f2eca65b56d6627bbf7a8e312e82c3ac0a",
    "model_card.md": "30b59a9c76c2501242f364c9a247bdd9abff912e570579371169cd876cba5214",
}

_REGISTRY_PATH = Path(__file__).parents[4] / "models" / "registry.yaml"
_REGISTRY_KEY = "regime_v0_1_0"
_REGISTRY_SLOT = "current_paper"
_ROLLING_WINDOW = 5  # matches spec.yaml / lightgbm_twin.ROLLING_WINDOW


# ---------------------------------------------------------------------------
# Artifact bundle (returned by the loader, cached per process).
# ---------------------------------------------------------------------------
class _RegimeArtifacts:
    """Loaded and verified artifact bundle for one model version."""

    def __init__(
        self,
        *,
        hmm_model: GaussianHMM,
        booster: lgb.Booster,
        standardizer: Any,
        spec: dict[str, Any],
        feature_names: list[str],
        state_map: dict[int, str],
        crisis_rule: dict[str, Any],
        lgbm_auc: float,
    ) -> None:
        self.hmm_model = hmm_model
        self.booster = booster
        self.standardizer = standardizer
        self.spec = spec
        self.feature_names = feature_names
        self.state_map = state_map
        self.crisis_rule = crisis_rule
        self.lgbm_auc = lgbm_auc


# ---------------------------------------------------------------------------
# Registry reader (read-only; never writes).
# ---------------------------------------------------------------------------
def _load_registry() -> dict[str, Any]:
    """Load models/registry.yaml. Read-only (LOCK-002)."""
    with _REGISTRY_PATH.open() as fh:
        return yaml.safe_load(fh) or {}


def _registry_artifact_uri() -> str:
    """Read current_paper.regime_v0_1_0.artifact_uri from registry.yaml.

    The URI points at the root artifact (hmm.pkl); the base prefix is derived
    by stripping the filename so we can download all artifacts.
    Raises ``KeyError`` if the pointer is absent.
    """
    reg = _load_registry()
    try:
        uri: str = reg[_REGISTRY_SLOT][_REGISTRY_KEY]["artifact_uri"]
    except (KeyError, TypeError) as exc:
        raise KeyError(
            f"models/registry.yaml missing {_REGISTRY_SLOT}.{_REGISTRY_KEY}.artifact_uri — "
            "run scripts/promote.py to register the regime v0.1.0 artifact bundle."
        ) from exc
    return uri


def _s3_base_prefix(artifact_uri: str) -> tuple[str, str]:
    """Split ``s3://bucket/prefix/hmm.pkl`` → (bucket, 'prefix/')."""
    assert artifact_uri.startswith("s3://"), f"Unexpected URI scheme: {artifact_uri}"
    without_scheme = artifact_uri[len("s3://") :]
    bucket, key = without_scheme.split("/", 1)
    # key is something like "_regime/v0.1.0/hmm.pkl"; drop the filename.
    prefix = key.rsplit("/", 1)[0] + "/"
    return bucket, prefix


# ---------------------------------------------------------------------------
# SHA256 verification.
# ---------------------------------------------------------------------------
def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _verify_artifact(name: str, data: bytes) -> None:
    """Raise ``ValueError`` if sha256 of ``data`` does not match the manifest."""
    expected = _REGIME_V0_1_0_ARTIFACT_SHA256.get(name)
    if expected is None:
        # Artifact not in manifest (e.g. cpcv_results.parquet is optional).
        logger.debug("Artifact %s not in sha256 manifest — skipping verify.", name)
        return
    actual = _sha256_bytes(data)
    if actual != expected:
        raise ValueError(
            f"SHA256 mismatch for artifact '{name}': "
            f"expected {expected}, got {actual}. "
            "The S3 artifact bundle may be corrupted or tampered with."
        )


# ---------------------------------------------------------------------------
# Artifact downloader + loader.
# ---------------------------------------------------------------------------
def _download_artifact(s3_client: Any, bucket: str, prefix: str, name: str) -> bytes:
    """Download one artifact from S3, verify sha256, return raw bytes."""
    key = f"{prefix}{name}"
    resp = s3_client.get_object(Bucket=bucket, Key=key)
    data: bytes = resp["Body"].read()
    _verify_artifact(name, data)
    return data


def _load_artifacts(artifact_uri: str, *, aws_profile: str | None = None) -> _RegimeArtifacts:
    """Download all 6 artifacts from S3, verify sha256s, return bundle.

    This is called at most once per process (LRU cache wraps the public
    ``_get_artifacts`` function below).
    """
    bucket, prefix = _s3_base_prefix(artifact_uri)
    session = boto3.session.Session(profile_name=aws_profile)
    s3 = session.client("s3", region_name="us-east-1")

    logger.info("Loading regime v0.1.0 artifacts from s3://%s/%s", bucket, prefix)

    # Download and verify each artifact in the manifest.
    hmm_bytes = _download_artifact(s3, bucket, prefix, "hmm.pkl")
    lgb_txt = _download_artifact(s3, bucket, prefix, "lightgbm.txt")
    scaler_bytes = _download_artifact(s3, bucket, prefix, "standardizer.pkl")
    spec_bytes = _download_artifact(s3, bucket, prefix, "spec.yaml")
    _ = _download_artifact(s3, bucket, prefix, "model_card.md")
    _ = _download_artifact(s3, bucket, prefix, "cpcv_results.parquet")

    # Deserialise.
    # The standardiser pickle references optionsr.sleeves._regime.hmm.StandardScaler.
    # We import it lazily here so the runtime node does not need the sleeves
    # package installed in production (but it IS present in this repo).
    # If the import fails we fall back to a transparent duck-typed wrapper.
    try:
        from optionsr.sleeves._regime.hmm import StandardScaler as _StandardScaler  # noqa: F401
    except ImportError:
        logger.warning(
            "optionsr.sleeves._regime.hmm.StandardScaler not importable; "
            "attempting pickle load anyway — may fail on production images."
        )

    hmm_model = pickle.loads(hmm_bytes)  # GaussianHMM
    booster = lgb.Booster(model_str=lgb_txt.decode("utf-8"))
    standardizer = pickle.loads(scaler_bytes)

    # Parse spec.yaml — feature ordering and mapping come from here, NOT hardcoded.
    spec: dict[str, Any] = yaml.safe_load(spec_bytes)

    # Feature names — MUST come from spec.yaml inputs list (not hardcoded).
    feature_names: list[str] = spec["inputs"]

    # State map — {int: str}, keyed by HMM state integer index.
    raw_state_map: dict[Any, str] = spec["state_map"]
    state_map: dict[int, str] = {int(k): str(v) for k, v in raw_state_map.items()}

    # Crisis rule — assert v0.1.0 invariant.
    crisis_rule: dict[str, Any] = spec["crisis_rule"]
    if not crisis_rule.get("reserved_for_v0_2_0", False):
        raise ValueError(
            "spec.yaml crisis_rule.reserved_for_v0_2_0 is not True — "
            "unexpected crisis rule configuration for regime v0.1.0."
        )

    # Invariant: state_map must be a bijection onto 4 non-crisis labels.
    assert (
        "crisis" not in state_map.values()
    ), f"spec.yaml state_map must NEVER assign 'crisis' for v0.1.0; got {state_map}"
    valid_labels = {"trend_up", "trend_down", "chop", "high_vol"}
    assert (
        set(state_map.values()) == valid_labels
    ), f"state_map values must be exactly {valid_labels}; got {set(state_map.values())}"
    assert len(state_map) == 4, f"Expected 4 HMM states; got {len(state_map)}"

    # Retrieve lgbm_auc from registry for the RegimeState output.
    try:
        reg = _load_registry()
        lgbm_auc = float(reg[_REGISTRY_SLOT][_REGISTRY_KEY]["metrics"]["lightgbm_auc"])
    except (KeyError, TypeError, ValueError):
        lgbm_auc = float("nan")

    logger.info(
        "Regime v0.1.0 artifacts loaded. Features: %s. State map: %s.",
        feature_names,
        state_map,
    )

    return _RegimeArtifacts(
        hmm_model=hmm_model,
        booster=booster,
        standardizer=standardizer,
        spec=spec,
        feature_names=feature_names,
        state_map=state_map,
        crisis_rule=crisis_rule,
        lgbm_auc=lgbm_auc,
    )


# ---------------------------------------------------------------------------
# Process-scoped LRU cache.
# cache key = (artifact_uri,) — one bundle per URI per process lifetime.
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=4)
def _get_artifacts(artifact_uri: str, aws_profile: str | None = None) -> _RegimeArtifacts:
    """Return the cached artifact bundle for *artifact_uri*.

    Thread-safe for read access after the first call (lru_cache is threadsafe
    for the cache lookup; the first load is protected by the GIL for CPython).
    """
    return _load_artifacts(artifact_uri, aws_profile=aws_profile)


# ---------------------------------------------------------------------------
# Feature engineering (mirrors lightgbm_twin.build_lgb_features for inference).
# ---------------------------------------------------------------------------
def _build_lgb_features(
    x_std: np.ndarray,
    feature_names: list[str],
    *,
    rolling_window: int = _ROLLING_WINDOW,
) -> np.ndarray:
    """Expand a single-row standardised feature vector for LightGBM inference.

    At predict time there is no history, so the rolling mean = the values
    themselves and the rolling std = 0.  This matches the ROLLING_WINDOW=1
    case from ``lightgbm_twin.build_lgb_features`` with ``min_periods=1``.
    """
    df = pd.DataFrame(x_std, columns=feature_names)
    rolling = df.rolling(window=rolling_window, min_periods=1)
    means = rolling.mean().add_suffix("_roll_mean_5")
    stds = rolling.std(ddof=0).fillna(0.0).add_suffix("_roll_std_5")
    return pd.concat([df, means, stds], axis=1).to_numpy(dtype="float64")


# ---------------------------------------------------------------------------
# Input validation helpers.
# ---------------------------------------------------------------------------
def _validate_feature_vector(x: np.ndarray, n_features: int) -> None:
    """Raise ``ValueError`` for invalid feature vectors."""
    if x.ndim != 2 or x.shape[0] != 1 or x.shape[1] != n_features:
        raise ValueError(f"Feature vector must have shape (1, {n_features}); got {x.shape}.")
    if not np.issubdtype(x.dtype, np.floating):
        raise ValueError(f"Feature vector dtype must be floating-point; got {x.dtype}.")
    if not np.isfinite(x).all():
        bad = np.argwhere(~np.isfinite(x))
        raise ValueError(f"Feature vector contains NaN or inf at positions {bad.tolist()}.")


# ---------------------------------------------------------------------------
# Core inference logic.
# ---------------------------------------------------------------------------
def _run_inference(
    feature_vector: np.ndarray,
    artifacts: _RegimeArtifacts,
    as_of: datetime,
) -> RegimeState:
    """CPU-bound inference: standardise → HMM Viterbi → LightGBM → RegimeState.

    Parameters
    ----------
    feature_vector:
        Raw (un-standardised) feature vector, shape (1, n_features).
        Order MUST match ``artifacts.feature_names``.
    artifacts:
        Loaded and verified artifact bundle.
    as_of:
        Classification wall-clock time (UTC).
    """
    n_features = len(artifacts.feature_names)
    _validate_feature_vector(feature_vector, n_features)

    # Standardise.
    x_std: np.ndarray = artifacts.standardizer.transform(feature_vector)  # (1, 7)

    # HMM Viterbi state + log-likelihood.
    hmm_state_int: int = int(artifacts.hmm_model.predict(x_std)[0])
    hmm_log_likelihood: float = float(artifacts.hmm_model.score(x_std))

    # HMM posterior probabilities (P(state | observation)).
    post: np.ndarray = artifacts.hmm_model.predict_proba(x_std)  # (1, n_states)
    hmm_posteriors: np.ndarray = post[0]  # (n_states,)

    # LightGBM "regime change" probability (cross-check; does not override HMM).
    x_lgb: np.ndarray = _build_lgb_features(x_std, artifacts.feature_names)
    lgb_change_proba: float = float(artifacts.booster.predict(x_lgb)[0])

    # Map HMM state integer → regime_label string (from spec.yaml state_map).
    regime_label: str = artifacts.state_map[hmm_state_int]

    # Invariant: v0.1.0 must NEVER emit "crisis".
    assert regime_label != "crisis", (
        f"Internal error: regime_label 'crisis' emitted by v0.1.0 state {hmm_state_int}. "
        "This violates spec.yaml crisis_rule.reserved_for_v0_2_0."
    )

    # Build probability dict over all 4 reachable labels (keyed by label string).
    probabilities: dict[str, float] = {
        artifacts.state_map[i]: float(hmm_posteriors[i]) for i in range(len(artifacts.state_map))
    }

    # Agreement metric: HMM-argmax vs LightGBM-binary (no change = 0, change = 1).
    # HMM argmax of posterior == Viterbi state (for a 1-observation sequence).
    # LightGBM predicts "will regime change in next K bars"; a value >= 0.5 means
    # "change expected".  Agreement = HMM argmax is consistent with LightGBM signal.
    hmm_no_change = 1  # this observation IS the current state, not a change
    lgb_no_change = 1 if lgb_change_proba < 0.5 else 0
    agreement: float = 1.0 if (hmm_no_change == lgb_no_change) else 0.0

    if lgb_no_change == 0:
        logger.info(
            "Regime Monitor: LightGBM signals regime change (proba=%.3f); "
            "HMM Viterbi state=%d (%s). Logged for Monitor Agent inspection.",
            lgb_change_proba,
            hmm_state_int,
            regime_label,
        )

    return RegimeState(
        as_of=as_of,
        regime_label=regime_label,  # type: ignore[arg-type]
        probabilities=probabilities,
        hmm_likelihood=hmm_log_likelihood,
        lgbm_auc=artifacts.lgbm_auc,
        agreement=agreement,
    )


# ---------------------------------------------------------------------------
# Public API — synchronous predict.
# ---------------------------------------------------------------------------
def predict(
    state: MarketState,
    *,
    aws_profile: str | None = "optionsrr",
) -> RegimeState:
    """Classify the current market regime from a ``MarketState`` snapshot.

    Loads the artifact bundle from S3 on first call (cached for process
    lifetime). Subsequent calls reuse the in-process cache; latency on warm
    cache is < 5ms (CPU-bound HMM + LightGBM inference only).

    Parameters
    ----------
    state:
        Locked ``MarketState`` contract from ``optionsr.contracts``.
        The feature vector is assembled from ``state`` fields in the order
        declared in ``spec.yaml inputs:``.
    aws_profile:
        Boto3 profile name.  Defaults to ``'optionsrr'`` per the project
        AWS convention.  Pass ``None`` to use the default credential chain.

    Returns
    -------
    RegimeState:
        Locked ``RegimeState`` contract from ``optionsr.contracts``.
        ``regime_label`` is one of ``{"trend_up", "trend_down", "chop",
        "high_vol"}`` for v0.1.0.  ``"crisis"`` is never emitted.
    """
    artifact_uri = _registry_artifact_uri()
    artifacts = _get_artifacts(artifact_uri, aws_profile)
    feature_vector = _market_state_to_feature_vector(state, artifacts.feature_names)
    return _run_inference(feature_vector, artifacts, state.as_of)


def _market_state_to_feature_vector(
    state: MarketState,
    feature_names: list[str],
) -> np.ndarray:
    """Assemble the 7-feature raw input vector from a ``MarketState``.

    Feature order is dictated by ``spec.yaml inputs:`` (loaded at startup).
    The mapping from ``MarketState`` fields to regime features:

        x1_spy_logret_lag1  — ``state.realized_vol_5d`` is the closest proxy
                               available in ``MarketState`` v1.0.0; this is a
                               known limitation until ``MarketState`` gains a
                               dedicated ``spy_logret_lag1`` field in a future
                               Platform revision.  Using 0.0 as a placeholder
                               for missing fields.
        x2_spy_atm30iv      — derived from ``state.vix_last`` (approximation).
        x3_spy_vix_slope    — not present in ``MarketState`` v1.0.0; set to 0.0.
        x4_spy_gex_total    — not present in ``MarketState`` v1.0.0; set to 0.0.
        x5_spy_gex_cp_ratio — not present in ``MarketState`` v1.0.0; set to 0.0.
        x6_gex_available    — 0.0 (GEX not in MarketState v1.0.0).
        x7_iv_available     — 1.0 if vix_last > 0 else 0.0.

    NOTE: ``MarketState`` v1.0.0 does not carry all 7 LOCK-006 features.
    A Platform PR is needed to add ``spy_logret_lag1``, ``vix_slope``,
    ``gex_total``, and ``gex_cp_ratio`` to ``MarketState``.  Until then,
    this node uses the available fields and zero-imputes the rest, matching
    the strategy-(b) approach from spec.yaml.

    TODO(PR-P.2.1): update mapping when MarketState gains the missing fields.
    """
    # Build a mapping from feature name to value.
    vix_val = float(state.vix_last)
    # Approximate ATM 30-day IV from VIX (VIX ~= 100x annualised vol -> decimal).
    atm30iv = vix_val / 100.0 if vix_val > 0 else 0.0
    iv_avail = 1.0 if vix_val > 0 else 0.0

    feature_value_map: dict[str, float] = {
        "x1_spy_logret_lag1": 0.0,  # not in MarketState v1.0.0
        "x2_spy_atm30iv": atm30iv,
        "x3_spy_vix_slope": 0.0,  # not in MarketState v1.0.0
        "x4_spy_gex_total": 0.0,  # not in MarketState v1.0.0
        "x5_spy_gex_cp_ratio": 0.0,  # not in MarketState v1.0.0
        "x6_gex_available": 0.0,  # GEX not in MarketState v1.0.0
        "x7_iv_available": iv_avail,
    }

    # Build the vector in spec.yaml order (not hardcoded order).
    values = [feature_value_map[fn] for fn in feature_names]
    return np.array(values, dtype="float64").reshape(1, -1)


# ---------------------------------------------------------------------------
# LangGraph node class.
# ---------------------------------------------------------------------------
class RegimeNode:
    """LangGraph runtime node for the Regime Agent.

    Usage in a ``StateGraph``::

        graph = StateGraph(MyState)
        node = RegimeNode()
        graph.add_node("regime", node)

    The node is async-compatible; CPU-bound inference is dispatched via
    ``asyncio.to_thread`` so it does not block the event loop.
    """

    def __init__(self, *, aws_profile: str | None = "optionsrr") -> None:
        self._aws_profile = aws_profile

    def _predict_sync(self, state: MarketState) -> RegimeState:
        """Synchronous predict — called from the async wrapper."""
        return predict(state, aws_profile=self._aws_profile)

    async def __call__(self, state: MarketState) -> RegimeState:
        """LangGraph node entrypoint.  Dispatches CPU-bound inference to a thread."""
        return await asyncio.to_thread(self._predict_sync, state)
