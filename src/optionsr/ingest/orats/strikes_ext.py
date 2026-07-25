"""Per-contract ``strikes_ext`` derived dataset — the dropped SMV strikes fields.

LOCK-048 amendment 005 (DF-2). The ORATS SMV daily strikes files carry ~39
columns; the frozen lake ``strikes`` contract keeps 14
(:mod:`optionsr.ingest.orats.strikes_transcode`). This job RECOVERS the
signal-bearing dropped fields into a NEW per-contract derived dataset,
``strikes_ext``, keyed IDENTICALLY to ``strikes``
(``trade_date, ticker, expir_date, strike, option_type``) so it joins 1:1 to
the frozen chain::

    historical/{ticker}/strikes_ext/yyyy=YYYY/mm=MM/{ticker}_strikes_ext_{YYYY-MM}.parquet

**Byte-identity (am-005 A1).** ``strikes_ext`` is a SEPARATE MonthPartition
source, so it writes ONLY under ``historical/{ticker}/strikes_ext/…`` —
provably disjoint from ``historical/{ticker}/strikes/…``
(:class:`optionsr.ingest.orats.paths.MonthPartition`). *Existing transcoded
strikes partitions are NEVER written by this job* (the iv_surface_v2 doctrine,
mirrored verbatim). The frozen ``strikes`` v1 partitions remain byte-identical:
no re-transcode, no re-upload, no schema change to ``strikes``. This is
enforced as an executable CI invariant (``test_v1_strikes_byte_stability``).

**1:1 join.** The recovered fields are extracted onto the SAME per-day C/P melt
as ``strikes`` — one row per (strike, expiry, side), a side skipped iff
``mid_iv is NaN AND oi == 0 AND vol == 0`` (the ``pullers._parse_strikes`` rule,
:func:`strikes_transcode.transform_day`), with the identical keep-highest-OI
residual dedup. So ``strikes_ext ⋈ strikes`` is 1:1 (no orphan either side).

The recovered columns, their SMV provenance, physical types and BINDING roles
(am-005 A2a/A2b) are pinned in :data:`NEW_COLUMNS` here and in
:mod:`optionsr.agents.research.column_roles` + the
``config/data_coverage.yaml`` mirror.

Job rails (mirroring :mod:`optionsr.ingest.massive_bars.underlying_features`,
the DF-3 model deliverable am-005 names):

* **Local-only ingress** — the recovered fields come from the LOCAL raw SMV
  bulk mirror (``orats/smv_strikes/**``) ONLY; no ORATS API, no data GETs.
  :class:`LocalOnlyClient` enforces this in code (sole legal GET = the coverage
  manifest). An absent local mirror for the window is a HARD
  :class:`LocalInputMissingError` (DF-1 honest-data gate, producer side).
* **R3 atomic immutable writes + R3' versioned re-derivation** — an existing
  S3 partition is NEVER silently overwritten with different bytes; that needs
  an explicit ``derivation_version`` bump above the manifest's recorded
  version, else :class:`DerivationVersionError`. ``MIN_DERIVATION_VERSION = 1``
  (brand-new dataset, no prior recorded partitions).
* **R4 budget** — every S3 call is charged to an
  :class:`optionsr.lib.s3_budget.S3Budget` BEFORE it is issued;
  :func:`run_derivation` refuses a budget above the am-003 ceilings outright
  (:class:`BudgetCeilingError`) and HALTs on mid-run exhaustion
  (:class:`optionsr.lib.s3_budget.S3BudgetExceededError`). A ``forbid`` window
  refuses the run (the strikes_transcode collision guard).
* **Sidecar-only resume** — per-ticker :class:`TickerDoneRecord` under the
  staging dir; a completed (ticker, window, version) skips its publishes and
  the byte-identity guard makes any republish idempotent.
* **SchemaDriftError header pin** — a drifted SMV header fails loud on read
  (:func:`strikes_transcode.read_smv_zip`) — the am-005 A2a provenance guard.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import logging
import os
import zipfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

# The DF-3 model deliverable's generic rails (reused verbatim — source-agnostic).
from optionsr.ingest.massive_bars.underlying_features import (
    BudgetCeilingError,
    DerivationVersionError,
    LocalInputMissingError,
    TickerDoneRecord,
    _is_missing_key_error,
)
from optionsr.ingest.orats.iv_surface_v2 import discover_local_smv_zips
from optionsr.ingest.orats.manifest import build_manifest
from optionsr.ingest.orats.paths import CANONICAL_BUCKET, MonthPartition
from optionsr.ingest.orats.schemas import validate_dataframe
from optionsr.ingest.orats.strikes_transcode import (
    ForbiddenWindowError,
    _lake_ticker,
    read_smv_zip,
)
from optionsr.lib.s3_budget import S3Budget

__all__ = [
    "MAX_BUDGET_REQUESTS",
    "MAX_BUDGET_UPLOAD_BYTES",
    "MIN_DERIVATION_VERSION",
    "NEW_COLUMNS",
    "OUT_COLUMNS",
    "PRIMARY_KEY",
    "STRIKES_EXT_MANIFEST_KEY",
    "BudgetCeilingError",
    "DerivationVersionError",
    "ForbiddenWindowError",
    "LocalInputMissingError",
    "LocalOnlyClient",
    "LocalOnlyDoctrineError",
    "StageSidecar",
    "TickerDoneRecord",
    "assemble_month",
    "discover_local_smv_zips",
    "load_recorded_versions",
    "load_ticker_month",
    "merge_universe_manifest",
    "run_derivation",
    "run_ticker",
    "stage_month",
    "transform_day_ext",
]

logger = logging.getLogger("optionsr.ingest.orats.strikes_ext")

#: Coverage manifest for the derived dataset — one row per published
#: (ticker, yyyy, mm) with its ``derivation_version`` (R3' record). ORATS-
#: substrate convention (``orats/_manifests/…``, cf. strikes_universe /
#: iv_surface_universe) — NOT the bars-lake top-level ``_manifests/`` form.
STRIKES_EXT_MANIFEST_KEY = "orats/_manifests/strikes_ext_universe.parquet"

#: Brand-new dataset: no prior recorded partitions, so v1 is the honest floor
#: (iv_surface started at 3 only because it SUPERSEDED a v2 deep window).
MIN_DERIVATION_VERSION: Final[int] = 1

#: am-003 A1 publish ceilings — code-enforced maxima for any run (R4).
MAX_BUDGET_REQUESTS: Final[int] = 4_000_000
MAX_BUDGET_UPLOAD_BYTES: Final[int] = 15 * 10**9

#: Identical to the frozen ``strikes`` PK — the 1:1 join key.
PRIMARY_KEY: Final[tuple[str, ...]] = (
    "trade_date",
    "ticker",
    "expir_date",
    "strike",
    "option_type",
)

#: The 16 recovered strikes_ext output columns (am-005 A2a pin). Order is the
#: LOCK-048 am-005 §1 table order; consumed by the completeness test.
NEW_COLUMNS: Final[tuple[str, ...]] = (
    "smooth_smv_vol",      # smoothSmvVol           alpha_candidate (vol estimator)
    "ext_vol",             # extVol                 alpha_candidate (vol estimator)
    "iv_spread",           # {c,p}AskIv-{c,p}BidIv   alpha_candidate (DERIVED)
    "iv_bid",              # {c,p}BidIv             diagnostic (leg)
    "iv_ask",              # {c,p}AskIv             diagnostic (leg)
    "i_rate",              # iRate                  control_filter
    "div_rate",            # divRate                control_filter
    "residual_rate_data",  # residualRateData (str) control_filter
    "stk_px",              # stkPx                  control_filter
    "spot_px",             # spot_px                control_filter (folds -> stk_px)
    "yte",                 # yte                    conditioner
    "rho",                 # rho                    conditioner
    "phi",                 # phi                    conditioner
    "driftless_theta",     # driftlessTheta         conditioner
    "theo_value",          # {c,p}Value             diagnostic
    "ext_theo",            # ext{C,P}Theo           diagnostic
)  # fmt: skip

#: Published parquet column order == PK then the recovered columns.
OUT_COLUMNS: Final[tuple[str, ...]] = (*PRIMARY_KEY, *NEW_COLUMNS)

#: Physical types (am-005 A2a): only ``residual_rate_data`` is string (the
#: vendor field is string-typed; kept string, NEVER coerced at read); every
#: other recovered numeric is a double.
_OUT_ARROW_SCHEMA = pa.schema(
    [
        ("trade_date", pa.string()),
        ("ticker", pa.string()),
        ("expir_date", pa.string()),
        ("strike", pa.float64()),
        ("option_type", pa.string()),
        ("smooth_smv_vol", pa.float64()),
        ("ext_vol", pa.float64()),
        ("iv_spread", pa.float64()),
        ("iv_bid", pa.float64()),
        ("iv_ask", pa.float64()),
        ("i_rate", pa.float64()),
        ("div_rate", pa.float64()),
        ("residual_rate_data", pa.string()),
        ("stk_px", pa.float64()),
        ("spot_px", pa.float64()),
        ("yte", pa.float64()),
        ("rho", pa.float64()),
        ("phi", pa.float64()),
        ("driftless_theta", pa.float64()),
        ("theo_value", pa.float64()),
        ("ext_theo", pa.float64()),
    ]
)

_SMV_DATE_FORMAT = "%m/%d/%Y"


class LocalOnlyDoctrineError(RuntimeError):
    """The strikes_ext job attempted an S3 data read (input is the LOCAL SMV mirror only)."""


class LocalOnlyClient:
    """S3 client wrapper enforcing the local-only ingress doctrine in code.

    The strikes_ext job's ONLY legal ``get_object`` is the single-writer
    read-modify-write of its own coverage manifest. Any other GET raises
    :class:`LocalOnlyDoctrineError` instead of touching the wire — the recovered
    fields come from the LOCAL raw SMV zip mirror, never S3/ORATS API.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def get_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        if Key != STRIKES_EXT_MANIFEST_KEY:
            raise LocalOnlyDoctrineError(
                f"get_object({Key!r}) refused — the strikes_ext derivation reads the LOCAL "
                f"raw SMV zip mirror only (LOCK-048 am-005 A1); the sole legal GET is the "
                f"coverage manifest {STRIKES_EXT_MANIFEST_KEY!r}."
            )
        return self._inner.get_object(Bucket=Bucket, Key=Key, **kw)

    def head_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        return self._inner.head_object(Bucket=Bucket, Key=Key, **kw)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, **kw: Any) -> Any:  # noqa: N803
        return self._inner.put_object(Bucket=Bucket, Key=Key, Body=Body, **kw)


