"""Read path for the Massive bars-only research lake (RAW + read-time adjusted).

The lake stores RAW daily OHLCV exactly as Massive delivered it, partitioned
per ``(ticker, year)`` as the flat LOCK-045 §4.1 shape
``massive-stocks/by-ticker/{TICKER}/{YYYY}.parquet`` (see
:mod:`optionsr.ingest.massive_bars`). RAW is immutable and re-derivable; **all
corporate-action adjustment lives here, at read time**, sourced from the lake's
``massive-stocks/corpactions/{splits,dividends}.parquet`` reference (itself
pulled from the Massive REST API — not the 7-event hand-maintained
``config/corporate_actions.yaml`` that serves the small options universe). Key
construction is delegated to :class:`optionsr.ingest.massive_bars.paths`, so the
reader tracks the writer's partition shape automatically; the M1.1 path redirect
leaves the read-time adjustment math unchanged.

Three entry points:

* :func:`load_raw_bars` — the contemporaneous market print. Use for anything that
  must see as-traded prices (e.g. an option sim pricing against raw chains).
* :func:`load_adjusted_bars` — split- and dividend-back-adjusted OHLCV (+ optional
  per-ticker ``ret``). The canonical loader for indicators, labels, returns and
  directional P&L; the series is continuous across each split so the gate never
  eats a fake split-day jump.
* :func:`load_corporate_actions_table` — the raw splits/dividends reference.

**Adjustment conventions (CRSP-style, anchored to the present).**

* *Splits* — ``ratio = split_to/split_from`` (2:1 forward -> 2.0). Every row with
  ``trade_date`` STRICTLY BEFORE the ex-date has prices scaled by ``1/ratio`` and
  volume by ``ratio``; rows on/after are unchanged; splits compound. ALL known
  splits are applied (a split after the loaded window scales every in-window row
  uniformly — return-neutral, level-correct). This matches
  :func:`optionsr.data.adjusted.back_adjust_panel`.
* *Dividends* — total-return back-adjustment: a cash dividend with ex-date ``D``
  and amount ``d`` scales every pre-``D`` price by ``1 - d/close_prev`` (raw close
  on the last trading day before ``D``, itself rescaled for any split between that
  day and ``D``), compounded. Volume is untouched. A distribution at/above half
  the prior close (a mis-scaled value or a special/liquidating payout) is instead
  removed via the realized ex-day price ratio and logged, so it can never silently
  collapse the pre-ex series. Dividends whose ex-date falls outside the loaded
  window are omitted — that is a
  *uniform* scale on all in-window rows, so it does NOT affect within-window
  returns (only the absolute level of a strict historical sub-window).
"""

from __future__ import annotations

import io
import logging
import os
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from optionsr.ingest.massive_bars.config import load_config
from optionsr.ingest.massive_bars.paths import (
    BarPartition,
    corpactions_relkey,
    iter_years,
    parse_lake_uri,
)
from optionsr.ingest.massive_bars.schemas import BAR_VALUE_COLUMNS

__all__ = [
    "BAR_VALUE_COLUMNS",
    "MassiveBarsError",
    "load_adjusted_bars",
    "load_corporate_actions_table",
    "load_raw_bars",
]

logger = logging.getLogger("optionsr.data.massive_bars_lake")

_PRICE_COLS: tuple[str, ...] = ("open", "high", "low", "close")

#: A single cash dividend at or above this fraction of the prior close is treated
#: as implausible (data error / special / liquidating) and back-adjusted via the
#: realized ex-day price ratio instead of ``1 - cash/prev_close``.
_DIV_FRAC_BAND = 0.5


class MassiveBarsError(RuntimeError):
    """Raised when the reader cannot produce a usable panel."""


def _default_client_factory() -> Callable[[], Any]:
    from optionsr.ingest.massive_bars.source import make_dest_s3_client

    return make_dest_s3_client


# --- low-level partition / object reads --------------------------------------


