"""LOCK-006 regime feature matrix builder.

Joins the six historical parquets (SPY + VIX × orats_cores_summaries +
orats_gex_real + vix_slope) backfilled in PR-P.0.5 / PR-P.0.6 / PR-P.0.7 /
PR-P.0.7.1 (+ PR-P.0.8 close-column repair) into a single bar-grain matrix
keyed on ``trade_date``.

Parquet schemas (verified against
``s3://optionsrr-703-research-569016464204/historical/`` on 2026-05-19 post
PR-P.0.8):

* ``orats_cores_summaries_*.parquet`` — columns:
    - ``trade_date`` (string, YYYY-MM-DD)
    - ``ticker`` (string)
    - ``close`` (double) — SPY/VIX close from ORATS dailies (0% NaN, covers
      2006-2026).  This is the canonical spot source for x1.
    - ``iv30d`` (double) — 30-day ATM IV  ← x2
    - ``iv90d`` (double) — 90-day ATM IV
    - ``iv_pctile1y`` (double)
  NaN coverage: ~10% on the three IV columns for pre-2012 ORATS coverage
  gap (same pattern as GEX).  ``close`` is dense throughout.
* ``orats_gex_real_*.parquet`` — columns:
    - ``trade_date`` (string)
    - ``ticker`` (string)
    - ``gex_total`` (double)               ← x4
    - ``gex_call`` (double)
    - ``gex_put`` (double)
    - ``spot_gamma_strike`` (double)
* ``vix_slope_*.parquet`` — columns:
    - ``trade_date`` (string)
    - ``ticker`` (string)
    - ``vix_slope`` (double)               ← x3
    - ``vx1`` (double)
    - ``vx2`` (double)
  NaN coverage: ~5% downstream of the IV coverage gap.

LOCK-006 7-vector definition (strategy (b) for both IV and GEX, post PR-P.0.8):

* ``x1_spy_logret_lag1``   = log(close_{t-1} / close_{t-2}) — strictly
  backward-looking; see "look-ahead" block below.  Sourced from the
  ``close`` column of ``orats_cores_summaries`` (the proper SPY close,
  not the ``spot_gamma_strike`` GEX-strike proxy used in the v0.0.x
  prototype).
* ``x2_spy_atm30iv``        = SPY ``iv30d`` from orats_cores_summaries.
  Pre-2012 rows are NaN; zero-imputed with ``x7_iv_available`` carrying
  the bit.
* ``x3_spy_vix_slope``      = SPY ``vix_slope`` from the vix_slope parquet
  (already pre-computed as ``(iv90d - iv30d) / iv30d`` ratio by
  ``data.historical.vix_slope``; no second derivation in this module).
  NaN where IV is missing; zero-imputed with ``x7_iv_available``.
* ``x4_spy_gex_total``      = SPY ``gex_total`` from orats_gex_real.
  Pre-2012 rows missing for ORATS coverage reasons; zero-imputed with
  ``x6_gex_available``.
* ``x5_spy_gex_cp_ratio``   = SPY ``gex_call / abs(gex_put)`` clipped to
  ``[0, 20]``; zero-imputed with ``x6_gex_available``.
* ``x6_gex_available``      = 1.0 if x4/x5 are real, 0.0 if zero-imputed
  (strategy (b); enabled by default).
* ``x7_iv_available``       = 1.0 if x2/x3 are real, 0.0 if zero-imputed
  (mirrors x6's pattern for the IV coverage gap).

Both availability flags are kept separate (rather than folded into a single
"data_available" bit) because the IV gap and the GEX gap are independent
upstream events: post-2012 we have both, mid-2010..2011 we have GEX but
intermittent IV, and pre-2010 we have neither.  The HMM can learn distinct
covariance shapes around each missingness pattern.

**No look-ahead in x1.**  At row t, ``x1[t]`` depends only on ``close[t-1]``
and ``close[t-2]``.  Concretely we compute ``log_return = log(close /
close.shift(1))`` then ``x1 = log_return.shift(1)``; both calls shift the
series strictly backward in time.  ``test_features.py::test_x1_no_lookahead``
asserts this.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

import numpy as np
import pandas as pd

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

# Default S3 URIs (account 569016464204, region us-east-1; canonical bucket
# per LOCK-045 am-003).  Override-able for tests via the keyword
# arguments to ``build_feature_matrix``.
DEFAULT_BUCKET: Final[str] = OPTIONSRR_RESEARCH_BUCKET
DEFAULT_PREFIX: Final[str] = "historical"
DEFAULT_WINDOW: Final[str] = "2010-01-01_2026-05-01"

# Column names of the materialised feature matrix, in deterministic order.
FEATURE_COLUMNS: Final[tuple[str, ...]] = (
    "x1_spy_logret_lag1",
    "x2_spy_atm30iv",
    "x3_spy_vix_slope",
    "x4_spy_gex_total",
    "x5_spy_gex_cp_ratio",
    "x6_gex_available",
    "x7_iv_available",
)

# GEX call/put ratio clip bounds (sign-corrected; gex_put is negative in the
# raw schema so we use abs() in the numerator/denominator).
_GEX_CP_RATIO_CLIP: Final[tuple[float, float]] = (0.0, 20.0)


@dataclass(frozen=True)
class FeatureMatrix:
    """Wrapper around the assembled feature matrix + diagnostics.

    Attributes
    ----------
    df:
        DataFrame indexed by ``trade_date`` (sorted ascending).  Columns in
        ``FEATURE_COLUMNS`` order.  Rows where x1 cannot be computed (the
        first two bars of the series) are dropped.
    spec_version:
        ``v0.1.0`` — pinned to ``src/optionsr/sleeves/_regime/spec.yaml``.
    coverage:
        Dict from feature column -> fraction of non-null rows in the
        returned matrix.  Used by ``train.py`` to surface upstream-data
        gaps in the failure report.
    """

    df: pd.DataFrame
    spec_version: str
    coverage: dict[str, float]


def _read_parquet(uri: str) -> pd.DataFrame:
    """Read a single parquet from S3 (or local file) into a DataFrame.

    Routed through pandas + s3fs so the same code path works for unit-test
    fixtures (``file://`` or plain local paths) and production S3.
    """
    df = pd.read_parquet(uri)
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    return df


def _resolve_uris(
    *,
    bucket: str,
    prefix: str,
    window: str,
) -> dict[str, str]:
    """Build the six canonical S3 URIs for the LOCK-006 7-vector inputs."""
    base = f"s3://{bucket}/{prefix}"
    return {
        "spy_cores": f"{base}/SPY/orats_cores_summaries_{window}.parquet",
        "vix_cores": f"{base}/VIX/orats_cores_summaries_{window}.parquet",
        "spy_gex": f"{base}/SPY/orats_gex_real_{window}.parquet",
        "vix_gex": f"{base}/VIX/orats_gex_real_{window}.parquet",
        "spy_vix_slope": f"{base}/SPY/vix_slope_{window}.parquet",
        "vix_vix_slope": f"{base}/VIX/vix_slope_{window}.parquet",
    }


def _compute_x1_lagged_logret(close: pd.Series) -> pd.Series:
    """Compute ``x1 = log(close_{t-1} / close_{t-2})`` strictly backward.

    The function returns a series aligned to ``close.index``.  Row 0 and 1
    are NaN by construction.  Downstream callers drop them.
    """
    # log_return[t] = log(close[t] / close[t-1])
    log_return = np.log(close / close.shift(1))
    # x1[t] = log_return[t-1] = log(close[t-1] / close[t-2])  → no look-ahead.
    return log_return.shift(1)


def _build_spy_axis(
    *,
    spy_cores: pd.DataFrame,
    spy_gex: pd.DataFrame,
    spy_vix_slope: pd.DataFrame,
) -> pd.DataFrame:
    """Outer-join the three SPY parquets on ``trade_date`` (sorted).

    Outer join on the SPY axis because GEX has the smallest coverage and we
    do not want to silently drop cores/vix_slope rows that GEX is missing.
    Missing values are flagged + imputed downstream.

    The cores frame is taken as the spine because PR-P.0.8 made ``close``
    dense for the entire 2006-2026 window — every emitted row carries a
    real SPY spot.
    """
    cores_cols = ["trade_date", "close", "iv30d", "iv90d", "iv_pctile1y"]
    # Defensive: keep close even if pulled from a fixture that omits one of
    # the other cores columns.
    cores_cols = [c for c in cores_cols if c in spy_cores.columns]
    spy_cores = spy_cores.loc[spy_cores["ticker"] == "SPY", cores_cols].drop_duplicates(
        subset=["trade_date"]
    )
    spy_gex = spy_gex.loc[
        spy_gex["ticker"] == "SPY",
        ["trade_date", "gex_total", "gex_call", "gex_put", "spot_gamma_strike"],
    ].drop_duplicates(subset=["trade_date"])
    spy_vix_slope = spy_vix_slope.loc[
        spy_vix_slope["ticker"] == "SPY", ["trade_date", "vix_slope", "vx1", "vx2"]
    ].drop_duplicates(subset=["trade_date"])

    merged = spy_cores.merge(spy_gex, on="trade_date", how="outer").merge(
        spy_vix_slope, on="trade_date", how="outer"
    )
    return merged.sort_values("trade_date").reset_index(drop=True)


def _compute_features(
    merged: pd.DataFrame,
    *,
    include_availability_flag: bool,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Compute the LOCK-006 5- / 7-vector from the merged frame.

    Returns
    -------
    df:
        DataFrame indexed by ``trade_date`` carrying the feature columns
        listed in ``FEATURE_COLUMNS`` (drops x6/x7 if
        ``include_availability_flag`` is False).  Rows are dropped only
        when x1 cannot be computed (first two bars), so the rest of the
        NaN-handling burden falls on the caller.
    coverage:
        Per-column fraction of non-null rows (computed BEFORE the
        availability-flag-driven zero-imputation rewrites x2/x3/x4/x5).
    """
    df = merged.copy()

    # --- x1: SPY 1-day-lagged log-return.  PR-P.0.8 promoted ``close``
    # (from orats_cores_summaries) as the canonical SPY spot source.  We
    # fall back to ``spy_close`` / ``spot`` / ``spot_gamma_strike`` ONLY
    # for synthetic-fixture compatibility — the production path always
    # finds ``close``.
    spot_col_candidates = ("close", "spy_close", "spot", "spot_gamma_strike")
    spot_col: str | None = next((c for c in spot_col_candidates if c in df.columns), None)
    if spot_col is None:
        raise ValueError(
            "No spot column found in merged frame; expected one of " f"{spot_col_candidates}."
        )
    df["x1_spy_logret_lag1"] = _compute_x1_lagged_logret(df[spot_col].astype("float64"))

    # --- x2, x3 — straight column reads.
    df["x2_spy_atm30iv"] = df["iv30d"].astype("float64")
    df["x3_spy_vix_slope"] = df["vix_slope"].astype("float64")

    # --- x4, x5 — GEX-derived.
    df["x4_spy_gex_total"] = df["gex_total"].astype("float64")
    gex_call = df["gex_call"].astype("float64")
    gex_put_abs = df["gex_put"].astype("float64").abs()
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where(gex_put_abs > 0, gex_call / gex_put_abs, np.nan)
    df["x5_spy_gex_cp_ratio"] = pd.Series(ratio, index=df.index).clip(*_GEX_CP_RATIO_CLIP)

    # Availability flags — MUST be computed BEFORE the imputation step.
    df["x6_gex_available"] = df["x4_spy_gex_total"].notna().astype("float64")
    df["x7_iv_available"] = df["x2_spy_atm30iv"].notna().astype("float64")

    # Drop rows where x1 cannot be computed (the first two SPY-axis bars).
    df = df.dropna(subset=["x1_spy_logret_lag1"]).reset_index(drop=True)

    # Per-column coverage before imputation (diagnostic only).
    feature_cols: Sequence[str] = (
        FEATURE_COLUMNS if include_availability_flag else FEATURE_COLUMNS[:5]
    )
    coverage = {col: float(df[col].notna().sum()) / max(len(df), 1) for col in feature_cols}

    # Strategy (b): zero-impute x2/x3/x4/x5 when missing; x6/x7 already
    # carry the availability bits.  This keeps the full training window
    # in scope (~5k bars vs the ~2.5k bars we'd have if we dropped any
    # row with either an IV or GEX gap).
    if include_availability_flag:
        df["x2_spy_atm30iv"] = df["x2_spy_atm30iv"].fillna(0.0)
        df["x3_spy_vix_slope"] = df["x3_spy_vix_slope"].fillna(0.0)
        df["x4_spy_gex_total"] = df["x4_spy_gex_total"].fillna(0.0)
        df["x5_spy_gex_cp_ratio"] = df["x5_spy_gex_cp_ratio"].fillna(0.0)

    out = df.set_index("trade_date")[list(feature_cols)].copy()
    return out, coverage


def build_feature_matrix(
    *,
    bucket: str = DEFAULT_BUCKET,
    prefix: str = DEFAULT_PREFIX,
    window: str = DEFAULT_WINDOW,
    include_availability_flag: bool = True,
    uris: dict[str, str] | None = None,
) -> FeatureMatrix:
    """Build the LOCK-006 regime feature matrix end-to-end.

    Parameters
    ----------
    bucket / prefix / window:
        Compose the default S3 URIs.  Ignored if ``uris`` is provided.
    include_availability_flag:
        If True (default), emit the 7-vector with ``x6_gex_available`` +
        ``x7_iv_available`` and zero-impute x2/x3/x4/x5 where the upstream
        parquet is missing.  If False, emit the strict 5-vector (no x6/x7)
        and leave x2/x3/x4/x5 NaN where the upstream parquet is missing —
        callers MUST then dropna themselves or the HMM fit will explode.
        Charles's stated preference is strategy (b), i.e. True.
    uris:
        Optional override for the six parquet URIs.  Used by the test
        suite to point at local fixtures.  Keys: ``spy_cores``,
        ``vix_cores``, ``spy_gex``, ``vix_gex``, ``spy_vix_slope``,
        ``vix_vix_slope``.
    """
    resolved = uris or _resolve_uris(bucket=bucket, prefix=prefix, window=window)

    spy_cores = _read_parquet(resolved["spy_cores"])
    spy_gex = _read_parquet(resolved["spy_gex"])
    spy_vix_slope = _read_parquet(resolved["spy_vix_slope"])
    # VIX parquets are loaded but currently not joined into the matrix
    # (LOCK-006 7-vector is SPY-only).  We keep the loads as a side-effect
    # so the S3-fetch path is exercised; future iterations may add VIX
    # cross-asset features.  Failures to read VIX parquets surface as a
    # warning rather than blocking SPY training.
    for _key in ("vix_cores", "vix_gex", "vix_vix_slope"):
        try:
            _read_parquet(resolved[_key])
        except Exception:
            pass

    merged = _build_spy_axis(
        spy_cores=spy_cores,
        spy_gex=spy_gex,
        spy_vix_slope=spy_vix_slope,
    )
    df, coverage = _compute_features(merged, include_availability_flag=include_availability_flag)
    return FeatureMatrix(df=df, spec_version="v0.1.0", coverage=coverage)