def _default_client_factory() -> Any:  # pragma: no cover - network
    from optionsr.data.historical._orats_base import _get_s3_client

    return _get_s3_client()


# --------------------------------------------------------------------------
# Per-day melt (the strikes contract, extended)
# --------------------------------------------------------------------------


def transform_day_ext(df: pd.DataFrame) -> pd.DataFrame:
    """One SMV day frame -> the long ``strikes_ext`` frame (the strikes melt).

    Reproduces :func:`strikes_transcode.transform_day` EXACTLY for the melt +
    side-skip + keep-highest-OI dedup (so ``strikes_ext ⋈ strikes`` is 1:1),
    then attaches the recovered fields. Per-strike shared fields
    (``smooth_smv_vol``/``ext_vol``/rates/greeks/prices/``yte``) replicate on
    both the C and P rows; the option-type-matched legs
    (``iv_spread``/``iv_bid``/``iv_ask``/``theo_value``/``ext_theo``) select the
    matching side. ``residual_rate_data`` is preserved as string (never
    coerced at read).
    """
    trade = pd.to_datetime(df["trade_date"], format=_SMV_DATE_FORMAT, errors="raise")
    expir = pd.to_datetime(df["expirDate"], format=_SMV_DATE_FORMAT, errors="raise")
    base = pd.DataFrame(
        {
            "trade_date": trade.dt.strftime("%Y-%m-%d"),
            "ticker": _lake_ticker(df),
            "expir_date": expir.dt.strftime("%Y-%m-%d"),
            "strike": df["strike"].astype("float64"),
            # per-strike shared recovered fields (replicated on both sides)
            "smooth_smv_vol": df["smoothSmvVol"].astype("float64"),
            "ext_vol": df["extVol"].astype("float64"),
            "i_rate": df["iRate"].astype("float64"),
            "div_rate": df["divRate"].astype("float64"),
            # string, never coerced (am-005 A2a physical-type pin)
            "residual_rate_data": df["residualRateData"].astype("string"),
            "stk_px": df["stkPx"].astype("float64"),
            "spot_px": df["spot_px"].astype("float64"),
            "yte": df["yte"].astype("float64"),
            "rho": df["rho"].astype("float64"),
            "phi": df["phi"].astype("float64"),
            "driftless_theta": df["driftlessTheta"].astype("float64"),
        }
    )

    sides: list[pd.DataFrame] = []
    for opt, p in (("C", "c"), ("P", "p")):
        oi = df[f"{p}Oi"].fillna(0).astype("int64")
        vol = df[f"{p}Volu"].fillna(0).astype("int64")
        mid_iv = df[f"{p}MidIv"].astype("float64")
        bid_iv = df[f"{p}BidIv"].astype("float64")
        ask_iv = df[f"{p}AskIv"].astype("float64")
        side = base.copy()
        side["option_type"] = opt
        side["iv_bid"] = bid_iv
        side["iv_ask"] = ask_iv
        side["iv_spread"] = ask_iv - bid_iv  # per-side ask-bid IV width (DERIVED)
        side["theo_value"] = df[f"{p}Value"].astype("float64")
        side["ext_theo"] = df[f"ext{opt}Theo"].astype("float64")  # extCTheo / extPTheo
        # private dedup keys (the strikes keep-highest-OI tie-break), dropped below
        side["_oi"] = oi
        side["_vol"] = vol
        keep = ~(mid_iv.isna() & (oi == 0) & (vol == 0))
        sides.append(side.loc[keep])

    pk = list(PRIMARY_KEY)
    out = pd.concat(sides, ignore_index=True)
    # Deterministic keep-highest-OI residual dedup — IDENTICAL to strikes so the
    # SAME row survives a PK collision (e.g. unparseable cOpra), keeping the join 1:1.
    before = len(out)
    out = out.sort_values([*pk, "_oi", "_vol"], kind="mergesort").drop_duplicates(
        subset=pk, keep="last"
    )
    dropped = before - len(out)
    if dropped:
        logger.warning(
            "strikes_ext: dropped %d residual PK-duplicate row(s) keep-highest-OI", dropped
        )
    out = out.sort_values(
        ["ticker", "trade_date", "expir_date", "strike", "option_type"], kind="mergesort"
    ).reset_index(drop=True)
    return out[list(OUT_COLUMNS)]


