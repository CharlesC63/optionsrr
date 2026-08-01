"""Hermetic tests for the iv_surface SCHEMA v2 derivation (LOCK-048 am-002 A1).

Constructive synthetic fixtures with closed-form answers exercise every new
estimator (IV_SURFACE_V2_SPEC.md §3 pins), the raw-SMV financing staging
(§4), the job rails (version-bump machinery, am-002 budget ceilings,
local-only ingress, sidecar resume), and the §6 validation harness. No
network, no real bucket, no real lake.
"""

from __future__ import annotations

import datetime as dt
import inspect
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from optionsr.ingest.orats.iv_surface import (
    IV_SURFACE_MANIFEST_KEY,
    derive_month_frame,
)
from optionsr.ingest.orats.iv_surface_v2 import (
    AM002_MAX_BYTES,
    AM002_MAX_REQUESTS,
    FINANCING_COLUMNS,
    MIN_DERIVATION_VERSION_V2,
    NEW_COLUMNS_V2,
    OUT_COLUMNS_V2,
    SCHEMA_VERSION_V2,
    Am002BudgetCeilingError,
    DOiState,
    SchemaVersionError,
    V2TrailingState,
    VolOfVolState,
    _borrow_30d,
    _validate_v2_frame,
    apply_smooth_vol_fallback,
    assemble_financing_month,
    attach_trailing_v2,
    bars_features,
    derive_month_frame_v2,
    discover_local_smv_zips,
    enforce_am002_budget_ceiling,
    extract_financing_day,
    load_financing_month,
    reconcile_orphans,
    run_derivation_v2,
    run_ticker_v2,
    sanitize_strikes,
    stage_financing_month,
)
from optionsr.ingest.orats.iv_surface_v2_validation import (
    V2_ACCEPTANCE,
    V2_GOLDEN_TICKERS,
    V2_MIN_GOLDEN_N,
    V2_RATE_CRITERIA,
    V2_RATE_HARD_CEILINGS,
    _golden_one,
    _pooled_rates,
    _recompute_vol_of_vol,
    _structural_checks,
    compute_parity_residual_30d,
    derive_local_series_v2,
    run_validation_v2,
)
from optionsr.ingest.orats.paths import MonthPartition
from optionsr.ingest.orats.strikes_transcode import SMV_HEADER
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

_BUCKET = "test-bucket"


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------


def _chain(
    trade_date: str,
    ticker: str,
    expir_date: str,
    legs: list[tuple[str, float, float, float, float, int]],
) -> pd.DataFrame:
    """One (trade_date, expiry) strikes slice: (type, delta, mid_iv, strike, gamma, oi)."""
    return pd.DataFrame(
        {
            "trade_date": trade_date,
            "ticker": ticker,
            "expir_date": expir_date,
            "option_type": [leg[0] for leg in legs],
            "delta": [leg[1] for leg in legs],
            "mid_iv": [leg[2] for leg in legs],
            "strike": [leg[3] for leg in legs],
            "gamma": [leg[4] for leg in legs],
            "open_interest": [leg[5] for leg in legs],
        }
    )


#: ATM at delta 0.50 == 0.20 (calls 0.6->0.22, 0.4->0.18); 25-delta call 0.16,
#: 25-delta put 0.19 -> skew_30d = 0.03 and rr25_30d = -0.03 by the §3.11 pin.
_STANDARD_LEGS: list[tuple[str, float, float, float, float, int]] = [
    ("C", 0.60, 0.22, 95.0, 0.05, 10),
    ("C", 0.40, 0.18, 100.0, 0.05, 10),
    ("C", 0.25, 0.16, 105.0, 0.04, 10),
    ("P", -0.25, 0.19, 95.0, 0.05, 10),
    ("P", -0.50, 0.21, 100.0, 0.05, 10),
]


def _standard_month(ticker: str = "AAA") -> pd.DataFrame:
    """Two trading days, one expiry 35/34 days out (flat-fallback 30d node)."""
    return pd.concat(
        [
            _chain("2024-01-02", ticker, "2024-02-06", _STANDARD_LEGS),
            _chain("2024-01-03", ticker, "2024-02-06", _STANDARD_LEGS),
        ],
        ignore_index=True,
    )


def _financing_frame(
    ticker: str, rows: list[tuple[str, str, float, float, float, float]]
) -> pd.DataFrame:
    """(trade_date, expir_date, spot, i_rate, div_rate, residual_rate) rows."""
    return pd.DataFrame(
        {
            "trade_date": [r[0] for r in rows],
            "ticker": ticker,
            "expir_date": [r[1] for r in rows],
            "spot": [r[2] for r in rows],
            "i_rate": [r[3] for r in rows],
            "div_rate": [r[4] for r in rows],
            "residual_rate": [r[5] for r in rows],
            "n_rows": 1,
            "n_residual_parsed": 1,
        }
    )[list(FINANCING_COLUMNS)]


def _flat_bars(end: str, periods: int = 30, close: float = 50.0, volume: float = 1e6):
    days = pd.bdate_range(end=end, periods=periods)
    return pd.DataFrame(
        {
            "trade_date": days.strftime("%Y-%m-%d"),
            "close": close,
            "volume": volume,
        }
    )


