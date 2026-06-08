"""Partition-aware reader for the materialised ORATS research lake.

See ``docs/architecture/RESEARCH_DATA_LAKE.md`` (audited 2026-06-08, live S3 read)
and ``docs/architecture/data_dictionary.md`` for the dataset/column contract.

The lake is the LOCK-009-v2 ``MonthPartition`` store::

    s3://optionsrr-orats-569016464204/historical/
        {ticker}/{dataset}/yyyy=YYYY/mm=MM/{ticker}_{dataset}_{YYYY-MM}.parquet

This module **reads** those already-backfilled parquets — it is the research-side
read path, distinct from the REST API-fetch clients under ``data/historical/``
(``orats_cores.py`` et al.) which *materialise* the lake from the ORATS API. It
enumerates the month partitions covering ``[start, end]``, reads each (from S3 or a
``file://`` mirror), writes a local cache mirror (skip-existing), concatenates, trims
to the exact date window, and normalises the IV scale.

Two entry points:

* :func:`load_iv` — any of the eight EOD datasets
  (``cores dailies hvs ivrank monies_forecast monies_implied strikes summaries``).
* :func:`load_chain` — convenience wrapper for ``dataset="strikes"`` (the option
  chain), guarded to the chain-bearing ETF universe.

**IV scale (the audited foot-gun).** ``cores`` IV columns are vendor *percent*
(``atm_iv_30d`` ≈ 10.7) while ``summaries`` / ``strikes`` IV are *decimals*
(``iv_30d_smv`` ≈ 0.107, ``mid_iv`` ≈ 0.21). :func:`load_iv` normalises ``cores``
to decimals by default so every IV in the system is on one scale.

**Split convention (CRITICAL — see data_dictionary.md "Adjustment conventions").**
The three price surfaces carry DIFFERENT split conventions:

* ``dailies`` returned here are **split-ADJUSTED** (back-adjusted, continuous). Do NOT
  apply ``corporate_actions`` / :func:`optionsr.data.adjusted.load_adjusted_ohlcv` to
  them (double-adjust), and NEVER use them for split detection — they are structurally
  blind to splits (SMH's known 2:1 reads flat in ``dailies``).
* ``strikes`` are **as-traded / RAW** — they track the raw underlying. For moneyness,
  pair them with a RAW underlying (the Massive raw bars), never with adjusted ``dailies``.
* The Massive bars (``optionsr.data.adjusted`` / ``massive_loader``) are **RAW**; that is
  the source of truth for split detection and the input to back-adjustment.

**Schema caveat.** The dataset column sets and the ``cores`` percent-IV column list
below are transcribed from the 2026-06-08 audit doc; they are *confirmed* against
the live parquets by the integrity audit (``scripts/audit_research_lake.py``). If the
audit reports a column-name drift, update the constants here in one place.
"""

from __future__ import annotations

import io
import logging
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import pandas as pd

from optionsr.data.historical._orats_base import _get_s3_client
from optionsr.ingest.orats.paths import (
    CANONICAL_BUCKET,
    MonthPartition,
    iter_months,
    parse_out_uri,
)

__all__ = [
    "CHAIN_UNIVERSE",
    "DATASETS",
    "LAKE_BUCKET",
    "LAKE_OUT",
    "NonChainTickerError",
    "load_chain",
    "load_iv",
]

logger = logging.getLogger("optionsr.data.orats_lake")

LAKE_BUCKET = CANONICAL_BUCKET
LAKE_OUT = f"s3://{LAKE_BUCKET}/historical/"

#: The eight EOD datasets materialised for the chain universe (audit 2026-06-08).
DATASETS: frozenset[str] = frozenset(
    {
        "cores",
        "dailies",
        "hvs",
        "ivrank",
        "monies_forecast",
        "monies_implied",
        "strikes",
        "summaries",
    }
)

