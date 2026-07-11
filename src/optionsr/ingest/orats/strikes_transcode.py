"""ORATS SMV daily strikes zips -> per-(ticker, month) lake ``strikes`` partitions.

The vendor-mirror tier holds one full-market EOD strikes file per trading day
(``orats/smv_strikes/{YYYY}/ORATS_SMV_Strikes_YYYYMMDD.zip``, 2007->2026,
~5,800 optionable names per day). The research lake reader
(:mod:`optionsr.data.orats_lake`) consumes per-ticker MonthPartition parquets::

    historical/{ticker}/strikes/yyyy=YYYY/mm=MM/{ticker}_strikes_{YYYY-MM}.parquet

This module transposes day-major zips into that shape. The output schema is
pinned to the EXISTING lake ``strikes`` contract (``schemas.get_schema("strikes")``;
empirical validation vs the legacy REST-built SPY 2024-01 partition in
``optionsr_logs/build_2026_07_10/O0_SCHEMA_CONTRACT.md``): long format, one row
per (strike, expiry, option_type C|P), put delta = call delta - 1, shared
gamma/theta/vega, side skipped iff mid_iv is NaN AND oi==0 AND vol==0 (the
``pullers._parse_strikes`` rule, mirrored so old + new partitions are one
homogeneous dataset).

Write mechanics (rail R3 — parquet cannot be appended in place):

* **Stage**: each day zip is transformed ONCE into a local per-day parquet
  (``staging/{YYYY-MM}/day_YYYYMMDD.parquet``, sorted by ticker), written
  tmp + ``os.replace`` (atomic on APFS). A crash mid-day leaves no partial file.
* **Assemble**: after every trading day of the month is staged, per-ticker
  monthly frames are cut from the day tables as zero-copy Arrow slices and
  concatenated — the month is fully buffered, then each partition is written
  ONCE. No GET-modify-PUT, no per-chunk appends.
* **Publish**: one S3 PUT per (ticker, month) parquet + one per manifest json
  (S3 object writes are atomic — a key either fully exists or doesn't, so
  readers can never see a torn partition).
* **Sidecar**: ``staging/{YYYY-MM}/sidecar.json`` tracks (day -> staged file,
  rows, tickers) and (ticker -> published rows) — completeness at
  (ticker, month, day) granularity. File-existence is never the resume signal;
  a crash mid-month resumes from the sidecar and re-stages only missing days.
  On month completion the sidecar is copied to
  ``orats/_manifests/strikes_transcode/{YYYY-MM}.json``.
* **Universe manifest**: each completed month merges its (ticker, year, month,
  n_days, n_rows) rows into ``orats/_manifests/strikes_universe.parquet`` —
  the coverage table the predicate-derived chain universe reads (O-4).

Rails: every S3 call is charged against an :class:`optionsr.lib.s3_budget.S3Budget`
BEFORE it is issued (R4 — overruns HALT, never degrade); a ``forbid`` date range
makes a mis-configured deep-backfill process refuse to touch the live working
window (R3 collision guard); the SMV header is compared literally against the
two pinned vendor vintages — the 39-column modern form (V2, ~mid-2021+) and
the 37-column vintage form (V1, 2007→~mid-2021, O-3b addendum: identical to V2
minus the ``cOpra``/``pOpra`` OPRA symbols, which are injected as nulls) — and
any other shape is a hard error (O-0 schema-drift guard).
"""

from __future__ import annotations

import datetime as dt
import io
import itertools
import json
import logging
import os
import re
import zipfile
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.orats.manifest import build_manifest
from optionsr.ingest.orats.paths import CANONICAL_BUCKET, MonthPartition
from optionsr.ingest.orats.schemas import get_schema, validate_dataframe
from optionsr.lib.s3_budget import S3Budget

__all__ = [
    "SMV_HEADER",
    "SMV_HEADER_V1",
    "SchemaDriftError",
    "ForbiddenWindowError",
    "TranscodeSidecar",
    "list_smv_zip_keys",
    "read_smv_zip",
    "transform_day",
    "run_month",
]

logger = logging.getLogger("optionsr.ingest.orats.strikes_transcode")

