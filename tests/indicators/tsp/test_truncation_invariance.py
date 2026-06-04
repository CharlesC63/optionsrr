"""No-look-ahead suite for the `tsp` layer (PR-TrendSpider-Indicators) — BLOCKING, permanent.

Truncation invariance: for a causal indicator, the value of every sub-part at
bar ``t`` computed on ``data[0..t]`` must equal the value at ``t`` computed on
the full series. Any sub-part that changes when future bars are appended uses
look-ahead (centered windows, full-sample normalization, forward indexing, or a
whole-series "keep N most recent" selection) and fails here. This is enforced for
EVERY sub-part of EVERY clean-room `tsp` OHLCV bar indicator, forever.

``test_probe_detects_planted_lookahead`` proves the probe is not vacuous: it
plants known look-ahead series and asserts they ARE flagged, so a green run on
the real indicators is meaningful.

The data-display components (``FlowPanel``, ``DarkPoolLevels``) are not OHLCV bar
indicators and carry their own as-of-invariance tests in their own test modules;
they are intentionally absent from ``ALL_TSP_INDICATORS`` and from this suite.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tsp import ALL_TSP_INDICATORS

# Past every indicator's warmup (KDE pivot sample, Donchian 30, MA 200, daily
# pivots): cut well into a long mixed-regime series.
N = 900
CUTS = (400, 560, 720, 899)
TOL = 1e-6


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


_DF = _synthetic_ohlcv()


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


@pytest.mark.parametrize("ind_cls", ALL_TSP_INDICATORS, ids=lambda c: c.__name__)
def test_every_subpart_is_truncation_invariant(ind_cls) -> None:
    """Every numeric sub-part of the indicator is causal (no look-ahead)."""
    full = _numeric_subparts(ind_cls().compute(_DF))
    assert full, f"{ind_cls.__name__} exposed no numeric sub-parts"
    offenders: list[str] = []
    for name, series in full.items():
        max_abs, n_cmp = _max_truncation_delta(ind_cls, name, series)
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, (
        f"{ind_cls.__name__} has LOOK-AHEAD sub-part(s): {offenders}. "
        "A causal indicator's value at bar t must not change when future bars "
        "are appended."
    )


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous."""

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


def test_all_tsp_indicators_registered() -> None:
    """The 8 OHLCV bar indicators are wired; data-display components excluded."""
    names = {c.__name__ for c in ALL_TSP_INDICATORS}
    assert names == {
        "Maec",
        "Turtle",
        "KdeSupportResistance",
        "GannSwing",
        "HarmonicPatterns",
        "ChandeAdaptiveDonchian",
        "MaLines",
        "DailyPivots",
    }
    assert "FlowPanel" not in names and "DarkPoolLevels" not in names
