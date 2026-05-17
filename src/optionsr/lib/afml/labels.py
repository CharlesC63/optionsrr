"""AFML Ch 3 — triple-barrier labelling and meta-labelling.

Two public entry points:

* :func:`triple_barrier_labels` — apply the triple-barrier method on a
  ``events`` DataFrame whose index marks bar starts and whose ``close``
  column carries the realised path. Returns per-event labels
  ``{-1, 0, +1}`` plus the realised return and which barrier was hit.
* :func:`filtered_triple_barrier` — meta-labelling (AFML §3.5). Given the
  triple-barrier output and a primary model's signal, returns binary labels
  ``{0, 1}`` for "take the bet" vs "pass" — useful for sizing models that
  sit on top of a primary directional model.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy.labeling.get_events`` + ``mlfinpy.labeling.get_bins`` together
implement triple-barrier labelling but require an external ``target``
volatility series and split the work across two calls with a non-trivial
event DataFrame schema (``t1``, ``trgt``, ``side``). For OptionsRR's
research surface we expose a single function that accepts a flat ``events``
frame indexed by event time and carrying the realised ``close`` path,
optionally a per-event ``vol`` series for adaptive barriers, and the
locked ``(pt=1.25, sl=1.0, vert=20)`` defaults from AFML M-A3.6 / LOCK
methodology. Numerical results agree with mlfinpy's output up to a
container reshape; we re-implement the small inner loop in pure NumPy /
pandas to avoid mlfinpy's multiprocessing pool startup cost on every call
and to make the function deterministic in single-process tests.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

__all__ = ["filtered_triple_barrier", "triple_barrier_labels"]


def _coerce_close(events: pd.DataFrame) -> pd.Series:
    if "close" not in events.columns:
        raise ValueError("events DataFrame must contain a 'close' column")
    close = events["close"]
    if not isinstance(close, pd.Series):  # pragma: no cover -- defensive
        raise TypeError("events['close'] must be a pd.Series")
    return close


def triple_barrier_labels(
    events: pd.DataFrame,
    pt: float = 1.25,
    sl: float = 1.0,
    vert: int = 20,
    vol: pd.Series | None = None,
) -> pd.DataFrame:
    """Apply the triple-barrier method (AFML §3.4).

    For each row in ``events`` an upper barrier at ``+pt * sigma_t``, a
    lower barrier at ``-sl * sigma_t``, and a vertical barrier ``vert`` bars
    out are placed against the cumulative log-return path. The label is the
    sign of the return at the first-touched barrier.

    Args:
        events: DataFrame with at least a ``close`` column and a monotonic
            time index. One row per candidate event. Optional ``side`` column
            in ``{-1, +1}`` if labels should be applied conditional on a
            primary model's directional bet.
        pt: Profit-take multiple in units of ``sigma_t``. AFML default 1.25.
        sl: Stop-loss multiple in units of ``sigma_t``. AFML default 1.0.
        vert: Vertical-barrier horizon in number of bars. AFML default 20.
        vol: Optional per-event volatility series (aligned to
            ``events.index``). If ``None``, an EWM stdev of log returns with
            half-life 20 is used (AFML §3.1 recipe).

    Returns:
        DataFrame indexed by ``events.index`` with columns:
            * ``label``: ``int`` in ``{-1, 0, +1}`` — the realised label.
            * ``ret``: ``float`` — log-return realised at first touch.
            * ``barrier``: ``str`` — which barrier was hit
              (``"pt"``, ``"sl"``, ``"vert"``).
            * ``t_exit``: ``int`` — positional offset from event of the
              first-touch bar. ``-1`` if no barrier was touched.

    Raises:
        ValueError: on missing ``close`` column, non-monotonic index, or
            invalid barrier parameters.
    """
    if pt < 0 or sl < 0:
        raise ValueError(f"pt and sl must be non-negative, got pt={pt!r}, sl={sl!r}")
    if vert < 1:
        raise ValueError(f"vert must be >= 1, got {vert!r}")
    close = _coerce_close(events)
    if not events.index.is_monotonic_increasing:
        raise ValueError("events index must be monotonically increasing")

    n = len(events)
    if n == 0:
        return pd.DataFrame(
            {
                "label": pd.Series([], dtype=np.int64),
                "ret": pd.Series([], dtype=np.float64),
                "barrier": pd.Series([], dtype=object),
                "t_exit": pd.Series([], dtype=np.int64),
            },
            index=events.index,
        )

    log_close = np.log(close.to_numpy(dtype=np.float64))

    if vol is None:
        sigma = close.pct_change().ewm(halflife=20).std().to_numpy(dtype=np.float64)
    else:
        sigma = vol.reindex(events.index).to_numpy(dtype=np.float64)

    sides = (
        events["side"].to_numpy(dtype=np.float64)
        if "side" in events.columns
        else np.ones(n, dtype=np.float64)
    )

    labels = np.zeros(n, dtype=np.int64)
    rets = np.zeros(n, dtype=np.float64)
    barriers = np.empty(n, dtype=object)
    t_exits = np.full(n, -1, dtype=np.int64)

    for i in range(n):
        s = sigma[i]
        if not np.isfinite(s) or s <= 0:
            labels[i] = 0
            rets[i] = 0.0
            barriers[i] = "vert"
            t_exits[i] = -1
            continue
        upper = pt * s
        lower = -sl * s
        end = min(i + vert, n - 1)
        # Path = signed cumulative log-return from event bar.
        path = sides[i] * (log_close[i : end + 1] - log_close[i])
        # Find first touch of upper, lower, or vertical.
        touched_upper = np.where(path >= upper)[0]
        touched_lower = np.where(path <= lower)[0]
        first_upper = touched_upper[0] if len(touched_upper) else np.iinfo(np.int64).max
        first_lower = touched_lower[0] if len(touched_lower) else np.iinfo(np.int64).max
        # Vertical barrier is the last position in `path`.
        vert_pos = len(path) - 1

        first = min(first_upper, first_lower, vert_pos)
        rets[i] = float(path[first])
        t_exits[i] = int(first)
        if first == first_upper and first_upper != np.iinfo(np.int64).max:
            labels[i] = 1
            barriers[i] = "pt"
        elif first == first_lower and first_lower != np.iinfo(np.int64).max:
            labels[i] = -1
            barriers[i] = "sl"
        else:
            labels[i] = int(np.sign(rets[i]))
            barriers[i] = "vert"

    return pd.DataFrame(
        {
            "label": labels,
            "ret": rets,
            "barrier": barriers,
            "t_exit": t_exits,
        },
        index=events.index,
    )


def filtered_triple_barrier(
    events: pd.DataFrame,
    primary_model_signal: pd.Series,
) -> pd.DataFrame:
    """Meta-labelling (AFML §3.5).

    Given the output of :func:`triple_barrier_labels` aligned with a primary
    model's directional signal in ``{-1, +1}``, return a binary
    "take vs pass" label where ``1`` means the primary model's bet would
    have been correct (i.e. its sign matched the realised label) and ``0``
    otherwise. Sleeves wrap this with a sizing model.

    Args:
        events: Output of :func:`triple_barrier_labels` (must contain
            ``label`` and ``ret`` columns).
        primary_model_signal: Series of primary-model signals in
            ``{-1, +1}`` aligned with ``events.index``.

    Returns:
        DataFrame with the same index, columns:
            * ``meta_label``: ``int`` in ``{0, 1}``.
            * ``signal``: ``int`` in ``{-1, +1}`` — the primary signal.
            * ``ret``: ``float`` — realised log-return from ``events``.

    Raises:
        ValueError: if ``events`` is missing required columns, indices
            disagree, or signals contain non ``{-1, +1}`` values.
    """
    for col in ("label", "ret"):
        if col not in events.columns:
            raise ValueError(f"events DataFrame must contain '{col}' column")
    aligned = primary_model_signal.reindex(events.index)
    if aligned.isna().any():
        raise ValueError("primary_model_signal index must cover all events.index entries")
    sig = aligned.to_numpy(dtype=np.int64)
    if not np.all(np.isin(sig, np.array([-1, 1], dtype=np.int64))):
        raise ValueError("primary_model_signal values must be in {-1, +1}")

    labels = events["label"].to_numpy(dtype=np.int64)
    rets = events["ret"].to_numpy(dtype=np.float64)
    meta = (sig == labels).astype(np.int64)
    # If the realised label is 0 (vertical-touch with zero net return), the
    # primary model was "wrong by indifference" -- treat as pass.
    meta = np.where(labels == 0, 0, meta)
    return pd.DataFrame(
        {
            "meta_label": meta,
            "signal": sig,
            "ret": rets,
        },
        index=events.index,
    )
