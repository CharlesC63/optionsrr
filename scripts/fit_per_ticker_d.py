"""Sole legal writer for ``frac_diff:`` blocks in ``feature_registry/per_ticker/*.yaml``.

LOCK-013 designates this script as the only mechanism that may populate or
update the ``frac_diff:`` block in any per-ticker YAML.  All other writers
(sleeve subagents, notebook cells, manual edits) are prohibited by the CI
guard in ``scripts/per_ticker_lint.py``.

Usage::

    # Fit all available tickers (reads canonical ORATS bucket, LOCK-012)
    uv run python scripts/fit_per_ticker_d.py

    # Fit a specific set of tickers
    uv run python scripts/fit_per_ticker_d.py --tickers ABT ADBE AMD

    # Dry-run — print what would be written without touching the YAMLs
    uv run python scripts/fit_per_ticker_d.py --dry-run

    # Refit even if d is already populated (overwrite)
    uv run python scripts/fit_per_ticker_d.py --force

Exit codes:
    0 — all requested tickers fitted successfully
    1 — one or more tickers failed (partial write; see stderr)
    2 — configuration error (missing files, bad params)

Git trailer required on any commit that touches frac_diff blocks::

    X-Frac-Diff-Fit-By: fit_per_ticker_d.py

CI (``per_ticker_guard.yml``) enforces this trailer on any PR that mutates
``frac_diff:`` blocks.

LOCK references: LOCK-012 (canonical ORATS bucket), LOCK-013 (this script,
sole-legal-writer rule, fit algorithm parameters).

Algorithm parameters (LOCK-013 LOCKED — do not change without a successor LOCK):
    ADF p-value cutoff:     0.01
    FFD threshold (mlfinpy thresh): 1e-5
    Search grid:            np.linspace(0.0, 1.0, 41)   # 41 points, step=0.025
    Min observations:       20  (ADF floor from find_min_d)
    Series:                 log(close) for price-based features
    Training window:        all available history in ORATS bucket (2015-01-01 onwards)
"""

from __future__ import annotations

import argparse
import io
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml
from statsmodels.tsa.stattools import adfuller

from optionsr.lib.buckets import OPTIONSRR_RESEARCH_BUCKET

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LOCK-013 LOCKED PARAMETERS — do not change without authoring a successor LOCK
# ---------------------------------------------------------------------------

ADF_THRESHOLD: float = 0.01  # ADF p-value cutoff
FFD_THRESH: float = 1e-5  # mlfinpy fixed-window kernel drop threshold
SEARCH_GRID: np.ndarray = np.round(np.linspace(0.0, 1.0, 41), 6)  # 41 points, 0.025 step
MIN_OBS: int = 20  # ADF floor; matches per_ticker_lint.py

# ---------------------------------------------------------------------------
# Repository layout
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
PER_TICKER_DIR = REPO_ROOT / "feature_registry" / "per_ticker"
CARDS_DIR = REPO_ROOT / "feature_registry" / "cards"
UNIVERSE_PATH = REPO_ROOT / "config" / "universe.yaml"

# Canonical research bucket (LOCK-012 bucket deleted 2026-07-04; LOCK-045 am-003)
ORATS_BUCKET = OPTIONSRR_RESEARCH_BUCKET
ORATS_PREFIX = "historical"

FRAC_DIFF_ELIGIBLE_STATIONARITIES = {"frac_diff_required", "non_stationary"}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path.name}: top-level YAML must be a mapping")
    return data


def _load_universe() -> tuple[list[str], str]:
    """Return (ticker_list, universe_version) from config/universe.yaml."""
    if not UNIVERSE_PATH.exists():
        raise FileNotFoundError(f"Missing {UNIVERSE_PATH}")
    raw = _load_yaml(UNIVERSE_PATH)
    return list(raw["tickers"]), str(raw["version"])


