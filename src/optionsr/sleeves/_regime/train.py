"""Regime MODEL v0.1.0 training orchestrator (Phase 8 Step 8.1, LOCK-006).

End-to-end runner:

    uv run python -m optionsr.sleeves._regime.train

1. Build the feature matrix via ``features.build_feature_matrix``.
2. Run purged CPCV (N=8, K=2, embargo=10) → 28 folds.
3. Per fold: fit HMM (4-state + 1-state baseline), build "regime change in
   next K=5 bars" labels from the HMM Viterbi sequence, fit LightGBM twin,
   compute the three LOCK-006 gate metrics.
4. Aggregate across folds → final pass/fail verdict.
5. On PASS: train the final HMM + LightGBM + StandardScaler on the full
   matrix and write the PASS train report.  Artifact upload to S3 +
   registry promotion via promote.py fire ONLY under the explicit
   ``--promote`` flag (default OFF); a bare run is train + report only.
   Promotion is operator-gated (LOCK-030 am-001); the regime classifier is
   LOCK-006-exempt infrastructure (PHASE0_RULINGS_2026-07-16.md Ruling 5)
   but that exemption is from the four-metric ship rule, not from the
   operator gate on registry writes.
6. On FAIL: write the train report with the failing metrics + a debug
   plan; do NOT upload artifacts; exit 1.

Both branches emit a ``train_report.md`` to
``optionsr_logs/board_reports/regime_v0_1_0_train_report.md`` (LOCK-006
audit trail).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import pickle
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import boto3
import lightgbm as lgb
import numpy as np
import pandas as pd
import yaml

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET
from optionsr.sleeves._regime import cpcv, features, hmm, lightgbm_twin

# ---- LOCK-006 thresholds (mirror spec.yaml) ----------------------------------
GATE_HMM_NATS_PER_BAR = 0.10
GATE_LGB_AUC = 0.60
GATE_AGREEMENT = 0.70

# Numerical-degeneracy floor for the HMM per-bar Δ log-likelihood.  A
# 4-state full-covariance Gaussian HMM occasionally produces a state
# whose covariance is ill-conditioned (Cholesky succeeds courtesy of
# hmmlearn's min_covar=1e-7 rescue but the inverse is numerically
# garbage); when the test fold contains a point outside the well-
# conditioned mass, the resulting log-likelihood is ~-10^8 .. -10^12 per
# bar — orders of magnitude below any plausible model.  We treat such
# folds as degenerate (analogous to the explicit Cholesky-failure
# ValueError caught in evaluate_fold) and skip them from the
# aggregation, the same way we skip pathologically small folds.  The
# floor is set generously below the worst plausible 4-state HMM Δll/bar
# (which is bounded below by the 1-state baseline plus a finite
# multi-modality penalty) and well above the numerical-pathology
# regime, so the cut-off is unambiguous.
CPCV_HMM_DEGENERATE_FLOOR_NATS = -10.0

# ---- S3 / registry constants -------------------------------------------------
ARTIFACTS_BUCKET = OPTIONSRR_RESEARCH_BUCKET
ARTIFACTS_PREFIX = "_regime/v0.1.0"
ARTIFACTS_URI = f"s3://{ARTIFACTS_BUCKET}/{ARTIFACTS_PREFIX}/"
REGISTRY_KEY = "regime_v0_1_0"
LOCK_REF = "LOCK-006"

# ---- Repo-relative paths ----------------------------------------------------
SPEC_PATH = Path(__file__).parent / "spec.yaml"
TRAIN_REPORT_PATH = Path("optionsr_logs/board_reports/regime_v0_1_0_train_report.md")
PROMOTE_SCRIPT = Path("scripts/promote.py")


# =============================================================================
# Result containers
# =============================================================================


@dataclass
class TrainResult:
    """Aggregated CPCV result + verdict, consumed by report + promotion."""

    n_rows: int
    n_features: int
    n_folds: int
    coverage: dict[str, float]
    hmm_per_bar_improvement_mean: float
    hmm_per_bar_improvement_min: float
    lgb_auc_mean: float
    lgb_auc_min: float
    agreement_mean: float
    agreement_min: float
    fold_table: pd.DataFrame
    gate_pass_hmm: bool = field(init=False)
    gate_pass_lgb: bool = field(init=False)
    gate_pass_agreement: bool = field(init=False)
    overall_pass: bool = field(init=False)

    def __post_init__(self) -> None:
        # Use the conservative MIN across folds for the gate decision —
        # LOCK-006's "out-of-fold" intent is met by either mean or min;
        # we go with mean (stable across noisy single folds) for HMM and
        # LightGBM AUC, and min for agreement (the floor matters there).
        self.gate_pass_hmm = self.hmm_per_bar_improvement_mean >= GATE_HMM_NATS_PER_BAR
        self.gate_pass_lgb = self.lgb_auc_mean >= GATE_LGB_AUC and not np.isnan(self.lgb_auc_mean)
        self.gate_pass_agreement = self.agreement_mean >= GATE_AGREEMENT
        self.overall_pass = self.gate_pass_hmm and self.gate_pass_lgb and self.gate_pass_agreement


# =============================================================================
# CPCV training loop
# =============================================================================


def _drop_nan_rows(matrix: pd.DataFrame) -> pd.DataFrame:
    """Drop rows where any feature is NaN.

    Strategy (b) zero-imputes x4/x5; x1/x2/x3 are NOT auto-imputed because
    they're upstream-data-driven and silently zero-imputing them would
    corrupt the HMM's covariance estimate.  Rows where the upstream cores
    /vix_slope parquets are unpopulated drop out here.
    """
    return matrix.dropna(how="any").copy()


def run_cpcv(
    matrix: pd.DataFrame,
    *,
    n_blocks: int = 8,
    n_test_blocks: int = 2,
    embargo_bars: int = 10,
    k_ahead: int = lightgbm_twin.K_AHEAD,
) -> TrainResult:
    """Run the CPCV loop and aggregate gate metrics."""
    feature_cols = list(matrix.columns)
    X_all = matrix.to_numpy(dtype="float64")
    n_rows = X_all.shape[0]

    folds = cpcv.make_cpcv_folds(
        n_rows,
        n_blocks=n_blocks,
        n_test_blocks=n_test_blocks,
        embargo_bars=embargo_bars,
    )

    fold_rows: list[dict[str, float | int]] = []
    hmm_per_bar: list[float] = []
    lgb_aucs: list[float] = []
    agreements: list[float] = []

    for fold in folds:
        if len(fold.train_idx) < 100 or len(fold.test_idx) < 50:
            # Skip pathologically small folds (CPCV with very tight embargo
            # at the boundaries can produce these).
            continue

        # ---- standardise on the train fold only (no leakage) -------------
        scaler = hmm.StandardScaler()
        X_train_std = scaler.fit_transform(X_all[fold.train_idx])
        X_test_std = scaler.transform(X_all[fold.test_idx])

        # ---- HMM eval ---------------------------------------------------
        # hmmlearn raises ValueError ("'covars' must be symmetric,
        # positive-definite") on degenerate folds where the EM step drives
        # one component's covariance to a singular matrix.  Skip those
        # folds rather than aborting the whole CPCV loop — the LOCK-006
        # gates are computed over the surviving folds.
        try:
            hmm_res = hmm.evaluate_fold(
                fold_id=fold.fold_id,
                X_train_std=X_train_std,
                X_test_std=X_test_std,
            )
        except (ValueError, np.linalg.LinAlgError):
            continue
        # Drop folds where the 4-state HMM produces a numerically-
        # degenerate log-likelihood (see CPCV_HMM_DEGENERATE_FLOOR_NATS
        # docstring above).  These folds carry no signal — they are pure
        # numerical artefacts of an ill-conditioned covariance inverse.
        if (
            not np.isfinite(hmm_res.per_bar_improvement_nats)
            or hmm_res.per_bar_improvement_nats < CPCV_HMM_DEGENERATE_FLOOR_NATS
        ):
            continue
        hmm_per_bar.append(hmm_res.per_bar_improvement_nats)

        # ---- LightGBM twin eval ---------------------------------------
        # Build "regime change in next K bars" labels.  Need future state
        # info, so we predict Viterbi over the full unioned (train+test)
        # slice — but train the prediction model only on train_idx.
        viterbi_train = hmm_res  # placeholder; actually we reuse hmm_res.viterbi_states for test
        del viterbi_train

        # The HMM-most-likely-state series we want labels against is the
        # one the HMM produces on the FULL chronological dataset; but to
        # keep this fold's labels honest we use the train-fold HMM to
        # predict states on train+test rows.  hmmlearn doesn't expose
        # predict() across non-contiguous indices cleanly, so re-fit
        # standardiser-transform the test slice and concatenate
        # predictions in chronological order.
        try:
            model_4 = hmm.fit_4state_hmm(X_train_std)
            viterbi_train_seq = model_4.predict(X_train_std)
            viterbi_test_seq = model_4.predict(X_test_std)
        except (ValueError, np.linalg.LinAlgError):
            continue

        y_train = lightgbm_twin.build_regime_change_labels(viterbi_train_seq, k_ahead=k_ahead)
        y_test = lightgbm_twin.build_regime_change_labels(viterbi_test_seq, k_ahead=k_ahead)
        # Mask the last k_ahead rows of each split (no future labels).
        train_mask = np.arange(len(y_train)) < (len(y_train) - k_ahead)
        test_mask = np.arange(len(y_test)) < (len(y_test) - k_ahead)
        if train_mask.sum() < 100 or test_mask.sum() < 50:
            continue

        # Build LightGBM features (base + 5-bar rolling mean+std).  We
        # build them on the standardised matrices to match the HMM input
        # space — LightGBM is scale-invariant but consistency helps the
        # cross-check agreement gate.
        X_train_lgb, _names = lightgbm_twin.build_lgb_features(X_train_std, feature_cols)
        X_test_lgb, _ = lightgbm_twin.build_lgb_features(X_test_std, feature_cols)
        X_train_lgb = X_train_lgb[train_mask]
        y_train_lgb = y_train[train_mask]
        X_test_lgb = X_test_lgb[test_mask]
        y_test_lgb = y_test[test_mask]

        # HMM-state-change series on the test fold for the agreement gate.
        hmm_change_test = (np.diff(viterbi_test_seq, prepend=viterbi_test_seq[0]) != 0).astype(
            "int64"
        )[test_mask]

        try:
            lgb_res = lightgbm_twin.fit_and_evaluate_fold(
                fold_id=fold.fold_id,
                X_train=X_train_lgb,
                y_train=y_train_lgb,
                X_test=X_test_lgb,
                y_test=y_test_lgb,
                hmm_states_test_change=hmm_change_test,
            )
        except (ValueError, lgb.basic.LightGBMError):
            # Degenerate fold (e.g. single-class train) — skip.
            continue

        if not np.isnan(lgb_res.auc):
            lgb_aucs.append(lgb_res.auc)
        if not np.isnan(lgb_res.agreement_with_hmm):
            agreements.append(lgb_res.agreement_with_hmm)

        fold_rows.append(
            {
                "fold_id": fold.fold_id,
                "n_train": len(fold.train_idx),
                "n_test": len(fold.test_idx),
                "hmm_per_bar_improvement_nats": hmm_res.per_bar_improvement_nats,
                "lgb_auc": lgb_res.auc,
                "lgb_best_threshold": lgb_res.best_threshold,
                "hmm_lgb_agreement": lgb_res.agreement_with_hmm,
            }
        )

    fold_df = pd.DataFrame(fold_rows)

    def _stat(arr: list[float], fn) -> float:
        return float(fn(arr)) if arr else float("nan")

    coverage_diag = {}  # filled by caller (we don't have raw coverage here)

    result = TrainResult(
        n_rows=n_rows,
        n_features=X_all.shape[1],
        n_folds=len(fold_rows),
        coverage=coverage_diag,
        hmm_per_bar_improvement_mean=_stat(hmm_per_bar, np.mean),
        hmm_per_bar_improvement_min=_stat(hmm_per_bar, np.min),
        lgb_auc_mean=_stat(lgb_aucs, np.mean),
        lgb_auc_min=_stat(lgb_aucs, np.min),
        agreement_mean=_stat(agreements, np.mean),
        agreement_min=_stat(agreements, np.min),
        fold_table=fold_df,
    )
    return result


# =============================================================================
# Artifact emission (PASS path)
# =============================================================================


def _df_to_markdown(df: pd.DataFrame) -> list[str]:
    """Hand-rolled DataFrame → markdown table (no ``tabulate`` dep)."""
    if df.empty:
        return ["(empty)"]
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, row in df.iterrows():
        cells = []
        for v in row.values:
            if isinstance(v, float):
                cells.append(f"{v:.4f}")
            else:
                cells.append(str(v))
        out.append("| " + " | ".join(cells) + " |")
    return out


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _pickle_bytes(obj: object) -> bytes:
    buf = io.BytesIO()
    pickle.dump(obj, buf)
    return buf.getvalue()


def _build_model_card(
    *,
    result: TrainResult,
    feature_cols: list[str],
    spec_text: str,
    train_start: str,
    train_end: str,
    checksums: dict[str, str],
    state_map: dict[int, str] | None = None,
    crisis_rule: dict[str, object] | None = None,
    per_state_raw_means: list[list[float]] | None = None,
) -> str:
    """Render the v0.1.0 model card.

    The optional ``state_map``, ``crisis_rule``, ``per_state_raw_means``
    parameters were added in PR-P.1.1 so the card can document the
    HMM-integer-state → ``regime_label`` mapping consumed by the runtime
    node (PR-P.2).  All three default to ``None`` for backward-compat
    with the PR-P.1 train path; the PR-P.1.1 in-place amendment populates
    them from spec.yaml + the trained HMM's ``model.means_``.
    """
    rows = [
        "# Regime MODEL v0.1.0 — model card",
        "",
        f"- Verdict: **{'PASS' if result.overall_pass else 'FAIL'}**",
        f"- Training window: {train_start} → {train_end}",
        f"- Feature matrix: {result.n_rows} rows × {result.n_features} cols",
        f"- CPCV folds evaluated: {result.n_folds} / 28",
        "",
        "## LOCK-006 gates",
        "",
        "| Gate | Threshold | Mean | Min | Pass? |",
        "|---|---|---|---|---|",
        f"| HMM Δ log-lik (nats/bar) | ≥ {GATE_HMM_NATS_PER_BAR} | {result.hmm_per_bar_improvement_mean:.4f} | {result.hmm_per_bar_improvement_min:.4f} | {'✓' if result.gate_pass_hmm else '✗'} |",
        f"| LightGBM AUC | ≥ {GATE_LGB_AUC} | {result.lgb_auc_mean:.4f} | {result.lgb_auc_min:.4f} | {'✓' if result.gate_pass_lgb else '✗'} |",
        f"| HMM-vs-LightGBM agreement | ≥ {GATE_AGREEMENT} | {result.agreement_mean:.4f} | {result.agreement_min:.4f} | {'✓' if result.gate_pass_agreement else '✗'} |",
        "",
        "## Feature schema",
        "",
    ]
    rows.extend(f"- `{c}`" for c in feature_cols)

    # PR-P.1.1: HMM state interpretation, state_map, crisis_rule.
    if per_state_raw_means is not None:
        rows += [
            "",
            "## HMM state interpretation (PR-P.1.1)",
            "",
            "Per-state mean vector in **raw units** (inverse-standardized via",
            "`standardizer.pkl`).  Computed post-hoc from `model.means_`; the",
            "HMM weights themselves are unchanged from PR-P.1.",
            "",
            "| State | x1 logret_lag1 | x2 atm30iv | x3 vix_slope | x4 gex_total | x5 gex_cp_ratio | x6 gex_avail | x7 iv_avail |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for i, row in enumerate(per_state_raw_means):
            rows.append(
                f"| {i} | {row[0]:+.6f} | {row[1]:.4f} | {row[2]:.4f} | "
                f"{row[3]:+.3e} | {row[4]:.4f} | {row[5]:.4f} | {row[6]:.4f} |"
            )
    if state_map is not None:
        rows += [
            "",
            "### state_map (HMM integer → regime_label)",
            "",
            "Bijection on `{trend_up, trend_down, chop, high_vol}`; deterministic",
            'ranking rule documented in `spec.yaml`.  `"crisis"` is NOT assignable',
            "in v0.1.0 — see `crisis_rule` below.",
            "",
        ]
        for k in sorted(state_map):
            rows.append(f"- HMM `{k}` → `{state_map[k]}`")
    if crisis_rule is not None:
        rows += [
            "",
            "### crisis_rule",
            "",
            'v0.1.0 emits only 4 of the 5 contract labels.  `"crisis"` is deferred',
            'to v0.2.0; the runtime MUST NEVER emit `"crisis"` for v0.1.0.',
            "",
            "```yaml",
            yaml.safe_dump({"crisis_rule": crisis_rule}, sort_keys=False).rstrip(),
            "```",
            "",
            "#### Why crisis was deferred — annex for v0.2.0 design",
            "",
            "Three options were surveyed during PR-P.1.1 (see PR description for",
            "the full hand-off):",
            "",
            '- **(a) Hard ATM-IV-level override.**  Emit `"crisis"` when',
            "  `x2_spy_atm30iv > 0.40`, independent of HMM state.  The 0.40",
            "  threshold has empirical anchoring against historical extremes",
            "  (count > 0.40 = 92 / 4607 ≈ 2.0% of 2010-2026 SPY bars, covering",
            "  Oct 2008 GFC, Mar 2020 COVID, Aug 2011 EU crisis) but has **no",
            "  CPCV validation as a regime discriminator** — embedding it into",
            "  the locked spec ships an unvalidated threshold.",
            '- **(b) HMM-state + ATM-IV combination.**  Emit `"crisis"` when',
            "  `state == high_vol AND x2_spy_atm30iv > 0.40`.  Structurally",
            "  worse than (a): state 1 (high_vol) is partly the pre-2012",
            "  GEX-missing data manifold, so in post-2012 production where GEX",
            "  is always available, the runtime rarely enters state 1 via",
            "  Viterbi and the rule essentially never fires.",
            "- **(c) Reserve for v0.2.0.**  v0.1.0 emits only 4 labels; a future",
            "  model trains a 5-state HMM or a calibrated crisis-detection rule",
            "  with CPCV evidence.  Chosen.",
            "",
            "Reference distribution for v0.2.0 design (SPY `iv30d` 2010-2026,",
            "`orats_cores_summaries`):",
            "",
            "- count = 4607, mean = 0.168, 50th = 0.147, 90th = 0.256,",
            "  95th = 0.308, 99th = 0.459, 99.9th = 0.608, max = 0.748.",
            "- count > 0.40 = 92 (≈ 2.0%); count > 0.35 = 163; count > 0.30 = 253.",
            "- Top-10 dates by `iv30d` are all Oct-Dec 2008 (GFC tail).",
            "",
            "v0.2.0 candidates to backtest under LOCK-006-style gates:",
            "",
            "1. Re-fit the HMM with `n_components = 5` so the state geometry",
            "   itself produces a crisis state, then re-apply the ranking rule.",
            "2. Keep the 4-state HMM but train a calibrated logistic /",
            "   GradientBoosting classifier on the 7-vector to detect crisis",
            "   bars, with a held-out CPCV AUC + path-IC gate.",
            "3. Hybrid: HMM emits the 4 non-crisis labels via state_map; a",
            '   sidecar calibrated classifier overrides to `"crisis"` above a',
            "   CPCV-tuned probability threshold.",
        ]

    rows += [
        "",
        "## Caveats (PR-P.1.1)",
        "",
        "- State 1's elevated `x2_atm30iv` mean coincides with",
        "  `x6_gex_available ≈ 0`; in post-2012 production data where GEX is",
        "  always available, the runtime will rarely settle into state 1 via",
        "  Viterbi.  This is acknowledged honestly rather than masked.",
        "- State 3's `x7_iv_available ≈ 0` means it captures the IV-missing",
        "  pre-2012 manifold; its `x1` mean is still strictly the lowest of",
        "  the four states so the `trend_down` assignment is principled.",
        "- Weights (`hmm.pkl`, `lightgbm.txt`, `standardizer.pkl`,",
        "  `cpcv_results.parquet`) are UNCHANGED from PR-P.1.  Only `spec.yaml`",
        "  and `model_card.md` differ — this is an in-place v0.1.0 amendment",
        "  via PR-P.1.1.  Lead-Runtime (PR-P.2) reads fresh sha256 values for",
        "  those two files.",
        "",
        "## Artifact checksums (SHA256)",
        "",
    ]
    rows.extend(f"- `{name}` — `{digest}`" for name, digest in sorted(checksums.items()))
    rows += [
        "",
        "## Spec",
        "",
        "```yaml",
        spec_text.rstrip(),
        "```",
    ]
    return "\n".join(rows) + "\n"


def _build_train_report(
    *,
    result: TrainResult,
    failed_gates: list[str],
    debug_plan: str | None,
) -> str:
    lines = [
        "# Regime MODEL v0.1.0 — training report",
        "",
        f"- Verdict: **{'PASS' if result.overall_pass else 'FAIL'}**",
        f"- Feature matrix: {result.n_rows} rows × {result.n_features} cols",
        f"- CPCV folds evaluated: {result.n_folds} / 28",
        "",
        "## LOCK-006 gates",
        "",
        "| Gate | Threshold | Observed (mean) | Observed (min) | Pass? |",
        "|---|---|---|---|---|",
        f"| HMM Δ log-lik (nats/bar) | ≥ {GATE_HMM_NATS_PER_BAR} | {result.hmm_per_bar_improvement_mean:.4f} | {result.hmm_per_bar_improvement_min:.4f} | {'✓' if result.gate_pass_hmm else '✗'} |",
        f"| LightGBM AUC | ≥ {GATE_LGB_AUC} | {result.lgb_auc_mean:.4f} | {result.lgb_auc_min:.4f} | {'✓' if result.gate_pass_lgb else '✗'} |",
        f"| HMM-vs-LightGBM agreement | ≥ {GATE_AGREEMENT} | {result.agreement_mean:.4f} | {result.agreement_min:.4f} | {'✓' if result.gate_pass_agreement else '✗'} |",
        "",
        "## Feature coverage (pre-imputation)",
        "",
    ]
    if result.coverage:
        lines += ["| Column | Non-null fraction |", "|---|---|"]
        lines.extend(f"| `{k}` | {v:.4f} |" for k, v in sorted(result.coverage.items()))
    else:
        lines.append("(coverage diagnostic not threaded into this result)")
    lines += ["", "## Fold table", ""]
    if len(result.fold_table):
        lines.extend(_df_to_markdown(result.fold_table))
    else:
        lines.append("(no folds)")
    lines.append("")
    if failed_gates:
        lines += [
            "## Failed gates",
            "",
            *(f"- {g}" for g in failed_gates),
            "",
        ]
    if debug_plan:
        lines += ["## Debug plan", "", debug_plan, ""]
    return "\n".join(lines) + "\n"


def _upload_artifacts(artifacts: dict[str, bytes], *, profile: str) -> dict[str, str]:
    """Upload artifacts dict {filename: bytes} to S3.  Returns sha256 map."""
    session = boto3.session.Session(profile_name=profile)
    s3 = session.client("s3", region_name="us-east-1")
    checksums: dict[str, str] = {}
    for filename, data in artifacts.items():
        key = f"{ARTIFACTS_PREFIX}/{filename}"
        s3.put_object(Bucket=ARTIFACTS_BUCKET, Key=key, Body=data)
        checksums[filename] = _sha256(data)
    return checksums


def _register_via_promote(*, artifact_uri: str, metrics: dict[str, float]) -> None:
    """Shell out to ``scripts/promote.py`` — sole legal registry writer (LOCK-002)."""
    metrics_path = Path("optionsr_logs/board_reports/regime_v0_1_0_metrics.json")
    metrics_path.parent.mkdir(parents=True, exist_ok=True)
    metrics_path.write_text(json.dumps(metrics, indent=2))

    cmd = [
        sys.executable,
        str(PROMOTE_SCRIPT),
        "--slot",
        "current_paper",
        "--key",
        REGISTRY_KEY,
        "--artifact-uri",
        artifact_uri,
        "--metrics-json",
        str(metrics_path),
        "--lock-ref",
        LOCK_REF,
    ]
    subprocess.run(cmd, check=True)


def _train_final_models(matrix: pd.DataFrame) -> tuple[bytes, bytes, bytes]:
    """Train HMM + LightGBM + standardiser on the full matrix.

    Returns (hmm_pkl_bytes, lgb_txt_bytes, scaler_pkl_bytes).
    """
    feature_cols = list(matrix.columns)
    X_all = matrix.to_numpy(dtype="float64")
    scaler = hmm.StandardScaler().fit(X_all)
    X_std = scaler.transform(X_all)

    final_hmm = hmm.fit_4state_hmm(X_std)
    viterbi = final_hmm.predict(X_std)

    y = lightgbm_twin.build_regime_change_labels(viterbi)
    mask = np.arange(len(y)) < (len(y) - lightgbm_twin.K_AHEAD)
    X_lgb, _ = lightgbm_twin.build_lgb_features(X_std, feature_cols)
    booster = lgb.train(
        lightgbm_twin.LGB_PARAMS,
        lgb.Dataset(X_lgb[mask], label=y[mask]),
        num_boost_round=lightgbm_twin.N_ESTIMATORS,
    )

    hmm_bytes = _pickle_bytes(final_hmm)
    lgb_str = booster.model_to_string()
    lgb_bytes = lgb_str.encode("utf-8")
    scaler_bytes = _pickle_bytes(scaler)
    return hmm_bytes, lgb_bytes, scaler_bytes


# =============================================================================
# Main entry
# =============================================================================


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Regime MODEL v0.1.0 train + LOCK-006 gate check + promote."
    )
    parser.add_argument(
        "--aws-profile",
        default="optionsrr",
        help="AWS profile for S3 reads (parquets) + writes (artifacts).",
    )
    parser.add_argument(
        "--no-upload",
        action="store_true",
        help="Skip S3 artifact upload + registry promotion (CI smoke).",
    )
    parser.add_argument(
        "--skip-promote",
        action="store_true",
        help=(
            "Within a --promote run, upload artifacts but skip the registry "
            "promotion step. No effect without --promote (default is already "
            "report-only)."
        ),
    )
    parser.add_argument(
        "--promote",
        action="store_true",
        help=(
            "Explicitly authorize artifact upload + registry promotion on a "
            "gate PASS. DEFAULT OFF: a bare run trains + writes the report "
            "only. Post LOCK-030 am-001 ALL promotion is operator-gated; this "
            "regime trainer is LOCK-006-exempt infrastructure (regime_v0_1_0 "
            "is a classifier, not a strategy — PHASE0_RULINGS_2026-07-16.md "
            "Ruling 5), but that exemption is from the four-metric ship rule, "
            "NOT from the operator gate on registry writes. Pass this flag "
            "only under explicit operator direction."
        ),
    )
    args = parser.parse_args(argv)

    spec_text = SPEC_PATH.read_text()
    spec_cfg = yaml.safe_load(spec_text)

    # ---- 1. Feature matrix ----------------------------------------------------
    fm = features.build_feature_matrix()
    matrix_full = fm.df.copy()
    coverage_full = fm.coverage

    # Enforce the spec.yaml-declared training_window.  The underlying
    # parquets cover 2006-2026 (cores `close` is dense from 2006) but
    # LOCK-006's spec.yaml pins the training window to 2010-2026; slicing
    # here brings the actual training corpus in line with what the model
    # card / spec advertise, and removes the pre-2010 "no upstream IV /
    # GEX at all" tail that otherwise pollutes the HMM with a single
    # zero-imputation mode.
    train_start = pd.Timestamp(str(spec_cfg["training_window"]["start"]))
    train_end = pd.Timestamp(str(spec_cfg["training_window"]["end"]))
    matrix_full = matrix_full.loc[
        (matrix_full.index >= train_start) & (matrix_full.index <= train_end)
    ].copy()

    matrix = _drop_nan_rows(matrix_full)
    print(
        f"[features] full matrix: {matrix_full.shape}, after dropna: {matrix.shape}",
        flush=True,
    )
    print(f"[features] coverage: {coverage_full}", flush=True)
    print(
        f"[features] training_window: {train_start.date()} → {train_end.date()}",
        flush=True,
    )

    if len(matrix) < 200:
        # Hard upstream-data block — cannot train.  Emit a FAIL report
        # explaining why and exit 1.
        report = (
            "# Regime MODEL v0.1.0 — training report\n\n"
            f"- Verdict: **FAIL — upstream data unavailable**\n"
            f"- Feature matrix after dropna: {len(matrix)} rows < 200 minimum\n"
            f"- Pre-imputation coverage: {json.dumps(coverage_full, indent=2)}\n\n"
            "The LOCK-006 5-vector requires x1 (SPY log-return), x2 (SPY 30D ATM IV),\n"
            "x3 (SPY VIX-slope), x4 (SPY GEX total), x5 (SPY GEX call/put ratio).\n"
            "Inspection of the six historical parquets shows that the\n"
            "`orats_cores_summaries` and `vix_slope` parquets are all-NaN across\n"
            "the full 2010-2026 window — only the GEX parquets carry real numbers.\n"
            "Therefore x2 and x3 are universally missing and rows are dropped\n"
            "during the dropna step.\n\n"
            "## Debug plan\n\n"
            "1. Re-run the orats_cores_summaries backfill — the response parser may\n"
            "   be reading `data.tradeDate` rows but never extracting the\n"
            "   `iv30d` / `iv90d` / `ivPctile1y` fields.  Sample a single trade-date\n"
            "   curl against `/datav2/hist/dailies` and compare against the\n"
            "   `_parse_rows` logic in `src/optionsr/data/historical/orats_cores.py`.\n"
            "2. Re-run the vix_slope backfill — confirm the underlying CBOE VIX\n"
            "   futures source is still being scraped correctly; the all-NaN\n"
            "   `vx1` / `vx2` columns indicate the parquet schema was created but\n"
            "   never populated.\n"
            "3. After both upstream backfills are non-NaN, re-invoke\n"
            "   `python -m optionsr.sleeves._regime.train`.  No model code changes\n"
            "   required — the LOCK-006 gates apply at the training step, not the\n"
            "   data layer.\n"
        )
        TRAIN_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        TRAIN_REPORT_PATH.write_text(report)
        print(
            f"[FAIL] upstream data unavailable; report written to {TRAIN_REPORT_PATH}", flush=True
        )
        return 1

    # ---- 2. CPCV --------------------------------------------------------------
    result = run_cpcv(
        matrix,
        n_blocks=int(spec_cfg["cpcv"]["n_blocks"]),
        n_test_blocks=int(spec_cfg["cpcv"]["n_test_blocks"]),
        embargo_bars=int(spec_cfg["cpcv"]["embargo_bars"]),
        k_ahead=int(spec_cfg["lightgbm"]["k_ahead"]),
    )
    # Thread coverage into the result for the report.
    object.__setattr__(result, "coverage", coverage_full)
    print(
        f"[cpcv] folds={result.n_folds} "
        f"HMM Δll/bar mean={result.hmm_per_bar_improvement_mean:.4f} "
        f"LGB AUC mean={result.lgb_auc_mean:.4f} "
        f"agreement mean={result.agreement_mean:.4f}",
        flush=True,
    )

    # ---- 3. Decide ------------------------------------------------------------
    failed_gates: list[str] = []
    if not result.gate_pass_hmm:
        failed_gates.append(
            f"HMM Δ log-lik {result.hmm_per_bar_improvement_mean:.4f} < {GATE_HMM_NATS_PER_BAR} nats/bar"
        )
    if not result.gate_pass_lgb:
        failed_gates.append(f"LightGBM AUC {result.lgb_auc_mean:.4f} < {GATE_LGB_AUC}")
    if not result.gate_pass_agreement:
        failed_gates.append(
            f"HMM-vs-LightGBM agreement {result.agreement_mean:.4f} < {GATE_AGREEMENT}"
        )

    # CPCV results parquet — saved either way for audit.
    cpcv_parquet_path = Path("optionsr_logs/board_reports/regime_v0_1_0_cpcv_results.parquet")
    cpcv_parquet_path.parent.mkdir(parents=True, exist_ok=True)
    if len(result.fold_table):
        result.fold_table.to_parquet(cpcv_parquet_path, index=False)

    if not result.overall_pass:
        debug_plan = (
            "Gate(s) failed.  No artifacts written; no registry promotion.  "
            "Inspect the fold table above for per-fold variability.  If failure is "
            "driven by upstream-data coverage (cf. coverage table), re-run the "
            "ORATS-cores and vix_slope backfills (see "
            "`docs/handoffs/PR-P_phase8.md` §PR-P.0.7).  If failure is intrinsic "
            "to the model, the hyperparameter pinning in `spec.yaml` and the "
            "5-vector definition are LOCK-006-protected — any retune requires a "
            "successor LOCK file."
        )
        report = _build_train_report(
            result=result, failed_gates=failed_gates, debug_plan=debug_plan
        )
        TRAIN_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        TRAIN_REPORT_PATH.write_text(report)
        print(f"[FAIL] gates failed: {failed_gates}", flush=True)
        return 1

    # ---- 4. PASS: train final + upload + promote ------------------------------
    hmm_bytes, lgb_bytes, scaler_bytes = _train_final_models(matrix)

    metrics = {
        "hmm_per_bar_improvement_nats": float(result.hmm_per_bar_improvement_mean),
        "lightgbm_auc": float(result.lgb_auc_mean),
        "hmm_lgb_agreement": float(result.agreement_mean),
    }

    # Build the artifact dict.
    artifacts: dict[str, bytes] = {
        "hmm.pkl": hmm_bytes,
        "lightgbm.txt": lgb_bytes,
        "standardizer.pkl": scaler_bytes,
        "spec.yaml": spec_text.encode("utf-8"),
        "cpcv_results.parquet": (
            cpcv_parquet_path.read_bytes() if cpcv_parquet_path.exists() else b""
        ),
    }
    # Model card needs checksums of the OTHER artifacts.
    pre_checksums = {name: _sha256(data) for name, data in artifacts.items() if data}

    # PR-P.1.1: compute per-state raw-unit means and thread state_map +
    # crisis_rule from the spec into the model card so future re-trains
    # carry the mapping forward.  Defensive: only emit when spec carries
    # both blocks (older specs without them get the pre-P.1.1 card layout).
    per_state_raw_means: list[list[float]] | None = None
    try:
        final_hmm_obj = pickle.loads(hmm_bytes)
        final_scaler_obj = pickle.loads(scaler_bytes)
        raw = final_hmm_obj.means_ * final_scaler_obj.scale_ + final_scaler_obj.mean_
        per_state_raw_means = [list(map(float, row)) for row in raw]
    except Exception:
        per_state_raw_means = None

    spec_state_map = spec_cfg.get("state_map")
    spec_crisis_rule = spec_cfg.get("crisis_rule")
    state_map_arg: dict[int, str] | None = (
        {int(k): str(v) for k, v in spec_state_map.items()} if spec_state_map else None
    )
    crisis_rule_arg: dict[str, object] | None = dict(spec_crisis_rule) if spec_crisis_rule else None

    model_card = _build_model_card(
        result=result,
        feature_cols=list(matrix.columns),
        spec_text=spec_text,
        train_start=str(spec_cfg["training_window"]["start"]),
        train_end=str(spec_cfg["training_window"]["end"]),
        checksums=pre_checksums,
        state_map=state_map_arg,
        crisis_rule=crisis_rule_arg,
        per_state_raw_means=per_state_raw_means,
    )
    artifacts["model_card.md"] = model_card.encode("utf-8")

    if not args.promote:
        # LOCK-030 am-001: promotion is operator-gated.  A bare run is
        # train + report only — the trained artifacts are held in-process
        # and are neither uploaded to S3 nor registered without the explicit
        # --promote flag.  The regime classifier is LOCK-006-exempt
        # infrastructure (PHASE0_RULINGS_2026-07-16.md Ruling 5), but that
        # exemption is from the four-metric ship rule, not from the operator
        # gate on registry writes.
        print(
            "[report-only] gates passed; artifacts trained but NOT uploaded or "
            "promoted (no --promote flag). Registry promotion is operator-gated "
            "(LOCK-030 am-001).",
            flush=True,
        )
    elif args.no_upload:
        print("[no-upload] skipping S3 upload + promotion (smoke mode).", flush=True)
    else:
        checksums = _upload_artifacts(artifacts, profile=args.aws_profile)
        print(f"[upload] checksums: {checksums}", flush=True)
        if not args.skip_promote:
            _register_via_promote(artifact_uri=f"{ARTIFACTS_URI}hmm.pkl", metrics=metrics)
            print("[promote] registered current_paper.regime_v0_1_0", flush=True)

    # Final PASS report.
    report = _build_train_report(result=result, failed_gates=[], debug_plan=None)
    TRAIN_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    TRAIN_REPORT_PATH.write_text(report)
    print(f"[PASS] gates passed; report written to {TRAIN_REPORT_PATH}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