def _write_strikes_partition(
    lake_cache: Path, ticker: str, year: int, month: int, frame: pd.DataFrame
) -> Path:
    path = MonthPartition(ticker=ticker, source="strikes", year=year, month=month).local_path(
        lake_cache
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(path, index=False)
    return path


class _FakeS3:
    """Dict-backed S3 (get/head/put) that records every call per method."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.get_keys: list[str] = []
        self.head_keys: list[str] = []
        self.put_keys: list[str] = []

    def get_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        self.get_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        return {"Body": io.BytesIO(self.objects[Key])}

    def head_object(self, *, Bucket: str, Key: str) -> dict:  # noqa: N803
        import hashlib

        self.head_keys.append(Key)
        if Key not in self.objects:
            raise _no_such_key()
        blob = self.objects[Key]
        return {"ContentLength": len(blob), "ETag": f'"{hashlib.md5(blob).hexdigest()}"'}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> dict:  # noqa: N803
        self.put_keys.append(Key)
        self.objects[Key] = bytes(Body)
        return {}


def _no_such_key() -> Exception:
    exc = Exception("NoSuchKey")
    exc.response = {"Error": {"Code": "NoSuchKey"}}  # type: ignore[attr-defined]
    return exc


def _budget() -> S3Budget:
    return S3Budget(max_requests=10_000, max_bytes=10**9)


def _run_v2(fake: _FakeS3, lake: Path, staging: Path, **kw: object) -> dict[str, int]:
    return run_derivation_v2(
        [(2024, 1)],
        tickers=None,
        lake_cache=lake,
        staging_root=staging,
        financing_root=kw.pop("financing_root", None),  # type: ignore[arg-type]
        bars_loader=kw.pop("bars_loader", None),  # type: ignore[arg-type]
        budget=kw.pop("budget", None) or _budget(),  # type: ignore[arg-type]
        client_factory=lambda: fake,
        bucket=_BUCKET,
        **kw,  # type: ignore[arg-type]
    )


# --------------------------------------------------------------------------
# §2 input handling: sentinel masking + smooth-vol fallback
# --------------------------------------------------------------------------


def test_sanitize_masks_zero_and_negative_iv() -> None:
    legs = [
        ("C", 0.60, 0.22, 95.0, 0.05, 10),
        ("C", 0.40, 0.0, 100.0, 0.05, 10),  # O-0b sentinel: MISSING, not 0-vol
        ("C", 0.30, -0.5, 105.0, 0.05, 10),  # impossible: masked
    ]
    frame = _chain("2024-01-02", "AAA", "2024-02-06", legs)
    clean = sanitize_strikes(frame)
    assert clean["mid_iv"].isna().tolist() == [False, True, True]
    assert frame["mid_iv"].notna().all()  # input never mutated

    # Downstream: only the 0.6-delta call is usable; nearest-within-0.15 rule
    # serves ATM flat from it (|0.6 - 0.5| = 0.1 <= 0.15).
    out, _ = derive_month_frame_v2(frame)
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.22)


def test_smooth_vol_fallback_fills_only_degenerate_and_counts() -> None:
    legs = [
        ("C", 0.60, 0.22, 95.0, 0.05, 10),
        ("C", 0.40, 0.0, 100.0, 0.05, 10),  # masked -> then filled from smooth
        ("P", -0.50, 0.21, 100.0, 0.05, 10),  # healthy: never touched
    ]
    frame = _chain("2024-01-02", "AAA", "2024-02-06", legs)
    smooth = pd.DataFrame(
        {
            "trade_date": ["2024-01-02"],
            "ticker": ["AAA"],
            "expir_date": ["2024-02-06"],
            "strike": [100.0],
            "smooth_vol": [0.18],
        }
    )
    clean, n = apply_smooth_vol_fallback(sanitize_strikes(frame), smooth)
    assert n == 1
    assert clean.loc[1, "mid_iv"] == pytest.approx(0.18)
    assert clean.loc[2, "mid_iv"] == pytest.approx(0.21)

    out, n2 = derive_month_frame_v2(frame, smooth=smooth)
    assert n2 == 1
    # bracket restored: 0.6->0.22, 0.4->0.18 -> ATM exactly 0.20
    assert out["atm_iv_30d"].iloc[0] == pytest.approx(0.20)


# --------------------------------------------------------------------------
# §3.11 rr25 / §3.12 smile curvature / §3.15 vol spread
# --------------------------------------------------------------------------


def test_rr25_is_negative_skew_identity() -> None:
    out, _ = derive_month_frame_v2(_standard_month())
    assert out["skew_30d"].iloc[0] == pytest.approx(0.03)
    assert out["rr25_30d"].iloc[0] == pytest.approx(-0.03)
    # Private trailing-state inputs ride along until attach_trailing_v2 drops them.
    assert list(out.columns) == [*OUT_COLUMNS_V2, "_net_oi", "_total_oi"]


def test_rr25_nan_when_skew_nan() -> None:
    legs = [
        ("C", 0.60, 0.22, 95.0, 0.05, 10),
        ("C", 0.40, 0.18, 100.0, 0.05, 10),
        ("P", -0.80, 0.30, 80.0, 0.02, 10),  # no put near -0.25 -> skew NaN
    ]
    out, _ = derive_month_frame_v2(_chain("2024-01-02", "AAA", "2024-02-06", legs))
    assert math.isnan(out["skew_30d"].iloc[0])
    assert math.isnan(out["rr25_30d"].iloc[0])


def test_smile_curvature_recovers_constructed_quadratic() -> None:
    spot, a, b, c = 100.0, 0.20, 0.10, 3.0
    legs = []
    for k, delta in [(80.0, -0.12), (90.0, -0.25), (95.0, -0.35)]:  # OTM puts (K < spot)
        x = math.log(k / spot)
        legs.append(("P", delta, a + b * x + c * x * x, k, 0.03, 10))
    for k, delta in [(100.0, 0.50), (105.0, 0.38), (110.0, 0.27), (120.0, 0.12)]:  # OTM calls
        x = math.log(k / spot)
        legs.append(("C", delta, a + b * x + c * x * x, k, 0.03, 10))
    frame = _chain("2024-01-02", "AAA", "2024-02-01", legs)  # dte 30 exactly
    financing = _financing_frame("AAA", [("2024-01-02", "2024-02-01", spot, 0.05, 0.01, 0.0)])
    out, _ = derive_month_frame_v2(frame, financing=financing)
    assert out["smile_curv_30d"].iloc[0] == pytest.approx(c, rel=1e-6)


def test_smile_curvature_nan_without_spot_or_support() -> None:
    # No financing -> no spot -> NaN.
    out, _ = derive_month_frame_v2(_standard_month())
    assert math.isnan(out["smile_curv_30d"].iloc[0])
    # Spot present but only 4 qualifying strikes -> NaN (min 5).
    legs = [
        ("P", -0.25, 0.22, 90.0, 0.03, 10),
        ("P", -0.35, 0.21, 95.0, 0.03, 10),
        ("C", 0.50, 0.20, 100.0, 0.03, 10),
        ("C", 0.35, 0.21, 105.0, 0.03, 10),
    ]
    frame = _chain("2024-01-02", "AAA", "2024-02-01", legs)
    financing = _financing_frame("AAA", [("2024-01-02", "2024-02-01", 100.0, 0.05, 0.01, 0.0)])
    out, _ = derive_month_frame_v2(frame, financing=financing)
    assert math.isnan(out["smile_curv_30d"].iloc[0])


def test_vol_spread_oi_weighted_strike_matched() -> None:
    legs = [
        ("C", 0.50, 0.20, 100.0, 0.05, 10),
        ("P", -0.50, 0.18, 100.0, 0.05, 10),  # pair w=20, diff 0.02
        ("C", 0.35, 0.22, 105.0, 0.04, 5),
        ("P", -0.65, 0.21, 105.0, 0.04, 5),  # pair w=10, diff 0.01
        ("C", 0.90, 0.30, 90.0, 0.02, 100),
        ("P", -0.10, 0.29, 90.0, 0.02, 100),  # call delta 0.90 > 0.80 -> excluded
        ("C", 0.25, 0.25, 110.0, 0.03, 0),
        ("P", -0.75, 0.24, 110.0, 0.03, 0),  # w == 0 -> dropped
    ]
    out, _ = derive_month_frame_v2(_chain("2024-01-02", "AAA", "2024-02-01", legs))
    expected = (20 * 0.02 + 10 * 0.01) / 30
    assert out["vol_spread_30d"].iloc[0] == pytest.approx(expected)


def test_vol_spread_nan_without_qualifying_pair() -> None:
    legs = [("C", 0.50, 0.20, 100.0, 0.05, 10), ("P", -0.50, 0.18, 105.0, 0.05, 10)]
    out, _ = derive_month_frame_v2(_chain("2024-01-02", "AAA", "2024-02-01", legs))
    assert math.isnan(out["vol_spread_30d"].iloc[0])


# --------------------------------------------------------------------------
# §3.13 iv_rv_gap / §3.16 net_gamma_oi (bars-dependent)
# --------------------------------------------------------------------------


def test_iv_rv_gap_and_net_gamma_golden_with_flat_bars() -> None:
    legs = [
        ("C", 0.60, 0.20, 95.0, 0.05, 100),
        ("C", 0.40, 0.20, 100.0, 0.04, 50),
        ("P", -0.50, 0.21, 100.0, 0.04, 200),
    ]
    frame = _chain("2024-01-02", "AAA", "2024-02-06", legs)
    financing = _financing_frame("AAA", [("2024-01-02", "2024-02-06", 50.0, 0.05, 0.01, 0.02)])
    feats = bars_features(_flat_bars("2024-01-02"))  # rv = 0, dollar mean = 5e7 exactly
    out, _ = derive_month_frame_v2(frame, financing=financing, bars_feats=feats)

    # rv_21d of a constant close is exactly 0 -> gap == atm_iv_30d == 0.20
    assert out["iv_rv_gap_30d"].iloc[0] == pytest.approx(0.20)

    # G = (0.05*100 + 0.04*50 - 0.04*200) * 100 * 50^2 * 0.01 = -1.0 * 2500
    expected_gamma = (-1.0 * 100 * 50.0**2 * 0.01) / (50.0 * 1e6)
    assert out["net_gamma_oi"].iloc[0] == pytest.approx(expected_gamma)


def test_bar_dependent_columns_nan_without_bars() -> None:
    financing = _financing_frame("AAA", [("2024-01-02", "2024-02-06", 50.0, 0.05, 0.01, 0.02)])
    out, _ = derive_month_frame_v2(_standard_month(), financing=financing)
    assert out["iv_rv_gap_30d"].isna().all()
    assert out["net_gamma_oi"].isna().all()  # spot present, normalizer absent


def test_bars_features_rv_min_periods() -> None:
    feats = bars_features(_flat_bars("2024-01-02", periods=10))  # 9 returns < 15
    assert feats["rv_21d"].isna().all()
    assert feats["dollar_vol_mean_21d"].isna().iloc[:13].all() if len(feats) > 13 else True


# --------------------------------------------------------------------------
# §3.14 vol_of_vol / §3.17 d_oi_net (trailing state)
# --------------------------------------------------------------------------


def test_vol_of_vol_warmup_and_value() -> None:
    state = VolOfVolState()
    values = [0.20 + 0.001 * i for i in range(15)]
    results = [state.update(v) for v in values]
    assert all(math.isnan(r) for r in results[:14])  # < 15 obs -> NaN
    assert results[14] == pytest.approx(float(np.std(np.asarray(values), ddof=1)))
    # NaN day emits NaN and does not consume a window slot
    assert math.isnan(state.update(float("nan")))
    nxt = state.update(0.30)
    assert nxt == pytest.approx(float(np.std(np.asarray([*values, 0.30]), ddof=1)))


def test_d_oi_net_first_obs_nan_and_golden_value() -> None:
    state = DOiState()
    results = [state.update(net, 100.0) for net in [10.0] * 16]
    assert all(math.isnan(r) for r in results[:14])  # normalizer warm-up (15 of 21)
    assert math.isnan(results[0])  # first obs has no previous net
    assert results[15] == pytest.approx(0.0)  # net unchanged
    assert state.update(35.0, 100.0) == pytest.approx((35.0 - 10.0) / 100.0)


def test_attach_trailing_carries_state_and_drops_private_columns() -> None:
    state = V2TrailingState()
    frame1, _ = derive_month_frame_v2(_standard_month())
    out1 = attach_trailing_v2(frame1, state)
    assert list(out1.columns) == list(OUT_COLUMNS_V2)
    # d_oi state crossed into the next month: prev_net is now set.
    frame2, _ = derive_month_frame_v2(
        pd.concat([_chain("2024-02-01", "AAA", "2024-03-08", _STANDARD_LEGS)], ignore_index=True)
    )
    attach_trailing_v2(frame2, state)
    assert state.doi.prev_net is not None
    assert len(state.volvol.values) == 3  # three finite atm observations seen


# --------------------------------------------------------------------------
# §3.18/§3.19 event estimator
# --------------------------------------------------------------------------


def _event_chain(front_iv: float, next_iv: float) -> pd.DataFrame:
    legs_f = [("C", 0.60, front_iv, 95.0, 0.05, 10), ("C", 0.40, front_iv, 100.0, 0.05, 10)]
    legs_n = [("C", 0.60, next_iv, 95.0, 0.03, 10), ("C", 0.40, next_iv, 100.0, 0.03, 10)]
    return pd.concat(
        [
            _chain("2024-01-02", "AAA", "2024-01-12", legs_f),  # dte 10
            _chain("2024-01-02", "AAA", "2024-02-11", legs_n),  # dte 40
        ],
        ignore_index=True,
    )


def test_event_estimator_golden_kink() -> None:
    out, _ = derive_month_frame_v2(_event_chain(0.5, 0.3))
    tv_f, tv_n = 0.5**2 * 10, 0.3**2 * 40
    fwd = (tv_n - tv_f) / 30
    assert 0.5**2 >= 1.5 * fwd  # kink pin satisfied by construction
    expected_move = math.sqrt((tv_f - fwd * 10) / 365)
    assert out["implied_event_move"].iloc[0] == pytest.approx(expected_move)
    assert out["event_kink_days"].iloc[0] == pytest.approx(10.0)


def test_event_estimator_no_kink_is_nan_not_zero() -> None:
    # Flat term structure: atm_f^2 == fwd -> ratio 1.0 < 1.5 -> NO event signal.
    out, _ = derive_month_frame_v2(_event_chain(0.2, 0.2))
    assert math.isnan(out["implied_event_move"].iloc[0])
    assert math.isnan(out["event_kink_days"].iloc[0])


def test_event_estimator_needs_two_expiries() -> None:
    out, _ = derive_month_frame_v2(_standard_month())
    assert out["implied_event_move"].isna().all()
    assert out["event_kink_days"].isna().all()


# --------------------------------------------------------------------------
# §3.20 borrow_30d
# --------------------------------------------------------------------------


def test_borrow_linear_interpolation_between_brackets() -> None:
    trade = dt.date(2024, 1, 2)
    fin = _financing_frame(
        "AAA",
        [
            ("2024-01-02", "2024-01-22", 100.0, 0.05, 0.01, 0.02),  # dte 20
            ("2024-01-02", "2024-02-11", 100.0, 0.05, 0.01, 0.04),  # dte 40
        ],
    )
    assert _borrow_30d(fin, trade) == pytest.approx(0.03)


def test_borrow_flat_fallback_and_out_of_window() -> None:
    trade = dt.date(2024, 1, 2)
    fin_44 = _financing_frame("AAA", [("2024-01-02", "2024-02-15", 100.0, 0.05, 0.01, 0.05)])
    assert _borrow_30d(fin_44, trade) == pytest.approx(0.05)  # dte 44 in [20, 45]
    fin_50 = _financing_frame("AAA", [("2024-01-02", "2024-02-21", 100.0, 0.05, 0.01, 0.05)])
    assert math.isnan(_borrow_30d(fin_50, trade))  # dte 50 outside the flat window


def test_borrow_nan_without_financing_or_residuals() -> None:
    assert math.isnan(_borrow_30d(None, dt.date(2024, 1, 2)))
    fin = _financing_frame("AAA", [("2024-01-02", "2024-01-22", 100.0, 0.05, 0.01, float("nan"))])
    assert math.isnan(_borrow_30d(fin, dt.date(2024, 1, 2)))


def test_borrow_via_month_derivation() -> None:
    fin = _financing_frame(
        "AAA",
        [
            ("2024-01-02", "2024-01-22", 100.0, 0.05, 0.01, 0.02),
            ("2024-01-02", "2024-02-11", 100.0, 0.05, 0.01, 0.04),
        ],
    )
    out, _ = derive_month_frame_v2(_standard_month(), financing=fin)
    assert out["borrow_30d"].iloc[0] == pytest.approx(0.03)
    assert math.isnan(out["borrow_30d"].iloc[1])  # 2024-01-03 has no financing rows


# --------------------------------------------------------------------------
# §4 raw-SMV financing staging (local zips only)
# --------------------------------------------------------------------------


def _smv_row(ticker: str, **over: str) -> dict[str, str]:
    base = {
        "ticker": ticker, "cOpra": "", "pOpra": "", "stkPx": "50", "expirDate": "02/06/2024",
        "yte": "0.1", "strike": "95", "cVolu": "1", "cOi": "10", "pVolu": "1", "pOi": "5",
        "cBidPx": "1.0", "cValue": "1.1", "cAskPx": "1.2", "pBidPx": "0.9", "pValue": "1.0",
        "pAskPx": "1.1", "cBidIv": "0.2", "cMidIv": "0.21", "cAskIv": "0.22",
        "smoothSmvVol": "0.2", "pBidIv": "0.2", "pMidIv": "0.21", "pAskIv": "0.22",
        "iRate": "5.0", "divRate": "1.0", "residualRateData": "2.0",
        "delta": "0.5", "gamma": "0.05", "theta": "-0.01", "vega": "0.1", "rho": "0.01",
        "phi": "-0.01", "driftlessTheta": "-0.01", "extVol": "0.2", "extCTheo": "1.0",
        "extPTheo": "1.0", "spot_px": "50", "trade_date": "01/02/2024",
    }  # fmt: skip
    base.update(over)
    return base


def _smv_zip_bytes(rows: list[dict[str, str]]) -> bytes:
    lines = [",".join(SMV_HEADER)]
    lines.extend(",".join(row[c] for c in SMV_HEADER) for row in rows)
    sink = io.BytesIO()
    with zipfile.ZipFile(sink, "w") as zf:
        zf.writestr("smv.csv", "\n".join(lines) + "\n")
    return sink.getvalue()


def test_extract_financing_day_percent_to_decimal_and_medians() -> None:
    from optionsr.ingest.orats.strikes_transcode import read_smv_zip

    rows = [
        _smv_row("AAA", strike="95", residualRateData="2.0"),
        _smv_row("AAA", strike="100", residualRateData="4.0"),
        _smv_row("AAA", strike="105", residualRateData=""),  # unparseable -> NaN
        _smv_row("BBB", stkPx="80", iRate="4.0", divRate="0.0", residualRateData="1.0"),
    ]
    fin = extract_financing_day(read_smv_zip(_smv_zip_bytes(rows)))
    assert list(fin.columns) == list(FINANCING_COLUMNS)
    aaa = fin[fin["ticker"] == "AAA"].iloc[0]
    assert aaa["i_rate"] == pytest.approx(0.05)  # 5.0 percent -> 0.05
    assert aaa["div_rate"] == pytest.approx(0.01)
    assert aaa["residual_rate"] == pytest.approx(0.03)  # median of 0.02, 0.04
    assert aaa["spot"] == pytest.approx(50.0)
    assert int(aaa["n_rows"]) == 3 and int(aaa["n_residual_parsed"]) == 2
    bbb = fin[fin["ticker"] == "BBB"].iloc[0]
    assert bbb["residual_rate"] == pytest.approx(0.01)


def test_financing_staging_sidecar_resume_and_bad_zip_heals(tmp_path: Path) -> None:
    smv_root = tmp_path / "smv"
    staging = tmp_path / "financing"
    (smv_root / "2024").mkdir(parents=True)
    good = _smv_zip_bytes([_smv_row("AAA")])
    (smv_root / "2024" / "ORATS_SMV_Strikes_20240102.zip").write_bytes(good)
    (smv_root / "2024" / "ORATS_SMV_Strikes_20240103.zip").write_bytes(b"not a zip")

    zips = discover_local_smv_zips(smv_root)
    assert set(zips) == {dt.date(2024, 1, 2), dt.date(2024, 1, 3)}

    sidecar = stage_financing_month(2024, 1, zip_paths=zips, staging_root=staging)
    assert set(sidecar.days_staged) == {"2024-01-02"}
    assert "2024-01-03" in sidecar.days_failed  # loud, never silent

    # Resume: the staged day is NOT re-read (delete the source to prove it);
    # the failed day retries and HEALS once the source is repaired.
    (smv_root / "2024" / "ORATS_SMV_Strikes_20240102.zip").unlink()
    day3 = _smv_zip_bytes([_smv_row("AAA", trade_date="01/03/2024")])
    (smv_root / "2024" / "ORATS_SMV_Strikes_20240103.zip").write_bytes(day3)
    zips = discover_local_smv_zips(smv_root)
    sidecar = stage_financing_month(2024, 1, zip_paths=zips, staging_root=staging)
    assert set(sidecar.days_staged) == {"2024-01-02", "2024-01-03"}
    assert sidecar.days_failed == {}

    out = assemble_financing_month(2024, 1, staging_root=staging)
    assert out is not None and out.name == "financing_2024-01.parquet"
    aaa = load_financing_month("AAA", 2024, 1, staging_root=staging)
    assert aaa is not None and set(aaa["trade_date"]) == {"2024-01-02", "2024-01-03"}
    assert load_financing_month("ZZZ", 2024, 1, staging_root=staging) is None


# --------------------------------------------------------------------------
# Job rails: version-bump machinery, budget ceilings, doctrine, resume
# --------------------------------------------------------------------------


def test_min_derivation_version_pinned() -> None:
    # Spec §1: the manifest already records v1 (2022+) and v2 (deep window)
    # partitions; the SCHEMA-v2 derivation publishes strictly above both.
    assert MIN_DERIVATION_VERSION_V2 == 3
    assert SCHEMA_VERSION_V2 == 2


def test_run_ticker_v2_refuses_below_min_version(tmp_path: Path) -> None:
    with pytest.raises(SchemaVersionError, match="derivation_version >= 3"):
        run_ticker_v2(
            "AAA",
            [(2024, 1)],
            lake_cache=tmp_path,
            staging_root=tmp_path / "staging",
            financing_root=None,
            bars_loader=None,
            budget=_budget(),
            client=_FakeS3(),
            bucket=_BUCKET,
            derivation_version=2,
            recorded_versions={},
        )


def test_am002_budget_ceiling_enforced() -> None:
    enforce_am002_budget_ceiling(
        S3Budget(max_requests=AM002_MAX_REQUESTS, max_bytes=AM002_MAX_BYTES)
    )  # exactly at the ceiling is allowed
    with pytest.raises(Am002BudgetCeilingError, match="Condition 2"):
        enforce_am002_budget_ceiling(S3Budget(max_requests=AM002_MAX_REQUESTS + 1, max_bytes=1))
    with pytest.raises(Am002BudgetCeilingError, match="Condition 2"):
        enforce_am002_budget_ceiling(S3Budget(max_requests=1, max_bytes=AM002_MAX_BYTES + 1))


def test_run_derivation_v2_refuses_oversized_budget(tmp_path: Path) -> None:
    with pytest.raises(Am002BudgetCeilingError):
        _run_v2(
            _FakeS3(),
            tmp_path / "lake",
            tmp_path / "staging",
            budget=S3Budget(max_requests=AM002_MAX_REQUESTS + 1, max_bytes=1),
        )


def test_am002_ceiling_constants_pinned() -> None:
    assert AM002_MAX_REQUESTS == 4_000_000  # LOCK-048 am-003 A1
    assert AM002_MAX_BYTES == 30 * 10**9  # decimal GB — the conservative reading (am-003)


def test_run_derivation_v2_publishes_v2_schema_and_manifest(tmp_path: Path) -> None:
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    totals = _run_v2(fake, lake, staging)
    assert totals["published"] == 1

    part = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1)
    df = pd.read_parquet(io.BytesIO(fake.objects[part.s3_key("historical")]))
    assert list(df.columns) == list(OUT_COLUMNS_V2)
    assert df["rr25_30d"].iloc[0] == pytest.approx(-0.03)
    assert df["borrow_30d"].isna().all()  # no financing staged -> NaN, never fetched
    assert part.s3_key("historical", manifest=True) in fake.objects

    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert list(uni.columns) == [
        "ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version", "schema_version",
    ]  # fmt: skip
    row = uni[uni["ticker"] == "AAA"].iloc[0]
    assert int(row["derivation_version"]) == MIN_DERIVATION_VERSION_V2
    assert int(row["schema_version"]) == SCHEMA_VERSION_V2

    # Done record discloses provenance counters (spec §2/§4).
    done = json.loads((staging / "AAA.json").read_text())
    assert done["months"]["2024-01"]["n_days_financing"] == 0
    assert done["months"]["2024-01"]["n_smooth_substituted"] == 0


def test_v2_bump_over_recorded_v1_partition_is_authorized(tmp_path: Path) -> None:
    """Version-bump machinery: existing v1/v2 rows + different bytes -> v3 may
    overwrite (explicit bump); the same-version overwrite stays forbidden."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()

    part = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1)
    data_key = part.s3_key("historical")
    fake.objects[data_key] = b"old-v1-partition-bytes"
    manifest = pd.DataFrame(
        {"ticker": ["AAA"], "yyyy": [2024], "mm": [1], "n_days": [2], "n_rows": [2],
         "derivation_version": [1]}
    )  # fmt: skip
    sink = io.BytesIO()
    manifest.to_parquet(sink, index=False)
    fake.objects[IV_SURFACE_MANIFEST_KEY] = sink.getvalue()

    totals = _run_v2(fake, lake, staging)  # derivation_version defaults to 3 > 1
    assert totals["published"] == 1
    assert fake.objects[data_key] != b"old-v1-partition-bytes"
    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert uni.loc[uni["ticker"] == "AAA", "derivation_version"].tolist() == [3]
    assert uni.loc[uni["ticker"] == "AAA", "schema_version"].tolist() == [2]


