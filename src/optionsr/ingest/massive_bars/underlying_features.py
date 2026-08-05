"""Bars-derived ``underlying_features`` lake dataset (LOCK-048 amendment 002, A1b).

Derives per-(ticker, trade_date) underlying-return features from the LOCAL
Massive bars mirror (substrate 2016-07+) and publishes them as MonthPartitions
in the research lake's MonthPartition store::

    historical/{ticker}/underlying_features/yyyy=YYYY/mm=MM/
        {ticker}_underlying_features_{YYYY-MM}.parquet

Pinned estimators (B2-0 — the spec, ratified in LOCK-048 am-002 A1b; formula
changes after the first partition write require a further amendment):

* **Return basis** — split- AND dividend-back-adjusted close-to-close simple
  returns, using the canonical read-time adjustment conventions of
  :mod:`optionsr.data.massive_bars_lake` (the research loader) applied to the
  RAW local bars. The factor is SPY's adjusted return series. Per-column
  computations pair the ticker with SPY by ``trade_date`` (both finite); a
  missing-SPY day contributes nothing and is skipped, never interpolated.
* **idio_vol_21d** (ROLE alpha_candidate — the ANCHOR family, Cao & Han JFE
  2013): at each date ``t``, OLS of the ticker's return on SPY's over the
  trailing 252 paired observations (``min_periods=126``); the residual
  standard deviation (ddof=1) over the trailing 21 paired observations
  (``min_periods=15``) using the date-``t`` ``(alpha, beta)``. DAILY-return
  units (not annualized — cross-sectional ranks are scale-invariant). NaN when
  the window's SPY variance is 0.
* **correl_spy_252d** (ROLE programme input + conditioner — NEVER a standalone
  alpha trial, LOCK-048 am-002 cond. 3): Pearson correlation over the trailing
  252 paired observations (``min_periods=126``).
* **ret_21d** (ROLE alpha_candidate input — ONE family with
  ``dollar_vol_pctile_21d``): ``adj_close(t) / adj_close(t - 21 obs) - 1``
  over the ticker's own consecutive observations; NaN until 22 exist.
* **dollar_vol_pctile_21d** (same single family — the DISCLOSED turnover proxy
  until shares outstanding arrive with the A2 security master): dollar volume
  := RAW close x RAW volume (the contemporaneous print; split-invariant);
  trailing 21-observation mean (``min_periods=15``); then per ``trade_date``
  the cross-sectional average-rank percentile (``rank / n * 100``, in
  (0, 100]) among the run roster's finite values. Cross-sectionally
  ROSTER-DEPENDENT by construction: publishing against a different roster
  changes bytes and therefore REQUIRES a ``derivation_version`` bump (R3').

Realized-vol family (B2-1 pins — ``{20, 60}`` added in derivation_version 2
under **LOCK-048 amendment 004**; ``{5, 10}`` added in derivation_version 3 as
the am-004-anticipated authorized-on-request extension, the window lengths
being the PREREGISTERED trigger columns of ``GEN-hv5-overshoot-vrp`` and
``GEN-rv10spike-dipbuy-cdv-01`` in
``optionsr_logs/research/generated_edges.json``). All are annualized by
``sqrt(252)`` and computed from the SAME split-and-dividend-adjusted OHLC
(``_adjust_one_ticker``), so the within-day terms are back-adjustment-invariant
and the overnight/close-to-close terms are dividend-neutral (an ex-date is not a
fake gap). Each requires the FULL window (``min_periods = N``) — a partial
window publishes honest NaN, never a spuriously-small vol (contrast ORATS, which
returns 0 for short listings):

* **hv_Nd (N in HV_WINDOWS)** — close-to-close: ``sqrt(252)`` times the ddof=1
  sample standard deviation of ``ln(C_t / C_{t-1})`` over the trailing N
  *returns* (needs N+1 closes). This is the ORATS ``clsHv{N}d`` convention
  (total-return, log, demeaned) and is the alias-canonical realized-vol column
  for its window (``hvs.hv_{N}d`` folds here; see ``column_aliases``). ROLE
  alpha_candidate — the vol-regime campaigns (``GEN-hvregime-*``,
  ``GEN-defvol-*``, and on materialization the re-keyed ``GEN-hv5-*`` /
  ``GEN-rv10spike-*``) trigger on it.
* **hv_Nd_yz** — Yang-Zhang (2000): ``sqrt(252 * (sigma_o^2 +
  k*sigma_c^2 + (1-k)*sigma_rs^2))`` with overnight ``o_t = ln(O_t/C_{t-1})``,
  open-close ``c_t = ln(C_t/O_t)`` (both ddof=1 sample variances over N),
  Rogers-Satchell ``rs_t = ln(H_t/C_t)ln(H_t/O_t)+ln(L_t/C_t)ln(L_t/O_t)`` (mean
  over N), and ``k = 0.34/(1.34+(N+1)/(N-1))``. Handles overnight gaps + drift
  and is ~5-7x more efficient than close-to-close (Molnár 2012) — the errors-in-
  variables fix the Fable-5 audit (R4) requested.
* **hv_Nd_gk** — Garman-Klass: ``sqrt(252 * mean_N(0.5*ln(H/L)^2 -
  (2 ln2 - 1)*ln(C/O)^2))`` (per-day variance averaged over N *bars*; finite one
  row earlier than cc/YZ because it needs no prior close). A range-based
  cross-check on YZ.

  ``hv_*_yz`` and ``hv_*_gk`` are declared ALIASES of the ``hv_{N}d`` canonical
  in ``column_aliases`` — three estimators of ONE realized-vol estimand, so a
  campaign occupies one family regardless of which it triggers on (LOCK-035
  dedup; no multiplicity inflation).

Point-in-time honesty: every window is trailing-only and ends at ``t``; the
SPY regression sees only data <= ``t``. Consumption basis: EOD-derived ->
t+1 entry (R9). Warm-up boundaries (recorded in ``config/data_coverage.yaml``):
correl/idio NaN until >= 126 paired observations; idio additionally needs
>= 15 pairs among the trailing 21; ret_21d NaN until 22 observations;
dollar_vol_pctile_21d NaN until 15 observations.

Computation always anchors at the SUBSTRATE FLOOR (the ticker's first local
bar), regardless of the publish window — so any month's bytes are independent
of which months a given run publishes (byte-stability across top-up runs; the
roster is the only cross-run degree of freedom, and it is version-guarded).

Job rails (mirroring :mod:`optionsr.ingest.orats.iv_surface`):

* **Local-only input (binding ingress doctrine, LOCK-048 am-002 cond. 2):**
  the derivation reads the LOCAL bars mirror ONLY (zero data GETs — vendor or
  otherwise). :class:`LocalOnlyClient` enforces this in code: the ONLY
  ``get_object`` the job may issue is the single-writer read-modify-write of
  its own coverage manifest (:data:`UNDERLYING_FEATURES_MANIFEST_KEY`).
  Missing corporate-action tables or a missing SPY series are HARD errors —
  silently-unadjusted returns would poison every column across every split.
* **R3 atomic immutable writes + R3' versioned re-derivation:** local writes
  are tmp + ``os.replace``; S3 PUTs are atomic. An existing S3 partition is
  NEVER silently overwritten with different bytes — that requires an explicit
  ``derivation_version`` bump above the manifest's recorded version, else
  :class:`DerivationVersionError` halts the run. Byte-identical republish is
  skipped (idempotent crash-resume).
* **R4 budget:** every S3 call is charged against an
  :class:`optionsr.lib.s3_budget.S3Budget` BEFORE it is issued, and
  :func:`run_derivation` refuses any budget above the LOCK-048 am-002
  Condition-2 ceilings (:data:`MAX_BUDGET_REQUESTS` /
  :data:`MAX_BUDGET_UPLOAD_BYTES`) — the cap is code, not convention.
* **Sidecar-only resume:** a per-ticker done-record JSON under the staging dir
  is the ONLY resume signal. A completed (ticker, window, version) skips its
  publishes; features are recomputed for the FULL roster regardless (the
  cross-sectional percentile needs every name), and the byte-identity guard
  makes any republish idempotent.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import logging
import os
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from optionsr.data.massive_bars_lake import (
    # The CANONICAL corporate-action adjustment (splits + dividends) — imported
    # from the research read path so writer and reader can never drift. These
    # are module-private there by convention; this writer is the one chartered
    # consumer outside that module (LOCK-048 am-002 A1b).
    _adjust_one_ticker,
    _dividends_for,
    _splits_for,
    load_raw_bars,
)
from optionsr.ingest.massive_bars.paths import LAKE_FLOOR, corpactions_relkey
from optionsr.ingest.orats.manifest import build_manifest
from optionsr.ingest.orats.paths import CANONICAL_BUCKET, MonthPartition
from optionsr.ingest.orats.schemas import validate_dataframe
from optionsr.lib.s3_budget import S3Budget

__all__ = [
    "CORREL_MIN_PERIODS",
    "CORREL_WINDOW",
    "DV_MIN_PERIODS",
    "DV_WINDOW",
    "FACTOR_TICKER",
    "HV_COLUMNS",
    "HV_WINDOWS",
    "MAX_BUDGET_REQUESTS",
    "MAX_BUDGET_UPLOAD_BYTES",
    "MIN_DERIVATION_VERSION",
    "OUT_COLUMNS",
    "TRADING_DAYS_PER_YEAR",
    "REG_MIN_PERIODS",
    "REG_WINDOW",
    "RESID_MIN_PERIODS",
    "RESID_WINDOW",
    "RET_WINDOW",
    "UNDERLYING_FEATURES_MANIFEST_KEY",
    "BudgetCeilingError",
    "DerivationVersionError",
    "FactorSelfConsistencyError",
    "LocalInputMissingError",
    "LocalOnlyClient",
    "LocalOnlyDoctrineError",
    "TickerDoneRecord",
    "attach_dollar_vol_pctile",
    "compute_ticker_features",
    "discover_local_bars_tickers",
    "load_recorded_versions",
    "merge_universe_manifest",
    "month_table",
    "run_derivation",
]

logger = logging.getLogger("optionsr.ingest.massive_bars.underlying_features")

#: Coverage manifest for the derived dataset — one row per published
#: (ticker, yyyy, mm) with its ``derivation_version`` (R3' record). Lives under
#: the lake's top-level ``_manifests/`` prefix (the bars-lake convention,
#: LOCK-045 §4.1) — NOT under ``orats/`` (the substrate is the bars lake).
UNDERLYING_FEATURES_MANIFEST_KEY = "_manifests/underlying_features_universe.parquet"

#: The one-factor market proxy (LOCK-048 am-002 A1b: "vs SPY").
FACTOR_TICKER = "SPY"

#: B2-0 pinned window constants (do not tune without a LOCK amendment).
REG_WINDOW = 252  # trailing paired observations for the one-factor OLS
REG_MIN_PERIODS = 126  # A1b pin: min_periods=126
RESID_WINDOW = 21  # residual-std window (the "21d" in idio_vol_21d)
RESID_MIN_PERIODS = 15  # mirrors the rv_21d min_periods=15 pin (am-002 A1 #3)
CORREL_WINDOW = 252
CORREL_MIN_PERIODS = 126
RET_WINDOW = 21  # ret_21d lookback, in the ticker's own observations
DV_WINDOW = 21  # trailing mean dollar-volume window
DV_MIN_PERIODS = 15

#: Realized-vol windows (trading days), B2-1 pin (LOCK-048 am-004). {20, 60}
#: shipped in derivation_version 2; {5, 10} are the am-004-anticipated
#: authorized-on-request extension (same estimators) added in
#: derivation_version 3 — the window lengths are NOT chosen here, they are the
#: PREREGISTERED trigger columns of GEN-hv5-overshoot-vrp (hvs.hv_5d) and
#: GEN-rv10spike-dipbuy-cdv-01 (hvs.hv_10d) in
#: optionsr_logs/research/generated_edges.json (LOCK-040 D6.1 provenance).
#: 5/10 are APPENDED after 20/60 so the v2 physical column prefix is preserved
#: (the am-004 append precedent). Each hv_Nd* column requires the FULL window
#: (min_periods=N).
HV_WINDOWS: tuple[int, ...] = (20, 60, 5, 10)

#: Annualization basis for every realized-vol column (close-to-close + range).
TRADING_DAYS_PER_YEAR: int = 252

#: The realized-vol columns, grouped by window: "" close-to-close (ORATS clsHv
#: parity, alias-canonical), "_yz" Yang-Zhang, "_gk" Garman-Klass. Generated so
#: the estimator, the arrow schema, and OUT_COLUMNS can never drift.
HV_COLUMNS: tuple[str, ...] = tuple(
    f"hv_{n}d{suffix}" for n in HV_WINDOWS for suffix in ("", "_yz", "_gk")
)

#: The hv_5d/hv_10d extension of the am-004 realized-vol family is
#: derivation_version >= 3 BY DEFINITION: v2 partitions predate these two
#: windows (and v1 predates the family entirely), so this code can never
#: honestly stamp its output as v2 or lower. :func:`run_derivation` refuses a
#: lower version — the same "never conflate schema generations" logic that
#: pinned the am-004 floor at 2.
MIN_DERIVATION_VERSION: int = 3

#: LOCK-048 am-003 A1 ceilings — HARD code-enforced maxima for any run of
#: this job: 4M S3 requests / 15 GB up (revised from am-002's 100k/10GB after
#: the 2026-07-17 R4 HALT measured ~94 partition PUTs/ticker on the full
#: roster). :func:`run_derivation` refuses a larger budget outright.
MAX_BUDGET_REQUESTS = 4_000_000
MAX_BUDGET_UPLOAD_BYTES = 15 * 10**9

#: The bars-lake floor (Massive GET-entitlement, recon 2026-06-17; imported from
#: the writer's path module so the pin can never drift): computation always
#: loads from here so published bytes never depend on the publish window.
_SUBSTRATE_FLOOR = LAKE_FLOOR

#: Output column order == the published parquet column order. The realized-vol
#: columns are appended (derivation_version 2, LOCK-048 am-004) so the pre-am-004
#: prefix ordering is preserved; the hv_{5,10}d trios append after the 20/60
#: trios (derivation_version 3) so the v2 prefix ordering is preserved in turn.
OUT_COLUMNS: tuple[str, ...] = (
    "trade_date",
    "ticker",
    "idio_vol_21d",
    "correl_spy_252d",
    "ret_21d",
    "dollar_vol_pctile_21d",
    "volume",
    *HV_COLUMNS,
)

#: Intermediate column carried between pass 1 and pass 2, never published.
_DV_MEAN_COL = "dv_mean_21d"

_OUT_ARROW_SCHEMA = pa.schema(
    [
        ("trade_date", pa.string()),
        ("ticker", pa.string()),
        ("idio_vol_21d", pa.float64()),
        ("correl_spy_252d", pa.float64()),
        ("ret_21d", pa.float64()),
        ("dollar_vol_pctile_21d", pa.float64()),
        ("volume", pa.float64()),
        *((col, pa.float64()) for col in HV_COLUMNS),
    ]
)


class DerivationVersionError(RuntimeError):
    """An existing partition's bytes differ and no version bump authorises it (R3')."""


class LocalOnlyDoctrineError(RuntimeError):
    """The derivation job attempted an S3 data read (input is the LOCAL mirror only)."""


class LocalInputMissingError(RuntimeError):
    """A required LOCAL input (SPY bars, corp-action tables) is absent — HALT.

    Fail-loud by doctrine: proceeding without the corporate-action tables would
    silently publish split-poisoned returns; proceeding without SPY would
    publish all-NaN factor columns as if they were honest warm-up.
    """


class FactorSelfConsistencyError(RuntimeError):
    """The factor ticker's own row failed the structural self-check (pre-publish)."""


