"""Indicator scoreboard for the 0DTE visual-trading package (DESCRIPTIVE only).

NOT a thesis study, NO predictive claims. For every canonical indicator x frame x
window x hold x direction x PRE-DECLARED regime bin, reports operator-centric
descriptive stats: ``n_events``, directional ``hit_rate``, intra-hold I:SPX
``mfe``/``mae`` (median + tail, SPX points), ``reach10_pct`` (share reaching >= +10
SPX pts favorable within the hold), and an informational net-of-1-tick delta-1
mean/Sharpe. Reuses the study-2 engine verbatim (``build_confluence_events`` with the
generic single-indicator family ``I``).

Settings probe (bounded, NOT a search): the frame (3/5/15m) is the main setting; the
only other probe is ``SqueezeUltra`` intraday(length 13, the engine default) vs
daily(length 21), reported as the extra pseudo-indicator ``SqueezeUltra_daily``.

Regime rule (#113 lesson): regimes drive SELECTION + exit SCALING, never per-regime
parameter re-fitting. Bins with ``n < 30`` are reported INSUFFICIENT, never filled.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from optionsr.indicators.tos import SqueezeUltra, SqueezeUltraParams
from optionsr.sims.zero_dte_study.confluence import (
    FRAMES,
    FrameTriggers,
    build_confluence_events,
)
from optionsr.sims.zero_dte_study.regime import RegimeModel
from optionsr.sims.zero_dte_study.stage_a import WINDOWS
from optionsr.sims.zero_dte_study.triggers import (
    TriggerSignals,
    _b,
    _cross_down,
    _cross_up,
    _f,
)

CANONICAL_21: tuple[str, ...] = (
    "SqueezeUltra",
    "ReadyAimFire",
    "QuantPivots",
    "MomentumContinuation",
    "MomentumReversal",
    "TenXBars",
    "HolbLohb",
    "SamCloud",
    "TrueMomentum",
    "SwingLevels",
    "TrueMomentumScore",
    "HiLoElite",
    "EmaFibStack",
    "Maec",
    "Turtle",
    "KdeSupportResistance",
    "GannSwing",
    "HarmonicPatterns",
    "ChandeAdaptiveDonchian",
    "MaLines",
    "DailyPivots",
)
SQUEEZE_DAILY = "SqueezeUltra_daily"  # settings-probe variant (length 21 vs intraday 13)
HOLDS: tuple[int, ...] = (5, 10, 15, 30, 60)
DIRECTIONS: tuple[str, ...] = ("long", "short")
MIN_N = 30  # per (cell x regime bin); below this the bin is INSUFFICIENT
REACH_PTS = 10.0  # the operator's +10 SPX-point favorable target

HONEST_HEADER = (
    "Descriptive rankings on 2024-06->2026-06 data. NOT validated edges -- the #113 "
    "OOS trial showed in-window rankings can vanish out-of-sample (61.6%->50.4%). The "
    "one validated entry remains KDE-support-touch at the OPEN (#110). The N>=30 paper "
    "protocol is the only validator."
)


def _daily_squeeze(df: pd.DataFrame) -> TriggerSignals:
    """SqueezeUltra with DAILY params (length 21) — the settings-probe alternate to the
    engine's intraday(13). Mirrors ``triggers._squeeze`` exactly but for daily params."""
    r = SqueezeUltra(SqueezeUltraParams()).compute(df)
    hist, isb, sqz = r.values, r.metadata["is_bullish"], r.metadata["squeeze_type"]
    return TriggerSignals(
        SQUEEZE_DAILY,
        _f(hist),
        _b(_cross_up(hist, 0) & (isb > 0.5) & (sqz >= 1)),
        _b(_cross_down(hist, 0) & (isb < 0.5) & (sqz >= 1)),
    )


def augment_daily_squeeze(ft: FrameTriggers, frames: dict[str, pd.DataFrame]) -> FrameTriggers:
    """Inject the daily-squeeze settings-probe variant into each frame's trigger dict."""
    for f in frames:
        ft.trig[f][SQUEEZE_DAILY] = _daily_squeeze(frames[f])
    return ft


def scoreboard_passers(indicators: tuple[str, ...]) -> pd.DataFrame:
    """The full passer grid: indicators x frame x direction x window x hold (family I)."""
    return pd.DataFrame(
        [
            {
                "family": "I",
                "frame": f,
                "indicator": ind,
                "direction": d,
                "window": w,
                "hold_min": h,
            }
            for f in FRAMES
            for ind in indicators
            for d in DIRECTIONS
            for w in WINDOWS
            for h in HOLDS
        ]
    )


