"""Strategy 005 LOCK-018 advancement gate runner.

End-to-end CLI wiring: feature panel + primary trigger → AFML
TrainingMatrix → CPCV walk-forward → ship-rule metrics → LOCK-018
promotion gate → decision record on disk.

This is the **first real AFML verdict on disk** for OptionsRR. The
synthetic mode is what CI exercises; the live mode is reserved for a
manual run by the human operator before merge (real ORATS data
auto-load wiring is deferred — see PR-005-build-1 extractor stubs in
``extractors.py``).

CLI
---

::

    python scripts/strategy_005/run_lock_018_gate.py --synthetic
    python scripts/strategy_005/run_lock_018_gate.py --live \\
        --start 2024-01-01 --end 2025-12-31

The runner always exits 0 (PASS *or* FAIL) — the verdict IS the
deliverable. Use ``--decision-record-dir`` to override where the
``STRATEGY_005_LOCK_018_GATE_<DATE>.md`` lands (defaults to
``optionsr_logs/decisions/``).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from optionsr.io.labels_writer import write_labels_partition
from optionsr.pipeline.models import TrainingMatrix
from optionsr.pipeline.ship_metrics import compute_ship_metrics
from optionsr.pipeline.walk_forward import walk_forward
from optionsr.promotion import (
    PromotionInputs,
    check_promotion_eligibility,
    load_ship_rule,
)
from optionsr.strategies.strategy_005_vrp_ic_index import (
    build_meta_labeler,
    build_training_matrix,
    synthesize_straddle_paths,
)
from optionsr.strategies.strategy_005_vrp_ic_index.extractors import (
    META_LABEL_FEATURE_NAMES,
    PRIMARY_FEATURE_NAMES,
)

LOGGER = logging.getLogger("strategy_005.lock_018_gate")

_CARD_PATH = (
    Path(__file__).resolve().parents[2]
    / "feature_registry"
    / "feature_cards"
    / "strategy_005_vrp_ic_index.yaml"
)
_DEFAULT_RECORD_DIR = Path(__file__).resolve().parents[2] / "optionsr_logs" / "decisions"


# --- CLI ---------------------------------------------------------------------


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run Strategy 005's LOCK-018 advancement gate.",
    )
    mode_group = parser.add_mutually_exclusive_group(required=True)
    mode_group.add_argument(
        "--synthetic",
        action="store_true",
        help="Use deterministic synthetic data (no ORATS, no UW).",
    )
    mode_group.add_argument(
        "--live",
        action="store_true",
        help="Use live ORATS panels (requires PR-005-build-2 auto-load wiring).",
    )
    parser.add_argument("--start", type=str, default=None, help="Live mode: ISO start date.")
    parser.add_argument("--end", type=str, default=None, help="Live mode: ISO end date.")
    parser.add_argument(
        "--n-events",
        type=int,
        default=180,
        help="Synthetic mode: number of trigger events to generate (>= 30 for DSR).",
    )
    parser.add_argument(
        "--decision-record-dir",
        type=Path,
        default=_DEFAULT_RECORD_DIR,
        help="Output directory for the decision record.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Synthetic mode: RNG seed.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Log per-fold breakdown.",
    )
    return parser.parse_args(argv)


# --- Helpers -----------------------------------------------------------------


def _git_sha() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(__file__).resolve().parents[2],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if len(out) == 40:
            return out
    except (subprocess.CalledProcessError, FileNotFoundError):
        pass
    return "0" * 40


def _load_card() -> dict:
    with _CARD_PATH.open() as fh:
        return yaml.safe_load(fh)


def _normalize_grade(card_grade: str) -> str:
    """Card uses ``triple_stack`` (underscore); gate expects ``triple-stack``."""
    return card_grade.replace("_", "-")


def _build_synthetic_inputs(
    *,
    n_events: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.Series, pd.DataFrame]:
    """Deterministic synthetic panel + trigger + straddle paths.

    Generates ``n_events`` triggered rows across SPY/QQQ/IWM on a
    business-day grid; meta features carry a small signal so the
    walk-forward driver has something to learn (otherwise AUC ≈ 0.5
    by construction and the gate has nothing to evaluate).
    """
    if n_events < 30:
        raise ValueError(f"--n-events must be >= 30 for DSR stability (got {n_events})")

    rng = np.random.default_rng(seed)
    tickers = ("SPY", "QQQ", "IWM")
    # Need enough business days that triggered rows >= n_events across 3 tickers.
    n_dates = max(120, (n_events // len(tickers)) + 40)
    dates = pd.date_range("2024-01-02", periods=n_dates, freq="B")
    full_index = pd.MultiIndex.from_product([dates, tickers], names=["trade_date", "ticker"])
    n_rows = len(full_index)

    feature_cols: list[str] = list(PRIMARY_FEATURE_NAMES) + list(META_LABEL_FEATURE_NAMES)
    panel_arr = rng.normal(size=(n_rows, len(feature_cols))).astype(np.float64)
    panel = pd.DataFrame(panel_arr, index=full_index, columns=feature_cols)

    # Mostly-true trigger (random subset reaching n_events).
    trigger_arr = rng.random(n_rows) < (n_events * 1.5 / n_rows)
    trigger = pd.Series(trigger_arr, index=full_index, name="trigger")
    triggered_idx = trigger[trigger].index[:n_events]
    # Re-tighten trigger so exactly n_events fire.
    trigger = pd.Series(False, index=full_index, name="trigger")
    trigger.loc[triggered_idx] = True

    # Calmer synthetic so triple-barrier produces a mix of all three classes
    # (pt, sl, vert). The b3_ensemble feature carries a directional bias
    # so the meta-labeler has something to learn — but XGBoost with
    # num_class=3 also requires class-0 (vertical-barrier or flat) events
    # in every CPCV training fold, so a deterministic ~30% slice of
    # events is forced to flat paths (label = 0 via the lib's sigma<=0
    # short-circuit, applied by the per-event sigma floor in the
    # training-matrix builder).
    paths = synthesize_straddle_paths(
        triggered_idx, k_ahead=5, seed=seed, noise_scale=0.015, decay_rate=0.0
    )
    bias = panel.loc[triggered_idx, "b3_ensemble__ensemble_score"].to_numpy()
    direction = np.sign(bias)
    bias_arr = (direction.reshape(-1, 1) * 0.004 * np.arange(6)).astype(np.float64)
    paths.iloc[:, :] = (paths.to_numpy() * np.exp(bias_arr)).astype(np.float64)

    # Force ~30% of events to a flat path so the AFML triple-barrier emits
    # label=0 for them (vert-touch with zero cum log-return).
    flat_mask = rng.random(len(triggered_idx)) < 0.30
    if flat_mask.any():
        # Constant price (==1.0) across all 6 bars → log returns all zero
        # → cum-log-return std == 0 → lib's sigma<=0 guard → label=0.
        flat_values = np.ones((int(flat_mask.sum()), paths.shape[1]), dtype=np.float64)
        paths.iloc[flat_mask, :] = flat_values

    return panel, trigger, paths


def _write_labels_parquet(
    *,
    matrix: TrainingMatrix,
    labels_root: Path,
    label_name: str,
    k_ahead: int,
) -> None:
    """Persist the in-memory labels to a hive-partitioned parquet.

    ``compute_ship_metrics`` re-reads ``meta_ret`` from this store
    (PR-L's labels-root contract).  One partition per (ticker, asof_date).
    """
    events = matrix.events
    rows = events.copy()
    rows["label"] = matrix.y.to_numpy(dtype=np.int8)
    rows["pt_touch"] = np.nan
    rows["sl_touch"] = np.nan
    rows["sigma_t"] = 0.01
    rows["h_seconds"] = int(pd.Timedelta(days=k_ahead).total_seconds())
    rows["label_name"] = label_name

    # Coerce as_of/t1 to ns-precision UTC timestamps (write_labels_partition
    # asserts datetime64[ns, UTC]).
    rows["as_of"] = pd.to_datetime(rows["as_of"]).dt.tz_convert("UTC")
    rows["t1"] = pd.to_datetime(rows["t1"]).dt.tz_convert("UTC")

    # Partition: one (ticker, asof_date) file per event group.
    rows = rows.assign(asof_date=rows["as_of"].dt.date)
    for (ticker, asof_date), grp in rows.groupby(["ticker", "asof_date"]):
        write_labels_partition(
            label_name=label_name,
            ticker=str(ticker),
            asof_date=asof_date,
            rows=grp.drop(columns=["asof_date"]),
            root=labels_root,
        )


def _per_event_pnl(
    *,
    oos_proba: pd.Series,
    meta_ret: np.ndarray,
    cost_bps: float,
) -> pd.Series:
    """Per-event post-cost PnL series (mirrors ship_metrics._realised_pnl)."""
    delta = oos_proba.to_numpy(dtype=np.float64) - 0.5
    pos = np.sign(delta) * (np.abs(delta) > 0.05).astype(np.float64)
    cost_arr = cost_bps * 1e-4 * (pos != 0).astype(np.float64)
    pnl = pos * meta_ret - cost_arr
    return pd.Series(pnl, name="pnl", dtype=np.float64)


def _summarize_paths(
    fold_sharpes: Iterable[float],
) -> str:
    rows = [f"  path[{i}] sharpe = {s:+.4f}" for i, s in enumerate(fold_sharpes)]
    return "\n".join(rows)


def _write_decision_record(
    *,
    record_path: Path,
    ship_report,
    promo_result,
    card_grade: str,
    target_status: str,
    mode_str: str,
    n_events: int,
    fold_sharpes: list[float],
    git_sha: str,
) -> None:
    record_path.parent.mkdir(parents=True, exist_ok=True)
    as_of = dt.datetime.now(tz=dt.UTC).isoformat(timespec="seconds")
    metrics = ship_report.metrics
    decision = ship_report.ship_rule

    verdict = "PASS" if (decision.passed and promo_result.eligible) else "FAIL"
    blocking = ", ".join(decision.blocking_failures) if decision.blocking_failures else "(none)"
    gate_failures = ", ".join(promo_result.failures) if promo_result.failures else "(none)"

    body_lines = [
        "# Strategy 005 — LOCK-018 advancement gate verdict",
        "",
        f"**Date (UTC):** {as_of}",
        f"**Mode:** {mode_str}",
        "**Sleeve:** strategy_005_vrp_ic_index",
        f"**Confluence grade:** {card_grade}",
        f"**Target status:** {target_status}",
        f"**Git SHA:** `{git_sha}`",
        f"**Events evaluated:** {n_events}",
        "",
        f"## Verdict: **{verdict}**",
        "",
        "## Four-metric breakdown",
        "",
        "| Metric | Value | Threshold | Pass? |",
        "|---|---:|---:|:---:|",
        f"| AUC | {metrics.auc:.4f} | {decision.auc_threshold} | "
        f"{'✓' if metrics.auc >= decision.auc_threshold else '✗'} |",
        f"| path-IC | {metrics.path_ic:.4f} | {decision.path_ic_threshold} | "
        f"{'✓' if metrics.path_ic >= decision.path_ic_threshold else '✗'} |",
        f"| DSR | {metrics.dsr:.4f} | > {decision.dsr_threshold} | "
        f"{'✓' if metrics.dsr > decision.dsr_threshold else '✗'} |",
        f"| post-cost Sharpe | {metrics.sharpe_post_cost:.4f} | {decision.sharpe_threshold} | "
        f"{'✓' if metrics.sharpe_post_cost >= decision.sharpe_threshold else '✗'} |",
        "",
        f"**Ship-rule blocking failures:** {blocking}",
        f"**Promotion-gate failures:** {gate_failures}",
        "",
        "## CPCV configuration",
        "",
        f"- splits (n_groups): {ship_report.cpcv_n_groups}",
        f"- test groups: {ship_report.cpcv_n_test_groups}",
        f"- embargo: {ship_report.embargo_pct}",
        f"- n_trials: {ship_report.n_trials}",
        f"- n_train_events (sum across folds): {ship_report.n_train_events}",
        f"- n_test_events (OOS): {ship_report.n_test_events}",
        f"- cost_bps: {decision.cost_bps}",
        "",
        "## Per-path Sharpe",
        "",
        _summarize_paths(fold_sharpes),
        "",
        "## Diagnostics",
    ]
    diagnostics: list[str] = []
    if metrics.auc < decision.auc_threshold:
        diagnostics.append(
            f"- AUC {metrics.auc:.4f} below {decision.auc_threshold}: meta-labeler "
            "under-fit; try more meta features or extend the training window."
        )
    if metrics.path_ic < decision.path_ic_threshold:
        diagnostics.append(
            f"- path-IC {metrics.path_ic:.4f} below {decision.path_ic_threshold}: "
            "OOS proba ranking has weak Spearman vs realised label; consider a "
            "richer feature stack."
        )
    if metrics.dsr <= decision.dsr_threshold:
        diagnostics.append(
            f"- DSR {metrics.dsr:.4f} ≤ {decision.dsr_threshold} (strict-greater "
            "required): consider a longer history (T < 30 inflates DSR variance)."
        )
    if metrics.sharpe_post_cost < decision.sharpe_threshold:
        diagnostics.append(
            f"- Sharpe {metrics.sharpe_post_cost:.4f} below {decision.sharpe_threshold}: "
            "before re-tuning, try the proper iron-condor PnL simulator — the current "
            "5-day straddle proxy understates condor's positive theta in stable regimes."
        )
    if not diagnostics:
        diagnostics.append("- All four metrics clear; advancement to current_paper recommended.")
    body_lines.extend(diagnostics)

    body_lines.extend(
        [
            "",
            "## Raw `ShipMetricsReport` JSON",
            "",
            "```json",
            ship_report.model_dump_json(indent=2),
            "```",
        ]
    )
    record_path.write_text("\n".join(body_lines) + "\n")


# --- Mode entry points -------------------------------------------------------


def _run_synthetic(
    args: argparse.Namespace,
    *,
    card: dict,
) -> TrainingMatrix:
    panel, trigger, paths = _build_synthetic_inputs(n_events=args.n_events, seed=args.seed)
    # Wider barriers on the synthetic so triple-barrier produces a balanced
    # mix of +1/0/-1 classes. With (pt=1.0, sl=1.0) most events touch a
    # horizontal barrier before the vertical (terminal-window std ~ √k_ahead
    # × per-bar σ exceeds 1σ), which leaves the XGBoost wrapper with two
    # classes per CPCV fold and breaks fit() under multi:softprob. Real
    # ORATS straddle paths will use the AFML default (1.0, 1.0) since
    # historical IV moves are larger and span more events.
    matrix = build_training_matrix(panel, trigger, paths, k_ahead=5, pt_sl=(2.5, 2.5))
    return matrix


def _run_live(args: argparse.Namespace, *, card: dict) -> TrainingMatrix:
    if not (args.start and args.end):
        raise SystemExit("--live requires both --start and --end")
    raise NotImplementedError(
        "--live mode requires ORATS / S_GEX / L1 panel auto-load in "
        "build_feature_panel; the PR-1 extractors module raises "
        "NotImplementedError on those wires (TODO PR-005-build-2). "
        "Run `--synthetic` for the LOCK-018 gate smoke until auto-load lands."
    )


# --- Main --------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(name)s %(levelname)s %(message)s",
    )
    args = _parse_args(argv)
    card = _load_card()
    card_grade = _normalize_grade(str(card.get("confluence_grade", "triple-stack")))

    ship_rule = load_ship_rule()
    target_status = "current_paper"

    LOGGER.info(
        "strategy_005 LOCK-018 gate: mode=%s grade=%s n_groups=%d embargo=%g",
        "synthetic" if args.synthetic else "live",
        card_grade,
        ship_rule.cpcv_splits,
        ship_rule.cpcv_embargo_pct,
    )

    if args.synthetic:
        matrix = _run_synthetic(args, card=card)
    else:
        matrix = _run_live(args, card=card)

    LOGGER.info(
        "training matrix: X=%s y_unique=%s w_sum=%.4f",
        matrix.X.shape,
        sorted(matrix.y.unique().tolist()),
        float(matrix.w.sum()),
    )

    with tempfile.TemporaryDirectory(prefix="strategy_005_gate_") as tmpdir:
        labels_root = Path(tmpdir) / "labels_root"
        label_name = "strategy_005_tb_h5d_pt1.0sigma_sl1.0sigma"
        _write_labels_parquet(
            matrix=matrix,
            labels_root=labels_root,
            label_name=label_name,
            k_ahead=5,
        )
        wf_report = walk_forward(
            matrix=matrix,
            model_factory=build_meta_labeler,
            n_groups=ship_rule.cpcv_splits,
            n_test_groups=2,
            embargo_pct=ship_rule.cpcv_embargo_pct,
        )
        ship_report = compute_ship_metrics(
            wf_report=wf_report,
            matrix=matrix,
            sleeve="strategy_005_vrp_ic_index",
            git_sha=_git_sha(),
            labels_root=labels_root,
            n_trials=1,
            cost_bps=5.0,
            mode="hard",
        )

    if args.verbose:
        for i, fr in enumerate(wf_report.fold_results):
            LOGGER.info(
                "  fold[%d] n_train=%d n_test=%d auc=%.4f",
                i,
                fr.n_train,
                fr.n_test,
                fr.auc,
            )

    # PromotionInputs needs a per-event PnL series for the DSR call inside the
    # gate. Reconstruct it from the OOS proba + matrix.events.meta_ret using
    # the same convention as ship_metrics._realised_pnl, so the gate's DSR
    # agrees with the ship-rule DSR.
    pnl = _per_event_pnl(
        oos_proba=wf_report.oos_predictions,
        meta_ret=matrix.events["meta_ret"].to_numpy(dtype=np.float64),
        cost_bps=ship_report.ship_rule.cost_bps,
    )
    history_days = int((matrix.events["as_of"].max() - matrix.events["as_of"].min()).days)
    promo_inputs = PromotionInputs(
        auc=ship_report.metrics.auc,
        path_ic=ship_report.metrics.path_ic,
        returns=pnl,
        post_cost_sharpe=ship_report.metrics.sharpe_post_cost,
        trial_count=ship_report.n_trials,
        confluence_grade=card_grade,  # type: ignore[arg-type]
        history_days=history_days,
    )
    promo_result = check_promotion_eligibility(
        promo_inputs, target_status=target_status, ship_rule=ship_rule
    )

    today_str = dt.datetime.now(tz=dt.UTC).strftime("%Y-%m-%d")
    record_path = Path(args.decision_record_dir) / f"STRATEGY_005_LOCK_018_GATE_{today_str}.md"
    _write_decision_record(
        record_path=record_path,
        ship_report=ship_report,
        promo_result=promo_result,
        card_grade=card_grade,
        target_status=target_status,
        mode_str="synthetic" if args.synthetic else "live",
        n_events=len(matrix.X),
        fold_sharpes=wf_report.fold_sharpes,
        git_sha=ship_report.git_sha,
    )

    verdict = "PASS" if (ship_report.ship_rule.passed and promo_result.eligible) else "FAIL"
    LOGGER.info(
        "VERDICT: %s | AUC=%.4f path_ic=%.4f DSR=%.4f Sharpe=%.4f → %s",
        verdict,
        ship_report.metrics.auc,
        ship_report.metrics.path_ic,
        ship_report.metrics.dsr,
        ship_report.metrics.sharpe_post_cost,
        record_path,
    )
    if verdict == "FAIL":
        LOGGER.info("Ship-rule failures: %s", ship_report.ship_rule.blocking_failures)
        LOGGER.info("Promotion-gate failures: %s", list(promo_result.failures))
    else:
        LOGGER.info(
            "PASS path: caller may patch %s status -> current_paper (manual, separate commit)",
            _CARD_PATH.name,
        )

    # Always exit 0 — the verdict IS the deliverable.
    print(json.dumps({"verdict": verdict, "record": str(record_path)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