class BudgetCeilingError(RuntimeError):
    """A run was configured above the LOCK-048 am-002 Condition-2 ceilings."""


class LocalOnlyClient:
    """S3 client wrapper enforcing the ingress doctrine in code.

    The derivation job's ONLY legal ``get_object`` is the single-writer
    read-modify-write of its own coverage manifest. Any other GET — a bars
    partition, a corp-actions table, anything — raises
    :class:`LocalOnlyDoctrineError` instead of touching the wire.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def get_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        if Key != UNDERLYING_FEATURES_MANIFEST_KEY:
            raise LocalOnlyDoctrineError(
                f"get_object({Key!r}) refused — the underlying_features derivation reads "
                f"the LOCAL bars mirror only (LOCK-048 am-002 cond. 2); the sole legal GET "
                f"is the coverage manifest {UNDERLYING_FEATURES_MANIFEST_KEY!r}."
            )
        return self._inner.get_object(Bucket=Bucket, Key=Key, **kw)

    def head_object(self, *, Bucket: str, Key: str, **kw: Any) -> Any:  # noqa: N803
        return self._inner.head_object(Bucket=Bucket, Key=Key, **kw)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, **kw: Any) -> Any:  # noqa: N803
        return self._inner.put_object(Bucket=Bucket, Key=Key, Body=Body, **kw)


def _default_client_factory(*, max_pool_connections: int = 10) -> Any:  # pragma: no cover - network
    # A DEDICATED derivation client (NOT the process-wide ``_orats_base``
    # singleton, which carries no botocore Config -> pool 10). At >10 publish
    # workers urllib3's default pool would open-and-discard a fresh TLS
    # connection per overflow request, silently ~40% slower and log-flooding —
    # a pure efficiency leak that destroys the speedup, not a correctness bug.
    # ``standard`` retries add a client-shared retry-quota token bucket that
    # prevents a synchronized retry storm across N threads (``legacy`` cannot);
    # ``adaptive`` is rejected — its client-side rate limiter makes throughput
    # nondeterministic under a hash-pinned rail. Retries are transparent and do
    # not alter output bytes, so the serial (workers=1) path stays byte-identical.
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


def _refusing_bars_client_factory() -> Any:
    """Injected into the bars reader so a non-``file://`` read can never happen."""
    raise LocalOnlyDoctrineError(
        "the underlying_features derivation reads the LOCAL bars mirror only — "
        "an S3 bars client must never be constructed (LOCK-048 am-002 cond. 2)."
    )