# --------------------------------------------------------------------------
# Local staging (zero network) + per-ticker-month load
# --------------------------------------------------------------------------


@dataclass
class StageSidecar:
    """(month, day)-granular staging progress; the ONLY stage-phase resume signal."""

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
    def load(cls, path: Path) -> StageSidecar:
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


def stage_month(
    year: int,
    month: int,
    *,
    zip_paths: Mapping[dt.date, Path],
    staging_root: Path,
) -> StageSidecar:
    """Stage one month of per-day ``strikes_ext`` tables from LOCAL raw SMV zips.

    Purely local (zero network I/O). Bad/truncated zips and SMV header drift are
    recorded LOUDLY in ``days_failed`` and retried on every resume (the transcode
    sidecar contract). Absent days are simply absent.
    """
    month_str = f"{year:04d}-{month:02d}"
    staging_dir = staging_root / month_str
    staging_dir.mkdir(parents=True, exist_ok=True)
    sidecar_path = staging_dir / "sidecar.json"
    sidecar = (
        StageSidecar.load(sidecar_path) if sidecar_path.exists() else StageSidecar(month=month_str)
    )
    days = sorted(d for d in zip_paths if d.year == year and d.month == month)
    for day in days:
        day_key = day.isoformat()
        staged = sidecar.days_staged.get(day_key)
        if staged and (staging_dir / staged["file"]).exists():
            continue
        try:
            raw_df = read_smv_zip(zip_paths[day].read_bytes())
            day_df = transform_day_ext(raw_df)
            table = pa.Table.from_pandas(day_df, schema=_OUT_ARROW_SCHEMA, preserve_index=False)
            out_path = staging_dir / f"day_{day.strftime('%Y%m%d')}.parquet"
            _atomic_write_parquet(table, out_path)
        except (OSError, zipfile.BadZipFile, RuntimeError, ValueError) as exc:
            sidecar.days_failed[day_key] = f"{type(exc).__name__}: {exc}"
            sidecar.assembled = False
            sidecar.save(staging_dir)
            logger.error(
                "strikes_ext: day %s FAILED at source (%s) — recorded, continuing", day_key, exc
            )
            continue
        sidecar.days_failed.pop(day_key, None)
        sidecar.days_staged[day_key] = {
            "file": out_path.name,
            "rows": len(day_df),
            "smv_header_version": int(raw_df.attrs.get("smv_header_version", 2)),
        }
        sidecar.assembled = False
        sidecar.save(staging_dir)
    return sidecar


