"""Golden-vector tests for the canonical EMA Fib Stack (no TOS original).

There is no ThinkScript ground truth for this indicator (its ``StackedEMAs``
source was not uploaded — flagged to the operator), so these tests pin the
**canonical spec**: each sub-part is checked for shape/dtype, a hand-computed
value or a structural invariant, and NaN/warmup behaviour.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from optionsr.indicators._base import IndicatorResult
from optionsr.indicators.tos import _primitives as P
from optionsr.indicators.tos.ema_fib_stack import EmaFibStack, EmaFibStackParams

LOOKBACKS = (8, 13, 21, 34, 55, 89)
EMA_KEYS = [f"ema_{lb}" for lb in LOOKBACKS]
BOOL_KEYS = [
    "bull_aligned",
    "bear_aligned",
    "all_rising",
    "all_falling",
    "bull_onset",
    "bear_onset",
]
ALL_META_KEYS = EMA_KEYS + BOOL_KEYS + ["state"]


def _frame(close: np.ndarray) -> pd.DataFrame:
    close = np.asarray(close, dtype=float)
    return pd.DataFrame(
        {
            "open": close,
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.full(len(close), 1000.0),
        }
    )


def _rising(n: int = 200) -> pd.DataFrame:
    # strong, accelerating uptrend so close leads and the ladder stacks bullishly
    return _frame(100.0 + np.cumsum(np.linspace(0.5, 2.5, n)))


def _falling(n: int = 200) -> pd.DataFrame:
    return _frame(400.0 - np.cumsum(np.linspace(0.5, 2.5, n)))


# --- structure ---------------------------------------------------------------


def test_result_shape_and_keys():
    df = _rising()
    res = EmaFibStack().compute(df)
    assert isinstance(res, IndicatorResult)
    assert res.name == "EMA Fib Stack"
    assert res.values is res.metadata["state"]
    assert set(res.metadata) == set(ALL_META_KEYS)
    for k in ALL_META_KEYS:
        assert len(res.metadata[k]) == len(df)
        assert res.metadata[k].index.equals(df.index)
    assert res.params["lookbacks"] == LOOKBACKS


def test_dtypes_are_numeric():
    res = EmaFibStack().compute(_rising())
    for k in EMA_KEYS:
        assert res.metadata[k].dtype == np.float64
    for k in BOOL_KEYS + ["state"]:
        assert res.metadata[k].dtype == np.int64


def test_emas_match_primitive_exactly():
    df = _rising()
    res = EmaFibStack().compute(df)
    for lb in LOOKBACKS:
        expected = P.ema(df["close"].astype(float), lb)
        np.testing.assert_allclose(res.metadata[f"ema_{lb}"].to_numpy(), expected.to_numpy())


def test_emas_have_no_nan_warmup():
    # P.ema is seeded at bar 0 (TOS back-fill), so EMAs are defined everywhere.
    res = EmaFibStack().compute(_rising())
    for lb in LOOKBACKS:
        assert res.metadata[f"ema_{lb}"].notna().all()


# --- bull / bear alignment (hand-checked, mutually exclusive) -----------------


def test_bull_aligned_in_strong_uptrend_and_exclusive():
    res = EmaFibStack().compute(_rising())
    bull = res.metadata["bull_aligned"]
    bear = res.metadata["bear_aligned"]
    # late in a sustained accelerating uptrend the ladder is fully bull-stacked
    assert bull.iloc[-1] == 1
    assert bear.iloc[-1] == 0
    # bull and bear can never both be true
    assert (bull & bear).sum() == 0


def test_bear_aligned_is_inverse_in_downtrend():
    res = EmaFibStack().compute(_falling())
    assert res.metadata["bear_aligned"].iloc[-1] == 1
    assert res.metadata["bull_aligned"].iloc[-1] == 0


def test_bull_alignment_matches_explicit_ladder_definition():
    df = _rising()
    res = EmaFibStack().compute(df)
    close = df["close"].astype(float)
    e = [res.metadata[k] for k in EMA_KEYS]
    expected = close > e[0]
    for fast, slow in zip(e[:-1], e[1:], strict=False):
        expected = expected & (fast > slow)
    np.testing.assert_array_equal(
        res.metadata["bull_aligned"].to_numpy(), expected.astype("int64").to_numpy()
    )


# --- ladder slope ------------------------------------------------------------


def test_all_rising_true_late_in_uptrend_false_at_bar0():
    res = EmaFibStack().compute(_rising())
    rising = res.metadata["all_rising"]
    assert rising.iloc[0] == 0  # no prior bar -> undefined -> False
    assert rising.iloc[-1] == 1  # every EMA sloping up


def test_all_falling_true_late_in_downtrend():
    res = EmaFibStack().compute(_falling())
    falling = res.metadata["all_falling"]
    assert falling.iloc[0] == 0
    assert falling.iloc[-1] == 1


def test_rising_and_falling_mutually_exclusive():
    res = EmaFibStack().compute(_rising())
    assert (res.metadata["all_rising"] & res.metadata["all_falling"]).sum() == 0


# --- onset -------------------------------------------------------------------


def test_bull_onset_is_single_false_to_true_transition():
    # construct a series that flips from down to up exactly once
    down = 400.0 - np.cumsum(np.linspace(0.5, 2.5, 120))
    up = down[-1] + np.cumsum(np.linspace(0.5, 2.5, 200))
    df = _frame(np.concatenate([down, up]))
    res = EmaFibStack().compute(df)
    bull = res.metadata["bull_aligned"]
    onset = res.metadata["bull_onset"]
    # onset is 1 exactly where bull goes 0 -> 1
    expected = (bull.astype(bool) & ~bull.astype(bool).shift(1, fill_value=False)).astype("int64")
    np.testing.assert_array_equal(onset.to_numpy(), expected.to_numpy())
    # at least one onset occurred, and onset implies bull is true there
    assert onset.sum() >= 1
    assert ((onset == 1) <= (bull == 1)).all()


def test_onset_zero_when_no_alignment_ever():
    # tight oscillation -> never a clean full stack
    df = _frame(100.0 + np.sin(np.arange(150)) * 0.3)
    res = EmaFibStack().compute(df)
    # whatever alignment occurs, onsets must equal the explicit transition count
    bull = res.metadata["bull_aligned"].astype(bool)
    expected = (bull & ~bull.shift(1, fill_value=False)).astype("int64")
    np.testing.assert_array_equal(res.metadata["bull_onset"].to_numpy(), expected.to_numpy())


# --- state -------------------------------------------------------------------


def test_state_encodes_regime():
    bull_res = EmaFibStack().compute(_rising())
    bear_res = EmaFibStack().compute(_falling())
    assert bull_res.metadata["state"].iloc[-1] == 1
    assert bear_res.metadata["state"].iloc[-1] == -1
    # state is exactly +1 iff bull, -1 iff bear, else 0
    s = bull_res.metadata["state"]
    bull = bull_res.metadata["bull_aligned"]
    bear = bull_res.metadata["bear_aligned"]
    assert ((s == 1) == (bull == 1)).all()
    assert ((s == -1) == (bear == 1)).all()
    assert ((s == 0) == ((bull == 0) & (bear == 0))).all()
    assert set(np.unique(s.to_numpy())) <= {-1, 0, 1}


# --- params / causality ------------------------------------------------------


def test_custom_lookbacks_change_ema_keys():
    params = EmaFibStackParams(lookbacks=(5, 10))
    res = EmaFibStack(params).compute(_rising())
    assert "ema_5" in res.metadata and "ema_10" in res.metadata
    assert "ema_8" not in res.metadata


def test_causal_prefix_invariance():
    # value at bar t must not change when future bars are appended/removed.
    df = _rising(180)
    full = EmaFibStack().compute(df)
    cut = 130
    prefix = EmaFibStack().compute(df.iloc[:cut].copy())
    for k in ALL_META_KEYS:
        np.testing.assert_allclose(
            prefix.metadata[k].to_numpy(),
            full.metadata[k].iloc[:cut].to_numpy(),
            err_msg=f"non-causal leakage in {k}",
        )


def test_validates_missing_columns():
    bad = pd.DataFrame({"close": [1.0, 2.0, 3.0]})
    with pytest.raises(ValueError):
        EmaFibStack().compute(bad)


# --- named presets (PR-IND-GAPS-040 item 3; operator decision 2026-06-09) ------
# `fib_full` (8/13/21/34/55/89) is the DEFAULT and must stay byte-identical to
# the pre-PR behaviour (regression-pinned below). `zone_8_13_21` is the Squeeze
# Ultra entry-zone ribbon. `RAF_8_21_34_55_89` is recorded as a defined-but-
# inactive candidate (RAF Pro deck stack: 8/21/34/55/89 — no 13).

ZONE_LOOKBACKS = (8, 13, 21)
ZONE_EMA_KEYS = [f"ema_{lb}" for lb in ZONE_LOOKBACKS]


def test_fib_full_preset_is_the_default():
    from optionsr.indicators.tos.ema_fib_stack import RAF_8_21_34_55_89

    assert EmaFibStackParams.fib_full() == EmaFibStackParams()
    assert EmaFibStackParams.fib_full().lookbacks == LOOKBACKS
    assert EmaFibStackParams.zone_8_13_21().lookbacks == ZONE_LOOKBACKS
    # the RAF candidate is recorded but NOT active anywhere by default
    assert RAF_8_21_34_55_89 == (8, 21, 34, 55, 89)
    assert 13 not in RAF_8_21_34_55_89
    assert EmaFibStackParams().lookbacks != RAF_8_21_34_55_89


def test_zone_preset_exposes_exactly_three_emas_plus_states():
    res = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(_rising())
    expected_keys = set(ZONE_EMA_KEYS) | set(BOOL_KEYS) | {"state"}
    assert set(res.metadata) == expected_keys
    assert res.params["lookbacks"] == ZONE_LOOKBACKS


def test_zone_preset_emas_match_primitive_exactly():
    df = _rising()
    res = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df)
    for lb in ZONE_LOOKBACKS:
        expected = P.ema(df["close"].astype(float), lb)
        np.testing.assert_allclose(res.metadata[f"ema_{lb}"].to_numpy(), expected.to_numpy())


def test_zone_preset_ladder_matches_three_ema_definition():
    df = _rising()
    res = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df)
    close = df["close"].astype(float)
    e = [res.metadata[k] for k in ZONE_EMA_KEYS]
    expected = (close > e[0]) & (e[0] > e[1]) & (e[1] > e[2])
    np.testing.assert_array_equal(
        res.metadata["bull_aligned"].to_numpy(), expected.astype("int64").to_numpy()
    )


def test_full_stack_alignment_implies_zone_alignment():
    """The 8/13/21 zone ladder is a prefix of the full fib ladder: full ⇒ zone."""
    df = _rising(260)
    full = EmaFibStack().compute(df)
    zone = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df)
    assert ((full.metadata["bull_aligned"] == 1) <= (zone.metadata["bull_aligned"] == 1)).all()
    assert ((full.metadata["bear_aligned"] == 1) <= (zone.metadata["bear_aligned"] == 1)).all()


def test_raf_candidate_computes_but_stays_inactive():
    from optionsr.indicators.tos.ema_fib_stack import RAF_8_21_34_55_89

    res = EmaFibStack(EmaFibStackParams(lookbacks=RAF_8_21_34_55_89)).compute(_rising())
    assert "ema_13" not in res.metadata
    assert {f"ema_{lb}" for lb in RAF_8_21_34_55_89} <= set(res.metadata)
    # default construction is untouched by the candidate's existence
    assert EmaFibStack().params.lookbacks == LOOKBACKS


def test_zone_preset_causal_prefix_invariance():
    df = _rising(180)
    full = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df)
    cut = 130
    prefix = EmaFibStack(EmaFibStackParams.zone_8_13_21()).compute(df.iloc[:cut].copy())
    for k in ZONE_EMA_KEYS + BOOL_KEYS + ["state"]:
        np.testing.assert_allclose(
            prefix.metadata[k].to_numpy(),
            full.metadata[k].iloc[:cut].to_numpy(),
            err_msg=f"non-causal leakage in {k}",
        )


# --- fib_full regression pin: byte-identical to the pre-PR implementation -----
# PR-IND-GAPS-040 acceptance criterion 1. The fixture was generated by running
# the UNMODIFIED implementation (main @ d23f6e3, before this PR's edits) on the
# deterministic frame from `_regression_frame()`, and was independently
# re-verified BIT-FOR-BIT against a clean checkout of d23f6e3 on the generating
# platform (macOS arm64). The CI comparison allows a 1e-12 tolerance because
# pandas/libm ewm kernels differ by up to 1 ULP (~2e-16) across platforms —
# four orders of magnitude below any real formula or ribbon change, which this
# pin exists to catch. NaN positions must still match exactly.

_FIXTURE_DIR = __import__("pathlib").Path(__file__).parent / "fixtures"
_FIB_FULL_REGRESSION_CSV = _FIXTURE_DIR / "regression_ema_fib_stack_fib_full.csv"


def _regression_frame(n: int = 900) -> pd.DataFrame:
    """Deterministic mixed-regime daily OHLCV frame (seeded) for output pinning."""
    rng = np.random.default_rng(20260610)
    seg = n // 3
    base = np.concatenate(
        [
            np.linspace(100.0, 160.0, seg),
            np.linspace(160.0, 120.0, seg),
            120.0 + np.cumsum(rng.normal(0.0, 0.6, n - 2 * seg)) * 0.3,
        ]
    )
    close = base + rng.normal(0.0, 0.5, n)
    high = close + rng.uniform(0.2, 1.2, n)
    low = close - rng.uniform(0.2, 1.2, n)
    open_ = close + rng.normal(0.0, 0.3, n)
    high = np.maximum(high, np.maximum(open_, close))
    low = np.minimum(low, np.minimum(open_, close))
    volume = rng.integers(1_000_000, 3_000_000, n).astype(float)
    idx = pd.date_range("2021-01-04", periods=n, freq="B")
    return pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )


def _subpart_frame(res) -> pd.DataFrame:
    """values + every metadata sub-part as float64 columns, in stable order."""
    cols = {"values": res.values.astype(float)}
    for k, s in res.metadata.items():
        cols[k] = s.astype(float)
    return pd.DataFrame(cols).reset_index(drop=True)


def test_fib_full_default_output_pinned_byte_identical_to_pre_pr():
    res = EmaFibStack().compute(_regression_frame())
    got = _subpart_frame(res)
    want = pd.read_csv(_FIB_FULL_REGRESSION_CSV, float_precision="round_trip")
    assert list(got.columns) == list(want.columns)
    for c in got.columns:
        g = got[c].to_numpy()
        w = want[c].to_numpy()
        np.testing.assert_array_equal(np.isnan(g), np.isnan(w), err_msg=f"{c} NaN mask drifted")
        np.testing.assert_allclose(g, w, rtol=1e-12, atol=1e-12, err_msg=f"sub-part {c} drifted")


def test_fib_full_preset_output_identical_to_default():
    df = _regression_frame(300)
    a = _subpart_frame(EmaFibStack().compute(df))
    b = _subpart_frame(EmaFibStack(EmaFibStackParams.fib_full()).compute(df))
    for c in a.columns:
        np.testing.assert_array_equal(a[c].to_numpy(), b[c].to_numpy(), err_msg=c)