#: Literal SMV strikes CSV header (O-0 pin; probed live 2026-07-10 on
#: ORATS_SMV_Strikes_20240105.zip). Order-sensitive. ANY deviation is a hard
#: error — never coerced.
SMV_HEADER: tuple[str, ...] = (
    "ticker", "cOpra", "pOpra", "stkPx", "expirDate", "yte", "strike",
    "cVolu", "cOi", "pVolu", "pOi",
    "cBidPx", "cValue", "cAskPx", "pBidPx", "pValue", "pAskPx",
    "cBidIv", "cMidIv", "cAskIv", "smoothSmvVol", "pBidIv", "pMidIv", "pAskIv",
    "iRate", "divRate", "residualRateData",
    "delta", "gamma", "theta", "vega", "rho", "phi", "driftlessTheta",
    "extVol", "extCTheo", "extPTheo", "spot_px", "trade_date",
)  # fmt: skip

#: Vintage SMV header (O-3b / P1.2 addendum to the O-0 pin; probed live
#: 2026-07-11 on ORATS_SMV_Strikes_20070103.zip). The 2007→~mid-2021 vendor
#: files carry EXACTLY the modern header minus the two OPRA symbol columns
#: (``cOpra``/``pOpra``) — verified programmatically:
#: ``[c for c in SMV_HEADER if c not in ("cOpra", "pOpra")] == SMV_HEADER_V1``.
#: V1 frames get those two columns injected as nulls, so downstream is
#: byte-identical in shape; :func:`_lake_ticker`'s OPRA-root re-keying then
#: falls back to the CSV ticker for every V1 row (empirically sound: vintage
#: files key index sub-roots as DISTINCT tickers — e.g. RUTH/SPXPM — and the
#: 2015/2019 probes show ZERO (expiry, strike) PK duplicates under SPX; the
#: keep-highest-OI residual dedup remains the loud backstop).
SMV_HEADER_V1: tuple[str, ...] = tuple(c for c in SMV_HEADER if c not in ("cOpra", "pOpra"))

_SMV_DATE_FORMAT = "%m/%d/%Y"
_SMV_PREFIX = "orats/smv_strikes"
_ZIP_NAME_RE = re.compile(r"ORATS_SMV_Strikes_(\d{8})\.zip$")

#: Output column order == the lake `strikes` schema's required columns.
_OUT_COLUMNS: tuple[str, ...] = tuple(get_schema("strikes").required_columns)

#: Arrow schema of the published partition — matches the legacy partitions'
#: physical types (string dates, double prices/greeks, int64 oi/volume).
_OUT_ARROW_SCHEMA = pa.schema(
    [
        ("trade_date", pa.string()),
        ("ticker", pa.string()),
        ("expir_date", pa.string()),
        ("strike", pa.float64()),
        ("option_type", pa.string()),
        ("bid", pa.float64()),
        ("ask", pa.float64()),
        ("mid_iv", pa.float64()),
        ("delta", pa.float64()),
        ("gamma", pa.float64()),
        ("theta", pa.float64()),
        ("vega", pa.float64()),
        ("open_interest", pa.int64()),
        ("volume", pa.int64()),
    ]
)


class SchemaDriftError(RuntimeError):
    """A daily CSV's header deviates from BOTH pinned SMV vintages (39-col V2 / 37-col V1)."""


class ForbiddenWindowError(RuntimeError):
    """This process was configured to never write inside the given date range."""


def _default_client_factory() -> Any:  # pragma: no cover - network
    from optionsr.data.historical._orats_base import _get_s3_client

    return _get_s3_client()


# --------------------------------------------------------------------------
# Discovery
# --------------------------------------------------------------------------


def list_smv_zip_keys(
    client: Any,
    years: Sequence[int],
    *,
    bucket: str = CANONICAL_BUCKET,
    budget: S3Budget | None = None,
) -> dict[dt.date, str]:
    """Map trading-day date -> zip key for every SMV strikes zip in *years*."""
    out: dict[dt.date, str] = {}
    for year in years:
        token: str | None = None
        while True:
            if budget is not None:
                budget.charge(requests=1)
            kwargs: dict[str, Any] = {"Bucket": bucket, "Prefix": f"{_SMV_PREFIX}/{year}/"}
            if token:
                kwargs["ContinuationToken"] = token
            resp = client.list_objects_v2(**kwargs)
            for obj in resp.get("Contents", []):
                m = _ZIP_NAME_RE.search(obj["Key"])
                if m:
                    d = dt.datetime.strptime(m.group(1), "%Y%m%d").date()
                    out[d] = obj["Key"]
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
    return out


