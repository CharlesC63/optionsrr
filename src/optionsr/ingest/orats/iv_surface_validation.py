"""P1.3 iv_surface validation harness — pre-declared acceptance criteria.

Two independent checks, both computed from LOCAL data only (zero S3 traffic):

1. **Golden comparison** (SPY + QQQ) — the derived surface vs the frozen
   legacy vendor ``cores`` ground truth over their overlap window. Per
   (ticker, column): median |diff|, 95p |diff|, Pearson r, judged against
   :data:`ACCEPTANCE_THRESHOLDS`. FAIL = STOP: the caller exits nonzero and
   publishes nothing — thresholds are criteria, not caveats.

   Vendor source order per ticker: the frozen ``cores`` lake partitions via
   :func:`optionsr.data.orats_lake.load_iv` (``normalize_iv`` ON -> decimals);
   where a ticker has NO lake ``cores`` partitions (QQQ — the legacy 23-ETF S3
   partitions died with the old bucket, LOCK-048 am-001 A4), the frozen REST
   cache ``data/cache/orats/hist-eod-cores/{TICKER}/`` — recognised as
   validation ground truth by LOCK-048 am-001 A1.4 — is mapped through the
   exact ``pullers._parse_cores`` field contract (``iv30d``/``atmIvM*`` / 100,
   ``ivPctile1y``, ``slope``).

   **Vendor skew normalisation (unit honesty):** ``cores.skew_30d`` is the
   ORATS smile ``slope`` parameter (per-delta smile steepness, ~4.5 for SPY),
   NOT an IV spread. Under the vendor's published smile formula
   ``IV(d) = atmIv * (1 + (slope/1000 + deriv/1000*(d*100-50)/2) * (d*100-50))``
   the 25-delta put-minus-call spread is ``atmIv * slope * 0.05`` exactly (the
   ``deriv`` term cancels in the difference). The harness compares the derived
   ``skew_30d`` (decimals) against that transformed quantity; both the raw
   slope stats and the transform are recorded in the report.

2. **Single-name internal consistency** — a deterministic 25-ticker sample
   (the lexicographically-first tickers with >= 24 months of local strikes):
   value-range, term-structure-outlier, and ATM-support rates, reported
   against their stated rates and HARD-failed at 3x those rates.

Every stat lands in ``optionsr_logs/build_2026_07_10/iv_surface_validation.json``.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from optionsr.ingest.orats.iv_surface import (
    OUT_COLUMNS,
    STRIKES_READ_COLUMNS,
    PercentileState,
    attach_iv_pctile,
    derive_month_frame,
    discover_local_strikes_tickers,
)
from optionsr.ingest.orats.paths import MonthPartition, iter_months

__all__ = [
    "ACCEPTANCE_THRESHOLDS",
    "CONSISTENCY_RATES",
    "GOLDEN_TICKERS",
    "ValidationResult",
    "derive_local_series",
    "load_vendor_cores",
    "run_validation",
]

logger = logging.getLogger("optionsr.ingest.orats.iv_surface_validation")

# C-0 pre-declared 2026-07-11, BEFORE the first derivation run (RESEARCH_COMPLETE P1.3): fail = stop, not caveat
ACCEPTANCE_THRESHOLDS: dict[str, dict[str, float]] = {
    "atm_iv_30d": {"median_abs_diff": 0.015, "pearson_r": 0.97},
    "atm_iv_60d": {"median_abs_diff": 0.015, "pearson_r": 0.97},
    "atm_iv_90d": {"median_abs_diff": 0.018, "pearson_r": 0.96},
    "term_slope_30_90": {"median_abs_diff": 0.012, "pearson_r": 0.90},
    "skew_30d": {"median_abs_diff": 0.015, "pearson_r": 0.85},
    "iv_pctile_1y": {"median_abs_diff": 8.0, "pearson_r": 0.90},  # percentile points
}

#: Internal-consistency stated rates (C-0). Each is REPORTED against its
#: stated rate and HARD-fails the harness at 3x the stated rate.
CONSISTENCY_RATES: dict[str, float] = {
    # (a) share of finite atm_iv_30d rows outside the open interval (0.01, 5.0)
    "atm_iv_30d_range_violation_rate": 0.005,
    # (b) share of finite term_slope_30_90 rows with |slope| > 0.25
    "term_slope_outlier_rate": 0.01,
    # (c) share of ALL rows with atm_support_30d < 2 (i.e. support >= 2 must
    #     hold in >= 80% of rows)
    "atm_support_low_rate": 0.20,
}
CONSISTENCY_HARD_FAIL_MULTIPLIER = 3.0

GOLDEN_TICKERS: tuple[str, ...] = ("SPY", "QQQ")
#: Frozen-vendor overlap (LOCK-048 am-001 A3.3): 2021-12 -> 2026-05.
GOLDEN_WINDOW: tuple[dt.date, dt.date] = (dt.date(2021, 12, 1), dt.date(2026, 5, 31))
#: Calendar lead before the overlap so iv_pctile_1y is warmed up (>= 252
#: trading observations ~ 12 months; 14 gives margin for sparse months).
WARMUP_LEAD_DAYS = 425

CONSISTENCY_SAMPLE_SIZE = 25
CONSISTENCY_MIN_MONTHS = 24

_GOLDEN_COLUMNS: tuple[str, ...] = (
    "atm_iv_30d",
    "atm_iv_60d",
    "atm_iv_90d",
    "term_slope_30_90",
    "skew_30d",
    "iv_pctile_1y",
)

_REST_DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.parquet$")


@dataclass(frozen=True)
class ValidationResult:
    passed: bool
    report: dict


# --------------------------------------------------------------------------
# Derived + vendor series
# --------------------------------------------------------------------------


def derive_local_series(
    ticker: str, *, start: dt.date, end: dt.date, lake_cache: Path
) -> pd.DataFrame:
    """Derive the iv_surface series for one ticker from the LOCAL strikes mirror.

    Months process chronologically with a fresh :class:`PercentileState`
    (warm-up therefore starts at ``start`` — pass a lead window and trim if a
    warmed percentile is needed). Absent local months are skipped.
    """
    state = PercentileState()
    frames: list[pd.DataFrame] = []
    for year, month in iter_months(start, end):
        path = MonthPartition(ticker=ticker, source="strikes", year=year, month=month).local_path(
            lake_cache
        )
        if not path.is_file():
            continue
        strikes = pd.read_parquet(path, columns=list(STRIKES_READ_COLUMNS))
        if strikes.empty:
            continue
        frames.append(attach_iv_pctile(derive_month_frame(strikes), state))
    if not frames:
        return pd.DataFrame(columns=list(OUT_COLUMNS))
    out = pd.concat(frames, ignore_index=True)
    dates = pd.to_datetime(out["trade_date"]).dt.date
    return out.loc[(dates >= start) & (dates <= end)].reset_index(drop=True)


def _load_rest_cache_cores(
    ticker: str, *, start: dt.date, end: dt.date, rest_root: Path
) -> pd.DataFrame:
    """Frozen REST cache -> the lake ``cores`` column contract (decimals).

    Field mapping mirrors ``pullers._parse_cores`` exactly: ``iv30d`` (fallback
    ``atmIvM1``) / 100 -> ``atm_iv_30d`` etc.; ``ivPctile1y`` -> ``iv_pctile_1y``
    (0-100 rank, untouched); ``slope`` -> ``skew_30d`` (raw vendor smile slope,
    transformed later by :func:`_vendor_skew25`).
    """
    rows: list[dict[str, float | str]] = []
    tick_dir = rest_root / ticker
    if not tick_dir.is_dir():
        return pd.DataFrame()
    for path in sorted(tick_dir.iterdir()):
        m = _REST_DATE_RE.match(path.name)
        if not m:
            continue
        day = dt.date.fromisoformat(m.group(1))
        if not start <= day <= end:
            continue
        raw = pd.read_parquet(path)
        if raw.empty:
            continue
        row = raw.iloc[0]

        def _num(name: str, row: pd.Series = row) -> float:
            v = row.get(name)
            try:
                f = float(v)
            except (TypeError, ValueError):
                return float("nan")
            return f

        def _pct(primary: str, fallback: str, row: pd.Series = row) -> float:
            v = _num(primary, row)
            if not math.isfinite(v) or v == 0.0:
                v = _num(fallback, row)
            return v / 100.0 if math.isfinite(v) else float("nan")

        rows.append(
            {
                "trade_date": day.isoformat(),
                "ticker": ticker,
                "atm_iv_30d": _pct("iv30d", "atmIvM1"),
                "atm_iv_60d": _pct("iv60d", "atmIvM2"),
                "atm_iv_90d": _pct("iv90d", "atmIvM3"),
                "iv_pctile_1y": _num("ivPctile1y"),
                "skew_30d": _num("slope"),
            }
        )
    return pd.DataFrame(rows)


def load_vendor_cores(
    ticker: str,
    *,
    start: dt.date,
    end: dt.date,
    lake_cache: Path,
    rest_root: Path,
) -> tuple[pd.DataFrame, str]:
    """Frozen vendor ``cores`` ground truth for one golden ticker (decimals).

    Lake partitions first (via ``load_iv`` over a ``file://`` mirror URI —
    pure local read, no S3 client); the frozen REST cache when the ticker has
    no lake ``cores`` partitions. Returns ``(frame, source_tag)``.
    """
    from optionsr.data.orats_lake import load_iv

    lake = load_iv(
        ticker,
        "cores",
        start=start,
        end=end,
        out_uri=f"file://{lake_cache}",
        cache_dir=None,
        normalize_iv=True,  # cores percent IV -> decimals
        client_factory=lambda: None,  # file:// path never constructs a client
    )
    if len(lake):
        return lake, "lake_cores"
    rest = _load_rest_cache_cores(ticker, start=start, end=end, rest_root=rest_root)
    return rest, "frozen_rest_cache"


def _vendor_skew25(vendor: pd.DataFrame) -> pd.Series:
    """Vendor smile slope -> the 25-delta putIV-callIV spread (decimals).

    ORATS smile: ``IV(d) = atmIv*(1 + (slope/1000 + deriv/1000*(d*100-50)/2)*(d*100-50))``.
    put25 (call-delta 0.75) minus call25 (call-delta 0.25) = ``atmIv * slope * 0.05``;
    the curvature (deriv) term cancels exactly in the difference.
    """
    return vendor["atm_iv_30d"] * vendor["skew_30d"] * 0.05


# --------------------------------------------------------------------------
# Golden comparison
# --------------------------------------------------------------------------


def _column_stats(derived: pd.Series, vendor: pd.Series) -> dict[str, float | int]:
    joined = pd.DataFrame({"d": derived, "v": vendor}).dropna()
    n = len(joined)
    if n < 2:
        return {
            "n": n,
            "median_abs_diff": float("nan"),
            "p95_abs_diff": float("nan"),
            "pearson_r": float("nan"),
        }
    diff = (joined["d"] - joined["v"]).abs()
    if joined["d"].std() == 0.0 or joined["v"].std() == 0.0:
        r = float("nan")
    else:
        r = float(np.corrcoef(joined["d"], joined["v"])[0, 1])
    return {
        "n": n,
        "median_abs_diff": float(diff.median()),
        "p95_abs_diff": float(diff.quantile(0.95)),
        "pearson_r": r,
    }


def _golden_one(
    ticker: str, *, lake_cache: Path, rest_root: Path, failures: list[str]
) -> dict[str, object]:
    start, end = GOLDEN_WINDOW
    vendor, source = load_vendor_cores(
        ticker, start=start, end=end, lake_cache=lake_cache, rest_root=rest_root
    )
    if vendor.empty:
        failures.append(f"golden[{ticker}]: no frozen vendor cores ground truth found")
        return {"source": source, "n_joined": 0, "columns": {}}
    vendor = vendor.copy()
    vendor["skew_30d_raw_slope"] = vendor["skew_30d"]
    vendor["skew_30d"] = _vendor_skew25(vendor)
    vendor["term_slope_30_90"] = vendor["atm_iv_90d"] - vendor["atm_iv_30d"]

    lead = start - dt.timedelta(days=WARMUP_LEAD_DAYS)
    derived = derive_local_series(ticker, start=lead, end=end, lake_cache=lake_cache)
    if derived.empty:
        failures.append(f"golden[{ticker}]: no local strikes coverage to derive from")
        return {"source": source, "n_joined": 0, "columns": {}}

    joined = derived.merge(vendor, on="trade_date", how="inner", suffixes=("_derived", "_vendor"))
    out: dict[str, object] = {
        "source": source,
        "n_joined": len(joined),
        "vendor_skew_transform": "atm_iv_30d * slope * 0.05 (ORATS smile; deriv cancels)",
        "columns": {},
    }
    if len(joined) == 0:
        failures.append(f"golden[{ticker}]: zero joined trade dates with vendor ground truth")
        return out
    for col in _GOLDEN_COLUMNS:
        stats = _column_stats(joined[f"{col}_derived"], joined[f"{col}_vendor"])
        thresholds = ACCEPTANCE_THRESHOLDS[col]
        ok = (
            stats["n"] >= 2
            and math.isfinite(stats["median_abs_diff"])
            and math.isfinite(stats["pearson_r"])
            and stats["median_abs_diff"] <= thresholds["median_abs_diff"]
            and stats["pearson_r"] >= thresholds["pearson_r"]
        )
        stats["passed"] = bool(ok)
        out["columns"][col] = stats  # type: ignore[index]
        if not ok:
            failures.append(
                f"golden[{ticker}].{col}: median_abs_diff={stats['median_abs_diff']:.6g} "
                f"(<= {thresholds['median_abs_diff']}), pearson_r={stats['pearson_r']:.6g} "
                f"(>= {thresholds['pearson_r']}), n={stats['n']} — FAIL"
            )
    return out


# --------------------------------------------------------------------------
# Internal consistency (25-ticker sample)
# --------------------------------------------------------------------------


def _consistency_sample(lake_cache: Path, months: list[tuple[int, int]]) -> list[str]:
    """Deterministic sample: lexicographically-first tickers with enough local months."""
    sample: list[str] = []
    for ticker in discover_local_strikes_tickers(lake_cache):
        n = sum(
            1
            for year, month in months
            if MonthPartition(ticker=ticker, source="strikes", year=year, month=month)
            .local_path(lake_cache)
            .is_file()
        )
        if n >= CONSISTENCY_MIN_MONTHS:
            sample.append(ticker)
            if len(sample) == CONSISTENCY_SAMPLE_SIZE:
                break
    return sample


def _consistency(
    lake_cache: Path,
    *,
    start: dt.date,
    end: dt.date,
    failures: list[str],
    warnings: list[str],
) -> dict[str, object]:
    months = iter_months(start, end)
    sample = _consistency_sample(lake_cache, months)
    frames = [derive_local_series(t, start=start, end=end, lake_cache=lake_cache) for t in sample]
    frames = [f for f in frames if not f.empty]
    out: dict[str, object] = {
        "tickers": sample,
        "n_tickers": len(sample),
        "n_rows": 0,
        "rates": {},
    }
    if not frames:
        failures.append("consistency: empty 25-ticker sample — nothing derivable locally")
        return out
    pooled = pd.concat(frames, ignore_index=True)
    out["n_rows"] = len(pooled)

    atm = pooled["atm_iv_30d"].astype(float)
    finite_atm = atm[np.isfinite(atm)]
    slope = pooled["term_slope_30_90"].astype(float)
    finite_slope = slope[np.isfinite(slope)]
    rates = {
        "atm_iv_30d_range_violation_rate": float(
            ((finite_atm <= 0.01) | (finite_atm >= 5.0)).mean() if len(finite_atm) else 0.0
        ),
        "term_slope_outlier_rate": float(
            (finite_slope.abs() > 0.25).mean() if len(finite_slope) else 0.0
        ),
        "atm_support_low_rate": float((pooled["atm_support_30d"] < 2).mean()),
    }
    detail: dict[str, object] = {
        "n_finite_atm_iv_30d": int(len(finite_atm)),
        "n_finite_term_slope": int(len(finite_slope)),
        "atm_iv_30d_nan_rate": float(atm.isna().mean()),
    }
    for name, rate in rates.items():
        stated = CONSISTENCY_RATES[name]
        hard = stated * CONSISTENCY_HARD_FAIL_MULTIPLIER
        entry = {"rate": rate, "stated": stated, "hard_fail_at": hard, "passed": rate < hard}
        out["rates"][name] = entry  # type: ignore[index]
        if rate >= hard:
            failures.append(
                f"consistency.{name}: {rate:.6g} >= hard-fail {hard:.6g} (3x stated {stated})"
            )
        elif rate >= stated:
            warnings.append(
                f"consistency.{name}: {rate:.6g} exceeds stated {stated:.6g} "
                f"(below the 3x hard-fail {hard:.6g}) — reported, not fatal"
            )
    out["detail"] = detail
    return out


# --------------------------------------------------------------------------
# Harness entry point
# --------------------------------------------------------------------------


def run_validation(
    *,
    lake_cache: Path = Path("data/cache/orats_lake"),
    rest_root: Path = Path("data/cache/orats/hist-eod-cores"),
    start: dt.date,
    end: dt.date,
    out_json: Path = Path("optionsr_logs/build_2026_07_10/iv_surface_validation.json"),
) -> ValidationResult:
    """Run the full harness; write every stat to ``out_json``; FAIL = STOP.

    ``start``/``end`` bound the internal-consistency window (normally the
    derivation window). The golden comparison always uses the frozen-vendor
    overlap :data:`GOLDEN_WINDOW`.
    """
    failures: list[str] = []
    warnings: list[str] = []
    golden = {
        ticker: _golden_one(ticker, lake_cache=lake_cache, rest_root=rest_root, failures=failures)
        for ticker in GOLDEN_TICKERS
    }
    consistency = _consistency(
        lake_cache, start=start, end=end, failures=failures, warnings=warnings
    )
    report = {
        "spec": "P1.3 / C-0 (RESEARCH_COMPLETE; LOCK-048 am-001 A3.3)",
        "generated_at_utc": dt.datetime.now(dt.UTC).isoformat().replace("+00:00", "Z"),
        "golden_window": [GOLDEN_WINDOW[0].isoformat(), GOLDEN_WINDOW[1].isoformat()],
        "consistency_window": [start.isoformat(), end.isoformat()],
        "acceptance_thresholds": ACCEPTANCE_THRESHOLDS,
        "consistency_stated_rates": CONSISTENCY_RATES,
        "consistency_hard_fail_multiplier": CONSISTENCY_HARD_FAIL_MULTIPLIER,
        "golden": golden,
        "consistency": consistency,
        "warnings": warnings,
        "failures": failures,
        "passed": not failures,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_json.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    os.replace(tmp, out_json)
    if failures:
        for f in failures:
            logger.error("iv_surface validation FAIL: %s", f)
    for w in warnings:
        logger.warning("iv_surface validation: %s", w)
    logger.info(
        "iv_surface validation %s — full report at %s",
        "PASSED" if not failures else f"FAILED ({len(failures)} criteria)",
        out_json,
    )
    return ValidationResult(passed=not failures, report=report)