def test_same_version_different_bytes_still_refused(tmp_path: Path) -> None:
    """R3' semantics untouched by containment: a same-version different-bytes
    republish is still REFUSED (never overwritten) — the refusal is recorded
    per-ticker instead of aborting the whole run."""
    lake = tmp_path / "lake"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run_v2(fake, lake, tmp_path / "staging1")
    part_key = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1).s3_key(
        "historical"
    )
    published_blob = fake.objects[part_key]

    changed = _standard_month("AAA")
    changed["mid_iv"] = changed["mid_iv"] + 0.01
    _write_strikes_partition(lake, "AAA", 2024, 1, changed)
    totals = _run_v2(fake, lake, tmp_path / "staging2")  # still version 3 -> refuse
    assert totals["errored"] == 1 and totals["published"] == 0
    assert "DerivationVersionError" in totals["errored_tickers"]["AAA"]
    assert fake.objects[part_key] == published_blob  # bytes never overwritten
    totals = _run_v2(fake, lake, tmp_path / "staging3", derivation_version=4)
    assert totals["published"] == 1


def test_local_only_doctrine_and_resume(tmp_path: Path) -> None:
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    fake = _FakeS3()
    _run_v2(fake, lake, staging)
    assert set(fake.get_keys) <= {IV_SURFACE_MANIFEST_KEY}  # zero data GETs

    puts_before = len(fake.put_keys)
    totals = _run_v2(fake, lake, staging)
    assert totals["skipped_done"] == 1 and totals["published"] == 0
    assert fake.put_keys[puts_before:] == [IV_SURFACE_MANIFEST_KEY]


