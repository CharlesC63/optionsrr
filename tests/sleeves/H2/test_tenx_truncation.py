"""Truncation invariance over the COMPOSED system_score (tenx encoding).

The indicator layer is truncation-invariant by CI
(``tests/indicators/tos/test_truncation_invariance.py``); this suite holds
the tenx COMPOSITION (the amended ruling's third-consecutive-bar-AND-arrow-
direction conjunction — 2026-08-04 amendment, transition = streak bar #1 —
plus every confirmation-feature column, incl. the consecutive-run counters
and the forward-filled ``holb_dir`` / ``bars_since_holb_arrow`` arrow state)
to the same bar, per the convention PR-SYS-SQUEEZE-043 established: the
value at bar ``t`` must not change when future bars are appended. Includes
the planted-look-ahead self-test (a green probe must be proven non-vacuous).

Harness mirrors the layer suites (same tolerance; comparison is positional
because score frames are RangeIndex'd with a ``trade_date`` column, and
truncation preserves the prefix). The frame is DETERMINISTIC — a tight
yellow chop, a decline through the chop's swing structure (sell arrow, then
a red streak whose third bar = a SHORT composite trigger), a V-bottom rally
(buy arrow, then a green streak whose third bar = a LONG composite trigger),
a plateau with vetoed third-bars (arrow disagreement), a rollover whose sell
arrow lands ON the streak-#1 bar (the arrow-on-bar-#1 gate case), and a
second rally — and the cut points land ON both composite trigger polarities
(123 short, 207/540 long, 422 arrow-on-bar-#1 short) so the trigger is
checked at bars where it is non-zero.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from optionsr.sleeves.H2.tenx.features import FEATURE_COLUMNS, compute_features
from optionsr.sleeves.H2.tenx.primary_model import compose_score

N = 900
CUTS = (123, 207, 400, 422, 540, 899)
TOL = 1e-6


def _deterministic_ohlcv(n: int = N) -> pd.DataFrame:
    """Chop, decline, V-rally, plateau, rollover, second rally, drift.

    Anatomy (empirically pinned in the components suite): tight yellow chop
    0-119 (streaks at 6-8/10-12/14-16 reach their third bar with NO arrow
    yet — the NaN fail-closed path); sell arrow at 120, into-red streak #1
    at 121, third red bar 123 (score -1); buy arrow at 200 (rally close
    above the latched HOLB), into-green 205, third green 207 (score +1);
    plateau third-bars 389/406 VETOED by arrow disagreement; rollover sell
    arrow ON the streak-#1 bar 420, third red 422 (score -1 — the
    arrow-on-bar-#1 gate case); second-rally buy arrow 530, into-green 538,
    third green 540 (score +1); volume 3x on each thrust onset (conviction
    dots). The OLD first-transition trigger bars (121/205/420/538) score 0
    under the 2026-08-04 third-bar amendment.
    """
    closes: list[float] = []
    vols: list[float] = []

    def add(c: float, v: float) -> None:
        closes.append(c)
        vols.append(v)

    for i in range(120):  # 0..119 tight flat chop (yellow regime)
        add(100.0 * (1 + 0.0005 * np.sin(i / 1.5)), 1e6)
    for _ in range(80):  # 120..199 decline to the V-bottom
        add(closes[-1] * 0.994, 1e6)
    for i in range(120):  # 200..319 rally 1 (+1.2%/day; 3x volume first 10)
        add(closes[-1] * 1.012, 3e6 if i < 10 else 1e6)
    level = closes[-1]
    for i in range(100):  # 320..419 plateau
        add(level * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
    for i in range(110):  # 420..529 rollover decline (3x volume first 10)
        add(closes[-1] * 0.990, 3e6 if i < 10 else 1e6)
    for i in range(120):  # 530..649 rally 2 (+1.2%/day; 3x volume first 10)
        add(closes[-1] * 1.012, 3e6 if i < 10 else 1e6)
    level = closes[-1]
    for i in range(100):  # 650..749 plateau 2
        add(level * (1 + 0.002 * np.sin(i / 7.0)), 1e6)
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
        f"tenx composition has LOOK-AHEAD column(s): {offenders}. "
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
    # spends time at zero too. 422 is the arrow-on-streak-#1 case (the sell
    # arrow fires ON bar #1 of the red streak, 420, and still gates the
    # third-bar trigger, per the carry-forward's most-recent-arrow-at-or-
    # before-the-bar convention).
    assert score.iloc[123] == -1.0
    assert score.iloc[207] == 1.0
    assert score.iloc[422] == -1.0
    assert score.iloc[540] == 1.0
    assert (score == 0.0).any()
    # FIRST-BAR vs THIRD-BAR discrimination (2026-08-04 amendment): the OLD
    # first-transition trigger bars are streak bar #1 and must score 0.
    assert full["into_red"].iloc[121] == 1.0 and score.iloc[121] == 0.0
    assert full["into_green"].iloc[205] == 1.0 and score.iloc[205] == 0.0
    assert full["into_red"].iloc[420] == 1.0 and score.iloc[420] == 0.0
    assert full["into_green"].iloc[538] == 1.0 and score.iloc[538] == 0.0
    assert full["holb_arrow"].iloc[420] == -1.0  # the arrow ON streak bar #1
    # One-shot at exactly bar #3: bars 4+ of any run are standing color and
    # never re-fire (s.79/82).
    assert (score.to_numpy()[full["green_run"].to_numpy() > 3.0] == 0.0).all()
    assert (score.to_numpy()[full["red_run"].to_numpy() > 3.0] == 0.0).all()
    # The NaN fail-closed path is live: chop streaks reach bar #3 BEFORE the
    # first arrow (holb_dir NaN) and score 0.
    assert full["into_green"].iloc[10] == 1.0
    assert full["third_green"].iloc[12] == 1.0
    assert pd.isna(full["holb_dir"].iloc[12])
    assert score.iloc[12] == 0.0
    # Vetoed third-bars are live: the plateau red streak's third bar 389 /
    # green streak's third bar 406 disagree with the standing arrow
    # direction and score 0 (the arrow veto stays load-bearing).
    assert full["third_red"].iloc[389] == 1.0 and full["holb_dir"].iloc[389] == 1.0
    assert score.iloc[389] == 0.0
    assert full["third_green"].iloc[406] == 1.0 and full["holb_dir"].iloc[406] == -1.0
    assert score.iloc[406] == 0.0
    # The confirmation surface is live: yellow both ways, conviction dots on
    # the thrust onsets, the ADX magnitude moves, arrows both ways.
    assert set(np.unique(full["yellow_state"])) == {0.0, 1.0}
    assert set(np.unique(full["conviction_dot"])) == {0.0, 1.0}
    assert set(np.unique(full["pdot"])) == {0.0, 1.0}
    assert set(np.unique(full["holb_arrow"].dropna())) == {-1.0, 0.0, 1.0}
    assert set(np.unique(full["holb_dir"].dropna())) == {-1.0, 1.0}
    assert float(full["adx"].max()) > 20.0
    # bars_since_holb_arrow: NaN before the first arrow, 0.0 on arrow bars.
    assert full["bars_since_holb_arrow"].iloc[:120].isna().all()
    assert full["bars_since_holb_arrow"].iloc[120] == 0.0


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

    def planted(bars: pd.DataFrame) -> dict[str, pd.Series]:
        subparts = _score_subparts(bars)
        # Plant on adx (dense, non-constant) rather than the sparse
        # system_score so the centered/forward probes have values to leak.
        dense = subparts["adx"]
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
    assert verdict["causal_dense"] is False, "causal adx wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
