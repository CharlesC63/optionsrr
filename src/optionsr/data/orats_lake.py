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
  chain), guarded to the predicate-derived chain-bearing universe (LOCK-048 D2
  staged draft): the legacy :data:`CHAIN_UNIVERSE` ETFs plus every ticker with at
  least one transcoded strikes partition per the transcoder's coverage manifest
  (``orats/_manifests/strikes_universe.parquet``). The historical claim that
  "single names carry dailies only" is falsified — the SMV vendor mirror carries
  full-market chains; single names were never chain-less, only never transcoded.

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
from optionsr.ingest.orats.strikes_transcode import UNIVERSE_MANIFEST_KEY

__all__ = [
    "CHAIN_UNIVERSE",
    "DATASETS",
    "LAKE_BUCKET",
    "LAKE_OUT",
    "NonChainTickerError",
    "chain_bearing_tickers",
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

#: The legacy REST-built chain floor: the 22 ETFs whose ``strikes`` partitions were
#: materialised by the ORATS REST backfill. Since LOCK-048 D2 (staged draft,
#: ``optionsr_logs/decisions/_staging/LOCK-048_DRAFT_quant_army_activation_and_strikes_universe.md``)
#: chain membership is PREDICATE-DERIVED, not hardcoded: a ticker is chain-bearing
#: iff it has ≥1 transcoded strikes partition per the transcoder coverage manifest
#: (``orats/_manifests/strikes_universe.parquet``) — see
#: :func:`chain_bearing_tickers`. The old doctrine "single names carry dailies
#: only" is FALSIFIED (the SMV vendor mirror has full-market chains; single names
#: were never chain-less, merely never transcoded). This frozenset remains as the
#: always-admitted floor that short-circuits WITHOUT any manifest/S3 read, so
#: legacy ETF reads never grow a network dependency.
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
    """Raised when ``strikes`` (the chain) is requested for a non-chain ticker.

    Since LOCK-048 D2 (staged draft) "non-chain" means: in NEITHER the legacy
    :data:`CHAIN_UNIVERSE` floor NOR the transcoder coverage manifest — i.e. no
    strikes partitions exist in the lake for the ticker.
    """


# --- predicate-derived chain universe (LOCK-048 D2 staged draft) --------------

#: Per-process cache for :func:`chain_bearing_tickers`. ``None`` = not yet
#: loaded; a frozenset (possibly just ``CHAIN_UNIVERSE`` after a fail-soft
#: manifest miss) once loaded. ``refresh=True`` re-reads.
_UNIVERSE_CACHE: frozenset[str] | None = None


def _load_strikes_universe_manifest(
    client_factory: Callable[[], Any] | None = None,
) -> set[str]:
    """Read the transcoder coverage manifest and return its distinct tickers.

    The manifest (``s3://{LAKE_BUCKET}/{UNIVERSE_MANIFEST_KEY}``) is written by
    :mod:`optionsr.ingest.orats.strikes_transcode` — one row per
    ``(ticker, yyyy, mm)`` that has a published strikes partition (columns:
    ``ticker, yyyy, mm, n_days, n_rows``).

    Fail-SOFT: any read failure (no credentials, missing key, network, corrupt
    parquet) logs a warning and returns the empty set, so membership falls back
    to :data:`CHAIN_UNIVERSE` only — the pre-expansion behaviour, never a crash.
    """
    factory = client_factory if client_factory is not None else _get_s3_client
    try:
        client = factory()
        resp = client.get_object(Bucket=LAKE_BUCKET, Key=UNIVERSE_MANIFEST_KEY)
        df = pd.read_parquet(io.BytesIO(resp["Body"].read()))
        return {str(t).upper() for t in df["ticker"].dropna().unique()}
    except Exception as exc:
        logger.warning(
            "orats_lake: strikes-universe manifest read failed "
            "(s3://%s/%s): %s — falling back to the legacy CHAIN_UNIVERSE-only "
            "chain membership",
            LAKE_BUCKET,
            UNIVERSE_MANIFEST_KEY,
            exc,
        )
        return set()


def chain_bearing_tickers(
    *,
    client_factory: Callable[[], Any] | None = None,
    refresh: bool = False,
) -> frozenset[str]:
    """Every ticker with strikes (chain) coverage in the lake.

    ``CHAIN_UNIVERSE`` (the legacy REST-built 22-ETF floor) union the tickers in the
    transcoder coverage manifest (LOCK-048 D2 staged draft). Cached per process;
    pass ``refresh=True`` to force a manifest re-read (e.g. after a transcode
    run publishes a new month). Fail-soft: an unreadable manifest degrades to
    ``CHAIN_UNIVERSE`` alone (with a logged warning), never raises.
    """
    global _UNIVERSE_CACHE
    if refresh or _UNIVERSE_CACHE is None:
        _UNIVERSE_CACHE = frozenset(
            CHAIN_UNIVERSE | _load_strikes_universe_manifest(client_factory)
        )
    return _UNIVERSE_CACHE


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


# --- monies_forecast derived columns (read-time enrichment) ------------------
#
# EDGE-01's trigger column ``iv_fcst_ratio`` is NOT a stored lake column; it is a
# cross-dataset ratio (30-day ATM implied IV ÷ ~20-day ATM forecast IV). We attach
# it here so the single-raw-column campaign runner can threshold it with no engine
# change. The on-disk parquet is untouched — this is a read-time enrichment, never
# a backfill, so the integrity audit is unaffected.
#
# Lake schema (audited 2026-06-08 against SPY/monies_forecast parquets):
# ``monies_forecast`` is an ORATS forecast surface keyed
# ``(trade_date, ticker, tenor_days, moneyness, iv_forecast)`` where
#   * ``moneyness`` is a 0-100 DELTA grid in steps of 5 (ATM == 50, NOT ~ 1.0), and
#   * ``tenor_days`` is the actual DTE to each LISTED expiry (sparse, date-varying),
#     so an exact 20-DTE row is rarely present.
# We therefore take the ATM (``moneyness == 50``) forecast term structure and
# linearly interpolate ``iv_forecast`` in DTE to exactly 20 days (ORATS orFcst20d
# convention; the ~10-day stagger vs the 30-day implied is the deliberate
# stretched-vs-expected gauge the EDGE-01 mechanism relies on).
_FCST_HORIZON_DTE = 20
_ATM_DELTA = 50.0
_TENOR_FALLBACK_DTE = 10  # accept the nearest listed tenor within ±this of 20 DTE


def _interp_atm_forecast_to_20(group: pd.DataFrame) -> float:
    """Linear-interpolate the ATM (``moneyness == 50``) ``iv_forecast`` to 20 DTE.

    Exact 20-DTE hit → that value; else interpolate between the two listed tenors
    bracketing 20; else the nearest listed tenor within ``±_TENOR_FALLBACK_DTE``;
    else ``NaN`` (caller logs ``orats_lake.iv_fcst_ratio.no_atm``).
    """
    g = group.dropna(subset=["iv_forecast"]).sort_values("tenor_days")
    if len(g) == 0:
        return float("nan")
    hit = g.loc[g["tenor_days"] == _FCST_HORIZON_DTE]
    if len(hit):
        return float(hit["iv_forecast"].iloc[0])
    below = g.loc[g["tenor_days"] < _FCST_HORIZON_DTE]
    above = g.loc[g["tenor_days"] > _FCST_HORIZON_DTE]
    if len(below) and len(above):
        lo, hi = below.iloc[-1], above.iloc[0]
        # Linear in DTE — ORATS orFcst20d convention.
        w = (_FCST_HORIZON_DTE - lo["tenor_days"]) / (hi["tenor_days"] - lo["tenor_days"])
        return float(lo["iv_forecast"] + w * (hi["iv_forecast"] - lo["iv_forecast"]))
    nearest = g.iloc[int((g["tenor_days"] - _FCST_HORIZON_DTE).abs().argmin())]
    if abs(int(nearest["tenor_days"]) - _FCST_HORIZON_DTE) <= _TENOR_FALLBACK_DTE:
        return float(nearest["iv_forecast"])
    return float("nan")


def _derive_monies_forecast(
    df: pd.DataFrame,
    ticker: str,
    start: date,
    end: date,
    *,
    out_uri: str,
    cache_dir: Path | None,
    client_factory: Callable[[], Any],
) -> pd.DataFrame:
    """Attach ``iv_fcst_ratio`` and ``iv_fcst_ratio_pctile_1y`` to a forecast frame.

    ``iv_fcst_ratio = summaries.iv_30d_smv ÷ interp(iv_forecast @ moneyness==50,
    DTE→20)``. The per-``(trade_date)`` scalar is broadcast to every row sharing
    that date (the runner dedupes by ``(ticker, trade_date)``, so broadcasting does
    not double-count). ``iv_fcst_ratio_pctile_1y`` is its trailing-252-day
    percentile rank (0-100), shaped like ``cores.iv_pctile_1y``.
    """
    empty = {"iv_fcst_ratio": "float64", "iv_fcst_ratio_pctile_1y": "float64"}
    if len(df) == 0:
        return df.assign(**{c: pd.Series(dtype=t) for c, t in empty.items()})

    # 1. ATM (delta==50) forecast surface, interpolated to exactly 20 DTE per date.
    atm = df.loc[df["moneyness"] == _ATM_DELTA, ["trade_date", "tenor_days", "iv_forecast"]]
    fcst20 = (
        atm.groupby("trade_date", group_keys=False)[["tenor_days", "iv_forecast"]]
        .apply(_interp_atm_forecast_to_20)
        .rename("_fcst_atm20")
        .reset_index()
    )
    fcst20["_jd"] = pd.to_datetime(fcst20["trade_date"]).dt.normalize()
    n_dates = pd.to_datetime(df["trade_date"]).dt.normalize().nunique()
    n_usable = int(fcst20.loc[fcst20["_fcst_atm20"].notna(), "_jd"].nunique())
    if n_dates - n_usable > 0:
        logger.warning(
            "orats_lake.iv_fcst_ratio.no_atm: %s of %s %s dates lack an ATM(delta=50) "
            "forecast within ±%sd of the 20-DTE horizon → iv_fcst_ratio=NaN there",
            n_dates - n_usable,
            n_dates,
            ticker,
            _TENOR_FALLBACK_DTE,
        )

    # 2. 30-day ATM implied IV (already decimal) from summaries over the same window.
    summaries = load_iv(
        ticker,
        "summaries",
        start=start,
        end=end,
        out_uri=out_uri,
        cache_dir=cache_dir,
        client_factory=client_factory,
    )
    if len(summaries) == 0 or "iv_30d_smv" not in summaries.columns:
        logger.warning(
            "orats_lake.iv_fcst_ratio.no_implied: summaries.iv_30d_smv unavailable for "
            "%s over %s..%s → iv_fcst_ratio=NaN",
            ticker,
            start,
            end,
        )
        return df.assign(iv_fcst_ratio=float("nan"), iv_fcst_ratio_pctile_1y=float("nan"))

    # 3. Ratio + trailing-252d percentile on a date-aligned, ascending series.
    imp = summaries[["trade_date", "iv_30d_smv"]].copy()
    imp["_jd"] = pd.to_datetime(imp["trade_date"]).dt.normalize()

    # Coverage tripwire (S3-V5): warn when summaries implied leg ends before the
    # requested window end, producing a silent NaN iv_fcst_ratio tail.
    summaries_max_ts = pd.to_datetime(imp["trade_date"]).max()
    summaries_max_ts = summaries_max_ts.normalize()
    summaries_max_date = summaries_max_ts.date()
    if summaries_max_date < end:
        # Count forecast dates that fall beyond summaries coverage — these are the
        # trigger-blind trading days for which iv_fcst_ratio will be NaN.
        fcst_max_jd = fcst20["_jd"].max()
        blind_days = (
            int(fcst20.loc[fcst20["_jd"] > summaries_max_ts, "_jd"].nunique())
            if fcst_max_jd > summaries_max_ts
            else 0
        )
        logger.warning(
            "orats_lake.iv_fcst_ratio.coverage_truncated: summaries implied leg for %s ends %s "
            "but %s requested through %s -> iv_fcst_ratio=NaN for %s trigger-blind trading day(s)",
            ticker,
            summaries_max_date,
            ticker,
            end,
            blind_days,
        )

    joined = (
        fcst20.merge(imp[["_jd", "iv_30d_smv"]], on="_jd", how="left")
        .sort_values("_jd")
        .reset_index(drop=True)
    )
    joined["iv_fcst_ratio"] = joined["iv_30d_smv"] / joined["_fcst_atm20"].replace(
        0.0, float("nan")
    )
    joined["iv_fcst_ratio_pctile_1y"] = (
        joined["iv_fcst_ratio"].rolling(window=252, min_periods=63).rank(pct=True) * 100.0
    )

    # 4. Broadcast the per-date scalars back onto every row of the source frame.
    # attrs are destroyed by merge (pandas 2.x), so capture the result and set them
    # after the merge so downstream callers (campaign runner, reports) can surface
    # the coverage end.
    out = df.merge(
        joined[["trade_date", "iv_fcst_ratio", "iv_fcst_ratio_pctile_1y"]],
        on="trade_date",
        how="left",
    )
    out.attrs["iv_fcst_ratio_coverage_end"] = summaries_max_date.isoformat()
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
        NonChainTickerError: ``dataset == "strikes"`` for a ticker in neither
            :data:`CHAIN_UNIVERSE` nor the transcoder coverage manifest
            (no strikes partitions exist in the lake — LOCK-048 D2 staged draft).
            Tickers in :data:`CHAIN_UNIVERSE` short-circuit WITHOUT a manifest
            (S3) read.
    """
    tk = ticker.upper()
    if dataset not in DATASETS:
        raise ValueError(f"unknown dataset {dataset!r}; expected one of {sorted(DATASETS)}")
    # Predicate-derived chain membership (LOCK-048 D2 staged draft). The legacy
    # CHAIN_UNIVERSE floor short-circuits FIRST so ETF reads never touch the
    # manifest (no S3 dependency for the pre-expansion universe).
    if (
        dataset == "strikes"
        and tk not in CHAIN_UNIVERSE
        and tk not in chain_bearing_tickers(client_factory=client_factory)
    ):
        raise NonChainTickerError(
            f"no strikes partitions exist in the lake for {tk} — chain membership "
            f"is predicate-derived (LOCK-048 D2 staged draft): the legacy "
            f"{len(CHAIN_UNIVERSE)}-ETF CHAIN_UNIVERSE floor plus every ticker "
            f"with >=1 transcoded strikes partition in the coverage manifest "
            f"(s3://{LAKE_BUCKET}/{UNIVERSE_MANIFEST_KEY}). Requested strikes "
            f"for {tk}."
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
    if dataset == "monies_forecast":
        out = _derive_monies_forecast(
            out,
            tk,
            start,
            end,
            out_uri=out_uri,
            cache_dir=cache_dir,
            client_factory=client_factory,
        )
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
    predicate-derived chain-universe guard (LOCK-048 D2 staged draft — raises
    :class:`NonChainTickerError` only for tickers with no strikes partitions in
    the lake, i.e. in neither :data:`CHAIN_UNIVERSE` nor the coverage manifest).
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
