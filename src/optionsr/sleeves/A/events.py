"""Sleeve-A (Strategy 006) trend-onset event panel + triple-barrier exits.

The v2 corrected primary side-model (pre-result spec correction, operator-
blessed 2026-06-03; see the campaign decision record): the trend side-model
is **``ema_fib_stack.bull_aligned`` alone** — the literal pre-registered
``ready_aim_fire FIRE_LONG ∧ bull_aligned`` conjunction is empty (0 events /
23 ETFs / 5.4y; FIRE_LONG is a Fisher-oversold turn-up, bull_aligned an
already-established stack — structurally mutually exclusive). RAF and the
other indicator sub-parts move to the meta-labeler feature set.

* **Event** = the bar where ``bull_aligned`` transitions ``False -> True``
  (trend onset). One long debit-call-vertical entry per onset.
* **Exit** = the triple-barrier outcome on the underlying
  (``pt=1.25, sl=1.0, vert=20``, ``vol = close.pct_change().ewm(span=100).std()``
  — the FROZEN ``ewma_100`` recipe; the lib default is halflife-20, so we
  compute span-100 ourselves and pass it via ``vol=``).

Look-ahead-edge drop: an onset whose ``vert``-bar vertical barrier extends
beyond the ticker's last cached bar cannot be fully observed and is dropped
(AFML §3 horizon guard) — same discipline as ``pipeline/labels.py``.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence

import pandas as pd

from optionsr.indicators.ema_fib_stack import EmaFibStack
from optionsr.lib.afml.labels import triple_barrier_labels

__all__ = [
    "EMA_FIB_BURN_IN",
    "VERT_BARS",
    "VOL_SPAN",
    "attach_triple_barrier_exits",
    "compute_bull_onset_events",
]

LOGGER = logging.getLogger("sleeve_A.events")

_OHLCV = ["open", "high", "low", "close", "volume"]
EMA_FIB_BURN_IN = 89  # longest EMA span; onsets before this are warmup artefacts
VERT_BARS = 20
VOL_SPAN = 100
PT = 1.25
SL = 1.0


def _ticker_bars(panel: pd.DataFrame, ticker: str) -> pd.DataFrame:
    bars = panel.xs(ticker, level="ticker").dropna(subset=_OHLCV).sort_index()
    return bars


def _bull_aligned_series(bars: pd.DataFrame) -> pd.Series:
    stacks = EmaFibStack().compute(bars[["close"]])
    bull = pd.Series({ts: bool(s.bull_aligned) for ts, s in stacks.items()})
    return bull.reindex(bars.index).fillna(False)


def compute_bull_onset_events(
    panel: pd.DataFrame,
    tickers: Sequence[str],
    *,
    burn_in: int = EMA_FIB_BURN_IN,
) -> pd.DataFrame:
    """Return one row per ``bull_aligned`` False->True onset.

    Args:
        panel: ``(trade_date, ticker)``-MultiIndexed OHLCV DataFrame.
        tickers: symbols to scan.
        burn_in: leading bars per ticker excluded from onset detection.

    Returns:
        DataFrame ``[ticker, trade_date]`` sorted by (ticker, trade_date).
    """
    rows: list[dict] = []
    for tk in tickers:
        bars = _ticker_bars(panel, tk)
        if len(bars) <= burn_in + 1:
            continue
        bull = _bull_aligned_series(bars)
        bull.iloc[:burn_in] = False
        onset = bull & ~bull.shift(1, fill_value=False)
        for ts in bars.index[onset.to_numpy()]:
            rows.append({"ticker": tk.upper(), "trade_date": pd.Timestamp(ts)})
    return (
        pd.DataFrame(rows, columns=["ticker", "trade_date"])
        .sort_values(["ticker", "trade_date"])
        .reset_index(drop=True)
    )


def attach_triple_barrier_exits(
    events: pd.DataFrame,
    panel: pd.DataFrame,
    *,
    pt: float = PT,
    sl: float = SL,
    vert: int = VERT_BARS,
    vol_span: int = VOL_SPAN,
) -> pd.DataFrame:
    """Attach the triple-barrier exit date + label to each onset event.

    Computes ``triple_barrier_labels`` over each ticker's FULL daily close
    series (so barriers look forward correctly), then maps each onset to its
    first-touch exit bar. Drops onsets whose vertical barrier extends past
    the last available bar (unobservable).

    Returns:
        DataFrame ``[ticker, trade_date, exit_date, tb_label, tb_barrier,
        tb_ret]`` (the underlying triple-barrier label, for reference — the
        *option* meta-label is computed downstream from the sim PnL).
    """
    out: list[dict] = []
    for tk, grp in events.groupby("ticker"):
        bars = _ticker_bars(panel, tk)
        close = bars["close"].astype(float)
        idx = close.index
        vol = close.pct_change().ewm(span=vol_span).std()
        lib_events = pd.DataFrame({"close": close.to_numpy()}, index=idx)
        labels = triple_barrier_labels(lib_events, pt=pt, sl=sl, vert=vert, vol=vol)
        n = len(idx)
        for ts in grp["trade_date"]:
            if ts not in idx:
                continue
            pos = idx.get_loc(ts)
            if isinstance(pos, slice) or pos + vert > n - 1:
                # vertical barrier beyond data → unobservable hold, drop.
                continue
            t_exit = int(labels["t_exit"].iloc[pos])
            exit_pos = pos + (t_exit if t_exit >= 0 else vert)
            exit_pos = min(exit_pos, n - 1)
            out.append(
                {
                    "ticker": tk,
                    "trade_date": pd.Timestamp(ts),
                    "exit_date": pd.Timestamp(idx[exit_pos]),
                    "tb_label": int(labels["label"].iloc[pos]),
                    "tb_barrier": str(labels["barrier"].iloc[pos]),
                    "tb_ret": float(labels["ret"].iloc[pos]),
                }
            )
    cols = ["ticker", "trade_date", "exit_date", "tb_label", "tb_barrier", "tb_ret"]
    return (
        pd.DataFrame(out, columns=cols).sort_values(["ticker", "trade_date"]).reset_index(drop=True)
    )