# --------------------------------------------------------------------------
# Local bars input (fail-loud) + canonical adjustment
# --------------------------------------------------------------------------


def discover_local_bars_tickers(bars_root: Path) -> list[str]:
    """Every ticker with a local by-ticker bars mirror directory (sorted)."""
    root = bars_root / "massive-stocks" / "by-ticker"
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir())


def _load_corpactions(bars_root: Path) -> tuple[dict[str, list], dict[str, list]]:
    """Load the LOCAL splits/dividends reference tables (HARD error if absent)."""
    tables: dict[str, pd.DataFrame] = {}
    for kind in ("splits", "dividends"):
        path = bars_root / corpactions_relkey(kind)
        if not path.is_file():
            raise LocalInputMissingError(
                f"local corp-actions table missing: {path} — the operator must mirror "
                f"massive-stocks/corpactions/{kind}.parquet locally before deriving "
                f"underlying_features (unadjusted returns would be split-poisoned; "
                f"fail-loud, never silent)."
            )
        tables[kind] = pd.read_parquet(path)
    return _splits_for(tables["splits"]), _dividends_for(tables["dividends"])


def _load_ticker_series(
    ticker: str,
    *,
    bars_root: Path,
    end: dt.date,
    splits: Mapping[str, list],
    dividends: Mapping[str, list],
) -> pd.DataFrame | None:
    """One ticker's per-date inputs: adjusted OHLC + raw dollar volume.

    Loads from the SUBSTRATE FLOOR (never the publish window) so trailing
    state is identical across runs. Returns ``None`` when the ticker has no
    local bars at all. Index: ``trade_date`` (Timestamp); columns
    ``open_adj``, ``high_adj``, ``low_adj``, ``close_adj`` (split-and-dividend
    back-adjusted — the SAME single per-row factor scales all four, so within-day
    ratios are adjustment-invariant and cross-day ratios are corp-action-neutral)
    and ``dollar_vol``. The OHLC feed the realized-vol family (am-004).
    """
    raw = load_raw_bars(
        [ticker],
        start=_SUBSTRATE_FLOOR,
        end=end,
        lake_uri=f"file://{bars_root}",
        cache_dir=None,
        client_factory=_refusing_bars_client_factory,
    )
    if raw.empty:
        return None
    sub = raw.xs(ticker, level="ticker", drop_level=False)
    adj = _adjust_one_ticker(
        sub,
        splits.get(ticker, []),
        dividends.get(ticker, []),
        adjust_splits=True,
        adjust_dividends=True,
    )
    dates = sub.index.get_level_values("trade_date")
    out = pd.DataFrame(
        {
            "open_adj": adj["open"].to_numpy(dtype=float),
            "high_adj": adj["high"].to_numpy(dtype=float),
            "low_adj": adj["low"].to_numpy(dtype=float),
            "close_adj": adj["close"].to_numpy(dtype=float),
            # RAW close x RAW volume — the contemporaneous print (split-invariant).
            "dollar_vol": sub["close"].to_numpy(dtype=float) * sub["volume"].to_numpy(dtype=float),
            # SPLIT-ADJUSTED share volume (continuous through splits — ORATS
            # dailies.volume parity; DF-3(b) am-004 A5). Unlike raw volume this is
            # comparable across a split for an absolute-threshold trigger.
            "volume": adj["volume"].to_numpy(dtype=float),
        },
        index=pd.DatetimeIndex(dates, name="trade_date"),
    )
    return out.sort_index()