def test_validate_v2_frame_enforces_exact_column_pin() -> None:
    frame, _ = derive_month_frame_v2(_standard_month())
    frame = attach_trailing_v2(frame, V2TrailingState())
    _validate_v2_frame(frame)  # exact pin + shared schema gate: OK
    with pytest.raises(ValueError, match="pinned"):
        _validate_v2_frame(frame[list(reversed(list(frame.columns)))])


def test_v1_ten_column_frame_still_passes_shared_schema_gate() -> None:
    """Audit compatibility: v1 partitions written before the re-derivation
    stay valid (v2 columns are dtype_map-only, NOT required_columns)."""
    from optionsr.ingest.orats.schemas import validate_dataframe

    v1 = derive_month_frame(
        _standard_month()[["trade_date", "ticker", "expir_date", "option_type", "delta", "mid_iv"]]
    )
    validate_dataframe(v1, "iv_surface")


def test_new_columns_tuple_matches_schema_dtype_map() -> None:
    from optionsr.ingest.orats.schemas import get_schema

    schema = get_schema("iv_surface")
    for col in NEW_COLUMNS_V2:
        assert schema.dtype_map[col] == "float64"
        assert col in schema.allow_all_nan_columns
        assert col not in schema.required_columns


# --------------------------------------------------------------------------
# Resume fixes: per-ticker containment, merge cadence, orphan reconciliation
# (the #298 whole-run abort ratchet — the 2026-07-17 dv3 run aborted at
# 411/12,252 tickers with ZERO coverage-manifest rows merged)
# --------------------------------------------------------------------------


