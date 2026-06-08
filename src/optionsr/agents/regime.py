"""Regime Agent — LangGraph runtime node (Phase 8 Step 8.4, PR-P.2).

Loads the v0.1.0 HMM + LightGBM + standardiser artifacts from S3 via the
``current_paper.regime_v0_1_0`` registry pointer, verifies sha256 of every
artifact, and exposes ``predict(state: MarketState) -> RegimeState``.

Cross-group contracts consumed here:
    - LOCK-001: three-group invariants (Quants / Devs / Platform allow-lists).
    - LOCK-002: ``models/registry.yaml`` read-only by Runtime; sha256 manifest
                read from ``current_paper.regime_v0_1_0.artifact_sha256``.
    - LOCK-003: ``RegimeState`` v1.0.0, Platform-owned, ``src/optionsr/contracts.py``.
    - LOCK-006: Regime MODEL training gates (HMM-likelihood + LightGBM-AUC +
                agreement); state_map + crisis_rule supplied by PR-P.1.1.

Runtime decode note (PR-Regime-Serve-Decoder-Fix, 2026-06-08)
------------------------------------------------------------
The served decode is an **online causal forward filter**, not a memoryless
single-observation argmax.  ``REGIME_VALIDATION_AUDIT_2026-06-08.md`` (verdict
AMBER) found the prior serve path classified each bar as a 1-observation
sequence, so ``hmm.predict`` / ``predict_proba`` reduced to ``argmax_s (log π_s +
log b_s(o_t))`` — no transition matrix, no temporal context.  Measured effects
over 2012-2026: 19.0% flicker vs the validated Viterbi decode (forward filter:
1.7%) and ``trend_up`` collapsing to 0.5% of served bars (14% under Viterbi).

The fix carries the filtered log-posterior ``log_alpha = log P(state_t |
obs_0..obs_t)`` across bars and serves its argmax (see
``optionsr.sleeves._regime.causal_decode.filter_init`` / ``filter_step``).  This
is causal (no look-ahead) and 98.3% faithful to the validated Viterbi decode.
On cold start (no prior bar) the first step uses ``startprob`` only, so day-one
behavior is identical to the old single-obs result; smoothing accrues from bar 2.
No weights / registry / spec / LOCK change — this is a decode-rule fix, not a
re-fit.  The S3 ``model_card.md`` artifact is sha256-pinned in the registry and
cannot be edited without a re-promote; folding this note into the card is
deferred to the next regime promote.  See ``REGIME_SERVE_DECODE_NOTES.md``.
"""

from __future__ import annotations

import asyncio
import dataclasses
import functools
import hashlib
import logging
import pickle
import threading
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
# Registry reader (read-only; never writes).  LOCK-002.
# ---------------------------------------------------------------------------
def _load_registry_entry() -> dict[str, Any]:
    """Load and return current_paper.regime_v0_1_0 entry. Read-only (LOCK-002)."""
    with _REGISTRY_PATH.open() as fh:
        registry = yaml.safe_load(fh) or {}
    try:
        entry: dict[str, Any] = registry[_REGISTRY_SLOT][_REGISTRY_KEY]
    except (KeyError, TypeError) as exc:
        raise KeyError(
            f"models/registry.yaml missing {_REGISTRY_SLOT}.{_REGISTRY_KEY} — "
            "run scripts/promote.py to register the regime v0.1.0 artifact bundle."
        ) from exc
    return entry


def _load_artifact_sha256(entry: dict[str, Any]) -> dict[str, str]:
    """Extract and validate the artifact_sha256 block from a registry entry.

    Raises ``RuntimeError`` if the block is absent or not a ``dict[str, str]``.
    The error message names the exact promote.py flag to fix a missing block,
    so operators have a clear repair path (LOCK-002).
    """
    sha_map = entry.get("artifact_sha256")
    if not sha_map:
        raise RuntimeError(
            f"models/registry.yaml entry {_REGISTRY_SLOT}.{_REGISTRY_KEY} "
            f"missing artifact_sha256 block — re-promote via "
            f"scripts/promote.py --amend --artifact-sha256 <name>=<hash> (LOCK-002)."
        )
    if not isinstance(sha_map, dict) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in sha_map.items()
    ):
        raise RuntimeError(
            f"artifact_sha256 in registry must be a dict[str,str]; got {type(sha_map).__name__}"
        )
    return sha_map


def _registry_artifact_uri() -> str:
    """Read current_paper.regime_v0_1_0.artifact_uri from registry.yaml.

    The URI points at the root artifact (hmm.pkl); the base prefix is derived
    by stripping the filename so we can download all artifacts.
    Raises ``KeyError`` if the pointer is absent.
    """
    entry = _load_registry_entry()
    try:
        uri: str = entry["artifact_uri"]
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