# --------------------------------------------------------------------------
# Estimators (B2-0 pins)
# --------------------------------------------------------------------------


def _realized_vol_columns(series: pd.DataFrame) -> dict[str, np.ndarray]:
    """The realized-vol family (B2-1 pin, am-004) from adjusted OHLC.

    Returns one ``float64`` array per name in :data:`HV_COLUMNS`, aligned to
    ``series.index``. Every estimator requires the FULL window (``min_periods=N``)
    and annualizes by ``sqrt(TRADING_DAYS_PER_YEAR)``. Warm-up (and any row with
    a non-positive/NaN price in the window) is honest NaN. See the module
    docstring for the pinned formulas.
    """
    o = series["open_adj"].astype(float)
    h = series["high_adj"].astype(float)
    low = series["low_adj"].astype(float)
    c = series["close_adj"].astype(float)
    prev_c = c.shift(1)

    with np.errstate(divide="ignore", invalid="ignore"):
        u = np.log(c / prev_c)  # close-to-close log return (NaN at row 0)
        onr = np.log(o / prev_c)  # overnight (close-to-open) log return
        oc = np.log(c / o)  # open-to-close log return
        rs = np.log(h / c) * np.log(h / o) + np.log(low / c) * np.log(low / o)  # Rogers-Satchell
        gk = 0.5 * np.log(h / low) ** 2 - (2.0 * np.log(2.0) - 1.0) * oc**2  # Garman-Klass/day

    ann = float(TRADING_DAYS_PER_YEAR)
    out: dict[str, np.ndarray] = {}
    for n in HV_WINDOWS:
        # Close-to-close (ORATS clsHv parity): sqrt(252) * ddof=1 std of log rets.
        cc_std = u.rolling(n, min_periods=n).std(ddof=1)
        out[f"hv_{n}d"] = (np.sqrt(ann) * cc_std).to_numpy(dtype=float)

        # Yang-Zhang: overnight var + k*open-close var + (1-k)*Rogers-Satchell.
        var_o = onr.rolling(n, min_periods=n).var(ddof=1)
        var_c = oc.rolling(n, min_periods=n).var(ddof=1)
        rs_mean = rs.rolling(n, min_periods=n).mean()
        k = 0.34 / (1.34 + (n + 1) / (n - 1))
        var_yz = (var_o + k * var_c + (1.0 - k) * rs_mean).clip(lower=0.0)
        out[f"hv_{n}d_yz"] = np.sqrt(ann * var_yz).to_numpy(dtype=float)

        # Garman-Klass: sqrt(252 * mean per-day variance). Uses only within-day
        # data, so it is finite one row before cc/YZ (no prior close needed).
        gk_mean = gk.rolling(n, min_periods=n).mean().clip(lower=0.0)
        out[f"hv_{n}d_gk"] = np.sqrt(ann * gk_mean).to_numpy(dtype=float)
    return out


