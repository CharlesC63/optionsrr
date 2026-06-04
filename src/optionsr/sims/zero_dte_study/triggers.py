"""Pre-registered trigger generation for the 0DTE signal study (Tier-H).

Implements the FROZEN trigger table from
``optionsr_logs/decisions/ZERO_DTE_SIGNAL_STUDY_PREREG_2026-06-04.md`` §5: for each
of the 21 bar indicators (13 ``tos`` + 8 ``tsp``), a signed continuous ``edge``
(the path-IC ranking variable) plus boolean ``long_fire`` / ``short_fire`` event
series. Parameters are canonical defaults + the one documented intraday preset
(``SqueezeUltraParams.intraday()``) ONLY — no trigger or parameter search.

Every signal is causal (the underlying indicators are truncation-invariant); the
study computes forward returns over the hold grid against these.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

from optionsr.indicators.tos import (
    EmaFibStack,
    HiLoElite,
    HolbLohb,
    MomentumContinuation,
    MomentumReversal,
    QuantPivots,
    ReadyAimFire,
    SamCloud,
    SwingLevels,
    TenXBars,
    TrueMomentum,
    TrueMomentumScore,
)
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra, SqueezeUltraParams
from optionsr.indicators.tsp import (
    ChandeAdaptiveDonchian,
    DailyPivots,
    GannSwing,
    HarmonicPatterns,
    KdeSupportResistance,
    Maec,
    MaLines,
    Turtle,
)


@dataclass(frozen=True)
class TriggerSignals:
    """One indicator's signed edge + directional fire events, indexed like ``df``."""

    name: str
    edge: pd.Series  # signed continuous path-IC ranking variable
    long_fire: pd.Series  # bool: a long event on this bar
    short_fire: pd.Series  # bool: a short (mirror) event on this bar


# --- crossing / state-entry helpers (all causal) -----------------------------


def _f(s: pd.Series) -> pd.Series:
    return s.astype(float)


def _cross_up(s: pd.Series, thr: pd.Series | float) -> pd.Series:
    t = thr if isinstance(thr, pd.Series) else pd.Series(thr, index=s.index)
    return (s.shift(1) <= t.shift(1)) & (s > t)


def _cross_down(s: pd.Series, thr: pd.Series | float) -> pd.Series:
    t = thr if isinstance(thr, pd.Series) else pd.Series(thr, index=s.index)
    return (s.shift(1) >= t.shift(1)) & (s < t)


def _enter(s: pd.Series, val: float) -> pd.Series:
    """First bar entering exact state ``val`` (event, not persistent state)."""
    return (s == val) & (s.shift(1) != val)


def _b(s: pd.Series) -> pd.Series:
    return s.fillna(False).astype(bool)


# --- per-indicator trigger builders ------------------------------------------
# Each takes the OHLCV df (DatetimeIndex) and returns TriggerSignals.


def _squeeze(df: pd.DataFrame) -> TriggerSignals:
    r = SqueezeUltra(SqueezeUltraParams.intraday()).compute(df)
    hist, isb, sqz = r.values, r.metadata["is_bullish"], r.metadata["squeeze_type"]
    return TriggerSignals(
        "SqueezeUltra",
        _f(hist),
        _b(_cross_up(hist, 0) & (isb > 0.5) & (sqz >= 1)),
        _b(_cross_down(hist, 0) & (isb < 0.5) & (sqz >= 1)),
    )


def _raf(df: pd.DataFrame) -> TriggerSignals:
    r = ReadyAimFire().compute(df)
    fire = r.values
    return TriggerSignals("ReadyAimFire", _f(fire), _b(fire == 3), _b(fire == -3))


def _quant_pivots(df: pd.DataFrame) -> TriggerSignals:
    r = QuantPivots().compute(df)
    pos = _f(r.values)
    return TriggerSignals(
        "QuantPivots",
        pos,
        _b((pos.shift(1) < 1) & (pos >= 1)),
        _b((pos.shift(1) > -1) & (pos <= -1)),
    )