def assemble_month(year: int, month: int, *, staging_root: Path) -> Path | None:
    """Concatenate a month's staged day tables into ``strikes_ext_{YYYY-MM}.parquet``.

    Ticker-sorted so per-(ticker, month) reads use predicate pushdown. Idempotent:
    re-assembly rewrites atomically from ALL staged days. Returns the assembled
    path, or None when nothing is staged for the month.
    """
    month_str = f"{year:04d}-{month:02d}"
    staging_dir = staging_root / month_str
    sidecar_path = staging_dir / "sidecar.json"
    if not sidecar_path.exists():
        return None
    sidecar = StageSidecar.load(sidecar_path)
    files = [staging_dir / v["file"] for _, v in sorted(sidecar.days_staged.items())]
    files = [f for f in files if f.exists()]
    if not files:
        return None
    merged = (
        pd.concat([pq.read_table(f).to_pandas() for f in files], ignore_index=True)
        .sort_values(
            ["ticker", "trade_date", "expir_date", "strike", "option_type"], kind="mergesort"
        )
        .reset_index(drop=True)
    )
    out_path = staging_root / f"strikes_ext_{month_str}.parquet"
    _atomic_write_parquet(
        pa.Table.from_pandas(merged, schema=_OUT_ARROW_SCHEMA, preserve_index=False), out_path
    )
    sidecar.assembled = True
    sidecar.save(staging_dir)
    return out_path


