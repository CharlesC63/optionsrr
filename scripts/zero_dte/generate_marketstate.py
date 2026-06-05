"""Generate the OptionsRR_MarketState ThinkScript (Layer 1 — regime/macro/vol read).

A consolidated chart-header study, golden-rendered like the levels generator. It is a
DECISION AID showing UNVALIDATED context (NOT signals): trend stack + ATR-latch, vol
regime (VIX + realized-vol tercile), multi-timeframe squeeze, participation (SPY RVOL),
a summary bias line, and — the point of the suite — the ACTIVE regime bin (vol tercile
+ trend), which selects today's INDICATOR_SCOREBOARD ranking and EXIT_PLAYBOOK page.

The vol-tercile cut RV-values are baked in from the 2y I:SPX realized-vol sample with
their as-of date (the regime switches the playbook page; indicator parameters NEVER
change — the #113 lesson). Personal-use.

Usage:
    PYTHONPATH=src .venv/bin/python scripts/zero_dte/generate_marketstate.py
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path

HONEST_LABEL = (
    "UNVALIDATED context -- not signals. Regime selects the scoreboard ranking + "
    "EXIT_PLAYBOOK page; the N>=30 paper log is the only validator."
)
TOS_OUT = Path("data/tos")


def render_thinkscript(*, rv_lo_cut: float, rv_hi_cut: float, as_of: dt.date) -> str:
    """Pure renderer: the full OptionsRR_MarketState ThinkScript with the vol-tercile
    cuts (``rv_lo_cut``/``rv_hi_cut``) baked in, dated ``as_of``."""
    lo = f"{rv_lo_cut:.4f}"
    hi = f"{rv_hi_cut:.4f}"
    return f"""\
# OptionsRR_MarketState — GENERATED, do not edit by hand.
# Generated for {as_of.isoformat()} | Layer-1 Market/regime read for 0DTE.
#
# {HONEST_LABEL}
# Vol-tercile cuts from the 2y I:SPX realized-vol sample (as-of {as_of.isoformat()}):
#   LOW <= {lo} < MID <= {hi} < HIGH  (trailing-5d annualised realized vol).
# Paste into thinkorswim on a DAILY or 30m $SPX chart (see CHART_LOADOUT.md). The
# multi-TF squeeze uses secondary aggregations that must be >= the chart aggregation,
# so host this study on a 30m-or-higher $SPX chart.

declare upper;

input rvLoCut = {lo};   # LOW/MID vol tercile cut (2y I:SPX RV sample, as-of {as_of.isoformat()})
input rvHiCut = {hi};   # MID/HIGH vol tercile cut

# --- Trend: daily SMA20/50/200 stack + TrendSpark ATR-latch (Sens 0.8, WILDERS ATR 8, EMA 13)
def c = close(period = AggregationPeriod.DAY);
def hD = high(period = AggregationPeriod.DAY);
def lD = low(period = AggregationPeriod.DAY);
def sma20 = Average(c, 20);
def sma50 = Average(c, 50);
def sma200 = Average(c, 200);
def stackUp = c > sma20 and sma20 > sma50 and sma50 > sma200;
def stackDn = c < sma20 and sma20 < sma50 and sma50 < sma200;
def atrF = 0.8 * WildersAverage(TrueRange(hD, c, lD), 8);
def emaC = ExpAverage(c, 13);
rec latch = if c > emaC + atrF then 1 else if c < emaC - atrF then -1 else latch[1];
def trendUp = stackUp;
def trendDn = stackDn;
AddLabel(yes, "TREND: " + (if trendUp then "UP" else if trendDn then "DOWN" else "FLAT") +
    " (stack " + (if trendUp then "3/3" else if trendDn then "0/3" else "mixed") +
    ", latch " + (if latch > 0 then "+1" else if latch < 0 then "-1" else "0") + ")",
    (if trendUp then Color.GREEN else if trendDn then Color.RED else Color.GRAY));

# --- Vol regime: realized-vol tercile (the playbook-page metric) + VIX context
def lr = Log(c / c[1]);
def rv5 = StDev(lr, 5) * Sqrt(252);
def volBin = if rv5 <= rvLoCut then 1 else if rv5 > rvHiCut then 3 else 2;  # 1=LOW 2=MID 3=HIGH
def vix = close("VIX", period = AggregationPeriod.DAY);
def vix5 = vix - vix[5];
# VIX9D/VIX term-structure ratio is optional — uncomment if your TOS serves "VIX9D":
# def vix9d = close("VIX9D", period = AggregationPeriod.DAY); def termRatio = vix9d / vix;
AddLabel(yes, "VOL: " + (if volBin == 1 then "LOW" else if volBin == 3 then "HIGH" else "MID") +
    " rv5=" + Round(rv5, 3) + " | VIX " + Round(vix, 1) +
    " (" + (if vix5 >= 0 then "+" else "") + Round(vix5, 1) + " 5d)",
    (if volBin == 1 then Color.GREEN else if volBin == 3 then Color.RED else Color.YELLOW));