def _read_object(lake_uri: str, key: str, client_factory: Callable[[], Any] | None) -> bytes | None:
    """Read one lake object's bytes, or ``None`` if absent."""
    is_s3, bucket, _, local_base = parse_lake_uri(lake_uri)
    if is_s3:
        client = (client_factory or _default_client_factory())()
        try:
            resp = client.get_object(Bucket=bucket, Key=key)
        except Exception as exc:
            # Classify "missing" STRICTLY by the structured object-not-found code.
            # A free-text "Not Found" substring or NoSuchBucket must NOT be folded
            # into absence: a throttle/permission/wrong-bucket error returning an
            # empty partition would fabricate a survivorship gap indistinguishable
            # from a genuinely not-listed/delisted name.
            code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if code in ("NoSuchKey", "404", "NotFound"):
                return None
            raise
        return bytes(resp["Body"].read())
    assert local_base is not None
    path = local_base / key
    return path.read_bytes() if path.is_file() else None


def _read_partition(
    lake_uri: str,
    partition: BarPartition,
    cache_dir: Path | None,
    client_factory: Callable[[], Any] | None,
) -> pd.DataFrame | None:
    prefix_base = parse_lake_uri(lake_uri)[2]
    key = partition.s3_key(prefix_base)
    cache_path = (cache_dir / key) if cache_dir is not None else None
    if cache_path is not None and cache_path.is_file():
        return pd.read_parquet(cache_path)
    data = _read_object(lake_uri, key, client_factory)
    if data is None:
        return None
    df = pd.read_parquet(io.BytesIO(data))
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache_path.with_suffix(".parquet.tmp")
        df.to_parquet(tmp, index=False)
        os.replace(tmp, cache_path)
    return df


# --- public: corporate actions ----------------------------------------------


def load_corporate_actions_table(
    kind: str,
    *,
    lake_uri: str | None = None,
    client_factory: Callable[[], Any] | None = None,
) -> pd.DataFrame:
    """Read the lake's ``corpactions/{kind}.parquet`` (``splits`` | ``dividends``).

    Returns an empty frame (not an error) if the table has not been materialised.
    """
    lake_uri = lake_uri or load_config().lake_uri
    key = corpactions_relkey(kind, parse_lake_uri(lake_uri)[2])
    data = _read_object(lake_uri, key, client_factory)
    if data is None:
        logger.info("massive_bars_lake: no %s corpactions table at %s", kind, lake_uri)
        return pd.DataFrame()
    return pd.read_parquet(io.BytesIO(data))


# --- public: raw bars --------------------------------------------------------


def _empty_panel() -> pd.DataFrame:
    """An empty panel that still honours the ``(trade_date, ticker)`` contract.

    A bare ``pd.DataFrame()`` drops the MultiIndex and columns, so a caller doing
    ``panel.index.get_level_values("trade_date")`` or ``panel.xs(tk, level=...)``
    crashes. Empty windows are routine for a survivorship lake (pre-listing,
    post-delist), so the empty result must be the same shape as a populated one.
    """
    idx = pd.MultiIndex.from_arrays(
        [pd.DatetimeIndex([], name="trade_date"), pd.Index([], dtype=object, name="ticker")],
        names=["trade_date", "ticker"],
    )
    return pd.DataFrame(index=idx, columns=list(BAR_VALUE_COLUMNS))