def attach_regime(events: pd.DataFrame, regime: RegimeModel) -> pd.DataFrame:
    """Add ``vol_bin``/``trend_bin`` (per entry session) + derived per-event metrics, and
    split the frame-qualified ``indicator`` ('Name@5m') into ``indicator`` + ``frame``."""
    out = events.copy()
    if "frame" not in out.columns:
        qual = out["indicator"].str.rsplit("@", n=1, expand=True)
        out["indicator"] = qual[0]
        out["frame"] = qual[1]
    bins = regime.assign(out["expiry"].to_numpy())
    out["vol_bin"] = bins["vol_bin"].to_numpy()
    out["trend_bin"] = bins["trend_bin"].to_numpy()
    sign = np.where(out["is_long"].to_numpy(dtype=bool), 1.0, -1.0)
    # Directional hit = sign of the I:SPX move to the HOLD-EXPIRY bar (pure direction,
    # no level-invalidation stop — comparable to study-1/2; the stop's effect on
    # realized P&L is the delta-1 column + Task-2.2 stop-interaction analysis).
    expiry_spot = out.get("spot_at_expiry", out["exit_spot"]).to_numpy()
    out["dir_ret_ispx"] = sign * (expiry_spot - out["entry_spot"].to_numpy())
    se = out["spy_entry"].to_numpy(dtype=float)
    out["d1_net"] = sign * (out["spy_exit"].to_numpy() - se) / se - 0.02 / se
    return out


def _agg_cell(sub: pd.DataFrame) -> dict:
    n = len(sub)
    mfe = sub["mfe"].to_numpy(dtype=float)
    mae = sub["mae"].to_numpy(dtype=float)
    d1 = sub["d1_net"].to_numpy(dtype=float)
    d1 = d1[np.isfinite(d1)]
    d1_mean = float(d1.mean()) if d1.size else float("nan")
    d1_std = float(d1.std(ddof=1)) if d1.size > 1 else float("nan")
    d1_sharpe = (
        (d1_mean / d1_std * math.sqrt(252.0)) if (d1.size > 1 and d1_std > 0) else float("nan")
    )
    return {
        "n_events": n,
        "hit_rate": float(np.mean(sub["dir_ret_ispx"].to_numpy() > 0)) if n else float("nan"),
        "reach10_pct": float(np.mean(sub["reach10"].to_numpy(dtype=bool))) if n else float("nan"),
        "mfe_median": float(np.median(mfe)) if n else float("nan"),
        "mfe_p75": float(np.percentile(mfe, 75)) if n else float("nan"),
        "mae_median": float(np.median(mae)) if n else float("nan"),
        "mae_p25": float(np.percentile(mae, 25)) if n else float("nan"),  # deeper-drawdown tail
        "d1_mean_net": d1_mean,
        "d1_net_sharpe": d1_sharpe,
        "sufficient": bool(n >= MIN_N),
    }


def aggregate(events: pd.DataFrame) -> pd.DataFrame:
    """One row per (cell x regime selector). Regime selectors: ALL/ALL, each vol tercile
    (trend=ALL), and each (vol x trend) secondary cell. Empty bins are skipped; bins
    with n<MIN_N are flagged ``sufficient=False`` (INSUFFICIENT)."""
    keys = ["indicator", "frame", "direction", "window", "hold_min"]
    rows: list[dict] = []
    for ckey, cg in events.groupby(keys, sort=False):
        base = dict(zip(keys, ckey, strict=True))
        selectors: list[tuple[str, str, pd.DataFrame]] = [("ALL", "ALL", cg)]
        for vb in ("LOW", "MID", "HIGH"):
            vsub = cg[cg["vol_bin"] == vb]
            selectors.append((vb, "ALL", vsub))
            for tb in ("UP", "DOWN", "FLAT"):
                selectors.append((vb, tb, vsub[vsub["trend_bin"] == tb]))
        for vb, tb, sub in selectors:
            if len(sub) == 0:
                continue
            rows.append({**base, "vol_bin": vb, "trend_bin": tb, **_agg_cell(sub)})
    return pd.DataFrame(rows)