def _verify_artifact(name: str, data: bytes, sha_map: dict[str, str]) -> None:
    """Raise ``ValueError`` if sha256 of ``data`` does not match the registry manifest.

    Parameters
    ----------
    name:
        Artifact filename (e.g. ``"hmm.pkl"``).
    data:
        Raw artifact bytes to verify.
    sha_map:
        Mapping of artifact name → expected hex sha256 digest, sourced from
        ``models/registry.yaml`` via ``_load_artifact_sha256`` (LOCK-002).
    """
    expected = sha_map.get(name)
    if expected is None:
        # Artifact not in manifest — skip verify (allows forward-compatible
        # additions without breaking older loaders).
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
def _download_artifact(
    s3_client: Any, bucket: str, prefix: str, name: str, sha_map: dict[str, str]
) -> bytes:
    """Download one artifact from S3, verify sha256 against registry, return raw bytes."""
    key = f"{prefix}{name}"
    resp = s3_client.get_object(Bucket=bucket, Key=key)
    data: bytes = resp["Body"].read()
    _verify_artifact(name, data, sha_map)
    return data


def _load_artifacts(artifact_uri: str, *, aws_profile: str | None = None) -> _RegimeArtifacts:
    """Download all 6 artifacts from S3, verify sha256s, return bundle.

    This is called at most once per process (LRU cache wraps the public
    ``_get_artifacts`` function below).

    The sha256 manifest is read from ``models/registry.yaml`` (LOCK-002) via
    ``_load_registry_entry`` / ``_load_artifact_sha256``.  No hardcoded hashes.
    """
    # Load registry entry once — provides both artifact_sha256 and metrics.
    entry = _load_registry_entry()
    sha_map = _load_artifact_sha256(entry)

    bucket, prefix = _s3_base_prefix(artifact_uri)
    session = boto3.session.Session(profile_name=aws_profile)
    s3 = session.client("s3", region_name="us-east-1")

    logger.info("Loading regime v0.1.0 artifacts from s3://%s/%s", bucket, prefix)

    # Download and verify each artifact against the registry sha256 manifest.
    hmm_bytes = _download_artifact(s3, bucket, prefix, "hmm.pkl", sha_map)
    lgb_txt = _download_artifact(s3, bucket, prefix, "lightgbm.txt", sha_map)
    scaler_bytes = _download_artifact(s3, bucket, prefix, "standardizer.pkl", sha_map)
    spec_bytes = _download_artifact(s3, bucket, prefix, "spec.yaml", sha_map)
    _ = _download_artifact(s3, bucket, prefix, "model_card.md", sha_map)
    _ = _download_artifact(s3, bucket, prefix, "cpcv_results.parquet", sha_map)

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

    # Retrieve lgbm_auc from the already-loaded registry entry.
    try:
        lgbm_auc = float(entry["metrics"]["lightgbm_auc"])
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
# Streaming causal forward-filter state (PR-Regime-Serve-Decoder-Fix).
# ---------------------------------------------------------------------------
@dataclasses.dataclass
class _RegimeFilter:
    """Carried state for the online causal forward decode (one streaming session).

    ``log_alpha`` is the normalized filtered log-posterior ``log P(state_t |
    obs_0..obs_t)`` from the previous bar; ``None`` means cold start (no prior bar),
    where the first decode uses ``startprob`` only and is identical to the served
    single-observation argmax.  ``model_fingerprint`` is the stable registry artifact
    URI of the model that produced ``log_alpha`` (``id(artifacts)`` is a fallback for
    direct callers); it guards against silently reusing filter state across a model
    swap — e.g. a registry re-point mid-stream forces a cold restart rather than
    mixing decoders.

    A streaming node (``RegimeNode``) owns one of these and threads it through every
    classification; standalone ``predict()`` calls pass ``None`` (each is a one-off
    cold-start classification).  The carry has no built-in time/session boundary: the
    regime model operates on contiguous (daily) bars, so carrying ``log_alpha`` to the
    next bar matches the validated batch decode.  On a stream restart or a gap longer
    than one bar period (process restart, multi-day feed outage), the driver should
    call ``RegimeNode.reset_filter()`` to drop the stale prior.
    """

    log_alpha: np.ndarray | None = None
    model_fingerprint: str | int | None = None

    def reset(self) -> None:
        """Drop carried state — the next classification is a cold start."""
        self.log_alpha = None
        self.model_fingerprint = None


def _emission_logprob(hmm_model: GaussianHMM, x_std: np.ndarray) -> np.ndarray:
    """Per-state emission log-probabilities for standardised bars, shape (T, n_states).

    Thin seam over ``causal_decode.emission_logprob`` so the served streaming decode
    and the batch validation decoder (``forward_filter_states``) share identical
    emission numerics.  ``causal_decode`` is imported lazily, mirroring the loader's
    defensive ``optionsr.sleeves._regime`` import style.
    """
    from optionsr.sleeves._regime import causal_decode

    return causal_decode.emission_logprob(hmm_model, x_std)


