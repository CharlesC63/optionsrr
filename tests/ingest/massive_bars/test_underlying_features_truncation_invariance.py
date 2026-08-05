"""No-look-ahead (truncation-invariance) suite for underlying_features — BLOCKING.

The lake-layer counterpart of the indicator CI
(``tests/indicators/tos/test_truncation_invariance.py``): for a causal column,
the value at bar ``t`` computed on ``data[0..t]`` must equal the value at ``t``
computed on the full series, over the ENTIRE overlap (dense cuts, two
independent regime frames, planted-look-ahead self-test — the IND-9 probe
design, ported verbatim). Any column that changes when future bars are appended
uses look-ahead (centered windows, full-sample normalization, forward indexing)
and fails here.

Scope: every numeric per-ticker column ``compute_ticker_features`` emits —
idio_vol_21d, correl_spy_252d, ret_21d, volume, the dv_mean_21d intermediate,
and the FULL realized-vol family :data:`HV_COLUMNS`, explicitly including the
``hv_5d``/``hv_10d`` extension whose window lengths are the PREREGISTERED
trigger columns of GEN-hv5-overshoot-vrp (hvs.hv_5d) and
GEN-rv10spike-dipbuy-cdv-01 (hvs.hv_10d) in
``optionsr_logs/research/generated_edges.json`` (LOCK-040 D6.1 provenance).

Out of scope, deliberately: ``attach_dollar_vol_pctile`` ranks WITHIN a single
``trade_date`` cross-section (no time dimension to look ahead on); its
roster-dependence is the R3' derivation_version guard's jurisdiction, not
look-ahead. Its per-ticker input ``dv_mean_21d`` (trailing mean) IS covered.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.ingest.massive_bars.underlying_features import (
    HV_COLUMNS,
    OUT_COLUMNS,
    compute_ticker_features,
)

# Past every warm-up (idio/correl need 126 SPY-paired obs; hv_60d needs 61
# closes): dense cuts walk 300 -> N-1 across two independent regime frames.
N = 420
TOL = 1e-9
_DENSE_CUTS = tuple(300 + round(i * (N - 1 - 300) / 9) for i in range(10))

#: The hv_5d/hv_10d registration hook: this suite is only meaningful if the
#: preregistered windows are actually part of the enumerated family.
_NEW_HV_COLUMNS = (
    "hv_5d",
    "hv_5d_yz",
    "hv_5d_gk",
    "hv_10d",
    "hv_10d_yz",
    "hv_10d_gk",
)


def _synthetic_inputs(seed: int) -> tuple[pd.DataFrame, pd.Series]:
    """A ticker OHLCV frame (overnight gaps, real ranges) + a SPY factor series,
    shaped like ``_load_ticker_series`` output / the factor-return input."""
    rng = np.random.default_rng(seed)
    n = N
    m = 0.009 * rng.standard_normal(n)  # factor (SPY) returns
    r = 0.0003 + 1.1 * m + 0.006 * rng.standard_normal(n)  # correlated ticker returns
    close = np.empty(n)
    close[0] = 100.0
    for k in range(1, n):
        close[k] = close[k - 1] * (1.0 + r[k])
    open_ = close.copy()
    open_[1:] = close[:-1] * np.exp(0.004 * rng.standard_normal(n - 1))
    high = np.maximum(open_, close) * np.exp(np.abs(0.005 * rng.standard_normal(n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(0.005 * rng.standard_normal(n)))
    dollar_vol = rng.uniform(5e5, 5e6, n)
    volume = rng.uniform(1e4, 9e4, n)
    dates = pd.bdate_range("2021-01-04", periods=n, name="trade_date")
    series = pd.DataFrame(
        {
            "open_adj": open_,
            "high_adj": high,
            "low_adj": low,
            "close_adj": close,
            "dollar_vol": dollar_vol,
            "volume": volume,
        },
        index=pd.DatetimeIndex(dates, name="trade_date"),
    )
    factor = pd.Series(m, index=dates)
    return series, factor


def _numeric_columns(series: pd.DataFrame, factor: pd.Series) -> dict[str, pd.Series]:
    """Every numeric column of ``compute_ticker_features``, indexed by date."""
    out = compute_ticker_features("TRC", series, factor)
    idx = pd.DatetimeIndex(pd.to_datetime(out["trade_date"]))
    return {
        col: pd.Series(out[col].to_numpy(dtype=float), index=idx)
        for col in out.columns
        if col not in ("trade_date", "ticker")
    }


def _overlap_delta(full: pd.Series, trunc: pd.Series, cut_ts: pd.Timestamp) -> float:
    """Max |full[t'] - truncated[t']| over ALL common bars t' <= cut. A
    NaN-vs-value disagreement returns ``inf`` (the value exists only because
    future bars were appended -> look-ahead)."""
    common = trunc.index[trunc.index <= cut_ts]
    f = full.reindex(common)
    t = trunc.reindex(common)
    f_nan = f.isna()
    t_nan = t.isna()
    if bool((f_nan ^ t_nan).any()):
        return float("inf")
    diff = (f - t).abs()[~(f_nan & t_nan)]
    return float(diff.max()) if len(diff) else 0.0


def test_hv_5d_10d_registered_in_family() -> None:
    """The preregistered hv_5d/hv_10d windows are enumerated in HV_COLUMNS (and
    so in OUT_COLUMNS / the arrow schema, which are generated from it) — the
    hook that makes this suite's coverage of them non-vacuous."""
    assert set(_NEW_HV_COLUMNS) <= set(HV_COLUMNS)
    assert set(HV_COLUMNS) <= set(OUT_COLUMNS)