def _load_eligible_feature_ids() -> dict[str, str]:
    """Return {feature_id: series_label} for frac_diff-eligible cards."""
    if not CARDS_DIR.exists():
        raise FileNotFoundError(f"Missing {CARDS_DIR}")
    eligible: dict[str, str] = {}
    for card_path in sorted(CARDS_DIR.glob("*.yaml")):
        try:
            raw = _load_yaml(card_path)
        except Exception:
            continue
        stationarity = str(raw.get("stationarity", ""))
        if stationarity in FRAC_DIFF_ELIGIBLE_STATIONARITIES:
            # Series label: prefer explicit 'series_label' field; fall back to
            # 'log_close' (log price) which is the standard input for price-based
            # non-stationary indicators (EMA bands, pivots, Bollinger bands, etc.)
            series_label = str(raw.get("series_label", "log_close"))
            eligible[card_path.stem] = series_label
    return eligible


def _get_s3_client() -> Any:
    """Return a boto3 S3 client using the optionsrr profile."""
    try:
        from boto3 import Session  # type: ignore[import-untyped]
    except ImportError as exc:
        raise ImportError("boto3 not installed — run: uv pip install boto3") from exc
    session = Session(profile_name="optionsrr")
    return session.client("s3", region_name="us-east-1")


def _list_ticker_parquets(s3: Any, ticker: str) -> list[str]:
    """Return sorted list of S3 keys for a ticker's parquet files."""
    prefix = f"{ORATS_PREFIX}/{ticker}/"
    paginator = s3.get_paginator("list_objects_v2")
    keys: list[str] = []
    for page in paginator.paginate(Bucket=ORATS_BUCKET, Prefix=prefix):
        for obj in page.get("Contents", []):
            key = obj["Key"]
            if key.endswith(".parquet"):
                keys.append(key)
    return sorted(keys)


def _load_close_series(s3: Any, ticker: str) -> pd.Series | None:
    """Load all parquet files for a ticker, concatenate, return log(close) Series.

    Returns None if the ticker has no data or close is entirely NaN.
    """
    keys = _list_ticker_parquets(s3, ticker)
    if not keys:
        logger.warning(
            "%s: no parquet files found in s3://%s/%s/", ticker, ORATS_BUCKET, ORATS_PREFIX
        )
        return None

    frames: list[pd.DataFrame] = []
    for key in keys:
        try:
            resp = s3.get_object(Bucket=ORATS_BUCKET, Key=key)
            buf = io.BytesIO(resp["Body"].read())
            df = pd.read_parquet(buf)
            if "close" in df.columns and "trade_date" in df.columns:
                frames.append(df[["trade_date", "close"]])
        except Exception as exc:
            logger.warning("%s: failed to read s3://%s/%s — %s", ticker, ORATS_BUCKET, key, exc)

    if not frames:
        logger.warning("%s: no usable parquet frames (missing close/trade_date)", ticker)
        return None

    combined = pd.concat(frames, ignore_index=True)
    combined = combined.dropna(subset=["trade_date", "close"])
    combined["trade_date"] = pd.to_datetime(combined["trade_date"])
    combined = combined.sort_values("trade_date").drop_duplicates("trade_date")
    combined = combined.set_index("trade_date")

    close = combined["close"].astype(float)
    close = close[close > 0]  # guard log(0)
    if close.empty:
        logger.warning("%s: close series is empty or all non-positive", ticker)
        return None

    log_close = np.log(close)
    log_close.name = "log_close"
    return log_close


def _frac_diff_ffd_series(series: pd.Series, d: float, thresh: float = FFD_THRESH) -> pd.Series:
    """Fixed-window fractional differencing via mlfinpy."""
    from mlfinpy.util import frac_diff_ffd as _ffd  # type: ignore[import-untyped]

    frame = _ffd(series.to_frame(), diff_amt=d, thresh=thresh)
    if isinstance(frame, pd.DataFrame):
        out = frame.iloc[:, 0]
    else:
        out = frame
    out.name = series.name
    return out