def build_scoreboard(
    spy_frames: dict[str, pd.DataFrame],
    ispx_frames: dict[str, pd.DataFrame],
    regime: RegimeModel,
    ft: FrameTriggers,
) -> pd.DataFrame:
    """Run the full scoreboard. ``ft`` must already carry the 21 canonical triggers +
    the injected daily-squeeze variant (call ``augment_daily_squeeze`` first)."""
    indicators = (*CANONICAL_21, SQUEEZE_DAILY)
    passers = scoreboard_passers(indicators)
    events = build_confluence_events(passers, spy_frames, ispx_frames, ft)
    events = attach_regime(events, regime)
    return aggregate(events)


# --- markdown rendering ------------------------------------------------------

_REGIME_VIEWS = (("ALL", 50), ("LOW", 30), ("MID", 30), ("HIGH", 30))


def _line(r: pd.Series) -> str:
    return (
        f"  - **{r['indicator']} {r['direction']}** @ {r['window']} "
        f"({int(r['hold_min'])}min hold) — {int(r['n_events'])} signals, "
        f"{r['hit_rate']:.0%} direction-right, **{r['reach10_pct']:.0%} reached +10 SPX pts**; "
        f"MFE med {r['mfe_median']:+.1f} / p75 {r['mfe_p75']:+.1f}, MAE med {r['mae_median']:+.1f} "
        f"/ p25 {r['mae_p25']:+.1f} pts; delta-1 Sharpe {r['d1_net_sharpe']:+.2f}"
    )


def render_markdown(scoreboard: pd.DataFrame, regime: RegimeModel, *, top_n: int = 12) -> str:
    """Plain-language INDICATOR_SCOREBOARD.md: ranked tables PER vol regime, grouped by
    frame, ranked by ``hit_rate * reach10_pct`` (min n>=50 overall / n>=30 per bin)."""
    sb = scoreboard.copy()
    sb["score"] = sb["hit_rate"].fillna(0) * sb["reach10_pct"].fillna(0)
    out: list[str] = [
        "# OptionsRR — Indicator Scoreboard (descriptive)",
        "",
        f"> {HONEST_HEADER}",
        "",
        f"Vol-tercile cuts (trailing-5d annualised I:SPX realized vol, as-of "
        f"{regime.as_of}): LOW <= {regime.rv_lo_cut:.3f} < MID <= {regime.rv_hi_cut:.3f} < HIGH. "
        "Trend = daily SPX SMA20/50 stack (UP/DOWN/FLAT). Ranked by hit_rate x reach10_pct. "
        "Full per-cell x (vol x trend) detail — incl. INSUFFICIENT (n<30) bins — is in "
        "`indicator_scoreboard.csv`.",
        "",
    ]
    for vb, min_overall in _REGIME_VIEWS:
        view = sb[
            (sb["vol_bin"] == vb) & (sb["trend_bin"] == "ALL") & (sb["n_events"] >= min_overall)
        ]
        label = "ALL regimes (unconditioned)" if vb == "ALL" else f"{vb}-vol regime"
        out.append(f"## {label}")
        if view.empty:
            out.append("\n_No cell meets the minimum sample in this regime._\n")
            continue
        for frame in ("3m", "5m", "15m"):
            fv = view[view["frame"] == frame].sort_values("score", ascending=False).head(top_n)
            if fv.empty:
                continue
            out.append(f"\n### {frame} chart")
            out.extend(_line(r) for _, r in fv.iterrows())
        out.append("")
    # settings probe: SqueezeUltra intraday(13) vs daily(21), unconditioned
    out.append("## Settings probe — SqueezeUltra intraday(13) vs daily(21)")
    probe = sb[
        sb["indicator"].isin(("SqueezeUltra", SQUEEZE_DAILY))
        & (sb["vol_bin"] == "ALL")
        & (sb["trend_bin"] == "ALL")
        & (sb["n_events"] >= 50)
    ].sort_values(["frame", "indicator", "window"])
    if probe.empty:
        out.append("\n_Insufficient SqueezeUltra samples for the probe._")
    else:
        out.append(
            "\n| indicator | frame | dir | window | hold | n | hit | reach10 |"
            "\n|---|---|---|---|---:|---:|---:|---:|"
        )
        out.extend(
            f"| {r['indicator']} | {r['frame']} | {r['direction']} | {r['window']} | "
            f"{int(r['hold_min'])} | {int(r['n_events'])} | {r['hit_rate']:.0%} | "
            f"{r['reach10_pct']:.0%} |"
            for _, r in probe.iterrows()
        )
    out.append(
        "\n_Settings note: this is the ONLY parameter probe (the #113 graveyard warns against "
        "threshold sweeps). If a setting looks better here, it is a hypothesis for a future "
        "pre-registered study — not a validated change._\n"
    )
    return "\n".join(out)