# --- Multi-TF squeeze (TTM: BB(20,2) inside Keltner(20,1.5)) across D / 4H / 60m / 30m
script sqzOn {{
    input agg = AggregationPeriod.DAY;
    def cc = close(period = agg);
    def hh = high(period = agg);
    def ll = low(period = agg);
    def basis = Average(cc, 20);
    def dev = 2.0 * StDev(cc, 20);
    def rng = 1.5 * Average(TrueRange(hh, cc, ll), 20);
    plot on = if basis + dev < basis + rng and basis - dev > basis - rng then 1 else 0;
}}
def sD = sqzOn(AggregationPeriod.DAY);
def s4 = sqzOn(AggregationPeriod.FOUR_HOURS);
def s60 = sqzOn(AggregationPeriod.HOUR);
def s30 = sqzOn(AggregationPeriod.THIRTY_MIN);
def sqzCount = sD + s4 + s60 + s30;
AddLabel(yes, "SQUEEZE D/4H/60m/30m: " +
    (if sD then "ON" else "-") + "/" + (if s4 then "ON" else "-") + "/" +
    (if s60 then "ON" else "-") + "/" + (if s30 then "ON" else "-") +
    " (" + sqzCount + "/4 coiled)",
    (if sqzCount >= 2 then Color.CYAN else Color.GRAY));

# --- Participation: SPY relative volume ($SPX has no volume; true RVOL-by-time -> exec chart)
def spyVol = volume("SPY", period = AggregationPeriod.DAY);
def rvol = spyVol / Average(spyVol, 20);
AddLabel(yes, "PARTICIP: " + Round(rvol, 2) + "x 20d SPY vol  (intraday RVOL-by-time lives on the exec chart)",
    (if rvol >= 1.2 then Color.WHITE else Color.DARK_GRAY));

# --- Summary bias line (a checklist readout, NOT a prediction)
AddLabel(yes, "BIAS: " + (if trendUp or trendDn then "trade WITH trend" else "RANGE / fade") +
    ", size " + (if volBin == 3 then "HALF (HIGH vol)" else "full"),
    Color.LIGHT_GRAY);

# --- ACTIVE regime bin = today's scoreboard ranking + EXIT_PLAYBOOK page selector
def volName = if volBin == 1 then "LOW" else if volBin == 3 then "HIGH" else "MID";
def trendName = if trendUp then "UP" else if trendDn then "DOWN" else "FLAT";
AddLabel(yes, "REGIME BIN: " + volName + "-vol / " + trendName +
    "  ->  EXIT_PLAYBOOK page: " + volName + "-vol", Color.ORANGE);

AddLabel(yes, "{HONEST_LABEL}", Color.DARK_GRAY);
"""


def generate(
    *,
    rv_lo_cut: float,
    rv_hi_cut: float,
    as_of: dt.date,
    tos_out: Path = TOS_OUT,
    write: bool = True,
) -> dict:
    text = render_thinkscript(rv_lo_cut=rv_lo_cut, rv_hi_cut=rv_hi_cut, as_of=as_of)
    path = tos_out / f"OptionsRR_MarketState_{as_of.isoformat()}.ts"
    if write:
        tos_out.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return {"path": path, "text": text}


def main() -> None:
    import pandas as pd

    from optionsr.data.intraday import load_intraday
    from optionsr.sims.zero_dte_study.regime import build_regime_model, daily_from_intraday

    ispx = load_intraday("I:SPX", "1m", source="auto", rth_only=True)
    ispx = ispx[(ispx["timestamp"] >= "2024-06-03") & (ispx["timestamp"] < "2026-06-04")]
    regime = build_regime_model(daily_from_intraday(ispx))
    as_of = dt.date.fromisoformat(regime.as_of) if regime.as_of else dt.date.today()
    res = generate(rv_lo_cut=regime.rv_lo_cut, rv_hi_cut=regime.rv_hi_cut, as_of=as_of)
    print(
        f"Wrote {res['path']} (vol cuts {regime.rv_lo_cut:.4f}/{regime.rv_hi_cut:.4f}, as-of {as_of})"
    )
    _ = pd  # imported for the regime build path only


if __name__ == "__main__":
    main()
