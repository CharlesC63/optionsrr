"""Phase-8 stitch — feature ↔ label inner join (PR-J).

Read the per-ticker feature store (PR-H output) and the labels store
(PR-I output) via :mod:`pyarrow.dataset`, inner-join on
``(ticker, as_of)``, drop feature-NaN rows, and compute AFML sample
weights via :mod:`optionsr.lib.afml.weights`.  Return the in-memory
:class:`~optionsr.pipeline.models.TrainingMatrix`.

See ``docs/design/phase8.md`` §6 for the spec and ``docs/handoffs/PR-J.md``
§13 for the locked design decisions:

* §13.1: ``BAR_SECONDS = 60`` is hard-coded (UW snapshot cadence).
* §13.2: ``validate="one_to_one"`` on the inner merge.
* §13.3: ``LABELS_SCHEMA`` pinned at the dataset call so writer drift
  fails loud at read time.
* §13.4: ``StitchReport`` / ``TrainingMatrix`` live in
  :mod:`optionsr.pipeline.models`; this module imports them.
* §13.5: ``events`` returned with the 5-column shape CPCV needs.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.dataset as ds

from optionsr.io.labels_writer import LABELS_COLUMNS, LABELS_SCHEMA
from optionsr.lib.afml.weights import time_decay, uniqueness_x_return
from optionsr.pipeline.models import StitchReport, TrainingMatrix

__all__ = ["BAR_SECONDS", "build_training_matrix"]


# TODO(phase-9): bar_seconds is hard-coded to 60s (UW snapshot cadence).
#                When non-1-min sleeves land, take bar_seconds as a kwarg
#                or read from a sleeve registry.
BAR_SECONDS: int = 60


def _require_utc(value: dt.datetime, name: str) -> None:
    if value.tzinfo is None or value.utcoffset() != dt.timedelta(0):
        raise ValueError(f"{name} must be tz-aware UTC (got {value!r})")


def _resolve_t_exit(joined: pd.DataFrame) -> pd.Series:
    """Derive integer ``t_exit`` (bars-from-event) from PR-I's labels schema.

    PR-I writes ``t1`` and ``as_of`` as tz-aware UTC timestamps; AFML's
    weights helper requires ``t_exit`` as an integer bar offset.  At
    BAR_SECONDS = 60 the conversion is exact for the Phase-8 PoC; see
    PR-J.md §13.1 for the phase-9 work item.
    """
    delta_seconds = (joined["t1"] - joined["as_of"]).dt.total_seconds()
    return (delta_seconds // BAR_SECONDS).astype("int64")


def build_training_matrix(
    *,
    sleeve: str,
    features: Sequence[str],
    label_name: str,
    tickers: Sequence[str] | None,
    asof_start: dt.datetime,
    asof_end: dt.datetime,
    features_root: Path,
    labels_root: Path,
) -> TrainingMatrix:
    """Inner-join the feature store and labels store into a training matrix.

    See ``docs/design/phase8.md`` §6 for the design and §6.3 for the hard
    guards (features non-empty; feature/label directories exist; tz-aware
    UTC window; post-join row + class checks).
    """
    # --- Hard guards (phase8.md §6.3, in implementation order) -------------
    if len(features) < 1:
        raise ValueError("features must be non-empty")

    for feature in features:
        feature_dir = features_root / sleeve / feature
        if not feature_dir.is_dir():
            raise ValueError(
                f"feature directory not found: {sleeve}/{feature} "
                f"(looked under {features_root})"
            )

    label_dir = labels_root / "_labels" / label_name
    if not label_dir.is_dir():
        raise ValueError(
            f"label_name directory not found: _labels/{label_name} " f"(looked under {labels_root})"
        )

    _require_utc(asof_start, "asof_start")
    _require_utc(asof_end, "asof_end")
    if asof_end <= asof_start:
        raise ValueError(
            f"asof_end must be > asof_start (got start={asof_start!r}, " f"end={asof_end!r})"
        )

    tickers_upper = tuple(t.upper() for t in tickers) if tickers is not None else None

    # --- Feature-store read + long→wide pivot (phase8.md §6.2 step 1) ------
    features_sleeve_dir = features_root / sleeve
    feature_dataset = ds.dataset(
        features_sleeve_dir,
        partitioning="hive",
        format="parquet",
    )

    asof_start_pa = pa.scalar(asof_start, type=pa.timestamp("ns", tz="UTC"))
    asof_end_pa = pa.scalar(asof_end, type=pa.timestamp("ns", tz="UTC"))

    feature_filter = (
        (pc.field("feature").isin(list(features)))
        & (pc.field("as_of") >= asof_start_pa)
        & (pc.field("as_of") <= asof_end_pa)
    )
    if tickers_upper is not None:
        feature_filter = feature_filter & pc.field("ticker").isin(list(tickers_upper))

    feature_table = feature_dataset.to_table(filter=feature_filter)
    feature_long = feature_table.to_pandas()
    if feature_long.empty:
        feature_df = pd.DataFrame(columns=["ticker", "as_of", *features])
    else:
        feature_df = feature_long.pivot_table(
            index=["ticker", "as_of"],
            columns="feature",
            values="value",
            aggfunc="first",  # duplicate (ticker, feature, as_of) is a bug
        ).reset_index()
        # Pivot's `columns` axis carries a name; drop it so the resulting
        # DataFrame has flat column labels.
        feature_df.columns.name = None
        # Backfill columns for features that had zero rows in the window —
        # the post-NaN-drop guard handles the rest.
        for feat in features:
            if feat not in feature_df.columns:
                feature_df[feat] = pd.NA

    # --- Labels-store read with PR-I's pinned schema (phase8.md §6.2 step 2)
    label_dataset = ds.dataset(
        label_dir,
        partitioning="hive",
        format="parquet",
        schema=LABELS_SCHEMA,
    )

    label_filter = (pc.field("as_of") >= asof_start_pa) & (pc.field("as_of") <= asof_end_pa)
    if tickers_upper is not None:
        label_filter = label_filter & pc.field("ticker").isin(list(tickers_upper))

    label_table = label_dataset.to_table(filter=label_filter, columns=list(LABELS_COLUMNS))
    label_df = label_table.to_pandas()

    # --- Inner join + NaN drop (phase8.md §6.2 step 3) ---------------------
    n_features_pre_join = len(feature_df)
    n_labels_pre_join = len(label_df)

    if n_features_pre_join == 0 or n_labels_pre_join == 0:
        # Short-circuit: empty merge raises post-join guard with a clearer
        # message than merge(validate="one_to_one") would.
        raise ValueError(
            "stitch produced 0 training rows — refusing to fit a model on "
            f"nothing (n_features_pre_join={n_features_pre_join}, "
            f"n_labels_pre_join={n_labels_pre_join})"
        )

    joined = feature_df.merge(
        label_df,
        on=["ticker", "as_of"],
        how="inner",
        validate="one_to_one",  # PR-J §13.2: loud failure on writer-side dups
    )
    n_inner_join_rows = len(joined)
    joined = joined.dropna(subset=list(features)).reset_index(drop=True)
    n_after_nan_drop = len(joined)

    report = StitchReport(
        n_features_pre_join=n_features_pre_join,
        n_labels_pre_join=n_labels_pre_join,
        n_inner_join_rows=n_inner_join_rows,
        n_after_nan_drop=n_after_nan_drop,
    )

    if n_after_nan_drop < 1:
        raise ValueError(
            "stitch produced 0 training rows — refusing to fit a model on "
            f"nothing (n_inner_join_rows={n_inner_join_rows}, "
            f"n_after_nan_drop={n_after_nan_drop})"
        )

    y = joined["label"].astype("int8")
    if y.nunique() < 2:
        raise ValueError(
            f"stitch produced single-class labels — meta-labeler cannot fit "
            f"(unique labels: {sorted(y.unique().tolist())})"
        )

    # --- Sample weights (phase8.md §6.2 step 4) ----------------------------
    weights_input = pd.DataFrame(
        {
            "ret": joined["meta_ret"].astype("float64").to_numpy(),
            "t_exit": _resolve_t_exit(joined).to_numpy(),
        }
    )
    w_uniq = uniqueness_x_return(weights_input)
    w = time_decay(w_uniq, c=0.5).rename("w")

    # --- Return ------------------------------------------------------------
    return TrainingMatrix(
        X=joined.loc[:, list(features)].reset_index(drop=True),
        y=y.reset_index(drop=True),
        w=w.reset_index(drop=True),
        events=joined.loc[:, ["ticker", "as_of", "t1", "h_seconds", "sigma_t"]].reset_index(
            drop=True
        ),
        report=report,
    )