# --------------------------------------------------------------------------
# Read + transform (O-0 contract)
# --------------------------------------------------------------------------


def read_smv_zip(raw: bytes) -> pd.DataFrame:
    """Extract the single CSV from an SMV zip and parse it with pinned dtypes.

    Accepts EXACTLY the two pinned vendor vintages: the modern
    :data:`SMV_HEADER` (V2, 39 cols) or the vintage :data:`SMV_HEADER_V1`
    (37 cols, O-3b) — V1 frames get ``cOpra``/``pOpra`` injected as nulls so
    every downstream consumer sees one shape. The parsed frame carries
    ``df.attrs["smv_header_version"]`` (1 or 2) for sidecar auditability.

    Raises:
        SchemaDriftError: header differs from BOTH pinned vintages in any way.
    """
    from pyarrow import csv as pacsv

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
        if len(names) != 1:
            raise SchemaDriftError(f"expected exactly 1 CSV in zip, got {names}")
        data = zf.read(names[0])

    header_line = data.split(b"\n", 1)[0].decode("utf-8-sig").strip().rstrip(",")
    got = tuple(header_line.split(","))
    if got == SMV_HEADER:
        version = 2
    elif got == SMV_HEADER_V1:
        version = 1
    else:
        raise SchemaDriftError(
            f"SMV header drift: got {len(got)} cols {got[:6]}...; "
            f"expected the {len(SMV_HEADER)}-col modern (V2) or "
            f"{len(SMV_HEADER_V1)}-col vintage (V1) O-0 pin. Refusing to coerce."
        )

    header = SMV_HEADER if version == 2 else SMV_HEADER_V1
    string_cols = {
        c: pa.string()
        for c in ("ticker", "cOpra", "pOpra", "expirDate", "trade_date", "residualRateData")
        if c in header
    }
    numeric = {c: pa.float64() for c in header if c not in string_cols}
    table = pacsv.read_csv(
        io.BytesIO(data),
        convert_options=pacsv.ConvertOptions(
            column_types={**string_cols, **numeric},
            strings_can_be_null=True,
        ),
    )
    df = table.to_pandas()
    if version == 1:
        # O-3b: inject the absent OPRA symbol columns as nulls; _lake_ticker's
        # root extraction then falls back to the CSV ticker for every row.
        df["cOpra"] = pd.Series([None] * len(df), dtype="object")
        df["pOpra"] = pd.Series([None] * len(df), dtype="object")
    df.attrs["smv_header_version"] = version
    return df


#: OPRA symbol = ROOT + YYMMDD + C|P + 8-digit strike-in-thousandths.
_OPRA_RE = re.compile(r"^([A-Z0-9.]+?)\d{6}[CP]\d{8}$")


def _lake_ticker(df: pd.DataFrame) -> pd.Series:
    """Partition identity = the OPRA ROOT, falling back to the CSV ticker.

    The SMV files group index sub-roots under one ``ticker`` — e.g. SPX
    AM-settled monthlies (root SPX) and SPXW PM-settled weeklies (root SPXW)
    both carry ``ticker=SPX`` and COLLIDE on third-Friday (expiry, strike)
    keys (live 2022-01 finding: 146,952 PK-duplicate rows in the SPX month).
    Re-keying to the root keeps BOTH series (dropping non-standard roots
    would delete the entire SPX weekly chain) and restores PK uniqueness;
    for equities root == ticker, so nothing changes. Rows whose cOpra does
    not parse fall back to the CSV ticker.
    """
    roots = df["cOpra"].astype(str).str.extract(_OPRA_RE, expand=False)
    return roots.fillna(df["ticker"].astype(str))


