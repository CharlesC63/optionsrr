"""iv_surface SCHEMA v2 validation harness — pre-declared acceptance criteria.

Operationalizes IV_SURFACE_V2_SPEC.md §6 (LOCK-048 am-002 A3.1): every
criterion was declared BEFORE any v2 partition write; the post-merge
validation run (and the always-on in-process gate before any publish) must
pass ALL of them or the run stops with nothing published. Thresholds are
criteria, not caveats — the v1 harness convention
(:mod:`optionsr.ingest.orats.iv_surface_validation`).

All checks compute from LOCAL data only (zero S3 traffic):

* **Golden identity + scale checks (V2-A/B/E/F)** — SPY + QQQ derived
  locally; identities recomputed by the harness from the published columns
  and independent inputs. Each golden check requires
  ``n >= V2_MIN_GOLDEN_N`` joined finite rows (a vacuous identity pass is
  itself a FAIL), except V2-B2 which pins its own ``n >= 50`` and the
  day-share checks (V2-A4/E1/E2).
* **V2-B2 parity cross-check binds BY DEFAULT**: the harness computes the
  parity-implied borrow residual itself from the local strikes lake (bid/ask
  mids) + the staged financing tables (:func:`compute_parity_residual_30d`)
  whenever ``financing_root`` is provided; ``parity_fn`` remains an
  injectable seam for hermetic tests.
* **Pooled internal-consistency rates (V2-C)** — the deterministic 25-ticker
  sample (v1 ``_consistency_sample`` rule), each REPORTED at its stated rate
  and HARD-failed at 3x (v1 convention). Exceptions: zero-stated rates are
  hard (any violation fails) and ``event_kink_detection_rate`` carries an
  explicit hard ceiling (:data:`V2_RATE_HARD_CEILINGS`) because 3x its
  stated rate would exceed 1.0 and never bind.
* **Structural warm-up/boundary checks (V2-D)** — zero-tolerance.

Every stat lands in
``optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json``.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.ingest.orats.iv_surface import PCTILE_WINDOW
from optionsr.ingest.orats.iv_surface_v2 import (
    BORROW_MIN_DTE,
    NEAREST_30D_TARGET,
    OUT_COLUMNS_V2,
    STRIKES_READ_COLUMNS_V2,
    VOLVOL_MIN_PERIODS,
    VOLVOL_WINDOW,
    V2TrailingState,
    attach_trailing_v2,
    bars_features,
    derive_month_frame_v2,
    load_financing_month,
    load_smooth_month,
)
from optionsr.ingest.orats.paths import MonthPartition, iter_months

__all__ = [
    "PARITY_CALL_DELTA_HI",
    "PARITY_CALL_DELTA_LO",
    "V2_ACCEPTANCE",
    "V2_GOLDEN_TICKERS",
    "V2_MIN_GOLDEN_N",
    "V2_RATE_CRITERIA",
    "V2_RATE_HARD_CEILINGS",
    "V2ValidationResult",
    "compute_parity_residual_30d",
    "derive_local_series_v2",
    "run_validation_v2",
]

logger = logging.getLogger("optionsr.ingest.orats.iv_surface_v2_validation")

# --------------------------------------------------------------------------
# PRE-DECLARED acceptance criteria (IV_SURFACE_V2_SPEC.md §6 — pinned verbatim
# by tests/ingest/orats/test_iv_surface_v2.py; FAIL = STOP, never a caveat).
# --------------------------------------------------------------------------

V2_GOLDEN_TICKERS: tuple[str, ...] = ("SPY", "QQQ")

#: Minimum joined finite rows per golden check (spec §6): fewer means the
#: identity was not actually exercised — a vacuous pass is a FAIL.
V2_MIN_GOLDEN_N = 100

#: Golden identity / scale / cross-check thresholds (spec §6 V2-A/B/E/F).
V2_ACCEPTANCE: dict[str, float] = {
    "rr25_skew_identity_max_abs": 1e-9,  # V2-A1
    "iv_rv_gap_identity_max_abs": 1e-9,  # V2-A2
    "vol_of_vol_identity_max_abs": 1e-9,  # V2-A3
    "iv_rv_gap_pre_bars_violations": 0.0,  # V2-A4 (finite rows before 2016-08-01)
    "borrow_median_abs_max": 0.25,  # V2-B1 upper (decimal scale guard)
    "borrow_median_abs_min": 1e-5,  # V2-B1 lower (percent/decimal mixup guard)
    "borrow_parity_median_abs_diff_max": 0.05,  # V2-B2
    "borrow_parity_min_n": 50.0,  # V2-B2 (joined days; fewer = FAIL)
    "financing_coverage_rate_min": 0.90,  # V2-E1
    "bars_coverage_rate_min": 0.90,  # V2-E2 (post-2016-08 subwindow)
    "atm_masking_drift_rate_max": 0.02,  # V2-F1 (share of days moved > 0.005)
}

#: Pooled rates (spec §6 V2-C): each REPORTED at its stated rate, HARD-failed
#: at V2_RATE_HARD_FAIL_MULTIPLIER x stated. Zero-stated rates are hard.
V2_RATE_CRITERIA: dict[str, float] = {
    "vol_spread_abs_gt_0p5_rate": 0.01,  # V2-C1
    "smile_curv_abs_gt_50_rate": 0.01,  # V2-C2
    "net_gamma_abs_gt_10_rate": 0.02,  # V2-C3
    "d_oi_net_abs_gt_5_rate": 0.01,  # V2-C4
    "event_kink_detection_rate": 0.35,  # V2-C5 (explicit ceiling below)
    "event_move_out_of_range_rate": 0.005,  # V2-C6 (outside (0, 1))
    "event_kink_days_out_of_range_rate": 0.0,  # V2-C7 (outside [1, 45]; hard)
    "rr25_abs_gt_1_rate": 0.01,  # V2-C8
}
V2_RATE_HARD_FAIL_MULTIPLIER = 3.0

#: Explicit hard ceilings overriding the 3x rule where 3x stated would exceed
#: 1.0 and never bind (spec §6): a kink on > 60% of pooled name-days means the
#: 1.5x ratio pin is detecting term-structure noise, not events.
V2_RATE_HARD_CEILINGS: dict[str, float] = {
    "event_kink_detection_rate": 0.60,  # V2-C5
}

V2_CONSISTENCY_SAMPLE_SIZE = 25
V2_CONSISTENCY_MIN_MONTHS = 24
_PRE_BARS_BOUNDARY = "2016-08-01"  # V2-A4/E2 (bars floor 2016-07-05 + rv warm-up)

#: V2-B2 parity pair filter (spec §6): call delta in [0.35, 0.65] at the
#: nearest-30d expiry.
PARITY_CALL_DELTA_LO = 0.35
PARITY_CALL_DELTA_HI = 0.65
_DAYS_PER_YEAR = 365.0

#: Strikes columns the parity cross-check reads (mid prices + deltas).
_PARITY_READ_COLUMNS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "expir_date",
    "option_type",
    "strike",
    "delta",
    "bid",
    "ask",
)

BarsLoader = Callable[[str], pd.DataFrame | None]


@dataclass(frozen=True)
class V2ValidationResult:
    passed: bool
    report: dict


# --------------------------------------------------------------------------
# Local derivation (validation-side; mirrors run_ticker_v2's data flow)
# --------------------------------------------------------------------------


def derive_local_series_v2(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    lake_cache: Path,
    financing_root: Path | None,
    bars_loader: BarsLoader | None,
    use_smooth_vol_fallback: bool = False,
) -> pd.DataFrame:
    """Derive the full v2 series for one ticker from LOCAL inputs only.

    Fresh trailing state at ``start`` (pass a lead window and trim when warmed
    trailing columns are needed — the v1 convention). Absent local months are
    skipped; absent financing/bars degrade columns to NaN exactly as the job
    does. ``use_smooth_vol_fallback`` MUST match the publish run's flag so the
    gate validates the same estimator configuration it authorises (spec §6).
    """
    state = V2TrailingState()
    feats = bars_features(bars_loader(ticker)) if bars_loader is not None else None
    frames: list[pd.DataFrame] = []
    for year, month in iter_months(start, end):
        path = MonthPartition(ticker=ticker, source="strikes", year=year, month=month).local_path(
            lake_cache
        )
        if not path.is_file():
            continue
        strikes = pd.read_parquet(path, columns=list(STRIKES_READ_COLUMNS_V2))
        if strikes.empty:
            continue
        financing = (
            load_financing_month(ticker, year, month, staging_root=financing_root)
            if financing_root is not None
            else None
        )
        smooth = (
            load_smooth_month(ticker, year, month, staging_root=financing_root)
            if (use_smooth_vol_fallback and financing_root is not None)
            else None
        )
        frame, _ = derive_month_frame_v2(
            strikes, financing=financing, bars_feats=feats, smooth=smooth
        )
        frames.append(attach_trailing_v2(frame, state))
    if not frames:
        return pd.DataFrame(columns=list(OUT_COLUMNS_V2))
    out = pd.concat(frames, ignore_index=True)
    dates = pd.to_datetime(out["trade_date"]).dt.date
    return out.loc[(dates >= start) & (dates <= end)].reset_index(drop=True)


# --------------------------------------------------------------------------
# V2-B2 parity cross-check (default binding; spec §6)
# --------------------------------------------------------------------------


def _parity_day_residual(day: pd.DataFrame, fin_day: pd.DataFrame, trade_date: dt.date) -> float:
    """One day's parity-implied borrow residual at the nearest-30d expiry.

    Pinned (spec §6 V2-B2): among expiries with dte >= BORROW_MIN_DTE carrying
    at least one qualifying pair, pick min |dte - 30| (ties smaller). A pair
    qualifies when call and put share the strike, call delta in
    [PARITY_CALL_DELTA_LO, PARITY_CALL_DELTA_HI], both mids finite > 0, and
    S - C_mid + P_mid > 0. Then per pair
    ``y = -ln((S - C_mid + P_mid)/K) / (dte/365)`` and the day residual is
    ``median(i_rate - div_rate - y)`` — the parity-implied borrow under the
    standard convention (positive = borrow cost), sign-matched to the vendor
    residual pin (spec §3.20; a vendor sign-convention mismatch fails V2-B2
    loudly on the real run, which is the pin's job).
    """
    fin = fin_day.set_index("expir_date")
    spots = pd.to_numeric(fin_day["spot"], errors="coerce").dropna()
    if not len(spots):
        return float("nan")
    spot = float(spots.median())
    if not math.isfinite(spot) or spot <= 0.0:
        return float("nan")

    best: tuple[int, int, str] | None = None
    residuals_by_expiry: dict[str, list[float]] = {}
    for ed, exp in day.groupby("expir_date", sort=True):
        ed_s = str(ed)
        dte = (dt.date.fromisoformat(ed_s) - trade_date).days
        if dte < BORROW_MIN_DTE or ed_s not in fin.index:
            continue
        i_rate_raw = fin.at[ed_s, "i_rate"]
        div_rate_raw = fin.at[ed_s, "div_rate"]
        if pd.isna(i_rate_raw) or pd.isna(div_rate_raw):
            continue
        i_rate, div_rate = float(i_rate_raw), float(div_rate_raw)
        calls = exp[exp["option_type"] == "C"].set_index("strike")
        puts = exp[exp["option_type"] == "P"].set_index("strike")
        residuals: list[float] = []
        for k in calls.index.intersection(puts.index):
            c = calls.loc[k]
            p = puts.loc[k]
            c_delta = float(c["delta"]) if pd.notna(c["delta"]) else float("nan")
            if not (PARITY_CALL_DELTA_LO <= c_delta <= PARITY_CALL_DELTA_HI):
                continue
            c_mid = (float(c["bid"]) + float(c["ask"])) / 2.0
            p_mid = (float(p["bid"]) + float(p["ask"])) / 2.0
            if not (math.isfinite(c_mid) and math.isfinite(p_mid) and c_mid > 0 and p_mid > 0):
                continue
            body = spot - c_mid + p_mid
            if body <= 0.0:
                continue
            y = -math.log(body / float(k)) / (dte / _DAYS_PER_YEAR)
            residuals.append(i_rate - div_rate - y)
        if residuals:
            residuals_by_expiry[ed_s] = residuals
            key = (abs(dte - NEAREST_30D_TARGET), dte, ed_s)
            if best is None or key < best:
                best = key
    if best is None:
        return float("nan")
    return float(np.median(residuals_by_expiry[best[2]]))


def compute_parity_residual_30d(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    lake_cache: Path,
    financing_root: Path,
) -> pd.Series:
    """Series[trade_date -> parity-implied borrow residual] from LOCAL inputs.

    The harness's INDEPENDENT recompute for V2-B2: strikes bid/ask mids from
    the local lake, spot + vendor i_rate/div_rate from the staged financing
    tables. Days without a qualifying expiry/pair are simply absent.
    """
    out: dict[str, float] = {}
    for year, month in iter_months(start, end):
        path = MonthPartition(ticker=ticker, source="strikes", year=year, month=month).local_path(
            lake_cache
        )
        if not path.is_file():
            continue
        financing = load_financing_month(ticker, year, month, staging_root=financing_root)
        if financing is None or financing.empty:
            continue
        strikes = pd.read_parquet(path, columns=list(_PARITY_READ_COLUMNS))
        if strikes.empty:
            continue
        fin_by_day = {str(td): g for td, g in financing.groupby("trade_date", sort=True)}
        for td, day in strikes.groupby("trade_date", sort=True):
            td_s = str(td)
            fin_day = fin_by_day.get(td_s)
            if fin_day is None:
                continue
            residual = _parity_day_residual(day, fin_day, dt.date.fromisoformat(td_s))
            if math.isfinite(residual):
                out[td_s] = residual
    return pd.Series(out, dtype=float)


# --------------------------------------------------------------------------
# Golden checks (V2-A / V2-B / V2-E / V2-F)
# --------------------------------------------------------------------------


def _recompute_vol_of_vol(atm: pd.Series) -> list[float]:
    """Independent spec-§3.14 recompute: trailing 21 finite obs, min 15, ddof=1."""
    window: list[float] = []
    out: list[float] = []
    for x in atm.astype(float):
        if not math.isfinite(x):
            out.append(float("nan"))
            continue
        window.append(x)
        if len(window) > VOLVOL_WINDOW:
            del window[: len(window) - VOLVOL_WINDOW]
        out.append(
            float(np.std(np.asarray(window), ddof=1))
            if len(window) >= VOLVOL_MIN_PERIODS
            else float("nan")
        )
    return out


def _max_abs(a: pd.Series, b: pd.Series) -> tuple[float, int]:
    joined = pd.DataFrame({"a": a.astype(float), "b": b.astype(float)}).dropna()
    if joined.empty:
        return float("nan"), 0
    return float((joined["a"] - joined["b"]).abs().max()), len(joined)


def _golden_one(
    ticker: str,
    *,
    derived: pd.DataFrame,
    rv_by_date: Mapping[str, float],
    parity_by_date: pd.Series | None,
    window_end: dt.date,
    failures: list[str],
) -> dict[str, object]:
    out: dict[str, object] = {"n_rows": len(derived)}
    if derived.empty:
        failures.append(f"golden[{ticker}]: nothing derivable locally")
        return out
    bars_era = window_end >= dt.date.fromisoformat(_PRE_BARS_BOUNDARY)

    # V2-A1: rr25 == -skew (identity must actually be exercised: n >= 100)
    diff, n = _max_abs(derived["rr25_30d"], -derived["skew_30d"])
    out["rr25_skew_identity"] = {"max_abs_diff": diff, "n": n}
    if n < V2_MIN_GOLDEN_N or not (diff <= V2_ACCEPTANCE["rr25_skew_identity_max_abs"]):
        failures.append(
            f"golden[{ticker}] V2-A1: rr25/skew identity max|diff|={diff:g} n={n} "
            f"(need n>={V2_MIN_GOLDEN_N})"
        )

    # V2-A2: iv_rv_gap == atm_iv_30d - rv_21d (harness-recomputed rv);
    # binds with the n-floor whenever the window reaches the bars era.
    rv = derived["trade_date"].map(dict(rv_by_date))
    expected_gap = derived["atm_iv_30d"].astype(float) - rv.astype(float)
    diff, n = _max_abs(derived["iv_rv_gap_30d"], expected_gap)
    out["iv_rv_gap_identity"] = {"max_abs_diff": diff, "n": n}
    a2_ok = (n >= V2_MIN_GOLDEN_N and diff <= V2_ACCEPTANCE["iv_rv_gap_identity_max_abs"]) or (
        not bars_era and n == 0
    )
    if not a2_ok:
        failures.append(
            f"golden[{ticker}] V2-A2: iv_rv_gap identity max|diff|={diff:g} n={n} "
            f"(need n>={V2_MIN_GOLDEN_N} in the bars era)"
        )

    # V2-A3: vol_of_vol recompute (n >= 100)
    recomputed = pd.Series(_recompute_vol_of_vol(derived["atm_iv_30d"]), index=derived.index)
    diff, n = _max_abs(derived["vol_of_vol_30d"], recomputed)
    out["vol_of_vol_identity"] = {"max_abs_diff": diff, "n": n}
    if n < V2_MIN_GOLDEN_N or not (diff <= V2_ACCEPTANCE["vol_of_vol_identity_max_abs"]):
        failures.append(
            f"golden[{ticker}] V2-A3: vol_of_vol identity max|diff|={diff:g} n={n} "
            f"(need n>={V2_MIN_GOLDEN_N})"
        )

    # V2-A4: iv_rv_gap all-NaN before the bars two-track boundary
    pre = derived[derived["trade_date"] < _PRE_BARS_BOUNDARY]
    violations = int(pre["iv_rv_gap_30d"].notna().sum())
    out["iv_rv_gap_pre_bars_violations"] = violations
    if violations > V2_ACCEPTANCE["iv_rv_gap_pre_bars_violations"]:
        failures.append(
            f"golden[{ticker}] V2-A4: {violations} finite iv_rv_gap rows before "
            f"{_PRE_BARS_BOUNDARY}"
        )

    # V2-B1: borrow scale guard (n >= 100 finite borrow rows required)
    borrow = derived["borrow_30d"].astype(float).dropna()
    med = float(borrow.abs().median()) if len(borrow) else float("nan")
    out["borrow_median_abs"] = {"value": med, "n": int(len(borrow))}
    if len(borrow) < V2_MIN_GOLDEN_N or not (
        V2_ACCEPTANCE["borrow_median_abs_min"] <= med <= V2_ACCEPTANCE["borrow_median_abs_max"]
    ):
        failures.append(
            f"golden[{ticker}] V2-B1: median |borrow_30d| = {med:g} over n={len(borrow)} "
            f"outside [{V2_ACCEPTANCE['borrow_median_abs_min']}, "
            f"{V2_ACCEPTANCE['borrow_median_abs_max']}] or n < {V2_MIN_GOLDEN_N} — "
            f"vendor scale pin violated, or financing mirror not staged?"
        )

    # V2-B2: parity cross-check (borrow source is VENDOR fields; parity is the
    # check). None here means the seam was not bound AND financing_root was
    # absent — recorded; with financing staged the default binding always runs.
    if parity_by_date is None:
        out["borrow_parity_crosscheck"] = "skipped: no parity series (no financing_root)"
    else:
        joined = pd.DataFrame(
            {
                "borrow": derived.set_index("trade_date")["borrow_30d"].astype(float),
                "parity": parity_by_date.astype(float),
            }
        ).dropna()
        out["borrow_parity_crosscheck_n"] = len(joined)
        med_diff = (
            float((joined["borrow"] - joined["parity"]).abs().median())
            if len(joined)
            else float("nan")
        )
        out["borrow_parity_median_abs_diff"] = med_diff
        if len(joined) < V2_ACCEPTANCE["borrow_parity_min_n"] or not (
            med_diff <= V2_ACCEPTANCE["borrow_parity_median_abs_diff_max"]
        ):
            failures.append(
                f"golden[{ticker}] V2-B2: parity cross-check median|diff|={med_diff:g} "
                f"n={len(joined)} (need n>={int(V2_ACCEPTANCE['borrow_parity_min_n'])}, "
                f"median <= {V2_ACCEPTANCE['borrow_parity_median_abs_diff_max']})"
            )

    # V2-E1: financing coverage floor over the derivable window
    n_days = int(derived["trade_date"].nunique())
    fin_bearing = derived["borrow_30d"].notna() | derived["smile_curv_30d"].notna()
    rate = float(derived.loc[fin_bearing, "trade_date"].nunique() / n_days) if n_days else 0.0
    out["financing_coverage_rate"] = {"rate": rate, "n_days": n_days}
    if rate < V2_ACCEPTANCE["financing_coverage_rate_min"]:
        failures.append(
            f"golden[{ticker}] V2-E1: financing coverage {rate:.3f} < "
            f"{V2_ACCEPTANCE['financing_coverage_rate_min']} — is the local raw SMV "
            f"mirror staged? (fail = stop BEFORE publishing borrow-bearing v2)"
        )

    # V2-E2: bars coverage floor over the post-boundary subwindow (guards a
    # silently absent bars mirror — iv_rv_gap would be structurally all-NaN)
    post_days = derived.loc[derived["trade_date"] >= _PRE_BARS_BOUNDARY, "trade_date"]
    n_post = int(post_days.nunique())
    if n_post:
        rv_map = dict(rv_by_date)
        covered = sum(
            1 for td in post_days.unique() if td in rv_map and math.isfinite(float(rv_map[td]))
        )
        rate = covered / n_post
        out["bars_coverage_rate"] = {"rate": rate, "n_days_post_boundary": n_post}
        if rate < V2_ACCEPTANCE["bars_coverage_rate_min"]:
            failures.append(
                f"golden[{ticker}] V2-E2: bars (rv_21d input) coverage {rate:.3f} < "
                f"{V2_ACCEPTANCE['bars_coverage_rate_min']} over {n_post} post-"
                f"{_PRE_BARS_BOUNDARY} days — is the local bars mirror wired?"
            )
    else:
        out["bars_coverage_rate"] = "skipped: window entirely pre-bars-era"
    return out


# --------------------------------------------------------------------------
# Pooled rates (V2-C) + structural checks (V2-D)
# --------------------------------------------------------------------------


def _pooled_rates(pooled: pd.DataFrame, failures: list[str], warnings: list[str]) -> dict:
    def _finite(col: str) -> pd.Series:
        s = pooled[col].astype(float)
        return s[np.isfinite(s)]

    vol_spread = _finite("vol_spread_30d")
    curv = _finite("smile_curv_30d")
    gamma = _finite("net_gamma_oi")
    doi = _finite("d_oi_net_1d")
    move = _finite("implied_event_move")
    kink = _finite("event_kink_days")
    rr25 = _finite("rr25_30d")
    rates: dict[str, float] = {
        "vol_spread_abs_gt_0p5_rate": float((vol_spread.abs() > 0.5).mean())
        if len(vol_spread)
        else 0.0,
        "smile_curv_abs_gt_50_rate": float((curv.abs() > 50).mean()) if len(curv) else 0.0,
        "net_gamma_abs_gt_10_rate": float((gamma.abs() > 10).mean()) if len(gamma) else 0.0,
        "d_oi_net_abs_gt_5_rate": float((doi.abs() > 5).mean()) if len(doi) else 0.0,
        "event_kink_detection_rate": float(pooled["implied_event_move"].notna().mean())
        if len(pooled)
        else 0.0,
        "event_move_out_of_range_rate": float(((move <= 0) | (move >= 1)).mean())
        if len(move)
        else 0.0,
        "event_kink_days_out_of_range_rate": float(((kink < 1) | (kink > 45)).mean())
        if len(kink)
        else 0.0,
        "rr25_abs_gt_1_rate": float((rr25.abs() > 1.0).mean()) if len(rr25) else 0.0,
    }
    out: dict[str, object] = {}
    for name, rate in rates.items():
        stated = V2_RATE_CRITERIA[name]
        if stated == 0.0:
            passed = rate == 0.0
            out[name] = {"rate": rate, "stated": stated, "hard": True, "passed": passed}
            if not passed:
                failures.append(f"consistency.{name}: {rate:.6g} > 0 (hard zero-tolerance)")
            continue
        hard = V2_RATE_HARD_CEILINGS.get(name, stated * V2_RATE_HARD_FAIL_MULTIPLIER)
        passed = rate < hard
        out[name] = {"rate": rate, "stated": stated, "hard_fail_at": hard, "passed": passed}
        if rate >= hard:
            failures.append(f"consistency.{name}: {rate:.6g} >= hard-fail {hard:.6g}")
        elif rate >= stated:
            warnings.append(
                f"consistency.{name}: {rate:.6g} exceeds stated {stated:.6g} "
                f"(below hard-fail {hard:.6g}) — reported, not fatal"
            )
    return out


def _structural_checks(pooled: pd.DataFrame, failures: list[str]) -> dict:
    """V2-D: warm-up boundaries, zero-tolerance (checked per ticker group)."""
    volvol_viol = 0
    doi_first_viol = 0
    pctile_viol = 0
    for _, group in pooled.groupby("ticker", sort=True):
        group = group.sort_values("trade_date", kind="mergesort")
        atm_finite = np.isfinite(group["atm_iv_30d"].astype(float)).cumsum()
        volvol = group["vol_of_vol_30d"].astype(float)
        volvol_viol += int((np.isfinite(volvol) & (atm_finite < VOLVOL_MIN_PERIODS)).sum())
        doi = group["d_oi_net_1d"].astype(float)
        if len(doi) and math.isfinite(float(doi.iloc[0])):
            doi_first_viol += 1
        pctile = group["iv_pctile_1y"].astype(float)
        pctile_viol += int((np.isfinite(pctile) & (atm_finite < PCTILE_WINDOW)).sum())
    out = {
        "volvol_warmup_violations": volvol_viol,  # V2-D1
        "d_oi_first_obs_violations": doi_first_viol,  # V2-D2
        "iv_pctile_warmup_violations": pctile_viol,  # V2-D3
    }
    for name, count in out.items():
        if count:
            failures.append(f"structural.{name}: {count} violation(s) (zero-tolerance)")
    return out


def _consistency_sample(lake_cache: Path, months: list[tuple[int, int]]) -> list[str]:
    """The v1 deterministic-sample rule: first tickers with enough local months."""
    from optionsr.ingest.orats.iv_surface import discover_local_strikes_tickers

    sample: list[str] = []
    for ticker in discover_local_strikes_tickers(lake_cache):
        n = sum(
            1
            for year, month in months
            if MonthPartition(ticker=ticker, source="strikes", year=year, month=month)
            .local_path(lake_cache)
            .is_file()
        )
        if n >= V2_CONSISTENCY_MIN_MONTHS:
            sample.append(ticker)
            if len(sample) == V2_CONSISTENCY_SAMPLE_SIZE:
                break
    return sample


# --------------------------------------------------------------------------
# Harness entry point
# --------------------------------------------------------------------------


def run_validation_v2(
    *,
    lake_cache: Path = Path("data/cache/orats_lake"),
    financing_root: Path | None = None,
    bars_loader: BarsLoader | None = None,
    start: dt.date,
    end: dt.date,
    use_smooth_vol_fallback: bool = False,
    rv_by_date_fn: Callable[[str], dict[str, float]] | None = None,
    parity_fn: Callable[[str], pd.Series | None] | None = None,
    masking_drift_fn: Callable[[str], float | None] | None = None,
    out_json: Path = Path("optionsr_logs/build_2026_07_10/iv_surface_v2_validation.json"),
) -> V2ValidationResult:
    """Run the full v2 harness; write every stat; FAIL = STOP (spec §6).

    Seams (hermetic tests inject synthetic ones; production defaults):

    * ``rv_by_date_fn(ticker) -> {trade_date: rv_21d}`` — the harness's rv
      recompute for V2-A2/E2 (defaults to :func:`bars_features` over
      ``bars_loader`` when omitted);
    * ``parity_fn(ticker) -> Series[trade_date -> parity_residual_30d]`` —
      the V2-B2 cross-check series. Defaults to
      :func:`compute_parity_residual_30d` whenever ``financing_root`` is
      provided, so the criterion binds BY DEFAULT on the real run;
    * ``masking_drift_fn(ticker) -> rate`` — V2-F1 share of days whose
      ``atm_iv_30d`` moved > 0.005 under O-0b masking (None -> skipped:
      needs a v1-estimator recompute the driver owns).
    """
    failures: list[str] = []
    warnings: list[str] = []

    def _default_rv(ticker: str) -> dict[str, float]:
        feats = bars_features(bars_loader(ticker)) if bars_loader is not None else None
        if feats is None or feats.empty:
            return {}
        return {
            str(td): (float(rv) if pd.notna(rv) else float("nan"))
            for td, rv in zip(feats["trade_date"], feats["rv_21d"], strict=True)
        }

    rv_fn = rv_by_date_fn or _default_rv

    def _default_parity(ticker: str) -> pd.Series | None:
        if financing_root is None:
            return None
        return compute_parity_residual_30d(
            ticker, start=start, end=end, lake_cache=lake_cache, financing_root=financing_root
        )

    par_fn = parity_fn or _default_parity

    golden: dict[str, object] = {}
    for ticker in V2_GOLDEN_TICKERS:
        derived = derive_local_series_v2(
            ticker,
            start=start,
            end=end,
            lake_cache=lake_cache,
            financing_root=financing_root,
            bars_loader=bars_loader,
            use_smooth_vol_fallback=use_smooth_vol_fallback,
        )
        entry = _golden_one(
            ticker,
            derived=derived,
            rv_by_date=rv_fn(ticker),
            parity_by_date=par_fn(ticker),
            window_end=end,
            failures=failures,
        )
        if masking_drift_fn is not None:
            drift = masking_drift_fn(ticker)
            entry["atm_masking_drift_rate"] = drift
            if drift is not None and drift > V2_ACCEPTANCE["atm_masking_drift_rate_max"]:
                failures.append(
                    f"golden[{ticker}] V2-F1: O-0b masking moved {drift:.4f} of days "
                    f"> 0.005 (max {V2_ACCEPTANCE['atm_masking_drift_rate_max']})"
                )
        golden[ticker] = entry

    months = iter_months(start, end)
    sample = _consistency_sample(lake_cache, months)
    frames = [
        derive_local_series_v2(
            t,
            start=start,
            end=end,
            lake_cache=lake_cache,
            financing_root=financing_root,
            bars_loader=bars_loader,
            use_smooth_vol_fallback=use_smooth_vol_fallback,
        )
        for t in sample
    ]
    frames = [f for f in frames if not f.empty]
    consistency: dict[str, object] = {"tickers": sample, "n_tickers": len(sample), "n_rows": 0}
    if frames:
        pooled = pd.concat(frames, ignore_index=True)
        consistency["n_rows"] = len(pooled)
        consistency["rates"] = _pooled_rates(pooled, failures, warnings)
        consistency["structural"] = _structural_checks(pooled, failures)
    else:
        failures.append("consistency: empty sample — nothing derivable locally")

    report = {
        "spec": "IV_SURFACE_V2_SPEC.md §6 (LOCK-048 am-002 A3.1)",
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z"),
        "window": [start.isoformat(), end.isoformat()],
        "use_smooth_vol_fallback": use_smooth_vol_fallback,
        "min_golden_n": V2_MIN_GOLDEN_N,
        "acceptance": V2_ACCEPTANCE,
        "rate_criteria": V2_RATE_CRITERIA,
        "rate_hard_fail_multiplier": V2_RATE_HARD_FAIL_MULTIPLIER,
        "rate_hard_ceilings": V2_RATE_HARD_CEILINGS,
        "golden": golden,
        "consistency": consistency,
        "warnings": warnings,
        "failures": failures,
        "passed": not failures,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, sort_keys=True, default=str) + "\n")
    os.replace(tmp, out_json)
    for f in failures:
        logger.error("iv_surface_v2 validation FAIL: %s", f)
    for w in warnings:
        logger.warning("iv_surface_v2 validation: %s", w)
    logger.info(
        "iv_surface_v2 validation %s — report at %s",
        "PASSED" if not failures else f"FAILED ({len(failures)} criteria)",
        out_json,
    )
    return V2ValidationResult(passed=not failures, report=report)