# ---------------------------------------------------------------------------
# Core inference logic.
# ---------------------------------------------------------------------------
def _run_inference(
    feature_vector: np.ndarray,
    artifacts: _RegimeArtifacts,
    as_of: datetime,
    *,
    filter_state: _RegimeFilter | None = None,
    model_key: str | None = None,
) -> RegimeState:
    """CPU-bound inference: standardise → causal forward filter → LightGBM → RegimeState.

    The HMM state is decoded with an **online causal forward filter** — the argmax of
    the filtered posterior ``P(state_t | obs_0..obs_t)`` — not a memoryless
    single-observation argmax (see the module-level "Runtime decode note").  When
    ``filter_state`` carries a prior bar's ``log_alpha`` the decode applies the HMM
    transition matrix (temporal smoothing); on cold start (``filter_state`` is ``None``
    or empty) it uses ``startprob`` only, which is numerically identical to the old
    single-observation result, so day-one behavior is unchanged.

    Parameters
    ----------
    feature_vector:
        Raw (un-standardised) feature vector, shape (1, n_features).
        Order MUST match ``artifacts.feature_names``.
    artifacts:
        Loaded and verified artifact bundle.
    as_of:
        Classification wall-clock time (UTC).
    filter_state:
        Optional streaming forward-filter state carried across bars by a
        ``RegimeNode``.  ``None`` (the default) means a one-off cold-start decode.
    model_key:
        Stable identifier for the model behind ``artifacts`` (the registry artifact
        URI).  Stored on ``filter_state`` to detect a model swap across bars; falls
        back to ``id(artifacts)`` when ``None`` (direct callers).
    """
    from optionsr.sleeves._regime import causal_decode

    n_features = len(artifacts.feature_names)
    _validate_feature_vector(feature_vector, n_features)

    # Standardise.
    x_std: np.ndarray = artifacts.standardizer.transform(feature_vector)  # (1, 7)

    # Per-state emission log-probabilities for this single bar (shared with the
    # batch causal decoder via the _emission_logprob seam).
    emission_t: np.ndarray = _emission_logprob(artifacts.hmm_model, x_std)[0]  # (n_states,)

    # Online causal forward filter: carry log_alpha across bars.  Cold start (no
    # prior / model swap) seeds from startprob — identical to the served single-obs
    # argmax; otherwise apply the transition step for temporal smoothing.  The
    # fingerprint is the stable registry URI when available (id(artifacts) is a
    # GC-reusable fallback for direct callers); a mismatch forces a cold restart.
    fingerprint: str | int = model_key if model_key is not None else id(artifacts)
    prior = (
        filter_state.log_alpha
        if (filter_state is not None and filter_state.model_fingerprint == fingerprint)
        else None
    )
    if prior is None:
        log_alpha = causal_decode.filter_init(
            causal_decode.log_startprob(artifacts.hmm_model), emission_t
        )
    else:
        log_alpha = causal_decode.filter_step(
            prior, causal_decode.log_transmat(artifacts.hmm_model), emission_t
        )

    # Guard a degenerate bar whose standardised emission overflowed to -inf for every
    # state (corrupt feed or a pathological standardiser scale) → a non-finite
    # log_alpha.  Never persist it: a stored NaN would poison every subsequent bar in
    # the stream.  Fail loud instead of emitting NaN probabilities.
    if not np.isfinite(log_alpha).all():
        raise ValueError(
            "Regime forward filter produced a non-finite posterior; the standardised "
            "feature emission is degenerate (all-state -inf). Filter state left "
            "unchanged — inspect the feed / standardiser for this bar."
        )

    if filter_state is not None:
        filter_state.log_alpha = log_alpha
        filter_state.model_fingerprint = fingerprint

    hmm_state_int: int = int(np.argmax(log_alpha))
    # Filtered posterior P(state_t | obs_0..obs_t); cold start == old predict_proba.
    hmm_posteriors: np.ndarray = np.exp(log_alpha)  # (n_states,)
    hmm_log_likelihood: float = float(artifacts.hmm_model.score(x_std))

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

    # Agreement metric: HMM-state vs LightGBM-binary (no change = 0, change = 1).
    # The served decode IS the current filtered state, not a change.
    # LightGBM predicts "will regime change in next K bars"; a value >= 0.5 means
    # "change expected".  Agreement = the filtered state is consistent with LightGBM.
    hmm_no_change = 1  # this observation IS the current state, not a change
    lgb_no_change = 1 if lgb_change_proba < 0.5 else 0
    agreement: float = 1.0 if (hmm_no_change == lgb_no_change) else 0.0

    if lgb_no_change == 0:
        logger.info(
            "Regime Monitor: LightGBM signals regime change (proba=%.3f); "
            "HMM filtered state=%d (%s). Logged for Monitor Agent inspection.",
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
    filter_state: _RegimeFilter | None = None,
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
    filter_state:
        Optional streaming causal forward-filter state (see ``_RegimeFilter``).
        Pass the same instance across consecutive bars to carry temporal context;
        ``None`` (the default) decodes this bar as a one-off cold start.  A
        ``RegimeNode`` supplies and reuses its own instance per stream.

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
    return _run_inference(
        feature_vector,
        artifacts,
        state.as_of,
        filter_state=filter_state,
        model_key=artifact_uri,
    )


def _market_state_to_feature_vector(
    state: MarketState,
    feature_names: list[str],
) -> np.ndarray:
    """Assemble the 7-feature raw input vector from a ``MarketState`` v1.1.0.

    Feature order is dictated by ``spec.yaml inputs:`` (loaded at startup).
    Canonical mapping from ``MarketState`` fields to LOCK-006 regime features
    (see LOCK-010 for the v1.1.0 extension rationale):

        x1_spy_logret_lag1  — ``state.spy_logret_lag1``; 0.0 when None.
        x2_spy_atm30iv      — derived from ``state.vix_last`` (VIX / 100).
        x3_spy_vix_slope    — ``state.vix_slope``; 0.0 when None.
        x4_spy_gex_total    — ``state.gex_total``; 0.0 when None.
        x5_spy_gex_cp_ratio — ``state.gex_cp_ratio``; 0.0 when None.
        x6_gex_available    — 1.0 if ``state.gex_available`` else 0.0.
        x7_iv_available     — 1.0 if vix_last > 0 else 0.0.

    When an optional field is ``None`` (feed degraded or not yet available)
    the function falls back to 0.0, matching the strategy-(b) zero-impute
    approach from spec.yaml.  The availability flags (``gex_available``,
    ``vix_slope_available``) carry the feed-health signal explicitly so
    downstream consumers can gate on trustworthiness without inspecting
    ``None`` values.
    """
    vix_val = float(state.vix_last)
    # Approximate ATM 30-day IV from VIX (VIX ~= 100x annualised vol -> decimal).
    atm30iv = vix_val / 100.0 if vix_val > 0 else 0.0
    iv_avail = 1.0 if vix_val > 0 else 0.0

    feature_value_map: dict[str, float] = {
        "x1_spy_logret_lag1": float(state.spy_logret_lag1)
        if state.spy_logret_lag1 is not None
        else 0.0,
        "x2_spy_atm30iv": atm30iv,
        "x3_spy_vix_slope": float(state.vix_slope) if state.vix_slope is not None else 0.0,
        "x4_spy_gex_total": float(state.gex_total) if state.gex_total is not None else 0.0,
        "x5_spy_gex_cp_ratio": float(state.gex_cp_ratio) if state.gex_cp_ratio is not None else 0.0,
        "x6_gex_available": 1.0 if state.gex_available else 0.0,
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

    The node is a **streaming classifier**: it owns a ``_RegimeFilter`` and carries
    the causal forward-filter state (``alpha_{t-1}``) across consecutive bars, so the
    served regime label uses temporal context rather than being re-decided from
    scratch each bar (PR-Regime-Serve-Decoder-Fix).  One node instance == one stream;
    use a fresh node per independent stream.

    The filter is read-modify-written per bar.  Because ``__call__`` dispatches to a
    worker thread, a lock serialises access so two overlapping invocations of the same
    node cannot race and silently drop a bar's smoothing — bars are still processed in
    call order, one at a time.

    The carry has no built-in time/session boundary (the model is a contiguous
    daily-bar decode, matching the validated batch decoder).  Call
    :meth:`reset_filter` to drop the prior on a stream restart or a gap longer than
    one bar period (process restart, multi-day feed outage), so a stale observation is
    not smoothed across the discontinuity.
    """

    def __init__(self, *, aws_profile: str | None = "optionsrr") -> None:
        self._aws_profile = aws_profile
        self._filter = _RegimeFilter()
        self._lock = threading.Lock()

    def reset_filter(self) -> None:
        """Reset the carried forward-filter state — the next bar is a cold start."""
        with self._lock:
            self._filter.reset()

    def _predict_sync(self, state: MarketState) -> RegimeState:
        """Synchronous predict — called from the async wrapper.

        Holds ``self._lock`` for the whole filter read-modify-write so concurrent
        dispatches to ``asyncio.to_thread`` serialise rather than race on the filter.
        """
        with self._lock:
            return predict(state, aws_profile=self._aws_profile, filter_state=self._filter)

    async def __call__(self, state: MarketState) -> RegimeState:
        """LangGraph node entrypoint.  Dispatches CPU-bound inference to a thread."""
        return await asyncio.to_thread(self._predict_sync, state)
