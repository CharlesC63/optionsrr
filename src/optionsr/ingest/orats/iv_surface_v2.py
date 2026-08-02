"""Chain-derived ``iv_surface`` SCHEMA v2 derivation (LOCK-048 amendment 002 A1).

Extends the v1 dataset (:mod:`optionsr.ingest.orats.iv_surface`) with the ten
am-002 Decision A1 columns — risk reversal, smile curvature, IV-RV gap,
vol-of-vol, OI-weighted call-put spread, net dealer-gamma proxy, day-over-day
net-OI change, event-uncertainty magnitude + kink diagnostic, and the
vendor-financing borrow proxy — each carrying a BINDING role
(:mod:`optionsr.agents.research.column_roles`).

Every estimator formula, constant, filter, NaN boundary and min-support rule
is PINNED by ``optionsr_logs/build_2026_07_10/IV_SURFACE_V2_SPEC.md`` (the
C-0-style pin, authored BEFORE any v2 partition write). Formula changes after
the first v2 partition write require a further LOCK-048 amendment.

Inputs (local-only ingress, LOCK-048 am-001 A1 doctrine unchanged):

* the LOCAL transcoded ``strikes`` lake mirror (as v1) — sanitized per the
  O-0b sentinel rule (``mid_iv <= 0`` is MISSING, spec §2);
* the LOCAL raw SMV zip mirror (spec §4) — vendor financing fields + spot +
  the optional ``smoothSmvVol`` degenerate-quote fallback, reduced day-major
  to compact per-month financing tables by :func:`stage_financing_month` /
  :func:`assemble_financing_month`. An absent day degrades the raw-dependent
  columns to NaN, loudly counted — never fetched;
* the LOCAL Massive bars mirror — ``rv_21d`` + the trailing dollar-volume
  normalizer, via an injectable ``bars_loader`` seam.

Rails (all inherited from v1, spec §1):

* R3/R3' — atomic immutable writes; the v2 SCHEMA derivation hard-requires
  ``derivation_version >= MIN_DERIVATION_VERSION_V2`` (= 3, above the deep
  window's recorded version 2) and the v1 ``DerivationVersionError`` guard
  still forbids any silent overwrite. Existing transcoded ``strikes``
  partitions are NEVER written by this job.
* R4 — every S3 call charged to an :class:`optionsr.lib.s3_budget.S3Budget`
  BEFORE issue; the am-003 A1 ceilings (4M requests / 30 GB decimal) are
  code-enforced here (:func:`enforce_am002_budget_ceiling`).
* Sidecar-only resume — v1 :class:`TickerDoneRecord` done records; the
  financing staging keeps its own month sidecars.
* Local-only ingress — v1 :class:`LocalOnlyClient` (sole legal GET = the
  coverage manifest).
"""

from __future__ import annotations

import datetime as dt
import io
import json
import logging
import math
import os
import re
import threading
import zipfile
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.orats.iv_surface import (
    IV_SURFACE_MANIFEST_KEY,
    MIN_BRACKET_DTE,
    LocalOnlyClient,
    LocalOnlyDoctrineError,
    PercentileState,
    TickerDoneRecord,
    _default_client_factory,
    _fit_expiry,
    _is_missing_key_error,
    _node,
    _publish_partition,
    _skew_at_node,
    discover_local_strikes_tickers,
    load_recorded_versions,
)
from optionsr.ingest.orats.manifest import Manifest
from optionsr.ingest.orats.paths import CANONICAL_BUCKET, MonthPartition
from optionsr.ingest.orats.schemas import validate_dataframe
from optionsr.ingest.orats.strikes_transcode import _lake_ticker, read_smv_zip
from optionsr.lib.s3_budget import S3Budget, S3BudgetExceededError

__all__ = [
    "AM002_MAX_BYTES",
    "AM002_MAX_REQUESTS",
    "FINANCING_COLUMNS",
    "MIN_DERIVATION_VERSION_V2",
    "NEW_COLUMNS_V2",
    "OUT_COLUMNS_V2",
    "SCHEMA_VERSION_V2",
    "STRIKES_READ_COLUMNS_V2",
    "Am002BudgetCeilingError",
    "DOiState",
    "FinancingSidecar",
    "ReconcileOnlyClient",
    "SchemaVersionError",
    "V2TrailingState",
    "VolOfVolState",
    "apply_smooth_vol_fallback",
    "assemble_financing_month",
    "attach_trailing_v2",
    "bars_features",
    "derive_month_frame_v2",
    "discover_local_smv_zips",
    "enforce_am002_budget_ceiling",
    "extract_financing_day",
    "extract_smooth_vol_day",
    "load_financing_month",
    "load_smooth_month",
    "merge_universe_manifest_v2",
    "month_table_v2",
    "reconcile_orphans",
    "run_derivation_v2",
    "run_ticker_v2",
    "sanitize_strikes",
    "stage_financing_month",
]

logger = logging.getLogger("optionsr.ingest.orats.iv_surface_v2")

#: Spec §1 — v2 partitions carry the 20-column superset schema.
SCHEMA_VERSION_V2 = 2

#: Spec §1 — the coverage manifest already records derivation_version 2 (deep
#: window); the SCHEMA-v2 derivation must publish strictly above it.
MIN_DERIVATION_VERSION_V2 = 3

#: LOCK-048 am-003 A1 — publish ceilings, CODE-enforced (R4 rail). Revised
#: from am-002's 100k/10GB after the first production run measured ~94
#: partition PUTs per ticker (MonthPartition shape, ~22x the am-002 figure).
#: Bytes stay on the DECIMAL (10^9) reading — the conservative interpretation.
AM002_MAX_REQUESTS = 4_000_000
AM002_MAX_BYTES = 30 * 10**9  # 30 GB (decimal)

# --- pinned estimator constants (spec §3; do not tune without an amendment) --
SMILE_DELTA_LO = 0.10
SMILE_DELTA_HI = 0.90
SMILE_MIN_STRIKES = 5
VOL_SPREAD_DELTA_LO = 0.20
VOL_SPREAD_DELTA_HI = 0.80
EVENT_RATIO_PIN = 1.5
EVENT_FRONT_MAX_DTE = 45
EVENT_MIN_DTE = 1
EVENT_DAYS_PER_YEAR = 365
RV_WINDOW = 21
RV_MIN_PERIODS = 15
RV_ANNUALIZATION = 252
VOLVOL_WINDOW = 21
VOLVOL_MIN_PERIODS = 15
DOLLAR_VOL_WINDOW = 21
DOLLAR_VOL_MIN_PERIODS = 15
OI_NORM_WINDOW = 21
OI_NORM_MIN_PERIODS = 15
CONTRACT_MULTIPLIER = 100.0
GAMMA_MOVE_FRACTION = 0.01
BORROW_MIN_DTE = 5
BORROW_FLAT_LO = 20  # 30 - 10 (v1 flat window below)
BORROW_FLAT_HI = 45  # 30 + 15 (v1 flat window above)
NEAREST_30D_TARGET = 30

#: Strikes columns the v2 estimators touch (v1 set + strike/gamma/OI).
STRIKES_READ_COLUMNS_V2: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "expir_date",
    "option_type",
    "strike",
    "delta",
    "mid_iv",
    "gamma",
    "open_interest",
)

#: Published column order (spec §3): the v1 ten, then the am-002 ten.
OUT_COLUMNS_V2: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "atm_iv_30d",
    "atm_iv_60d",
    "atm_iv_90d",
    "skew_30d",
    "term_slope_30_90",
    "iv_pctile_1y",
    "n_expiries_used_30d",
    "atm_support_30d",
    "rr25_30d",
    "smile_curv_30d",
    "iv_rv_gap_30d",
    "vol_of_vol_30d",
    "vol_spread_30d",
    "net_gamma_oi",
    "d_oi_net_1d",
    "implied_event_move",
    "event_kink_days",
    "borrow_30d",
)

#: The ten NEW columns (everything past the v1 set) — consumed by the role
#: registry completeness test (spec §5.3).
NEW_COLUMNS_V2: tuple[str, ...] = OUT_COLUMNS_V2[10:]