def compute_ticker_features(
    ticker: str, series: pd.DataFrame, factor_ret: pd.Series
) -> pd.DataFrame:
    """Per-ticker feature rows (pass 1) — everything except the cross-sectional pctile.

    Args:
        ticker: upper-cased symbol.
        series: index ``trade_date`` (Timestamp, ascending, unique), columns
            ``close_adj`` and ``dollar_vol`` (see :func:`_load_ticker_series`).
        factor_ret: SPY adjusted-return series indexed by ``trade_date``.

    Returns:
        One row per input date: ``trade_date`` (ISO string), ``ticker``, the
        per-ticker columns (idio/correl/ret_21d + the :data:`HV_COLUMNS`
        realized-vol family), ``dollar_vol_pctile_21d`` = NaN placeholder, and
        the intermediate ``dv_mean_21d`` (consumed by
        :func:`attach_dollar_vol_pctile`, never published).
    """
    close_adj = series["close_adj"].astype(float)
    hv_cols = _realized_vol_columns(series)
    ret = close_adj.pct_change(fill_method=None)
    ret_21d = close_adj.pct_change(RET_WINDOW, fill_method=None)
    dv_mean = (
        series["dollar_vol"].astype(float).rolling(DV_WINDOW, min_periods=DV_MIN_PERIODS).mean()
    )

    # --- paired-with-SPY sub-series (missing-SPY days contribute nothing) ---
    joined = pd.DataFrame({"r": ret, "m": factor_ret.reindex(ret.index)}).dropna()
    r, m = joined["r"], joined["m"]

    correl = r.rolling(CORREL_WINDOW, min_periods=CORREL_MIN_PERIODS).corr(m)

    mean_r = r.rolling(REG_WINDOW, min_periods=REG_MIN_PERIODS).mean()
    mean_m = m.rolling(REG_WINDOW, min_periods=REG_MIN_PERIODS).mean()
    cov_rm = r.rolling(REG_WINDOW, min_periods=REG_MIN_PERIODS).cov(m)
    var_m = m.rolling(REG_WINDOW, min_periods=REG_MIN_PERIODS).var()
    with np.errstate(divide="ignore", invalid="ignore"):
        beta = cov_rm / var_m
    beta = beta.where(var_m > 0)  # degenerate factor window -> NaN, never inf
    alpha = mean_r - beta * mean_m

    # Residual std over the trailing RESID_WINDOW pairs under the date-t fit:
    #   e_s = r_s - alpha_t - beta_t * m_s
    # E[e] and E[e^2] over the window expand into five rolling-21 means, so the
    # whole column vectorises (no per-date python loop).
    m1_r = r.rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).mean()
    m1_m = m.rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).mean()
    m2_r = (r * r).rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).mean()
    m2_m = (m * m).rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).mean()
    m_rm = (r * m).rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).mean()
    n21 = r.rolling(RESID_WINDOW, min_periods=RESID_MIN_PERIODS).count()
    mean_e = m1_r - alpha - beta * m1_m
    mean_e2 = (
        m2_r
        - 2.0 * alpha * m1_r
        - 2.0 * beta * m_rm
        + alpha**2
        + 2.0 * alpha * beta * m1_m
        + beta**2 * m2_m
    )
    var_pop = (mean_e2 - mean_e**2).clip(lower=0.0)  # fp guard; exact zero stays zero
    idio = np.sqrt(var_pop * (n21 / (n21 - 1.0)))

    out = pd.DataFrame(
        {
            "trade_date": series.index.strftime("%Y-%m-%d"),
            "ticker": ticker,
            "idio_vol_21d": idio.reindex(series.index).to_numpy(dtype=float),
            "correl_spy_252d": correl.reindex(series.index).to_numpy(dtype=float),
            "ret_21d": ret_21d.to_numpy(dtype=float),
            "dollar_vol_pctile_21d": float("nan"),
            "volume": series["volume"].astype(float).to_numpy(dtype=float),
            **hv_cols,
            _DV_MEAN_COL: dv_mean.to_numpy(dtype=float),
        }
    )
    return out.reset_index(drop=True)


