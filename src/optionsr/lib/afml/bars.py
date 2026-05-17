"""AFML Ch 2 — information-driven bars.

Two samplers are exposed:

* :func:`dollar_bars` — fixed-threshold dollar bars (López de Prado, AFML §2.3).
  A new bar is closed every time cumulative traded dollars in the running bar
  exceed ``threshold``.
* :func:`premium_imbalance_bars` — signed-premium imbalance bars for option
  trades. A new bar is closed every time the absolute cumulative signed
  premium (signed by aggressor side) exceeds an EMA-tracked expected
  imbalance, per AFML §2.4 (tick imbalance bars) adapted to dollar premium.

Both samplers are **bit-for-bit reproducible** given identical input: indexing
is positional, no per-key dictionary ordering is relied on, and floating-point
accumulation is performed in NumPy with the natural row order.

# ---- DIVERGENCE FROM mlfinpy ----
``mlfinpy.data_structure.get_dollar_bars`` exists, but its public API takes
either a path to a CSV file *or* a DataFrame in a fixed (``date_time``,
``price``, ``volume``) schema, prints progress to stdout (``verbose=True``
default), and processes data in batches with mutable bar state. For
unit-testable, deterministic, side-effect-free use inside the OptionsRR
research pipeline we re-implement dollar bars in pure NumPy. For premium
imbalance bars no mlfinpy primitive matches the OptionsRR concept (signed
*premium* dollars rather than signed tick counts or signed volume), so a
hand-rolled implementation is the only option.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pandas as pd

__all__ = ["dollar_bars", "premium_imbalance_bars"]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------
_REQUIRED_DOLLAR_COLS: tuple[str, ...] = ("price", "volume")
_REQUIRED_PREMIUM_COLS: tuple[str, ...] = ("price", "volume", "side")


def _validate_columns(df: pd.DataFrame, required: tuple[str, ...]) -> None:
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"input DataFrame is missing required columns: {missing!r}; got {list(df.columns)!r}"
        )


def _as_float64(arr: pd.Series) -> npt.NDArray[np.float64]:
    return np.asarray(arr.to_numpy(), dtype=np.float64)


# ---------------------------------------------------------------------------
# Dollar bars
# ---------------------------------------------------------------------------
def dollar_bars(df: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """Sample dollar bars at a fixed cumulative-dollar ``threshold``.

    Each input row is one tick with at least ``price`` and ``volume`` columns.
    A new bar is closed whenever the running cumulative dollar value
    (``sum(price * volume)`` since the last close) crosses ``threshold``. The
    bar's ``timestamp`` is the index of the last tick included in the bar
    (the closing tick).

    Args:
        df: Tick DataFrame indexed by timestamp (or any monotonic key). Must
            contain ``price`` and ``volume`` columns. Row order is preserved.
        threshold: Strictly positive dollar threshold per bar.

    Returns:
        DataFrame with one row per closed bar, columns
        ``["timestamp", "open", "high", "low", "close", "volume", "dollar_value"]``,
        ``timestamp`` taken from the closing tick's index. The result is
        indexed by ``RangeIndex(0..n_bars)`` for deterministic downstream
        consumption.

    Raises:
        ValueError: if ``threshold <= 0`` or required columns are missing.
    """
    if threshold <= 0:
        raise ValueError(f"threshold must be > 0, got {threshold!r}")
    _validate_columns(df, _REQUIRED_DOLLAR_COLS)

    if len(df) == 0:
        return pd.DataFrame(
            {
                "timestamp": pd.Series([], dtype=df.index.dtype),
                "open": pd.Series([], dtype=np.float64),
                "high": pd.Series([], dtype=np.float64),
                "low": pd.Series([], dtype=np.float64),
                "close": pd.Series([], dtype=np.float64),
                "volume": pd.Series([], dtype=np.float64),
                "dollar_value": pd.Series([], dtype=np.float64),
            }
        )

    price = _as_float64(df["price"])
    volume = _as_float64(df["volume"])
    dollars = price * volume
    cum = np.cumsum(dollars)

    # Determine bar-close indices by walking cumulative dollars. A new bar
    # closes as soon as cumulative dollars since the previous close exceed
    # ``threshold``. Implemented with an explicit Python loop on a precomputed
    # array — clearer and equally fast for the bar counts we deal with.
    closes: list[int] = []
    start_cum = 0.0
    n = len(df)
    for i in range(n):
        if cum[i] - start_cum >= threshold:
            closes.append(i)
            start_cum = cum[i]

    if not closes:
        return pd.DataFrame(
            {
                "timestamp": pd.Series([], dtype=df.index.dtype),
                "open": pd.Series([], dtype=np.float64),
                "high": pd.Series([], dtype=np.float64),
                "low": pd.Series([], dtype=np.float64),
                "close": pd.Series([], dtype=np.float64),
                "volume": pd.Series([], dtype=np.float64),
                "dollar_value": pd.Series([], dtype=np.float64),
            }
        )

    index_values = df.index.to_numpy()
    timestamps: list[object] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    closes_px: list[float] = []
    vols: list[float] = []
    dvs: list[float] = []

    start = 0
    for end in closes:
        sl_price = price[start : end + 1]
        sl_vol = volume[start : end + 1]
        sl_dol = dollars[start : end + 1]
        timestamps.append(index_values[end])
        opens.append(float(sl_price[0]))
        highs.append(float(sl_price.max()))
        lows.append(float(sl_price.min()))
        closes_px.append(float(sl_price[-1]))
        vols.append(float(sl_vol.sum()))
        dvs.append(float(sl_dol.sum()))
        start = end + 1

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes_px,
            "volume": vols,
            "dollar_value": dvs,
        }
    )


# ---------------------------------------------------------------------------
# Premium imbalance bars
# ---------------------------------------------------------------------------
def premium_imbalance_bars(
    df: pd.DataFrame,
    *,
    init_expected_imbalance: float | None = None,
    ema_alpha: float = 0.05,
    init_bar_size: int = 50,
) -> pd.DataFrame:
    """Sample signed-premium imbalance bars from option trades.

    A premium imbalance bar is closed when the absolute cumulative signed
    premium dollars since the last close exceeds the current EMA-tracked
    expected imbalance:

        signed_premium_t = side_t * price_t * volume_t        # AFML §2.4
        bar closes when |sum_t signed_premium_t| >= E_0[|theta_T|]

    where ``side_t ∈ {-1, +1}`` is the aggressor side (sell-aggressed = -1,
    buy-aggressed = +1) and ``E_0[|theta_T|]`` is an EMA of past absolute bar
    imbalances seeded from the empirical mean of the first ``init_bar_size``
    ticks (or from ``init_expected_imbalance`` if supplied).

    Args:
        df: Trade DataFrame indexed by timestamp. Must contain ``price``,
            ``volume`` and ``side`` columns. ``side`` must be ``+1`` or ``-1``
            (any non-zero numeric is normalised by sign).
        init_expected_imbalance: Optional positive seed for the expected
            absolute imbalance. If ``None`` it is estimated from the first
            ``init_bar_size`` ticks.
        ema_alpha: EMA smoothing factor in ``(0, 1]`` for the expected
            absolute imbalance.
        init_bar_size: Number of leading ticks used to seed
            ``init_expected_imbalance`` when not provided. Must be ``>= 1``.

    Returns:
        DataFrame with one row per closed bar, columns
        ``["timestamp", "open", "high", "low", "close", "volume",
        "signed_premium", "abs_imbalance"]``. Indexed by ``RangeIndex``.

    Raises:
        ValueError: if columns are missing, ``ema_alpha`` is out of range, or
            ``init_bar_size`` is invalid.
    """
    if not 0.0 < ema_alpha <= 1.0:
        raise ValueError(f"ema_alpha must be in (0, 1], got {ema_alpha!r}")
    if init_bar_size < 1:
        raise ValueError(f"init_bar_size must be >= 1, got {init_bar_size!r}")
    _validate_columns(df, _REQUIRED_PREMIUM_COLS)

    n = len(df)
    if n == 0:
        return pd.DataFrame(
            {
                "timestamp": pd.Series([], dtype=df.index.dtype),
                "open": pd.Series([], dtype=np.float64),
                "high": pd.Series([], dtype=np.float64),
                "low": pd.Series([], dtype=np.float64),
                "close": pd.Series([], dtype=np.float64),
                "volume": pd.Series([], dtype=np.float64),
                "signed_premium": pd.Series([], dtype=np.float64),
                "abs_imbalance": pd.Series([], dtype=np.float64),
            }
        )

    price = _as_float64(df["price"])
    volume = _as_float64(df["volume"])
    side_raw = _as_float64(df["side"])
    side = np.sign(side_raw)
    signed_premium = side * price * volume

    if init_expected_imbalance is None:
        seed_window = min(init_bar_size, n)
        # Use mean of |signed_premium| over the seed window as the initial
        # expected absolute imbalance. Guard against zero to avoid an immediate
        # zero-threshold edge case (every tick would close a bar).
        seed = float(np.mean(np.abs(signed_premium[:seed_window])))
        expected = max(seed, 1e-12)
    else:
        if init_expected_imbalance <= 0:
            raise ValueError(
                f"init_expected_imbalance must be > 0 when supplied, got "
                f"{init_expected_imbalance!r}"
            )
        expected = float(init_expected_imbalance)

    index_values = df.index.to_numpy()

    timestamps: list[object] = []
    opens: list[float] = []
    highs: list[float] = []
    lows: list[float] = []
    closes_px: list[float] = []
    vols: list[float] = []
    signed_acc_out: list[float] = []
    abs_imbalances: list[float] = []

    start = 0
    running = 0.0
    for i in range(n):
        running += signed_premium[i]
        if abs(running) >= expected:
            sl_price = price[start : i + 1]
            sl_vol = volume[start : i + 1]
            timestamps.append(index_values[i])
            opens.append(float(sl_price[0]))
            highs.append(float(sl_price.max()))
            lows.append(float(sl_price.min()))
            closes_px.append(float(sl_price[-1]))
            vols.append(float(sl_vol.sum()))
            signed_acc_out.append(float(running))
            abs_imbalances.append(float(abs(running)))
            # EMA update: E_new = alpha * |theta| + (1 - alpha) * E_old.
            expected = ema_alpha * abs(running) + (1.0 - ema_alpha) * expected
            running = 0.0
            start = i + 1

    return pd.DataFrame(
        {
            "timestamp": timestamps,
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes_px,
            "volume": vols,
            "signed_premium": signed_acc_out,
            "abs_imbalance": abs_imbalances,
        }
    )
