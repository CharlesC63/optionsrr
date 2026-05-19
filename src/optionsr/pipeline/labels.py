"""Phase-8 label generator (PR-I) — triple-barrier labels on UW spot price.

Thin wrapper around :func:`optionsr.lib.afml.labels.triple_barrier_labels`
that adapts the lib's output to the ``phase8.md`` §3.2 Parquet schema
and writes via :func:`optionsr.io.labels_writer.write_labels_partition`.

The lib API differs from phase8.md §5.1's sketch (paraphrase-vs-transcribe
drift caught in PR-G/PR-H).  Six adaptation points:

* ``close=`` (separate Series) → lib expects ``events.close`` column.
* ``pt_sl=(pt_sigma, sl_sigma)`` tuple → lib takes ``pt: float, sl: float``.
* ``num_bars=...`` from ``horizon: timedelta`` → lib takes ``vert: int``
  (number of bars; we convert via ``horizon_seconds // bar_seconds``).
* ``min_ret=0.0`` → not in lib; dropped (lib doesn't expose it).
* Output: §3.2 ``pt_touch``/``sl_touch``/``meta_ret`` → lib returns
  ``label, ret, barrier, t_exit``; we split ``ret`` by ``barrier``.
* Output: §3.2 ``t1`` timestamp → lib returns ``t_exit`` int offset;
  resolved via ``close.index[event_position + t_exit]``.

The lib returns **log returns** (``log_close[i+t_exit] - log_close[i]``).
phase8.md §3.2 doesn't specify return convention, so we propagate log
returns straight through — meta-labeler downstream consumes them on the
same scale.

``LabelsReport`` ships here, not in ``pipeline/models.py`` (PR-G's
``models.py`` is frozen — locked in PR-I.md §13.3).
"""

from __future__ import annotations

import datetime as dt
import logging
import time
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, model_validator

from optionsr.io.labels_writer import write_labels_partition
from optionsr.lib.afml.labels import triple_barrier_labels

__all__ = ["LabelsReport", "generate_labels"]

logger = logging.getLogger(__name__)


# --- LabelsReport ------------------------------------------------------------


class LabelsReport(BaseModel):
    """Return type of :func:`generate_labels`.

    phase8.md §5 does not pin a report shape; this is a minimal
    counts-balanced model.  PR-J / PR-K may extend if stitch /
    walk-forward need more diagnostics.
    """

    model_config = ConfigDict(arbitrary_types_allowed=False)

    ticker: str
    label_name: str
    n_events_in: int = Field(ge=0)
    n_events_after_horizon_drop: int = Field(ge=0)
    n_labels_written: int = Field(ge=0)
    n_pt: int = Field(ge=0)
    n_sl: int = Field(ge=0)
    n_vert: int = Field(ge=0)
    horizon_seconds: int = Field(ge=1)
    pt_sigma: float = Field(gt=0.0)
    sl_sigma: float = Field(gt=0.0)
    sigma_window: int = Field(ge=2)
    elapsed_seconds: float = Field(ge=0.0)

    @model_validator(mode="after")
    def _counts_balance(self) -> LabelsReport:
        if self.n_pt + self.n_sl + self.n_vert != self.n_labels_written:
            raise ValueError(
                "n_pt + n_sl + n_vert must equal n_labels_written "
                f"(got {self.n_pt}+{self.n_sl}+{self.n_vert} != "
                f"{self.n_labels_written})"
            )
        if self.n_labels_written > self.n_events_in:
            raise ValueError("n_labels_written cannot exceed n_events_in")
        if self.n_events_after_horizon_drop > self.n_events_in:
            raise ValueError("n_events_after_horizon_drop cannot exceed n_events_in")
        return self


# --- Helpers -----------------------------------------------------------------


def _require_utc_series(series: pd.Series, name: str) -> None:
    if not pd.api.types.is_datetime64_any_dtype(series):
        raise ValueError(f"{name} must be a datetime64 series; got dtype={series.dtype}")
    tz = getattr(series.dt, "tz", None)
    if tz is None:
        raise ValueError(f"{name} must be tz-aware UTC; got naive series")
    offset = pd.Timestamp("2024-01-01", tz=tz).utcoffset()
    if offset != dt.timedelta(0):
        raise ValueError(f"{name} must be UTC; got tz={tz!r}")