def _mom_cont(df: pd.DataFrame) -> TriggerSignals:
    r = MomentumContinuation().compute(df)
    sig = _f(r.values)
    return TriggerSignals("MomentumContinuation", sig, _b(_enter(sig, 1)), _b(_enter(sig, -1)))


def _mom_rev(df: pd.DataFrame) -> TriggerSignals:
    r = MomentumReversal().compute(df)
    sig = _f(r.values)
    return TriggerSignals("MomentumReversal", sig, _b(_enter(sig, 1)), _b(_enter(sig, -1)))


def _tenx(df: pd.DataFrame) -> TriggerSignals:
    r = TenXBars().compute(df)
    color = _f(r.values)
    adx = _f(r.metadata.get("adx", pd.Series(1.0, index=df.index)))
    return TriggerSignals("TenXBars", color * adx, _b(_enter(color, 1)), _b(_enter(color, -1)))


def _holb(df: pd.DataFrame) -> TriggerSignals:
    r = HolbLohb().compute(df)
    buy = r.metadata.get("buy_signal")
    sell = r.metadata.get("sell_signal")
    return TriggerSignals("HolbLohb", _f(r.values), _b(buy == 1), _b(sell == 1))


def _sam(df: pd.DataFrame) -> TriggerSignals:
    r = SamCloud().compute(df)
    val = _f(r.values)
    edge = _f(r.metadata.get("cloud_diff", val))
    return TriggerSignals("SamCloud", edge, _b(_enter(val, 1)), _b(_enter(val, -1)))


def _true_mom(df: pd.DataFrame) -> TriggerSignals:
    r = TrueMomentum().compute(df)
    # Primary `values` is the continuous TM oscillator; the "trend_dir crosses to
    # +/-1" events are the metadata cross_up / cross_down flags (TM over tm_signal).
    edge = _f(r.metadata["tm"]) - _f(r.metadata["tm_signal"])
    cu, cd = _f(r.metadata["cross_up"]), _f(r.metadata["cross_down"])
    return TriggerSignals("TrueMomentum", edge, _b(cu == 1), _b(cd == 1))


def _swing(df: pd.DataFrame) -> TriggerSignals:
    r = SwingLevels().compute(df)
    lo = _f(r.metadata["swing_low_confirmed"])
    hi = _f(r.metadata["swing_high_confirmed"])
    return TriggerSignals("SwingLevels", lo - hi, _b(lo == 1), _b(hi == 1))


def _tms(df: pd.DataFrame) -> TriggerSignals:
    r = TrueMomentumScore().compute(df)
    score = _f(r.values)
    return TriggerSignals(
        "TrueMomentumScore", score, _b(_cross_up(score, 0)), _b(_cross_down(score, 0))
    )


def _hilo(df: pd.DataFrame) -> TriggerSignals:
    r = HiLoElite().compute(df)
    thrust = _f(r.values)
    return TriggerSignals("HiLoElite", thrust, _b(_enter(thrust, 1)), _b(_enter(thrust, -1)))


def _ema_fib(df: pd.DataFrame) -> TriggerSignals:
    r = EmaFibStack().compute(df)
    state = _f(r.values)
    bull = r.metadata.get("bull_onset")
    bear = r.metadata.get("bear_onset")
    return TriggerSignals("EmaFibStack", state, _b(bull == 1), _b(bear == 1))


def _maec(df: pd.DataFrame) -> TriggerSignals:
    r = Maec().compute(df)
    code = _f(r.metadata["market_state_code"])
    up = _f(r.metadata.get("efficient_up", val_zero(df)))
    dn = _f(r.metadata.get("efficient_down", val_zero(df)))
    long_state = ((code == 1) | (up == 1)).astype(float)
    short_state = ((code == 2) | (dn == 1)).astype(float)
    return TriggerSignals("Maec", up - dn, _b(_enter(long_state, 1)), _b(_enter(short_state, 1)))


def _turtle(df: pd.DataFrame) -> TriggerSignals:
    r = Turtle().compute(df)
    s1 = r.metadata.get("system1_entry_signal")
    s2 = r.metadata.get("system2_entry_signal")
    chi = _f(r.metadata["chan20_hi"])
    clo = _f(r.metadata["chan20_lo"])
    edge = _f(df["close"]) - (chi + clo) / 2.0
    long_fire = (s1 == 1) | (s2 == 1)
    short_fire = _f(df["low"]) < clo.shift(1)
    return TriggerSignals("Turtle", edge, _b(long_fire), _b(short_fire))