@pytest.mark.parametrize("seed", [11, 27], ids=["frame1_seed11", "frame2_seed27"])
def test_every_column_is_truncation_invariant(seed: int) -> None:
    """Dense whole-overlap truncation probe over two regime frames: every
    numeric per-ticker column (idio/correl/ret/volume/dv_mean + all 12 hv
    columns) is causal — its value at bar t never changes when future bars are
    appended. Both the ticker series AND the factor series are truncated (the
    live derivation never sees post-t data on either input)."""
    series, factor = _synthetic_inputs(seed)
    full = _numeric_columns(series, factor)
    assert set(_NEW_HV_COLUMNS) <= set(full), "hv_5d/hv_10d absent from the output"
    offenders: dict[str, float] = {}
    for t in _DENSE_CUTS:
        cut_ts = series.index[t]
        trunc = _numeric_columns(series.iloc[: t + 1], factor.iloc[: t + 1])
        for name, f_series in full.items():
            d = _overlap_delta(f_series, trunc[name], cut_ts)
            if d > TOL:
                offenders[name] = max(offenders.get(name, 0.0), d)
    pretty = [f"{name} (maxΔ={d:.3e})" for name, d in sorted(offenders.items())]
    assert not offenders, (
        f"underlying_features has LOOK-AHEAD column(s): {pretty}. A causal "
        "column's value at bar t must not change when future bars are appended "
        "(checked over the whole [0..t] overlap, every dense cut)."
    )


def test_hv_columns_have_finite_values_at_the_cuts() -> None:
    """Anti-vacuity guard: every hv column (including hv_5d/hv_10d) is finite at
    every dense cut on frame 1 — so the invariance comparison above genuinely
    compares values, never NaN-vs-NaN everywhere."""
    series, factor = _synthetic_inputs(11)
    full = _numeric_columns(series, factor)
    for col in HV_COLUMNS:
        vals = full[col].iloc[list(_DENSE_CUTS)]
        assert np.isfinite(vals.to_numpy()).all(), f"{col} NaN at a dense cut"


def test_probe_detects_planted_lookahead() -> None:
    """The probe must FLAG known look-ahead — otherwise a green run is vacuous
    (the indicator-CI self-test, ported to this frame/delta machinery)."""
    series, _ = _synthetic_inputs(11)
    c = series["close_adj"]

    def planted(sub: pd.Series) -> dict[str, pd.Series]:
        return {
            "trailing_std": sub.rolling(10, min_periods=10).std(ddof=1),  # causal
            "centered_mean": sub.rolling(21, center=True, min_periods=1).mean(),  # look-ahead
            "fullsample_z": (sub - sub.mean()) / sub.std(),  # look-ahead
            "forward_shift": sub.shift(-3),  # look-ahead
        }

    full = planted(c)
    verdict: dict[str, bool] = {}
    for name, f_series in full.items():
        worst = 0.0
        for t in _DENSE_CUTS:
            cut_ts = series.index[t]
            t_series = planted(c.iloc[: t + 1])[name]
            worst = max(worst, _overlap_delta(f_series, t_series, cut_ts))
        verdict[name] = worst > TOL  # True == look-ahead detected

    assert verdict["trailing_std"] is False, "causal series wrongly flagged"
    assert verdict["centered_mean"] is True, "centered window not detected"
    assert verdict["fullsample_z"] is True, "full-sample normalization not detected"
    assert verdict["forward_shift"] is True, "forward index not detected"