def stage_fingerprint(year: int, month: int, *, staging_root: Path) -> str:
    """Content fingerprint of one month's STAGED day set.

    Changes whenever the staged material for the month changes: a day heals
    (moves out of ``days_failed`` into ``days_staged``), a brand-new day zip
    appears in a top-up run, or a re-staged day's bytes differ. This is the
    reopen signal — the strikes_ext analogue of the transcode's per-month
    sidecar ``complete = False`` reopen (``strikes_transcode.run_month``).
    Cost is O(days-in-month), never O(tickers x days).
    """
    import hashlib

    month_str = f"{year:04d}-{month:02d}"
    staging_dir = staging_root / month_str
    sidecar_path = staging_dir / "sidecar.json"
    if not sidecar_path.exists():
        return ""
    sidecar = StageSidecar.load(sidecar_path)
    parts: list[str] = []
    for day_key, meta in sorted(sidecar.days_staged.items()):
        f = staging_dir / meta["file"]
        size = f.stat().st_size if f.exists() else -1
        parts.append(f"{day_key}:{meta.get('rows')}:{meta.get('smv_header_version')}:{size}")
    # Failed days participate: failed -> staged is exactly the heal case.
    parts.append("F:" + ",".join(sorted(sidecar.days_failed)))
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def load_stage_state(staging_root: Path) -> dict[str, str]:
    """Per-month stage fingerprints as of the last COMPLETED publish pass."""
    path = staging_root / "_stage_state.json"
    if not path.exists():
        return {}
    try:
        d = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): str(v) for k, v in d.get("fingerprints", {}).items()}


def save_stage_state(staging_root: Path, fingerprints: Mapping[str, str]) -> None:
    """Record fingerprints ONLY after a pass published every ticker.

    A run that HALTs (R4 budget) or raises must NOT persist these, or the next
    run would treat re-staged months as already published.
    """
    staging_root.mkdir(parents=True, exist_ok=True)
    path = staging_root / "_stage_state.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"fingerprints": dict(fingerprints)}, indent=2, sort_keys=True))
    os.replace(tmp, path)


def load_ticker_month(
    ticker: str, year: int, month: int, *, staging_root: Path
) -> pd.DataFrame | None:
    """One ticker's rows from the assembled month table (None = absent)."""
    path = staging_root / f"strikes_ext_{year:04d}-{month:02d}.parquet"
    if not path.is_file():
        return None
    table = pq.read_table(path, filters=[("ticker", "=", ticker)])
    if table.num_rows == 0:
        return None
    return table.to_pandas()


def _assembled_tickers(months: Sequence[tuple[int, int]], staging_root: Path) -> list[str]:
    """Union of tickers present across the assembled month tables (default roster)."""
    seen: set[str] = set()
    for year, month in months:
        path = staging_root / f"strikes_ext_{year:04d}-{month:02d}.parquet"
        if not path.is_file():
            continue
        col = pq.read_table(path, columns=["ticker"]).column("ticker").to_pylist()
        seen.update(str(t) for t in col)
    return sorted(seen)


# --------------------------------------------------------------------------
# Publish (R3' version guard) + coverage manifest — the underlying_features
# rails copied verbatim, changed only for source="strikes_ext" + arrow schema.
# --------------------------------------------------------------------------


def _month_table(frame: pd.DataFrame) -> pa.Table:
    return pa.Table.from_pandas(
        frame[list(OUT_COLUMNS)], schema=_OUT_ARROW_SCHEMA, preserve_index=False
    )