def test_orphan_probe_contained_and_trailing_merge_still_runs(tmp_path: Path) -> None:
    """Defect (a): an R3' orphan probe (DerivationVersionError) must be recorded
    per-ticker, not abort the run — the abort stranded every collected coverage
    row, manufacturing MORE orphans on each resume. The healthy ticker still
    publishes and the trailing merge still lands its manifest row."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    _write_strikes_partition(lake, "BBB", 2024, 1, _standard_month("BBB"))
    fake = _FakeS3()
    orphan_key = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1).s3_key(
        "historical"
    )
    fake.objects[orphan_key] = b"orphan-bytes-from-a-crashed-run"  # no manifest row anywhere

    totals = _run_v2(fake, lake, staging)

    assert totals["errored"] == 1
    assert list(totals["errored_tickers"]) == ["AAA"]
    assert "DerivationVersionError" in totals["errored_tickers"]["AAA"]
    assert totals["published"] == 1  # BBB still landed
    # R3' untouched: the orphan bytes were never overwritten.
    assert fake.objects[orphan_key] == b"orphan-bytes-from-a-crashed-run"
    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert uni["ticker"].tolist() == ["BBB"]  # trailing merge fired despite the error


def test_abort_still_merges_collected_rows(tmp_path: Path) -> None:
    """Defect (a): a run-level abort (here an operator interrupt) must still
    merge the already-collected coverage rows — the finally-merge is what
    bounds the orphan-manufacture window."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    _write_strikes_partition(lake, "BBB", 2024, 1, _standard_month("BBB"))
    fake = _FakeS3()

    def _interrupt_on_bbb(ticker: str) -> pd.DataFrame | None:
        if ticker == "BBB":
            raise KeyboardInterrupt
        return None

    with pytest.raises(KeyboardInterrupt):
        _run_v2(fake, lake, staging, bars_loader=_interrupt_on_bbb)
    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    assert uni["ticker"].tolist() == ["AAA"]