#: ETFs that carry full option chains (the ``strikes`` dataset). Single names in the
#: lake carry ``dailies`` only — requesting ``strikes`` for them raises
#: :class:`NonChainTickerError`.
#:
#: NOTE: ``RESEARCH_DATA_LAKE.md`` says "21 ETFs" but enumerates 22 — the extra is
#: ``XLC``, flagged ``*`` for a shorter chain history (lists ~2018+). All 22 carry a
#: ``strikes`` dataset, so all 22 are admitted here; the integrity audit emits the
#: per-ticker chain-coverage truth (first/last chain date) that settles the "21 vs 22".
CHAIN_UNIVERSE: frozenset[str] = frozenset(
    {
        "SPY", "QQQ", "IWM", "DIA",
        "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY",
        "SMH", "GDX", "XBI", "KRE", "ITB", "IYR", "XOP",
    }
)  # fmt: skip

#: ``cores`` IV columns quoted in vendor percent (÷100 → decimal). Other ``cores``
#: fields (``iv_pctile_1y`` is a 0-100 percentile; ``skew_30d`` is already a ratio)
#: are left untouched.
_CORES_PERCENT_IV_COLS: tuple[str, ...] = ("atm_iv_30d", "atm_iv_60d", "atm_iv_90d")

#: Every dataset carries these identity columns; their absence means a corrupt or
#: mis-keyed partition and is a hard error (not a silent NaN).
_REQUIRED_IDENTITY_COLS: tuple[str, ...] = ("trade_date", "ticker")


class NonChainTickerError(ValueError):
    """Raised when ``strikes`` (the chain) is requested for a non-chain ticker."""


def _read_partition_s3(
    bucket: str,
    key: str,
    client_factory: Callable[[], Any],
) -> pd.DataFrame | None:
    """Read one parquet partition from S3, or ``None`` if the key is absent.

    A missing partition (sparse month, untraded ticker) is non-fatal and returns
    ``None``; any other client error propagates.
    """
    client = client_factory()
    try:
        resp = client.get_object(Bucket=bucket, Key=key)
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        if code in ("NoSuchKey", "404", "NotFound"):
            logger.debug("lake partition absent: s3://%s/%s", bucket, key)
            return None
        raise
    return pd.read_parquet(io.BytesIO(resp["Body"].read()))


def _read_partition_local(path: Path) -> pd.DataFrame | None:
    """Read one parquet partition from a local/``file://`` mirror, or ``None``."""
    if not path.is_file():
        return None
    return pd.read_parquet(path)