def transform_day(df: pd.DataFrame) -> pd.DataFrame:
    """One SMV day frame -> the lake's long ``strikes`` frame (O-0 contract).

    Each CSV row splits into a C row + a P row; a side is skipped iff its
    mid_iv is NaN AND oi == 0 AND volume == 0 (the ``_parse_strikes`` rule).
    Dates re-serialise ``M/D/YYYY`` -> ``YYYY-MM-DD`` with an EXPLICIT format;
    a parse failure is a hard error (never NaT-coerced). The lake ticker is
    the OPRA root (see :func:`_lake_ticker`); any residual PK duplicates are
    resolved keep-highest-open-interest and counted (never silent).
    """
    trade = pd.to_datetime(df["trade_date"], format=_SMV_DATE_FORMAT, errors="raise")
    expir = pd.to_datetime(df["expirDate"], format=_SMV_DATE_FORMAT, errors="raise")
    base = pd.DataFrame(
        {
            "trade_date": trade.dt.strftime("%Y-%m-%d"),
            "ticker": _lake_ticker(df),
            "expir_date": expir.dt.strftime("%Y-%m-%d"),
            "strike": df["strike"].astype("float64"),
            "gamma": df["gamma"].astype("float64"),
            "theta": df["theta"].astype("float64"),
            "vega": df["vega"].astype("float64"),
        }
    )
    call_delta = df["delta"].astype("float64")

    sides = []
    for opt, p, delta in (("C", "c", call_delta), ("P", "p", call_delta - 1.0)):
        oi = df[f"{p}Oi"].fillna(0).astype("int64")
        vol = df[f"{p}Volu"].fillna(0).astype("int64")
        mid_iv = df[f"{p}MidIv"].astype("float64")
        side = base.copy()
        side["option_type"] = opt
        side["bid"] = df[f"{p}BidPx"].astype("float64")
        side["ask"] = df[f"{p}AskPx"].astype("float64")
        side["mid_iv"] = mid_iv
        side["delta"] = delta
        side["open_interest"] = oi
        side["volume"] = vol
        keep = ~(mid_iv.isna() & (oi == 0) & (vol == 0))
        sides.append(side.loc[keep])

    out = pd.concat(sides, ignore_index=True)[list(_OUT_COLUMNS)]
    # Defensive residual dedup (e.g. unparseable cOpra colliding with a real
    # series): deterministic keep-highest-OI, loudly counted.
    pk = ["trade_date", "ticker", "expir_date", "strike", "option_type"]
    before = len(out)
    out = out.sort_values([*pk, "open_interest", "volume"], kind="mergesort").drop_duplicates(
        subset=pk, keep="last"
    )
    dropped = before - len(out)
    if dropped:
        logger.warning(
            "strikes_transcode: dropped %d residual PK-duplicate row(s) keep-highest-OI", dropped
        )
    out = out.sort_values(
        ["ticker", "trade_date", "expir_date", "strike", "option_type"], kind="mergesort"
    ).reset_index(drop=True)
    return out


# --------------------------------------------------------------------------
# Sidecar (R3 completeness tracking)
# --------------------------------------------------------------------------


@dataclass
class TranscodeSidecar:
    """(ticker, month, day)-granular progress record; the ONLY resume signal.

    ``days_failed`` records source-side casualties (e.g. the ~80 truncated
    zips the 2026-07-05/06 vendor-mirror sync left in 2022-2026): day ->
    reason. Failed days count toward month completion (the gap is explicit
    and lives in the published sidecar — never silent), and are RETRIED on
    every resume so a re-mirrored day heals automatically on the next run.
    """

    month: str  # "YYYY-MM"
    days_staged: dict[str, dict[str, Any]] = field(default_factory=dict)
    days_failed: dict[str, str] = field(default_factory=dict)
    published: dict[str, int] = field(default_factory=dict)  # ticker -> n_rows
    complete: bool = False

    @property
    def path_name(self) -> str:
        return "sidecar.json"

    def to_json(self) -> str:
        return json.dumps(
            {
                "month": self.month,
                "days_staged": self.days_staged,
                "days_failed": self.days_failed,
                "published": self.published,
                "complete": self.complete,
            },
            indent=2,
            sort_keys=True,
        )

    @classmethod
    def load(cls, path: Path) -> TranscodeSidecar:
        d = json.loads(path.read_text())
        return cls(
            month=d["month"],
            days_staged=d.get("days_staged", {}),
            days_failed=d.get("days_failed", {}),
            published=d.get("published", {}),
            complete=bool(d.get("complete", False)),
        )

    def save(self, staging_dir: Path) -> None:
        tmp = staging_dir / (self.path_name + ".tmp")
        tmp.write_text(self.to_json())
        os.replace(tmp, staging_dir / self.path_name)


# --------------------------------------------------------------------------
# Month run
# --------------------------------------------------------------------------