def _require_utc_index(index: pd.DatetimeIndex, name: str) -> None:
    if index.tz is None:
        raise ValueError(f"{name} must be tz-aware UTC; got naive index")
    offset = pd.Timestamp("2024-01-01", tz=index.tz).utcoffset()
    if offset != dt.timedelta(0):
        raise ValueError(f"{name} must be UTC; got tz={index.tz!r}")


# --- Public API --------------------------------------------------------------


def generate_labels(
    *,
    ticker: str,
    events: pd.DataFrame,
    horizon: dt.timedelta,
    pt_sigma: float,
    sl_sigma: float,
    sigma_window: int,
    label_name: str,
    labels_root: Path,
    vol: pd.Series | None = None,
) -> LabelsReport:
    """Generate §3.2 triple-barrier labels and write to per-partition Parquet.

    Args:
        ticker:        Underlying ticker; uppercased in the partition key.
        events:        DataFrame with columns ``as_of`` (tz-aware UTC) and
                       ``close`` (float).  Must be sorted ascending by
                       ``as_of``; rows are taken as event entry bars.
        horizon:       Vertical-barrier horizon as a timedelta.  Converted
                       to integer bars at call time (see TODO below).
        pt_sigma:      Take-profit barrier in multiples of ``sigma_t``.
        sl_sigma:      Stop-loss barrier in multiples of ``sigma_t``.
        sigma_window:  EWM ``span`` for sigma_t when ``vol`` is omitted.
        label_name:    Partition name passed straight through to the
                       writer (no synthesis here — locked in
                       PR-I.md §13.1).
        labels_root:   Base directory for the labels store.
        vol:           Optional pre-computed sigma_t aligned to
                       ``events.as_of``; if omitted, computed as
                       ``close.pct_change().ewm(span=sigma_window).std()``.

    Returns:
        :class:`LabelsReport`.

    Raises:
        ValueError: on any of the §5.3 hard guards.
    """
    t0 = time.monotonic()

    # --- Hard guards (phase8.md §5.3) ---------------------------------------
    if not isinstance(events, pd.DataFrame):
        raise TypeError(f"events must be a DataFrame; got {type(events)!r}")
    if "as_of" not in events.columns or "close" not in events.columns:
        raise ValueError("events must have 'as_of' and 'close' columns")
    if not events["as_of"].is_monotonic_increasing:
        raise ValueError("events must be sorted by as_of ascending")
    _require_utc_series(events["as_of"], "events['as_of']")
    if pt_sigma <= 0.0 or sl_sigma <= 0.0:
        raise ValueError(
            f"pt_sigma and sl_sigma must be > 0 " f"(got pt_sigma={pt_sigma}, sl_sigma={sl_sigma})"
        )
    if horizon.total_seconds() <= 0:
        raise ValueError(f"horizon must be > 0 (got {horizon!r})")
    if sigma_window < 2:
        raise ValueError(f"sigma_window must be >= 2 (got {sigma_window})")

    n_events_in = len(events)

    # --- Build close series from events -------------------------------------
    close = events.set_index("as_of")["close"].astype(np.float64).sort_index()
    if not close.index.is_unique:
        close = close[~close.index.duplicated(keep="first")]
    _require_utc_index(close.index, "close index")

    # --- Look-ahead drop (§5.3 #3) ------------------------------------------
    if n_events_in == 0:
        max_bar = pd.Timestamp.min.tz_localize("UTC")
    else:
        max_bar = close.index.max()
    keep_mask = events["as_of"] + horizon <= max_bar
    n_dropped = int((~keep_mask).sum())
    if n_dropped > 0:
        logger.info(
            "generate_labels: dropped %d events past horizon edge " "(ticker=%s, label_name=%s)",
            n_dropped,
            ticker,
            label_name,
        )
    kept_events = events.loc[keep_mask].copy()
    n_events_after_horizon_drop = len(kept_events)

    # Early-return when there's nothing to label.
    if n_events_after_horizon_drop == 0:
        return LabelsReport(
            ticker=ticker.upper(),
            label_name=label_name,
            n_events_in=n_events_in,
            n_events_after_horizon_drop=0,
            n_labels_written=0,
            n_pt=0,
            n_sl=0,
            n_vert=0,
            horizon_seconds=int(horizon.total_seconds()),
            pt_sigma=pt_sigma,
            sl_sigma=sl_sigma,
            sigma_window=sigma_window,
            elapsed_seconds=time.monotonic() - t0,
        )

    # --- sigma_t (§5.1 step 1) ----------------------------------------------
    if vol is None:
        sigma = close.pct_change().ewm(span=sigma_window).std()  # aligned to close.index
    else:
        sigma = vol.copy()
        sigma.index = pd.DatetimeIndex(sigma.index)
        _require_utc_index(sigma.index, "vol index")

    # --- vert (bars) from horizon (seconds) ---------------------------------
    horizon_seconds = int(horizon.total_seconds())
    # bar_seconds inferred from the FIRST gap in the close index.  Phase-8
    # PoC snapshots are 1-min, so this is exact.
    if len(close.index) >= 2:
        bar_seconds = int((close.index[1] - close.index[0]).total_seconds())
    else:
        bar_seconds = horizon_seconds  # degenerate; vert will be 1 below
    if bar_seconds <= 0:
        raise ValueError(
            f"close index has non-positive bar_seconds={bar_seconds} "
            "(non-monotonic or zero-gap index)"
        )
    # TODO(phase-9): non-uniform bar gaps will need event-pos lookup
    #                instead of integer-division vert resolution.
    vert = max(1, int(horizon_seconds // bar_seconds))

    # --- Call the lib -------------------------------------------------------
    events_with_close = kept_events.set_index("as_of").loc[:, ["close"]].astype(np.float64)
    sigma_for_lib = sigma.reindex(events_with_close.index)
    lib_out = triple_barrier_labels(
        events=events_with_close,
        pt=pt_sigma,
        sl=sl_sigma,
        vert=vert,
        vol=sigma_for_lib,
    )

    # --- Adapt to §3.2 schema -----------------------------------------------
    event_positions = close.index.get_indexer(events_with_close.index)
    if (event_positions < 0).any():
        # Shouldn't happen — close was built from events — but check anyway.
        raise RuntimeError("internal error: event positions outside close index after build")
    t_exit = lib_out["t_exit"].to_numpy()
    # When lib's t_exit == -1 (degenerate sigma), fall back to vert-bar offset.
    t_exit_resolved = np.where(t_exit >= 0, t_exit, vert)
    t1_positions = np.minimum(event_positions + t_exit_resolved, len(close.index) - 1)
    t1 = close.index.values[t1_positions]

    ret_log = lib_out["ret"].to_numpy(dtype=np.float64)
    barrier = lib_out["barrier"].to_numpy()
    label = lib_out["label"].astype("int8").to_numpy()

    pt_touch = np.where(barrier == "pt", ret_log, np.nan)
    sl_touch = np.where(barrier == "sl", ret_log, np.nan)

    sigma_at_events = sigma.reindex(events_with_close.index).to_numpy(dtype=np.float64)

    rows = pd.DataFrame(
        {
            "ticker": [ticker.upper()] * n_events_after_horizon_drop,
            "as_of": events_with_close.index,
            "t1": t1,
            "label": label,
            "pt_touch": pt_touch,
            "sl_touch": sl_touch,
            "meta_ret": ret_log,
            "sigma_t": sigma_at_events,
            "h_seconds": [horizon_seconds] * n_events_after_horizon_drop,
            "label_name": [label_name] * n_events_after_horizon_drop,
        }
    )
    rows["t1"] = pd.to_datetime(rows["t1"], utc=True)

    # --- Group by UTC date and write one partition file per (ticker, date) --
    rows["_asof_date"] = rows["as_of"].dt.tz_convert("UTC").dt.date
    n_pt = int((label == 1).sum())
    n_sl = int((label == -1).sum())
    n_vert = int((label == 0).sum())

    for asof_date, group in rows.groupby("_asof_date", sort=True):
        write_labels_partition(
            label_name=label_name,
            ticker=ticker,
            asof_date=asof_date,
            rows=group.drop(columns=["_asof_date"]),
            root=labels_root,
        )

    return LabelsReport(
        ticker=ticker.upper(),
        label_name=label_name,
        n_events_in=n_events_in,
        n_events_after_horizon_drop=n_events_after_horizon_drop,
        n_labels_written=n_events_after_horizon_drop,
        n_pt=n_pt,
        n_sl=n_sl,
        n_vert=n_vert,
        horizon_seconds=horizon_seconds,
        pt_sigma=pt_sigma,
        sl_sigma=sl_sigma,
        sigma_window=sigma_window,
        elapsed_seconds=time.monotonic() - t0,
    )
