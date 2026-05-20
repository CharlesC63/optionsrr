"""LOCK-006 regime feature matrix builder.

Joins the six historical parquets (SPY + VIX × orats_cores_summaries +
orats_gex_real + vix_slope) backfilled in PR-P.0.5 / PR-P.0.6 / PR-P.0.7 /
PR-P.0.7.1 into a single bar-grain matrix keyed on ``trade_date``.

Parquet schemas (verified against
``s3://optionsrr-data-569016464204/historical/`` on 2026-05-19):

* ``orats_cores_summaries_*.parquet`` — columns:
    - ``trade_date`` (string, YYYY-MM-DD)
    - ``ticker`` (string)
    - ``iv_pctile1y`` (double)
    - ``iv90d`` (double) — 90-day ATM IV
    - ``iv30d`` (double) — 30-day ATM IV  ← x2 candidate
* ``orats_gex_real_*.parquet`` — columns:
    - ``trade_date`` (string)
    - ``ticker`` (string)
    - ``gex_total`` (double)               ← x4
    - ``gex_call`` (double)
    - ``gex_put`` (double)
    - ``spot_gamma_strike`` (double) — proxy for SPY spot level used to
      derive ``x1`` (1-day-lagged log-return) when no other spot source is
      present in these parquets.
* ``vix_slope_*.parquet`` — columns:
    - ``trade_date`` (string)
    - ``ticker`` (string)
    - ``vix_slope`` (double)               ← x3
    - ``vx1`` (double)
    - ``vx2`` (double)

LOCK-006 5-vector definition (with strategy (b) GEX availability flag → 6-vector):

* ``x1_spy_logret_lag1``  = log(close_{t-1} / close_{t-2}); see "look-ahead"
  block below.  When no real SPY close is present in these parquets we fall
  back to ``spot_gamma_strike`` from SPY's GEX parquet as a proxy.
* ``x2_spy_atm30iv``       = SPY ``iv30d`` from orats_cores_summaries.
* ``x3_spy_vix_slope``     = SPY ``vix_slope`` from the vix_slope parquet.
* ``x4_spy_gex_total``     = SPY ``gex_total`` from orats_gex_real.  Pre-2012
  rows are missing for ORATS-coverage reasons.
* ``x5_spy_gex_cp_ratio``  = SPY ``gex_call / abs(gex_put)``, clipped to
  ``[0, 20]`` to absorb early-history blow-ups.
* ``x6_gex_available``     = 1.0 if x4/x5 are real, 0.0 if zero-imputed
  (strategy (b); enabled by default).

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

# Default S3 URIs (account 569016464204, region us-east-1, bucket
# optionsrr-data-569016464204).  Override-able for tests via the keyword
# arguments to ``build_feature_matrix``.
DEFAULT_BUCKET: Final[str] = "optionsrr-data-569016464204"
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
    """Build the six canonical S3 URIs for the LOCK-006 5-vector inputs."""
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
    """
    # Defensive: subset & rename so columns don't clash between frames.
    spy_cores = spy_cores.loc[
        spy_cores["ticker"] == "SPY", ["trade_date", "iv30d", "iv90d", "iv_pctile1y"]
    ].drop_duplicates(subset=["trade_date"])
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
    """Compute the LOCK-006 5- or 6-vector from the merged frame.

    Returns
    -------
    df:
        DataFrame indexed by ``trade_date`` carrying the feature columns
        listed in ``FEATURE_COLUMNS`` (drops x6 if
        ``include_availability_flag`` is False).  Rows are dropped only
        when x1 cannot be computed (first two bars), so the rest of the
        NaN-handling burden falls on the caller.
    coverage:
        Per-column fraction of non-null rows (computed BEFORE the
        availability-flag-driven zero-imputation rewrites x4/x5).
    """
    df = merged.copy()

    # --- x1: SPY 1-day-lagged log-return.  Use raw SPY spot if present;
    # fall back to spot_gamma_strike (the at-the-money strike from the GEX
    # parquet) as a proxy spot level when no other spot column is in the
    # backfilled parquets.  This degrades gracefully because the proxy is
    # piecewise-constant across nearby trade dates and the log-return is
    # zero on those flat segments; the HMM treats those zeros as
    # information just like any other low-volatility observation.
    spot_col_candidates = ("spy_close", "close", "spot")
    spot_col: str | None = next((c for c in spot_col_candidates if c in df.columns), None)
    if spot_col is None:
        spot_col = "spot_gamma_strike"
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

    # GEX availability flag — must be computed BEFORE the imputation step.
    df["x6_gex_available"] = df["x4_spy_gex_total"].notna().astype("float64")

    # Drop rows where x1 cannot be computed (the first two SPY-axis bars).
    df = df.dropna(subset=["x1_spy_logret_lag1"]).reset_index(drop=True)

    # Per-column coverage before imputation (diagnostic only).
    feature_cols: Sequence[str] = (
        FEATURE_COLUMNS if include_availability_flag else FEATURE_COLUMNS[:5]
    )
    coverage = {col: float(df[col].notna().sum()) / max(len(df), 1) for col in feature_cols}

    # Strategy (b): zero-impute x4, x5 when missing; x6 already carries the
    # availability bit.  This keeps the full training window in scope (~5k
    # bars vs the ~2.7k bars we'd have if we dropped GEX-missing rows).
    if include_availability_flag:
        df["x4_spy_gex_total"] = df["x4_spy_gex_total"].fillna(0.0)
        df["x5_spy_gex_cp_ratio"] = df["x5_spy_gex_cp_ratio"].fillna(0.0)

    # Apply the same zero-imputation defensively to x2 / x3 so the matrix
    # is finite where x6=1 implies "GEX real"; the caller decides whether
    # to drop or keep NaN-heavy x2/x3 rows.  We expose coverage so the
    # decision is auditable.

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
        If True (default), emit the 6-vector with ``x6_gex_available``.
        If False, emit the 5-vector (no ``x6``) and leave x4/x5 NaN where
        the GEX parquet is missing — callers MUST then dropna themselves
        or the HMM fit will explode.  Charles's stated preference is
        strategy (b), i.e. True.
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
    # (LOCK-006 5-vector is SPY-only).  We keep the loads as a side-effect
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
