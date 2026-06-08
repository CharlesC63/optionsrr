"""Reproducible driver for the IC-screen near-miss OOS re-adjudication (4th 0DTE campaign).

Re-adjudicates the 10 frozen near-miss cells (audit Finding 2 - survived FULL-GRID
Bonferroni, killed solely by the demoted all-bars path-IC screen) on SPY history
strictly DISJOINT from the quarantined discovery window (ET date >= 2024-06-03 is
excluded; the engine asserts it). Pure delta-1 SPY - no options, no I:SPX, ORATS
untouched. Design FROZEN by
``optionsr_logs/decisions/ZERO_DTE_NEARMISS_OOS_PREREG_2026-06-08.md`` (committed before
this runner). Reuses the study-2 engine (``confluence.py`` / ``stage_a.py``) and the
LOCK-027 canonical gates (``optionsr.lib.afml.gates``).

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_nearmiss_oos.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_study.nearmiss_oos import (
    N_TRIAL4,
    build_oos_frames,
    run_nearmiss_oos,
)
from optionsr.sims.zero_dte_study.oos_trial import QUARANTINE_START

OUT = Path("optionsr_logs/zero_dte_study")
CEMETERY = Path("data/cemetery.parquet")
RESULTS_CSV = OUT / "nearmiss_oos_results.csv"


def _append_cemetery(results: pd.DataFrame) -> None:
    """One cemetery row per FAIL cell (pre-reg §6). UNDERPOWERED and
    STAGE-A-CONFIRMED-UFA cells are NEVER buried (LOCK-027 §2)."""
    fails = results[results["verdict"] == "FAIL"]
    if fails.empty or not CEMETERY.is_file():
        return
    cem = pd.read_parquet(CEMETERY)
    now = dt.datetime.now(dt.UTC).isoformat()
    new = []
    for _, c in fails.iterrows():
        sid = (
            f"0dte_nearmiss_{c['indicator']}_{c['frame']}_{c['direction']}_"
            f"{c['window']}_h{c['hold_min']}"
        )
        new.append(
            {
                "trace_id": sid,
                "schema_version": "1",
                "emitted_at": now,
                "signal_id": sid,
                "sleeve_id": "_0DTE",
                "retirement_date": "2026-06-08",
                "retirement_reason": (
                    f"IC-screen near-miss OOS FAIL ({c['cell']}): "
                    f"binom_p(drift-null)={c['binom_p']:.4g} t_stat={c['t_stat']:.3f} "
                    f"net_Sharpe={c['net_sharpe']:.3f} DSR={c['dsr']:.3f} "
                    f"crit_binom={bool(c['crit_binom'])} crit_economic={bool(c['crit_economic'])} "
                    f"crit_bh={bool(c['crit_bh'])} crit_advance={bool(c['crit_advance'])} "
                    f"at N_trial4={N_TRIAL4}; delta-1 SPY OOS edge not confirmed"
                ),
                "moratorium_until_date": "",
                "triggering_detector": "run_nearmiss_oos.py",
                "s3_certificate_path": "",
                "final_sharpe_252d": float(c["net_sharpe"]) if pd.notna(c["net_sharpe"]) else 0.0,
                "total_live_trades": int(c["delta1_n"]),
                "total_pnl": float(c["mean_net_stopfill"] * c["delta1_n"])
                if pd.notna(c["mean_net_stopfill"])
                else 0.0,
                "final_kelly_tier": "0",
            }
        )
    pd.concat([cem, pd.DataFrame(new)], ignore_index=True).to_parquet(CEMETERY, index=False)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    raw = load_intraday("SPY", "1m", source="auto", rth_only=True)
    et_date = raw["timestamp"].dt.tz_convert("America/New_York").dt.date
    oos1m = raw[et_date < QUARANTINE_START].reset_index(drop=True)
    print(
        f"OOS SPY 1m: {len(oos1m)} RTH bars "
        f"[{oos1m['timestamp'].min()} -> {oos1m['timestamp'].max()}] "
        f"(quarantine: ET date < {QUARANTINE_START})"
    )

    spy_frames = build_oos_frames(oos1m)  # 3m/5m/15m, each quarantine-asserted
    for f, df in spy_frames.items():
        print(f"OOS SPY {f}: {len(df)} RTH bars [{df.index[0]} -> {df.index[-1]}]")

    results = run_nearmiss_oos(spy_frames)
    results.to_csv(RESULTS_CSV, index=False)
    _append_cemetery(results)

    print(f"\n=== IC-screen near-miss OOS re-adjudication (N_trial4={N_TRIAL4}) ===")
    print(
        results[
            [
                "cell",
                "delta1_n",
                "binom_p",
                "t_stat",
                "mean_net_stopfill",
                "net_sharpe",
                "dsr",
                "min_btl_events",
                "crit_binom",
                "crit_economic",
                "crit_bh",
                "crit_advance",
                "verdict",
            ]
        ].to_string(index=False)
    )
    counts = results["verdict"].value_counts().to_dict()
    print(f"\nVerdict tally: {counts}")
    survivors = results[results["verdict"] == "SURVIVE"]
    confirmed = results[results["verdict"] == "STAGE-A-CONFIRMED-UFA"]
    if len(survivors):
        print(
            f"VERDICT: {len(survivors)} cell(s) SURVIVE OOS as a validated delta-1 SPY "
            "expression (N>=50 Wilson paper protocol next; no live advancement proposed)."
        )
    elif len(confirmed):
        print(
            f"VERDICT: 0 SURVIVE; {len(confirmed)} STAGE-A-CONFIRMED but underpowered for "
            "advancement (paper protocol only)."
        )
    else:
        print(
            "VERDICT: 0 SURVIVE, 0 STAGE-A-CONFIRMED. The IC-screen false-negative "
            "hypothesis is REFUTED for this backlog; the systematic screens are vindicated."
        )


if __name__ == "__main__":
    main()