_OUT_ARROW_SCHEMA_V2 = pa.schema(
    [
        ("trade_date", pa.string()),
        ("ticker", pa.string()),
        ("atm_iv_30d", pa.float64()),
        ("atm_iv_60d", pa.float64()),
        ("atm_iv_90d", pa.float64()),
        ("skew_30d", pa.float64()),
        ("term_slope_30_90", pa.float64()),
        ("iv_pctile_1y", pa.float64()),
        ("n_expiries_used_30d", pa.int64()),
        ("atm_support_30d", pa.int64()),
        ("rr25_30d", pa.float64()),
        ("smile_curv_30d", pa.float64()),
        ("iv_rv_gap_30d", pa.float64()),
        ("vol_of_vol_30d", pa.float64()),
        ("vol_spread_30d", pa.float64()),
        ("net_gamma_oi", pa.float64()),
        ("d_oi_net_1d", pa.float64()),
        ("implied_event_move", pa.float64()),
        ("event_kink_days", pa.float64()),
        ("borrow_30d", pa.float64()),
    ]
)

#: Per-(trade_date, ticker, expir_date) financing table columns (spec §4).
FINANCING_COLUMNS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "expir_date",
    "spot",
    "i_rate",
    "div_rate",
    "residual_rate",
    "n_rows",
    "n_residual_parsed",
)


class SchemaVersionError(RuntimeError):
    """The v2 derivation was invoked below :data:`MIN_DERIVATION_VERSION_V2` (spec §1)."""


class Am002BudgetCeilingError(RuntimeError):
    """A budget above the am-002 Condition 2 ceilings was requested (R4, code-enforced)."""


def _default_client_factory_v2(
    *, max_pool_connections: int = 10
) -> Any:  # pragma: no cover - network
    """A DEDICATED pool-sized derivation client (the uf parallel-publish
    mechanism, commit 9bc874a — NOT the process-wide ``_orats_base`` singleton,
    which carries no botocore Config -> pool 10). At >10 publish workers
    urllib3's default pool would open-and-discard a fresh TLS connection per
    overflow request, silently ~40% slower and log-flooding — an efficiency
    leak that destroys the speedup, not a correctness bug. ``standard`` retries
    add a client-shared retry-quota token bucket that prevents a synchronized
    retry storm across N threads (``legacy`` cannot); ``adaptive`` is rejected
    — its client-side rate limiter makes throughput nondeterministic under a
    hash-pinned rail. Retries are transparent and do not alter output bytes,
    so the serial (workers=1) path stays byte-identical."""
    from boto3 import Session
    from botocore.config import Config

    return Session(profile_name="optionsrr").client(
        "s3",
        region_name="us-east-1",
        config=Config(
            max_pool_connections=max_pool_connections,
            retries={"mode": "standard", "max_attempts": 5},
            connect_timeout=10,
            read_timeout=60,
        ),
    )


def enforce_am002_budget_ceiling(budget: S3Budget) -> None:
    """HALT before running if the budget exceeds the am-002 Condition 2 ceilings.

    LOCK-048 am-002 Condition 2 pins 100k S3 requests / 10 GB up for this
    job class; the ceiling is enforced in CODE (never a doc-only promise) via
    the existing S3Budget rail. A larger run needs operator re-confirmation
    under a further amendment — refusing here is the HALT-never-degrade
    direction.
    """
    if budget.max_requests > AM002_MAX_REQUESTS or budget.max_bytes > AM002_MAX_BYTES:
        raise Am002BudgetCeilingError(
            f"requested budget (requests={budget.max_requests}, bytes={budget.max_bytes}) "
            f"exceeds the LOCK-048 am-002 Condition 2 ceilings "
            f"({AM002_MAX_REQUESTS} requests / {AM002_MAX_BYTES} bytes). Refusing to run."
        )


# --------------------------------------------------------------------------
# Input sanitisation (spec §2)
# --------------------------------------------------------------------------


def sanitize_strikes(strikes: pd.DataFrame) -> pd.DataFrame:
    """O-0b sentinel masking: ``mid_iv <= 0`` is MISSING, never a 0-vol quote.

    v2 change (binding, spec §2): ``mid_iv == 0`` is the vendor no-solution
    sentinel (O0_SCHEMA_CONTRACT.md addendum O-0b, 2026-07-15); negative IVs
    are equally impossible. Returns a copy; the input is never mutated.
    """
    out = strikes.copy()
    iv = out["mid_iv"].astype("float64")
    out["mid_iv"] = iv.mask(iv <= 0.0)
    return out


def apply_smooth_vol_fallback(
    strikes: pd.DataFrame, smooth: pd.DataFrame | None
) -> tuple[pd.DataFrame, int]:
    """Substitute vendor ``smoothSmvVol`` where the sanitized ``mid_iv`` is missing.

    Pinned OPTION (spec §2, default OFF at the driver): ``smooth`` carries one
    finite smoothed IV per (trade_date, expir_date, strike); it fills BOTH
    sides' missing ``mid_iv``. Returns ``(frame, n_substituted)`` — the count
    feeds the done-record provenance disclosure.
    """
    if smooth is None or smooth.empty:
        return strikes, 0
    key = ["trade_date", "expir_date", "strike"]
    lookup = smooth.drop_duplicates(subset=key).set_index(key)["smooth_vol"]
    idx = pd.MultiIndex.from_frame(strikes[key])
    fill = pd.Series(lookup.reindex(idx).to_numpy(dtype=float), index=strikes.index)
    missing = strikes["mid_iv"].isna() & fill.notna() & (fill > 0.0)
    if not missing.any():
        return strikes, 0
    out = strikes.copy()
    out.loc[missing, "mid_iv"] = fill[missing]
    return out, int(missing.sum())


# --------------------------------------------------------------------------
# Raw SMV financing staging (spec §4; local zips only, zero network)
# --------------------------------------------------------------------------

_ZIP_NAME_RE = re.compile(r"ORATS_SMV_Strikes_(\d{8})\.zip$")
_SMV_DATE_FORMAT = "%m/%d/%Y"


def _tolerant_float(values: pd.Series) -> pd.Series:
    """Parse the string-typed ``residualRateData`` tolerantly: unparseable -> NaN."""
    return pd.to_numeric(values, errors="coerce")


def extract_financing_day(raw_df: pd.DataFrame) -> pd.DataFrame:
    """One raw SMV day frame -> the per-(ticker, expiry) financing table (spec §4).

    Ticker identity is the OPRA-root ``_lake_ticker`` rule — identical keying
    to the strikes lake, so the derivation joins without a remap. Vendor
    ``iRate``/``divRate``/``residualRateData`` are pinned PERCENT points and
    divided by 100 (guarded by acceptance criterion V2-B1); ``spot`` is the
    median ``stkPx`` per ticker-day.
    """
    trade = pd.to_datetime(raw_df["trade_date"], format=_SMV_DATE_FORMAT, errors="raise")
    expir = pd.to_datetime(raw_df["expirDate"], format=_SMV_DATE_FORMAT, errors="raise")
    residual = _tolerant_float(raw_df["residualRateData"])
    base = pd.DataFrame(
        {
            "trade_date": trade.dt.strftime("%Y-%m-%d"),
            "ticker": _lake_ticker(raw_df),
            "expir_date": expir.dt.strftime("%Y-%m-%d"),
            "stk_px": raw_df["stkPx"].astype("float64"),
            "i_rate": raw_df["iRate"].astype("float64") / 100.0,
            "div_rate": raw_df["divRate"].astype("float64") / 100.0,
            "residual_rate": residual / 100.0,
        }
    )
    grouped = base.groupby(["trade_date", "ticker", "expir_date"], sort=True)
    out = grouped.agg(
        i_rate=("i_rate", "median"),
        div_rate=("div_rate", "median"),
        residual_rate=("residual_rate", "median"),
        n_rows=("stk_px", "size"),
        n_residual_parsed=("residual_rate", "count"),
    ).reset_index()
    spot = (
        base.groupby(["trade_date", "ticker"], sort=True)["stk_px"]
        .median()
        .rename("spot")
        .reset_index()
    )
    out = out.merge(spot, on=["trade_date", "ticker"], how="left")
    return out[list(FINANCING_COLUMNS)].astype({"n_rows": "int64", "n_residual_parsed": "int64"})


