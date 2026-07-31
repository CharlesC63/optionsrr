"""Intraday branches for the 14 `tos` indicators (PR-TrendSpider-Indicators Task 5).

The `tos` clean-room layer is DAILY-canonical (the fresh-rebuild collapsed every
``GetAggregationPeriod()`` branch to its ``>= DAY`` value). For the discretionary
SPX 0DTE track the indicators must also be usable on 5-min / 15-min bars. Per the
handoff: where the original has an explicit intraday block the intraday preset is
provided (Squeeze Ultra ``Length = 13``); where the original only specifies daily
params, **those daily params apply per-bar on intraday data** — no formula change.

This suite is the BLOCKING guarantee that nothing in the layer silently breaks on
intraday timestamps:

* every indicator computes on 5-min and 15-min ``DatetimeIndex`` frames;
* every numeric sub-part stays truncation-invariant (causal) on intraday indexes;
* the calendar-week machinery (``iso_week_id`` / True-Momentum weekly cadence /
  Quant Pivots' completed-week stats) behaves correctly when bars are intraday
  rather than daily.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import ALL_INDICATORS
from optionsr.indicators.tos._primitives import iso_week_id
from optionsr.indicators.tos.quant_pivots import QuantPivots
from optionsr.indicators.tos.squeeze_ultra import SqueezeUltra, SqueezeUltraParams
from optionsr.indicators.tos.true_momentum import TrueMomentum

TOL = 1e-6
# RTH bar counts: 26 fifteen-minute bars (09:30..15:45), 78 five-minute bars.
_PER_DAY = {"15min": 26, "5min": 78}


def _intraday_ohlcv(days: int, freq: str, *, seed: int = 3) -> pd.DataFrame:
    """RTH intraday OHLCV over ``days`` business days at ``freq`` resolution.

    Timestamps are tz-naive ET (09:30 open). Enough days are used to span several
    ISO weeks (exercising the weekly-cadence paths) and clear the longest warmups
    (HiLo P1=99, SwingLevels lookForward=100).
    """
    per_day = _PER_DAY[freq]
    rng = np.random.default_rng(seed)
    blocks = [
        pd.date_range(d + pd.Timedelta("9h30min"), periods=per_day, freq=freq)
        for d in pd.bdate_range("2026-01-05", periods=days)
    ]
    idx = pd.DatetimeIndex(np.concatenate([b.values for b in blocks]))
    n = len(idx)
    seg = n // 3
    base = np.concatenate(
        [
            np.linspace(100, 130, seg),
            np.linspace(130, 110, seg),
            110 + np.cumsum(rng.normal(0, 0.4, n - 2 * seg)) * 0.3,
        ]
    )
    close = np.maximum(base + rng.normal(0, 0.3, n), 5.0)
    return pd.DataFrame(
        {
            "open": close + rng.normal(0, 0.1, n),
            "high": close + rng.uniform(0.1, 0.6, n),
            "low": close - rng.uniform(0.1, 0.6, n),
            "close": close,
            "volume": rng.integers(1e5, 5e5, n).astype(float),
        },
        index=idx,
    )


def _numeric_subparts(res: IndicatorResult) -> dict[str, pd.Series]:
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


_DF15 = _intraday_ohlcv(days=20, freq="15min")  # 520 bars, ~4 ISO weeks
_CUTS15 = (200, 350, 519)


@pytest.mark.parametrize("ind_cls", ALL_INDICATORS, ids=lambda c: c.__name__)
def test_indicator_runs_and_is_truncation_invariant_on_15min(ind_cls) -> None:
    """Every tos indicator computes on a 15-min frame and stays causal there."""
    full = _numeric_subparts(ind_cls().compute(_DF15))
    assert full, f"{ind_cls.__name__} exposed no numeric sub-parts on intraday data"
    offenders: list[str] = []
    for name, series in full.items():
        max_abs = 0.0
        n_cmp = 0
        for t in _CUTS15:
            ts = _DF15.index[t]
            fv = series.get(ts, np.nan)
            trunc = _numeric_subparts(ind_cls().compute(_DF15.iloc[: t + 1]))
            ser = trunc.get(name)
            if ser is None or ts not in ser.index:
                continue
            tv = ser.loc[ts]
            if pd.isna(fv) and pd.isna(tv):
                continue
            if pd.isna(fv) != pd.isna(tv):
                max_abs = np.inf
                n_cmp += 1
                continue
            max_abs = max(max_abs, abs(float(fv) - float(tv)))
            n_cmp += 1
        if n_cmp and max_abs > TOL:
            offenders.append(f"{name} (maxΔ={max_abs:.3e})")
    assert not offenders, f"{ind_cls.__name__} look-ahead on intraday: {offenders}"


def test_all_roster_indicators_run_on_5min() -> None:
    """The full roster also computes on a finer 5-min frame (daily params apply per-bar)."""
    df5 = _intraday_ohlcv(days=8, freq="5min")  # 624 bars
    for cls in ALL_INDICATORS:
        res = cls().compute(df5)
        assert isinstance(res, IndicatorResult)
        assert res.values.index.equals(df5.index)


class TestWeeklyCadenceOnIntraday:
    def test_iso_week_id_groups_intraday_bars_by_calendar_week(self) -> None:
        wid = iso_week_id(_DF15.index)
        # Multiple ISO weeks present, monotone non-decreasing, and constant within
        # each calendar day (all bars of a day share a week id).
        assert len(set(wid.tolist())) >= 3
        assert bool((np.diff(wid) >= 0).all())
        day = _DF15.index.normalize()
        for d in pd.unique(day):
            ids = wid[day == d]
            assert len(set(ids.tolist())) == 1

    def test_true_momentum_weekly_cadence_finite_on_intraday(self) -> None:
        res = TrueMomentum().compute(_DF15)
        tm = res.metadata["tm"] if "tm" in res.metadata else res.values
        # Weekly-cadence EMAs must produce finite, non-degenerate output after the
        # warmup week — not all-NaN and not frozen at a single value.
        tail = tm.dropna()
        assert len(tail) > 0
        assert tail.nunique() > 1

    def test_quant_pivots_completed_week_stats_populate_on_intraday(self) -> None:
        res = QuantPivots().compute(_DF15)
        # The weekly pivot machinery must populate from completed weeks on an
        # intraday index (not silently all-NaN).
        populated = [
            k for k, s in res.metadata.items() if isinstance(s, pd.Series) and s.notna().any()
        ]
        assert populated, "QuantPivots produced no populated sub-parts on intraday"


class TestSqueezeIntradayPreset:
    def test_intraday_preset_is_length_13(self) -> None:
        assert SqueezeUltraParams.intraday().length == 13
        assert SqueezeUltraParams().length == 21  # daily default unchanged

    def test_intraday_preset_runs_and_is_causal(self) -> None:
        params = SqueezeUltraParams.intraday()
        full = _numeric_subparts(SqueezeUltra(params).compute(_DF15))
        for name, series in full.items():
            for t in _CUTS15:
                ts = _DF15.index[t]
                fv = series.get(ts, np.nan)
                trunc = _numeric_subparts(SqueezeUltra(params).compute(_DF15.iloc[: t + 1]))
                tv = trunc[name].loc[ts]
                if pd.isna(fv) and pd.isna(tv):
                    continue
                assert not (pd.isna(fv) ^ pd.isna(tv)), f"{name}@{t} NaN mismatch"
                assert float(fv) == pytest.approx(float(tv), abs=TOL), f"{name}@{t} look-ahead"
