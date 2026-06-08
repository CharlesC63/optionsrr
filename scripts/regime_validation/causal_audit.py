#!/usr/bin/env python
"""Causal-decode re-validation of regime_v0_1_0 (PR-Regime-Validation-Audit, Task 1-3).

Reproduces the LOCK-006 CPCV (per-fold HMM fit on train, Viterbi-decoded test labels),
then re-scores the SAME trained LightGBM twin against labels rebuilt from causal decodes:

  * baseline   : y_test from full-sequence Viterbi (the recorded 0.724 target)
  * causal     : y_test from online forward-filtering (proper real-time decode)
  * server     : y_test from the single-observation argmax the server actually runs
  * causal_fit : a twin RE-TRAINED on forward-filter labels, scored vs forward-filter

A large baseline->causal/server AUC drop ⇒ the recorded metric was inflated by Viterbi
smoothing. Also characterises serve-decoder flicker, regime persistence, and per-state
economic distinctness (forward realised vol / return). Needs the boto3 'optionsrr'
profile (reads the feature parquets). Writes a JSON summary to stdout / --out.

    PYTHONPATH=src python scripts/regime_validation/causal_audit.py --out /tmp/regime_audit.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from optionsr.sleeves._regime import causal_decode, cpcv, features, hmm, lightgbm_twin

SPEC_WINDOW = ("2012-01-01", "2026-05-01")


def _use_boto3_transport(profile: str = "optionsrr") -> None:
    """Swap features._read_parquet to a boto3 reader.

    ``features._read_parquet`` uses ``pd.read_parquet(s3://...)`` which routes through
    pyarrow's S3 filesystem; in this environment its HeadBucket region-resolution times
    out. boto3 ``get_object`` works (same path the rest of the audit uses), so read the
    bytes and parse locally. Read-only; identical data.
    """
    import io

    import boto3

    client = boto3.Session(profile_name=profile).client("s3", region_name="us-east-1")

    def _read(uri: str) -> pd.DataFrame:
        if not uri.startswith("s3://"):
            return pd.read_parquet(uri)
        bucket, key = uri[len("s3://") :].split("/", 1)
        body = client.get_object(Bucket=bucket, Key=key)["Body"].read()
        return pd.read_parquet(io.BytesIO(body))

    features._read_parquet = _read  # type: ignore[attr-defined]


def _train_twin(x_train_lgb: np.ndarray, y_train: np.ndarray) -> lgb.Booster:
    """Mirror lightgbm_twin.fit_and_evaluate_fold's training (early-stopping tail split)."""
    n_train = x_train_lgb.shape[0]
    val_size = max(50, n_train // 10)
    train_inner = lgb.Dataset(x_train_lgb[:-val_size], label=y_train[:-val_size])
    val_inner = lgb.Dataset(
        x_train_lgb[-val_size:], label=y_train[-val_size:], reference=train_inner
    )
    return lgb.train(
        lightgbm_twin.LGB_PARAMS,
        train_inner,
        num_boost_round=lightgbm_twin.N_ESTIMATORS,
        valid_sets=[val_inner],
        callbacks=[
            lgb.early_stopping(stopping_rounds=lightgbm_twin.EARLY_STOPPING_ROUNDS, verbose=False),
            lgb.log_evaluation(period=0),
        ],
    )


def _labels(states: np.ndarray, k: int) -> np.ndarray:
    return lightgbm_twin.build_regime_change_labels(states, k_ahead=k)


def _run_change_rate(states: np.ndarray) -> float:
    """Fraction of bars where the decoded state differs from the previous bar."""
    if len(states) < 2:
        return float("nan")
    return float((np.diff(states) != 0).mean())


def run_audit(matrix: pd.DataFrame, *, k_ahead: int = lightgbm_twin.K_AHEAD) -> dict:
    feature_cols = list(matrix.columns)
    x_all = matrix.to_numpy(dtype="float64")
    n_rows = x_all.shape[0]
    folds = cpcv.make_cpcv_folds(n_rows, n_blocks=8, n_test_blocks=2, embargo_bars=10)

    aucs: dict[str, list[float]] = {"baseline": [], "causal": [], "server": [], "causal_fit": []}
    flicker_vit_server: list[float] = []
    flicker_vit_causal: list[float] = []
    change_rate = {"viterbi": [], "causal": [], "server": []}
    n_used = 0

    for fold in folds:
        if len(fold.train_idx) < 100 or len(fold.test_idx) < 50:
            continue
        scaler = hmm.StandardScaler()
        x_tr = scaler.fit_transform(x_all[fold.train_idx])
        x_te = scaler.transform(x_all[fold.test_idx])
        try:
            model = hmm.fit_4state_hmm(x_tr)
            vit_tr = model.predict(x_tr)
            vit_te = model.predict(x_te)
            ff_tr = causal_decode.forward_filter_states(model, x_tr)
            ff_te = causal_decode.forward_filter_states(model, x_te)
            so_te = causal_decode.single_obs_states(model, x_te)
        except (ValueError, np.linalg.LinAlgError):
            continue

        y_tr_vit = _labels(vit_tr, k_ahead)
        y_tr_ff = _labels(ff_tr, k_ahead)
        y_te = {
            "baseline": _labels(vit_te, k_ahead),
            "causal": _labels(ff_te, k_ahead),
            "server": _labels(so_te, k_ahead),
        }
        tr_mask = np.arange(len(y_tr_vit)) < (len(y_tr_vit) - k_ahead)
        te_mask = np.arange(len(vit_te)) < (len(vit_te) - k_ahead)
        if tr_mask.sum() < 100 or te_mask.sum() < 50:
            continue

        x_tr_lgb, _ = lightgbm_twin.build_lgb_features(x_tr, feature_cols)
        x_te_lgb, _ = lightgbm_twin.build_lgb_features(x_te, feature_cols)
        x_tr_lgb_m = x_tr_lgb[tr_mask]
        x_te_lgb_m = x_te_lgb[te_mask]

        try:
            booster = _train_twin(x_tr_lgb_m, y_tr_vit[tr_mask])
            proba = np.asarray(booster.predict(x_te_lgb_m, num_iteration=booster.best_iteration))
            for variant in ("baseline", "causal", "server"):
                auc = lightgbm_twin._roc_auc(y_te[variant][te_mask], proba)
                if not np.isnan(auc):
                    aucs[variant].append(float(auc))
            # Fully-causal: retrain on forward-filter labels, score vs forward-filter.
            booster_ff = _train_twin(x_tr_lgb_m, y_tr_ff[tr_mask])
            proba_ff = np.asarray(
                booster_ff.predict(x_te_lgb_m, num_iteration=booster_ff.best_iteration)
            )
            auc_cf = lightgbm_twin._roc_auc(y_te["causal"][te_mask], proba_ff)
            if not np.isnan(auc_cf):
                aucs["causal_fit"].append(float(auc_cf))
        except (ValueError, lgb.basic.LightGBMError):
            continue

        flicker_vit_server.append(float((vit_te != so_te).mean()))
        flicker_vit_causal.append(float((vit_te != ff_te).mean()))
        change_rate["viterbi"].append(_run_change_rate(vit_te))
        change_rate["causal"].append(_run_change_rate(ff_te))
        change_rate["server"].append(_run_change_rate(so_te))
        n_used += 1

    def _m(xs: list[float]) -> float:
        return float(np.mean(xs)) if xs else float("nan")

    return {
        "n_folds_used": n_used,
        "auc_mean": {k: _m(v) for k, v in aucs.items()},
        "auc_n": {k: len(v) for k, v in aucs.items()},
        "flicker_viterbi_vs_server_mean": _m(flicker_vit_server),
        "flicker_viterbi_vs_causal_mean": _m(flicker_vit_causal),
        "change_rate_mean": {k: _m(v) for k, v in change_rate.items()},
    }


def per_state_economics(matrix: pd.DataFrame, k_ahead: int = lightgbm_twin.K_AHEAD) -> dict:
    """Fit the HMM on the full matrix, decode with the SERVED decoder, and report
    forward k-bar realised vol / mean return per state (economic distinctness)."""
    feature_cols = list(matrix.columns)
    x_all = matrix.to_numpy(dtype="float64")
    scaler = hmm.StandardScaler()
    x_std = scaler.fit_transform(x_all)
    model = hmm.fit_4state_hmm(x_std)
    server_states = causal_decode.single_obs_states(model, x_std)
    viterbi_states = model.predict(x_std)

    # x1_spy_logret_lag1 is column 0 — forward realised vol/return from it.
    ret = matrix[feature_cols[0]].to_numpy(dtype="float64")
    fwd = np.array(
        [
            ret[t + 1 : t + 1 + k_ahead].std() if t + k_ahead < len(ret) else np.nan
            for t in range(len(ret))
        ]
    )
    fwd_mean = np.array(
        [
            ret[t + 1 : t + 1 + k_ahead].mean() if t + k_ahead < len(ret) else np.nan
            for t in range(len(ret))
        ]
    )
    out: dict = {"served_state_counts": {}, "viterbi_state_counts": {}, "per_state": {}}
    for s in range(model.n_components):
        m_serve = server_states == s
        m_vit = viterbi_states == s
        out["served_state_counts"][s] = int(m_serve.sum())
        out["viterbi_state_counts"][s] = int(m_vit.sum())
        out["per_state"][s] = {
            "served_share": float(m_serve.mean()),
            "fwd_vol_mean": float(np.nanmean(fwd[m_serve])) if m_serve.any() else None,
            "fwd_ret_mean": float(np.nanmean(fwd_mean[m_serve])) if m_serve.any() else None,
        }
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Causal-decode re-validation of regime_v0_1_0.")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    _use_boto3_transport()
    fm = features.build_feature_matrix()
    df = fm.df.copy()
    df.index = pd.to_datetime(df.index)  # build_feature_matrix indexes by trade_date string
    df = df.loc[
        (df.index >= pd.Timestamp(SPEC_WINDOW[0])) & (df.index <= pd.Timestamp(SPEC_WINDOW[1]))
    ]
    matrix = df.dropna()
    print(f"[audit] matrix {matrix.shape} window {SPEC_WINDOW}", flush=True)

    result = run_audit(matrix)
    result["economics"] = per_state_economics(matrix)
    result["recorded_lightgbm_auc"] = 0.7240908451543279
    result["matrix_rows"] = len(matrix)

    text = json.dumps(result, indent=2)
    print(text, flush=True)
    if args.out:
        args.out.write_text(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