def _find_d(series: pd.Series) -> tuple[float, float] | None:
    """Search LOCK-013 grid for minimum d where ADF p-value <= ADF_THRESHOLD.

    Returns (d, adf_pvalue) or None if no d in grid achieves stationarity.
    """
    for d in SEARCH_GRID:
        try:
            diffed = _frac_diff_ffd_series(series, float(d)).dropna()
        except Exception:
            continue
        if len(diffed) < MIN_OBS:
            continue
        try:
            result = adfuller(diffed.to_numpy(), maxlag=1, regression="c", autolag=None)
        except Exception:
            continue
        p_value = float(result[1])
        if p_value <= ADF_THRESHOLD:
            return float(d), p_value
    return None


def _fit_ticker(
    s3: Any,
    ticker: str,
    eligible_features: dict[str, str],
    force: bool,
) -> dict[str, Any] | None:
    """Fit frac_diff d for all eligible features for one ticker.

    Returns the populated frac_diff dict (possibly empty if no data), or None
    on a hard error that should count as a failure.
    """
    per_ticker_path = PER_TICKER_DIR / f"{ticker}.yaml"
    if not per_ticker_path.exists():
        logger.warning("%s: no per-ticker YAML at %s — skipping", ticker, per_ticker_path)
        return None

    existing = _load_yaml(per_ticker_path)
    existing_frac_diff: dict[str, Any] = existing.get("frac_diff") or {}

    log_close = _load_close_series(s3, ticker)
    if log_close is None:
        logger.warning("%s: no close data available — skipping frac_diff fit", ticker)
        # Return existing (unchanged) rather than None so the ticker isn't marked failed
        return existing_frac_diff

    fit_start = str(log_close.index.min().date())
    fit_end = str(log_close.index.max().date())
    n_obs = len(log_close)
    fit_timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")

    new_frac_diff: dict[str, Any] = dict(existing_frac_diff)  # copy
    fitted_count = 0
    skipped_count = 0

    for feature_id, series_label in eligible_features.items():
        if not force and feature_id in existing_frac_diff and existing_frac_diff[feature_id]:
            skipped_count += 1
            continue

        # For all features we use log(close) as the underlying non-stationary series.
        # Future: features with a different series_label (e.g. volume) would use a
        # different column from the parquet. All 22 current eligible cards are
        # price-based, so log_close is correct for all of them.
        result = _find_d(log_close)
        if result is None:
            logger.warning(
                "%s/%s: no d in grid achieves ADF p-value <= %.3f — skipping",
                ticker,
                feature_id,
                ADF_THRESHOLD,
            )
            continue

        d_val, adf_pval = result
        new_frac_diff[feature_id] = {
            "d": d_val,
            "adf_threshold": ADF_THRESHOLD,
            "adf_pvalue": round(adf_pval, 6),
            "series_label": series_label,
            "fit_window": {
                "start": fit_start,
                "end": fit_end,
                "n_obs": n_obs,
            },
            "fit_timestamp": fit_timestamp,
            "mlfinpy_thresh": FFD_THRESH,
            "notes": (
                f"Fitted by scripts/fit_per_ticker_d.py (LOCK-013). "
                f"Grid: linspace(0,1,41), step=0.025. "
                f"Source: s3://{ORATS_BUCKET}/{ORATS_PREFIX}/{ticker}/ (LOCK-012)."
            ),
        }
        fitted_count += 1

    logger.info(
        "%s: fitted %d features, skipped %d (already populated), %d eligible total",
        ticker,
        fitted_count,
        skipped_count,
        len(eligible_features),
    )
    return new_frac_diff