def _kde(df: pd.DataFrame) -> TriggerSignals:
    r = KdeSupportResistance().compute(df)
    ds = _f(r.metadata["dist_to_nearest_support"])
    dr = _f(r.metadata["dist_to_nearest_resistance"])
    ss = _f(r.metadata.get("s1_strength", val_zero(df)))
    rs = _f(r.metadata.get("r1_strength", val_zero(df)))
    close = _f(df["close"])
    tol = 0.0005 * close
    return TriggerSignals(
        "KdeSupportResistance",
        (dr - ds),
        _b((ds <= tol) & (ss >= 0.5)),
        _b((dr <= tol) & (rs >= 0.5)),
    )


def _gann(df: pd.DataFrame) -> TriggerSignals:
    r = GannSwing().compute(df)
    up = r.metadata.get("swing_turn_up")
    dn = r.metadata.get("swing_turn_down")
    edge = _f(r.metadata.get("swing_direction", val_zero(df)))
    return TriggerSignals("GannSwing", edge, _b(up == 1), _b(dn == 1))


def _harmonic(df: pd.DataFrame) -> TriggerSignals:
    r = HarmonicPatterns().compute(df)
    code = _f(r.values)
    pdir = _f(r.metadata["pattern_dir"])
    new = (code != code.shift(1)) & (code > 0)
    return TriggerSignals("HarmonicPatterns", pdir, _b(new & (pdir == 1)), _b(new & (pdir == -1)))


def _chande(df: pd.DataFrame) -> TriggerSignals:
    r = ChandeAdaptiveDonchian().compute(df)
    mid = _f(r.values)
    up = _f(r.metadata["upper_channel"])
    lo = _f(r.metadata["lower_channel"])
    width = (up - lo).replace(0.0, np.nan)
    edge = (_f(df["close"]) - mid) / width
    cu = r.metadata.get("chad_up")
    cd = r.metadata.get("chad_down")
    return TriggerSignals("ChandeAdaptiveDonchian", edge, _b(cu == 1), _b(cd == 1))


def _ma_lines(df: pd.DataFrame) -> TriggerSignals:
    r = MaLines().compute(df)
    state = _f(r.values)
    lt = r.metadata.get("long_trigger")
    et = r.metadata.get("exit_trigger")
    return TriggerSignals("MaLines", state, _b(_enter(_f(lt), 1)), _b(_enter(_f(et), 1)))


def _daily_pivots(df: pd.DataFrame) -> TriggerSignals:
    r = DailyPivots().compute(df)
    piv = _f(r.values)
    s1 = _f(r.metadata["s1"])
    r1 = _f(r.metadata["r1"])
    close = _f(df["close"])
    return TriggerSignals(
        "DailyPivots", close - piv, _b(_cross_up(close, s1)), _b(_cross_down(close, r1))
    )


def val_zero(df: pd.DataFrame) -> pd.Series:
    return pd.Series(0.0, index=df.index)


# Registry in the pre-registration's table order (1..21).
TRIGGER_BUILDERS: tuple[Callable[[pd.DataFrame], TriggerSignals], ...] = (
    _squeeze,
    _raf,
    _quant_pivots,
    _mom_cont,
    _mom_rev,
    _tenx,
    _holb,
    _sam,
    _true_mom,
    _swing,
    _tms,
    _hilo,
    _ema_fib,
    _maec,
    _turtle,
    _kde,
    _gann,
    _harmonic,
    _chande,
    _ma_lines,
    _daily_pivots,
)


def build_all_triggers(df: pd.DataFrame) -> dict[str, TriggerSignals]:
    """Compute all 21 pre-registered triggers on an OHLCV ``df`` (DatetimeIndex)."""
    out: dict[str, TriggerSignals] = {}
    for builder in TRIGGER_BUILDERS:
        sig = builder(df)
        out[sig.name] = sig
    return out
