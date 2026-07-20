"""No-look-ahead suite (PR-Indicator-Fresh-Rebuild Task 3) — BLOCKING, permanent.

Truncation invariance: for a causal indicator, the value of every sub-part at
bar ``t`` computed on ``data[0..t]`` must equal the value at ``t`` computed on
the full series. Any sub-part that changes when future bars are appended uses
look-ahead (centered windows, full-sample normalization, forward indexing) and
fails here. This is enforced for EVERY sub-part of EVERY clean-room indicator,
forever — it is a CI-tested property of the layer.

``test_probe_detects_planted_lookahead`` proves the probe is not vacuous: it
plants known look-ahead series and asserts they ARE flagged, so a green run on
the real indicators is meaningful.

Detection power (IND-9, 2026-07-20)
-----------------------------------
The original coarse probe samples only FOUR fixed cuts on ONE 900-bar frame and
compares each sub-part **only at the cut bar itself**. That misses look-ahead
that manifests at *interior* horizons rather than at the last bar. The
``test_dense_multiframe_truncation_invariant`` probe closes that gap: it walks
~15 deterministic cuts across TWO independent regime frames and compares the
truncated series against the full series over the **entire overlap** ``[0..t]``,
not just the cut bar — so a repaint at any bar ``k < t`` is caught. Verified
2026-07-20: across ``ALL_INDICATORS`` x both frames x all dense cuts, exactly
TWO sub-parts change under truncation, and **zero others**:

    SwingLevels.swing_high_pivot   SwingLevels.swing_low_pivot

These are the DOCUMENTED hindsight pivot-LOCATION markers (``swing_levels.py``
lines 78-81): the raw pivot price ``high[k]``/``low[k]`` is stamped AT the pivot
bar ``k``, but a pivot is only *detectable* once ``look_forward`` future bars
have elapsed — so on a frame truncated at ``k <= t < k+look_forward`` the marker
is still NaN. They repaint **by design**, are diagnostics NOT consumed as
features anywhere (four-probe empty, 2026-07-20), and are DISTINCT from the
causal ``swing_high``/``swing_low`` LEVEL series (latched only at the
confirmation bar ``k+look_forward``), which ARE truncation-invariant. The two
markers are therefore excluded from the causal assertions and their
repaint-by-design is pinned separately by
``test_hindsight_pivot_markers_repaint_by_design`` (which fails — forcing a
conscious re-classification — if either marker ever becomes causal).
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import ALL_INDICATORS
from optionsr.indicators.tos.ema_fib_stack import (
    RAF_8_21_34_55_89,
    EmaFibStack,
    EmaFibStackParams,
)
from optionsr.indicators.tos.quant_pivots import QuantPivots, QuantPivotsParams
from optionsr.indicators.tos.swing_levels import SwingLevels

# Past every indicator's warmup (HiLo P1=99, SwingLevels lookForward=100,
# TM/TMS HTF weeks, b3-free): cut well into a long mixed-regime series.
N = 900
CUTS = (400, 560, 720, 899)
TOL = 1e-6

# The two DOCUMENTED hindsight pivot-LOCATION markers on SwingLevels. They stamp
# the raw pivot price at the pivot bar ``k`` but the pivot is not detectable
# until ``k+look_forward`` bars later, so they repaint BY DESIGN. They are
# diagnostics, NOT consumed as features (four-probe empty 2026-07-20), and are
# distinct from the causal ``swing_high``/``swing_low`` levels. Excluded from the
# causal assertions; their repaint is pinned by
# ``test_hindsight_pivot_markers_repaint_by_design``.
_HINDSIGHT_PIVOT_MARKERS = frozenset({"swing_high_pivot", "swing_low_pivot"})

# ~15 deterministic cuts spanning 300 -> N-1 (past every warmup). Interior cuts
# are what expose look-ahead that only shows up between the warmup and the last
# bar; the final cut (N-1) truncates nothing and is a trivial identity anchor.
_DENSE_CUTS = tuple(300 + round(i * (N - 1 - 300) / 14) for i in range(15))


def _synthetic_ohlcv(n: int = N, seed: int = 11) -> pd.DataFrame:
    """Up-trend, draw-down, then chop — exercises trend/reversal/extreme states."""
    rng = np.random.default_rng(seed)
    seg = n // 3
    up = np.linspace(100, 190, seg)
    down = np.linspace(190, 115, seg)
    chop = 115 + np.cumsum(rng.normal(0, 1.0, n - 2 * seg)) * 0.4
    base = np.concatenate([up, down, chop])
    close = np.maximum(base + rng.normal(0, 0.9, n), 5.0)
    high = close + rng.uniform(0.3, 1.6, n)
    low = close - rng.uniform(0.3, 1.6, n)
    open_ = close + rng.normal(0, 0.4, n)
    volume = rng.integers(8e5, 3e6, n).astype(float)
    idx = pd.date_range("2021-01-01", periods=n, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


# Two independent regime frames: seed 11 (default) and seed 27 (a second draw of
# the same up/down/chop structure). Both are held to the same no-look-ahead bar.
_DF = _synthetic_ohlcv()
_DF2 = _synthetic_ohlcv(seed=27)


def _numeric_subparts(res: IndicatorResult) -> dict[str, pd.Series]:
    """Every numeric per-bar series an indicator exposes (values + metadata)."""
    out: dict[str, pd.Series] = {}

    def _add(name: str, s: object) -> None:
        if isinstance(s, pd.Series):
            if pd.api.types.is_bool_dtype(s):
                out[name] = s.astype(float)
            elif pd.api.types.is_numeric_dtype(s):
                out[name] = s.astype(float)

    _add("values", res.values)
    for k, m in res.metadata.items():
        _add(k, m)
    return out


def _max_truncation_delta(ind_cls, name: str, full: pd.Series) -> tuple[float, int]:
    """Max |full[t] - truncated[t]| over the cut positions for one sub-part."""
    max_abs = 0.0
    n_cmp = 0
    for t in CUTS:
        ts = _DF.index[t]
        fv = full.get(ts, np.nan)
        trunc = _numeric_subparts(ind_cls().compute(_DF.iloc[: t + 1]))
        ts_series = trunc.get(name)
        if ts_series is None or ts not in ts_series.index:
            continue
        tv = ts_series.loc[ts]
        if pd.isna(fv) and pd.isna(tv):
            continue
        if pd.isna(fv) != pd.isna(tv):
            max_abs = np.inf
            n_cmp += 1
            continue
        max_abs = max(max_abs, abs(float(fv) - float(tv)))
        n_cmp += 1
    return max_abs, n_cmp


def _overlap_delta(full: pd.Series, trunc: pd.Series, cut_ts) -> float:
    """Max |full[t'] - truncated[t']| over ALL common bars t' <= cut (not just the
    cut bar). A NaN-vs-value disagreement returns ``inf`` (the value at that bar
    exists only because future bars were appended → look-ahead)."""
    common = trunc.index[trunc.index <= cut_ts]
    f = full.reindex(common)
    t = trunc.reindex(common)
    f_nan = f.isna()
    t_nan = t.isna()
    if bool((f_nan ^ t_nan).any()):
        return float("inf")
    diff = (f - t).abs()[~(f_nan & t_nan)]
    return float(diff.max()) if len(diff) else 0.0


def _dense_repaint_offenders(
    factory, frame: pd.DataFrame, *, exclude: frozenset[str]
) -> dict[str, float]:
    """Sub-parts whose value changes under truncation, over the full overlap,
    across every dense cut of ``frame``. Computes each truncated result ONCE per
    cut and compares all sub-parts against the full-frame result."""
    full = _numeric_subparts(factory().compute(frame))
    offenders: dict[str, float] = {}
    for t in _DENSE_CUTS:
        cut_ts = frame.index[t]
        trunc = _numeric_subparts(factory().compute(frame.iloc[: t + 1]))
        for name, f_series in full.items():
            if name in exclude:
                continue
            t_series = trunc.get(name)
            if t_series is None:
                continue
            d = _overlap_delta(f_series, t_series, cut_ts)
            if d > TOL:
                offenders[name] = max(offenders.get(name, 0.0), d)
    return offenders


@pytest.mark.parametrize("ind_cls", ALL_INDICATORS, ids=lambda c: c.__name__)
def test_every_subpart_is_truncation_invariant(ind_cls) -> None:
    """Every numeric sub-part of the indicator is causal (no look-ahead).

    The two SwingLevels hindsight pivot-location markers are excluded (they
    repaint by design — pinned by ``test_hindsight_pivot_markers_repaint_by_design``);
    every other sub-part must be truncation-invariant.
    """
    full = _numeric_subparts(ind_cls().compute(_DF))
    assert full, f"{ind_cls.__name__} exposed no numeric sub-parts"
    offenders: list[str] = []
    for name, series in full.items():
        if name in _HINDSIGHT_PIVOT_MARKERS:
            continue
        max_abs, n_cmp = _max_truncation_delta(ind_cls, name, series)
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, (
        f"{ind_cls.__name__} has LOOK-AHEAD sub-part(s): {offenders}. "
        "A causal indicator's value at bar t must not change when future bars "
        "are appended."
    )


# Chartered non-default parameterizations (PR-IND-GAPS-040): the QuantPivots
# MONTH/QUARTER analysis periods and the EmaFibStack ribbon presets must be
# exactly as causal as the defaults. Reduced averaging windows are included so
# the MONTH/QUARTER pivot LEVELS are defined (non-NaN) at the cut points —
# with the default 30-period window a 900-bar frame leaves QUARTER levels in
# warm-up and the comparison would be vacuously NaN-vs-NaN.
PARAM_VARIANTS = (
    ("QuantPivots-MONTH", lambda: QuantPivots(QuantPivotsParams(analysis_period="MONTH"))),
    (
        "QuantPivots-MONTH-avg6",
        lambda: QuantPivots(QuantPivotsParams(analysis_period="MONTH", averaging_period=6)),
    ),
    (
        "QuantPivots-QUARTER-avg4",
        lambda: QuantPivots(QuantPivotsParams(analysis_period="QUARTER", averaging_period=4)),
    ),
    ("EmaFibStack-zone_8_13_21", lambda: EmaFibStack(EmaFibStackParams.zone_8_13_21())),
    ("EmaFibStack-fib_full", lambda: EmaFibStack(EmaFibStackParams.fib_full())),
    (
        "EmaFibStack-raf-candidate",
        lambda: EmaFibStack(EmaFibStackParams(lookbacks=RAF_8_21_34_55_89)),
    ),
)


@pytest.mark.parametrize(
    "factory", [v[1] for v in PARAM_VARIANTS], ids=[v[0] for v in PARAM_VARIANTS]
)
def test_chartered_param_variants_are_truncation_invariant(factory) -> None:
    """Non-default chartered params are held to the same no-look-ahead bar.

    (None of these variants is SwingLevels, so the marker exclusion is a no-op
    here; it is applied for uniformity with the roster test above.)
    """
    full = _numeric_subparts(factory().compute(_DF))
    assert full, "variant exposed no numeric sub-parts"
    offenders: list[str] = []
    for name, series in full.items():
        if name in _HINDSIGHT_PIVOT_MARKERS:
            continue
        max_abs, n_cmp = _max_truncation_delta(factory, name, series)
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, (
        f"chartered variant has LOOK-AHEAD sub-part(s): {offenders}. "
        "A causal indicator's value at bar t must not change when future bars "
        "are appended."
    )


def test_reduced_window_variants_have_defined_levels_at_cuts() -> None:
    """Guard against vacuous NaN-vs-NaN passes for the QuantPivots variants.

    The guard must anchor at NON-trivial cuts: CUTS[-1] = N-1 truncates
    nothing (compute(full) vs compute(full) passes for any indicator), so a
    warm-up that silently crept past the interior cuts would otherwise turn
    the pivot-level comparisons into NaN-vs-NaN everywhere it matters. The
    reduced-window variants must be live from the FIRST cut; the
    default-window MONTH variant warms up later and must be live by the
    second-to-last cut.
    """
    for label, factory in PARAM_VARIANTS:
        if not label.startswith("QuantPivots"):
            continue
        res = factory().compute(_DF)
        h1 = res.metadata["h1"]
        anchor = CUTS[0] if "avg" in label else CUTS[-2]
        assert h1.iloc[anchor] == h1.iloc[anchor], (
            f"{label}: h1 still NaN at cut {anchor} — the truncation "
            "comparison for pivot levels would be vacuous at the cuts that "
            "can actually detect a leak"
        )


@pytest.mark.parametrize("frame_id", ["frame1_seed11", "frame2_seed27"])
@pytest.mark.parametrize("ind_cls", ALL_INDICATORS, ids=lambda c: c.__name__)
def test_dense_multiframe_truncation_invariant(ind_cls, frame_id: str) -> None:
    """Dense, whole-overlap truncation probe over TWO regime frames.

    Denser than the coarse probe (~15 cuts vs 4), a second regime frame, and —
    critically — it compares the truncated series against the full series over
    the **entire overlap** ``[0..t]`` rather than only at the cut bar, so
    look-ahead manifesting at an interior horizon is caught. Excludes the two
    documented hindsight pivot markers (pinned separately). Verified 2026-07-20:
    zero OTHER sub-parts repaint across ALL_INDICATORS x both frames.
    """
    frame = _DF if frame_id == "frame1_seed11" else _DF2
    offenders = _dense_repaint_offenders(ind_cls, frame, exclude=_HINDSIGHT_PIVOT_MARKERS)
    pretty = [f"{name} (maxΔ={d:.3e})" for name, d in offenders.items()]
    assert not offenders, (
        f"{ind_cls.__name__} on {frame_id} has LOOK-AHEAD sub-part(s): {pretty}. "
        "A causal indicator's value at bar t must not change when future bars "
        "are appended (checked over the whole [0..t] overlap, every dense cut)."
    )


def test_hindsight_pivot_markers_repaint_by_design() -> None:
    """Pin the SwingLevels hindsight markers as repaint-by-design.

    Justifies excluding ``swing_high_pivot``/``swing_low_pivot`` from the causal
    assertions: each stamps the pivot price at the pivot bar ``k``, which is
    unknowable until ``look_forward`` future bars exist — so truncating the frame
    AT the pivot bar leaves the marker NaN there while the full frame carries the
    price. If either marker is ever made causal this test FAILS, forcing a
    conscious re-classification (drop it from ``_HINDSIGHT_PIVOT_MARKERS`` and
    fold it back into the causal assertions). The causal sibling LEVEL series
    ``swing_high``/``swing_low`` must remain truncation-invariant.
    """
    lf = SwingLevels().params.look_forward
    res_full = SwingLevels().compute(_DF)

    # (a) each marker repaints: full carries a price at the pivot bar, a frame
    #     truncated at that same bar does not (the pivot is not yet detectable).
    for marker in sorted(_HINDSIGHT_PIVOT_MARKERS):
        full = res_full.metadata[marker]
        pivot_bars = np.flatnonzero(full.notna().to_numpy())
        assert len(pivot_bars) >= 1, (
            f"{marker}: no pivots on the test frame — cannot pin repaint; "
            "adjust the synthetic frame so at least one pivot exists"
        )
        k = int(pivot_bars[0])
        assert k + lf <= len(_DF) - 1, (
            f"{marker}: first pivot at {k} is within look_forward of the frame "
            "end — pick a frame where a pivot has room to be confirmed"
        )
        val_full = full.iloc[k]
        val_trunc = SwingLevels().compute(_DF.iloc[: k + 1]).metadata[marker].iloc[k]
        assert not np.isnan(
            val_full
        ), f"{marker}[{k}] should hold the pivot price on the full frame"
        assert np.isnan(val_trunc), (
            f"{marker}[{k}] must be NaN when the frame is truncated at the pivot "
            f"bar {k}: the pivot is unknowable without {lf} future bars. If this "
            "now holds a value the marker has become CAUSAL — remove it from "
            "_HINDSIGHT_PIVOT_MARKERS and add it to the causal assertions."
        )

    # (b) the causal sibling LEVELS do NOT repaint (truncation-invariant), which
    #     is the exact distinction the exclusion rests on.
    cut = _DENSE_CUTS[-2]  # a real interior cut (not the trivial N-1 identity)
    cut_ts = _DF.index[cut]
    trunc_res = SwingLevels().compute(_DF.iloc[: cut + 1])
    for level in ("swing_high", "swing_low"):
        d = _overlap_delta(res_full.metadata[level], trunc_res.metadata[level], cut_ts)
        assert d <= TOL, (
            f"causal level {level} repaints (maxΔ={d:.3e}) — it must be "
            "truncation-invariant; only the *_pivot markers may repaint"
        )


@pytest.mark.parametrize("frame_id", ["frame1_seed11", "frame2_seed27"])
def test_dense_probe_detects_planted_lookahead(frame_id: str) -> None:
    """The dense whole-overlap probe must FLAG known look-ahead on BOTH frames —
    otherwise a green run on the real indicators is vacuous."""
    frame = _DF if frame_id == "frame1_seed11" else _DF2

    def planted(df: pd.DataFrame) -> dict[str, pd.Series]:
        c = df["close"]
        return {
            "trailing_mean": c.rolling(20, min_periods=20).mean(),  # causal
            "centered_mean": c.rolling(21, center=True, min_periods=1).mean(),  # look-ahead
            "fullsample_z": (c - c.mean()) / c.std(),  # look-ahead
            "forward_shift": c.shift(-3),  # look-ahead
        }

    full = planted(frame)
    verdict: dict[str, bool] = {}
    for name, f_series in full.items():
        worst = 0.0
        for t in _DENSE_CUTS:
            cut_ts = frame.index[t]
            t_series = planted(frame.iloc[: t + 1])[name]
            worst = max(worst, _overlap_delta(f_series, t_series, cut_ts))
        verdict[name] = worst > TOL  # True == look-ahead detected

    assert verdict["trailing_mean"] is False, "causal series wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"


def test_probe_detects_planted_lookahead() -> None:
    """The coarse probe must FLAG known look-ahead — otherwise a green run is vacuous."""
    close = _DF["close"]

    def planted(df: pd.DataFrame) -> dict[str, pd.Series]:
        c = df["close"]
        return {
            "trailing_mean": c.rolling(20, min_periods=20).mean(),  # causal
            "centered_mean": c.rolling(21, center=True, min_periods=1).mean(),  # look-ahead
            "fullsample_z": (c - c.mean()) / c.std(),  # look-ahead
            "forward_shift": c.shift(-3),  # look-ahead
        }

    full = planted(_DF)
    verdict: dict[str, bool] = {}
    for name in full:
        max_abs = 0.0
        for t in CUTS:
            ts = _DF.index[t]
            fv = full[name].get(ts, np.nan)
            tv = planted(_DF.iloc[: t + 1])[name].get(ts, np.nan)
            if pd.isna(fv) and pd.isna(tv):
                continue
            if pd.isna(fv) != pd.isna(tv):
                max_abs = np.inf
                continue
            max_abs = max(max_abs, abs(float(fv) - float(tv)))
        verdict[name] = max_abs > TOL  # True == look-ahead detected

    assert verdict["trailing_mean"] is False, "causal series wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
    _ = close  # keep reference for readability
