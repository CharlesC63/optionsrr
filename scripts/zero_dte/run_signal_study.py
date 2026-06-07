"""Reproducible driver for the SPX 0DTE signal study (Tier-H Stage-A + Stage-B).

Runs the pre-registered study end-to-end from the on-disk data
(I:SPX 5m via ``load_intraday`` + cached ORATS prior-EOD smiles), writes the
Stage-A (840-cell) and Stage-B result tables to
``optionsr_logs/zero_dte_study/``, appends FAILs to ``data/cemetery.parquet``, and
prints the SURVIVORS/FAILS verdict. Deterministic; no grid widening. Design is
frozen by ``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md``.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_signal_study.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_costs import calibrate_cost_model
from optionsr.sims.zero_dte_study.stage_a import HOLDS, WINDOWS, run_stage_a
from optionsr.sims.zero_dte_study.stage_b import run_stage_b
from optionsr.sims.zero_dte_study.triggers import build_all_triggers

OUT = Path("optionsr_logs/zero_dte_study")
CEMETERY = Path("data/cemetery.parquet")
N_STAGE_A = 21 * 2 * len(WINDOWS) * len(HOLDS)  # 840


def _load_ispx_5m() -> pd.DataFrame:
    df = load_intraday("I:SPX", "5m", source="massive", rth_only=True)
    return df.set_index(pd.DatetimeIndex(df["timestamp"]))[
        ["open", "high", "low", "close", "volume"]
    ]


def _passer_events(df: pd.DataFrame, passers: pd.DataFrame) -> pd.DataFrame:
    """Build entry/exit events for each Stage-A passer (time-stop or level-invalidation)."""
    et = df.index.tz_convert("America/New_York")
    et_naive = et.tz_localize(None)
    minute = (et.hour * 60 + et.minute).to_numpy()
    dates = np.array(list(et.date))
    close, low, n = df["close"].to_numpy(), df["low"].to_numpy(), len(df)
    trigs = build_all_triggers(df)
    rows: list[dict] = []
    for _, p in passers.iterrows():
        sig = trigs[p["indicator"]]
        fire = (sig.long_fire if p["direction"] == "long" else sig.short_fire).to_numpy()
        edge = sig.edge.to_numpy()
        lo_w, hi_w = WINDOWS[p["window"]]
        in_w = (minute >= lo_w) & (minute < hi_w)
        hold_bars = HOLDS[int(p["hold_min"])]
        is_long = p["direction"] == "long"
        for i in np.flatnonzero(fire & in_w):
            end = i
            while end + 1 < n and dates[end + 1] == dates[i]:
                end += 1
            ts = min(i + hold_bars, end)
            ex = ts
            for j in range(i + 1, ts + 1):
                breach = (
                    low[j] < low[i]
                    if is_long
                    else df["high"].to_numpy()[j] > df["high"].to_numpy()[i]
                )
                if breach:
                    ex = j
                    break
            rows.append(
                {
                    "indicator": p["indicator"],
                    "direction": p["direction"],
                    "window": p["window"],
                    "hold_min": int(p["hold_min"]),
                    "entry_pos": int(i),
                    "exit_pos": int(ex),
                    "entry_spot": float(close[i]),
                    "exit_spot": float(close[ex]),
                    "entry_et": et_naive[i].to_pydatetime(),
                    "exit_et": et_naive[ex].to_pydatetime(),
                    "expiry": dates[i],
                    "edge": float(edge[i]),
                    "is_long": is_long,
                }
            )
    return pd.DataFrame(rows)


def _append_cemetery(stage_b: pd.DataFrame) -> None:
    if not CEMETERY.is_file():
        return
    cem = pd.read_parquet(CEMETERY)
    now = dt.datetime.now(dt.UTC).isoformat()
    new = []
    # LOCK-027 §2: only FAIL cells are cemeteried; UNDERPOWERED cells are reported,
    # never buried (they may accrue events via paper/forward capture).
    failed = (
        stage_b[stage_b["verdict"] == "FAIL"]
        if "verdict" in stage_b.columns
        else stage_b[~stage_b["advanced"]]
    )
    for _, c in failed.iterrows():
        sid = (
            f"0dte_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
        )
        new.append(
            {
                "trace_id": sid,
                "schema_version": "1",
                "emitted_at": now,
                "signal_id": sid,
                "sleeve_id": "_0DTE",
                "retirement_date": "2026-06-04",
                "retirement_reason": "0DTE signal study Stage-B FAIL: net Sharpe<1 / DSR~0 at N_study=844",
                "moratorium_until_date": "",
                "triggering_detector": "run_signal_study.py",
                "s3_certificate_path": "",
                "final_sharpe_252d": float(c["net_sharpe"]),
                "total_live_trades": int(c["n_events"]),
                "total_pnl": float(c["mean_pnl"] * c["n_events"]),
                "final_kelly_tier": "0",
            }
        )
    if new:
        out = pd.concat([cem, pd.DataFrame(new)], ignore_index=True)
        out.to_parquet(CEMETERY, index=False)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    df = _load_ispx_5m()
    print(f"I:SPX 5m: {len(df)} RTH bars [{df.index[0]} -> {df.index[-1]}]")

    stage_a = run_stage_a(df)
    stage_a.to_csv(OUT / "stage_a_results.csv", index=False)
    passers = stage_a[stage_a["passed"]].copy()
    n_passers = len(passers)
    n_study = N_STAGE_A + 2 * n_passers
    print(f"Stage-A: {len(stage_a)} cells, {n_passers} passers -> N_study={n_study}")

    if n_passers == 0:
        print("VERDICT: FAIL at Stage-A (0 passers). No Stage-B.")
        return

    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
    spot = float(
        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
            "spot"
        ]
        .dropna()
        .iloc[0]
    )
    cost = calibrate_cost_model(chain, spot)
    events = _passer_events(df, passers)
    stage_b = run_stage_b(df, events, n_study=n_study, cost=cost)
    stage_b.to_csv(OUT / "stage_b_results.csv", index=False)
    _append_cemetery(stage_b)

    n_adv = int(stage_b["advanced"].sum())
    print(f"Stage-B: {len(stage_b)} cells, {n_adv} advancers")
    print(
        stage_b[["direction", "hold_min", "structure", "n_events", "net_sharpe", "dsr", "advanced"]]
    )
    print(
        f"VERDICT: {'SURVIVORS=' + str(n_adv) if n_adv else 'FAIL at Stage-B (0 advancers at honest N_study)'}"
    )


if __name__ == "__main__":
    main()
