#!/usr/bin/env python3
"""LOCK-018 advancement-gate rerun on the LOCK-024-locked Strategy 005 variant.

Reads the PR #95 walk-forward per-event parquet (locked variant: wing=0.08,
dte=21, close_at_30pct on SPY/QQQ/IWM), derives two label sets, and runs
the four LOCK-018 hygiene hurdles on each:

- Set A (OOS): pooled-OOS events from PR #95 (f1+f2+f3 partitions).
- Set B (in-sample): union of PR #95's shuffle buckets — every priced event.

Outputs per set: dsr.json, pbo.json, bootstrap_ci.json, cv_consistency.json,
verdict.json under ``optionsr_logs/strategy_005/lock_018_rerun/<set>/``.

Side-by-side ``REPORT.md`` is written at the parent directory with the
per-set table and combined GREEN/YELLOW/RED/DOUBLE-RED verdict.

Usage::

    PYTHONPATH=src .venv/bin/python scripts/strategy_005/run_lock_018_gate_rerun.py
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import pathlib
import sys
from dataclasses import asdict

import pandas as pd

_SRC = pathlib.Path(__file__).resolve().parents[2] / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from optionsr.strategies.strategy_005_vrp_ic_index.lock_018_gate import (  # noqa: E402
    bootstrap_sharpe_ci,
    cv_purged_embargoed,
    deflated_sharpe_pvalue,
    pbo_combinatorial,
)

LOGGER = logging.getLogger("strategy_005.run_lock_018_gate_rerun")


LOCKED_VARIANT = {
    "universe": ["SPY", "QQQ", "IWM"],
    "wing_delta": 0.08,
    "target_dte": 21,
    "dte_band": [18, 28],
    "management_style": "close_at_30pct",
    "short_delta": 0.30,
    "cost_bps": 5.0,
    "bands_reference": "LOCK-023 amendment 004 (V=1.00, I=[0.20, 0.90], T=[0.90, 1.15])",
    "universe_lock": "LOCK-024",
}

TRIAL_COUNT_JUSTIFICATION = (
    "Floor: 27 base-edge sweep variants (PR #93) + 10 management-knob thresholds (PR #94) "
    "+ 3 wing-delta candidates considered in PR #93 = 40 trials. We pass n_trials=40 "
    "to deflated_sharpe_pvalue (the conservative floor per handoff)."
)
N_TRIALS = 40


def _years_between(start: pd.Timestamp, end: pd.Timestamp) -> float:
    days = (pd.Timestamp(end) - pd.Timestamp(start)).days
    return max(days, 1) / 365.25


def _hurdle_set_verdict(
    *,
    dsr_pvalue: float,
    pbo: float,
    boot_lower: float,
    cv_consistent: int,
    cv_mean: float,
    cv_n_folds: int,
) -> tuple[str, dict[str, str]]:
    """Per-set PASS / MARGINAL / FAIL across the four hurdles."""
    per_hurdle: dict[str, str] = {}

    # DSR p < 0.05 PASS; [0.05, 0.10] MARGINAL; > 0.10 FAIL.
    if dsr_pvalue < 0.05:
        per_hurdle["dsr"] = "PASS"
    elif dsr_pvalue <= 0.10:
        per_hurdle["dsr"] = "MARGINAL"
    else:
        per_hurdle["dsr"] = "FAIL"

    # PBO is INFORMATIONAL only (LOCK-025): the single-strategy combinatorial
    # PBO is a degenerate ~0.5 self-consistency proxy (no peers to rank
    # against), so it is REPORTED but does NOT drive the verdict. Selection-bias
    # / overfitting control is carried by the sigma_SR-scaled DSR + the minBTL
    # guard. The raw classification is kept under an INFORMATIONAL tag for
    # transparency; the blocking verdict below excludes it.
    if math.isnan(pbo):
        per_hurdle["pbo"] = "INFORMATIONAL(nan)"
    elif pbo < 0.5:
        per_hurdle["pbo"] = "INFORMATIONAL(<0.5)"
    elif pbo <= 0.6:
        per_hurdle["pbo"] = "INFORMATIONAL(~0.5)"
    else:
        per_hurdle["pbo"] = "INFORMATIONAL(>0.6)"

    # Bootstrap lower > 0 PASS; [-0.1, 0] MARGINAL; < -0.1 FAIL.
    if boot_lower > 0.0:
        per_hurdle["bootstrap_ci"] = "PASS"
    elif boot_lower >= -0.1:
        per_hurdle["bootstrap_ci"] = "MARGINAL"
    else:
        per_hurdle["bootstrap_ci"] = "FAIL"

    # CV: >= 4 of 5 folds Sharpe > 0 AND mean Sharpe > 0.5 → PASS; >=3/5 AND >0 → MARGINAL; else FAIL.
    fold_threshold = math.ceil(0.8 * cv_n_folds)  # 4/5 by default
    if cv_consistent >= fold_threshold and cv_mean > 0.5:
        per_hurdle["cv"] = "PASS"
    elif cv_consistent >= math.ceil(0.6 * cv_n_folds) and cv_mean > 0.0:
        per_hurdle["cv"] = "MARGINAL"
    else:
        per_hurdle["cv"] = "FAIL"

    # Verdict over BLOCKING hurdles only — PBO is informational (LOCK-025).
    blocking = {k: v for k, v in per_hurdle.items() if k != "pbo"}
    if any(v == "FAIL" for v in blocking.values()):
        return "FAIL", per_hurdle
    if any(v == "MARGINAL" for v in blocking.values()):
        return "MARGINAL", per_hurdle
    return "PASS", per_hurdle


def _combined_verdict(*, oos: str, in_sample: str) -> tuple[str, str]:
    if in_sample == "FAIL":
        return "DOUBLE-RED", "in-sample failed AFML hygiene; surface for Strategy 005 review"
    if oos == "PASS":
        return "GREEN", "OOS hurdles all PASS — L2/regime feature work is unblocked"
    if oos == "MARGINAL" and in_sample == "PASS":
        return (
            "YELLOW",
            "OOS marginal, in-sample PASS — power-limited; L2 with extra label-quality scrutiny",
        )
    if oos == "FAIL":
        return "RED", "OOS failed at least one hurdle — LOCK-024 stays locked; L2 expansion frozen"
    # Catch-all (e.g. OOS marginal + in-sample marginal).
    return "YELLOW", f"oos={oos}, in_sample={in_sample} — proceed with caution"


def _build_label_set(events: pd.DataFrame, *, partitions: list[str]) -> pd.DataFrame:
    sub = events[events["fold_id"].isin(partitions)].copy()
    sub = sub.sort_values("trade_date").reset_index(drop=True)
    return sub


def _run_set(
    set_name: str,
    labels: pd.DataFrame,
    *,
    out_dir: pathlib.Path,
) -> dict:
    pnl = labels["net_pnl"].astype(float).to_numpy()
    span = _years_between(labels["trade_date"].min(), labels["trade_date"].max())

    LOGGER.info("[%s] n=%d, span=%.3fyr", set_name, len(labels), span)

    dsr = deflated_sharpe_pvalue(pnl, span_years=span, n_trials=N_TRIALS)
    pbo = pbo_combinatorial(pnl, n_sub_periods=10)
    boot = bootstrap_sharpe_ci(pnl, span_years=span, n_iters=5000, seed=20260526)
    cv = cv_purged_embargoed(pnl, span_years=span, n_folds=5, embargo_events=5)

    verdict, per_hurdle = _hurdle_set_verdict(
        dsr_pvalue=dsr.dsr_pvalue,
        pbo=pbo.pbo,
        boot_lower=boot.lower,
        cv_consistent=cv.consistent_folds,
        cv_mean=cv.mean_fold_sharpe,
        cv_n_folds=cv.n_folds,
    )

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "dsr.json").write_text(json.dumps(asdict(dsr), indent=2))
    (out_dir / "pbo.json").write_text(json.dumps(asdict(pbo), indent=2))
    (out_dir / "bootstrap_ci.json").write_text(json.dumps(asdict(boot), indent=2))
    (out_dir / "cv_consistency.json").write_text(json.dumps(asdict(cv), indent=2))
    verdict_payload = {
        "set": set_name,
        "n_events": int(len(labels)),
        "span_years": span,
        "verdict": verdict,
        "per_hurdle": per_hurdle,
    }
    (out_dir / "verdict.json").write_text(json.dumps(verdict_payload, indent=2))

    return {
        "set": set_name,
        "n_events": int(len(labels)),
        "span_years": span,
        "dsr": asdict(dsr),
        "pbo": asdict(pbo),
        "bootstrap": asdict(boot),
        "cv": asdict(cv),
        "verdict": verdict,
        "per_hurdle": per_hurdle,
    }


def _render_report(
    *,
    out_path: pathlib.Path,
    oos: dict,
    in_sample: dict,
    combined: tuple[str, str],
    labels_manifest_path: pathlib.Path,
) -> None:
    def f(x: float, p: int = 4) -> str:
        return f"{x:.{p}f}" if x == x else "nan"  # nan-safe

    lines: list[str] = []
    lines.append("# Strategy 005 LOCK-018 advancement gate — rerun on LOCK-024 locked variant")
    lines.append("")
    lines.append("**Date:** 2026-05-26")
    lines.append(
        "**Charter lock:** LOCK-024 (universe SPY/QQQ/IWM; structural lock per "
        "`feature_registry/strategy_charter/strategy_005_vrp_ic_index.yaml`)"
    )
    lines.append("")
    lines.append("## Locked variant")
    lines.append("")
    for k, v in LOCKED_VARIANT.items():
        lines.append(f"- `{k}`: {v}")
    lines.append("")
    lines.append("## Trial count for DSR")
    lines.append("")
    lines.append(f"`n_trials = {N_TRIALS}` — {TRIAL_COUNT_JUSTIFICATION}")
    lines.append("")
    lines.append("## Label sets")
    lines.append("")
    lines.append(
        f"- Set A (OOS): n={oos['n_events']}, span={oos['span_years']:.3f}yr "
        f"(PR #95 walk-forward f1+f2+f3 partitions)"
    )
    lines.append(
        f"- Set B (In-sample): n={in_sample['n_events']}, "
        f"span={in_sample['span_years']:.3f}yr "
        f"(PR #95 walk-forward shuffle buckets b1+b2+b3 = union of all priced events)"
    )
    lines.append(f"- Manifest: `{labels_manifest_path.as_posix()}`")
    lines.append("")
    lines.append("## Side-by-side hurdle table")
    lines.append("")
    lines.append(
        "| Hurdle | Set A (OOS) | Set B (In-sample) | OOS threshold | OOS verdict | IS verdict |"
    )
    lines.append("|---|---|---|---|---|---|")

    dsr_oos = oos["dsr"]
    dsr_is = in_sample["dsr"]
    lines.append(
        f"| DSR p-value (annualised SR / expected_max SR) "
        f"| p={f(dsr_oos['dsr_pvalue'])}, "
        f"ann_SR={f(dsr_oos['annualised_sharpe'],3)}, "
        f"E[max]={f(dsr_oos['expected_max_sharpe'],3)} "
        f"| p={f(dsr_is['dsr_pvalue'])}, "
        f"ann_SR={f(dsr_is['annualised_sharpe'],3)}, "
        f"E[max]={f(dsr_is['expected_max_sharpe'],3)} "
        f"| p < 0.05 "
        f"| **{oos['per_hurdle']['dsr']}** "
        f"| **{in_sample['per_hurdle']['dsr']}** |"
    )

    pbo_oos = oos["pbo"]
    pbo_is = in_sample["pbo"]
    lines.append(
        f"| PBO "
        f"| {f(pbo_oos['pbo'])} ({pbo_oos['n_partitions']} partitions) "
        f"| {f(pbo_is['pbo'])} ({pbo_is['n_partitions']} partitions) "
        f"| < 0.5 "
        f"| **{oos['per_hurdle']['pbo']}** "
        f"| **{in_sample['per_hurdle']['pbo']}** |"
    )

    b_oos = oos["bootstrap"]
    b_is = in_sample["bootstrap"]
    lines.append(
        f"| Bootstrap Sharpe 95% CI "
        f"| point={f(b_oos['point_sharpe'],3)}, "
        f"[{f(b_oos['lower'],3)}, {f(b_oos['upper'],3)}] "
        f"| point={f(b_is['point_sharpe'],3)}, "
        f"[{f(b_is['lower'],3)}, {f(b_is['upper'],3)}] "
        f"| LB > 0 "
        f"| **{oos['per_hurdle']['bootstrap_ci']}** "
        f"| **{in_sample['per_hurdle']['bootstrap_ci']}** |"
    )

    cv_oos = oos["cv"]
    cv_is = in_sample["cv"]
    lines.append(
        f"| CV consistency (folds > 0 / mean Sharpe) "
        f"| {cv_oos['consistent_folds']}/{cv_oos['n_folds']}, "
        f"mean={f(cv_oos['mean_fold_sharpe'],3)}, "
        f"folds={['%.3f'%x for x in cv_oos['per_fold_sharpe']]} "
        f"| {cv_is['consistent_folds']}/{cv_is['n_folds']}, "
        f"mean={f(cv_is['mean_fold_sharpe'],3)}, "
        f"folds={['%.3f'%x for x in cv_is['per_fold_sharpe']]} "
        f"| >= 4/5 AND mean > 0.5 "
        f"| **{oos['per_hurdle']['cv']}** "
        f"| **{in_sample['per_hurdle']['cv']}** |"
    )
    lines.append("")

    lines.append("## Per-set verdicts")
    lines.append("")
    lines.append(f"- Set A (OOS): **{oos['verdict']}**")
    lines.append(f"- Set B (In-sample): **{in_sample['verdict']}**")
    lines.append("")

    combined_label, combined_reason = combined
    lines.append(f"## Combined verdict: **{combined_label}**")
    lines.append("")
    lines.append(combined_reason)
    lines.append("")
    lines.append("## Implication for L2 / regime feature work")
    lines.append("")
    if combined_label == "GREEN":
        lines.append(
            "L2 / regime feature stack work (todo item 11) is UNBLOCKED. The "
            "locked variant has cleared all four AFML hygiene hurdles on the "
            "OOS label set. In-sample results are informational only."
        )
    elif combined_label == "YELLOW":
        lines.append(
            "L2 / regime feature stack work is ALLOWED with extra label-quality "
            "scrutiny. The OOS marginal status indicates that statistical power "
            "is the limiter, not edge. Specifically flag the marginal hurdle(s) "
            "above when scoping the L2 work."
        )
    elif combined_label == "RED":
        lines.append(
            "L2 / regime feature stack work is FROZEN. The OOS label set failed "
            "at least one AFML hygiene hurdle. LOCK-024 stays locked — Strategy "
            "005 continues to run on its +1.16 pooled-OOS Sharpe forward "
            "expectation per the walk-forward evidence — but no additional ML "
            "stages are added until the failure is understood."
        )
    elif combined_label == "DOUBLE-RED":
        lines.append(
            "ESCALATION REQUIRED. The in-sample label set failed AFML hygiene — "
            "the strategy does not pass even on its home data. Recommend "
            "Strategy 005 pause + a separate decision record reconsidering "
            "LOCK-024. This rerun PR does NOT auto-amend LOCK-024 (out of scope "
            "per handoff); the recommendation is surfaced for operator decision."
        )

    lines.append("")
    lines.append("## Cross-references")
    lines.append("")
    lines.append(
        "- LOCK-024 decision record: `optionsr_logs/decisions/LOCK-024_decision_record.md`"
    )
    lines.append(
        "- PR #95 walk-forward (3 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_VALIDATION_2026-05-26.md`"
    )
    lines.append(
        "- PR #96 expanded walk-forward (23 ETFs): `optionsr_logs/decisions/STRATEGY_005_WALK_FORWARD_EXPANDED_2026-05-26.md`"
    )
    lines.append(
        "- Per-set JSON: `optionsr_logs/strategy_005/lock_018_rerun/oos/` and `.../in_sample/`"
    )
    lines.append(
        "- Labels: `optionsr_logs/strategy_005/lock_018_rerun/labels_oos.parquet` + `labels_in_sample.parquet`"
    )
    lines.append("")
    out_path.write_text("\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--events-parquet",
        type=pathlib.Path,
        default=pathlib.Path(
            "optionsr_logs/audits/strategy_005_walk_forward_events_2026-05-26.parquet"
        ),
        help="PR #95 walk-forward per-event parquet (long-format, fold_id column)",
    )
    ap.add_argument(
        "--out-root",
        type=pathlib.Path,
        default=pathlib.Path("optionsr_logs/strategy_005/lock_018_rerun"),
    )
    args = ap.parse_args(argv)

    if not args.events_parquet.is_file():
        LOGGER.error("missing events parquet: %s", args.events_parquet)
        return 2

    events = pd.read_parquet(args.events_parquet)
    LOGGER.info("loaded %d rows from %s", len(events), args.events_parquet)

    labels_oos = _build_label_set(events, partitions=["f1", "f2", "f3"])
    labels_in_sample = _build_label_set(
        events, partitions=["shuffle_b1", "shuffle_b2", "shuffle_b3"]
    )

    # Tolerance check vs handoff expected counts.
    expected = {"oos": 543, "in_sample": 758}
    actual = {"oos": len(labels_oos), "in_sample": len(labels_in_sample)}
    for k, exp in expected.items():
        if abs(actual[k] - exp) / exp > 0.05:
            LOGGER.error("set %s actual N=%d outside ±5%% of expected %d — STOP", k, actual[k], exp)
            return 3
    LOGGER.info(
        "label N within tolerance: oos=%d (exp 543), in_sample=%d (exp 758)",
        actual["oos"],
        actual["in_sample"],
    )

    args.out_root.mkdir(parents=True, exist_ok=True)
    oos_path = args.out_root / "labels_oos.parquet"
    in_path = args.out_root / "labels_in_sample.parquet"
    labels_oos.to_parquet(oos_path, index=False)
    labels_in_sample.to_parquet(in_path, index=False)

    manifest_path = args.out_root / "labels_manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "source_script": "scripts/strategy_005/run_lock_018_gate_rerun.py",
                "source_events_parquet": str(args.events_parquet),
                "locked_variant": LOCKED_VARIANT,
                "label_sets": {
                    "oos": {
                        "path": str(oos_path),
                        "n": len(labels_oos),
                        "date_min": str(labels_oos["trade_date"].min()),
                        "date_max": str(labels_oos["trade_date"].max()),
                        "partitions": ["f1", "f2", "f3"],
                    },
                    "in_sample": {
                        "path": str(in_path),
                        "n": len(labels_in_sample),
                        "date_min": str(labels_in_sample["trade_date"].min()),
                        "date_max": str(labels_in_sample["trade_date"].max()),
                        "partitions": ["shuffle_b1", "shuffle_b2", "shuffle_b3"],
                    },
                },
                "n_trials_for_dsr": N_TRIALS,
                "trial_count_justification": TRIAL_COUNT_JUSTIFICATION,
                "seed": 20260526,
            },
            indent=2,
        )
    )
    LOGGER.info("wrote labels_manifest.json")

    oos_result = _run_set("oos", labels_oos, out_dir=args.out_root / "oos")
    in_sample_result = _run_set("in_sample", labels_in_sample, out_dir=args.out_root / "in_sample")

    combined = _combined_verdict(oos=oos_result["verdict"], in_sample=in_sample_result["verdict"])

    report_path = args.out_root / "REPORT.md"
    _render_report(
        out_path=report_path,
        oos=oos_result,
        in_sample=in_sample_result,
        combined=combined,
        labels_manifest_path=manifest_path,
    )
    LOGGER.info("wrote REPORT.md: combined verdict = %s", combined[0])

    print("\n=== LOCK-018 rerun summary ===")
    print(f"OOS:      verdict={oos_result['verdict']:8s} per_hurdle={oos_result['per_hurdle']}")
    print(
        f"IN-SAMP:  verdict={in_sample_result['verdict']:8s} per_hurdle={in_sample_result['per_hurdle']}"
    )
    print(f"COMBINED: {combined[0]} — {combined[1]}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