def load_raw_bars(
    tickers: list[str] | tuple[str, ...],
    *,
    start: date,
    end: date,
    lake_uri: str | None = None,
    cache_dir: Path | None = Path("data/cache/massive_bars"),
    client_factory: Callable[[], Any] | None = None,
) -> pd.DataFrame:
    """Load RAW daily bars into a ``(trade_date, ticker)`` MultiIndex panel.

    Reads each ``(ticker, year)`` partition over ``[start, end]``, concatenates,
    trims to the exact window and sorts. Missing partitions (a ticker that had not
    listed yet, or had delisted) are simply absent — no fabricated rows, which is
    what keeps the panel survivorship-honest. Columns: ``open, high, low, close,
    volume, transactions, window_start_ns``.
    """
    if start > end:
        raise ValueError(f"start ({start}) must be <= end ({end})")
    if not tickers:
        raise ValueError("tickers is empty; nothing to load")
    lake_uri = lake_uri or load_config().lake_uri

    frames: list[pd.DataFrame] = []
    for raw_tk in tickers:
        tk = raw_tk.upper()
        for year in iter_years(start, end):
            df = _read_partition(lake_uri, BarPartition(tk, year), cache_dir, client_factory)
            if df is not None and not df.empty:
                frames.append(df)

    if not frames:
        logger.info("massive_bars_lake: no bars for %s over %s..%s", list(tickers), start, end)
        return _empty_panel()

    out = pd.concat(frames, ignore_index=True)
    out["trade_date"] = pd.to_datetime(out["date"])
    out["ticker"] = out["ticker"].astype(str).str.upper()
    mask = (out["trade_date"] >= pd.Timestamp(start)) & (out["trade_date"] <= pd.Timestamp(end))
    out = out.loc[mask]
    if out.empty:
        return _empty_panel()
    keep = [c for c in BAR_VALUE_COLUMNS if c in out.columns]
    return out.set_index(["trade_date", "ticker"]).sort_index()[keep]


# --- adjustment --------------------------------------------------------------


def _splits_for(table: pd.DataFrame) -> dict[str, list[tuple[pd.Timestamp, float]]]:
    """Per-ticker ``[(ex_date, ratio), ...]`` split map (row order preserved).

    Vectorized (perf/corpactions-hotpath — the addendum-47 5.8h-kill root
    cause was the previous per-row ``iterrows`` over the full ~2M-row
    corpactions tables on EVERY loader call): column-level filtering + one
    C-speed pass, identical output to the row loop on parquet-typed tables
    (mixed-case tickers uppercased; non-finite / non-positive ratios
    dropped; per-ticker lists keep ROW order, not date order). Behavior pin:
    ``test_corpactions_map_builders_pin_reference_semantics``.
    """
    out: dict[str, list[tuple[pd.Timestamp, float]]] = {}
    if table.empty or "ratio" not in table.columns:
        return out
    ratio = pd.to_numeric(table["ratio"], errors="coerce").to_numpy(dtype=float)
    keep = np.isfinite(ratio) & (ratio > 0)
    if not keep.any():
        return out
    tickers = table["ticker"].astype(str).str.upper().to_numpy()[keep]
    ex_dates = pd.DatetimeIndex(pd.to_datetime(table["ex_date"])).normalize()[keep]
    _require_ex_dates(ex_dates, kind="splits")
    for tk, ex, r in zip(tickers, ex_dates, ratio[keep], strict=True):
        out.setdefault(tk, []).append((ex, float(r)))
    return out


def _dividends_for(table: pd.DataFrame) -> dict[str, list[tuple[pd.Timestamp, float]]]:
    """Per-ticker ``[(ex_date, cash), ...]`` dividend map (row order preserved).

    Vectorized twin of :func:`_splits_for`. ``cash > 0`` is the keep filter:
    non-positive AND non-finite cash rows drop. Dropping NaN is the review-
    directed STRICTER-ONLY deviation from the old row loop (which kept a NaN
    and — the reviewers proved — would have APPLIED the realized ex-day
    ratio as the factor in ``_adjust_one_ticker``'s large-dividend branch, a
    spurious adjustment on gate-scored bars). Unreachable on the production
    table either way: the ingest writer coerces nulls and DIVIDENDS_SCHEMA
    pins float64 — this guard exists so a future ingest change cannot make
    it reachable. A null ``ex_date`` on a kept row fails LOUD (the old loop
    crashed there; the contract is preserved deliberately, not accidentally).
    """
    out: dict[str, list[tuple[pd.Timestamp, float]]] = {}
    if table.empty or "cash_amount" not in table.columns:
        return out
    cash = pd.to_numeric(table["cash_amount"], errors="coerce").to_numpy(dtype=float)
    keep = cash > 0  # NaN compares False -> dropped (stricter-only; see docstring)
    if not keep.any():
        return out
    tickers = table["ticker"].astype(str).str.upper().to_numpy()[keep]
    ex_dates = pd.DatetimeIndex(pd.to_datetime(table["ex_date"])).normalize()[keep]
    _require_ex_dates(ex_dates, kind="dividends")
    for tk, ex, c in zip(tickers, ex_dates, cash[keep], strict=True):
        out.setdefault(tk, []).append((ex, float(c)))
    return out


