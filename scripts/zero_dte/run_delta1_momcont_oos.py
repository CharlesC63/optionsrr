"""Reproducible driver for the OOS delta-1 MomentumContinuation trial (3rd 0DTE campaign).

Confirms or refutes study 2's INFORMATIONAL delta-1 finding
(``MomentumContinuation@15m / OPEN / long``) on SPY history strictly DISJOINT from the
quarantined discovery window (ET date ≥ 2024-06-03 is excluded; the engine asserts it).
Pure delta-1 — no options, no I:SPX, ORATS untouched. Design FROZEN by
``optionsr_logs/decisions/ZERO_DTE_DELTA1_MOMCONT_TRIAL_PREREG_2026-06-05.md`` (committed
before this runner). Reuses the study-2 engine (``confluence.py``, engine ``2b6cfc6`` /
#112 ``51cbf34``).

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_delta1_momcont_oos.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_study.confluence import resample_ohlcv_1m, to_indexed
from optionsr.sims.zero_dte_study.oos_trial import (
    N_TRIAL3,
    QUARANTINE_START,
    assert_oos_only,
    run_oos_trial,
)

OUT = Path("optionsr_logs/zero_dte_study")
CEMETERY = Path("data/cemetery.parquet")


def _append_cemetery(results: pd.DataFrame) -> None:
    fails = results[results["verdict"] == "FAIL"]
    if fails.empty or not CEMETERY.is_file():
        return
    cem = pd.read_parquet(CEMETERY)
    now = dt.datetime.now(dt.UTC).isoformat()
    new = []
    for _, c in fails.iterrows():
        sid = f"0dte_delta1_MomentumContinuation_15m_OPEN_long_cell{c['cell']}_hold{c['hold_min']}"
        new.append(
            {
                "trace_id": sid,
                "schema_version": "1",
                "emitted_at": now,
                "signal_id": sid,
                "sleeve_id": "_0DTE",
                "retirement_date": "2026-06-05",
                "retirement_reason": (
                    f"OOS delta-1 MomCont trial FAIL (cell {c['cell']}, hold {c['hold_min']}m): "
                    f"OOS net Sharpe={c['delta1_net_sharpe']:.3f} DSR={c['delta1_dsr']:.3f} "
                    f"binom_p={c['binom_p']:.4f} at N_trial3={N_TRIAL3}; "
                    "MomCont-delta-1 family CLOSED"
                ),
                "moratorium_until_date": "",
                "triggering_detector": "run_delta1_momcont_oos.py",
                "s3_certificate_path": "",
                "final_sharpe_252d": float(c["delta1_net_sharpe"])
                if pd.notna(c["delta1_net_sharpe"])
                else 0.0,
                "total_live_trades": int(c["n_events"]),
                "total_pnl": float(c["delta1_mean_net"] * c["delta1_n"])
                if pd.notna(c["delta1_mean_net"])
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

    spy15 = to_indexed(resample_ohlcv_1m(oos1m, 15))
    assert_oos_only(spy15, "spy15_oos")  # code-level quarantine guard (pre-reg §1)
    print(f"OOS SPY 15m: {len(spy15)} RTH bars [{spy15.index[0]} -> {spy15.index[-1]}]")

    results = run_oos_trial(spy15)
    results.to_csv(OUT / "delta1_momcont_oos_results.csv", index=False)
    _append_cemetery(results)

    print(f"\n=== OOS delta-1 MomentumContinuation trial (N_trial3={N_TRIAL3}) ===")
    print(
        results[
            [
                "cell",
                "hold_min",
                "hold_bars",
                "n_events",
                "stage_a_hit_rate",
                "binom_p",
                "delta1_mean_net",
                "delta1_net_sharpe",
                "delta1_dsr",
                "verdict",
            ]
        ].to_string(index=False)
    )
    survivors = results[results["verdict"] == "SURVIVE"]
    if len(survivors):
        print(
            f"\nVERDICT: {len(survivors)} cell(s) SURVIVE OOS as a delta-1 expression "
            "(option-structure expression remains UNVALIDATED; N>=30 paper protocol next)."
        )
    else:
        print("\nVERDICT: FAIL — no cell survives OOS. MomCont-delta-1 family CLOSED.")


if __name__ == "__main__":
    main()