def test_budget_halt_is_not_contained(tmp_path: Path) -> None:
    """R4 guard: containment never degrades a budget HALT to skip-and-continue."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    _write_strikes_partition(lake, "AAA", 2024, 1, _standard_month("AAA"))
    _write_strikes_partition(lake, "BBB", 2024, 1, _standard_month("BBB"))
    # 1 manifest GET + AAA (HEAD + 2 PUTs) = 4; BBB's HEAD is request 5, its
    # first PUT would be request 6 -> HALT mid-roster.
    budget = S3Budget(max_requests=5, max_bytes=10**9)
    with pytest.raises(S3BudgetExceededError):
        _run_v2(_FakeS3(), lake, staging, budget=budget)


def test_merge_cadence_default_is_50() -> None:
    """Defect (b): at cadence 500 the 2026-07-17 abort at ticker 411 had merged
    NOTHING — every published partition became an orphan. 50 bounds the loss."""
    assert inspect.signature(run_derivation_v2).parameters["merge_every"].default == 50


def test_merge_cadence_fires_mid_run_and_counts_errored_tickers(tmp_path: Path) -> None:
    """Defect (b): the mid-run merge fires on cadence, counting errored tickers
    toward the window (their earlier months may already be published)."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    for ticker in ("AAA", "BBB", "CCC"):
        _write_strikes_partition(lake, ticker, 2024, 1, _standard_month(ticker))
    fake = _FakeS3()
    orphan_key = MonthPartition(ticker="AAA", source="iv_surface", year=2024, month=1).s3_key(
        "historical"
    )
    fake.objects[orphan_key] = b"orphan-bytes-from-a-crashed-run"

    totals = _run_v2(fake, lake, staging, merge_every=2)

    assert totals["errored"] == 1 and totals["published"] == 2
    # One mid-run merge after 2 processed tickers (AAA errored + BBB), one trailing.
    assert fake.put_keys.count(IV_SURFACE_MANIFEST_KEY) == 2


def _orphaned_state(tmp_path: Path, tickers: tuple[str, ...]) -> tuple[_FakeS3, Path, Path]:
    """Publish ``tickers`` fully, then delete the coverage manifest — the
    2026-07-17 abort state: partitions + sidecars + done records in place,
    ZERO manifest rows."""
    lake, staging = tmp_path / "lake", tmp_path / "staging"
    for ticker in tickers:
        _write_strikes_partition(lake, ticker, 2024, 1, _standard_month(ticker))
    fake = _FakeS3()
    _run_v2(fake, lake, staging)
    del fake.objects[IV_SURFACE_MANIFEST_KEY]
    return fake, lake, staging


def test_reconcile_orphans_adopts_only_sidecar_verified_rows(tmp_path: Path) -> None:
    """Defect (c): reconciliation rebuilds coverage rows from the per-partition
    sidecars WITHOUT re-deriving or re-PUTting; a missing/malformed sidecar or
    a missing parquet is recorded, never adopted (R3' integrity)."""
    fake, _, staging = _orphaned_state(tmp_path, ("AAA", "BBB", "CCC", "DDD"))

    def _keys(ticker: str) -> tuple[str, str]:
        part = MonthPartition(ticker=ticker, source="iv_surface", year=2024, month=1)
        return part.s3_key("historical"), part.s3_key("historical", manifest=True)

    del fake.objects[_keys("BBB")[1]]  # sidecar missing
    fake.objects[_keys("CCC")[1]] = b"{not-json"  # sidecar malformed
    del fake.objects[_keys("DDD")[0]]  # parquet missing (sidecar intact)
    fake.get_keys.clear()
    fake.put_keys.clear()

    budget = _budget()
    summary = reconcile_orphans(
        staging_root=staging, budget=budget, client_factory=lambda: fake, bucket=_BUCKET
    )

    assert summary["adopted"] == 1
    assert summary["sidecar_missing"] == 1
    assert summary["sidecar_malformed"] == 1
    assert summary["parquet_missing"] == 1
    assert set(summary["failures"]) == {_keys("BBB")[0], _keys("CCC")[0], _keys("DDD")[0]}

    uni = pd.read_parquet(io.BytesIO(fake.objects[IV_SURFACE_MANIFEST_KEY]))
    row = uni.iloc[0]
    assert uni["ticker"].tolist() == ["AAA"]
    assert (int(row["yyyy"]), int(row["mm"])) == (2024, 1)
    assert (int(row["n_days"]), int(row["n_rows"])) == (2, 2)
    assert int(row["derivation_version"]) == MIN_DERIVATION_VERSION_V2
    assert int(row["schema_version"]) == SCHEMA_VERSION_V2

    # Metadata-only by construction: no partition PUTs, no data-parquet GETs.
    assert set(fake.put_keys) == {IV_SURFACE_MANIFEST_KEY}
    assert all(k == IV_SURFACE_MANIFEST_KEY or k.endswith(".manifest.json") for k in fake.get_keys)
    # R4: 1 manifest GET + 4 sidecar GETs + 2 HEADs (AAA ok, DDD missing) +
    # merge GET/PUT — all charged.
    assert budget.requests == 9