def load_recorded_versions(
    client: Any, *, bucket: str, budget: S3Budget
) -> dict[tuple[str, int, int], int]:
    """(ticker, yyyy, mm) -> derivation_version from the coverage manifest (absent -> {})."""
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=STRIKES_EXT_MANIFEST_KEY)["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
    except Exception as exc:
        if _is_missing_key_error(exc):
            return {}
        raise
    df = pd.read_parquet(io.BytesIO(body))
    return {
        (str(t), int(y), int(m)): int(v)
        for t, y, m, v in zip(
            df["ticker"], df["yyyy"], df["mm"], df["derivation_version"], strict=True
        )
    }


def _publish_partition(
    client: Any,
    *,
    bucket: str,
    prefix_base: str,
    partition: MonthPartition,
    frame: pd.DataFrame,
    budget: S3Budget,
    derivation_version: int,
    recorded_versions: dict[tuple[str, int, int], int],
    local_mirror: Path | None,
    reopen_authorised: bool = False,
) -> str:
    """Publish one strikes_ext MonthPartition under the R3' guard.

    Returns ``"published"`` or ``"byte_identical"``. Raises
    :class:`DerivationVersionError` when the S3 object exists with different
    bytes and ``derivation_version`` does not exceed the recorded version — a
    silent re-derivation is never allowed. Writes ONLY under the strikes_ext
    prefix (am-005 A1; never a ``strikes`` object).
    """
    import hashlib

    table = _month_table(frame)
    sink = io.BytesIO()
    pq.write_table(table, sink)
    blob = sink.getvalue()
    manifest = build_manifest(
        source="strikes_ext",
        ticker=partition.ticker,
        year=partition.year,
        month=partition.month,
        df=frame,
        parquet_bytes=blob,
    )
    data_key = partition.s3_key(prefix_base)
    key3 = (partition.ticker, partition.year, partition.month)
    recorded = recorded_versions.get(key3)
    status = "published"

    if recorded is not None and recorded > derivation_version:
        raise DerivationVersionError(
            f"{data_key}: manifest records derivation_version={recorded} > requested "
            f"{derivation_version} — refusing to downgrade a re-derived partition (R3')."
        )

    # The existence probe is UNCONDITIONAL. It must not depend on a coverage-
    # manifest row: merge_universe_manifest runs only every `merge_every`
    # tickers and once at the end, so an R4 budget HALT (the designed failure
    # mode) or a crash leaves partitions in S3 with NO manifest row. Gating the
    # probe on `recorded is not None` made that orphan state a silent
    # blind-overwrite of different bytes at an unchanged derivation_version —
    # exactly what R3' forbids.
    budget.charge(requests=1)
    try:
        head = client.head_object(Bucket=bucket, Key=data_key)
    except Exception as exc:
        if not _is_missing_key_error(exc):
            raise
        head = None
    if head is not None:
        etag = str(head.get("ETag", "")).strip('"')
        if etag == hashlib.md5(blob).hexdigest():
            status = "byte_identical"
        elif recorded is not None and derivation_version > recorded:
            logger.warning(
                "strikes_ext: RE-DERIVING %s v%d -> v%d (bytes differ; explicit "
                "version bump authorises the overwrite)",
                data_key,
                recorded,
                derivation_version,
            )
        elif reopen_authorised:
            # The month's STAGED input changed since the last completed pass —
            # a vendor day healed, or a top-up day zip arrived. That is a
            # completion of an under-complete partition over the same
            # derivation, not a re-derivation, so it needs no version bump.
            # R3' forbids a SILENT overwrite; this one is explicit (the caller
            # proved the input changed) and logged.
            logger.warning(
                "strikes_ext: REOPEN overwrite %s at v%d — staged input for this "
                "month changed (healed or new source day); republishing",
                data_key,
                derivation_version,
            )
        elif recorded is None:
            raise DerivationVersionError(
                f"{data_key}: exists in S3 with different bytes but carries NO coverage-"
                f"manifest row (an orphan from a halted or crashed run). Refusing to "
                f"overwrite silently at derivation_version={derivation_version}; re-run "
                f"with --derivation-version > {derivation_version} to authorise it "
                f"explicitly (R3')."
            )
        else:
            raise DerivationVersionError(
                f"{data_key}: exists with different bytes at derivation_version="
                f"{recorded}; overwriting requires --derivation-version > {recorded} "
                f"(R3' — re-derivation is an explicit, logged event, never silent)."
            )

    if status == "published":
        man_blob = manifest.to_json().encode()
        budget.charge(requests=1, nbytes=len(blob))
        client.put_object(Bucket=bucket, Key=data_key, Body=blob)
        budget.charge(requests=1, nbytes=len(man_blob))
        client.put_object(
            Bucket=bucket, Key=partition.s3_key(prefix_base, manifest=True), Body=man_blob
        )
    if local_mirror is not None:
        local = partition.local_path(local_mirror)
        local.parent.mkdir(parents=True, exist_ok=True)
        tmp = local.with_suffix(".parquet.tmp")
        tmp.write_bytes(blob)
        os.replace(tmp, local)
    recorded_versions[key3] = derivation_version
    return status


def merge_universe_manifest(
    client: Any, *, bucket: str, budget: S3Budget, staging_root: Path
) -> int:
    """Merge every done-record's coverage rows into the strikes_ext manifest.

    Single-writer read-modify-write (the strikes/iv_surface universe-manifest
    pattern): the GET/PUT pair is atomic per S3 object semantics, and this job
    is the dataset's only writer. Returns the merged row count.
    """
    rows: list[dict[str, Any]] = []
    for path in sorted(staging_root.glob("*.json")):
        # Underscore-prefixed files are job bookkeeping (_stage_state.json), not
        # per-ticker done records. No ORATS ticker begins with "_".
        if path.name.startswith("_"):
            continue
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
                }
            )
    columns = ["ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version"]
    new = pd.DataFrame(rows, columns=columns)
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=STRIKES_EXT_MANIFEST_KEY)["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
        existing = pd.read_parquet(io.BytesIO(body))
    except Exception as exc:
        if not _is_missing_key_error(exc):
            raise
        existing = pd.DataFrame(columns=columns)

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
    client.put_object(Bucket=bucket, Key=STRIKES_EXT_MANIFEST_KEY, Body=blob)
    return len(merged)


# --------------------------------------------------------------------------
# Run drivers
# --------------------------------------------------------------------------


def run_ticker(
    ticker: str,
    months: Sequence[tuple[int, int]],
    *,
    staging_root: Path,
    budget: S3Budget,
    client: Any,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    derivation_version: int = MIN_DERIVATION_VERSION,
    recorded_versions: dict[tuple[str, int, int], int],
    local_mirror: Path | None = None,
    stale_months: frozenset[str] = frozenset(),
) -> dict[str, int]:
    """Publish one ticker's requested months from the assembled staging tables.

    Sidecar-only resume (:class:`TickerDoneRecord`): a completed (ticker,
    window, version) skips its publishes; absent local months are counted, never
    fabricated.

    ``stale_months`` (``"YYYY-MM"``) are months whose STAGED input changed since
    the last completed pass — a healed vendor day, or a new top-up day zip. A
    non-empty set SUPPRESSES the skip fast path (the transcode's month-reopen
    contract, ``strikes_transcode.run_month``) and authorises overwriting
    exactly those months without a version bump. Republishing is otherwise
    idempotent: unchanged partitions resolve to ``byte_identical`` on the ETag
    probe and cost no PUT. The set is empty on a first run, so a fresh staging
    directory can never authorise overwriting a pre-existing partition.
    """
    start_month = f"{months[0][0]:04d}-{months[0][1]:02d}"
    end_month = f"{months[-1][0]:04d}-{months[-1][1]:02d}"

    done_path = staging_root / f"{ticker}.json"
    if done_path.exists():
        prior = TickerDoneRecord.load(done_path)
        if (
            prior.complete
            and not stale_months
            and prior.derivation_version == derivation_version
            and prior.start_month == start_month
            and prior.end_month == end_month
        ):
            return {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 1}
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
    for year, month in months:
        month_str = f"{year:04d}-{month:02d}"
        sub = load_ticker_month(ticker, year, month, staging_root=staging_root)
        if sub is None or sub.empty:
            stats["absent"] += 1
            record.months_absent.append(month_str)
            continue
        sub = sub.sort_values(
            ["trade_date", "expir_date", "strike", "option_type"], kind="mergesort"
        ).reset_index(drop=True)
        validate_dataframe(sub, "strikes_ext")
        partition = MonthPartition(ticker=ticker, source="strikes_ext", year=year, month=month)
        status = _publish_partition(
            client,
            bucket=bucket,
            prefix_base=prefix_base,
            partition=partition,
            frame=sub,
            budget=budget,
            derivation_version=derivation_version,
            recorded_versions=recorded_versions,
            local_mirror=local_mirror,
            reopen_authorised=month_str in stale_months,
        )
        stats[status] += 1
        record.months[month_str] = {
            "n_days": int(sub["trade_date"].nunique()),
            "n_rows": len(sub),
        }
        record.save(staging_root)

    record.complete = True
    record.save(staging_root)
    return stats


def run_derivation(
    months: Sequence[tuple[int, int]],
    *,
    tickers: Sequence[str] | None,
    smv_zip_paths: Mapping[dt.date, Path],
    staging_root: Path,
    budget: S3Budget,
    derivation_version: int = MIN_DERIVATION_VERSION,
    client_factory: Callable[[], Any] | None = None,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    local_mirror: Path | None = None,
    merge_every: int = 500,
    forbid: tuple[dt.date, dt.date] | None = None,
    roster_fn: Callable[[], Sequence[str]] | None = None,
) -> dict[str, int]:
    """Derive + publish strikes_ext for the roster over ``months``.

    ``tickers=None`` derives every ticker present in the staged SMV data (or the
    roster returned by ``roster_fn`` — the driver passes
    ``discover_local_strikes_tickers``). The budget is refused outright above the
    am-003 ceilings (R4 HALT-never-degrade covers the in-run path); a ``forbid``
    window refuses the run before any work. Local SMV staging is zero-network; the
    ONLY S3 traffic is publish PUTs + the coverage manifest RMW.
    """
    if list(months) != sorted(months):
        raise ValueError("months must be chronological")
    if not months:
        raise ValueError("months is empty; nothing to derive")
    if derivation_version < MIN_DERIVATION_VERSION:
        raise DerivationVersionError(
            f"derivation_version={derivation_version} < {MIN_DERIVATION_VERSION}: strikes_ext "
            f"is a brand-new dataset whose floor is v{MIN_DERIVATION_VERSION}."
        )
    if budget.max_requests > MAX_BUDGET_REQUESTS or budget.max_bytes > MAX_BUDGET_UPLOAD_BYTES:
        raise BudgetCeilingError(
            f"budget (requests={budget.max_requests}, bytes={budget.max_bytes}) exceeds the "
            f"LOCK-048 am-003 ceilings ({MAX_BUDGET_REQUESTS} requests / "
            f"{MAX_BUDGET_UPLOAD_BYTES} bytes) — overruns require operator re-confirmation "
            f"via a LOCK amendment, not a bigger flag."
        )

    month_set = set(months)
    relevant = {d: p for d, p in smv_zip_paths.items() if (d.year, d.month) in month_set}
    if forbid is not None and relevant:
        lo, hi = forbid
        if any(lo <= d <= hi for d in relevant):
            raise ForbiddenWindowError(
                f"strikes_ext window intersects the forbidden range {lo}..{hi} — refusing (R3)."
            )
    if not relevant:
        raise LocalInputMissingError(
            "no local raw SMV zips for the requested window under the mirror — the operator "
            "must mirror orats/smv_strikes/** locally before deriving strikes_ext "
            "(fail-loud, never silent; DF-1 honest-data gate)."
        )

    # Stage + assemble each month (pure local, zero network).
    for year, month in months:
        stage_month(year, month, zip_paths=relevant, staging_root=staging_root)
        assemble_month(year, month, staging_root=staging_root)

    # Reopen signal: did the staged material change under an already-complete
    # done record? A day that FAILED on an earlier run (truncated vendor zip)
    # and has since healed, or a new top-up day zip, re-stages and re-assembles
    # above — but a `complete` TickerDoneRecord would otherwise skip its
    # republish forever, leaving strikes_ext permanently missing a trading day
    # that `strikes` has and breaking the am-005 A1 1:1-join rail. This mirrors
    # strikes_transcode.run_month's sidecar `complete = False` reopen.
    fingerprints = {
        f"{y:04d}-{m:02d}": stage_fingerprint(y, m, staging_root=staging_root) for y, m in months
    }
    prior_fingerprints = load_stage_state(staging_root)
    # Empty on a first run (no watermark): a fresh staging dir must NEVER
    # authorise overwriting a partition that is already in S3.
    stale_months = (
        frozenset(m for m, fp in fingerprints.items() if prior_fingerprints.get(m, "") != fp)
        if prior_fingerprints
        else frozenset()
    )
    if stale_months:
        logger.info(
            "strikes_ext: REOPENED — staged input changed for %d month(s) %s; "
            "republishing the roster (unchanged partitions resolve byte-identical)",
            len(stale_months),
            sorted(stale_months)[:10],
        )

    client = LocalOnlyClient((client_factory or _default_client_factory)())
    recorded_versions = load_recorded_versions(client, bucket=bucket, budget=budget)

    if tickers is not None:
        roster = sorted({t.strip().upper() for t in tickers})
    elif roster_fn is not None and (external := sorted({t.strip().upper() for t in roster_fn()})):
        roster = external
    else:
        roster = _assembled_tickers(months, staging_root)
    if not roster:
        raise LocalInputMissingError(
            "no tickers resolved for strikes_ext — the staged SMV data produced no rows."
        )

    logger.info(
        "strikes_ext: publishing %d tickers x %d months (v%d) from local SMV staging %s",
        len(roster),
        len(months),
        derivation_version,
        staging_root,
    )

    totals = {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 0, "tickers": 0}
    since_merge = 0
    for ticker in roster:
        stats = run_ticker(
            ticker,
            months,
            staging_root=staging_root,
            budget=budget,
            client=client,
            bucket=bucket,
            prefix_base=prefix_base,
            derivation_version=derivation_version,
            recorded_versions=recorded_versions,
            local_mirror=local_mirror,
            stale_months=stale_months,
        )
        for k, v in stats.items():
            totals[k] += v
        totals["tickers"] += 1
        since_merge += 1
        if since_merge >= merge_every:
            merge_universe_manifest(client, bucket=bucket, budget=budget, staging_root=staging_root)
            since_merge = 0
    totals["manifest_rows"] = merge_universe_manifest(
        client, bucket=bucket, budget=budget, staging_root=staging_root
    )
    # Only a pass that published EVERY ticker may advance the reopen watermark.
    # A run that HALTs on the R4 budget, or raises, never reaches here, so the
    # next run still sees those months as stale and republishes them.
    save_stage_state(staging_root, fingerprints)
    logger.info("strikes_ext: run complete %s [budget %s]", totals, budget.snapshot())
    return totals
