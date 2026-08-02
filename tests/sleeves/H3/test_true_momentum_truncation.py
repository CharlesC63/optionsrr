"""Truncation invariance over the COMPOSED system_score (TrueMomentum encoding).

The indicator layer is truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the TrueMomentum COMPOSITION (operative bubble components — low-anchored
zones, overlapping bands, the ``cond and !cond[1]`` edge gate — plus the
edge-triggered ``system_score``) to the same bar, per the convention
PR-SYS-SQUEEZE-043 established: the value at bar ``t`` must not change when
future bars are appended. Includes the planted-look-ahead self-test (a green
probe must be proven non-vacuous).

Harness mirrors the layer suites (same N / tolerance; comparison is
positional because score frames are RangeIndex'd with a ``trade_date``
column, and truncation preserves the prefix). The frame is DETERMINISTIC —
the textbook decline/base/uptrend/consolidation anatomy repeated at scale —
and the cut points are the layer cuts (400/560/720/899: a Bull-band score,
an in-condition Max Bull continuation day, a drawdown, chop) PLUS the two
fired new-bubble edges (387, 553) so the edge trigger itself — the one
backward-looking transform in the composition — is checked at bars where it
is non-zero.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H3.true_momentum.features import FEATURE_COLUMNS, compute_features
from optionsr.sleeves.H3.true_momentum.primary_model import compose_score

N = 900
CUTS = (387, 400, 553, 560, 720, 899)
TOL = 1e-6


def _deterministic_ohlcv(n: int = N) -> pd.DataFrame:
    """Decline/base/uptrend/flat (bubble), second leg up/flat (bubble), draw, chop."""
    closes: list[float] = []
    highs: list[float] = []
    lows: list[float] = []

    def add(c: float, hi: float, lo: float) -> None:
        closes.append(c)
        highs.append(hi)
        lows.append(lo)

    for i in range(120):
        c = 130 * (0.999**i)
        add(c, c * 1.003, c * 0.997)
    base = closes[-1]
    for i in range(60):
        c = base * (1 + 0.002 * np.sin(i / 3))
        add(c, c * 1.003, c * 0.997)
    start = closes[-1]
    for i in range(200):
        c = start * (1.004**i)
        add(c, c * 1.002, c * 0.998)
    level = closes[-1]
    for _ in range(16):
        add(level, level * 1.002, level * 0.998)
    start = closes[-1]
    for i in range(150):
        c = start * (1.004**i)
        add(c, c * 1.002, c * 0.998)
    level = closes[-1]
    for _ in range(16):
        add(level, level * 1.002, level * 0.998)
    start = closes[-1]
    for i in range(100):
        c = start * (0.997**i)
        add(c, c * 1.003, c * 0.997)
    base = closes[-1]
    while len(closes) < n:
        c = base * (1 + 0.01 * np.sin(len(closes) / 5))
        add(c, c * 1.003, c * 0.997)

    close = np.array(closes[:n])
    idx = pd.date_range("2021-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": np.r_[close[0], close[:-1]],
            "high": np.array(highs[:n]),
            "low": np.array(lows[:n]),
            "close": close,
            "volume": 1e6,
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
    """The composed system_score (and each component) is causal."""
    full = _score_subparts(_BARS)
    offenders: list[str] = []
    for name, series in full.items():
        max_abs, n_cmp = _max_truncation_delta(name, series)
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, (
        f"true_momentum composition has LOOK-AHEAD column(s): {offenders}. "
        "A causal score's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_is_not_vacuous() -> None:
    """The deterministic frame exercises real states at and around the cuts."""
    full = _score_subparts(_BARS)
    score = full["system_score"]
    assert all(not pd.isna(score.iloc[t]) for t in CUTS)
    assert float(score.std()) > 0.0  # not a constant series
    # the composite actually reaches the Max Bull band and actually fires
    # NEW bubbles — and two of the cut points land ON fired bubble edges, so
    # the edge gate is checked where its value is 1 (a cut set that only ever
    # sees score 0 would probe the edge trigger vacuously)
    assert (full["max_bull_pullback"] == 1.0).any()
    assert (full["buy_bubble"] == 1.0).any()
    assert any(score.iloc[t] > 0.0 for t in CUTS)
    # ...and the frame spends time at zero too (both branches of the trigger)
    assert (full["buy_bubble"] == 0.0).any()
    assert float(full["total_score"].std()) > 0.0


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        subparts = _score_subparts(bars)
        # Plant on total_score (dense) rather than the sparse system_score so
        # the centered/forward probes have non-zero values to leak.
        dense = subparts["total_score"]
        return {
            "causal_score": subparts["system_score"],  # control: must NOT flag
            "causal_total": dense,  # control: must NOT flag
            "centered_score": dense.rolling(21, center=True, min_periods=1).mean(),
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
    assert verdict["causal_total"] is False, "causal total_score wrongly flagged"
    assert verdict["centered_score"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