def _require_ex_dates(ex_dates: pd.DatetimeIndex, *, kind: str) -> None:
    """Fail LOUD on a null ``ex_date`` in a kept corp-actions row.

    The pre-vectorization row loop crashed on null ex-dates (accidentally);
    the vectorized path would otherwise emit a silent NaT no-op entry. A
    corrupted reference table must stop the loader, not quietly under-adjust
    gate-scored bars (review finding, 2026-08-07).
    """
    n_null = int(ex_dates.isna().sum())
    if n_null:
        raise ValueError(
            f"massive_bars_lake: {n_null} {kind} row(s) with a null ex_date in the "
            f"corpactions reference table — refusing to build adjustment maps from "
            f"a corrupted table (fail-loud contract)"
        )


#: Parsed corp-actions maps, cached per (kind, lake_uri) for process lifetime.
#: The reference tables are static within a campaign (they change only when
#: the operator-run ingest republishes them), while the system-score path
#: calls the loader once PER TICKER — without this cache a 1,110-ticker
#: campaign re-read and re-parsed the ~2M-row tables 1,110+ times (the
#: addendum-47 kill). Entries are treated as FROZEN by all consumers
#: (``_adjust_one_ticker`` only reads); ``clear_corpactions_cache`` is the
#: test/refresh seam.
_CORPACTIONS_MAPS_CACHE: dict[tuple[str, str], dict[str, list[tuple[pd.Timestamp, float]]]] = {}


def clear_corpactions_cache() -> None:
    """Drop the parsed corp-actions maps (tests; post-republish refresh)."""
    _CORPACTIONS_MAPS_CACHE.clear()


def _corpactions_maps(
    kind: str,
    builder: Callable[[pd.DataFrame], dict[str, list[tuple[pd.Timestamp, float]]]],
    *,
    lake_uri: str,
    client_factory: Callable[[], Any] | None,
) -> dict[str, list[tuple[pd.Timestamp, float]]]:
    key = (kind, lake_uri)
    cached = _CORPACTIONS_MAPS_CACHE.get(key)
    if cached is not None:
        return cached
    maps = builder(
        load_corporate_actions_table(kind, lake_uri=lake_uri, client_factory=client_factory)
    )
    _CORPACTIONS_MAPS_CACHE[key] = maps
    return maps


