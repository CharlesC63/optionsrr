"""Chain-derived ``iv_surface`` lake dataset (LOCK-048 amendment 001 A3, P1.3 / GATE 3).

Derives per-(ticker, trade_date) constant-maturity IV features from the
transcoded ``strikes`` lake and publishes them as MonthPartitions::

    historical/{ticker}/iv_surface/yyyy=YYYY/mm=MM/{ticker}_iv_surface_{YYYY-MM}.parquet

Pinned estimators (C-0 — the spec, ratified before the first derivation run):

* **ATM IV per expiry** — ``mid_iv`` linearly interpolated at delta = 0.50 from
  the CALL rows bracketing 0.50; no bracket -> nearest-|delta-0.5| call iff
  |delta-0.5| <= 0.15, else the expiry contributes nothing. ``n_support`` per
  expiry = call rows with 0.25 <= delta <= 0.75 and finite ``mid_iv``.
* **Constant maturity 30/60/90d** — linear interpolation in TOTAL VARIANCE
  space (``atm_iv^2 * dte``) between the two expiries bracketing the target
  with dte >= 5; no bracket -> flat from an expiry with dte in [T-10, T+15]
  if one exists; else NaN. Decimals throughout (never the cores percent scale).
* **skew_30d** — per expiry of the 30d node: PUT ``mid_iv`` interpolated at
  delta = -0.25 minus CALL ``mid_iv`` at +0.25 (same bracket/nearest rules);
  combined across the 30d bracket with sqrt-time weights.
* **term_slope_30_90** = ``atm_iv_90d - atm_iv_30d``.
* **iv_pctile_1y** — percentile rank (0-100) of today's ``atm_iv_30d`` among
  the trailing 252 OBSERVATIONS (not calendar days) for the ticker, today
  included. **Warm-up rule (BLOCKER fix, binding):** NaN until >= 252 trailing
  observations exist. The trailing state spans month boundaries, so a ticker's
  months MUST be processed chronologically (:class:`PercentileState`).

Job rails (mirroring :mod:`optionsr.ingest.orats.strikes_transcode`):

* **Local-only input (binding ingress doctrine):** the derivation reads the
  LOCAL strikes mirror ONLY. A ticker-month absent locally is SKIPPED and
  counted — never fetched. :class:`LocalOnlyClient` enforces this in code: the
  ONLY ``get_object`` the job may issue is the single-writer read-modify-write
  of its own coverage manifest (:data:`IV_SURFACE_MANIFEST_KEY`).
* **R3 atomic immutable writes + R3' versioned re-derivation:** local writes
  are tmp + ``os.replace``; S3 PUTs are atomic. An existing S3 partition is
  NEVER silently overwritten with different bytes — that requires an explicit
  ``derivation_version`` bump above the manifest's recorded version, else
  :class:`DerivationVersionError` halts the run. Byte-identical republish is
  skipped (idempotent crash-resume).
* **R4 budget:** every S3 call is charged against an
  :class:`optionsr.lib.s3_budget.S3Budget` BEFORE it is issued.
* **Sidecar-only resume:** a per-ticker done-record JSON under the staging dir
  is the ONLY resume signal. A completed (ticker, window, version) is skipped
  wholesale; an incomplete ticker is re-derived from scratch (the percentile
  state cannot be trusted mid-stream), with the byte-identity guard making the
  republish idempotent.

Consumption basis: EOD-derived -> t+1 entry (R9). Re-derivation of the
warm-up-affected months after the deep window (O-3/O-3b) lands is v2 with a
manifest version bump — an explicit, logged event (LOCK-048 am-001 A3.4).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import logging
import math
import os
import threading
from collections.abc import Callable, Sequence
from contextlib import nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.ingest.orats.manifest import build_manifest
from optionsr.ingest.orats.paths import CANONICAL_BUCKET, MonthPartition
from optionsr.ingest.orats.schemas import validate_dataframe
from optionsr.lib.s3_budget import S3Budget

__all__ = [
    "IV_SURFACE_MANIFEST_KEY",
    "OUT_COLUMNS",
    "TARGET_TENORS",
    "DerivationVersionError",
    "LocalOnlyClient",
    "LocalOnlyDoctrineError",
    "PercentileState",
    "TickerDoneRecord",
    "attach_iv_pctile",
    "derive_month_frame",
    "discover_local_strikes_tickers",
    "load_recorded_versions",
    "merge_universe_manifest",
    "month_table",
    "run_derivation",
    "run_ticker",
]

logger = logging.getLogger("optionsr.ingest.orats.iv_surface")

#: Coverage manifest for the derived dataset — one row per published
#: (ticker, yyyy, mm) with its ``derivation_version`` (R3' record).
IV_SURFACE_MANIFEST_KEY = "orats/_manifests/iv_surface_universe.parquet"

#: Constant-maturity targets, calendar days.
TARGET_TENORS: tuple[int, ...] = (30, 60, 90)

#: C-0 pinned estimator constants (do not tune without a LOCK amendment).
ATM_DELTA = 0.50
SKEW_CALL_DELTA = 0.25
SKEW_PUT_DELTA = -0.25
NEAREST_DELTA_TOL = 0.15  # nearest-row fallback tolerance around a delta target
MIN_BRACKET_DTE = 5  # expiries below this never enter a bracket
FLAT_WINDOW_BELOW = 10  # no-bracket flat fallback accepts dte in [T-10, T+15]
FLAT_WINDOW_ABOVE = 15
SUPPORT_DELTA_LO = 0.25  # n_support counts calls with delta in [0.25, 0.75]
SUPPORT_DELTA_HI = 0.75
PCTILE_WINDOW = 252  # trailing OBSERVATIONS (warm-up rule: NaN until full)

#: The only strikes columns the estimators touch — partition reads use this
#: subset so SPY-sized months stay cheap.
STRIKES_READ_COLUMNS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "expir_date",
    "option_type",
    "delta",
    "mid_iv",
)

#: Output column order == the published parquet column order.
OUT_COLUMNS: tuple[str, ...] = (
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
)

_OUT_ARROW_SCHEMA = pa.schema(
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
    ]
)


class DerivationVersionError(RuntimeError):
    """An existing partition's bytes differ and no version bump authorises it (R3')."""


class LocalOnlyDoctrineError(RuntimeError):
    """The derivation job attempted an S3 data read (input is the LOCAL mirror only)."""


class LocalOnlyClient:
    """S3 client wrapper enforcing the ingress doctrine in code.

    The derivation job's ONLY legal ``get_object`` is the single-writer
    read-modify-write of its own coverage manifest. Any other GET — a strikes
    partition, a zip, anything — raises :class:`LocalOnlyDoctrineError`
    instead of touching the wire.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def get_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        if Key != IV_SURFACE_MANIFEST_KEY:
            raise LocalOnlyDoctrineError(
                f"get_object({Key!r}) refused — the iv_surface derivation reads the LOCAL "
                f"strikes mirror only (LOCK-048 am-001 A1); the sole legal GET is the "
                f"coverage manifest {IV_SURFACE_MANIFEST_KEY!r}."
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
# Estimators (C-0 pins)
# --------------------------------------------------------------------------


def _interp_iv_at_delta(delta: np.ndarray, iv: np.ndarray, target: float) -> float:
    """``mid_iv`` linearly interpolated at ``target`` delta (C-0 bracket rule).

    Bracket = the closest rows at or above / at or below the target; ties on
    an identical delta average their IVs (deterministic). No bracket -> the
    nearest-|delta - target| row iff within :data:`NEAREST_DELTA_TOL`, else NaN.
    """
    m = np.isfinite(delta) & np.isfinite(iv)
    if not m.any():
        return float("nan")
    d, v = delta[m], iv[m]
    lo_mask, hi_mask = d <= target, d >= target
    if lo_mask.any() and hi_mask.any():
        d_lo = float(d[lo_mask].max())
        d_hi = float(d[hi_mask].min())
        v_lo = float(v[d == d_lo].mean())
        if d_hi == d_lo:
            return v_lo
        v_hi = float(v[d == d_hi].mean())
        w = (target - d_lo) / (d_hi - d_lo)
        return v_lo + w * (v_hi - v_lo)
    d_near = float(d[np.abs(d - target).argmin()])
    if abs(d_near - target) > NEAREST_DELTA_TOL:
        return float("nan")
    return float(v[d == d_near].mean())


@dataclass(frozen=True)
class _ExpiryFit:
    """Per-(trade_date, expir_date) estimator outputs."""

    dte: int
    atm_iv: float
    n_support: int
    skew25: float  # putIV(-0.25) - callIV(+0.25); NaN if either side lacks support


def _fit_expiry(group: pd.DataFrame, trade_date: dt.date, expir_date: dt.date) -> _ExpiryFit:
    calls = group[group["option_type"] == "C"]
    puts = group[group["option_type"] == "P"]
    c_delta = calls["delta"].to_numpy(dtype=float)
    c_iv = calls["mid_iv"].to_numpy(dtype=float)
    p_delta = puts["delta"].to_numpy(dtype=float)
    p_iv = puts["mid_iv"].to_numpy(dtype=float)

    atm_iv = _interp_iv_at_delta(c_delta, c_iv, ATM_DELTA)
    support_mask = (
        np.isfinite(c_delta)
        & np.isfinite(c_iv)
        & (c_delta >= SUPPORT_DELTA_LO)
        & (c_delta <= SUPPORT_DELTA_HI)
    )
    call25 = _interp_iv_at_delta(c_delta, c_iv, SKEW_CALL_DELTA)
    put25 = _interp_iv_at_delta(p_delta, p_iv, SKEW_PUT_DELTA)
    return _ExpiryFit(
        dte=(expir_date - trade_date).days,
        atm_iv=atm_iv,
        n_support=int(support_mask.sum()),
        skew25=put25 - call25,
    )


def _node(fits: Sequence[_ExpiryFit], target: int) -> tuple[float, list[_ExpiryFit]]:
    """Constant-maturity IV at ``target`` dte + the expiries used (0, 1 or 2)."""
    cands = [f for f in fits if f.dte >= MIN_BRACKET_DTE and math.isfinite(f.atm_iv)]
    lo = max((f for f in cands if f.dte <= target), key=lambda f: f.dte, default=None)
    hi = min((f for f in cands if f.dte >= target), key=lambda f: f.dte, default=None)
    if lo is not None and hi is not None:
        if lo.dte == hi.dte:
            return lo.atm_iv, [lo]
        tv_lo = lo.atm_iv**2 * lo.dte
        tv_hi = hi.atm_iv**2 * hi.dte
        w = (target - lo.dte) / (hi.dte - lo.dte)
        return math.sqrt((tv_lo + w * (tv_hi - tv_lo)) / target), [lo, hi]
    flat = [f for f in cands if target - FLAT_WINDOW_BELOW <= f.dte <= target + FLAT_WINDOW_ABOVE]
    if flat:
        pick = min(flat, key=lambda f: (abs(f.dte - target), f.dte))
        return pick.atm_iv, [pick]
    return float("nan"), []


def _skew_at_node(used: Sequence[_ExpiryFit], target: int) -> float:
    """Combine per-expiry 25-delta skews across the node bracket (sqrt-time weights)."""
    if not used or any(not math.isfinite(f.skew25) for f in used):
        return float("nan")
    if len(used) == 1:
        return used[0].skew25
    lo, hi = used
    w_hi = (math.sqrt(target) - math.sqrt(lo.dte)) / (math.sqrt(hi.dte) - math.sqrt(lo.dte))
    return (1.0 - w_hi) * lo.skew25 + w_hi * hi.skew25


def _derive_day(fits: Sequence[_ExpiryFit]) -> dict[str, float | int]:
    out: dict[str, float | int] = {}
    for tenor in TARGET_TENORS:
        iv, used = _node(fits, tenor)
        out[f"atm_iv_{tenor}d"] = iv
        if tenor == 30:
            out["skew_30d"] = _skew_at_node(used, tenor)
            out["n_expiries_used_30d"] = len(used)
            out["atm_support_30d"] = min((f.n_support for f in used), default=0)
    out["term_slope_30_90"] = out["atm_iv_90d"] - out["atm_iv_30d"]  # NaN-propagating
    return out


def derive_month_frame(strikes: pd.DataFrame) -> pd.DataFrame:
    """One ticker-month ``strikes`` partition -> per-trade_date surface rows.

    ``iv_pctile_1y`` is NOT computed here — it needs cross-month trailing
    state; see :func:`attach_iv_pctile`. Rows come out chronologically sorted,
    one per distinct ``trade_date`` in the input (all-NaN value rows are kept:
    "the chain had no derivable surface that day" is coverage information).
    """
    tickers = strikes["ticker"].unique()
    if len(tickers) != 1:
        raise ValueError(f"expected a single-ticker strikes partition, got {sorted(tickers)}")
    ticker = str(tickers[0])

    per_day: dict[str, list[_ExpiryFit]] = {}
    for (td, ed), group in strikes.groupby(["trade_date", "expir_date"], sort=True):
        fit = _fit_expiry(group, dt.date.fromisoformat(str(td)), dt.date.fromisoformat(str(ed)))
        per_day.setdefault(str(td), []).append(fit)

    rows = [
        {"trade_date": td, "ticker": ticker, **_derive_day(per_day[td])} for td in sorted(per_day)
    ]
    frame = pd.DataFrame(rows)
    frame["iv_pctile_1y"] = float("nan")
    frame = frame[list(OUT_COLUMNS)]
    frame["n_expiries_used_30d"] = frame["n_expiries_used_30d"].astype("int64")
    frame["atm_support_30d"] = frame["atm_support_30d"].astype("int64")
    return frame.reset_index(drop=True)


# --------------------------------------------------------------------------
# iv_pctile_1y — trailing-observation percentile with cross-month state
# --------------------------------------------------------------------------


@dataclass
class PercentileState:
    """Trailing non-NaN ``atm_iv_30d`` observations for one ticker.

    Holds at most ``PCTILE_WINDOW - 1`` prior values so that
    ``prior + today == PCTILE_WINDOW``. The warm-up rule is enforced here:
    fewer than 252 observations (today included) -> NaN, never a degenerate
    small-window percentile.
    """

    values: list[float] = field(default_factory=list)

    def update(self, atm_iv_30d: float) -> float:
        """Consume one observation; return its percentile rank (0-100) or NaN."""
        if not math.isfinite(atm_iv_30d):
            return float("nan")
        window = [*self.values, atm_iv_30d]
        if len(window) < PCTILE_WINDOW:
            pctile = float("nan")
        else:
            arr = np.asarray(window)
            less = int((arr < atm_iv_30d).sum())
            equal = int((arr == atm_iv_30d).sum())  # includes today; average-rank ties
            pctile = (less + (equal + 1) / 2.0) / PCTILE_WINDOW * 100.0
        self.values.append(atm_iv_30d)
        if len(self.values) > PCTILE_WINDOW - 1:
            del self.values[: len(self.values) - (PCTILE_WINDOW - 1)]
        return pctile


def attach_iv_pctile(frame: pd.DataFrame, state: PercentileState) -> pd.DataFrame:
    """Fill ``iv_pctile_1y`` in chronological order, mutating ``state``."""
    frame = frame.sort_values("trade_date", kind="mergesort").reset_index(drop=True)
    frame["iv_pctile_1y"] = [state.update(x) for x in frame["atm_iv_30d"].astype(float)]
    return frame


def month_table(frame: pd.DataFrame) -> pa.Table:
    """Published-partition arrow table (pinned physical types)."""
    return pa.Table.from_pandas(
        frame[list(OUT_COLUMNS)], schema=_OUT_ARROW_SCHEMA, preserve_index=False
    )


# --------------------------------------------------------------------------
# Done records (sidecar-only resume)
# --------------------------------------------------------------------------


@dataclass
class TickerDoneRecord:
    """Per-ticker progress record under the staging dir; the ONLY resume signal.

    A ticker is skipped on resume iff ``complete`` AND the window AND the
    derivation version match. Anything else re-derives the ticker from its
    first month (the percentile trailing state is only valid when built
    chronologically from the start); already-published months republish
    byte-identically and are skipped by the ETag guard.
    """

    ticker: str
    derivation_version: int
    start_month: str  # "YYYY-MM"
    end_month: str
    months: dict[str, dict[str, int]] = field(default_factory=dict)  # "YYYY-MM" -> counts
    months_absent: list[str] = field(default_factory=list)
    complete: bool = False

    def to_json(self) -> str:
        return json.dumps(
            {
                "ticker": self.ticker,
                "derivation_version": self.derivation_version,
                "start_month": self.start_month,
                "end_month": self.end_month,
                "months": self.months,
                "months_absent": self.months_absent,
                "complete": self.complete,
            },
            indent=2,
            sort_keys=True,
        )

    @classmethod
    def load(cls, path: Path) -> TickerDoneRecord:
        d = json.loads(path.read_text())
        return cls(
            ticker=d["ticker"],
            derivation_version=int(d["derivation_version"]),
            start_month=d["start_month"],
            end_month=d["end_month"],
            months=d.get("months", {}),
            months_absent=list(d.get("months_absent", [])),
            complete=bool(d.get("complete", False)),
        )

    def save(self, staging_root: Path) -> None:
        staging_root.mkdir(parents=True, exist_ok=True)
        path = staging_root / f"{self.ticker}.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(self.to_json())
        os.replace(tmp, path)


# --------------------------------------------------------------------------
# Publish (R3' version guard) + coverage manifest
# --------------------------------------------------------------------------


def _is_missing_key_error(exc: Exception) -> bool:
    code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
    return code in ("NoSuchKey", "404", "NotFound")


def load_recorded_versions(
    client: Any, *, bucket: str, budget: S3Budget
) -> dict[tuple[str, int, int], int]:
    """(ticker, yyyy, mm) -> derivation_version from the coverage manifest (absent -> {})."""
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=IV_SURFACE_MANIFEST_KEY)["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
    except Exception as exc:
        if _is_missing_key_error(exc):
            return {}
        raise
    df = pd.read_parquet(io.BytesIO(body))
    if "derivation_version" not in df.columns:
        df["derivation_version"] = 1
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
    table_fn: Callable[[pd.DataFrame], pa.Table] = month_table,
    rv_lock: threading.Lock | None = None,
) -> str:
    """Publish one iv_surface MonthPartition under the R3' guard.

    Returns ``"published"`` or ``"byte_identical"``. Raises
    :class:`DerivationVersionError` when the S3 object exists with different
    bytes and ``derivation_version`` does not exceed the recorded version —
    a silent re-derivation is never allowed.

    ``table_fn`` is the frame->arrow seam (default: the v1 :func:`month_table`;
    the schema-v2 derivation passes ``iv_surface_v2.month_table_v2``) — the
    version-guard mechanics are identical for both schemas.

    ``rv_lock`` (the uf parallel-publish mechanism, commit 9bc874a): under a
    ``publish_workers`` fan-out, ONLY the ``recorded_versions`` dict touches
    are locked — never the head/put S3 calls (that would re-serialize exactly
    what the fan-out parallelizes). Correctness of releasing the lock between
    the read and the final write rests on proven key disjointness: ``key3`` is
    always the calling worker's own de-duplicated ticker (roster is
    uppercased+unique), so no other worker ever touches this key. ``None``
    (every serial caller) keeps today's unlocked behavior byte-identically.
    """
    table = table_fn(frame)
    sink = io.BytesIO()
    pq.write_table(table, sink)
    blob = sink.getvalue()
    manifest = build_manifest(
        source="iv_surface",
        ticker=partition.ticker,
        year=partition.year,
        month=partition.month,
        df=frame,
        parquet_bytes=blob,
    )
    data_key = partition.s3_key(prefix_base)
    key3 = (partition.ticker, partition.year, partition.month)
    lock = rv_lock if rv_lock is not None else nullcontext()
    with lock:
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
        # put_object writes always carry the plain-MD5 ETag; an
        # unverifiable (multipart) ETag is treated as "differs" — the safe
        # direction under R3'.
        if etag == hashlib.md5(blob).hexdigest():
            status = "byte_identical"
        elif recorded is not None and derivation_version > recorded:
            logger.warning(
                "iv_surface: RE-DERIVING %s v%d -> v%d (bytes differ; explicit "
                "version bump authorises the overwrite)",
                data_key,
                recorded,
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
    with lock:
        recorded_versions[key3] = derivation_version
    return status


def merge_universe_manifest(
    client: Any, *, bucket: str, budget: S3Budget, staging_root: Path
) -> int:
    """Merge every done-record's coverage rows into the iv_surface manifest.

    Single-writer read-modify-write (the strikes universe-manifest pattern):
    the GET/PUT pair is atomic per S3 object semantics, and this job is the
    dataset's only writer (LOCK-048 am-001 A3.4). Returns the merged row count.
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
                }
            )
    columns = ["ticker", "yyyy", "mm", "n_days", "n_rows", "derivation_version"]
    new = pd.DataFrame(rows, columns=columns)
    try:
        budget.charge(requests=1)
        body = client.get_object(Bucket=bucket, Key=IV_SURFACE_MANIFEST_KEY)["Body"].read()
        budget.charge(requests=0, nbytes=len(body))
        existing = pd.read_parquet(io.BytesIO(body))
        if "derivation_version" not in existing.columns:
            existing["derivation_version"] = 1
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
    client.put_object(Bucket=bucket, Key=IV_SURFACE_MANIFEST_KEY, Body=blob)
    return len(merged)


# --------------------------------------------------------------------------
# Ticker / run drivers
# --------------------------------------------------------------------------


def discover_local_strikes_tickers(lake_cache: Path) -> list[str]:
    """Every ticker with a local strikes mirror directory (sorted)."""
    root = lake_cache / "historical"
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if (p / "strikes").is_dir())


def run_ticker(
    ticker: str,
    months: Sequence[tuple[int, int]],
    *,
    lake_cache: Path,
    staging_root: Path,
    budget: S3Budget,
    client: Any,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    derivation_version: int = 1,
    recorded_versions: dict[tuple[str, int, int], int],
    local_mirror: Path | None = None,
) -> tuple[TickerDoneRecord, dict[str, int]]:
    """Derive + publish one ticker's months CHRONOLOGICALLY (percentile state).

    ``months`` must be ascending. Absent local ticker-months are SKIPPED and
    counted — never fetched (ingress doctrine). Returns the done record and a
    stats dict (``published`` / ``byte_identical`` / ``absent`` / ``skipped_done``).
    """
    if list(months) != sorted(months):
        raise ValueError("months must be chronological — iv_pctile_1y carries trailing state")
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
            logger.info(
                "iv_surface: %s already complete for %s..%s — skip", ticker, start_month, end_month
            )
            return prior, {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 1}
        # Incomplete or re-parameterised: re-derive from scratch, but remember
        # what the crashed/previous run already published so the R3' guard
        # applies even before the coverage manifest was merged.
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
    state = PercentileState()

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

        strikes = pd.read_parquet(strikes_path, columns=list(STRIKES_READ_COLUMNS))
        if strikes.empty:
            stats["absent"] += 1
            record.months_absent.append(month_str)
            continue
        frame = attach_iv_pctile(derive_month_frame(strikes), state)
        validate_dataframe(frame, "iv_surface")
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
        )
        stats[status] += 1
        record.months[month_str] = {
            "n_days": int(frame["trade_date"].nunique()),
            "n_rows": len(frame),
        }
        record.save(staging_root)

    record.complete = True
    record.save(staging_root)
    return record, stats


def run_derivation(
    months: Sequence[tuple[int, int]],
    *,
    tickers: Sequence[str] | None,
    lake_cache: Path,
    staging_root: Path,
    budget: S3Budget,
    derivation_version: int = 1,
    client_factory: Callable[[], Any] | None = None,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    local_mirror: Path | None = None,
    merge_every: int = 500,
) -> dict[str, int]:
    """Derive + publish iv_surface for every (ticker, month) with a local strikes mirror.

    Tickers process one at a time, months chronologically. The coverage
    manifest merges every ``merge_every`` completed tickers and once at the
    end (each merge is one GET + one PUT of the whole manifest — the
    single-writer pattern kept cheap).
    """
    client = LocalOnlyClient((client_factory or _default_client_factory)())
    recorded_versions = load_recorded_versions(client, bucket=bucket, budget=budget)
    roster = (
        sorted({t.strip().upper() for t in tickers})
        if tickers is not None
        else discover_local_strikes_tickers(lake_cache)
    )
    logger.info(
        "iv_surface: deriving %d tickers x %d months (v%d) from local mirror %s",
        len(roster),
        len(months),
        derivation_version,
        lake_cache,
    )
    totals = {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 0, "tickers": 0}
    since_merge = 0
    for ticker in roster:
        _, stats = run_ticker(
            ticker,
            months,
            lake_cache=lake_cache,
            staging_root=staging_root,
            budget=budget,
            client=client,
            bucket=bucket,
            prefix_base=prefix_base,
            derivation_version=derivation_version,
            recorded_versions=recorded_versions,
            local_mirror=local_mirror,
        )
        for k, v in stats.items():
            totals[k] += v
        totals["tickers"] += 1
        since_merge += 1
        if since_merge >= merge_every:
            merge_universe_manifest(client, bucket=bucket, budget=budget, staging_root=staging_root)
            since_merge = 0
        if totals["tickers"] % 100 == 0:
            logger.info(
                "iv_surface: %d/%d tickers done [budget %s]",
                totals["tickers"],
                len(roster),
                budget.snapshot(),
            )
    n_manifest = merge_universe_manifest(
        client, bucket=bucket, budget=budget, staging_root=staging_root
    )
    totals["manifest_rows"] = n_manifest
    logger.info("iv_surface: run complete %s [budget %s]", totals, budget.snapshot())
    return totals