def test_reconcile_orphans_is_idempotent(tmp_path: Path) -> None:
    fake, _, staging = _orphaned_state(tmp_path, ("AAA",))
    first = reconcile_orphans(
        staging_root=staging, budget=_budget(), client_factory=lambda: fake, bucket=_BUCKET
    )
    assert first["adopted"] == 1 and first["already_recorded"] == 0
    puts_before = len(fake.put_keys)
    second = reconcile_orphans(
        staging_root=staging, budget=_budget(), client_factory=lambda: fake, bucket=_BUCKET
    )
    assert second["adopted"] == 0 and second["already_recorded"] == 1
    assert len(fake.put_keys) == puts_before  # nothing to merge -> no manifest PUT


def test_reconcile_orphans_enforces_am002_ceiling(tmp_path: Path) -> None:
    with pytest.raises(Am002BudgetCeilingError):
        reconcile_orphans(
            staging_root=tmp_path,
            budget=S3Budget(max_requests=AM002_MAX_REQUESTS + 1, max_bytes=1),
            client_factory=_FakeS3,
            bucket=_BUCKET,
        )


# --------------------------------------------------------------------------
# §6 validation harness
# --------------------------------------------------------------------------


def test_v2_acceptance_criteria_pinned_verbatim() -> None:
    """Spec-§6 tripwire — changing any criterion is a conscious LOCK event."""
    assert V2_MIN_GOLDEN_N == 100
    assert V2_GOLDEN_TICKERS == ("SPY", "QQQ")
    assert V2_ACCEPTANCE == {
        "rr25_skew_identity_max_abs": 1e-9,
        "iv_rv_gap_identity_max_abs": 1e-9,
        "vol_of_vol_identity_max_abs": 1e-9,
        "iv_rv_gap_pre_bars_violations": 0.0,
        "borrow_median_abs_max": 0.25,
        "borrow_median_abs_min": 1e-5,
        "borrow_parity_median_abs_diff_max": 0.05,
        "borrow_parity_min_n": 50.0,
        "financing_coverage_rate_min": 0.90,
        "bars_coverage_rate_min": 0.90,
        "atm_masking_drift_rate_max": 0.02,
    }
    assert V2_RATE_CRITERIA == {
        "vol_spread_abs_gt_0p5_rate": 0.01,
        "smile_curv_abs_gt_50_rate": 0.01,
        "net_gamma_abs_gt_10_rate": 0.02,
        "d_oi_net_abs_gt_5_rate": 0.01,
        "event_kink_detection_rate": 0.35,
        "event_move_out_of_range_rate": 0.005,
        "event_kink_days_out_of_range_rate": 0.0,
        "rr25_abs_gt_1_rate": 0.01,
    }
    assert V2_RATE_HARD_CEILINGS == {"event_kink_detection_rate": 0.60}


def _synthetic_golden(n: int = 120) -> tuple[pd.DataFrame, dict[str, float], pd.Series]:
    """A consistent (derived, rv_map, parity) triple that passes every check."""
    days = pd.bdate_range("2024-01-02", periods=n).strftime("%Y-%m-%d")
    atm = pd.Series([0.20 + 0.001 * (i % 7) for i in range(n)])
    rv = 0.15
    skew = pd.Series([0.03] * n)
    volvol = pd.Series(_recompute_vol_of_vol(atm))  # identity by construction
    derived = pd.DataFrame(
        {
            "trade_date": days,
            "ticker": "SPY",
            "atm_iv_30d": atm,
            "atm_iv_60d": atm,
            "atm_iv_90d": atm,
            "skew_30d": skew,
            "term_slope_30_90": 0.0,
            "iv_pctile_1y": float("nan"),
            "n_expiries_used_30d": 2,
            "atm_support_30d": 4,
            "rr25_30d": -skew,
            "smile_curv_30d": 1.0,
            "iv_rv_gap_30d": atm - rv,
            "vol_of_vol_30d": volvol,
            "vol_spread_30d": 0.005,
            "net_gamma_oi": 0.1,
            "d_oi_net_1d": 0.01,
            "implied_event_move": float("nan"),
            "event_kink_days": float("nan"),
            "borrow_30d": 0.01,
        }
    )
    rv_map = {d: rv for d in days}
    parity = pd.Series(0.011, index=days)  # |borrow - parity| = 0.001 <= 0.05
    return derived, rv_map, parity


def test_golden_checks_pass_on_consistent_synthetic_series() -> None:
    derived, rv_map, parity = _synthetic_golden()
    failures: list[str] = []
    out = _golden_one(
        "SPY",
        derived=derived,
        rv_by_date=rv_map,
        parity_by_date=parity,
        window_end=dt.date(2024, 6, 30),
        failures=failures,
    )
    assert failures == []
    assert out["rr25_skew_identity"]["n"] == 120
    assert out["financing_coverage_rate"]["rate"] == pytest.approx(1.0)
    assert out["bars_coverage_rate"]["rate"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda d, rv, p: d.assign(rr25_30d=d["skew_30d"]), "V2-A1"),  # sign flip
        (lambda d, rv, p: d.assign(iv_rv_gap_30d=d["iv_rv_gap_30d"] + 0.01), "V2-A2"),
        (lambda d, rv, p: d.assign(vol_of_vol_30d=d["vol_of_vol_30d"] * 2), "V2-A3"),
        (lambda d, rv, p: d.assign(borrow_30d=5.0), "V2-B1"),  # percent-scale mixup
        (lambda d, rv, p: d.assign(borrow_30d=float("nan"), smile_curv_30d=float("nan")), "V2-E1"),
    ],
)
def test_golden_checks_fail_on_broken_column(mutate, expected: str) -> None:
    derived, rv_map, parity = _synthetic_golden()
    failures: list[str] = []
    _golden_one(
        "SPY",
        derived=mutate(derived, rv_map, parity),
        rv_by_date=rv_map,
        parity_by_date=parity,
        window_end=dt.date(2024, 6, 30),
        failures=failures,
    )
    assert any(expected in f for f in failures), failures


def test_golden_vacuous_identity_is_a_fail() -> None:
    """n below V2_MIN_GOLDEN_N must FAIL, not vacuously pass (spec §6 n-floor)."""
    derived, rv_map, parity = _synthetic_golden(n=50)
    failures: list[str] = []
    _golden_one(
        "SPY",
        derived=derived,
        rv_by_date=rv_map,
        parity_by_date=parity,
        window_end=dt.date(2024, 6, 30),
        failures=failures,
    )
    assert any("V2-A1" in f for f in failures)


def test_golden_pre_bars_finite_gap_is_a_violation() -> None:
    derived, rv_map, parity = _synthetic_golden()
    derived = derived.copy()
    derived.loc[0, "trade_date"] = "2015-06-01"  # finite gap before the boundary
    failures: list[str] = []
    _golden_one(
        "SPY",
        derived=derived,
        rv_by_date=rv_map,
        parity_by_date=parity,
        window_end=dt.date(2024, 6, 30),
        failures=failures,
    )
    assert any("V2-A4" in f for f in failures)