def attach_dollar_vol_pctile(frames: Mapping[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Pass 2 — fill ``dollar_vol_pctile_21d`` cross-sectionally, drop the intermediate.

    For each ``trade_date``, the average-rank percentile (``rank / n * 100``)
    of ``dv_mean_21d`` among ALL roster tickers with a finite value that day.
    NaN inputs stay NaN. The result is roster-dependent by construction — the
    R3' version guard is what makes that safe (see module docstring).
    """
    if not frames:
        return {}
    pool = pd.concat(
        [f[["trade_date", "ticker", _DV_MEAN_COL]] for f in frames.values()],
        ignore_index=True,
    )
    pool = pool[np.isfinite(pool[_DV_MEAN_COL].to_numpy(dtype=float))]
    if not pool.empty:
        pool["pctile"] = (
            pool.groupby("trade_date")[_DV_MEAN_COL].rank(method="average", pct=True) * 100.0
        )
    out: dict[str, pd.DataFrame] = {}
    for ticker, frame in frames.items():
        merged = frame.drop(columns=["dollar_vol_pctile_21d"])
        if pool.empty:
            merged["dollar_vol_pctile_21d"] = float("nan")
        else:
            merged = merged.merge(
                pool.loc[pool["ticker"] == ticker, ["trade_date", "pctile"]],
                on="trade_date",
                how="left",
            ).rename(columns={"pctile": "dollar_vol_pctile_21d"})
        out[ticker] = merged[list(OUT_COLUMNS)].reset_index(drop=True)
    return out


def _check_factor_self_consistency(frame: pd.DataFrame) -> None:
    """Structural tripwire: SPY-vs-SPY must give correl 1 and idio 0 (post warm-up)."""
    correl = frame["correl_spy_252d"].dropna()
    idio = frame["idio_vol_21d"].dropna()
    if len(correl) and not np.allclose(correl, 1.0, atol=1e-6):
        raise FactorSelfConsistencyError(
            f"{FACTOR_TICKER} correl_spy_252d deviates from 1.0 "
            f"(max |dev| = {float(np.max(np.abs(correl - 1.0))):.3e}) — the factor join "
            f"or the estimator is broken; nothing may publish."
        )
    if len(idio) and not np.allclose(idio, 0.0, atol=1e-6):
        raise FactorSelfConsistencyError(
            f"{FACTOR_TICKER} idio_vol_21d deviates from 0.0 "
            f"(max = {float(np.max(np.abs(idio))):.3e}) — the regression residuals are "
            f"broken; nothing may publish."
        )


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
    """Per-ticker publish-progress record under the staging dir; the ONLY resume signal.

    A ticker's publishes are skipped on resume iff ``complete`` AND the window
    AND the derivation version match. Features are recomputed for the full
    roster either way (the cross-sectional percentile needs every name); the
    byte-identity guard makes any republish idempotent.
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
        body = client.get_object(Bucket=bucket, Key=UNDERLYING_FEATURES_MANIFEST_KEY)["Body"].read()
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
    rv_lock: threading.Lock,
) -> str:
    """Publish one underlying_features MonthPartition under the R3' guard.

    Returns ``"published"`` or ``"byte_identical"``. Raises
    :class:`DerivationVersionError` when the S3 object exists with different
    bytes and ``derivation_version`` does not exceed the recorded version —
    a silent re-derivation is never allowed.
    """
    table = month_table(frame)
    sink = io.BytesIO()
    pq.write_table(table, sink)
    blob = sink.getvalue()
    manifest = build_manifest(
        source="underlying_features",
        ticker=partition.ticker,
        year=partition.year,
        month=partition.month,
        df=frame,
        parquet_bytes=blob,
    )
    data_key = partition.s3_key(prefix_base)
    key3 = (partition.ticker, partition.year, partition.month)
    # ONLY the dict touch is locked — never the head/put S3 calls below (that
    # would re-serialize exactly what we parallelize). Correctness of releasing
    # the lock between this read and the write at the end rests on proven key
    # disjointness: ``key3`` is always this worker's own de-duplicated ticker
    # (roster is uppercased+unique), so no other worker ever touches this key.
    with rv_lock:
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
    # mode — this job took one on 2026-07-17 at 100,001/100,000 requests, see
    # LOCK-048 am-003) or a crash leaves partitions in S3 with NO manifest row.
    # Gating the probe on `recorded is not None` made that orphan state a silent
    # blind-overwrite of different bytes at an unchanged derivation_version.
    # That is acutely dangerous HERE because ``dollar_vol_pctile_21d`` is
    # cross-sectional over the run roster, so a resume with a different roster
    # produces genuinely different bytes for an unchanged version.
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
                "underlying_features: RE-DERIVING %s v%d -> v%d (bytes differ; explicit "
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
                f"explicitly (R3'; a roster change is a re-derivation)."
            )
        else:
            raise DerivationVersionError(
                f"{data_key}: exists with different bytes at derivation_version="
                f"{recorded}; overwriting requires --derivation-version > {recorded} "
                f"(R3' — re-derivation is an explicit, logged event, never silent; "
                f"a roster change is a re-derivation)."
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
    with rv_lock:
        recorded_versions[key3] = derivation_version
    return status


def merge_universe_manifest(
    client: Any, *, bucket: str, budget: S3Budget, staging_root: Path
) -> int:
    """Merge every done-record's coverage rows into the underlying_features manifest.

    Single-writer read-modify-write (the strikes/iv_surface universe-manifest
    pattern): the GET/PUT pair is atomic per S3 object semantics, and this job
    is the dataset's only writer. Returns the merged row count.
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
        body = client.get_object(Bucket=bucket, Key=UNDERLYING_FEATURES_MANIFEST_KEY)["Body"].read()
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
    client.put_object(Bucket=bucket, Key=UNDERLYING_FEATURES_MANIFEST_KEY, Body=blob)
    return len(merged)


# --------------------------------------------------------------------------
# Run driver
# --------------------------------------------------------------------------


def _publish_ticker(
    ticker: str,
    frame: pd.DataFrame,
    months: Sequence[tuple[int, int]],
    *,
    staging_root: Path,
    budget: S3Budget,
    client: Any,
    bucket: str,
    prefix_base: str,
    derivation_version: int,
    recorded_versions: dict[tuple[str, int, int], int],
    local_mirror: Path | None,
    rv_lock: threading.Lock,
) -> dict[str, int]:
    """Pass 3 — publish one ticker's requested months under the sidecar/version rails."""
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
            return {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 1}
        # Incomplete or re-parameterised: republish, but remember what the
        # crashed/previous run already published so the R3' guard applies even
        # before the coverage manifest was merged.
        with rv_lock:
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
    ym = frame["trade_date"].str.slice(0, 7)

    for year, month in months:
        month_str = f"{year:04d}-{month:02d}"
        sub = frame.loc[ym == month_str]
        if sub.empty:  # no bars that month (pre-listing / delisted tail) -> honest absence
            stats["absent"] += 1
            record.months_absent.append(month_str)
            continue
        sub = sub.sort_values("trade_date", kind="mergesort").reset_index(drop=True)
        validate_dataframe(sub, "underlying_features")
        partition = MonthPartition(
            ticker=ticker, source="underlying_features", year=year, month=month
        )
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
            rv_lock=rv_lock,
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
    bars_root: Path,
    staging_root: Path,
    budget: S3Budget,
    derivation_version: int = MIN_DERIVATION_VERSION,
    client_factory: Callable[[], Any] | None = None,
    bucket: str = CANONICAL_BUCKET,
    prefix_base: str = "historical",
    local_mirror: Path | None = None,
    merge_every: int = 500,
    publish_workers: int = 1,
) -> dict[str, int]:
    """Derive + publish underlying_features for the roster over ``months``.

    ``tickers=None`` (the ONLY roster a publishing run should use) derives the
    whole local by-ticker mirror; an explicit allowlist exists for tests and
    smoke runs — because ``dollar_vol_pctile_21d`` is cross-sectional, a
    subset roster produces different bytes and the R3' guard will HALT any
    attempt to overwrite full-roster partitions with it.

    The budget is refused outright above the LOCK-048 am-002 Condition-2
    ceilings (100k requests / 10 GB) — a mis-parameterised run cannot even
    start (R4 HALT-never-degrade covers the in-run path).
    """
    if list(months) != sorted(months):
        raise ValueError("months must be chronological")
    if not months:
        raise ValueError("months is empty; nothing to derive")
    if derivation_version < MIN_DERIVATION_VERSION:
        raise DerivationVersionError(
            f"derivation_version={derivation_version} < {MIN_DERIVATION_VERSION}: this code "
            f"emits the LOCK-048 am-004 realized-vol family incl. the hv_5d/hv_10d extension "
            f"({', '.join(HV_COLUMNS)}), which is v{MIN_DERIVATION_VERSION}+ by definition — "
            f"v2 partitions predate the 5/10d windows (and v1 the family entirely) and must "
            f"not be conflated. Re-derive with --derivation-version {MIN_DERIVATION_VERSION}."
        )
    if budget.max_requests > MAX_BUDGET_REQUESTS or budget.max_bytes > MAX_BUDGET_UPLOAD_BYTES:
        raise BudgetCeilingError(
            f"budget (requests={budget.max_requests}, bytes={budget.max_bytes}) exceeds the "
            f"LOCK-048 am-002 Condition-2 ceilings ({MAX_BUDGET_REQUESTS} requests / "
            f"{MAX_BUDGET_UPLOAD_BYTES} bytes) — overruns require operator re-confirmation "
            f"via a LOCK amendment, not a bigger flag."
        )

    end_year, end_month_ = months[-1]
    window_end = (
        dt.date(end_year + 1, 1, 1) if end_month_ == 12 else dt.date(end_year, end_month_ + 1, 1)
    ) - dt.timedelta(days=1)

    # An injected client_factory (all Group-B tests) is used verbatim and still
    # wrapped in LocalOnlyClient (the ingress-doctrine test keeps its teeth). The
    # default path builds a pool-sized dedicated client; workers=1 -> pool 10,
    # unchanged from today's effective 10.
    client = LocalOnlyClient(
        (
            client_factory
            or (lambda: _default_client_factory(max_pool_connections=max(10, 2 * publish_workers)))
        )()
    )
    recorded_versions = load_recorded_versions(client, bucket=bucket, budget=budget)
    roster = (
        sorted({t.strip().upper() for t in tickers})
        if tickers is not None
        else discover_local_bars_tickers(bars_root)
    )
    if not roster:
        raise LocalInputMissingError(
            f"no local by-ticker bars found under {bars_root} — the operator must mirror "
            f"the bars lake locally before deriving underlying_features."
        )

    splits, dividends = _load_corpactions(bars_root)
    factor = _load_ticker_series(
        FACTOR_TICKER, bars_root=bars_root, end=window_end, splits=splits, dividends=dividends
    )
    if factor is None:
        raise LocalInputMissingError(
            f"local bars for the factor ticker {FACTOR_TICKER!r} are missing under "
            f"{bars_root} — every idio_vol_21d/correl_spy_252d value would be a silent "
            f"NaN masquerading as warm-up; HALT."
        )
    factor_ret = factor["close_adj"].pct_change(fill_method=None)

    logger.info(
        "underlying_features: deriving %d tickers x %d months (v%d) from local mirror %s",
        len(roster),
        len(months),
        derivation_version,
        bars_root,
    )

    # Pass 1 — per-ticker features (full roster ALWAYS; cross-section needs it).
    frames: dict[str, pd.DataFrame] = {}
    for ticker in roster:
        series = _load_ticker_series(
            ticker, bars_root=bars_root, end=window_end, splits=splits, dividends=dividends
        )
        if series is None:
            continue  # no local bars at all; publish pass records absent months
        frames[ticker] = compute_ticker_features(ticker, series, factor_ret)

    # Pass 2 — cross-sectional dollar-volume percentile + factor tripwire.
    frames = attach_dollar_vol_pctile(frames)
    if FACTOR_TICKER in frames:
        _check_factor_self_consistency(frames[FACTOR_TICKER])

    # Pass 3 — publish under the sidecar/version/budget rails (ticker-major fan-out).
    from concurrent.futures import ThreadPoolExecutor, as_completed

    totals = {"published": 0, "byte_identical": 0, "absent": 0, "skipped_done": 0, "tickers": 0}
    rv_lock = threading.Lock()  # guards recorded_versions mutations only

    def _work(ticker: str) -> dict[str, int]:
        # Fresh empty frame per no-bars ticker — never a shared object (a shared
        # empty frame would be an item-cache hazard under concurrency).
        frame = frames.get(ticker)
        if frame is None:
            frame = pd.DataFrame({c: pd.Series(dtype=object) for c in OUT_COLUMNS})
        return _publish_ticker(
            ticker,
            frame,
            months,
            staging_root=staging_root,
            budget=budget,
            client=client,
            bucket=bucket,
            prefix_base=prefix_base,
            derivation_version=derivation_version,
            recorded_versions=recorded_versions,
            local_mirror=local_mirror,
            rv_lock=rv_lock,
        )

    def _run_batch(batch: list[str], pool: ThreadPoolExecutor) -> None:
        futures = {pool.submit(_work, t): t for t in batch}
        try:
            for fut in as_completed(futures):
                # .result() re-raises S3BudgetExceededError / DerivationVersionError
                # on the MAIN thread. totals accumulation is main-thread only
                # (a shared-dict += in workers would lose counts non-atomically).
                stats = fut.result()
                for k, v in stats.items():
                    totals[k] += v
                totals["tickers"] += 1
        except BaseException:
            # R4: HALT must never degrade. cancel_futures drops queued work;
            # wait=True lets already-CHARGED in-flight PUTs finish (admitted
            # under the cap, so not a ceiling breach), then we re-raise.
            pool.shutdown(wait=True, cancel_futures=True)
            raise

    with ThreadPoolExecutor(max_workers=publish_workers) as pool:
        for i in range(0, len(roster), merge_every):
            batch = roster[i : i + merge_every]
            _run_batch(batch, pool)  # BARRIER: every future in the batch joined here
            # Merge only after a FULL merge_every-sized batch (cumulative count is
            # an exact multiple) — byte/request-identical to the sequential
            # `since_merge >= merge_every` cadence. The trailing partial batch is
            # covered by the final merge below, exactly as the sequential code did.
            if i + merge_every <= len(roster):
                merge_universe_manifest(  # main-thread single-writer, quiesced staging dir
                    client, bucket=bucket, budget=budget, staging_root=staging_root
                )
            logger.info(
                "underlying_features: %d/%d tickers done [budget %s]",
                totals["tickers"],
                len(roster),
                budget.snapshot(),
            )

    n_manifest = merge_universe_manifest(
        client, bucket=bucket, budget=budget, staging_root=staging_root
    )
    totals["manifest_rows"] = n_manifest
    logger.info("underlying_features: run complete %s [budget %s]", totals, budget.snapshot())
    return totals