def _write_cache(df: pd.DataFrame, cache_path: Path) -> None:
    """Mirror a fetched partition to the local cache (atomic temp→rename)."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = cache_path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp)
    os.replace(tmp, cache_path)


def _validate_integrity(df: pd.DataFrame, dataset: str, ticker: str) -> None:
    """Assert the identity columns are present; raise on a corrupt partition."""
    missing = [c for c in _REQUIRED_IDENTITY_COLS if c not in df.columns]
    if missing:
        raise ValueError(
            f"orats_lake: {ticker} {dataset} partition missing required column(s) "
            f"{missing}; columns present={list(df.columns)}"
        )


def _normalize_cores_iv(df: pd.DataFrame) -> pd.DataFrame:
    """Divide the vendor-percent ``cores`` IV columns by 100 (→ decimal)."""
    out = df.copy()
    for col in _CORES_PERCENT_IV_COLS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce") / 100.0
    return out


def load_iv(
    ticker: str,
    dataset: str,
    *,
    start: date,
    end: date,
    out_uri: str = LAKE_OUT,
    cache_dir: Path | None = Path("data/cache/orats_lake"),
    normalize_iv: bool = True,
    client_factory: Callable[[], Any] = _get_s3_client,
) -> pd.DataFrame:
    """Read one ORATS lake ``dataset`` for ``ticker`` over ``[start, end]`` inclusive.

    Enumerates the month partitions, reads each from ``out_uri`` (S3 or a ``file://``
    mirror) unless already cached under ``cache_dir``, mirrors fetches to the cache,
    concatenates, trims to the exact ``[start, end]`` window, and (for ``cores``,
    when ``normalize_iv``) normalises the percent IV columns to decimals.

    Args:
        ticker: underlying symbol (case-insensitive; upper-cased internally).
        dataset: one of :data:`DATASETS`.
        start, end: inclusive date window.
        out_uri: lake root, ``s3://bucket/historical/`` or ``file:///abs/historical-root``.
        cache_dir: local mirror root; ``None`` disables caching. Skip-existing.
        normalize_iv: divide ``cores`` percent IV columns by 100 (no-op otherwise).
        client_factory: zero-arg factory returning a boto3 S3 client (injected in tests).

    Returns:
        A row-per-(trade_date) frame with the dataset's columns, sorted by
        ``trade_date``; empty (zero-row) frame if no partition has data.

    Raises:
        ValueError: ``dataset`` not in :data:`DATASETS`, or a partition is missing an
            identity column.
        NonChainTickerError: ``dataset == "strikes"`` for a non-chain ticker.
    """
    tk = ticker.upper()
    if dataset not in DATASETS:
        raise ValueError(f"unknown dataset {dataset!r}; expected one of {sorted(DATASETS)}")
    if dataset == "strikes" and tk not in CHAIN_UNIVERSE:
        raise NonChainTickerError(
            f"{tk} has no option chain in the lake — the chain (strikes) universe is "
            f"the {len(CHAIN_UNIVERSE)} chain-bearing ETFs; single names carry "
            f"'dailies' only. Requested strikes for {tk}."
        )

    is_s3, bucket, prefix_base, local_base = parse_out_uri(out_uri)

    frames: list[pd.DataFrame] = []
    for year, month in iter_months(start, end):
        part = MonthPartition(ticker=tk, source=dataset, year=year, month=month)
        cache_path = part.local_path(cache_dir) if cache_dir is not None else None

        df: pd.DataFrame | None = None
        if cache_path is not None and cache_path.is_file():
            df = pd.read_parquet(cache_path)
        else:
            if is_s3:
                df = _read_partition_s3(bucket, part.s3_key(prefix_base), client_factory)
            else:
                assert local_base is not None  # parse_out_uri guarantees for file://
                df = _read_partition_local(part.local_path(local_base))
            if df is not None and cache_path is not None:
                _write_cache(df, cache_path)

        if df is not None and not df.empty:
            _validate_integrity(df, dataset, tk)
            frames.append(df)

    if not frames:
        logger.info("orats_lake: no %s data for %s over %s..%s", dataset, tk, start, end)
        return pd.DataFrame()

    out = pd.concat(frames, ignore_index=True)
    trade_date = pd.to_datetime(out["trade_date"]).dt.date
    window = (trade_date >= start) & (trade_date <= end)
    out = out.loc[window].sort_values("trade_date").reset_index(drop=True)

    if normalize_iv and dataset == "cores":
        out = _normalize_cores_iv(out)
    return out


def load_chain(
    ticker: str,
    *,
    start: date,
    end: date,
    out_uri: str = LAKE_OUT,
    cache_dir: Path | None = Path("data/cache/orats_lake"),
    client_factory: Callable[[], Any] = _get_s3_client,
) -> pd.DataFrame:
    """Read the EOD option chain (``strikes``) for ``ticker`` over ``[start, end]``.

    Thin wrapper over :func:`load_iv` with ``dataset="strikes"``; inherits the
    chain-universe guard (raises :class:`NonChainTickerError` for single names).
    """
    return load_iv(
        ticker,
        "strikes",
        start=start,
        end=end,
        out_uri=out_uri,
        cache_dir=cache_dir,
        normalize_iv=False,
        client_factory=client_factory,
    )
