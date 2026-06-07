"""Reproducible driver for the SPY-signal confluence 0DTE study (Tier-H).

Runs the second 0DTE campaign end-to-end from on-disk data (SPY + I:SPX minute bars
via ``load_intraday`` + cached ORATS prior-EOD smiles), writes the Stage-A (320-cell)
and Stage-B result tables + the delta-1 informational table to
``optionsr_logs/zero_dte_study/``, appends Stage-B FAILs to ``data/cemetery.parquet``,
and prints the SURVIVORS/FAILS verdict. Deterministic; no grid widening. Design is
FROZEN by ``optionsr_logs/decisions/ZERO_DTE_CONFLUENCE_STUDY_PREREG_2026-06-05.md``
(committed before this engine — the audit anchor).

5m is the native Massive store; 3m/15m are resampled from the 1m store per the
pinned rule. Signals + forward returns are on SPY; Stage-B prices SPXW structures at
the I:SPX spot (same timestamp) + the frozen prior-EOD ORATS smile + the
spread-crossing cost model. Options = ORATS only; ``ORATS_BASE_URL`` untouched.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_confluence_study.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_costs import calibrate_cost_model
from optionsr.sims.zero_dte_study.confluence import (
    FRAME_MIN,
    FRAMES,
    build_confluence_events,
    build_frame_triggers,
    delta1_table,
    ispx_session_coverage_warnings,
    resample_ohlcv_1m,
    run_confluence_stage_a,
    to_indexed,
)
from optionsr.sims.zero_dte_study.stage_b import run_stage_b

OUT = Path("optionsr_logs/zero_dte_study")
CEMETERY = Path("data/cemetery.parquet")
N_STAGE_A = 320  # pre-reg §8 (C1 120 + C2 80 + M 120)


def _frame(ticker: str, frame: str) -> pd.DataFrame:
    """RTH OHLCV frame for ``ticker`` at ``frame`` — native 5m, resampled 3m/15m."""
    if frame == "5m":
        raw = load_intraday(ticker, "5m", source="auto", rth_only=True)
    else:
        one_min = load_intraday(ticker, "1m", source="auto", rth_only=True)
        raw = resample_ohlcv_1m(one_min, FRAME_MIN[frame])
    return to_indexed(raw)


def _resampler_crosscheck(ticker: str) -> None:
    """Sanity: resampled-1m->5m vs native-5m on OHLCV+volume (reported, not a gate)."""
    native = to_indexed(load_intraday(ticker, "5m", source="auto", rth_only=True))
    resamp = to_indexed(resample_ohlcv_1m(load_intraday(ticker, "1m", source="auto"), 5))
    common = native.index.intersection(resamp.index)
    if len(common) == 0:
        print(f"  [{ticker}] 5m cross-check: no overlapping labels")
        return
    a, b = native.loc[common], resamp.loc[common]
    cov = len(common) / len(native)
    dc = float(np.nanmax(np.abs(a["close"].to_numpy() - b["close"].to_numpy())))
    print(
        f"  [{ticker}] 5m cross-check: {len(common)} common labels "
        f"({cov:.1%} of native), max|Δclose|={dc:.4f}"
    )


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # LOCK-027 / Task-1.4 loader assertion: flag sessions where SPY has a full 1m
    # RTH count but I:SPX/1m is starved (the corrupt-session signature) BEFORE any
    # resampled frame can silently ffill prior-session spot.
    spy_1m = load_intraday("SPY", "1m", source="auto", rth_only=True)
    ispx_1m = load_intraday("I:SPX", "1m", source="auto", rth_only=True)
    offenders = ispx_session_coverage_warnings(spy_1m, ispx_1m)
    if offenders:
        print(f"⚠ I:SPX coverage-starved sessions (staleness guard will skip): {offenders}")

    spy = {f: _frame("SPY", f) for f in FRAMES}
    ispx = {f: _frame("I:SPX", f) for f in FRAMES}
    for f in FRAMES:
        print(f"SPY {f}: {len(spy[f])} RTH bars [{spy[f].index[0]} -> {spy[f].index[-1]}]")
    print("Resampler cross-check (resampled-1m->5m vs native-5m):")
    _resampler_crosscheck("SPY")
    _resampler_crosscheck("I:SPX")

    ft = build_frame_triggers(spy)
    # MomentumContinuation event-count smoke (study 1 found 0 on I:SPX; SPY has volume).
    for f in FRAMES:
        mc = ft.trig[f]["MomentumContinuation"]
        print(
            f"  MomentumContinuation {f}: long_fires={int(mc.long_fire.sum())} "
            f"short_fires={int(mc.short_fire.sum())}"
        )

    stage_a = run_confluence_stage_a(spy, ft)
    stage_a.to_csv(OUT / "confluence_stage_a_results.csv", index=False)
    passers = stage_a[stage_a["passed"]].copy()
    n_passers = len(passers)
    n_study2 = N_STAGE_A + 2 * n_passers
    assert len(stage_a) == N_STAGE_A, f"expected {N_STAGE_A} cells, got {len(stage_a)}"
    print(f"Stage-A: {len(stage_a)} cells, {n_passers} passers -> N_study2={n_study2}")
    if n_passers:
        print(
            passers[
                [
                    "family",
                    "frame",
                    "direction",
                    "window",
                    "hold_min",
                    "n_events",
                    "hit_rate",
                    "path_ic",
                    "binom_p",
                ]
            ].to_string(index=False)
        )

    if n_passers == 0:
        print("VERDICT: FAIL at Stage-A (0 passers). No Stage-B.")
        print("(MomentumContinuation verdict + confluence verdict = Stage-A FAIL; see records.)")
        return

    # Stage-B: SPY-timed events, I:SPX spot, frozen smile + spread-crossing cost.
    events = build_confluence_events(passers, spy, ispx, ft)
    print(
        f"Stage-B events: {len(events)} across {events['indicator'].nunique()} passers "
        f"(skipped {events.attrs.get('n_skipped_stale', 0)} stale-I:SPX, excluded "
        f"{events.attrs.get('n_excluded_power_lastbar', 0)} POWER last-bar; LOCK-027)"
    )

    chain = pd.read_parquet(sorted(Path("data/capture/zero_dte/chain").glob("date=*.parquet"))[0])
    spot = float(
        pd.read_parquet(sorted(Path("data/capture/zero_dte/spot").glob("date=*.parquet"))[0])[
            "spot"
        ]
        .dropna()
        .iloc[0]
    )
    cost = calibrate_cost_model(chain, spot)

    stage_b = run_stage_b(events, events, n_study=n_study2, cost=cost)
    stage_b.to_csv(OUT / "confluence_stage_b_results.csv", index=False)

    d1 = delta1_table(events)
    d1.to_csv(OUT / "confluence_delta1.csv", index=False)
    print("Delta-1 (informational — SPY underlying net of 1-tick round-trip):")
    print(d1.to_string(index=False))

    _append_cemetery(stage_b, n_study2)

    n_adv = int(stage_b["advanced"].sum())
    print(f"Stage-B: {len(stage_b)} cells, {n_adv} advancers")
    print(
        stage_b[
            [
                "indicator",
                "direction",
                "hold_min",
                "structure",
                "n_events",
                "net_sharpe",
                "dsr",
                "advanced",
            ]
        ].to_string(index=False)
    )
    print(
        f"VERDICT: {'SURVIVORS=' + str(n_adv) if n_adv else 'FAIL at Stage-B (0 advancers at honest N_study2)'}"
    )


def _append_cemetery(stage_b: pd.DataFrame, n_study2: int) -> None:
    if not CEMETERY.is_file():
        return
    cem = pd.read_parquet(CEMETERY)
    now = dt.datetime.now(dt.UTC).isoformat()
    reason = f"0DTE confluence study Stage-B FAIL: gate not cleared at N_study2={n_study2}"
    new = []
    # LOCK-027 §2: only FAIL cells are cemeteried; UNDERPOWERED cells are reported,
    # never buried (they may accrue events via paper/forward capture).
    failed = (
        stage_b[stage_b["verdict"] == "FAIL"]
        if "verdict" in stage_b.columns
        else stage_b[~stage_b["advanced"]]
    )
    for _, c in failed.iterrows():
        sid = f"0dte_conf_{c['indicator']}_{c['direction']}_{c['window']}_{c['hold_min']}_{c['structure']}"
        new.append(
            {
                "trace_id": sid,
                "schema_version": "1",
                "emitted_at": now,
                "signal_id": sid,
                "sleeve_id": "_0DTE",
                "retirement_date": "2026-06-05",
                "retirement_reason": reason,
                "moratorium_until_date": "",
                "triggering_detector": "run_confluence_study.py",
                "s3_certificate_path": "",
                "final_sharpe_252d": float(c["net_sharpe"]),
                "total_live_trades": int(c["n_events"]),
                "total_pnl": float(c["mean_pnl"] * c["n_events"])
                if np.isfinite(c["mean_pnl"])
                else 0.0,
                "final_kelly_tier": "0",
            }
        )
    if new:
        pd.concat([cem, pd.DataFrame(new)], ignore_index=True).to_parquet(CEMETERY, index=False)


if __name__ == "__main__":
    main()
