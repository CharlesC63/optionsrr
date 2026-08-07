"""Truncation invariance over the COMPOSED system_score (squeeze_anticipation).

The indicator layer is truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the squeeze_anticipation COMPOSITION (the operator's SESSION-26 addendum
40/40a taught conjunction — anticipation entry INSIDE compression: squeeze
dots ON, histogram momentum ADVERSE to the trade direction, regime read
aligned via the encoded daily EMA-stack leg, and the RAF-ready+buy-arrow /
HiLoElite-arrow entry permission ALREADY PRESENT — plus every
confirmation-feature column, incl. the forward-filled ``raf_arrow_dir`` /
``hilo_arrow_dir`` carried arrow state and the ``bars_since_*`` counters) to
the same bar, per the convention PR-SYS-SQUEEZE-043 established: the value
at bar ``t`` must not change when future bars are appended. Includes the
planted-look-ahead self-test (a green probe must be proven non-vacuous).

Harness mirrors the layer suites (same tolerance; comparison is positional
because score frames are RangeIndex'd with a ``trade_date`` column, and
truncation preserves the prefix). The frame is DETERMINISTIC — an uptrend
into a tight bull consolidation (squeeze forms, histogram decays while the
stack stays bull, RAF buy-side ready + buy arrows on the wobble turn-ups ->
LONG anticipation bars), a breakout (squeeze releases -> the anticipation
window CLOSES, discrimination (a) live in-fixture), a downtrend into a tight
bear consolidation (the -1 mirror), a breakdown, and a drift-out — and the
cut points land ON both composite trigger polarities so the trigger is
checked at bars where it is non-zero.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H2.squeeze_anticipation.features import (
    FEATURE_COLUMNS,
    compute_features,
)
from optionsr.sleeves.H2.squeeze_anticipation.primary_model import compose_score

N = 900
# Pinned empirically against the deterministic fixture below (the tenx
# freeze-the-anatomy convention): cuts land ON a +1 anticipation bar, ON a
# -1 mirror bar, inside the released/trending stretches (score 0), and at
# the right edge.
CUTS = (173, 236, 502, 610, 899)
TOL = 1e-6


def _deterministic_ohlcv(n: int = N) -> pd.DataFrame:
    """Uptrend, bull coil, breakout, downtrend, bear coil, breakdown, drift.

    Anatomy (empirically pinned in the components suite): gentle uptrend
    0..149 builds the bull EMA stack and a positive histogram; tight bull
    consolidation 150..229 (slow +0.05%/day drift, ±0.3% wobble on real
    0.6% bar ranges) forms the squeeze while the histogram decays and the
    RAF buy-side ready/arrow machinery fires on the wobble turn-ups — the
    LONG anticipation bars live here; breakout rally 230..329 releases the
    squeeze (the anticipation window closes); decline 330..479 builds the
    bear stack; tight bear consolidation 480..559 mirrors the coil (histogram
    recovers upward = adverse-to-short, RAF sell-side ready/arrows) — the
    SHORT anticipation bars live here; breakdown 560..659; drift out.
    """
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    add(100.0, 1e6)
    for _ in range(149):  # 1..149 gentle uptrend (bull stack, histogram > 0)
        add(closes[-1] * 1.004, 1e6)
    level = closes[-1]
    for i in range(80):  # 150..229 tight bull coil (squeeze on, histogram decays)
        add(level * (1 + 0.0005 * i / 80) * (1 + 0.003 * np.sin(i / 4.0)), 1e6)
    for _ in range(100):  # 230..329 breakout rally (squeeze releases)
        add(closes[-1] * 1.012, 3e6)
    for _ in range(150):  # 330..479 decline (bear stack forms)
        add(closes[-1] * 0.995, 1e6)
    level = closes[-1]
    for i in range(80):  # 480..559 tight bear coil (the -1 mirror window)
        add(level * (1 - 0.0005 * i / 80) * (1 - 0.003 * np.sin(i / 4.0)), 1e6)
    for _ in range(100):  # 560..659 breakdown (squeeze releases downward)
        add(closes[-1] * 0.99, 3e6)
    while len(closes) < n:  # 660.. drift out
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
        f"squeeze_anticipation composition has LOOK-AHEAD column(s): {offenders}. "
        "A causal score's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_is_not_vacuous() -> None:
    """The deterministic frame exercises real states at and around the cuts."""
    full = _score_subparts(_BARS)
    score = full["system_score"]
    assert all(not pd.isna(score.iloc[t]) for t in CUTS)
    assert float(score.std()) > 0.0  # not a constant series
    # Cut points land ON composite trigger days of BOTH polarities — the
    # trigger is probed where its value is non-zero (a cut set that only
    # ever sees score 0 would probe the trigger vacuously) — and the frame
    # spends time at zero too.
    assert score.iloc[173] == 1.0
    assert score.iloc[502] == -1.0
    assert (score == 0.0).any()
    # ANTICIPATION vs FIRE, live in-fixture (discrimination (a) of the
    # components oracle): the breakout releases the squeeze — the release
    # bar carries squeeze_released == 1 with squeeze_on == 0, and no bar of
    # the released/trending stretch scores +1/-1 (dots OFF closes the
    # anticipation window even while the stack/permission stay green).
    released = full["squeeze_released"].to_numpy() == 1.0
    assert released.any()
    assert (full["squeeze_on"].to_numpy()[released] == 0.0).all()
    assert (score.to_numpy()[released] == 0.0).all()
    # The trigger legs are all live in both states somewhere in the frame.
    for col in (
        "squeeze_on",
        "hist_falling",
        "hist_rising",
        "regime_bull",
        "regime_bear",
        "raf_ready_buy",
        "raf_ready_sell",
    ):
        assert set(np.unique(full[col].dropna())) == {0.0, 1.0}, col
    # Carried arrow state reaches both directions; raw arrows fire both ways.
    assert set(np.unique(full["raf_arrow_dir"].dropna())) == {-1.0, 1.0}
    assert set(np.unique(full["hilo_arrow_dir"].dropna())) == {-1.0, 1.0}
    assert set(np.unique(full["raf_arrow"])) == {-1.0, 0.0, 1.0}
    assert set(np.unique(full["hilo_arrow"])) == {-1.0, 0.0, 1.0}
    # The confirmation surface is live: the squeeze ladder moves, the
    # histogram is signed both ways, the stack state reaches both regimes,
    # and the bars_since counters carry NaN before the first arrow then 0.0
    # on arrow bars.
    assert float(full["squeeze_type"].max()) >= 1.0
    assert float(full["histogram"].dropna().max()) > 0.0
    assert float(full["histogram"].dropna().min()) < 0.0
    assert set(np.unique(full["ema_stack_state"])) == {-1.0, 0.0, 1.0}
    first_raf_arrow = int(np.flatnonzero(full["raf_arrow"].to_numpy() != 0.0)[0])
    assert full["bars_since_raf_arrow"].iloc[:first_raf_arrow].isna().all()
    assert full["bars_since_raf_arrow"].iloc[first_raf_arrow] == 0.0
    first_hilo_arrow = int(np.flatnonzero(full["hilo_arrow"].to_numpy() != 0.0)[0])
    assert full["bars_since_hilo_arrow"].iloc[:first_hilo_arrow].isna().all()
    assert full["bars_since_hilo_arrow"].iloc[first_hilo_arrow] == 0.0


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        subparts = _score_subparts(bars)
        # Plant on the dense, non-constant histogram rather than the sparse
        # system_score so the centered/forward probes have values to leak.
        dense = subparts["histogram"]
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
    assert verdict["causal_dense"] is False, "causal histogram wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