def extract_smooth_vol_day(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Degenerate-quote ``smoothSmvVol`` extraction (spec §2/§4; option-gated).

    Keeps ONLY rows where a side's ``mid_iv`` is degenerate (NaN or <= 0) and
    ``smoothSmvVol`` is finite > 0 — the fallback never touches healthy quotes.
    """
    trade = pd.to_datetime(raw_df["trade_date"], format=_SMV_DATE_FORMAT, errors="raise")
    expir = pd.to_datetime(raw_df["expirDate"], format=_SMV_DATE_FORMAT, errors="raise")
    c_iv = raw_df["cMidIv"].astype("float64")
    p_iv = raw_df["pMidIv"].astype("float64")
    smooth = raw_df["smoothSmvVol"].astype("float64")
    degenerate = (c_iv.isna() | (c_iv <= 0.0)) | (p_iv.isna() | (p_iv <= 0.0))
    keep = degenerate & smooth.notna() & (smooth > 0.0)
    out = pd.DataFrame(
        {
            "trade_date": trade.dt.strftime("%Y-%m-%d"),
            "ticker": _lake_ticker(raw_df),
            "expir_date": expir.dt.strftime("%Y-%m-%d"),
            "strike": raw_df["strike"].astype("float64"),
            "smooth_vol": smooth,
        }
    ).loc[keep]
    return out.reset_index(drop=True)


@dataclass
class FinancingSidecar:
    """(month, day)-granular financing-staging progress; the ONLY resume signal."""

    month: str  # "YYYY-MM"
    days_staged: dict[str, dict[str, Any]] = field(default_factory=dict)
    days_failed: dict[str, str] = field(default_factory=dict)
    assembled: bool = False

    def to_json(self) -> str:
        return json.dumps(
            {
                "month": self.month,
                "days_staged": self.days_staged,
                "days_failed": self.days_failed,
                "assembled": self.assembled,
            },
            indent=2,
            sort_keys=True,
        )

    @classmethod
    def load(cls, path: Path) -> FinancingSidecar:
        d = json.loads(path.read_text())
        return cls(
            month=d["month"],
            days_staged=d.get("days_staged", {}),
            days_failed=d.get("days_failed", {}),
            assembled=bool(d.get("assembled", False)),
        )

    def save(self, staging_dir: Path) -> None:
        staging_dir.mkdir(parents=True, exist_ok=True)
        tmp = staging_dir / "sidecar.json.tmp"
        tmp.write_text(self.to_json())
        os.replace(tmp, staging_dir / "sidecar.json")


def _atomic_write_parquet(table: pa.Table, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    pq.write_table(table, tmp)
    os.replace(tmp, path)


def discover_local_smv_zips(smv_mirror_root: Path) -> dict[dt.date, Path]:
    """Map trading day -> local raw SMV zip path (spec §4 layouts; zero network)."""
    out: dict[dt.date, Path] = {}
    if not smv_mirror_root.is_dir():
        return out
    for path in smv_mirror_root.rglob("ORATS_SMV_Strikes_*.zip"):
        m = _ZIP_NAME_RE.search(path.name)
        if m:
            out[dt.datetime.strptime(m.group(1), "%Y%m%d").date()] = path
    return out


def stage_financing_month(
    year: int,
    month: int,
    *,
    zip_paths: Mapping[dt.date, Path],
    staging_root: Path,
    extract_smooth: bool = False,
) -> FinancingSidecar:
    """Stage one month of per-day financing tables from LOCAL raw SMV zips.

    Purely local (zero network I/O of any kind). Bad/truncated zips and header
    drift are recorded LOUDLY in ``days_failed`` and retried on every resume
    (the transcode sidecar contract). Absent months/days are simply absent —
    the derivation degrades those columns to NaN.
    """
    month_str = f"{year:04d}-{month:02d}"
    staging_dir = staging_root / month_str
    staging_dir.mkdir(parents=True, exist_ok=True)
    sidecar_path = staging_dir / "sidecar.json"
    sidecar = (
        FinancingSidecar.load(sidecar_path)
        if sidecar_path.exists()
        else FinancingSidecar(month=month_str)
    )
    days = sorted(d for d in zip_paths if d.year == year and d.month == month)
    for day in days:
        day_key = day.isoformat()
        staged = sidecar.days_staged.get(day_key)
        if staged and (staging_dir / staged["file"]).exists():
            continue
        try:
            raw_df = read_smv_zip(zip_paths[day].read_bytes())
            fin = extract_financing_day(raw_df)
            table = pa.Table.from_pandas(fin, preserve_index=False)
            out_path = staging_dir / f"fin_{day.strftime('%Y%m%d')}.parquet"
            _atomic_write_parquet(table, out_path)
            n_smooth = 0
            if extract_smooth:
                smooth = extract_smooth_vol_day(raw_df)
                _atomic_write_parquet(
                    pa.Table.from_pandas(smooth, preserve_index=False),
                    staging_dir / f"smooth_{day.strftime('%Y%m%d')}.parquet",
                )
                n_smooth = len(smooth)
        except (OSError, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
            sidecar.days_failed[day_key] = f"{type(exc).__name__}: {exc}"
            sidecar.assembled = False
            sidecar.save(staging_dir)
            logger.error(
                "iv_surface_v2: financing day %s FAILED at source (%s) — recorded, continuing",
                day_key,
                exc,
            )
            continue
        sidecar.days_failed.pop(day_key, None)
        sidecar.days_staged[day_key] = {
            "file": out_path.name,
            "rows": len(fin),
            "n_smooth_rows": n_smooth,
            "smv_header_version": int(raw_df.attrs.get("smv_header_version", 2)),
        }
        sidecar.assembled = False
        sidecar.save(staging_dir)
    return sidecar


def assemble_financing_month(year: int, month: int, *, staging_root: Path) -> Path | None:
    """Concatenate a month's staged day tables into ``financing_{YYYY-MM}.parquet``.

    Ticker-sorted so the per-(ticker, month) reads use predicate pushdown.
    Idempotent: re-assembly rewrites atomically from ALL staged days. Returns
    the assembled path, or None when nothing is staged for the month.
    """
    month_str = f"{year:04d}-{month:02d}"
    staging_dir = staging_root / month_str
    sidecar_path = staging_dir / "sidecar.json"
    if not sidecar_path.exists():
        return None
    sidecar = FinancingSidecar.load(sidecar_path)
    files = [staging_dir / v["file"] for _, v in sorted(sidecar.days_staged.items())]
    files = [f for f in files if f.exists()]
    if not files:
        return None
    frames = [pq.read_table(f).to_pandas() for f in files]
    merged = (
        pd.concat(frames, ignore_index=True)
        .sort_values(["ticker", "trade_date", "expir_date"], kind="mergesort")
        .reset_index(drop=True)
    )
    out_path = staging_root / f"financing_{month_str}.parquet"
    _atomic_write_parquet(pa.Table.from_pandas(merged, preserve_index=False), out_path)
    sidecar.assembled = True
    sidecar.save(staging_dir)
    return out_path


def load_financing_month(
    ticker: str, year: int, month: int, *, staging_root: Path
) -> pd.DataFrame | None:
    """One ticker's rows from the assembled month financing table (None = absent)."""
    path = staging_root / f"financing_{year:04d}-{month:02d}.parquet"
    if not path.is_file():
        return None
    table = pq.read_table(path, filters=[("ticker", "=", ticker)])
    if table.num_rows == 0:
        return None
    return table.to_pandas()


def load_smooth_month(
    ticker: str, year: int, month: int, *, staging_root: Path
) -> pd.DataFrame | None:
    """One ticker's degenerate-quote smooth-vol rows for a month (None = absent)."""
    staging_dir = staging_root / f"{year:04d}-{month:02d}"
    if not staging_dir.is_dir():
        return None
    frames = []
    for f in sorted(staging_dir.glob("smooth_*.parquet")):
        table = pq.read_table(f, filters=[("ticker", "=", ticker)])
        if table.num_rows:
            frames.append(table.to_pandas())
    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


# --------------------------------------------------------------------------
# Bars-derived features (spec §3.13 / §3.16 normalizer)
# --------------------------------------------------------------------------


def bars_features(bars: pd.DataFrame | None) -> pd.DataFrame:
    """Per-trade_date ``rv_21d`` + ``dollar_vol_mean_21d`` from a bars series.

    ``bars``: columns ``trade_date`` (ISO string), ``close``, ``volume``
    (split/dividend ADJUSTED, spec §3.13/§3.16), chronologically sortable.
    Returns a frame indexed by nothing with columns
    (trade_date, rv_21d, dollar_vol_mean_21d); empty when ``bars`` is None or
    too short. rv = std(ddof=1) of trailing 21 log returns, min_periods=15,
    annualized sqrt(252); dollar vol = trailing-21 mean of close*volume,
    min_periods=15.
    """
    if bars is None or len(bars) == 0:
        return pd.DataFrame(columns=["trade_date", "rv_21d", "dollar_vol_mean_21d"])
    b = bars.sort_values("trade_date", kind="mergesort").reset_index(drop=True)
    close = pd.to_numeric(b["close"], errors="coerce")
    volume = pd.to_numeric(b["volume"], errors="coerce")
    log_ret = np.log(close / close.shift(1))
    rv = log_ret.rolling(RV_WINDOW, min_periods=RV_MIN_PERIODS).std(ddof=1) * math.sqrt(
        RV_ANNUALIZATION
    )
    dollar = (close * volume).rolling(DOLLAR_VOL_WINDOW, min_periods=DOLLAR_VOL_MIN_PERIODS).mean()
    return pd.DataFrame(
        {
            "trade_date": b["trade_date"].astype(str),
            "rv_21d": rv.to_numpy(dtype=float),
            "dollar_vol_mean_21d": dollar.to_numpy(dtype=float),
        }
    )


# --------------------------------------------------------------------------
# Per-day estimators (spec §3.11-§3.20)
# --------------------------------------------------------------------------


def _nearest_30d_expiry(day: pd.DataFrame, trade_date: dt.date) -> tuple[str, int] | None:
    """Nearest-30d expiry selection (spec §2): dte >= 5, min |dte-30|, ties smaller."""
    best: tuple[int, int, str] | None = None
    for ed, group in day.groupby("expir_date", sort=True):
        dte = (dt.date.fromisoformat(str(ed)) - trade_date).days
        if dte < MIN_BRACKET_DTE or not group["mid_iv"].notna().any():
            continue
        key = (abs(dte - NEAREST_30D_TARGET), dte, str(ed))
        if best is None or key < best:
            best = key
    if best is None:
        return None
    return best[2], best[1]


def _smile_curvature(day: pd.DataFrame, trade_date: dt.date, spot: float) -> float:
    """spec §3.12 — quadratic IV-vs-log-moneyness coefficient at the nearest-30d expiry."""
    if not math.isfinite(spot) or spot <= 0.0:
        return float("nan")
    picked = _nearest_30d_expiry(day, trade_date)
    if picked is None:
        return float("nan")
    exp = day[day["expir_date"] == picked[0]]
    strike = exp["strike"].to_numpy(dtype=float)
    iv = exp["mid_iv"].to_numpy(dtype=float)
    delta = exp["delta"].to_numpy(dtype=float)
    is_call = (exp["option_type"] == "C").to_numpy()
    otm_side = np.where(strike >= spot, is_call, ~is_call)
    abs_delta = np.abs(delta)
    keep = (
        otm_side
        & np.isfinite(iv)
        & np.isfinite(abs_delta)
        & (abs_delta >= SMILE_DELTA_LO)
        & (abs_delta <= SMILE_DELTA_HI)
    )
    if keep.sum() < SMILE_MIN_STRIKES:
        return float("nan")
    ks, vs = strike[keep], iv[keep]
    # one point per distinct strike (average an accidental duplicate)
    frame = pd.DataFrame({"k": ks, "v": vs}).groupby("k", sort=True)["v"].mean()
    if len(frame) < SMILE_MIN_STRIKES:
        return float("nan")
    x = np.log(frame.index.to_numpy(dtype=float) / spot)
    coeffs = np.polyfit(x, frame.to_numpy(dtype=float), 2)
    return float(coeffs[0])


def _vol_spread(day: pd.DataFrame, trade_date: dt.date) -> float:
    """spec §3.15 — OI-weighted strike-matched call-put IV spread, nearest-30d."""
    picked = _nearest_30d_expiry(day, trade_date)
    if picked is None:
        return float("nan")
    exp = day[day["expir_date"] == picked[0]]
    calls = exp[exp["option_type"] == "C"].set_index("strike")
    puts = exp[exp["option_type"] == "P"].set_index("strike")
    strikes = calls.index.intersection(puts.index)
    if len(strikes) == 0:
        return float("nan")
    c = calls.loc[strikes]
    p = puts.loc[strikes]
    c_delta = c["delta"].to_numpy(dtype=float)
    c_iv = c["mid_iv"].to_numpy(dtype=float)
    p_iv = p["mid_iv"].to_numpy(dtype=float)
    w = c["open_interest"].to_numpy(dtype=float) + p["open_interest"].to_numpy(dtype=float)
    keep = (
        np.isfinite(c_iv)
        & np.isfinite(p_iv)
        & np.isfinite(c_delta)
        & (c_delta >= VOL_SPREAD_DELTA_LO)
        & (c_delta <= VOL_SPREAD_DELTA_HI)
        & (w > 0)
    )
    if not keep.any():
        return float("nan")
    return float(np.average(c_iv[keep] - p_iv[keep], weights=w[keep]))


def _net_gamma_numerator(day: pd.DataFrame, spot: float) -> float:
    """spec §3.16 numerator: sum gamma*OI*sign*100*S^2*0.01 over the whole chain."""
    if not math.isfinite(spot) or spot <= 0.0:
        return float("nan")
    gamma = day["gamma"].to_numpy(dtype=float)
    oi = day["open_interest"].to_numpy(dtype=float)
    sign = np.where(day["option_type"].to_numpy() == "C", 1.0, -1.0)
    keep = np.isfinite(gamma) & (oi > 0)
    if not keep.any():
        return 0.0
    return float(
        (gamma[keep] * oi[keep] * sign[keep]).sum()
        * CONTRACT_MULTIPLIER
        * spot**2
        * GAMMA_MOVE_FRACTION
    )


def _event_estimator(fits_all: Sequence[Any]) -> tuple[float, float]:
    """spec §3.18/§3.19 — (implied_event_move, event_kink_days) or (NaN, NaN)."""
    cands = sorted(
        (f for f in fits_all if f.dte >= EVENT_MIN_DTE and math.isfinite(f.atm_iv)),
        key=lambda f: f.dte,
    )
    if len(cands) < 2:
        return float("nan"), float("nan")
    front = cands[0]
    if front.dte > EVENT_FRONT_MAX_DTE:
        return float("nan"), float("nan")
    nxt = next((f for f in cands[1:] if f.dte > front.dte), None)
    if nxt is None:
        return float("nan"), float("nan")
    tv_f = front.atm_iv**2 * front.dte
    tv_n = nxt.atm_iv**2 * nxt.dte
    fwd = (tv_n - tv_f) / (nxt.dte - front.dte)
    if not math.isfinite(fwd) or fwd <= 0.0:
        return float("nan"), float("nan")
    if front.atm_iv**2 < EVENT_RATIO_PIN * fwd:
        return float("nan"), float("nan")
    event_var = (tv_f - fwd * front.dte) / EVENT_DAYS_PER_YEAR
    if event_var <= 0.0:
        return float("nan"), float("nan")
    return math.sqrt(event_var), float(front.dte)


def _borrow_30d(financing_day: pd.DataFrame | None, trade_date: dt.date) -> float:
    """spec §3.20 — vendor residual rate interpolated linearly in dte to 30d."""
    if financing_day is None or financing_day.empty:
        return float("nan")
    points: list[tuple[int, float]] = []
    for _, row in financing_day.iterrows():
        residual = float(row["residual_rate"]) if pd.notna(row["residual_rate"]) else float("nan")
        if not math.isfinite(residual):
            continue
        dte = (dt.date.fromisoformat(str(row["expir_date"])) - trade_date).days
        if dte >= BORROW_MIN_DTE:
            points.append((dte, residual))
    if not points:
        return float("nan")
    points.sort()
    lo = max((p for p in points if p[0] <= NEAREST_30D_TARGET), default=None)
    hi = min((p for p in points if p[0] >= NEAREST_30D_TARGET), default=None)
    if lo is not None and hi is not None:
        if hi[0] == lo[0]:
            return lo[1]
        w = (NEAREST_30D_TARGET - lo[0]) / (hi[0] - lo[0])
        return lo[1] + w * (hi[1] - lo[1])
    flat = [p for p in points if BORROW_FLAT_LO <= p[0] <= BORROW_FLAT_HI]
    if flat:
        pick = min(flat, key=lambda p: (abs(p[0] - NEAREST_30D_TARGET), p[0]))
        return pick[1]
    return float("nan")


# --------------------------------------------------------------------------
# Month derivation + trailing state (spec §3.14 / §3.17 cross-month rules)
# --------------------------------------------------------------------------


def derive_month_frame_v2(
    strikes: pd.DataFrame,
    *,
    financing: pd.DataFrame | None = None,
    bars_feats: pd.DataFrame | None = None,
    smooth: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, int]:
    """One ticker-month strikes partition -> per-day v2 rows (trailing cols unfilled).

    Applies the §2 sentinel masking (and the optional smooth-vol fallback)
    BEFORE any estimator. ``iv_pctile_1y`` / ``vol_of_vol_30d`` /
    ``d_oi_net_1d`` need cross-month state — see :func:`attach_trailing_v2`;
    here they are NaN and the private ``_net_oi`` / ``_total_oi`` inputs ride
    along. Returns ``(frame, n_smooth_substituted)``.
    """
    tickers = strikes["ticker"].unique()
    if len(tickers) != 1:
        raise ValueError(f"expected a single-ticker strikes partition, got {sorted(tickers)}")
    ticker = str(tickers[0])

    clean = sanitize_strikes(strikes)
    clean, n_smooth = apply_smooth_vol_fallback(clean, smooth)

    fin_by_day: dict[str, pd.DataFrame] = {}
    spot_by_day: dict[str, float] = {}
    if financing is not None and not financing.empty:
        for td, group in financing.groupby("trade_date", sort=True):
            fin_by_day[str(td)] = group
            spots = pd.to_numeric(group["spot"], errors="coerce").dropna()
            spot_by_day[str(td)] = float(spots.median()) if len(spots) else float("nan")

    bars_by_day: dict[str, tuple[float, float]] = {}
    if bars_feats is not None and len(bars_feats):
        for _, row in bars_feats.iterrows():
            bars_by_day[str(row["trade_date"])] = (
                float(row["rv_21d"]) if pd.notna(row["rv_21d"]) else float("nan"),
                float(row["dollar_vol_mean_21d"])
                if pd.notna(row["dollar_vol_mean_21d"])
                else float("nan"),
            )

    rows: list[dict[str, Any]] = []
    for td, day in clean.groupby("trade_date", sort=True):
        td_s = str(td)
        trade_date = dt.date.fromisoformat(td_s)
        fits = [
            _fit_expiry(group, trade_date, dt.date.fromisoformat(str(ed)))
            for ed, group in day.groupby("expir_date", sort=True)
        ]
        out: dict[str, Any] = {"trade_date": td_s, "ticker": ticker}
        # v1 columns (estimators unchanged; inputs sanitized per spec §2)
        for tenor in (30, 60, 90):
            iv, used = _node(fits, tenor)
            out[f"atm_iv_{tenor}d"] = iv
            if tenor == 30:
                skew = _skew_at_node(used, tenor)
                out["skew_30d"] = skew
                out["n_expiries_used_30d"] = len(used)
                out["atm_support_30d"] = min((f.n_support for f in used), default=0)
                # spec §3.11: rr25_30d == -skew_30d by construction (same
                # machinery, risk-reversal orientation; identity = V2-A1).
                out["rr25_30d"] = -skew if math.isfinite(skew) else float("nan")
        out["term_slope_30_90"] = out["atm_iv_90d"] - out["atm_iv_30d"]
        out["iv_pctile_1y"] = float("nan")

        spot = spot_by_day.get(td_s, float("nan"))
        out["smile_curv_30d"] = _smile_curvature(day, trade_date, spot)
        out["vol_spread_30d"] = _vol_spread(day, trade_date)
        rv, dollar = bars_by_day.get(td_s, (float("nan"), float("nan")))
        atm30 = out["atm_iv_30d"]
        out["iv_rv_gap_30d"] = (
            atm30 - rv if (math.isfinite(atm30) and math.isfinite(rv)) else float("nan")
        )
        gamma_num = _net_gamma_numerator(day, spot)
        out["net_gamma_oi"] = (
            gamma_num / dollar
            if (math.isfinite(gamma_num) and math.isfinite(dollar) and dollar > 0)
            else float("nan")
        )
        move, kink = _event_estimator(fits)
        out["implied_event_move"] = move
        out["event_kink_days"] = kink
        out["borrow_30d"] = _borrow_30d(fin_by_day.get(td_s), trade_date)
        out["vol_of_vol_30d"] = float("nan")
        out["d_oi_net_1d"] = float("nan")
        # private trailing-state inputs, consumed + dropped by attach_trailing_v2
        oi = day["open_interest"].to_numpy(dtype=float)
        is_call = (day["option_type"] == "C").to_numpy()
        out["_net_oi"] = float(oi[is_call].sum() - oi[~is_call].sum())
        out["_total_oi"] = float(oi.sum())
        rows.append(out)

    frame = pd.DataFrame(rows)
    frame = frame[[*OUT_COLUMNS_V2, "_net_oi", "_total_oi"]]
    frame["n_expiries_used_30d"] = frame["n_expiries_used_30d"].astype("int64")
    frame["atm_support_30d"] = frame["atm_support_30d"].astype("int64")
    return frame.reset_index(drop=True), n_smooth


@dataclass
class VolOfVolState:
    """spec §3.14 — trailing finite ``atm_iv_30d`` window (21 obs, min 15)."""

    values: list[float] = field(default_factory=list)

    def update(self, atm_iv_30d: float) -> float:
        if not math.isfinite(atm_iv_30d):
            return float("nan")
        self.values.append(atm_iv_30d)
        if len(self.values) > VOLVOL_WINDOW:
            del self.values[: len(self.values) - VOLVOL_WINDOW]
        if len(self.values) < VOLVOL_MIN_PERIODS:
            return float("nan")
        return float(np.std(np.asarray(self.values), ddof=1))


@dataclass
class DOiState:
    """spec §3.17 — previous net OI + trailing total-OI normalizer window."""

    prev_net: float | None = None
    totals: list[float] = field(default_factory=list)

    def update(self, net_oi: float, total_oi: float) -> float:
        self.totals.append(total_oi)
        if len(self.totals) > OI_NORM_WINDOW:
            del self.totals[: len(self.totals) - OI_NORM_WINDOW]
        prev = self.prev_net
        self.prev_net = net_oi
        if prev is None or len(self.totals) < OI_NORM_MIN_PERIODS:
            return float("nan")
        denom = float(np.mean(self.totals))
        if not math.isfinite(denom) or denom <= 0.0:
            return float("nan")
        return (net_oi - prev) / denom


@dataclass
class V2TrailingState:
    """Cross-month trailing state for one ticker (chronological months, v1 rule)."""

    pctile: PercentileState = field(default_factory=PercentileState)
    volvol: VolOfVolState = field(default_factory=VolOfVolState)
    doi: DOiState = field(default_factory=DOiState)


def attach_trailing_v2(frame: pd.DataFrame, state: V2TrailingState) -> pd.DataFrame:
    """Fill the trailing-state columns chronologically; drop the private inputs."""
    frame = frame.sort_values("trade_date", kind="mergesort").reset_index(drop=True)
    atm = frame["atm_iv_30d"].astype(float)
    frame["iv_pctile_1y"] = [state.pctile.update(x) for x in atm]
    frame["vol_of_vol_30d"] = [state.volvol.update(x) for x in atm]
    frame["d_oi_net_1d"] = [
        state.doi.update(float(n), float(t))
        for n, t in zip(frame["_net_oi"], frame["_total_oi"], strict=True)
    ]
    return frame.drop(columns=["_net_oi", "_total_oi"])


def month_table_v2(frame: pd.DataFrame) -> pa.Table:
    """Published-partition arrow table (pinned v2 physical types)."""
    return pa.Table.from_pandas(
        frame[list(OUT_COLUMNS_V2)], schema=_OUT_ARROW_SCHEMA_V2, preserve_index=False
    )


def _validate_v2_frame(frame: pd.DataFrame) -> None:
    """The v2 writer contract: EXACT column set/order + the shared schema gate.

    ``schemas._IV_SURFACE.required_columns`` stays at the v1 set (the
    monies_forecast audit-compat precedent) — the v2 writer enforces its own
    full 20-column pin here, then runs the shared ``validate_dataframe`` gate
    (unknown-column / all-NaN / PK checks; the v2 columns are declared in the
    schema ``dtype_map`` + ``allow_all_nan_columns``).
    """
    if list(frame.columns) != list(OUT_COLUMNS_V2):
        raise ValueError(
            f"iv_surface v2 frame columns {list(frame.columns)} != pinned {list(OUT_COLUMNS_V2)}"
        )
    validate_dataframe(frame, "iv_surface")


# --------------------------------------------------------------------------
# Coverage manifest (v2: + schema_version column)
# --------------------------------------------------------------------------

_MANIFEST_COLUMNS_V2 = [
    "ticker",
    "yyyy",
    "mm",
    "n_days",
    "n_rows",
    "derivation_version",
    "schema_version",
]


def _merge_manifest_rows(
    client: Any, *, bucket: str, budget: S3Budget, rows: Sequence[dict[str, Any]]
) -> int:
    """Read-modify-write ``rows`` into the coverage manifest; return its row count.

    Single-writer pattern (the v1 machinery); rows written by v1 gain
    ``derivation_version = 1`` / ``schema_version = 1`` on read (additive,
    spec §1). Shared by the run merges (done-record rows) and the orphan
    reconciliation (sidecar-verified rows ONLY).
    """
    new = pd.DataFrame(list(rows), columns=_MANIFEST_COLUMNS_V2)
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=IV_SURFACE_MANIFEST_KEY)["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
        existing = pd.read_parquet(io.BytesIO(body))
        if "derivation_version" not in existing.columns:
            existing["derivation_version"] = 1
        if "schema_version" not in existing.columns:
            existing["schema_version"] = 1
    except Exception as exc:
        if not _is_missing_key_error(exc):
            raise
        existing = pd.DataFrame(columns=_MANIFEST_COLUMNS_V2)

    merged = (
        pd.concat([existing, new], ignore_index=True)
        .drop_duplicates(subset=["ticker", "yyyy", "mm"], keep="last")
        .sort_values(["ticker", "yyyy", "mm"], kind="mergesort")
        .reset_index(drop=True)
    )
    sink = io.BytesIO()
    merged.to_parquet(sink, index=False)
    blob = sink.getvalue()
    budget.charge(requests=1, nbytes=len(blob))
    client.put_object(Bucket=bucket, Key=IV_SURFACE_MANIFEST_KEY, Body=blob)
    return len(merged)


def merge_universe_manifest_v2(
    client: Any, *, bucket: str, budget: S3Budget, staging_root: Path
) -> int:
    """Merge every done-record's coverage rows into the manifest (schema_version=2).

    Single-writer read-modify-write (the v1 pattern); rows written by v1 gain
    ``schema_version = 1`` on read (additive, spec §1). Returns the merged
    row count.
    """
    rows: list[dict[str, Any]] = []
    for path in sorted(staging_root.glob("*.json")):
        rec = TickerDoneRecord.load(path)
        for month_str, counts in sorted(rec.months.items()):
            yyyy, mm = (int(x) for x in month_str.split("-"))
            rows.append(
                {
                    "ticker": rec.ticker,
                    "yyyy": yyyy,
                    "mm": mm,
                    "n_days": int(counts["n_days"]),
                    "n_rows": int(counts["n_rows"]),
                    "derivation_version": rec.derivation_version,
                    "schema_version": SCHEMA_VERSION_V2,
                }
            )
    return _merge_manifest_rows(client, bucket=bucket, budget=budget, rows=rows)


# --------------------------------------------------------------------------
# Orphan reconciliation (record repair for an aborted publish run)
# --------------------------------------------------------------------------

#: The ONLY data-plane keys reconciliation may GET: this dataset's own
#: per-partition sidecars (written by ``_publish_partition`` alongside every
#: parquet), matching the MonthPartition layout exactly.
_V2_SIDECAR_KEY_RE = re.compile(r"/iv_surface/yyyy=\d{4}/mm=\d{2}/[^/]+\.manifest\.json$")


class ReconcileOnlyClient:
    """S3 client wrapper making orphan reconciliation metadata-only in code.

    GETs: the coverage manifest plus this dataset's OWN ``.manifest.json``
    sidecars — never a data parquet, never another dataset (the LOCK-048
    am-001 ingress doctrine stays code-enforced, matching
    :class:`LocalOnlyClient`). PUTs: the coverage manifest ONLY —
    reconciliation repairs the RECORD; it never re-PUTs a partition (R3').
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def get_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        if Key != IV_SURFACE_MANIFEST_KEY and not _V2_SIDECAR_KEY_RE.search(Key):
            raise LocalOnlyDoctrineError(
                f"get_object({Key!r}) refused — orphan reconciliation reads only the "
                f"coverage manifest and this dataset's own partition sidecars."
            )
        return self._inner.get_object(Bucket=Bucket, Key=Key, **kw)

    def head_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        return self._inner.head_object(Bucket=Bucket, Key=Key, **kw)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, **kw: Any) -> Any:  # noqa: N803
        if Key != IV_SURFACE_MANIFEST_KEY:
            raise LocalOnlyDoctrineError(
                f"put_object({Key!r}) refused — orphan reconciliation merges coverage-"
                f"manifest rows only; it never re-PUTs a partition (R3')."
            )
        return self._inner.put_object(Bucket=Bucket, Key=Key, Body=Body, **kw)


def reconcile_orphans(
    *,
    staging_root: Path,
    budget: S3Budget,
    client_factory: Callable[[], Any] | None = None,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
) -> dict[str, Any]:
    """Adopt coverage-manifest rows for published-but-unmerged partitions.

    The 2026-07-17 dv3 abort left every published partition without a
    coverage-manifest row (the merge cadence never fired), so each is an R3'
    orphan whose next probe raises :class:`DerivationVersionError`. This
    repairs the RECORD only — no derivation, no partition PUT. For every
    done-record month absent from the manifest it GETs the per-partition
    ``.manifest.json`` sidecar (``n_rows`` + ``parquet_sha256``, the
    publish-time truth), HEADs the parquet to confirm it exists, cross-checks
    the sidecar against the done record, and merges the verified rows. A
    missing/malformed sidecar or a missing parquet is recorded LOUDLY and
    skipped — never adopted (R3' integrity); those partitions stay orphaned
    for an explicit version-bump re-derivation. Every S3 call is charged to
    ``budget`` (R4); the am-002 Condition 2 ceilings bind here too.
    """
    enforce_am002_budget_ceiling(budget)
    client = ReconcileOnlyClient((client_factory or _default_client_factory)())
    recorded = load_recorded_versions(client, bucket=bucket, budget=budget)
    rows: list[dict[str, Any]] = []
    failures: dict[str, str] = {}
    summary: dict[str, Any] = {
        "tickers": 0,
        "already_recorded": 0,
        "adopted": 0,
        "sidecar_missing": 0,
        "sidecar_malformed": 0,
        "parquet_missing": 0,
        "mismatched": 0,
        "manifest_rows": 0,
    }
    for path in sorted(staging_root.glob("*.json")):
        rec = TickerDoneRecord.load(path)
        summary["tickers"] += 1
        for month_str, counts in sorted(rec.months.items()):
            yyyy, mm = (int(x) for x in month_str.split("-"))
            if (rec.ticker, yyyy, mm) in recorded:
                summary["already_recorded"] += 1
                continue
            partition = MonthPartition(ticker=rec.ticker, source="iv_surface", year=yyyy, month=mm)
            data_key = partition.s3_key(prefix_base)
            sidecar_key = partition.s3_key(prefix_base, manifest=True)

            budget.charge(requests=1)
            try:
                body = client.get_object(Bucket=bucket, Key=sidecar_key)["Body"].read()
            except Exception as exc:
                if _is_missing_key_error(exc):
                    summary["sidecar_missing"] += 1
                    failures[data_key] = "sidecar missing — not adopted (R3')"
                else:
                    summary["sidecar_malformed"] += 1
                    failures[data_key] = f"sidecar GET failed: {type(exc).__name__}: {exc}"
                continue
            budget.charge(requests=0, nbytes=len(body))
            try:
                sidecar = Manifest.from_json(body)
            except (KeyError, TypeError, ValueError) as exc:
                summary["sidecar_malformed"] += 1
                failures[data_key] = f"sidecar malformed: {type(exc).__name__}: {exc}"
                continue
            if (sidecar.source, sidecar.ticker, sidecar.year, sidecar.month) != (
                "iv_surface",
                rec.ticker,
                yyyy,
                mm,
            ) or not sidecar.parquet_sha256:
                summary["mismatched"] += 1
                failures[data_key] = "sidecar describes a different partition — not adopted"
                continue
            if sidecar.n_rows != int(counts["n_rows"]):
                summary["mismatched"] += 1
                failures[data_key] = (
                    f"sidecar n_rows={sidecar.n_rows} != done-record "
                    f"n_rows={counts['n_rows']} — not adopted"
                )
                continue

            budget.charge(requests=1)
            try:
                client.head_object(Bucket=bucket, Key=data_key)
            except Exception as exc:
                if not _is_missing_key_error(exc):
                    raise
                summary["parquet_missing"] += 1
                failures[data_key] = "parquet missing in S3 — nothing to reconcile"
                continue

            rows.append(
                {
                    "ticker": rec.ticker,
                    "yyyy": yyyy,
                    "mm": mm,
                    "n_days": int(counts["n_days"]),
                    "n_rows": int(sidecar.n_rows),
                    "derivation_version": rec.derivation_version,
                    "schema_version": SCHEMA_VERSION_V2,
                }
            )
            summary["adopted"] += 1
    if rows:
        summary["manifest_rows"] = _merge_manifest_rows(
            client, bucket=bucket, budget=budget, rows=rows
        )
    summary["failures"] = failures
    for key, why in sorted(failures.items()):
        logger.error("iv_surface_v2: reconcile SKIPPED %s: %s", key, why)
    logger.info(
        "iv_surface_v2: orphan reconciliation %s [budget %s]",
        {k: v for k, v in summary.items() if k != "failures"},
        budget.snapshot(),
    )
    return summary


# --------------------------------------------------------------------------
# Ticker / run drivers (v1 flow; v2 estimators, states, guards)
# --------------------------------------------------------------------------


def run_ticker_v2(
    ticker: str,
    months: Sequence[tuple[int, int]],
    *,
    lake_cache: Path,
    staging_root: Path,
    financing_root: Path | None,
    bars_loader: Callable[[str], pd.DataFrame | None] | None,
    budget: S3Budget,
    client: Any,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    derivation_version: int = MIN_DERIVATION_VERSION_V2,
    recorded_versions: dict[tuple[str, int, int], int],
    local_mirror: Path | None = None,
    use_smooth_vol_fallback: bool = False,
    rv_lock: threading.Lock | None = None,
) -> tuple[TickerDoneRecord, dict[str, int]]:
    """Derive + publish one ticker's v2 months CHRONOLOGICALLY.

    Mirrors v1 ``run_ticker`` (sidecar-only resume; absent local months
    skipped + counted, never fetched) with the v2 trailing state and the two
    NEW input seams: ``financing_root`` (assembled month financing tables;
    None/absent month -> raw-dependent columns NaN, counted in
    ``months["n_days_financing"]``) and ``bars_loader`` (full-history adjusted
    bars for the ticker; None/absent -> bar-dependent columns NaN).
    """
    if derivation_version < MIN_DERIVATION_VERSION_V2:
        raise SchemaVersionError(
            f"iv_surface SCHEMA v2 requires derivation_version >= {MIN_DERIVATION_VERSION_V2} "
            f"(spec §1: the manifest already records v2 deep-window partitions), "
            f"got {derivation_version}."
        )
    if list(months) != sorted(months):
        raise ValueError("months must be chronological — trailing state crosses months")
    start_month = f"{months[0][0]:04d}-{months[0][1]:02d}"
    end_month = f"{months[-1][0]:04d}-{months[-1][1]:02d}"

    done_path = staging_root / f"{ticker}.json"
    if done_path.exists():
        prior = TickerDoneRecord.load(done_path)
        if (
            prior.complete
            and prior.derivation_version == derivation_version
            and prior.start_month == start_month
            and prior.end_month == end_month
        ):
            logger.info("iv_surface_v2: %s already complete — skip", ticker)
            return prior, {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 1}
        # Incomplete or re-parameterised: republish, but remember what the
        # crashed/previous run already published so the R3' guard applies even
        # before the coverage manifest was merged. Under a publish_workers
        # fan-out only the dict touch is locked (uf mechanism, commit 9bc874a);
        # the keys are this worker's own ticker, so workers never collide.
        lock = rv_lock if rv_lock is not None else threading.Lock()
        with lock:
            for month_str in prior.months:
                yyyy, mm = (int(x) for x in month_str.split("-"))
                recorded_versions.setdefault((ticker, yyyy, mm), prior.derivation_version)

    record = TickerDoneRecord(
        ticker=ticker,
        derivation_version=derivation_version,
        start_month=start_month,
        end_month=end_month,
    )
    stats = {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 0}
    state = V2TrailingState()
    feats = bars_features(bars_loader(ticker)) if bars_loader is not None else None
    n_smooth_total = 0

    for year, month in months:
        partition = MonthPartition(ticker=ticker, source="iv_surface", year=year, month=month)
        strikes_path = MonthPartition(
            ticker=ticker, source="strikes", year=year, month=month
        ).local_path(lake_cache)
        month_str = f"{year:04d}-{month:02d}"
        if not strikes_path.is_file():
            stats["absent"] += 1
            if month_str not in record.months_absent:
                record.months_absent.append(month_str)
            continue
        strikes = pd.read_parquet(strikes_path, columns=list(STRIKES_READ_COLUMNS_V2))
        if strikes.empty:
            stats["absent"] += 1
            record.months_absent.append(month_str)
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
        frame, n_smooth = derive_month_frame_v2(
            strikes, financing=financing, bars_feats=feats, smooth=smooth
        )
        n_smooth_total += n_smooth
        frame = attach_trailing_v2(frame, state)
        _validate_v2_frame(frame)
        status = _publish_partition(
            client,
            bucket=bucket,
            prefix_base=prefix_base,
            partition=partition,
            frame=frame,
            budget=budget,
            derivation_version=derivation_version,
            recorded_versions=recorded_versions,
            local_mirror=local_mirror,
            table_fn=month_table_v2,
            rv_lock=rv_lock,
        )
        stats[status] += 1
        record.months[month_str] = {
            "n_days": int(frame["trade_date"].nunique()),
            "n_rows": len(frame),
            # provenance disclosures (spec §2/§4): financing coverage + the
            # smooth-vol option's substitution count for THIS month.
            "n_days_financing": int(
                financing["trade_date"].nunique() if financing is not None else 0
            ),
            "n_smooth_substituted": int(n_smooth),
        }
        record.save(staging_root)

    record.complete = True
    record.save(staging_root)
    if use_smooth_vol_fallback:
        logger.info(
            "iv_surface_v2: %s smooth-vol fallback substituted %d rows (option-disclosed)",
            ticker,
            n_smooth_total,
        )
    return record, stats


def run_derivation_v2(
    months: Sequence[tuple[int, int]],
    *,
    tickers: Sequence[str] | None,
    lake_cache: Path,
    staging_root: Path,
    financing_root: Path | None,
    bars_loader: Callable[[str], pd.DataFrame | None] | None,
    budget: S3Budget,
    derivation_version: int = MIN_DERIVATION_VERSION_V2,
    client_factory: Callable[[], Any] | None = None,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    local_mirror: Path | None = None,
    merge_every: int = 50,
    use_smooth_vol_fallback: bool = False,
    publish_workers: int = 1,
) -> dict[str, Any]:
    """Derive + publish v2 iv_surface for every (ticker, month) with local strikes.

    The am-002 Condition 2 budget ceilings are enforced HERE (not only at the
    CLI) so no caller can bypass them. Publishes ONLY iv_surface parquets +
    sibling manifests + the coverage manifest — never a strikes object (R3).

    Per-ticker failures (including an R3' orphan probe's
    :class:`DerivationVersionError`) are CONTAINED: recorded in
    ``totals["errored"]`` / ``totals["errored_tickers"]`` and the run
    continues — the pre-fix whole-run abort stranded every collected coverage
    row, and each aborted resume then manufactured MORE orphans (the #298
    ratchet; 2026-07-17 dv3 abort at 411 tickers, zero rows merged). An R4
    budget HALT (:class:`S3BudgetExceededError`) is NEVER contained — HALT
    does not degrade to skip-and-continue. The coverage manifest merges every
    ``merge_every`` processed tickers AND in a ``finally`` block, so collected
    rows survive even an abort (bounded loss window).

    ``publish_workers`` (the PROVEN uf parallel-publish mechanism, commit
    9bc874a / branch ``df-3-parallel-publish``; 1 = serial = byte-identical):
    a ticker-major :class:`ThreadPoolExecutor` over the per-ticker loop with a
    main-thread ``merge_universe_manifest_v2`` barrier at the ``merge_every``
    cadence and ONE shared thread-safe :class:`S3Budget` — the aggregate spend
    of all workers is a single locked counter, so the am-003 ceilings can
    never be exceeded in sum. Each ticker's months stay chronological inside
    its own worker (trailing state is per-ticker), so worker fan-out cannot
    reorder anything a ticker's bytes depend on.
    """
    enforce_am002_budget_ceiling(budget)
    if derivation_version < MIN_DERIVATION_VERSION_V2:
        # Fail fast ONCE: this is a run-configuration error, not a per-ticker
        # failure — containment must not convert it into a full-roster skip.
        raise SchemaVersionError(
            f"iv_surface SCHEMA v2 requires derivation_version >= {MIN_DERIVATION_VERSION_V2} "
            f"(spec §1: the manifest already records v2 deep-window partitions), "
            f"got {derivation_version}."
        )
    if publish_workers < 1:
        raise ValueError(f"publish_workers must be >= 1, got {publish_workers}")
    # An injected client_factory (all hermetic tests) is used verbatim and
    # still wrapped in LocalOnlyClient (the ingress-doctrine tests keep their
    # teeth). The default path builds a pool-sized dedicated client (uf §2.3);
    # workers=1 -> pool 10, matching today's effective pool.
    client = LocalOnlyClient(
        (
            client_factory
            or (
                lambda: _default_client_factory_v2(
                    max_pool_connections=max(10, 2 * publish_workers)
                )
            )
        )()
    )

    recorded_versions = load_recorded_versions(client, bucket=bucket, budget=budget)
    roster = (
        sorted({t.strip().upper() for t in tickers})
        if tickers is not None
        else discover_local_strikes_tickers(lake_cache)
    )
    logger.info(
        "iv_surface_v2: deriving %d tickers x %d months (derivation v%d, schema v%d, "
        "smooth_fallback=%s) from local mirror %s",
        len(roster),
        len(months),
        derivation_version,
        SCHEMA_VERSION_V2,
        use_smooth_vol_fallback,
        lake_cache,
    )
    totals: dict[str, Any] = {
        "published": 0,
        "byte_identical": 0,
        "absent": 0,
        "skipped_done": 0,
        "tickers": 0,
        "errored": 0,
    }
    errored: dict[str, str] = {}
    rv_lock = threading.Lock()  # guards recorded_versions mutations only
    run_exc: BaseException | None = None

    def _work(ticker: str) -> tuple[str, dict[str, int] | None, str | None]:
        """One ticker end-to-end with the v2 per-ticker containment INSIDE the
        worker: a contained failure is a RETURN value (recorded on the main
        thread), so ``Future.result()`` only ever re-raises what must abort
        the run — the R4 :class:`S3BudgetExceededError` (never contained) and
        BaseExceptions like an operator interrupt."""
        try:
            _, stats = run_ticker_v2(
                ticker,
                months,
                lake_cache=lake_cache,
                staging_root=staging_root,
                financing_root=financing_root,
                bars_loader=bars_loader,
                budget=budget,
                client=client,
                bucket=bucket,
                prefix_base=prefix_base,
                derivation_version=derivation_version,
                recorded_versions=recorded_versions,
                local_mirror=local_mirror,
                use_smooth_vol_fallback=use_smooth_vol_fallback,
                rv_lock=rv_lock,
            )
        except S3BudgetExceededError:
            raise  # R4: HALT never degrades to skip-and-continue
        except Exception as exc:
            msg = f"{type(exc).__name__}: {exc}"
            logger.error("iv_surface_v2: ticker %s FAILED (%s) — recorded, continuing", ticker, msg)
            return ticker, None, msg
        return ticker, stats, None

    def _run_batch(batch: list[str], pool: ThreadPoolExecutor) -> None:
        futures = {pool.submit(_work, t): t for t in batch}
        try:
            for fut in as_completed(futures):
                # .result() re-raises S3BudgetExceededError on the MAIN thread.
                # totals/errored accumulation is main-thread only (a shared
                # dict += in workers would lose counts non-atomically).
                ticker, stats, err = fut.result()
                if err is not None:
                    errored[ticker] = err
                    totals["errored"] += 1
                else:
                    assert stats is not None
                    for k, v in stats.items():
                        totals[k] += v
                totals["tickers"] += 1
        except BaseException:
            # R4: HALT must never degrade. cancel_futures drops queued work;
            # wait=True lets already-CHARGED in-flight PUTs finish (admitted
            # under the cap, so not a ceiling breach), then we re-raise.
            pool.shutdown(wait=True, cancel_futures=True)
            raise

    try:
        with ThreadPoolExecutor(max_workers=publish_workers) as pool:
            for i in range(0, len(roster), merge_every):
                batch = roster[i : i + merge_every]
                _run_batch(batch, pool)  # BARRIER: every future in the batch joined
                # Merge only after a FULL merge_every-sized batch (cumulative
                # count is an exact multiple) — byte/request-identical to the
                # sequential `since_merge >= merge_every` cadence. The trailing
                # partial batch is covered by the finally-merge below, exactly
                # as the sequential code did.
                if i + merge_every <= len(roster):
                    merge_universe_manifest_v2(  # main-thread single writer,
                        # quiesced staging dir (all batch futures joined above)
                        client,
                        bucket=bucket,
                        budget=budget,
                        staging_root=staging_root,
                    )
                logger.info(
                    "iv_surface_v2: %d/%d tickers done [budget %s]",
                    totals["tickers"],
                    len(roster),
                    budget.snapshot(),
                )
    except BaseException as exc:
        run_exc = exc
        raise
    finally:
        # The trailing merge ALWAYS runs: collected coverage rows must never
        # be stranded by an abort — every stranded row is a future R3' orphan.
        try:
            totals["manifest_rows"] = merge_universe_manifest_v2(
                client, bucket=bucket, budget=budget, staging_root=staging_root
            )
        except Exception as merge_exc:
            if run_exc is None:
                raise
            logger.error(
                "iv_surface_v2: trailing manifest merge failed after abort (%s: %s) — "
                "the original abort propagates",
                type(merge_exc).__name__,
                merge_exc,
            )
    totals["errored_tickers"] = errored
    logger.info("iv_surface_v2: run complete %s [budget %s]", totals, budget.snapshot())
    return totals