def _adjust_one_ticker(
    sub: pd.DataFrame,
    splits: list[tuple[pd.Timestamp, float]],
    dividends: list[tuple[pd.Timestamp, float]],
    *,
    adjust_splits: bool,
    adjust_dividends: bool,
) -> pd.DataFrame:
    """Return a back-adjusted copy of one ticker's date-indexed frame."""
    sub = sub.sort_index()
    dates = sub.index.get_level_values("trade_date")
    n = len(sub)
    price_factor = np.ones(n)
    volume_factor = np.ones(n)
    raw_close = sub["close"].to_numpy(dtype=float)

    if adjust_splits:
        for ex_date, ratio in splits:
            before = np.asarray(dates < ex_date)
            price_factor[before] *= 1.0 / ratio
            volume_factor[before] *= ratio

    if adjust_dividends and dividends and n:
        dmin, dmax = dates.min(), dates.max()
        date_vals = dates.values  # datetime64[ns], ascending after sort_index
        for ex_date, cash in dividends:
            if ex_date <= dmin or ex_date > dmax:
                continue  # uniform scale on all in-window rows -> return-neutral
            ex_pos = int(np.searchsorted(date_vals, ex_date.to_datetime64()))
            pos = ex_pos - 1
            if pos < 0:
                continue
            prev_close = raw_close[pos]
            if not np.isfinite(prev_close) or prev_close <= 0:
                continue
            # Put prev_close on the dividend ex-date split scale: a split with
            # ex_date in (prev_date, div_ex_date] rescaled prices between the two,
            # so cash (ex-date scale) and prev_close (prev-date scale) would
            # otherwise be mismatched.
            prev_date = dates[pos]
            scale = 1.0
            for s_ex, ratio in splits:
                if prev_date < s_ex <= ex_date:
                    scale *= ratio
            prev_eff = prev_close / scale
            frac = cash / prev_eff
            if frac < _DIV_FRAC_BAND:
                f = 1.0 - frac
            else:
                # A single distribution >= ~half the prior close is either a
                # mis-scaled vendor value or a genuine special/liquidating payout.
                # ``1 - cash/prev`` would go non-positive and silently collapse
                # pre-ex prices; instead remove the OBSERVED ex-day drop via the
                # realized gross price ratio, which stays positive for positive
                # prices. Loud, never silent.
                ex_on_grid = ex_pos < n and dates[ex_pos] == ex_date
                close_ex = raw_close[ex_pos] if ex_on_grid else float("nan")
                if np.isfinite(close_ex) and close_ex > 0:
                    f = close_ex / prev_close
                    logger.warning(
                        "massive_bars_lake: large dividend frac=%.3f at ex %s -> realized "
                        "ex-day ratio %.4f",
                        frac,
                        ex_date.date(),
                        f,
                    )
                else:
                    logger.warning(
                        "massive_bars_lake: large dividend frac=%.3f at ex %s with no ex-day "
                        "bar -> skipped",
                        frac,
                        ex_date.date(),
                    )
                    continue
            if not np.isfinite(f) or f <= 0:
                logger.warning(
                    "massive_bars_lake: non-positive dividend factor %.4f at ex %s -> skipped",
                    f,
                    ex_date.date(),
                )
                continue
            before = np.asarray(dates < ex_date)
            price_factor[before] *= f

    out = sub.copy()
    for col in _PRICE_COLS:
        if col in out.columns:
            out[col] = out[col].to_numpy(dtype=float) * price_factor
    if "volume" in out.columns:
        out["volume"] = out["volume"].to_numpy(dtype=float) * volume_factor
    return out


def load_adjusted_bars(
    tickers: list[str] | tuple[str, ...],
    *,
    start: date,
    end: date,
    adjust_splits: bool = True,
    adjust_dividends: bool = True,
    with_returns: bool = True,
    lake_uri: str | None = None,
    cache_dir: Path | None = Path("data/cache/massive_bars"),
    client_factory: Callable[[], Any] | None = None,
) -> pd.DataFrame:
    """Load split- and dividend-adjusted bars (the canonical research loader).

    Same ``(trade_date, ticker)`` panel as :func:`load_raw_bars`, with prices and
    volume back-adjusted (see the module docstring for the conventions). When
    ``with_returns`` is set, a per-ticker simple ``ret`` (adjusted close-to-close
    pct change) column is appended — the directional-P&L input.
    """
    lake_uri = lake_uri or load_config().lake_uri
    raw = load_raw_bars(
        tickers,
        start=start,
        end=end,
        lake_uri=lake_uri,
        cache_dir=cache_dir,
        client_factory=client_factory,
    )
    if raw.empty:
        return raw

    splits = _corpactions_maps(
        "splits", _splits_for, lake_uri=lake_uri, client_factory=client_factory
    )
    divs = _corpactions_maps(
        "dividends", _dividends_for, lake_uri=lake_uri, client_factory=client_factory
    )

    pieces: list[pd.DataFrame] = []
    for tk in raw.index.get_level_values("ticker").unique():
        sub = raw.xs(tk, level="ticker", drop_level=False)
        adj = _adjust_one_ticker(
            sub,
            splits.get(str(tk).upper(), []),
            divs.get(str(tk).upper(), []),
            adjust_splits=adjust_splits,
            adjust_dividends=adjust_dividends,
        )
        if with_returns:
            adj["ret"] = adj["close"].pct_change(fill_method=None)
        pieces.append(adj)

    out = pd.concat(pieces).sort_index()
    return out
