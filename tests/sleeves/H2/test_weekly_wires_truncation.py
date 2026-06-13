"""Truncation-invariance suite for the composed Weekly-Wires score (PR-SYS-WIRES-046).

The indicator layer is already truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the COMPOSED ``system_score`` (weekly EMA cadence + two QuantPivots periods
+ per-period touch ordinals) to the same bar, per the convention
PR-SYS-SQUEEZE-043 established for every system PR. Harness mirrors the
layer suites: positional comparison (RangeIndex frames with a ``trade_date``
column; truncation preserves the prefix) over a TRANSITION-INCLUSIVE cut set,
plus two planted-look-ahead self-tests proving a green run is non-vacuous —
one on the continuous composed score, one on a discrete leg (the binary
``trend_qual`` leg, whose look-aheads only surface at transition-adjacent bars
and would otherwise slip between sparse fixed cuts).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H2.weekly_wires.features import FEATURE_COLUMNS, compute_features
from optionsr.sleeves.H2.weekly_wires.primary_model import compose_score

N = 900
# Uniform anchors PLUS transition-inclusive cuts (built below). A 1-bar input
# look-ahead in a DISCRETE component (trend_qual / first_test) only changes that
# component's value at the bar ADJACENT to one of its transitions — so a probe
# that samples only smooth/constant interior bars is vacuous for the binary legs
# (it would green-light a forward-shifted trend leg). Sampling the transition
# neighbourhoods makes the per-component look-ahead self-test below bite.
_BASE_CUTS = (400, 560, 720, 899)
_CUT_WARMUP = 230  # past the ~31-week weekly QuantPivots warmup -> levels/trend live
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


def _transition_inclusive_cuts(bars: pd.DataFrame) -> tuple[int, ...]:
    """Uniform anchors + every bar adjacent to a DISCRETE-component transition.

    For each of the binary/discrete legs (``trend_qual``, ``first_test``) we add
    both endpoints of every value change. The bar JUST BEFORE a transition is
    exactly where a 1-bar input look-ahead (``ema.shift(-1)``) flips the leg when
    that bar is the last of a truncated window, so these cuts make the
    composed-score truncation probe non-vacuous for the discrete legs (proven by
    ``test_probe_detects_per_component_lookahead``).
    """
    feats = compute_features(bars)
    n = len(bars)

    def _transitions(col: str) -> set[int]:
        vals = feats[col].to_numpy(dtype=float)
        out: set[int] = set()
        for i in np.nonzero(vals[1:] != vals[:-1])[0]:  # vals[i] != vals[i+1]
            for cut in (int(i), int(i) + 1):
                if _CUT_WARMUP <= cut < n:
                    out.add(cut)
        return out

    cuts: set[int] = {c for c in _BASE_CUTS if 0 <= c < n}
    cuts |= _transitions("trend_qual")  # the binary leg the self-test targets — keep ALL
    # first_test flips on nearly every touch; sub-sample so the O(cuts * recompute)
    # suite stays fast while still sampling the discrete leg's transitions.
    extra = sorted(_transitions("first_test") - cuts)
    if len(extra) > 40:
        extra = extra[:: len(extra) // 40 + 1]
    cuts |= set(extra)
    return tuple(sorted(cuts))


_CUTS = _transition_inclusive_cuts(_BARS)


def _score_subparts(bars: pd.DataFrame) -> dict[str, pd.Series]:
    feats = compute_features(bars)
    out = {col: feats[col].astype(float) for col in FEATURE_COLUMNS}
    out["system_score"] = compose_score(feats)
    return out


def _truncation_offenders(full: dict[str, pd.Series]) -> dict[str, float]:
    """Max |full[t] - truncated[t]| per column over the cuts (one recompute / cut).

    Positional compare: at each cut t the score is recomputed on the prefix
    ``_BARS[:t+1]`` and bar t (the prefix's last bar) is compared. A column whose
    value at bar t shifts when future bars are appended is a look-ahead; it is
    returned with its max |delta| (or inf on a NaN-presence mismatch).
    """
    max_abs = {name: 0.0 for name in full}
    seen = {name: 0 for name in full}
    for t in _CUTS:
        truncated = _score_subparts(_BARS.iloc[: t + 1])
        for name, series in full.items():
            fv, tv = series.iloc[t], truncated[name].iloc[t]
            if pd.isna(fv) and pd.isna(tv):
                continue
            seen[name] += 1
            if pd.isna(fv) != pd.isna(tv):
                max_abs[name] = np.inf
            else:
                max_abs[name] = max(max_abs[name], abs(float(fv) - float(tv)))
    return {name: v for name, v in max_abs.items() if seen[name] and v > TOL}


def test_composed_score_and_every_component_truncation_invariant() -> None:
    offenders = _truncation_offenders(_score_subparts(_BARS))
    assert not offenders, (
        f"weekly_wires composition has LOOK-AHEAD column(s): {offenders}. "
        "A causal score's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_is_not_vacuous() -> None:
    full = _score_subparts(_BARS)
    score = full["system_score"]
    # The probe compares real numbers at every cut, and the synthetic frame
    # exercises real states: published weekly levels at every cut (~80 ISO
    # weeks by bar 400 >> the 30-week warmup), both trend states, and actual
    # level touches (first AND repeat tests).
    assert all(not pd.isna(score.iloc[t]) for t in _CUTS)
    assert score.std() > 0.0
    assert all(not pd.isna(full["nearest_level"].iloc[t]) for t in _CUTS)
    assert set(np.unique(full["trend_qual"])) >= {0.0, 1.0}
    assert bool((full["first_test"] > 0.0).any())
    assert bool((full["prior_tests"] > 0.0).any())


def test_probe_detects_planted_lookahead() -> None:
    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        score = _score_subparts(bars)["system_score"]
        return {
            "causal_score": score,  # control: must NOT be flagged
            "centered_score": score.rolling(21, center=True, min_periods=1).mean(),
            "fullsample_z": (score - score.mean()) / score.std(),
            "forward_shift": score.shift(-3),
        }

    full = planted(_BARS)
    max_abs = {name: 0.0 for name in full}
    seen = {name: 0 for name in full}
    for t in _CUTS:
        truncated = planted(_BARS.iloc[: t + 1])
        for name, series in full.items():
            fv, tv = series.iloc[t], truncated[name].iloc[t]
            if pd.isna(fv) and pd.isna(tv):
                continue
            seen[name] += 1
            if pd.isna(fv) != pd.isna(tv):
                max_abs[name] = np.inf
            else:
                max_abs[name] = max(max_abs[name], abs(float(fv) - float(tv)))
    verdict = {name: bool(seen[name]) and max_abs[name] > TOL for name in full}

    assert verdict["causal_score"] is False, "causal composed score wrongly flagged"
    assert verdict["centered_score"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"


def test_probe_detects_per_component_lookahead(monkeypatch) -> None:
    """The suite must bite on a look-ahead INSIDE a discrete leg, not only the
    continuous aggregate.

    The aggregate self-test above plants look-aheads on the COMPOSED score
    (continuous), where any forward shift trivially diverges. The subtle failure
    mode is a 1-bar input look-ahead in the BINARY ``trend_qual`` leg
    (``close > ema.shift(-1)``): it changes the leg only at bars adjacent to a
    trend transition, so a probe sampling smooth interior bars greens it. With
    the transition-inclusive cut set, the contaminated trend leg (and therefore
    the composed score) MUST be flagged — proving the green run in
    :func:`test_composed_score_and_every_component_truncation_invariant` is
    non-vacuous for the discrete components too.
    """
    import optionsr.sleeves.H2.weekly_wires.features as feat

    causal_trend_qual = feat.trend_qual

    def _leaky_trend_qual(close: pd.Series, weekly_ema21: pd.Series) -> pd.Series:
        # 1-bar forward-looking trend leg: tomorrow's EMA used today.
        return causal_trend_qual(close, weekly_ema21.shift(-1).bfill())

    monkeypatch.setattr(feat, "trend_qual", _leaky_trend_qual)

    flagged = set(_truncation_offenders(_score_subparts(_BARS)))
    # The contaminated trend leg and the composed score that includes it are
    # caught; the legs the look-ahead does not touch stay clean.
    assert "trend_qual" in flagged, "per-component (binary) look-ahead not detected"
    assert "system_score" in flagged, "composed score did not surface the trend-leg leak"
    assert "level_proximity" not in flagged, "unrelated leg spuriously flagged"
