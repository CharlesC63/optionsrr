"""Truncation invariance over the COMPOSED system_score (PR-SYS-RAF-047).

The indicator layer is truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the RAF-full COMPOSITION (components + weighted ``system_score``) to the
same bar — the convention established by PR-SYS-SQUEEZE-043: the value at
bar ``t`` must not change when future bars are appended. Includes the
planted-look-ahead self-test (a green probe must be proven non-vacuous).

Harness mirrors the layer suites (same N / cuts / tolerance; comparison is
positional because score frames are RangeIndex'd with a ``trade_date``
column, and truncation preserves the prefix).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H2.raf_full.features import FEATURE_COLUMNS, compute_features
from optionsr.sleeves.H2.raf_full.primary_model import compose_score

N = 900
CUTS = (400, 560, 720, 899)
TOL = 1e-6


def _synthetic_ohlcv(n: int = N, seed: int = 11) -> pd.DataFrame:
    """Same shape as the layer suites: trend up / draw down / chop thirds."""
    rng = np.random.default_rng(seed)
    third = n // 3
    base = np.concatenate(
        [
            np.linspace(100.0, 190.0, third),
            np.linspace(190.0, 115.0, third),
            115.0 + 8.0 * np.sin(np.linspace(0.0, 12.0, n - 2 * third)),
        ]
    )
    close = base + rng.normal(0.0, 1.0, n)
    high = close + np.abs(rng.normal(0.8, 0.4, n))
    low = close - np.abs(rng.normal(0.8, 0.4, n))
    open_ = close + rng.normal(0.0, 0.5, n)
    idx = pd.date_range("2021-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {
            "trade_date": [d.date() for d in idx],
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": 1e6 + rng.integers(0, 1e5, n).astype(float),
        }
    )


_BARS = _synthetic_ohlcv()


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
        f"raf_full composition has LOOK-AHEAD column(s): {offenders}. "
        "A causal score's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_is_not_vacuous() -> None:
    """The synthetic frame exercises real states at the cut points."""
    full = _score_subparts(_BARS)
    score = full["system_score"]
    assert all(not pd.isna(score.iloc[t]) for t in CUTS)
    assert float(score.std()) > 0.0  # not a constant series
    # the exhaustion ladder actually engages somewhere in the frame
    assert (full["exhaustion_sequence"] > 0.0).any()
    # the oscillator reaches the deck's oversold zone somewhere
    assert (full["oscillator_depth"] > 0.0).any()
    # the squeeze state takes both branches somewhere
    assert set(np.unique(full["no_squeeze"])) >= {0.0, 1.0}


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        score = _score_subparts(bars)["system_score"]
        return {
            "causal_score": score,  # control: must NOT be flagged
            "centered_score": score.rolling(21, center=True, min_periods=1).mean(),
            "fullsample_z": (score - score.mean()) / score.std(),
            "forward_shift": score.shift(-3),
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
    assert verdict["centered_score"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
