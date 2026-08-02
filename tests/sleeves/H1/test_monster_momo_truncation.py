"""Truncation invariance over the COMPOSED system_score (monster_momo encoding).

The indicator layer is truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the Monster-MOMO COMPOSITION (the operative daily BuyScan indicator
function plus every confirmation-feature column, incl. the forward-filled
``bars_since_mc_buy`` recency counter) to the same bar, per the convention
PR-SYS-SQUEEZE-043 established: the value at bar ``t`` must not change when
future bars are appended. Includes the planted-look-ahead self-test (a green
probe must be proven non-vacuous).

Harness mirrors the layer suites (same N / tolerance; comparison is
positional because score frames are RangeIndex'd with a ``trade_date``
column, and truncation preserves the prefix). The frame is DETERMINISTIC —
decline to a clear swing low, rise to a clear swing high, pullback into the
50-61.8% pocket, then two volume-spiked thrust episodes that fire the daily
scan — and the cut points are the layer cuts (400/560/720/899) PLUS the
first pocket-membership bar (469); cuts 560 and 720 land ON fired scan days
so the trigger is checked at bars where it is non-zero.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H1.monster_momo.features import FEATURE_COLUMNS, compute_features
from optionsr.sleeves.H1.monster_momo.primary_model import compose_score

N = 900
CUTS = (400, 469, 560, 720, 899)
TOL = 1e-6


def _deterministic_ohlcv(n: int = N) -> pd.DataFrame:
    """Decline/low, rise/high, pocket pullback + hold, two thrusts, drift.

    Anatomy (empirically pinned in the components suite): swing-low trough
    at bar 169 (~90.4), swing-high top at bar 369 (~140.2), pullback +
    hold near the 50-61.8% pocket, whose membership latches from bar 469
    (the SwingLevels(100,100) confirmation of the top); volume-spiked
    thrusts at 560-567 and 720-727 fire the daily scan.
    """
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    for i in range(170):  # 0..169 decline 130 -> ~90 (the swing low)
        add(130.0 * (0.99785**i), 1e6)
    for _ in range(200):  # 170..369 rise to ~140 (the swing high)
        add(closes[-1] * 1.0022, 1e6)
    for _ in range(40):  # 370..409 pullback toward the pocket
        add(closes[-1] * 0.9945, 1e6)
    level = closes[-1]
    for i in range(150):  # 410..559 hold near the pocket level
        add(level * (1 + 0.001 * np.sin(i / 9.0)), 1e6)
    for _ in range(8):  # 560..567 thrust 1 (scan fires; 3x volume)
        add(closes[-1] * 1.02, 3e6)
    level = closes[-1]
    for i in range(152):  # 568..719 plateau
        add(level * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
    for _ in range(8):  # 720..727 thrust 2
        add(closes[-1] * 1.02, 3e6)
    while len(closes) < n:  # drift out
        add(closes[-1] * 1.0005, 1e6)

    close = np.array(closes[:n])
    vol = np.array(vols[:n])
    idx = pd.date_range("2021-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": close * 1.003,
            "low": close * 0.997,
            "close": close,
            "volume": vol,
        }
    )


_BARS = _deterministic_ohlcv()


def _score_subparts(bars: pd.DataFrame) -> dict[str, pd.Series]:
    feats = compute_features(bars)
    out = {col: feats[col].astype(float) for col in FEATURE_COLUMNS}
    out["system_score"] = compose_score(feats)
    return out


def _max_truncation_delta(name: str, full: pd.Series) -> tuple[float, int]:
    """Max |full[t] - truncated[t]| over the cut points (positional compare)."""
    max_abs, n_cmp = 0.0, 0
    for t in CUTS:
        truncated = _score_subparts(_BARS.iloc[: t + 1])[name]
        fv, tv = full.iloc[t], truncated.iloc[t]
        if pd.isna(fv) and pd.isna(tv):
            continue
        n_cmp += 1
        if pd.isna(fv) != pd.isna(tv):
            return (np.inf, n_cmp)
        max_abs = max(max_abs, abs(float(fv) - float(tv)))
    return (max_abs, n_cmp)


def test_composed_score_and_every_component_truncation_invariant() -> None:
    """The composed system_score (and each feature column) is causal."""
    full = _score_subparts(_BARS)
    offenders: list[str] = []
    for name, series in full.items():
        max_abs, n_cmp = _max_truncation_delta(name, series)
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, (
        f"monster_momo composition has LOOK-AHEAD column(s): {offenders}. "
        "A causal score's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_is_not_vacuous() -> None:
    """The deterministic frame exercises real states at and around the cuts."""
    full = _score_subparts(_BARS)
    score = full["system_score"]
    assert all(not pd.isna(score.iloc[t]) for t in CUTS)
    assert float(score.std()) > 0.0  # not a constant series
    # Two cut points land ON fired scan days — the trigger is probed where
    # its value is 1 (a cut set that only ever sees score 0 would probe the
    # trigger vacuously) — and the frame spends time at zero too.
    assert score.iloc[560] == 1.0
    assert score.iloc[720] == 1.0
    assert (score == 0.0).any()
    # The confirmation surface is live: the pocket latches at cut 469, the
    # grey state and the EMA stack flip both ways, the squeeze ladder and
    # the reversal arrows move.
    assert full["in_pocket_bull"].iloc[469] == 1.0
    assert set(np.unique(full["grey"])) == {0.0, 1.0}
    assert set(np.unique(full["ema8_above_rising"])) == {0.0, 1.0}
    assert set(np.unique(full["close_above_ema21"])) == {0.0, 1.0}
    assert float(full["squeeze_type"].max()) == 3.0
    assert set(np.unique(full["mr_signal"])) == {-1.0, 0.0, 1.0}
    # bars_since_mc_buy: NaN before the first fire, 0.0 on fire days.
    assert full["bars_since_mc_buy"].iloc[:560].isna().all()
    assert full["bars_since_mc_buy"].iloc[560] == 0.0


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        subparts = _score_subparts(bars)
        # Plant on squeeze_type (dense, non-constant) rather than the sparse
        # system_score so the centered/forward probes have values to leak.
        dense = subparts["squeeze_type"]
        return {
            "causal_score": subparts["system_score"],  # control: must NOT flag
            "causal_dense": dense,  # control: must NOT flag
            "centered_mean": dense.rolling(21, center=True, min_periods=1).mean(),
            "fullsample_z": (dense - dense.mean()) / dense.std(),
            "forward_shift": dense.shift(-3),
        }

    full = planted(_BARS)
    verdict: dict[str, bool] = {}
    for name in full:
        max_abs = 0.0
        for t in CUTS:
            fv = full[name].iloc[t]
            tv = planted(_BARS.iloc[: t + 1])[name].iloc[t]
            if pd.isna(fv) and pd.isna(tv):
                continue
            if pd.isna(fv) != pd.isna(tv):
                max_abs = np.inf
                continue
            max_abs = max(max_abs, abs(float(fv) - float(tv)))
        verdict[name] = max_abs > TOL  # True == look-ahead detected

    assert verdict["causal_score"] is False, "causal composed score wrongly flagged"
    assert verdict["causal_dense"] is False, "causal squeeze_type wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
