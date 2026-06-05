"""Driver for the 0DTE indicator scoreboard (visual-trading package, DESCRIPTIVE).

Loads SPY frames (signals) + label-aligned I:SPX frames (excursion spot), builds the
pre-declared regime model from I:SPX daily bars, and writes the full per-cell x regime
CSV + the plain-language ranked markdown. NOT a thesis study — no manifest bump, no
predictive claims; the honest header is embedded in both outputs.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/run_scoreboard.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from optionsr.data.intraday import load_intraday
from optionsr.sims.zero_dte_study.confluence import (
    FRAME_MIN,
    FRAMES,
    build_frame_triggers,
    resample_ohlcv_1m,
    to_indexed,
)
from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday
from optionsr.sims.zero_dte_study.scoreboard import (
    augment_daily_squeeze,
    build_scoreboard,
    render_markdown,
)

OUT_CSV = Path("optionsr_logs/zero_dte_study/indicator_scoreboard.csv")
OUT_MD = Path("docs/zero_dte/INDICATOR_SCOREBOARD.md")
START, END = "2024-06-03", "2026-06-04"  # discovery window (descriptive, NOT validated)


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


def main() -> None:
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)

    spy = {f: _frame("SPY", f) for f in FRAMES}
    ispx = {f: _frame("I:SPX", f) for f in FRAMES}
    for f in FRAMES:
        print(f"SPY {f}: {len(spy[f])} bars | I:SPX {f}: {len(ispx[f])} bars")

    ispx_1m = load_intraday("I:SPX", "1m", source="auto", rth_only=True)
    daily = daily_from_intraday(
        ispx_1m[(ispx_1m["timestamp"] >= START) & (ispx_1m["timestamp"] < END)]
    )
    regime = build_regime_model(daily)
    print(
        f"Regime: {len(daily)} sessions; vol cuts LOW<={regime.rv_lo_cut:.3f}<MID"
        f"<={regime.rv_hi_cut:.3f}<HIGH (as-of {regime.as_of})"
    )

    ft = augment_daily_squeeze(build_frame_triggers(spy), spy)
    sb = build_scoreboard(spy, ispx, regime, ft)
    sb.to_csv(OUT_CSV, index=False)
    OUT_MD.write_text(render_markdown(sb, regime))

    cells = sb[(sb["vol_bin"] == "ALL") & (sb["trend_bin"] == "ALL")]
    print(f"Scoreboard: {len(sb)} (cell x regime) rows; {len(cells)} base cells")
    print(f"  sufficient (n>=30) bins: {int(sb['sufficient'].sum())} / {len(sb)}")
    print(f"Wrote {OUT_CSV} and {OUT_MD}")


if __name__ == "__main__":
    main()