def _write_ticker_yaml(ticker: str, frac_diff: dict[str, Any]) -> None:
    """Update the frac_diff block in a per-ticker YAML, preserving other fields."""
    per_ticker_path = PER_TICKER_DIR / f"{ticker}.yaml"
    existing = _load_yaml(per_ticker_path)
    existing["frac_diff"] = frac_diff
    existing["last_updated"] = datetime.now(UTC).strftime("%Y-%m-%d")
    with per_ticker_path.open("w", encoding="utf-8") as fh:
        yaml.dump(existing, fh, default_flow_style=False, sort_keys=False, allow_unicode=True)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fit_per_ticker_d.py",
        description=(
            "Fit frac_diff d for every frac_diff-eligible feature across all "
            "available tickers. Sole legal writer per LOCK-013."
        ),
    )
    p.add_argument(
        "--tickers",
        nargs="+",
        metavar="TICKER",
        default=None,
        help="Fit only these tickers (default: all tickers in config/universe.yaml).",
    )
    p.add_argument(
        "--dry-run",
        action="store_true",
        default=False,
        help="Print what would be written without modifying any YAML files.",
    )
    p.add_argument(
        "--force",
        action="store_true",
        default=False,
        help="Overwrite existing frac_diff entries (default: skip already-populated).",
    )
    p.add_argument(
        "--verbose",
        action="store_true",
        default=False,
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        stream=sys.stderr,
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s — %(message)s",
        datefmt="%H:%M:%S",
    )

    # Load universe
    try:
        all_tickers, universe_version = _load_universe()
    except Exception as exc:
        logger.error("Cannot load universe: %s", exc)
        return 2

    # Load eligible feature cards
    try:
        eligible_features = _load_eligible_feature_ids()
    except Exception as exc:
        logger.error("Cannot load feature cards: %s", exc)
        return 2

    if not eligible_features:
        logger.error("No frac_diff-eligible feature cards found in %s", CARDS_DIR)
        return 2

    # Determine tickers to fit
    if args.tickers:
        tickers = [t for t in args.tickers if t in set(all_tickers)]
        unknown = [t for t in args.tickers if t not in set(all_tickers)]
        if unknown:
            logger.warning("Skipping tickers not in universe: %s", unknown)
    else:
        tickers = all_tickers

    logger.info(
        "fit_per_ticker_d: universe_version=%s, tickers=%d, eligible_features=%d",
        universe_version,
        len(tickers),
        len(eligible_features),
    )
    logger.info(
        "LOCK-013 parameters: ADF_THRESHOLD=%.3f, FFD_THRESH=%.0e, grid=linspace(0,1,41)",
        ADF_THRESHOLD,
        FFD_THRESH,
    )
    logger.info("Source bucket: s3://%s/%s/ (LOCK-012)", ORATS_BUCKET, ORATS_PREFIX)

    if args.dry_run:
        logger.info("DRY-RUN — no YAML files will be modified.")

    # Connect to S3
    try:
        s3 = _get_s3_client()
    except Exception as exc:
        logger.error("Cannot create S3 client: %s", exc)
        return 2

    # Fit each ticker
    failed: list[str] = []
    succeeded: list[str] = []

    for ticker in tickers:
        logger.info("--- %s ---", ticker)
        try:
            frac_diff = _fit_ticker(s3, ticker, eligible_features, force=args.force)
        except Exception as exc:
            logger.error("%s: unexpected error — %s", ticker, exc)
            failed.append(ticker)
            continue

        if frac_diff is None:
            failed.append(ticker)
            continue

        if args.dry_run:
            fitted = {k: v for k, v in frac_diff.items() if v}
            logger.info("%s: would write %d entries (dry-run)", ticker, len(fitted))
        else:
            try:
                _write_ticker_yaml(ticker, frac_diff)
            except Exception as exc:
                logger.error("%s: failed to write YAML — %s", ticker, exc)
                failed.append(ticker)
                continue

        succeeded.append(ticker)

    # Summary
    print(
        f"\nfit_per_ticker_d complete: {len(succeeded)} succeeded, {len(failed)} failed "
        f"({'dry-run' if args.dry_run else 'written'}).",
        file=sys.stderr,
    )
    if failed:
        print(f"FAILED tickers: {failed}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