def test_parity_crosscheck_binds_and_fails_on_divergence() -> None:
    derived, rv_map, _ = _synthetic_golden()
    far_parity = pd.Series(0.30, index=derived["trade_date"])  # |diff| = 0.29 > 0.05
    failures: list[str] = []
    _golden_one(
        "SPY",
        derived=derived,
        rv_by_date=rv_map,
        parity_by_date=far_parity,
        window_end=dt.date(2024, 6, 30),
        failures=failures,
    )
    assert any("V2-B2" in f for f in failures)


def test_pooled_rates_warn_below_hard_and_fail_at_hard() -> None:
    n = 1000
    base = {
        "vol_spread_30d": 0.01,
        "smile_curv_30d": 1.0,
        "net_gamma_oi": 0.1,
        "d_oi_net_1d": 0.01,
        "implied_event_move": float("nan"),
        "event_kink_days": float("nan"),
        "rr25_30d": 0.02,
    }
    pooled = pd.DataFrame({k: [v] * n for k, v in base.items()})
    # 2% of vol_spread rows absurd: above stated 1%, below hard 3% -> warning.
    pooled.loc[: n // 50 - 1, "vol_spread_30d"] = 0.9
    failures: list[str] = []
    warnings: list[str] = []
    out = _pooled_rates(pooled, failures, warnings)
    assert failures == []
    assert any("vol_spread_abs_gt_0p5_rate" in w for w in warnings)
    assert out["vol_spread_abs_gt_0p5_rate"]["rate"] == pytest.approx(0.02)

    # 4% absurd -> >= 3x stated -> hard fail.
    pooled.loc[: n // 25 - 1, "vol_spread_30d"] = 0.9
    failures = []
    _pooled_rates(pooled, failures, [])
    assert any("vol_spread_abs_gt_0p5_rate" in f for f in failures)


def test_pooled_kink_rate_uses_explicit_ceiling_not_3x() -> None:
    n = 1000
    pooled = pd.DataFrame(
        {
            "vol_spread_30d": [0.01] * n,
            "smile_curv_30d": [1.0] * n,
            "net_gamma_oi": [0.1] * n,
            "d_oi_net_1d": [0.01] * n,
            "implied_event_move": [0.05] * n,  # kink on EVERY row
            "event_kink_days": [10.0] * n,
            "rr25_30d": [0.02] * n,
        }
    )
    failures: list[str] = []
    out = _pooled_rates(pooled, failures, [])
    assert out["event_kink_detection_rate"]["hard_fail_at"] == 0.60
    assert any("event_kink_detection_rate" in f for f in failures)  # 1.0 >= 0.60


def test_pooled_kink_days_zero_tolerance() -> None:
    pooled = pd.DataFrame(
        {
            "vol_spread_30d": [0.01, 0.01],
            "smile_curv_30d": [1.0, 1.0],
            "net_gamma_oi": [0.1, 0.1],
            "d_oi_net_1d": [0.01, 0.01],
            "implied_event_move": [0.05, 0.05],
            "event_kink_days": [10.0, 50.0],  # 50 outside [1, 45]
            "rr25_30d": [0.02, 0.02],
        }
    )
    failures: list[str] = []
    _pooled_rates(pooled, failures, [])
    assert any("event_kink_days_out_of_range_rate" in f for f in failures)


def test_structural_checks_catch_warmup_violations() -> None:
    days = pd.bdate_range("2024-01-02", periods=20).strftime("%Y-%m-%d")
    pooled = pd.DataFrame(
        {
            "ticker": "AAA",
            "trade_date": days,
            "atm_iv_30d": 0.2,
            "vol_of_vol_30d": [0.01] + [float("nan")] * 19,  # finite on obs 1 (< 15)
            "d_oi_net_1d": [0.5] + [float("nan")] * 19,  # finite FIRST obs
            "iv_pctile_1y": float("nan"),
        }
    )
    failures: list[str] = []
    out = _structural_checks(pooled, failures)
    assert out["volvol_warmup_violations"] == 1
    assert out["d_oi_first_obs_violations"] == 1
    assert len(failures) == 2


def test_compute_parity_residual_golden(tmp_path: Path) -> None:
    """Constructed chain with a known implied rate: residual = i - q - y exactly."""
    lake = tmp_path / "lake"
    financing_root = tmp_path / "financing"
    financing_root.mkdir()
    spot, strike, dte = 100.0, 100.0, 30
    y = 0.03
    body = strike * math.exp(-y * dte / 365.0)  # S - C + P must equal this
    c_mid = 2.0 + (spot - body)  # C - P = S - body with P = 2.0
    frame = pd.DataFrame(
        {
            "trade_date": ["2024-01-02", "2024-01-02"],
            "ticker": "SPY",
            "expir_date": "2024-02-01",  # dte 30
            "option_type": ["C", "P"],
            "strike": strike,
            "delta": [0.5, -0.5],
            "bid": [c_mid, 2.0],
            "ask": [c_mid, 2.0],
            "mid_iv": 0.2,
            "gamma": 0.05,
            "theta": -0.01,
            "vega": 0.1,
            "open_interest": 10,
            "volume": 1,
        }
    )
    _write_strikes_partition(lake, "SPY", 2024, 1, frame)
    fin = _financing_frame("SPY", [("2024-01-02", "2024-02-01", spot, 0.05, 0.01, 0.02)])
    fin.to_parquet(financing_root / "financing_2024-01.parquet", index=False)

    series = compute_parity_residual_30d(
        "SPY",
        start=dt.date(2024, 1, 1),
        end=dt.date(2024, 1, 31),
        lake_cache=lake,
        financing_root=financing_root,
    )
    assert series.index.tolist() == ["2024-01-02"]
    assert series.iloc[0] == pytest.approx(0.05 - 0.01 - y, abs=1e-12)


def test_derive_local_series_v2_smoke(tmp_path: Path) -> None:
    lake = tmp_path / "lake"
    _write_strikes_partition(lake, "SPY", 2024, 1, _standard_month("SPY"))
    out = derive_local_series_v2(
        "SPY",
        start=dt.date(2024, 1, 1),
        end=dt.date(2024, 1, 31),
        lake_cache=lake,
        financing_root=None,
        bars_loader=None,
    )
    assert list(out.columns) == list(OUT_COLUMNS_V2)
    assert len(out) == 2


def test_run_validation_v2_fails_closed_and_writes_report(tmp_path: Path) -> None:
    out_json = tmp_path / "report" / "iv_surface_v2_validation.json"
    result = run_validation_v2(
        lake_cache=tmp_path / "empty_lake",
        financing_root=None,
        bars_loader=None,
        start=dt.date(2024, 1, 1),
        end=dt.date(2024, 12, 31),
        out_json=out_json,
    )
    assert not result.passed
    report = json.loads(out_json.read_text())
    assert report["passed"] is False
    assert report["acceptance"] == {k: v for k, v in V2_ACCEPTANCE.items()}
    assert any("SPY" in f for f in report["failures"])
    assert report["consistency"]["n_tickers"] == 0
