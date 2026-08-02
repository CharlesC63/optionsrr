"""Frozen-output regression pins for EVERY roster indicator (IND-3).

Before this suite only the two code-touched indicators (EmaFibStack, QuantPivots)
carried generation-pinned fixtures; the other 11 TOS + 8 TSP relied on
unit/spec/golden tests, so a subtle numeric refactor could drift their output
without any byte-level tripwire. This pins EVERY roster indicator (23 as of
2026-08-02: 15 TOS + 8 TSP — MovAvgExponential added by the operator-confirmed
Monster-MOMO EMA8 clarification; FibPocket added by the monster_momo encoding)
(``optionsr.indicators.tos.ALL_INDICATORS`` + ``.tsp.ALL_TSP_INDICATORS``): each
indicator's numeric sub-parts, computed on one deterministic frame, are frozen to
a committed CSV and CI-compared under the documented 1e-12 tolerance (NaN
positions must match exactly). The tolerance absorbs cross-platform pandas/libm
ULP differences (~2e-16) — four orders of magnitude below any real formula
change, which these pins exist to catch.

The pins freeze output AS GENERATED (the roster code is frozen; there is no
pre-refactor baseline to reproduce, unlike the EmaFibStack/QuantPivots pins).
Regenerate intentionally after a reviewed change with::

    PYTHONPATH=src python tests/indicators/test_output_regression_pins.py

which rewrites every fixture from the current implementation — review the diff
before committing.

This complements (does not replace) the two variant-specific regression pins in
``test_ema_fib_stack.py`` / ``test_quant_pivots.py``; those freeze specific
non-default presets against a pre-PR commit.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import ALL_INDICATORS as _TOS_INDICATORS
from optionsr.indicators.tsp import ALL_TSP_INDICATORS as _TSP_INDICATORS

_FIXTURE_DIR = Path(__file__).parent / "fixtures" / "output_pins"

#: (layer, indicator class) for every roster indicator, deterministic order.
_ROSTER: tuple[tuple[str, type], ...] = tuple(
    [("tos", c) for c in _TOS_INDICATORS] + [("tsp", c) for c in _TSP_INDICATORS]
)

_RTOL = 1e-12
_ATOL = 1e-12


def _canonical_frame(n: int = 900, seed: int = 20260720) -> pd.DataFrame:
    """One deterministic mixed-regime daily OHLCV frame for output pinning.

    Up-trend -> draw-down -> chop, long enough (n=900 ~ 3.6y business days) to
    clear every roster warmup (HiLo P1=99, SwingLevels look_forward=100, the
    True-Momentum weekly HTF cadence). ``numpy.default_rng`` (PCG64) is
    deterministic across platforms, so regeneration is reproducible.
    """
    rng = np.random.default_rng(seed)
    seg = n // 3
    base = np.concatenate(
        [
            np.linspace(100.0, 175.0, seg),
            np.linspace(175.0, 120.0, seg),
            120.0 + np.cumsum(rng.normal(0.0, 0.7, n - 2 * seg)) * 0.3,
        ]
    )
    close = base + rng.normal(0.0, 0.5, n)
    high = close + rng.uniform(0.2, 1.3, n)
    low = close - rng.uniform(0.2, 1.3, n)
    open_ = close + rng.normal(0.0, 0.3, n)
    high = np.maximum(high, np.maximum(open_, close))
    low = np.minimum(low, np.minimum(open_, close))
    volume = rng.integers(1_000_000, 3_000_000, n).astype(float)
    idx = pd.date_range("2021-01-04", periods=n, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


def _subpart_frame(res: IndicatorResult) -> pd.DataFrame:
    """``values`` + every NUMERIC metadata sub-part as float64 columns.

    Non-numeric metadata (e.g. categorical regime labels) is skipped — this pin
    guards numeric drift. Column order is stable (values first, then metadata
    insertion order), so the fixture is deterministic.
    """
    cols: dict[str, np.ndarray] = {"values": res.values.astype(float).to_numpy()}
    for k, s in res.metadata.items():
        if isinstance(s, pd.Series) and (
            pd.api.types.is_bool_dtype(s) or pd.api.types.is_numeric_dtype(s)
        ):
            cols[k] = s.astype(float).to_numpy()
    return pd.DataFrame(cols).reset_index(drop=True)


def _fixture_path(layer: str, cls: type) -> Path:
    return _FIXTURE_DIR / f"{layer}_{cls.__name__}.csv"


_FRAME = _canonical_frame()


def test_roster_pin_coverage_is_complete() -> None:
    """Non-vacuity: exactly one committed fixture per roster indicator, and the
    roster is the full 15 TOS + 8 TSP (guards a silently-shrunk roster/glob)."""
    assert len(_ROSTER) == 23, f"expected 23 roster indicators, got {len(_ROSTER)}"
    missing = [
        f"{layer}/{cls.__name__}"
        for layer, cls in _ROSTER
        if not _fixture_path(layer, cls).is_file()
    ]
    assert not missing, (
        f"no committed output-pin fixture for: {missing}. Regenerate with "
        "`python tests/indicators/test_output_regression_pins.py`."
    )
    # Every fixture on disk maps to a current roster member (no orphan pins).
    expected = {_fixture_path(layer, cls).name for layer, cls in _ROSTER}
    on_disk = {p.name for p in _FIXTURE_DIR.glob("*.csv")}
    assert on_disk == expected, f"fixture set drift: unexpected={on_disk - expected}"


@pytest.mark.parametrize(
    "layer,cls", _ROSTER, ids=[f"{layer}:{cls.__name__}" for layer, cls in _ROSTER]
)
def test_indicator_output_pinned(layer: str, cls: type) -> None:
    """Recomputed numeric output is byte-identical (to 1e-12) to the frozen CSV."""
    got = _subpart_frame(cls().compute(_FRAME))
    path = _fixture_path(layer, cls)
    want = pd.read_csv(path, float_precision="round_trip")
    assert list(got.columns) == list(want.columns), (
        f"{layer}/{cls.__name__}: sub-part columns changed "
        f"(got {list(got.columns)} vs pinned {list(want.columns)})"
    )
    assert len(got) == len(want), f"{layer}/{cls.__name__}: row count changed"
    for c in got.columns:
        g = got[c].to_numpy()
        w = want[c].to_numpy()
        np.testing.assert_array_equal(
            np.isnan(g), np.isnan(w), err_msg=f"{layer}/{cls.__name__}:{c} NaN mask drifted"
        )
        np.testing.assert_allclose(
            g, w, rtol=_RTOL, atol=_ATOL, err_msg=f"{layer}/{cls.__name__}:{c} value drifted"
        )


def _regenerate() -> None:
    """Rewrite every fixture from the current implementation (manual, reviewed)."""
    _FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    for layer, cls in _ROSTER:
        frame = _subpart_frame(cls().compute(_canonical_frame()))
        path = _fixture_path(layer, cls)
        frame.to_csv(path, index=False)
        print(f"wrote {path}  ({frame.shape[0]} rows x {frame.shape[1]} cols)")


if __name__ == "__main__":
    # Run with `PYTHONPATH=src` so the top-level optionsr imports resolve.
    _regenerate()
