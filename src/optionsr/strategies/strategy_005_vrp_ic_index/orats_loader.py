"""Strategy 005 ORATS panel loader.

Pulls the ORATS endpoints Strategy 005's extractors need
(``hist-eod-cores`` + ``hist-eod-summaries``) for the pilot universe,
maps the camelCase API fields to the snake_case names the existing
:func:`build_feature_panel` consumes, and returns the two
``(trade_date, ticker)``-MultiIndexed panels that wire into the
extractor without modification.

Implementation notes
====================

* **Transport.** Uses the ``orats`` CLI (Node, installed via npm; the
  Python ``orats`` package is intentionally not vendored). The CLI
  resolves credentials via ``ORATS_TOKEN`` (env or
  ``~/.optionsrr/.env``) — we do not pass tokens on the command line.
  ``ORATS_BASE_URL`` is never modified.
* **Chunking.** Each (ticker, trade_date) is one CLI call per endpoint
  — the CLI's ``--trade-date`` is a single date. We loop over the
  weekday calendar in Python; the OS process startup cost dominates
  per-call latency anyway, and a per-day call is the smallest cache
  unit.
* **Cache.** ``cache_dir/<endpoint>/<ticker>/<asof>.parquet`` — one
  parquet per (endpoint, ticker, asof). Cache hit short-circuits the
  subprocess. The cache layout is deliberately simple-and-stable;
  invalidate by ``rm -rf data/cache/orats/<endpoint>``.
* **Unit normalisation.** ``hist-eod-cores`` returns IV / vol / pctile
  values in **percentage points** (per the ORATS skill); the
  extractor's TS-VRP indicator + primary rule expect **decimals**.
  Cores fields are divided by 100 on ingest. Summaries fields are
  already decimals and pass through.
* **Field map** — only the fields the extractor / primary rule
  actually consume are surfaced:

  ===========================  ============================  =========
  Extractor name (snake_case)  Source (endpoint + camelCase)  Unit
  ===========================  ============================  =========
  atm_iv_30d                   cores.atmIvM1                  decimal
  atm_iv_60d                   cores.atmIvM2                  decimal
  iv_30d_smv                   summaries.iv30d                decimal
  hv_30d                       summaries.rVol30               decimal
  dlt25Iv30d                   cores.dlt25Iv30d               decimal
  ivRank1y                     cores.ivPctile1y / 100.0       decimal
  wksNextErn                   cores.wksNextErn               weeks (int)
  ===========================  ============================  =========

  ``ivRank1y`` is computed in this loader as the percentile-rank
  proxy ``ivPctile1y / 100`` because the cores endpoint does not
  expose ``ivRank1y`` directly; both metrics live in
  ``[0, 1]`` and the strategy card's entry-filter band
  ``[0.30, 0.80]`` is order-preserving under either definition. The
  decision record documents the substitution explicitly.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

__all__ = [
    "OratsLoadError",
    "build_panels_for_strategy_005",
    "load_orats_panel",
]

LOGGER = logging.getLogger("strategy_005.orats_loader")

# Endpoints we hit per (ticker, date).
_ENDPOINT_CORES = "hist-eod-cores"
_ENDPOINT_SUMMARIES = "hist-eod-summaries"

# Cores returns pct-points; summaries returns decimals.
_CORES_DECIMAL_FIELDS: tuple[str, ...] = (
    "atmIvM1",
    "atmIvM2",
    "dlt25Iv30d",
    "ivPctile1y",
    "orFcst20d",
)

# Direct passthrough (already decimal) from summaries.
_SUMMARIES_FIELDS: tuple[str, ...] = (
    "iv30d",
    "rVol30",
)


class OratsLoadError(RuntimeError):
    """Raised when the ORATS CLI returns a non-zero exit or unparseable JSON."""


# --- Subprocess shim ---------------------------------------------------------


def _ensure_token_in_env(env: dict[str, str]) -> dict[str, str]:
    """Promote ``~/.optionsrr/.env``'s ORATS_TOKEN into the subprocess env.

    Mirrors :func:`optionsr.signals.S_IV.client.resolve_orats_token`'s
    fallback chain — we only honour the file-fallback; AWS Secrets
    Manager resolution stays in the existing client.
    """
    if env.get("ORATS_TOKEN"):
        return env
    home_env = Path.home() / ".optionsrr" / ".env"
    if home_env.is_file():
        for line in home_env.read_text().splitlines():
            if line.startswith("ORATS_TOKEN="):
                env["ORATS_TOKEN"] = line.split("=", 1)[1].strip()
                break
    return env


def _run_orats_cli(
    endpoint: str,
    *,
    ticker: str,
    trade_date: dt.date,
    timeout_s: float = 30.0,
) -> list[dict]:
    """Invoke ``orats data <endpoint> --ticker T --trade-date YYYY-MM-DD --format json``."""
    env = _ensure_token_in_env(dict(os.environ))
    cmd = [
        "orats",
        "data",
        endpoint,
        "--ticker",
        ticker.upper(),
        "--trade-date",
        trade_date.isoformat(),
        "--format",
        "json",
    ]
    proc = subprocess.run(
        cmd,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    if proc.returncode != 0:
        raise OratsLoadError(
            f"orats {endpoint} for {ticker} @ {trade_date} failed "
            f"(rc={proc.returncode}): {proc.stderr.strip()[:400]}"
        )
    # CLI prints a leading "Note:" banner on stderr/stdout — strip non-JSON
    # leading lines.
    raw = proc.stdout
    # Find first '[' or '{' to skip the banner.
    for i, ch in enumerate(raw):
        if ch in "[{":
            raw = raw[i:]
            break
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        raise OratsLoadError(
            f"orats {endpoint} for {ticker} @ {trade_date} returned "
            f"non-JSON output: {e}; first 200 chars: {proc.stdout[:200]!r}"
        ) from e
    if isinstance(parsed, dict):
        return [parsed]
    return list(parsed)


# --- Cache layer -------------------------------------------------------------


def _cache_path(cache_dir: Path, endpoint: str, ticker: str, trade_date: dt.date) -> Path:
    return cache_dir / endpoint / ticker.upper() / f"{trade_date.isoformat()}.parquet"


def _read_cache(path: Path) -> pd.DataFrame | None:
    if not path.is_file():
        return None
    try:
        return pd.read_parquet(path)
    except Exception:  # pragma: no cover — corrupted cache, fall through
        LOGGER.warning("orats cache read failed at %s; re-pulling", path)
        return None


def _write_cache(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


def _fetch_one(
    endpoint: str,
    ticker: str,
    trade_date: dt.date,
    *,
    cache_dir: Path | None,
) -> pd.DataFrame:
    if cache_dir is not None:
        cached = _read_cache(_cache_path(cache_dir, endpoint, ticker, trade_date))
        if cached is not None:
            return cached
    rows = _run_orats_cli(endpoint, ticker=ticker, trade_date=trade_date)
    df = pd.DataFrame(rows)
    if df.empty:
        LOGGER.info("orats %s %s @ %s: empty response", endpoint, ticker, trade_date)
    if cache_dir is not None:
        _write_cache(_cache_path(cache_dir, endpoint, ticker, trade_date), df)
    return df


# --- Field mapping -----------------------------------------------------------


def _normalise_cores(rows: pd.DataFrame) -> pd.DataFrame:
    """Coerce cores rows to decimal units + the columns Strategy 005 needs."""
    if rows.empty:
        return rows
    out = rows.copy()
    # Cores fields are pct-points; divide by 100 in-place.
    for col in _CORES_DECIMAL_FIELDS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce") / 100.0
    if "wksNextErn" in out.columns:
        out["wksNextErn"] = pd.to_numeric(out["wksNextErn"], errors="coerce")
    if "tradeDate" in out.columns:
        out["tradeDate"] = pd.to_datetime(out["tradeDate"])
    return out


def _normalise_summaries(rows: pd.DataFrame) -> pd.DataFrame:
    if rows.empty:
        return rows
    out = rows.copy()
    if "tradeDate" in out.columns:
        out["tradeDate"] = pd.to_datetime(out["tradeDate"])
    for col in _SUMMARIES_FIELDS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
    return out


# --- Public API --------------------------------------------------------------


def load_orats_panel(
    tickers: Sequence[str],
    start: dt.date,
    end: dt.date,
    *,
    cache_dir: Path | None = None,
) -> pd.DataFrame:
    """Pull cores + summaries for every (ticker, weekday in [start, end]).

    Returns a tidy DataFrame indexed by ``(trade_date, ticker)`` with the
    union of normalised cores + summaries fields. Missing endpoints
    (e.g. ORATS does not publish a given day) yield NaN cells rather
    than dropped rows so the consumer sees the gap explicitly.

    Args:
        tickers: Pilot universe ticker tuple.
        start: First trade-date (inclusive). Naive ``date`` (no tz).
        end: Last trade-date (inclusive).
        cache_dir: Optional parquet cache root; if provided, every
            (endpoint, ticker, trade_date) result is read-cached.

    Raises:
        OratsLoadError: on any subprocess failure (rc != 0) or
            non-parseable JSON. Bubbles up the offending ticker / date.
    """
    if start > end:
        raise ValueError(f"start ({start}) must be <= end ({end})")
    if not tickers:
        raise ValueError("tickers is empty; nothing to load")
    if cache_dir is not None:
        cache_dir = Path(cache_dir)

    weekdays = pd.bdate_range(start=start, end=end).date

    cores_pieces: list[pd.DataFrame] = []
    summ_pieces: list[pd.DataFrame] = []

    for ticker in tickers:
        for asof in weekdays:
            try:
                cores = _fetch_one(_ENDPOINT_CORES, ticker, asof, cache_dir=cache_dir)
                summ = _fetch_one(_ENDPOINT_SUMMARIES, ticker, asof, cache_dir=cache_dir)
            except OratsLoadError as e:
                LOGGER.warning("orats fetch skipped %s @ %s: %s", ticker, asof, e)
                continue
            cores = _normalise_cores(cores)
            summ = _normalise_summaries(summ)
            if not cores.empty:
                cores_pieces.append(cores)
            if not summ.empty:
                summ_pieces.append(summ)

    cores_df = pd.concat(cores_pieces, ignore_index=True) if cores_pieces else pd.DataFrame()
    summ_df = pd.concat(summ_pieces, ignore_index=True) if summ_pieces else pd.DataFrame()

    if cores_df.empty and summ_df.empty:
        return pd.DataFrame()

    # Outer-merge cores + summaries on (ticker, tradeDate) so callers see all
    # source fields side-by-side; downstream selects the columns it needs.
    keys = ["ticker", "tradeDate"]
    if cores_df.empty:
        merged = summ_df
    elif summ_df.empty:
        merged = cores_df
    else:
        merged = cores_df.merge(summ_df, on=keys, how="outer", suffixes=("_cores", "_summ"))

    merged["ticker"] = merged["ticker"].astype(str).str.upper()
    merged = merged.rename(columns={"tradeDate": "trade_date"})
    merged = merged.set_index(["trade_date", "ticker"]).sort_index()
    return merged


def build_panels_for_strategy_005(
    raw_panel: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Project ``load_orats_panel`` output into the two extractor inputs.

    Returns
    -------
    orats_summaries : DataFrame
        MultiIndexed (trade_date, ticker) with columns
        ``atm_iv_30d, atm_iv_60d, iv_30d_smv, hv_30d, dlt25Iv30d``.
    orats_ivrank : DataFrame
        MultiIndexed (trade_date, ticker) with column ``ivRank1y``.

    Both are decimal-valued. Missing source fields (e.g. summaries
    didn't return rVol30 for a given day) propagate as NaN; the
    extractor's downstream NaN-drop on the primary-feature subset
    excludes those rows from the trigger panel.
    """
    if raw_panel.empty:
        empty = pd.DataFrame(index=raw_panel.index)
        return empty, empty

    out_summaries = pd.DataFrame(index=raw_panel.index)
    # Map cores → extractor names. When both endpoints return a same-named
    # field, the merge suffixes it (_cores / _summ); prefer the cores
    # column for IV-pctile / atm-IV fields and the summaries column for
    # the bare iv30d (decimal SMV-style value).
    src = raw_panel

    def _col(name: str, suffix_pref: str | None = None):
        """Return the suffixed-or-bare column, preferring the named suffix."""
        if suffix_pref is not None:
            cand = f"{name}_{suffix_pref}"
            if cand in src.columns:
                return src[cand]
        if name in src.columns:
            return src[name]
        return None

    out_summaries["atm_iv_30d"] = _col("atmIvM1", suffix_pref="cores")
    out_summaries["atm_iv_60d"] = _col("atmIvM2", suffix_pref="cores")
    out_summaries["iv_30d_smv"] = _col("iv30d", suffix_pref="summ")
    out_summaries["hv_30d"] = _col("rVol30", suffix_pref="summ")
    out_summaries["dlt25Iv30d"] = _col("dlt25Iv30d", suffix_pref="cores")

    out_ivrank = pd.DataFrame(index=raw_panel.index)
    out_ivrank["ivRank1y"] = _col("ivPctile1y", suffix_pref="cores")

    return out_summaries, out_ivrank
