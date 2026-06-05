"""Driver for Task 2 — excursion & exit analysis (visual-trading package, DESCRIPTIVE).

Produces: the unconditional +10-pt feasibility baseline (window x horizon x vol regime),
the minute-by-minute conditional curves for the validated KDE-OPEN-long entry and the
top-5 scoreboard cells, and the structure-translation table (what a +10-pt move is worth
per option structure). NOT a thesis study; no predictive claims; honest header in the
playbook. Reuses the study-2 engine + study-1 pricer + cached smiles (no network).

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_excursion_exit.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_study.confluence import (
    FRAME_MIN,
    FRAMES,
    build_frame_triggers,
    resample_ohlcv_1m,
    to_indexed,
)
from optionsr.sims.zero_dte_study.excursion import (
    atr_scaled_target,
    baseline_excursion,
    conditional_curves,
)
from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
from optionsr.sims.zero_dte_study.scoreboard import (
    augment_daily_squeeze,
    build_confluence_events,
)
from optionsr.sims.zero_dte_study.triggers import build_all_triggers

OUT = Path("optionsr_logs/zero_dte_study")
START, END = "2024-06-03", "2026-06-04"


def _frame(ticker: str, frame: str) -> pd.DataFrame:
    raw = (
        load_intraday(ticker, "5m", source="auto", rth_only=True)
        if frame == "5m"
        else resample_ohlcv_1m(
            load_intraday(ticker, "1m", source="auto", rth_only=True), FRAME_MIN[frame]
        )
    )
    df = to_indexed(raw)
    return df[(df.index >= START) & (df.index < END)]


def _ispx_1m_arrays():
    ispx = load_intraday("I:SPX", "1m", source="auto", rth_only=True)
    ispx = ispx[(ispx["timestamp"] >= START) & (ispx["timestamp"] < END)].reset_index(drop=True)
    et = ispx["timestamp"].dt.tz_convert("America/New_York")
    pos_by_ts = {ts: k for k, ts in enumerate(et.dt.tz_localize(None))}
    date_key = (et.dt.year * 10000 + et.dt.month * 100 + et.dt.day).to_numpy()
    return ispx, pos_by_ts, date_key, et


def _curves_for_events(
    events: pd.DataFrame, ispx_1m, pos_by_ts, date_key, is_long: bool
) -> pd.DataFrame:
    high = ispx_1m["high"].to_numpy(float)
    low = ispx_1m["low"].to_numpy(float)
    close = ispx_1m["close"].to_numpy(float)
    pos, elow = [], []
    for _, e in events.iterrows():
        k = pos_by_ts.get(pd.Timestamp(e["entry_et"]))
        if k is not None:
            pos.append(k)
            elow.append(low[k])  # I:SPX 1m entry-bar low as the descriptive stop proxy
    pos = np.array(pos, dtype=int)
    if pos.size == 0:
        return pd.DataFrame()
    no_stop = conditional_curves(pos, None, high, low, close, date_key, is_long, respect_stop=False)
    no_stop["variant"] = "no_stop"
    with_stop = conditional_curves(
        pos,
        None,
        high,
        low,
        close,
        date_key,
        is_long,
        respect_stop=True,
        entry_low=np.array(elow, dtype=float),
    )
    with_stop["variant"] = "with_stop"
    return pd.concat([no_stop, with_stop], ignore_index=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    ispx_1m, pos_by_ts, date_key, _ = _ispx_1m_arrays()

    regime = build_regime_model(daily_from_intraday(ispx_1m))
    base = atr_scaled_target(baseline_excursion(ispx_1m, regime))
    base.to_csv(OUT / "excursion_baseline.csv", index=False)
    print(
        f"Baseline: {len(base)} (window x horizon x vol) rows. P(reach +10) by regime @10min OPEN:"
    )
    o10 = base[(base["window"] == "OPEN") & (base["horizon_min"] == 10)]
    print(
        o10[["vol_bin", "n", "reach_median", "p_reach10", "ten_pt_reach_multiple"]].to_string(
            index=False
        )
    )

    # Validated KDE-OPEN-long events (#110) on SPY 5m
    spy5 = _frame("SPY", "5m")
    kde = build_all_triggers(spy5)["KdeSupportResistance"]
    et5 = spy5.index.tz_convert("America/New_York")
    in_open = ((et5.hour * 60 + et5.minute) >= 9 * 60 + 30) & (
        (et5.hour * 60 + et5.minute) < 10 * 60 + 15
    )
    kde_ev = pd.DataFrame({"entry_et": et5.tz_localize(None)[kde.long_fire.to_numpy() & in_open]})
    kc = _curves_for_events(kde_ev, ispx_1m, pos_by_ts, date_key, is_long=True)
    kc.insert(0, "cell", "KdeSupportResistance_long_OPEN")
    kc.to_csv(OUT / "excursion_curves_kde.csv", index=False)
    print(f"\nKDE OPEN long curve: {len(kde_ev)} events. P(reach +10 by minute):")
    ns = kc[kc["variant"] == "no_stop"]
    print(
        ns[ns["minute"].isin([5, 10, 15, 30, 60])][
            ["minute", "mfe_median", "p_reach10_by_m"]
        ].to_string(index=False)
    )

    # Top-5 scoreboard cells (post-hoc selection OK — descriptive)
    sb = pd.read_csv(OUT / "indicator_scoreboard.csv")
    top = sb[(sb["vol_bin"] == "ALL") & (sb["trend_bin"] == "ALL") & (sb["n_events"] >= 50)].copy()
    top["score"] = top["hit_rate"] * top["reach10_pct"]
    top5 = top.sort_values("score", ascending=False).head(5)
    spy = {f: _frame("SPY", f) for f in FRAMES}
    ispx_fr = {f: _frame("I:SPX", f) for f in FRAMES}
    ft = augment_daily_squeeze(build_frame_triggers(spy), spy)
    passers = top5[["frame", "indicator", "direction", "window", "hold_min"]].assign(family="I")
    ev = build_confluence_events(passers, spy, ispx_fr, ft)
    parts = []
    for (ind, direction), grp in ev.groupby(["indicator", "direction"], sort=False):
        c = _curves_for_events(grp, ispx_1m, pos_by_ts, date_key, is_long=(direction == "long"))
        if not c.empty:
            c.insert(0, "cell", f"{ind}_{direction}")
            parts.append(c)
    if parts:
        pd.concat(parts, ignore_index=True).to_csv(OUT / "excursion_curves_top5.csv", index=False)
    print(
        f"\nTop-5 cells curves written. Cells: {list(top5['indicator'] + ' ' + top5['direction'])}"
    )

    # Structure translation
    from optionsr.sims.zero_dte_study.structure_pnl import summarize, translate

    per = translate(ispx_1m)
    per.to_csv(OUT / "structure_translation.csv", index=False)
    summ = summarize(per)
    summ.to_csv(OUT / "structure_translation_summary.csv", index=False)
    print(f"\nStructure translation ({per['date'].nunique()} cached dates). Median +10-pt P&L:")
    print(
        summ[
            [
                "structure",
                "pnl_10_crossed",
                "pnl_10_patient",
                "pnl_60_crossed",
                "theta_60",
                "breakeven_move_crossed",
            ]
        ]
        .round(2)
        .to_string(index=False)
    )


if __name__ == "__main__":
    main()