def _atomic_write_parquet(table: pa.Table, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    pq.write_table(table, tmp)
    os.replace(tmp, path)


def _stage_day(
    client: Any,
    *,
    bucket: str,
    key: str,
    day: dt.date,
    staging_dir: Path,
    budget: S3Budget,
) -> tuple[Path, int, list[str], int]:
    """Download + transform + atomically stage one day. Returns (path, rows, tickers, header_version)."""
    budget.charge(requests=1)
    head = client.head_object(Bucket=bucket, Key=key)
    budget.charge(requests=1, nbytes=int(head["ContentLength"]))
    body = client.get_object(Bucket=bucket, Key=key)["Body"].read()

    raw_df = read_smv_zip(body)
    header_version = int(raw_df.attrs.get("smv_header_version", 2))
    day_df = transform_day(raw_df)
    table = pa.Table.from_pandas(day_df, schema=_OUT_ARROW_SCHEMA, preserve_index=False)
    out_path = staging_dir / f"day_{day.strftime('%Y%m%d')}.parquet"
    _atomic_write_parquet(table, out_path)
    tickers = sorted(day_df["ticker"].unique().tolist())
    return out_path, len(day_df), tickers, header_version


def _iter_ticker_slices(table: pa.Table) -> Iterator[tuple[str, pa.Table]]:
    """Zero-copy per-ticker slices of a ticker-sorted day table."""
    tickers = table.column("ticker").to_pandas()
    boundaries = tickers.ne(tickers.shift()).to_numpy().nonzero()[0].tolist()
    boundaries.append(len(tickers))
    for start, stop in itertools.pairwise(boundaries):
        yield str(tickers.iloc[start]), table.slice(start, stop - start)


def run_month(
    year: int,
    month: int,
    *,
    zip_keys: dict[dt.date, str],
    staging_root: Path,
    budget: S3Budget,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    client_factory: Callable[[], Any] | None = None,
    tickers: set[str] | None = None,
    skip_partitions: set[tuple[str, int, int]] | None = None,
    forbid: tuple[dt.date, dt.date] | None = None,
    publish: bool = True,
    local_lake_mirror: Path | None = None,
    upload_workers: int = 12,
) -> TranscodeSidecar:
    """Transcode one calendar month end-to-end (stage -> assemble -> publish).

    Args:
        zip_keys: full day->key map (from :func:`list_smv_zip_keys`); this
            function selects the month's days from it.
        tickers: optional allowlist (the O-1.5 smoke slice); None = whole market.
        skip_partitions: (ticker, year, month) triples that already exist from
            the legacy REST build — NEVER overwritten (byte-stability of the
            22-ETF lake beats source uniformity; divergence documented in O-0).
        forbid: refuse to run at all if any of this month's days fall inside
            [forbid[0], forbid[1]] — the deep-backfill collision guard (R3).
        publish: False = stage + assemble only (dry run).
        local_lake_mirror: also write each published partition into the local
            lake cache mirror (so local reads skip S3).
    """
    month_str = f"{year:04d}-{month:02d}"
    days = sorted(d for d in zip_keys if d.year == year and d.month == month)
    if forbid is not None and days:
        lo, hi = forbid
        if any(lo <= d <= hi for d in days):
            raise ForbiddenWindowError(
                f"month {month_str} intersects the forbidden window {lo}..{hi} — "
                "this process is configured to never write there (R3 guard)."
            )
    staging_dir = staging_root / month_str
    staging_dir.mkdir(parents=True, exist_ok=True)

    sidecar_path = staging_dir / "sidecar.json"
    sidecar = (
        TranscodeSidecar.load(sidecar_path)
        if sidecar_path.exists()
        else TranscodeSidecar(month=month_str)
    )
    day_keys = {d.isoformat() for d in days}
    if (
        sidecar.complete
        and not (set(sidecar.days_failed) & day_keys)
        and day_keys <= set(sidecar.days_staged)
    ):
        logger.info("strikes_transcode: %s already complete — skip", month_str)
        return sidecar
    if sidecar.complete and (set(sidecar.days_failed) & day_keys):
        # O-3b: a month previously marked complete WITH failed days re-opens so
        # the failures retry on every resume — the sidecar contract's promised
        # heal-on-resume behavior (a still-broken day just re-records; a
        # healed source day stages and clears its days_failed entry).
        logger.info(
            "strikes_transcode: %s reopened — %d failed day(s) to retry",
            month_str,
            len(set(sidecar.days_failed) & day_keys),
        )
        sidecar.complete = False
    if sidecar.complete:
        # New day zips appeared for a month previously marked complete (e.g. a
        # top-up run in the current month): re-open it. Assembly regenerates
        # every partition from ALL staged days, so re-publishing is idempotent.
        logger.info("strikes_transcode: %s reopened — new source days present", month_str)
        sidecar.complete = False

    client = (client_factory or _default_client_factory)()

    # -- stage (resume from the sidecar, never from file existence) ----------
    for day in days:
        day_key = day.isoformat()
        staged = sidecar.days_staged.get(day_key)
        if staged and (staging_dir / staged["file"]).exists():
            continue
        try:
            path, n_rows, day_tickers, header_version = _stage_day(
                client,
                bucket=bucket,
                key=zip_keys[day],
                day=day,
                staging_dir=staging_dir,
                budget=budget,
            )
        except (zipfile.BadZipFile, SchemaDriftError) as exc:
            # Source-side casualty (truncated mirror object / header drift on
            # one day). Record LOUDLY and move on — one bad vendor file must
            # not block the month; a repaired object heals on the next run.
            sidecar.days_failed[day_key] = f"{type(exc).__name__}: {exc}"
            sidecar.save(staging_dir)
            logger.error(
                "strikes_transcode: day %s FAILED at source (%s) — recorded in "
                "sidecar.days_failed, continuing",
                day_key,
                exc,
            )
            continue
        sidecar.days_failed.pop(day_key, None)
        sidecar.days_staged[day_key] = {
            "file": path.name,
            "rows": n_rows,
            "n_tickers": len(day_tickers),
            # O-3b auditability: which pinned vendor header parsed this day
            # (1 = 37-col vintage, 2 = 39-col modern). Additive field; older
            # sidecar entries simply lack it.
            "header_version": header_version,
        }
        sidecar.save(staging_dir)
        logger.info(
            "strikes_transcode: staged %s (%d rows, %d tickers) [budget %s]",
            day_key,
            n_rows,
            len(day_tickers),
            budget.snapshot(),
        )

    # -- assemble: month fully buffered as zero-copy slices, written ONCE ----
    per_ticker: dict[str, list[pa.Table]] = {}
    day_files = [staging_dir / v["file"] for _, v in sorted(sidecar.days_staged.items())]
    for f in day_files:
        table = pq.read_table(f)
        for ticker, tslice in _iter_ticker_slices(table):
            if tickers is not None and ticker not in tickers:
                continue
            per_ticker.setdefault(ticker, []).append(tslice)

    skip = skip_partitions or set()

    def _publish_one(ticker: str, parts: list[pa.Table]) -> tuple[str, int]:
        month_table = pa.concat_tables(parts)
        df = month_table.to_pandas()
        df = df.sort_values(
            ["trade_date", "expir_date", "strike", "option_type"], kind="mergesort"
        ).reset_index(drop=True)
        validate_dataframe(df, "strikes")
        partition = MonthPartition(ticker=ticker, source="strikes", year=year, month=month)
        if "/" in ticker or ticker != ticker.strip():
            logger.warning("strikes_transcode: unsafe ticker %r — skipped", ticker)
            return ticker, 0
        if (ticker, year, month) in skip:
            logger.info(
                "strikes_transcode: %s %s exists from legacy build — skip", ticker, month_str
            )
            return ticker, -1

        sink = io.BytesIO()
        out_table = pa.Table.from_pandas(df, schema=_OUT_ARROW_SCHEMA, preserve_index=False)
        pq.write_table(out_table, sink)
        blob = sink.getvalue()
        manifest = build_manifest(
            source="strikes", ticker=ticker, year=year, month=month, df=df, parquet_bytes=blob
        )
        if publish:
            data_key = partition.s3_key(prefix_base)
            man_key = partition.s3_key(prefix_base, manifest=True)
            man_blob = manifest.to_json().encode()
            budget.charge(requests=1, nbytes=len(blob))
            client.put_object(Bucket=bucket, Key=data_key, Body=blob)
            budget.charge(requests=1, nbytes=len(man_blob))
            client.put_object(Bucket=bucket, Key=man_key, Body=man_blob)
        if local_lake_mirror is not None:
            local = partition.local_path(local_lake_mirror)
            local.parent.mkdir(parents=True, exist_ok=True)
            tmp = local.with_suffix(".parquet.tmp")
            tmp.write_bytes(blob)
            os.replace(tmp, local)
        return ticker, len(df)

    items = sorted(per_ticker.items())
    with ThreadPoolExecutor(max_workers=upload_workers) as pool:
        for ticker, n_rows in pool.map(lambda kv: _publish_one(*kv), items):
            if publish and n_rows >= 0:
                sidecar.published[ticker] = n_rows
    sidecar.save(staging_dir)

    # -- month completion: sidecar to S3 + universe-manifest merge -----------
    # A month is complete ONLY when this was a FULL-MARKET publishing run
    # (tickers allowlist unset — an allowlist slice must never poison the
    # full run's resume signal), every day zip currently known for the month
    # is staged, and every expected ticker published. Dry runs (publish=False)
    # can never mark completion.
    expected = {t for t in per_ticker if (t, year, month) not in skip and "/" not in t}
    covered = set(sidecar.days_staged) | set(sidecar.days_failed)
    if publish and tickers is None and day_keys <= covered and expected <= set(sidecar.published):
        if sidecar.days_failed:
            logger.error(
                "strikes_transcode: month %s completes WITH %d failed source day(s): %s",
                month_str,
                len(sidecar.days_failed),
                sorted(sidecar.days_failed),
            )
        sidecar.complete = True
        sidecar.save(staging_dir)
        side_blob = sidecar.to_json().encode()
        budget.charge(requests=1, nbytes=len(side_blob))
        client.put_object(
            Bucket=bucket,
            Key=f"orats/_manifests/strikes_transcode/{month_str}.json",
            Body=side_blob,
        )
        _merge_universe_manifest(client, bucket=bucket, budget=budget, sidecar=sidecar)
    return sidecar


UNIVERSE_MANIFEST_KEY = "orats/_manifests/strikes_universe.parquet"


def _merge_universe_manifest(
    client: Any, *, bucket: str, budget: S3Budget, sidecar: TranscodeSidecar
) -> None:
    """Merge this month's (ticker, coverage) rows into the universe manifest.

    Single-writer (this job) read-modify-write; the S3 PUT is atomic so readers
    always see a whole manifest.
    """
    year, month = (int(x) for x in sidecar.month.split("-"))
    n_days = len(sidecar.days_staged)
    rows = pd.DataFrame(
        {
            "ticker": list(sidecar.published.keys()),
            "yyyy": year,
            "mm": month,
            "n_days": n_days,
            "n_rows": list(sidecar.published.values()),
        }
    )
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=UNIVERSE_MANIFEST_KEY)["Body"].read()
        budget.charge(nbytes=len(body), requests=0)
        existing = pd.read_parquet(io.BytesIO(body))
    except Exception as exc:
        code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
        if code not in ("NoSuchKey", "404", "NotFound"):
            raise
        existing = pd.DataFrame(columns=rows.columns)

    merged = (
        pd.concat([existing, rows], ignore_index=True)
        .drop_duplicates(subset=["ticker", "yyyy", "mm"], keep="last")
        .sort_values(["ticker", "yyyy", "mm"], kind="mergesort")
        .reset_index(drop=True)
    )
    sink = io.BytesIO()
    merged.to_parquet(sink, index=False)
    blob = sink.getvalue()
    budget.charge(requests=1, nbytes=len(blob))
    client.put_object(Bucket=bucket, Key=UNIVERSE_MANIFEST_KEY, Body=blob)


def list_legacy_strike_partitions(
    client: Any,
    tickers: Sequence[str],
    *,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    budget: S3Budget | None = None,
) -> set[tuple[str, int, int]]:
    """(ticker, year, month) triples that already carry a strikes parquet.

    Listed ONCE up front (only the legacy 22-ETF chain universe can collide)
    so the publish path never issues per-partition HEADs.
    """
    out: set[tuple[str, int, int]] = set()
    part_re = re.compile(r"yyyy=(\d{4})/mm=(\d{2})/.*_strikes_\d{4}-\d{2}\.parquet$")
    for ticker in tickers:
        token: str | None = None
        while True:
            if budget is not None:
                budget.charge(requests=1)
            kwargs: dict[str, Any] = {
                "Bucket": bucket,
                "Prefix": f"{prefix_base}/{ticker}/strikes/",
            }
            if token:
                kwargs["ContinuationToken"] = token
            resp = client.list_objects_v2(**kwargs)
            for obj in resp.get("Contents", []):
                m = part_re.search(obj["Key"])
                if m:
                    out.add((ticker, int(m.group(1)), int(m.group(2))))
            if not resp.get("IsTruncated"):
                break
            token = resp.get("NextContinuationToken")
    return out
